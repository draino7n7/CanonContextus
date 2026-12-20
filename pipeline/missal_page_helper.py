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
import missal_sancti_summer_spec  # noqa: E402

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
    "sancti_summer_autumn": "05_Proper-of-the-Saints-Summer-Autumn.json",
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
    r"RAISE\s+the\s+Lord\b|"
    r"WILL\s+[a-z]"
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

# New line-wrap and punctuation OCR-glitch checks (Issue #59 review hardening).
_REPEATED_WORD_RE = re.compile(r"\b([A-Za-z]{3,})\s+\1\b")
_REPEATED_SHORT_EN_WORD_RE = re.compile(
    r"\b(my|be|to|of|in|is|it|we|he|by|on|at|or|as|an|us|up|so|no|do|go)\s+\1\b",
    re.IGNORECASE,
)
_REPEATED_I_I_RE = re.compile(r"\bI\s+I\b")
_REPEATED_ALLELUIA_PAIR_RE = re.compile(r"\b(alleluia,\s*alleluia\.?)\s+\1", re.IGNORECASE)
_PREFIX_DUP_RE = re.compile(r"\b([A-Za-z]{2,4})\s+\1([a-z]{3,})\b")
_PERIOD_LOWER_RE = re.compile(r"\b([A-Za-z]{2,})\.\s+([a-z]{2,})\b")
_MID_SENTENCE_THROUGH_ETC_RE = re.compile(r"Through &c\.\s+[a-z]")
_COMMA_MISSING_SPACE_RE = re.compile(r"[A-Za-z],[A-Za-z]")
_MID_SENTENCE_80_RE = re.compile(r"\b80\s+[a-z]")
_HYPHENATED_PAIR_RE = re.compile(r"\b([A-Za-z]+)-([A-Za-z]+)\b")
_HYPHEN_SPACE_RE = re.compile(r"\b([A-Za-z]{2,})-\s+([a-z]{2,})\b")
_PERIOD_CAP_MISSING_SPACE_RE = re.compile(r"[a-z]{2,}\.[A-Z][a-z]")
_BOUNDARY_WORD_RE = re.compile(r"[A-Za-z0-9']+")
_ROMAN_FOLIO_TOKEN_RE = re.compile(r"^[ivxlcdm]+[a-h]?$", re.IGNORECASE)
_DIACRITIC_OCR_GARBAGE_RE = re.compile(r"[äöüÄÖÜ¢¶éèêëàâïîôùûç]")
_GULF_DATE_RE = re.compile(r"\bgulf\s+\d{1,2}\b", re.IGNORECASE)
_STRAY_PAGE_LETTER_RE = re.compile(r"(?:^|[.,;:\s\]])([b-z])\s+(\d{2,3})\b")
_LEAKED_PRAYER_RUBRIC_RE = re.compile(r"(?:^['\"]?[A-Za-z]+,\s+beseech\s+Thee\b|\bbeseech\s+Thee,\s+O\s+[a-z])")
_ORDINAL_TOKEN_RE = re.compile(r"\b(\d+)(st|nd|rd|th)\b", re.IGNORECASE)
_DOUBLE_TERM_PUNCT_RE = re.compile(r"\.!|\.\?")
_DANGLING_END_WORD_RE = re.compile(r"\b(?:the|a|an|of|in|to|and|or|for|with|from|by|as|at)$", re.IGNORECASE)
_VALID_TERM_PUNCT_RE = re.compile(r"[.?!:)\]]['\"\u201d\u2019]*$")
_UNMATCHED_QUOTE_START_RE = re.compile(r"(?:^|[.?!:]\s+)(['\"])([A-Za-z])")
_MID_SENTENCE_ALLCAPS_BLEED_RE = re.compile(r"\b[A-Za-z][a-z]+[:;,]?\s+([A-Z]{1,3})\s+[a-z]{2,}\b")
_ALLOWED_MID_ALLCAPS: frozenset[str] = frozenset(
    {
        "I", "O", "A", "II", "III", "IV", "VI", "VII", "VIII", "IX", "XI", "XII",
        "DR", "ST", "SS", "NO", "PS", "CH", "CL",
    }
)
_SANCTI_SHORT_DROPCAP_RE = re.compile(
    r"^(?:O\s+Thou,\s+(?:we|in\s+Thy|graciously|mercifully|beseech)\b|E,\s+who\b)"
)
_STRAY_DOUBLE_QUOTE_RE = re.compile(r"''|'\"|\"'")
_EMPTY_PARENS_DROPCAP_RE = re.compile(r"\(\)\s*[A-Z]")
_MISSING_AMPERSAND_ETC_RE = re.compile(r"\s+c\.(?:\s|$)")
_OCR_TYPO_EN_WORD_RE = re.compile(r"\b(?:ihe|im|ie)\b")
_SPACE_AFTER_OPEN_QUOTE_RE = re.compile(r"(?:^|[\s(])'\s+[A-Za-z]")
_PRE_SUMMER_SANCTI_ID_RE = re.compile(r":sancti\.(?:11|12|0[1-6])_")

