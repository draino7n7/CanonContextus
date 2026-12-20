#!/usr/bin/env python3
"""
IIIF page-image helper, local Tesseract 5 OCR runner, and dual-OCR / structural
defect auditor for the pre-1931 Westminster Roman Missal
(`romanmissaladapt00unknuoft`).

Uses strictly the Python 3.11+ standard library (zero third-party pip
dependencies) together with `missal_sancti_spec.py` and `missal_hocr.py`.
Keeps `pipeline/ingest_roman_missal.py --skip-download` deterministic across
machines and CI environments where `tesseract` is not installed.
"""

from __future__ import annotations

import argparse
import difflib
import json
import re
import shutil
import subprocess
import sys
import urllib.request
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

PIPELINE_DIR = Path(__file__).resolve().parent
if str(PIPELINE_DIR) not in sys.path:
    sys.path.insert(0, str(PIPELINE_DIR))

import missal_hocr  # noqa: E402
import missal_sancti_spec  # noqa: E402

WORK_SLUG = "roman-missal"
IIIF_ITEM_ID = "romanmissaladapt00unknuoft"
IIIF_URL_TEMPLATE = (
    "https://iiif.archive.org/iiif/romanmissaladapt00unknuoft${leaf_1based}/full/full/0/default.jpg"
)
CHOCR_FILENAME = "romanmissaladapt00unknuoft_chocr.html.gz"
WASHBOURNE_1910_ITEM_ID = "bwb_T5-CWQ-190"
WASHBOURNE_1910_DJVU_FILENAME = f"{WASHBOURNE_1910_ITEM_ID}_djvu.txt"
WASHBOURNE_1910_DJVU_URL = (
    f"https://archive.org/download/{WASHBOURNE_1910_ITEM_ID}/{WASHBOURNE_1910_DJVU_FILENAME}"
)
USER_AGENT = "CanonContextus/1.0 (+https://canoncontextus.org; public-domain liturgical corpus)"

DIVISION_KEY_TO_FILENAME: Dict[str, str] = {
    "intro": "00_Introductory-and-Calendar.json",
    "ordo": "01_Ordinary-of-the-Mass.json",
    "tempora_advent_lent": "02_Proper-of-the-Season-Advent-to-Holy-Saturday.json",
    "tempora_easter_pentecost": "03_Proper-of-the-Season-Easter-to-Pentecost-24.json",
    "sancti_winter_spring": "04_Proper-of-the-Saints-Winter-Spring.json",
    "commune": "06_Common-of-the-Saints.json",
    "votive": "07_Votive-Masses-and-Masses-for-the-Dead.json",
}

NON_BODY_DIVISIONS: frozenset[str] = frozenset({"intro", "appendix"})
RECONSTRUCTION_NOTE_MARKERS: Tuple[str, ...] = (
    "reconstructed",
    "placeholder",
    "not a verified transcription",
)

# English and Latin prayer openings where a two-line ornamental drop-cap initial was lost.
_EN_MISSING_DROPCAP_RE = re.compile(
    r"^(?:"
    r"GOD,\s+(?!who\s+at\s+sundry\s+times\b)|"
    r"LORD,|LORD\s+JESU\b|LORD\s+our\s+God\b|"
    r"(?:LMIGHTY|ERCIFULLY|RANT|ECEIVE|TERNAL|LESSED|EOPLE|NCLINE|URIFY|"
    r"EAVENLY|EJOICE|NTO|LORY|UMBLY|NSPIRES|ESEECH|OOKING|EHOLD)\b|"
    r"RAISE\s+the\s+Lord\b"
    r")"
)
_EN_MISSING_DROPCAP_CI_EXCLUDE_RE = re.compile(r"^GOD,\s+who\s+at\s+sundry\s+times\b", re.IGNORECASE)
_LA_MISSING_DROPCAP_RE = re.compile(
    r"^(?:"
    r"EUS,|"
    r"(?:OMINE|ONCEDE|RAESTA|MNIPOTENS|RAESUMIMUS|ECIPE|LORIA|"
    r"ISEREATUR|EQUIEM|ENITE|URIFICA|EDEMPTOR|EMINISCERE)\b"
    r")"
)

_SLASH_DROPCAP_RE = re.compile(r"(?<![A-Za-z0-9:/])[VI]/(?=\s|$|[.,;:])")
_I_CAP_BLEED_RE = re.compile(r"\bi\s+[A-HJ-Z]\b")
_ISOLATED_CAP_BETWEEN_LOWER_RE = re.compile(r"\b[a-z]{2,}\s+([A-HJ-NP-Z])\s+[a-z]{2,}\b")
_ISOLATED_LOWER_BETWEEN_LOWER_RE = re.compile(r"\b[a-z]{2,}\s+(?<![('’])([b-z])(?![.)'])\s+[a-z]{2,}\b")
_PAGE_8XX_RE = re.compile(r"\b(?:pages?|pp?\.)\s*(8\d{2}[a-z]?)\b", re.IGNORECASE)
_APPENDIX_CTX_RE = re.compile(r"(?:appendix|suppl\.?)", re.IGNORECASE)
_CLAUSE_LABEL_CTX_RE = re.compile(
    r"\b(?:clauses?|groups?|letters?|columns?|rules?|sections?)\s+(?:[a-z]\s+(?:to|and|or)\s+)?$",
    re.IGNORECASE,
)

_WORD_TOKEN_RE = re.compile(r"[A-Za-z0-9]+")
_AMBIGUOUS_SENTINEL = ""
_ORTHOGRAPHIC_EQUIVALENTS: frozenset[frozenset[str]] = frozenset(
    {
        frozenset({"shew", "show"}),
        frozenset({"shewed", "showed"}),
        frozenset({"sheweth", "showeth"}),
        frozenset({"shewn", "shown"}),
        frozenset({"savour", "savor"}),
        frozenset({"favour", "favor"}),
        frozenset({"honour", "honor"}),
        frozenset({"labour", "labor"}),
        frozenset({"colour", "color"}),
        frozenset({"marvellous", "marvelous"}),
        frozenset({"judgement", "judgment"}),
        frozenset({"baptise", "baptize"}),
        frozenset({"recognise", "recognize"}),
        frozenset({"blest", "blessed"}),
        frozenset({"whilst", "while"}),
        frozenset({"amongst", "among"}),
        frozenset({"amidst", "amid"}),
    }
)


@dataclass(frozen=True)
class StrictAuditFinding:
    """One structured defect finding reported by strict Missal auditing."""

    node_id: str
    field: str
    category: str
    snippet: str

    def format_line(self) -> str:
        return f"{self.node_id} [{self.field}] {self.category}: {self.snippet}"


@dataclass(frozen=True)
class WashbourneDiffFinding:
    """One candidate word/digit substitution surfaced against Washbourne 1910 OCR."""

    node_id: str
    field: str
    corpus_word: str
    washbourne_word: str
    context: str

    def format_line(self) -> str:
        return (
            f"{self.node_id} [{self.field}] washbourne-diff: "
            f"{self.corpus_word!r} vs {self.washbourne_word!r} in {self.context!r}"
        )


def iiif_url_for_leaf(leaf_0based: int) -> str:
    """Map a 0-based `chocr` leaf index `L` to the 1-based Internet Archive IIIF JPEG URL `$<L+1>`."""
    if not isinstance(leaf_0based, int) or isinstance(leaf_0based, bool) or leaf_0based < 0:
        raise ValueError(f"Leaf index must be a non-negative integer, got {leaf_0based!r}.")
    return IIIF_URL_TEMPLATE.format(leaf_1based=leaf_0based + 1)


def parse_leaf_spec(spec: str) -> List[int]:
    """Parse a comma-separated list of 0-based leaf indices and inclusive ranges (e.g. `475-477,483`)."""
    leaves: Set[int] = set()
    parts = [p.strip() for p in spec.split(",") if p.strip()]
    if not parts:
        raise ValueError(f"Empty leaf specification: {spec!r}")
    for part in parts:
        if "-" in part:
            bounds = part.split("-")
            if len(bounds) != 2 or not bounds[0].strip().isdigit() or not bounds[1].strip().isdigit():
                raise ValueError(f"Invalid leaf range {part!r} in {spec!r}.")
            start, end = int(bounds[0].strip()), int(bounds[1].strip())
            if start < 0 or end < start:
                raise ValueError(f"Leaf range bounds must satisfy 0 <= start <= end, got {part!r}.")
            leaves.update(range(start, end + 1))
        else:
            if not part.isdigit():
                raise ValueError(f"Invalid leaf index {part!r} in {spec!r}.")
            leaves.add(int(part))
    return sorted(leaves)


def normalize_month(month: str) -> str:
    """Normalize a month argument (`1` or `01`) to a two-digit string (`01`..`12`)."""
    raw = month.strip()
    if not raw.isdigit():
        raise ValueError(f"Month must be numeric (e.g. 01, 02, 12), got {month!r}.")
    num = int(raw)
    if not 1 <= num <= 12:
        raise ValueError(f"Month must be between 01 and 12, got {month!r}.")
    return f"{num:02d}"