_ALLOWED_REPEATED_WORDS: frozenset[str] = frozenset(
    {"that", "deus", "domine", "alleluia", "holy", "sanctus", "lord", "amen"}
)
_SHORT_FUNCTION_WORDS: frozenset[str] = frozenset(
    {
        "or", "no", "in", "an", "he", "be", "as", "me", "of", "se", "ad", "and",
        "for", "to", "you", "by", "at", "is", "it", "my", "on", "so", "up", "we",
        "ex", "ut", "if", "do", "go", "us",
    }
)
_ALLOWED_PERIOD_LOWER_ABBREVS: frozenset[str] = frozenset(
    {
        "viz", "etc", "cf", "ib", "ibid", "seq", "sq", "sqq", "ff", "vv", "pp",
        "ch", "chap", "fol", "vs", "no", "nos", "jan", "feb", "mar", "apr", "aug",
        "sept", "oct", "nov", "dec", "st", "ss", "ps", "bl", "mart", "conf", "virg",
        "comm", "commem", "com", "offert", "grad", "allel", "epist", "introit",
        "coll", "secr", "pref", "suppl", "sun", "mon", "tue", "wed", "thu", "fri",
        "sat", "ap", "ev", "evang", "nat", "epiph", "pent", "adv", "ab", "arch",
        "archang", "bapt", "mm", "exod", "eccl", "ecclus", "prov", "cant", "gen", "lev",
        "num", "deut", "jos", "jud", "reg", "esd", "tob", "est", "isa", "jer",
        "bar", "ezech", "dan", "os", "hab", "agg", "zach", "mal", "mach", "matt",
        "luc", "joan", "act", "rom", "cor", "gal", "eph", "phil", "col", "thess",
        "tim", "tit", "philem", "heb", "jac", "pet", "apoc", "ant", "anth", "vers",
        "resp", "rubr", "dir", "cl", "vol", "sec", "art", "par", "excl", "exclus",
        "incl", "prop", "ord", "cal", "lit", "lat", "eng", "gr", "oct", "vig", "fer",
        "dom", "serm", "tract", "ep", "pcom", "postcom", "bened", "req", "def",
        "vot", "miss", "brev", "cent", "al", "scil", "ut", "ref", "abp", "bp",
        "card", "fr", "rev", "msgr", "pr", "prof", "ed", "trans", "comp", "pt",
        "pts", "fig", "tab", "cap", "ver", "lib", "tom", "pagg", "lin", "cols",
        "qq", "ex", "ad", "op", "cit", "loc", "sup", "inf", "ms", "mss", "ven",
        "sr", "br", "dr", "mr", "mrs",
    }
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
    Resolve a Sanctoral slice (`1..9`) and/or calendar month
    (`11`, `12`, `01`..`11`) to sorted unique 0-based `chocr` leaf indices and
    matching `SanctiMassSpec` records from `missal_sancti_spec` / `missal_sancti_summer_spec`.
    """
    if slice_no is None and month is None:
        raise ValueError("Provide at least one of slice_no or month.")
    norm_month: Optional[str] = normalize_month(month) if month is not None else None
    if slice_no is not None:
        if slice_no not in (1, 2, 3, 4, 5, 6, 7, 8, 9):
            raise ValueError(f"Sanctoral slice must be 1 to 9, got {slice_no!r}.")
        months_filter = (norm_month,) if norm_month is not None else None
        if slice_no <= 4:
            specs = list(missal_sancti_spec.specs_for_slice(slice_no, months=months_filter))
        else:
            specs = list(missal_sancti_summer_spec.specs_for_slice(slice_no, months=months_filter))
    else:
        assert norm_month is not None
        all_specs = (
            *missal_sancti_spec.SANCTI_WINTER_SPRING_SPECS,
            *missal_sancti_summer_spec.SANCTI_SUMMER_AUTUMN_SPECS,
        )
        specs = [s for s in all_specs if s.feast_date[:2] == norm_month]
    if not specs:
        raise ValueError(
            f"No Sanctoral specs matched slice={slice_no!r}, month={norm_month!r}. "
            "Available months: 01..12."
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


def find_repeated_words(node_id: str, field_name: str, text: str) -> List[StrictAuditFinding]:
    """Detect duplicated adjacent words (`Their Their`, `my my`), duplicated Alleluia pairs, and line-wrap prefix dups (`sub substance`, `ap appearance`)."""
    findings: List[StrictAuditFinding] = []
    is_latin = field_name in ("latin_text", "latin_incipit")
    for m in _REPEATED_WORD_RE.finditer(text):
        word_low = m.group(1).lower()
        if word_low in _ALLOWED_REPEATED_WORDS:
            continue
        ctx = text[max(0, m.start() - 12) : m.end() + 12]
        findings.append(
            StrictAuditFinding(
                node_id=node_id,
                field=field_name,
                category="repeated-word",
                snippet=repr(ctx),
            )
        )
    if not is_latin:
        for m in _REPEATED_SHORT_EN_WORD_RE.finditer(text):
            ctx = text[max(0, m.start() - 12) : m.end() + 12]
            findings.append(
                StrictAuditFinding(
                    node_id=node_id,
                    field=field_name,
                    category="repeated-word",
                    snippet=repr(ctx),
                )
            )
        for m in _REPEATED_I_I_RE.finditer(text):
            ctx = text[max(0, m.start() - 12) : m.end() + 12]
            findings.append(
                StrictAuditFinding(
                    node_id=node_id,
                    field=field_name,
                    category="repeated-word",
                    snippet=repr(ctx),
                )
            )
    for m in _REPEATED_ALLELUIA_PAIR_RE.finditer(text):
        ctx = text[max(0, m.start() - 12) : m.end() + 12]
        findings.append(
            StrictAuditFinding(
                node_id=node_id,
                field=field_name,
                category="repeated-word",
                snippet=repr(ctx),
            )
        )
    for m in _PREFIX_DUP_RE.finditer(text):
        prefix_low = m.group(1).lower()
        if prefix_low in _SHORT_FUNCTION_WORDS:
            continue
        if prefix_low == "de" and is_latin:
            continue
        ctx = text[max(0, m.start() - 12) : m.end() + 12]
        findings.append(
            StrictAuditFinding(
                node_id=node_id,
                field=field_name,
                category="prefix-duplication",
                snippet=repr(ctx),
            )
        )
    return findings


def find_period_lowercase(node_id: str, field_name: str, text: str) -> List[StrictAuditFinding]:
    """Detect a period followed by a space and lowercase word outside valid abbreviations (`like. wise`, `Matthew. and`)."""
    findings: List[StrictAuditFinding] = []
    for m in _PERIOD_LOWER_RE.finditer(text):
        w1 = m.group(1).lower()
        if w1 in _ALLOWED_PERIOD_LOWER_ABBREVS:
            continue
        if len(w1) <= 3 and w1.endswith("s") and w1[:-1] in _ALLOWED_PERIOD_LOWER_ABBREVS:
            continue
        if text[max(0, m.start() - 2) : m.start()].endswith("."):
            continue
        ctx = text[max(0, m.start() - 12) : m.end() + 12]
        findings.append(
            StrictAuditFinding(
                node_id=node_id,
                field=field_name,
                category="period-lowercase",
                snippet=repr(ctx),
            )
        )
    return findings


def find_mid_sentence_through_etc(
    node_id: str,
    field_name: str,
    text: str,
) -> List[StrictAuditFinding]:
    """Detect mid-sentence `Through &c.` followed by lowercase prose (`Through &c. to rejoice`)."""
    findings: List[StrictAuditFinding] = []
    for m in _MID_SENTENCE_THROUGH_ETC_RE.finditer(text):
        ctx = text[max(0, m.start() - 12) : m.end() + 12]
        findings.append(
            StrictAuditFinding(
                node_id=node_id,
                field=field_name,
                category="mid-sentence-through-etc",
                snippet=repr(ctx),
            )
        )
    return findings


def find_comma_missing_space(node_id: str, field_name: str, text: str) -> List[StrictAuditFinding]:
    """Detect a missing space after a comma between ASCII letters (`nostri,in`)."""
    findings: List[StrictAuditFinding] = []
    for m in _COMMA_MISSING_SPACE_RE.finditer(text):
        ctx = text[max(0, m.start() - 12) : m.end() + 12]
        findings.append(
            StrictAuditFinding(
                node_id=node_id,
                field=field_name,
                category="comma-missing-space",
                snippet=repr(ctx),
            )
        )
    return findings


def find_mid_sentence_80(node_id: str, field_name: str, text: str) -> List[StrictAuditFinding]:
    """Detect OCR `80` standing for `so` before a lowercase word (`80 to follow`)."""
    findings: List[StrictAuditFinding] = []
    for m in _MID_SENTENCE_80_RE.finditer(text):
        ctx = text[max(0, m.start() - 12) : m.end() + 12]
        findings.append(
            StrictAuditFinding(
                node_id=node_id,
                field=field_name,
                category="mid-sentence-80",
                snippet=repr(ctx),
            )
        )
    return findings


def find_invalid_hyphenated_tokens(
    node_id: str,
    field_name: str,
    text: str,
    *,
    en_vocab: Set[str],
    la_vocab: Set[str],
    ordo_la_vocab: Optional[Set[str]] = None,
    embedded_la_vocab: Optional[Set[str]] = None,
) -> List[StrictAuditFinding]:
    """Detect hyphenated OCR fragments whose constituent parts are absent from the field lexicon (`cap-es`)."""
    findings: List[StrictAuditFinding] = []
    is_latin = field_name in ("latin_text", "latin_incipit")
    is_ordo = node_id.startswith("roman-missal:ordo.")
    if is_latin:
        vocab: Set[str] = ordo_la_vocab if (is_ordo and ordo_la_vocab is not None) else la_vocab
    else:
        vocab = en_vocab | (embedded_la_vocab or set())
    for m in _HYPHENATED_PAIR_RE.finditer(text):
        p1, p2 = m.group(1).lower(), m.group(2).lower()
        if _ROMAN_FOLIO_TOKEN_RE.fullmatch(p1) and _ROMAN_FOLIO_TOKEN_RE.fullmatch(p2):
            continue
        if p1 not in vocab or p2 not in vocab:
            ctx = text[max(0, m.start() - 12) : m.end() + 12]
            findings.append(
                StrictAuditFinding(
                    node_id=node_id,
                    field=field_name,
                    category="invalid-hyphen",
                    snippet=repr(ctx),
                )
            )
    return findings


def find_hyphen_space_breaks(
    node_id: str,
    field_name: str,
    text: str,
    *,
    en_vocab: Set[str],
    la_vocab: Set[str],
    ordo_la_vocab: Optional[Set[str]] = None,
    embedded_la_vocab: Optional[Set[str]] = None,
) -> List[StrictAuditFinding]:
    """Detect broken line-wrap hyphen+space pairs (`de- lighting`, `Do- minus`) whose joined form is a valid word."""
    findings: List[StrictAuditFinding] = []
    is_latin = field_name in ("latin_text", "latin_incipit")
    is_ordo = node_id.startswith("roman-missal:ordo.")
    if is_latin:
        vocab: Set[str] = ordo_la_vocab if (is_ordo and ordo_la_vocab is not None) else la_vocab
    else:
        vocab = en_vocab | (embedded_la_vocab or set())
    for m in _HYPHEN_SPACE_RE.finditer(text):
        joined = (m.group(1) + m.group(2)).lower()
        if joined in vocab:
            ctx = text[max(0, m.start() - 12) : m.end() + 12]
            findings.append(
                StrictAuditFinding(
                    node_id=node_id,
                    field=field_name,
                    category="broken-hyphen-space",
                    snippet=repr(ctx),
                )
            )
    return findings


def find_period_capital_missing_space(
    node_id: str,
    field_name: str,
    text: str,
) -> List[StrictAuditFinding]:
    """Detect missing space after a period before a capitalized word (`Alleluia.Ye`, `meus.Me`)."""
    findings: List[StrictAuditFinding] = []
    for m in _PERIOD_CAP_MISSING_SPACE_RE.finditer(text):
        ctx = text[max(0, m.start() - 12) : m.end() + 12]
        findings.append(
            StrictAuditFinding(
                node_id=node_id,
                field=field_name,
                category="period-capital-missing-space",
                snippet=repr(ctx),
            )
        )
    return findings


def find_ocr_garbage(
    node_id: str,
    field_name: str,
    text: str,
) -> List[StrictAuditFinding]:
    """Detect OCR garbage tokens (`gulf 26`, umlauts/diacritics/`¢`/`¶`, `e 316.`, leaked prayer rubrics)."""
    findings: List[StrictAuditFinding] = []
    for m in _DIACRITIC_OCR_GARBAGE_RE.finditer(text):
        ctx = text[max(0, m.start() - 12) : m.end() + 12]
        findings.append(StrictAuditFinding(node_id, field_name, "ocr-diacritic-garbage", repr(ctx)))
    for m in _GULF_DATE_RE.finditer(text):
        ctx = text[max(0, m.start() - 12) : m.end() + 12]
        findings.append(StrictAuditFinding(node_id, field_name, "ocr-gulf-date", repr(ctx)))
    for m in _STRAY_PAGE_LETTER_RE.finditer(text):
        letter = m.group(1)
        if letter in {"p", "v", "c", "n", "f", "s", "l", "i", "x"}:
            continue
        if letter == "e" and m.start() >= 2 and text[max(0, m.start() - 2) : m.start() + 1].endswith("i."):
            continue
        ctx = text[max(0, m.start() - 8) : m.end() + 8]
        findings.append(StrictAuditFinding(node_id, field_name, "stray-page-letter", repr(ctx)))
    if field_name == "rubrics":
        for m in _LEAKED_PRAYER_RUBRIC_RE.finditer(text):
            ctx = text[max(0, m.start() - 8) : m.end() + 20]
            findings.append(StrictAuditFinding(node_id, field_name, "leaked-prayer-rubric", repr(ctx)))
    return findings


def find_bad_ordinals(
    node_id: str,
    field_name: str,
    text: str,
) -> List[StrictAuditFinding]:
    """Detect impossible ordinal suffixes such as `8rd`, `8nd`, `8st`, `1th`, `2th`, `3th`."""
    findings: List[StrictAuditFinding] = []
    for m in _ORDINAL_TOKEN_RE.finditer(text):
        num = int(m.group(1))
        suf = m.group(2).lower()
        expected = "th" if 11 <= (num % 100) <= 13 else {1: "st", 2: "nd", 3: "rd"}.get(num % 10, "th")
        if suf != expected:
            ctx = text[max(0, m.start() - 10) : m.end() + 10]
            findings.append(StrictAuditFinding(node_id, field_name, "bad-ordinal", repr(ctx)))
    return findings


def find_sancti_ocr_typos(
    node_id: str,
    field_name: str,
    text: str,
) -> List[StrictAuditFinding]:
    """Detect dropped-initial and punctuation OCR typos (`O Thou`, `E, who`, `() LORD`, `Ghost c.`, stray `\"`/`''`, `ihe`/`im`/`ie`, `' word`)."""
    findings: List[StrictAuditFinding] = []
    is_latin = field_name in ("latin_text", "latin_incipit")
    stripped = text.strip()
    if field_name == "text" and _SANCTI_SHORT_DROPCAP_RE.search(stripped):
        findings.append(StrictAuditFinding(node_id, field_name, "missing-dropcap", repr(stripped[:60])))
    for m in _EMPTY_PARENS_DROPCAP_RE.finditer(text):
        ctx = text[max(0, m.start() - 8) : m.end() + 12]
        findings.append(StrictAuditFinding(node_id, field_name, "empty-parens-dropcap", repr(ctx)))
    for m in _MISSING_AMPERSAND_ETC_RE.finditer(text):
        ctx = text[max(0, m.start() - 12) : m.end() + 8]
        findings.append(StrictAuditFinding(node_id, field_name, "missing-ampersand-etc", repr(ctx)))
    for m in _STRAY_DOUBLE_QUOTE_RE.finditer(text):
        ctx = text[max(0, m.start() - 12) : m.end() + 16]
        findings.append(StrictAuditFinding(node_id, field_name, "stray-double-quote", repr(ctx)))
    if '"' in text and (field_name != "rubrics" or text.count('"') % 2 == 1):
        idx = text.find('"')
        ctx = text[max(0, idx - 12) : idx + 16]
        findings.append(StrictAuditFinding(node_id, field_name, "stray-double-quote", repr(ctx)))
    if not is_latin:
        for m in _OCR_TYPO_EN_WORD_RE.finditer(text):
            ctx = text[max(0, m.start() - 12) : m.end() + 12]
            findings.append(StrictAuditFinding(node_id, field_name, "ocr-typo-word", repr(ctx)))
        for m in _SPACE_AFTER_OPEN_QUOTE_RE.finditer(text):
            ctx = text[max(0, m.start() - 8) : m.end() + 14]
            findings.append(StrictAuditFinding(node_id, field_name, "space-after-open-quote", repr(ctx)))
    return findings


def find_lowercase_start(
    node_id: str,
    field_name: str,
    text: str,
    *,
    is_reference: bool = False,
) -> List[StrictAuditFinding]:
    """Flag non-reference `text` or `latin_text` (and `mass_reference` nodes) beginning with a lowercase letter."""
    if is_reference or field_name not in ("text", "latin_text"):
        return []
    stripped = text.strip()
    if stripped and stripped[0].islower():
        return [StrictAuditFinding(node_id, field_name, "lowercase-start", repr(stripped[:50]))]
    return []


def find_unmatched_leading_quote(
    node_id: str,
    field_name: str,
    text: str,
) -> List[StrictAuditFinding]:
    """Flag strings or sentences starting with `'` or `\"` before a letter when no matching closing quote appears."""
    findings: List[StrictAuditFinding] = []
    for m in _UNMATCHED_QUOTE_START_RE.finditer(text):
        q = m.group(1)
        rest = text[m.start(2) :]
        if q not in rest:
            ctx = text[max(0, m.start() - 8) : m.end() + 35]
            findings.append(StrictAuditFinding(node_id, field_name, "unmatched-leading-quote", repr(ctx)))
    return findings


def find_truncated_or_dangling(
    node_id: str,
    field_name: str,
    text: str,
    *,
    is_reference: bool = False,
) -> List[StrictAuditFinding]:
    """Flag non-reference prose or rubrics lacking valid terminal punctuation or ending on a dangling word."""
    if is_reference:
        return []
    stripped = text.strip()
    if not stripped:
        return []
    findings: List[StrictAuditFinding] = []
    if _DANGLING_END_WORD_RE.search(stripped):
        findings.append(StrictAuditFinding(node_id, field_name, "dangling-ending", repr(stripped[-50:])))
    elif not _VALID_TERM_PUNCT_RE.search(stripped):
        findings.append(StrictAuditFinding(node_id, field_name, "missing-terminal-punct", repr(stripped[-50:])))
    return findings


def find_mid_sentence_allcaps_bleed(
    node_id: str,
    field_name: str,
    text: str,
) -> List[StrictAuditFinding]:
    """Flag mid-sentence 1-to-3-letter all-caps drop-cap bleed words (`Sanctifier BE and`, `people: R that`)."""
    findings: List[StrictAuditFinding] = []
    for m in _MID_SENTENCE_ALLCAPS_BLEED_RE.finditer(text):
        tok = m.group(1)
        if tok in _ALLOWED_MID_ALLCAPS:
            continue
        ctx = text[max(0, m.start() - 8) : m.end() + 8]
        findings.append(StrictAuditFinding(node_id, field_name, "mid-allcaps-bleed", repr(ctx)))
    return findings


def find_double_terminal_punct(
    node_id: str,
    field_name: str,
    text: str,
) -> List[StrictAuditFinding]:
    """Flag malformed `.!` or `.?` sequences such as `justo.!`."""
    findings: List[StrictAuditFinding] = []
    for m in _DOUBLE_TERM_PUNCT_RE.finditer(text):
        ctx = text[max(0, m.start() - 16) : m.end() + 8]
        findings.append(StrictAuditFinding(node_id, field_name, "double-terminal-punct", repr(ctx)))
    return findings


def find_adjacent_boundary_duplications(
    nodes: Sequence[Dict[str, Any]],
    *,
    fields: Sequence[str] = ("text", "latin_text"),
    min_words: int = 6,
    max_window: int = 40,
) -> List[StrictAuditFinding]:
    """Detect when a node's leading `min_words`+ tokens duplicate the immediately preceding node's trailing tokens in the same `mass_id`."""
    findings: List[StrictAuditFinding] = []
    prev_by_mass: Dict[str, Dict[str, Tuple[str, List[str]]]] = {}
    for node in nodes:
        nid = str(node.get("id") or "")
        mid = str(node.get("mass_id") or "")
        mass_prev = prev_by_mass.setdefault(mid, {})
        for fld in fields:
            val = node.get(fld)
            if not isinstance(val, str) or not val.strip():
                continue
            curr_words = [w.lower() for w in _BOUNDARY_WORD_RE.findall(val)]
            prev_entry = mass_prev.get(fld)
            if prev_entry is not None and len(curr_words) >= min_words:
                prev_nid, prev_words = prev_entry
                if len(prev_words) >= min_words:
                    upper = min(max_window, len(prev_words), len(curr_words))
                    for k in range(upper, min_words - 1, -1):
                        if prev_words[-k:] == curr_words[:k]:
                            overlap = " ".join(curr_words[:k])
                            findings.append(
                                StrictAuditFinding(
                                    node_id=nid,
                                    field=fld,
                                    category="boundary-duplication",
                                    snippet=f"repeats {k} words from {prev_nid}: {overlap!r}",
                                )
                            )
                            break
            mass_prev[fld] = (nid, curr_words)
    return findings


def load_missal_audit_vocabs(
    repo_root: Path,
) -> Tuple[Set[str], Set[str], Set[str], Set[str]]:
    """Build `(en_vocab, la_vocab, ordo_la_vocab, embedded_la_vocab)` from `missal_lexicon` and public-domain corpus works."""
    import missal_lexicon  # noqa: E402

    en_vocab: Set[str] = set(missal_lexicon.MISSAL_ENGLISH_WORDS)
    for work_dir_name in ("douay-rheims", "catechism-of-trent", "baltimore-catechism"):
        wdir = repo_root / "corpus" / "works" / work_dir_name
        if not wdir.is_dir():
            continue
        for jp in wdir.glob("*.json"):
            if jp.name == "manifest.json":
                continue
            raw_j = json.loads(jp.read_text(encoding="utf-8"))
            items = list(raw_j.get("nodes", []))
            if isinstance(raw_j.get("chapters"), dict):
                for ch in raw_j["chapters"].values():
                    if isinstance(ch, dict):
                        items.extend(ch.values())
            for it in items:
                if not isinstance(it, dict):
                    continue
                for fld in ("text", "title", "question"):
                    val = it.get(fld)
                    if isinstance(val, str):
                        for tok in re.findall(r"[A-Za-z]+", val):
                            en_vocab.add(tok.lower())
    la_vocab: Set[str] = set(missal_lexicon.MISSAL_LATIN_WORDS)
    ordo_la_vocab: Set[str] = la_vocab | set(missal_lexicon.ORDO_LATIN_EMBEDDED_ENGLISH_RUBRICS)
    embedded_la_vocab: Set[str] = set(missal_lexicon.ENGLISH_EMBEDDED_LATIN_RUBRICS)
    return en_vocab, la_vocab, ordo_la_vocab, embedded_la_vocab


def audit_strict_findings(
    division_payloads: Sequence[Dict[str, Any]],
    *,
    include_earlier_ocr_glitches: bool = False,
    en_vocab: Optional[Set[str]] = None,
    la_vocab: Optional[Set[str]] = None,
    ordo_la_vocab: Optional[Set[str]] = None,
    embedded_la_vocab: Optional[Set[str]] = None,
) -> List[StrictAuditFinding]:
    """Run all strict structural/drop-cap/page-range/reconstruction and OCR-glitch checks across division payloads.

    `mid-sentence-80` and `invalid-hyphen` (when vocabularies are supplied) run across all divisions.
    `repeated-word`, `prefix-duplication`, `period-lowercase`, `mid-sentence-through-etc`,
    `comma-missing-space`, `period-capital-missing-space`, `broken-hyphen-space` (when
    vocabularies are supplied), and `boundary-duplication` run on `division == "sancti"` by
    default, and across all divisions when `include_earlier_ocr_glitches=True`.
    """
    findings: List[StrictAuditFinding] = []
    check_hyphens = en_vocab is not None and la_vocab is not None
    for payload in division_payloads:
        division = str(payload.get("division") or "")
        check_punct_glitches = include_earlier_ocr_glitches or division == "sancti"
        div_nodes = payload.get("nodes", [])
        if check_punct_glitches:
            findings.extend(find_adjacent_boundary_duplications(div_nodes))
        for node in div_nodes:
            nid = str(node.get("id") or "")
            is_mass_ref = nid.endswith(".mass_reference")
            is_ref = str(node.get("title") or "").endswith("(Reference)") or is_mass_ref
            check_sancti_strict = include_earlier_ocr_glitches or (
                division == "sancti" and not _PRE_SUMMER_SANCTI_ID_RE.search(nid)
            )
            for fld in ("text", "latin_text"):
                val = node.get(fld)
                if isinstance(val, str):
                    findings.extend(find_missing_dropcaps(nid, fld, val))
                    findings.extend(find_inline_dropcap_bleed(nid, fld, val))
                    findings.extend(find_body_page_8xx(nid, fld, val, division=division))
                    findings.extend(find_mid_sentence_80(nid, fld, val))
                    findings.extend(find_ocr_garbage(nid, fld, val))
                    if check_hyphens:
                        assert en_vocab is not None and la_vocab is not None
                        findings.extend(
                            find_invalid_hyphenated_tokens(
                                nid,
                                fld,
                                val,
                                en_vocab=en_vocab,
                                la_vocab=la_vocab,
                                ordo_la_vocab=ordo_la_vocab,
                                embedded_la_vocab=embedded_la_vocab,
                            )
                        )
                    if check_punct_glitches:
                        findings.extend(find_repeated_words(nid, fld, val))
                        findings.extend(find_period_lowercase(nid, fld, val))
                        if fld == "text":
                            findings.extend(find_mid_sentence_through_etc(nid, fld, val))
                        findings.extend(find_comma_missing_space(nid, fld, val))
                        findings.extend(find_period_capital_missing_space(nid, fld, val))
                        findings.extend(find_bad_ordinals(nid, fld, val))
                        findings.extend(find_sancti_ocr_typos(nid, fld, val))
                        findings.extend(
                            find_lowercase_start(nid, fld, val, is_reference=(is_ref and not is_mass_ref))
                        )
                        findings.extend(find_unmatched_leading_quote(nid, fld, val))
                        findings.extend(find_mid_sentence_allcaps_bleed(nid, fld, val))
                        findings.extend(find_double_terminal_punct(nid, fld, val))
                        if check_sancti_strict:
                            findings.extend(find_truncated_or_dangling(nid, fld, val, is_reference=is_ref))
                        if check_hyphens:
                            assert en_vocab is not None and la_vocab is not None
                            findings.extend(
                                find_hyphen_space_breaks(
                                    nid,
                                    fld,
                                    val,
                                    en_vocab=en_vocab,
                                    la_vocab=la_vocab,
                                    ordo_la_vocab=ordo_la_vocab,
                                    embedded_la_vocab=embedded_la_vocab,
                                )
                            )
            incipit = node.get("latin_incipit")
            if isinstance(incipit, str):
                findings.extend(find_mid_sentence_80(nid, "latin_incipit", incipit))
                findings.extend(find_ocr_garbage(nid, "latin_incipit", incipit))
                if check_punct_glitches:
                    findings.extend(find_repeated_words(nid, "latin_incipit", incipit))
                    findings.extend(find_period_lowercase(nid, "latin_incipit", incipit))
                    findings.extend(find_comma_missing_space(nid, "latin_incipit", incipit))
                    findings.extend(find_period_capital_missing_space(nid, "latin_incipit", incipit))
                    findings.extend(find_double_terminal_punct(nid, "latin_incipit", incipit))
                    if check_hyphens:
                        assert en_vocab is not None and la_vocab is not None
                        findings.extend(
                            find_hyphen_space_breaks(
                                nid,
                                "latin_incipit",
                                incipit,
                                en_vocab=en_vocab,
                                la_vocab=la_vocab,
                                ordo_la_vocab=ordo_la_vocab,
                                embedded_la_vocab=embedded_la_vocab,
                            )
                        )
            rubrics = node.get("rubrics")
            if isinstance(rubrics, list):
                for rub in rubrics:
                    if isinstance(rub, str):
                        findings.extend(find_inline_dropcap_bleed(nid, "rubrics", rub))
                        findings.extend(find_body_page_8xx(nid, "rubrics", rub, division=division))
                        findings.extend(find_mid_sentence_80(nid, "rubrics", rub))
                        findings.extend(find_ocr_garbage(nid, "rubrics", rub))
                        if check_hyphens:
                            assert en_vocab is not None and la_vocab is not None
                            findings.extend(
                                find_invalid_hyphenated_tokens(
                                    nid,
                                    "rubrics",
                                    rub,
                                    en_vocab=en_vocab,
                                    la_vocab=la_vocab,
                                    ordo_la_vocab=ordo_la_vocab,
                                    embedded_la_vocab=embedded_la_vocab,
                                )
                            )
                        if check_punct_glitches:
                            findings.extend(find_repeated_words(nid, "rubrics", rub))
                            findings.extend(find_period_lowercase(nid, "rubrics", rub))
                            findings.extend(find_mid_sentence_through_etc(nid, "rubrics", rub))
                            findings.extend(find_comma_missing_space(nid, "rubrics", rub))
                            findings.extend(find_period_capital_missing_space(nid, "rubrics", rub))
                            findings.extend(find_bad_ordinals(nid, "rubrics", rub))
                            findings.extend(find_sancti_ocr_typos(nid, "rubrics", rub))
                            findings.extend(find_unmatched_leading_quote(nid, "rubrics", rub))
                            findings.extend(find_mid_sentence_allcaps_bleed(nid, "rubrics", rub))
                            findings.extend(find_double_terminal_punct(nid, "rubrics", rub))
                            if check_sancti_strict:
                                findings.extend(find_truncated_or_dangling(nid, "rubrics", rub, is_reference=False))
                            if check_hyphens:
                                assert en_vocab is not None and la_vocab is not None
                                findings.extend(
                                    find_hyphen_space_breaks(
                                        nid,
                                        "rubrics",
                                        rub,
                                        en_vocab=en_vocab,
                                        la_vocab=la_vocab,
                                        ordo_la_vocab=ordo_la_vocab,
                                        embedded_la_vocab=embedded_la_vocab,
                                    )
                                )
            title = node.get("title")
            if isinstance(title, str):
                findings.extend(find_body_page_8xx(nid, "title", title, division=division))
            notes = node.get("notes")
            if isinstance(notes, list):
                str_notes = [n for n in notes if isinstance(n, str)]
                findings.extend(find_reconstruction_notes(nid, str_notes))
                for n_text in str_notes:
                    findings.extend(find_body_page_8xx(nid, "notes", n_text, division=division))
                    findings.extend(find_mid_sentence_80(nid, "notes", n_text))
                    if check_hyphens:
                        assert en_vocab is not None and la_vocab is not None
                        findings.extend(
                            find_invalid_hyphenated_tokens(
                                nid,
                                "notes",
                                n_text,
                                en_vocab=en_vocab,
                                la_vocab=la_vocab,
                                ordo_la_vocab=ordo_la_vocab,
                                embedded_la_vocab=embedded_la_vocab,
                            )
                        )
                    if check_punct_glitches:
                        findings.extend(find_repeated_words(nid, "notes", n_text))
                        findings.extend(find_period_lowercase(nid, "notes", n_text))
                        findings.extend(find_mid_sentence_through_etc(nid, "notes", n_text))
                        findings.extend(find_comma_missing_space(nid, "notes", n_text))
    return findings


def audit_strict_defects(
    division_payloads: Sequence[Dict[str, Any]],
    *,
    include_earlier_ocr_glitches: bool = False,
    en_vocab: Optional[Set[str]] = None,
    la_vocab: Optional[Set[str]] = None,
    ordo_la_vocab: Optional[Set[str]] = None,
    embedded_la_vocab: Optional[Set[str]] = None,
) -> List[str]:
    """Return formatted strict audit hit strings for integration with `ingest_roman_missal.run_ocr_audit`."""
    return [
        f.format_line()
        for f in audit_strict_findings(
            division_payloads,
            include_earlier_ocr_glitches=include_earlier_ocr_glitches,
            en_vocab=en_vocab,
            la_vocab=la_vocab,
            ordo_la_vocab=ordo_la_vocab,
            embedded_la_vocab=embedded_la_vocab,
        )
    ]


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
                expanded = ["sancti_winter_spring", "sancti_summer_autumn"]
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
    parser.add_argument("--sancti-slice", type=int, default=None, choices=(1, 2, 3, 4, 5, 6, 7, 8, 9))
    parser.add_argument("--sancti-month", default=None, help="Sanctoral month (01..12).")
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
    parser.add_argument(
        "--include-earlier-ocr-glitches",
        action="store_true",
        help=(
            "Also apply repeated-word, prefix-duplication, period-lowercase, mid-sentence-through-etc, "
            "comma-missing-space, period-capital-missing-space, broken-hyphen-space, and "
            "boundary-duplication checks to non-sancti divisions (intro, ordo, tempora, commune, votive)."
        ),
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

        en_vocab, la_vocab, ordo_la_vocab, embedded_la_vocab = load_missal_audit_vocabs(repo_root)
        strict_findings = audit_strict_findings(
            payloads,
            include_earlier_ocr_glitches=args.include_earlier_ocr_glitches,
            en_vocab=en_vocab,
            la_vocab=la_vocab,
            ordo_la_vocab=ordo_la_vocab,
            embedded_la_vocab=embedded_la_vocab,
        )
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