def resolve_sancti_leaves(
    slice_no: Optional[int] = None,
    month: Optional[str] = None,
) -> Tuple[List[int], List[missal_sancti_spec.SanctiMassSpec]]:
    """
    Resolve a Winter-Spring Sanctoral slice (`1..4`) and/or calendar month
    (`11`, `12`, `01`..`06`) to sorted unique 0-based `chocr` leaf indices and
    matching `SanctiMassSpec` records from `missal_sancti_spec`.
    """
    if slice_no is None and month is None:
        raise ValueError("Provide at least one of slice_no or month.")
    norm_month: Optional[str] = normalize_month(month) if month is not None else None
    if slice_no is not None:
        if slice_no not in (1, 2, 3, 4):
            raise ValueError(f"Sanctoral slice must be 1, 2, 3, or 4, got {slice_no!r}.")
        months_filter = (norm_month,) if norm_month is not None else None
        specs = list(missal_sancti_spec.specs_for_slice(slice_no, months=months_filter))
    else:
        assert norm_month is not None
        specs = [
            s
            for s in missal_sancti_spec.SANCTI_WINTER_SPRING_SPECS
            if s.feast_date[:2] == norm_month
        ]
    if not specs:
        raise ValueError(
            f"No Winter-Spring Sanctoral specs matched slice={slice_no!r}, month={norm_month!r}. "
            "Available months in missal_sancti_spec: 11, 12, 01, 02, 03, 04, 05, 06."
        )
    leaves = sorted({ls.leaf for s in specs for ls in s.slices})
    return leaves, specs


def _download_bytes(url: str, dest: Path, *, timeout: int = 60) -> Path:
    """Download URL atomically into `dest`."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = resp.read()
    if not data:
        raise RuntimeError(f"Downloaded empty response from {url}.")
    tmp_path = dest.with_suffix(dest.suffix + ".tmp")
    tmp_path.write_bytes(data)
    tmp_path.replace(dest)
    return dest


def fetch_iiif_page_image(
    leaf_0based: int,
    cache_dir: Path,
    *,
    force: bool = False,
    skip_download: bool = False,
    timeout: int = 60,
) -> Path:
    """Fetch and cache the full-resolution IIIF JPEG for 0-based `chocr` leaf `leaf_0based`."""
    dest = cache_dir / "pages" / f"leaf_{leaf_0based:04d}.jpg"
    if dest.is_file() and dest.stat().st_size > 0 and not force:
        return dest
    if skip_download:
        raise FileNotFoundError(
            f"Missing cached IIIF page image {dest} with --skip-download set. "
            f"Expected source URL: {iiif_url_for_leaf(leaf_0based)}"
        )
    return _download_bytes(iiif_url_for_leaf(leaf_0based), dest, timeout=timeout)


def download_washbourne_1910(
    cache_dir: Path,
    *,
    force: bool = False,
    skip_download: bool = False,
    timeout: int = 120,
) -> Path:
    """Download and cache `bwb_T5-CWQ-190_djvu.txt` (1910 Washbourne Tesseract 5 OCR layer)."""
    dest = cache_dir / WASHBOURNE_1910_DJVU_FILENAME
    if dest.is_file() and dest.stat().st_size > 0 and not force:
        return dest
    if skip_download:
        raise FileNotFoundError(
            f"Missing cached Washbourne 1910 OCR text {dest} with --skip-download set. "
            f"Re-run with --download-washbourne-1910 (source: {WASHBOURNE_1910_DJVU_URL})."
        )
    return _download_bytes(WASHBOURNE_1910_DJVU_URL, dest, timeout=timeout)


def resolve_cached_chocr(
    repo_root: Path,
    *,
    cache_dir: Optional[Path] = None,
    source_dir: Optional[Path] = None,
) -> Optional[Path]:
    """Return cached `romanmissaladapt00unknuoft_chocr.html.gz` path if present, else `None`."""
    effective_cache = cache_dir if cache_dir is not None else (repo_root / ".cache" / WORK_SLUG)
    candidates: List[Path] = []
    if source_dir is not None:
        candidates.extend(
            [
                source_dir / WORK_SLUG,
                source_dir / IIIF_ITEM_ID,
                source_dir,
            ]
        )
    candidates.append(effective_cache)
    for base in candidates:
        cand = base / CHOCR_FILENAME
        if cand.is_file():
            return cand
    return None


def run_tesseract_on_image(
    image_path: Path,
    cache_dir: Path,
    leaf_0based: int,
    *,
    lang: str = "eng+lat",
    output_hocr: bool = False,
    force: bool = False,
) -> Tuple[Path, str]:
    """
    Run local Tesseract 5 (`-l eng+lat`) on a cached page JPEG and cache outputs
    under `<cache_dir>/tesseract/leaf_<L:04d>.txt` (and optionally `.hocr`).
    """
    if not image_path.is_file():
        raise FileNotFoundError(f"Page image not found for Tesseract OCR: {image_path}")
    tess_dir = cache_dir / "tesseract"
    txt_path = tess_dir / f"leaf_{leaf_0based:04d}.txt"
    hocr_path = tess_dir / f"leaf_{leaf_0based:04d}.hocr"

    need_txt = force or not (txt_path.is_file() and txt_path.stat().st_size > 0)
    need_hocr = output_hocr and (force or not (hocr_path.is_file() and hocr_path.stat().st_size > 0))

    if not need_txt and not need_hocr:
        return txt_path, txt_path.read_text(encoding="utf-8")

    tesseract_bin = shutil.which("tesseract")
    if tesseract_bin is None:
        raise RuntimeError(
            "tesseract binary was not found on PATH. Install Tesseract 5 with English and Latin "
            "traineddata (for example on Ubuntu/Debian: 'sudo apt-get install tesseract-ocr "
            "tesseract-ocr-eng tesseract-ocr-lat'; on Windows: install Tesseract 5 with eng+lat) "
            "before passing --ocr."
        )

    tess_dir.mkdir(parents=True, exist_ok=True)
    text_out = ""
    if need_txt:
        proc = subprocess.run(
            [tesseract_bin, str(image_path), "stdout", "-l", lang],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        if proc.returncode != 0:
            stderr_msg = (proc.stderr or "").strip()
            raise RuntimeError(
                f"tesseract failed on {image_path} (exit {proc.returncode}) with -l {lang}. "
                f"Confirm eng and lat traineddata are installed. Details: {stderr_msg}"
            )
        text_out = proc.stdout
        txt_path.write_text(text_out, encoding="utf-8")
    else:
        text_out = txt_path.read_text(encoding="utf-8")

    if need_hocr:
        proc_hocr = subprocess.run(
            [tesseract_bin, str(image_path), "stdout", "-l", lang, "hocr"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        if proc_hocr.returncode != 0:
            stderr_msg = (proc_hocr.stderr or "").strip()
            raise RuntimeError(
                f"tesseract hocr failed on {image_path} (exit {proc_hocr.returncode}) with -l {lang}. "
                f"Details: {stderr_msg}"
            )
        hocr_path.write_text(proc_hocr.stdout, encoding="utf-8")

    return txt_path, text_out


def extract_chocr_leaf_text(raw_pages: Sequence[str], leaf_0based: int) -> str:
    """Extract plain text from one already-parsed `chocr` leaf."""
    if leaf_0based < 0 or leaf_0based >= len(raw_pages):
        raise IndexError(
            f"chocr leaf index {leaf_0based} out of range (0..{max(0, len(raw_pages) - 1)})."
        )
    return missal_hocr.extract_page_plain_text(raw_pages[leaf_0based])


def format_leaf_comparison(
    leaf_0based: int,
    image_path: Path,
    *,
    tess_text: Optional[str] = None,
    chocr_text: Optional[str] = None,
    mass_labels: Sequence[str] = (),
) -> str:
    """Format a readable per-leaf inspection block showing IIIF path, Tesseract text, and chOCR text."""
    lines: List[str] = [
        f"=== Leaf L{leaf_0based:04d} (IIIF ${leaf_0based + 1}) ===",
        f"Image: {image_path}",
        f"URL:   {iiif_url_for_leaf(leaf_0based)}",
    ]
    if mass_labels:
        lines.append("Masses: " + "; ".join(mass_labels))
    if tess_text is not None:
        lines.append("--- Tesseract 5 (eng+lat) ---")
        lines.append(tess_text.rstrip() or "(empty)")
    if chocr_text is not None:
        lines.append("--- Existing chOCR (ABBYY 2009) ---")
        lines.append(chocr_text.rstrip() or "(empty)")
    return "\n".join(lines)


def find_missing_dropcaps(node_id: str, field_name: str, text: str) -> List[StrictAuditFinding]:
    """Detect missing two-line ornamental drop-cap initials at the opening of English or Latin prose."""
    stripped = text.strip()
    if not stripped:
        return []
    findings: List[StrictAuditFinding] = []
    if field_name == "text":
        if _EN_MISSING_DROPCAP_RE.search(stripped) and not _EN_MISSING_DROPCAP_CI_EXCLUDE_RE.search(stripped):
            findings.append(
                StrictAuditFinding(
                    node_id=node_id,
                    field=field_name,
                    category="missing-dropcap",
                    snippet=repr(stripped[:60]),
                )
            )
    elif field_name == "latin_text":
        if _LA_MISSING_DROPCAP_RE.search(stripped):
            findings.append(
                StrictAuditFinding(
                    node_id=node_id,
                    field=field_name,
                    category="missing-dropcap",
                    snippet=repr(stripped[:60]),
                )
            )
    return findings


def find_inline_dropcap_bleed(node_id: str, field_name: str, text: str) -> List[StrictAuditFinding]:
    """Detect inline drop-cap bleed tokens (`V/`, `I/`, `i V`) and stray single-letter prose artifacts."""
    findings: List[StrictAuditFinding] = []
    seen_spans: Set[Tuple[int, int]] = set()

    def add_match(m: re.Match[str], cat: str) -> None:
        span = m.span()
        if span in seen_spans:
            return
        seen_spans.add(span)
        ctx = text[max(0, m.start() - 12) : m.end() + 12]
        findings.append(
            StrictAuditFinding(
                node_id=node_id,
                field=field_name,
                category=cat,
                snippet=repr(ctx),
            )
        )

    for m in _SLASH_DROPCAP_RE.finditer(text):
        add_match(m, "inline-dropcap-bleed")
    for m in _I_CAP_BLEED_RE.finditer(text):
        add_match(m, "inline-dropcap-bleed")

    # Skip table column references (A/B) and calendar dominical letters (K/M/Q/W).
    if node_id.startswith(("roman-missal:intro.precedence.", "roman-missal:intro.calendar.")):
        return findings

    for m in _ISOLATED_CAP_BETWEEN_LOWER_RE.finditer(text):
        add_match(m, "inline-dropcap-bleed")
    if field_name == "text":
        for m in _ISOLATED_LOWER_BETWEEN_LOWER_RE.finditer(text):
            before_letter = text[max(0, m.start(1) - 32) : m.start(1)]
            if _CLAUSE_LABEL_CTX_RE.search(before_letter):
                continue
            add_match(m, "inline-stray-letter")
    return findings


def find_body_page_8xx(
    node_id: str,
    field_name: str,
    text: str,
    *,
    division: str,
) -> List[StrictAuditFinding]:
    """Detect `page 8xx` / `p. 8xx` references in non-appendix body divisions (printed pp. 1-565)."""
    if division in NON_BODY_DIVISIONS or field_name == "latin_text":
        return []
    findings: List[StrictAuditFinding] = []
    for m in _PAGE_8XX_RE.finditer(text):
        prefix = text[max(0, m.start() - 35) : m.start()]
        if _APPENDIX_CTX_RE.search(prefix):
            continue
        ctx = text[max(0, m.start() - 15) : m.end() + 15]
        findings.append(
            StrictAuditFinding(
                node_id=node_id,
                field=field_name,
                category="body-page-8xx",
                snippet=repr(ctx),
            )
        )
    return findings


def find_reconstruction_notes(node_id: str, notes: Sequence[str]) -> List[StrictAuditFinding]:
    """Flag any node note disclosing unverified reconstruction or placeholder status."""
    findings: List[StrictAuditFinding] = []
    for note in notes:
        low = note.lower()
        for marker in RECONSTRUCTION_NOTE_MARKERS:
            if marker in low:
                findings.append(
                    StrictAuditFinding(
                        node_id=node_id,
                        field="notes",
                        category="reconstruction-note",
                        snippet=repr(note[:120]),
                    )
                )
                break
    return findings


def audit_strict_findings(division_payloads: Sequence[Dict[str, Any]]) -> List[StrictAuditFinding]:
    """Run all strict structural/drop-cap/page-range/reconstruction checks across division payloads."""
    findings: List[StrictAuditFinding] = []
    for payload in division_payloads:
        division = str(payload.get("division") or "")
        for node in payload.get("nodes", []):
            nid = str(node.get("id") or "")
            for fld in ("text", "latin_text"):
                val = node.get(fld)
                if isinstance(val, str):
                    findings.extend(find_missing_dropcaps(nid, fld, val))
                    findings.extend(find_inline_dropcap_bleed(nid, fld, val))
                    findings.extend(find_body_page_8xx(nid, fld, val, division=division))
            rubrics = node.get("rubrics")
            if isinstance(rubrics, list):
                for rub in rubrics:
                    if isinstance(rub, str):
                        findings.extend(find_inline_dropcap_bleed(nid, "rubrics", rub))
                        findings.extend(find_body_page_8xx(nid, "rubrics", rub, division=division))
            title = node.get("title")
            if isinstance(title, str):
                findings.extend(find_body_page_8xx(nid, "title", title, division=division))
            notes = node.get("notes")
            if isinstance(notes, list):
                str_notes = [n for n in notes if isinstance(n, str)]
                findings.extend(find_reconstruction_notes(nid, str_notes))
                for n_text in str_notes:
                    findings.extend(find_body_page_8xx(nid, "notes", n_text, division=division))
    return findings


def audit_strict_defects(division_payloads: Sequence[Dict[str, Any]]) -> List[str]:
    """Return formatted strict audit hit strings for integration with `ingest_roman_missal.run_ocr_audit`."""
    return [f.format_line() for f in audit_strict_findings(division_payloads)]


def _is_orthographic_equivalent(a: str, b: str) -> bool:
    return frozenset({a, b}) in _ORTHOGRAPHIC_EQUIVALENTS


def _is_plausible_ocr_swap(corpus_low: str, wash_low: str) -> bool:
    """Return True when two mismatched tokens look like a plausible OCR substitution or digit swap."""
    if corpus_low == wash_low or _is_orthographic_equivalent(corpus_low, wash_low):
        return False
    if corpus_low.isdigit() and wash_low.isdigit():
        return len(corpus_low) == len(wash_low)
    if len(corpus_low) < 2 or len(wash_low) < 2:
        return False
    if len(corpus_low) == len(wash_low):
        diffs = sum(1 for c1, c2 in zip(corpus_low, wash_low) if c1 != c2)
        if diffs <= 2:
            return True
    return difflib.SequenceMatcher(None, corpus_low, wash_low).ratio() >= 0.5


def build_washbourne_context_index(
    djvu_text: str,
) -> Tuple[Dict[Tuple[str, str, str], str], Dict[Tuple[str, str, str], str], Dict[Tuple[str, str, str], str]]:
    """
    Build unique 3-token context maps from `bwb_T5-CWQ-190_djvu.txt`:
    `(left2, left1, right1)`, `(left1, right1, right2)`, and `(left3, left2, left1)` (for digits).
    Colliding contexts with different middle tokens are marked ambiguous (`""`).
    """
    raw_tokens = _WORD_TOKEN_RE.findall(djvu_text)
    low_tokens = [t.lower() for t in raw_tokens]
    n = len(low_tokens)

    left2_right1: Dict[Tuple[str, str, str], str] = {}
    left1_right2: Dict[Tuple[str, str, str], str] = {}
    left3_digits: Dict[Tuple[str, str, str], str] = {}

    def record(table: Dict[Tuple[str, str, str], str], key: Tuple[str, str, str], val: str) -> None:
        prev = table.get(key)
        if prev is None:
            table[key] = val
        elif prev != val:
            table[key] = _AMBIGUOUS_SENTINEL

    for i in range(n):
        tok_raw = raw_tokens[i]
        tok_low = low_tokens[i]
        if i >= 2 and i + 1 < n:
            record(left2_right1, (low_tokens[i - 2], low_tokens[i - 1], low_tokens[i + 1]), tok_raw)
        if i >= 1 and i + 2 < n:
            record(left1_right2, (low_tokens[i - 1], low_tokens[i + 1], low_tokens[i + 2]), tok_raw)
        if i >= 3 and tok_low.isdigit():
            record(left3_digits, (low_tokens[i - 3], low_tokens[i - 2], low_tokens[i - 1]), tok_raw)
    return left2_right1, left1_right2, left3_digits


def diff_against_washbourne_text(
    division_payloads: Sequence[Dict[str, Any]],
    djvu_text: str,
) -> List[WashbourneDiffFinding]:
    """Cross-check corpus node prose against Washbourne 1910 OCR text using unique 3-token context frames."""
    left2_right1, left1_right2, left3_digits = build_washbourne_context_index(djvu_text)
    findings: List[WashbourneDiffFinding] = []

    for payload in division_payloads:
        for node in payload.get("nodes", []):
            nid = str(node.get("id") or "")
            for fld in ("text", "latin_text"):
                val = node.get(fld)
                if not isinstance(val, str) or not val.strip():
                    continue
                matches = list(_WORD_TOKEN_RE.finditer(val))
                low_tokens = [m.group(0).lower() for m in matches]
                n = len(matches)
                seen_idx: Set[int] = set()
                for i, m in enumerate(matches):
                    if i in seen_idx:
                        continue
                    c_raw = m.group(0)
                    c_low = low_tokens[i]
                    candidate: Optional[str] = None
                    if i >= 2 and i + 1 < n:
                        hit = left2_right1.get((low_tokens[i - 2], low_tokens[i - 1], low_tokens[i + 1]))
                        if hit:
                            candidate = hit
                    if candidate is None and i >= 1 and i + 2 < n:
                        hit = left1_right2.get((low_tokens[i - 1], low_tokens[i + 1], low_tokens[i + 2]))
                        if hit:
                            candidate = hit
                    if candidate is None and i >= 3 and c_low.isdigit():
                        hit = left3_digits.get((low_tokens[i - 3], low_tokens[i - 2], low_tokens[i - 1]))
                        if hit:
                            candidate = hit
                    if not candidate:
                        continue
                    w_low = candidate.lower()
                    if _is_plausible_ocr_swap(c_low, w_low):
                        seen_idx.add(i)
                        ctx = val[max(0, m.start() - 18) : m.end() + 18]
                        findings.append(
                            WashbourneDiffFinding(
                                node_id=nid,
                                field=fld,
                                corpus_word=c_raw,
                                washbourne_word=candidate,
                                context=ctx,
                            )
                        )
    return findings


def load_division_payloads(
    repo_root: Path,
    divisions_arg: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Load `corpus/works/roman-missal/*.json` division payloads matching `divisions_arg`."""
    work_dir = repo_root / "corpus" / "works" / WORK_SLUG
    if not work_dir.is_dir():
        raise FileNotFoundError(f"Roman Missal corpus directory not found: {work_dir}")

    if not divisions_arg or divisions_arg.strip().lower() == "all":
        paths = [p for p in sorted(work_dir.glob("*.json")) if p.name != "manifest.json"]
    else:
        raw_items = [d.strip().lower() for d in divisions_arg.split(",") if d.strip()]
        keys: List[str] = []
        for item in raw_items:
            if item == "tempora":
                expanded = ["tempora_advent_lent", "tempora_easter_pentecost"]
            elif item == "sancti":
                expanded = ["sancti_winter_spring"]
            else:
                expanded = [item]
            for k in expanded:
                if k not in DIVISION_KEY_TO_FILENAME:
                    raise ValueError(
                        f"Unsupported division {k!r}. Supported: "
                        f"{sorted(DIVISION_KEY_TO_FILENAME) + ['tempora', 'sancti', 'all']}"
                    )
                if k not in keys:
                    keys.append(k)
        paths = [work_dir / DIVISION_KEY_TO_FILENAME[k] for k in keys]
        missing = [str(p) for p in paths if not p.is_file()]
        if missing:
            raise FileNotFoundError(f"Missing requested division files: {missing}")

    return [json.loads(p.read_text(encoding="utf-8")) for p in paths]


def _build_leaf_to_masses_map(specs: Sequence[missal_sancti_spec.SanctiMassSpec]) -> Dict[int, List[str]]:
    mapping: Dict[int, List[str]] = {}
    for spec in specs:
        for ls in spec.slices:
            mapping.setdefault(ls.leaf, []).append(f"{spec.feast_date} {spec.mass_title}")
    return mapping


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Fetch/cache Roman Missal IIIF page JPEGs, run local Tesseract 5 OCR (eng+lat), "
            "and run dual-OCR / structural defect audits."
        )
    )
    parser.add_argument("--repo-root", type=Path, default=PIPELINE_DIR.parent)
    parser.add_argument("--cache-dir", type=Path, default=None)
    parser.add_argument("--source-dir", type=Path, default=None)
    parser.add_argument("--leaves", default=None, help="0-based leaf list/range, e.g. 475-496 or 483,486.")
    parser.add_argument("--sancti-slice", type=int, default=None, choices=(1, 2, 3, 4))
    parser.add_argument("--sancti-month", default=None, help="Winter-Spring Sanctoral month (11,12,01..06).")
    parser.add_argument("--skip-download", action="store_true")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--ocr", action="store_true", help="Run local Tesseract 5 OCR on requested leaves.")
    parser.add_argument("--ocr-hocr", action="store_true", help="Also cache Tesseract hOCR output (.hocr).")
    parser.add_argument("--lang", default="eng+lat", help="Tesseract language parameter (default: eng+lat).")
    parser.add_argument("--show-chocr", action="store_true", help="Print existing chOCR text alongside leaves.")
    parser.add_argument("--no-chocr", action="store_true", help="Suppress chOCR comparison output.")
    parser.add_argument("--group-by-mass", action="store_true", help="Print per-Mass grouping headers for Sanctoral queries.")
    parser.add_argument(
        "--download-washbourne-1910",
        action="store_true",
        help="Download and cache bwb_T5-CWQ-190_djvu.txt (1910 Washbourne Tesseract 5 OCR).",
    )
    parser.add_argument(
        "--washbourne-path",
        type=Path,
        default=None,
        help="Optional explicit path to cached bwb_T5-CWQ-190_djvu.txt.",
    )
    parser.add_argument(
        "--diff-washbourne",
        action="store_true",
        help="Run Washbourne 1910 token-substitution diff during --audit-divisions.",
    )
    parser.add_argument(
        "--audit-divisions",
        nargs="?",
        const="all",
        default=None,
        help="Audit corpus/works/roman-missal JSON files (optional comma-separated divisions or 'all').",
    )
    parser.add_argument("--json", action="store_true", help="Emit audit output as deterministic JSON.")
    parser.add_argument("--max-hits", type=int, default=120, help="Max findings printed per section (0 = unlimited).")
    parser.add_argument("--fail-on-hits", action="store_true", help="Exit 1 when audit reports defects.")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = _build_arg_parser()
    args = parser.parse_args(argv)

    repo_root = args.repo_root.resolve()
    cache_dir = args.cache_dir.resolve() if args.cache_dir is not None else (repo_root / ".cache" / WORK_SLUG)

    did_action = False
    washbourne_path: Optional[Path] = args.washbourne_path.resolve() if args.washbourne_path is not None else None

    if args.download_washbourne_1910:
        did_action = True
        try:
            washbourne_path = download_washbourne_1910(
                cache_dir,
                force=args.force,
                skip_download=args.skip_download,
            )
        except (FileNotFoundError, RuntimeError, OSError) as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1
        print(f"Washbourne 1910 DjVu text cached: {washbourne_path}")

    leaves: List[int] = []
    sancti_specs: List[missal_sancti_spec.SanctiMassSpec] = []
    if args.leaves is not None:
        try:
            leaves = parse_leaf_spec(args.leaves)
        except ValueError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1
    if args.sancti_slice is not None or args.sancti_month is not None:
        try:
            s_leaves, sancti_specs = resolve_sancti_leaves(
                slice_no=args.sancti_slice,
                month=args.sancti_month,
            )
        except ValueError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1
        leaves = sorted(set(leaves) | set(s_leaves))

    if leaves:
        did_action = True
        leaf_to_masses = _build_leaf_to_masses_map(sancti_specs)
        want_chocr = (args.show_chocr or args.ocr) and not args.no_chocr
        raw_pages: Optional[List[str]] = None
        if want_chocr:
            chocr_path = resolve_cached_chocr(repo_root, cache_dir=cache_dir, source_dir=args.source_dir)
            if chocr_path is not None:
                raw_pages = missal_hocr.parse_hocr_pages(chocr_path)

        leaf_images: Dict[int, Path] = {}
        leaf_tess: Dict[int, str] = {}
        leaf_chocr: Dict[int, str] = {}

        for leaf in leaves:
            try:
                img_path = fetch_iiif_page_image(
                    leaf,
                    cache_dir,
                    force=args.force,
                    skip_download=args.skip_download,
                )
            except (FileNotFoundError, RuntimeError, OSError) as exc:
                print(f"ERROR: {exc}", file=sys.stderr)
                return 1
            leaf_images[leaf] = img_path
            print(f"L{leaf:04d} (IIIF ${leaf + 1}): {img_path}")

            if args.ocr or args.ocr_hocr:
                try:
                    _, tess_text = run_tesseract_on_image(
                        img_path,
                        cache_dir,
                        leaf,
                        lang=args.lang,
                        output_hocr=args.ocr_hocr,
                        force=args.force,
                    )
                except (FileNotFoundError, RuntimeError) as exc:
                    print(f"ERROR: {exc}", file=sys.stderr)
                    return 1
                leaf_tess[leaf] = tess_text

            if want_chocr and raw_pages is not None and leaf < len(raw_pages):
                leaf_chocr[leaf] = extract_chocr_leaf_text(raw_pages, leaf)

        if args.ocr or args.ocr_hocr or args.show_chocr:
            if args.group_by_mass and sancti_specs:
                for spec in sancti_specs:
                    spec_leaves = sorted({ls.leaf for ls in spec.slices})
                    print(f"\n### {spec.feast_date} {spec.mass_id}: {spec.mass_title} (leaves {spec_leaves})")
                    for lf in spec_leaves:
                        if lf in leaf_images:
                            print(
                                format_leaf_comparison(
                                    lf,
                                    leaf_images[lf],
                                    tess_text=leaf_tess.get(lf),
                                    chocr_text=leaf_chocr.get(lf),
                                )
                            )
            else:
                for lf in leaves:
                    print()
                    print(
                        format_leaf_comparison(
                            lf,
                            leaf_images[lf],
                            tess_text=leaf_tess.get(lf),
                            chocr_text=leaf_chocr.get(lf),
                            mass_labels=leaf_to_masses.get(lf, ()),
                        )
                    )

    if args.audit_divisions is not None:
        did_action = True
        try:
            payloads = load_division_payloads(repo_root, args.audit_divisions)
        except (FileNotFoundError, ValueError) as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1

        strict_findings = audit_strict_findings(payloads)
        diff_findings: List[WashbourneDiffFinding] = []
        default_wash = cache_dir / WASHBOURNE_1910_DJVU_FILENAME
        effective_wash = washbourne_path if washbourne_path is not None else (
            default_wash if default_wash.is_file() else None
        )
        if args.diff_washbourne and effective_wash is None:
            print(
                f"ERROR: Washbourne 1910 DjVu text not found at {default_wash}. "
                "Pass --download-washbourne-1910 or --washbourne-path.",
                file=sys.stderr,
            )
            return 1
        if effective_wash is not None and effective_wash.is_file():
            djvu_text = effective_wash.read_text(encoding="utf-8", errors="replace")
            diff_findings = diff_against_washbourne_text(payloads, djvu_text)

        if args.json:
            report = {
                "strict_hit_count": len(strict_findings),
                "strict_hits": [asdict(f) for f in strict_findings],
                "washbourne_diff_count": len(diff_findings),
                "washbourne_diffs": [asdict(f) for f in diff_findings],
            }
            print(json.dumps(report, indent=2, ensure_ascii=False))
        else:
            print(f"Strict structural audit hits: {len(strict_findings)}")
            by_cat: Dict[str, int] = {}
            for f in strict_findings:
                by_cat[f.category] = by_cat.get(f.category, 0) + 1
            if by_cat:
                print("  Breakdown:", ", ".join(f"{k}={v}" for k, v in sorted(by_cat.items())))
            shown = strict_findings if args.max_hits <= 0 else strict_findings[: args.max_hits]
            for f in shown:
                print("  AUDIT:", f.format_line())
            if args.max_hits > 0 and len(strict_findings) > args.max_hits:
                print(f"  ... ({len(strict_findings) - args.max_hits} more hits omitted; pass --max-hits 0)")

            if effective_wash is not None:
                print(f"Washbourne 1910 diff hits: {len(diff_findings)}")
                shown_d = diff_findings if args.max_hits <= 0 else diff_findings[: args.max_hits]
                for df in shown_d:
                    print("  DIFF:", df.format_line())
                if args.max_hits > 0 and len(diff_findings) > args.max_hits:
                    print(f"  ... ({len(diff_findings) - args.max_hits} more diffs omitted; pass --max-hits 0)")

        if args.fail_on_hits and (strict_findings or diff_findings):
            return 1

    if not did_action:
        parser.print_help()
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
