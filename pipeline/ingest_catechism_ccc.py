#!/usr/bin/env python3
"""
Deterministic Zero-Dependency 1992 Catechism of the Catholic Church (CCC)
Factual Structure and Citation Index Builder.

STRICT COPYRIGHT COMPLIANCE (REQ-ARCH-03 & .agents/rules/references_and_copyright.md):
  - The 1992 Catechism of the Catholic Church is marked "external_copyrighted".
  - This script inspects the official Holy See archive
    (https://www.vatican.va/archive/ENG0015/_INDEX.HTM and its __P*.HTM pages)
    and the Second Edition CCC marginal cross-reference index
    (https://www.scborromeo.org/ccc/ccc_toc2.htm and cr/<N>.htm) strictly in
    memory / external cache (--source-dir), NEVER storing copyrighted English
    prose, sentences, quotes, or footnote prose anywhere in the repository.
  - Emits ONLY uncopyrightable factual metadata:
      * Canonical node IDs: catechism-ccc:1 .. catechism-ccc:2865
      * Paragraph numbers, factual labels ("CCC <N>"), and TOC structural breadcrumbs
      * Official Holy See deep links: https://www.vatican.va/archive/ENG0015/__P<XX>.HTM
      * Outgoing Scripture citations parsed under scheme="modern" and bridged via
        pipeline/versification.py to douay-rheims:<OSIS>.<Chapter>.<Verse>
      * Outgoing internal catechism-ccc:<N> cross-references

Produces:
  - corpus/works/catechism-ccc/manifest.json
  - corpus/works/catechism-ccc/prologue.json
  - corpus/works/catechism-ccc/part-1.json .. part-4.json
  - Updates corpus/catalog.json

All scripts use only the Python 3.11+ standard library and are dedicated to the
public domain under The Unlicense.
"""

from __future__ import annotations

import argparse
import concurrent.futures
from dataclasses import dataclass, field
import html as htmllib
import json
from pathlib import Path
import re
import sys
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple
import urllib.error
import urllib.request

if __package__ in (None, ""):
    _PIPELINE_DIR = str(Path(__file__).resolve().parent)
    if _PIPELINE_DIR not in sys.path:
        sys.path.insert(0, _PIPELINE_DIR)
    from citations import CitationContext, CitationParser, ParsedCitation, serialize_citations
    from versification import VersificationCatalog
else:
    from .citations import CitationContext, CitationParser, ParsedCitation, serialize_citations
    from .versification import VersificationCatalog

WORK_SLUG = "catechism-ccc"
WORK_TITLE = "Catechism of the Catholic Church (1992 Citation Index)"
TEXT_STATUS = "external_copyrighted"
SCHEMA_VERSION = "1.0.0"

VATICAN_BASE_URL = "https://www.vatican.va/archive/ENG0015/"
VATICAN_INDEX_URL = f"{VATICAN_BASE_URL}_INDEX.HTM"
SCB_BASE_URL = "https://www.scborromeo.org/ccc/"
SCB_TOC_URL = f"{SCB_BASE_URL}ccc_toc2.htm"
USER_AGENT = "CanonContextus-Ingest/1.0 (+https://canoncontextus.org)"

TOTAL_PARAGRAPHS = 2865
MAX_CONTIGUOUS_XREF_RANGE = 100

DIVISION_FILES: Dict[int, Tuple[str, str]] = {
    0: ("prologue.json", "Prologue"),
    1: ("part-1.json", "Part I: The Profession of Faith"),
    2: ("part-2.json", "Part II: The Celebration of the Christian Mystery"),
    3: ("part-3.json", "Part III: Life in Christ"),
    4: ("part-4.json", "Part IV: Christian Prayer"),
}

MINOR_TITLE_WORDS: Set[str] = {
    "a",
    "an",
    "and",
    "as",
    "at",
    "but",
    "by",
    "for",
    "from",
    "in",
    "into",
    "nor",
    "of",
    "on",
    "or",
    "over",
    "the",
    "to",
    "under",
    "unto",
    "upon",
    "with",
}
ROMAN_HEADING_TOKENS: Set[str] = {
    "i",
    "ii",
    "iii",
    "iv",
    "v",
    "vi",
    "vii",
    "viii",
    "ix",
    "x",
    "xi",
    "xii",
}

_INDEX_LINK_RE = re.compile(r'href=["\']?(__P[0-9A-Z]+\.HTM)', re.IGNORECASE)
_TOP_UL_RE = re.compile(r"<font\s+size=1>\s*(<ul\b.*?</ul>)\s*</font>", re.S | re.IGNORECASE)
_LI_ITEM_RE = re.compile(r"<li\b[^>]*>(.*?)(?=<li\b|<ul\b|</ul|</li|$)", re.S | re.IGNORECASE)
_META_PART_RE = re.compile(r'<meta\s+name=["\']?part["\']?\s+content="([^"]*)"', re.IGNORECASE)
_FN_BLOCK_DEF_RE = re.compile(
    r'<font\s+size=3><b><a\s+name=\$([0-9A-Z]+)[^>]*>(\d+)</a></b></font>\s*<font[^>]*>(.*?)'
    r'(?=<font\s+size=3><b><a\s+name=\$|<center>)',
    re.S | re.IGNORECASE,
)
_FN_MARKER_RE = re.compile(
    r'(?:<font[^>]*>)?<sup><a\s+[^>]*href=#\$([0-9A-Z]+)[^>]*>\d+</a></sup>(?:</font>)?',
    re.IGNORECASE,
)
_FN_TOKEN_RE = re.compile(r"@@FN:([0-9A-Z]+)@@")
_SCB_SECTION_RE = re.compile(r"HREF=([a-z0-9_]+\.htm)", re.IGNORECASE)
_SCB_CR_LINK_RE = re.compile(r"openWindow\('cr/(\d+)\.htm'\)", re.IGNORECASE)
_CR_BODY_RE = re.compile(r"<h1>Cross-references</h1>(.*?)<form>", re.S | re.IGNORECASE)
_CR_ANCHOR_RE = re.compile(r"<a\b[^>]*>([^<]+)</a>", re.IGNORECASE)

# Explicit OCR and transcription typo repairs for Vatican ENG0015 Scripture footnotes.
# Verified against the Second Edition CCC reference text; never emitted as prose.
_EXACT_CITATION_REPAIRS: Tuple[Tuple[str, str], ...] = (
    ("I5.7Cor 5:7", "1 Cor 5:7"),
    ("12Cor 15:12-13", "1 Cor 15:12-13"),
    ("2 Cor 15:44", "1 Cor 15:44"),
    ("1 Cor 5:28", "1 Cor 15:28"),
    ("2 Cor 9:5-18", "1 Cor 9:5-18"),
    ("1 Lk 24:17", "Lk 24:17"),
    ("Rom I 1:20-26", "Rom 11:20-26"),
    ("Rom 1 5:5", "Rom 15:5"),
    ("Rom 8:9, Rom 8:9 4", "Rom 8:9, 14"),
    ("Rom 8:14 17", "Rom 8:14, 17"),
    ("Rom 6:34", "Rom 6:3-4"),
    ("Rom 10:14:15", "Rom 10:14-15"),
    ("Jn 17 3", "Jn 17:3"),
    ("I Cor 13 8", "1 Cor 13:8"),
    ("Pss 33 6", "Pss 33:6"),
    ("Jn 2 25", "Jn 2:25"),
    ("Jn 3 7", "Jn 3:7"),
    ("Jn 2 13-14", "Jn 2:13-14"),
    ("Jn 8 2", "Jn 8:2"),
    ("Jn 14 2-3", "Jn 14:2-3"),
    ("Jn 15:1 4", "Jn 15:1-4"),
    ("Jn 1:3 1-34", "Jn 1:31-34"),
    ("Jn 4:6 1", "Jn 4:6-7"),
    ("I Jn 2:1 8", "1 Jn 2:18"),
    ("1 Jn 2:20:27", "1 Jn 2:20, 27"),
    ("1 Jn 8-9", "1 Jn 1:8-9"),
    ("1 Jn 16-17", "1 Jn 5:16-17"),
    ("Acts 913; 1 Cor 61; 16 1", "Acts 9:13; 1 Cor 6:1; 16:1"),
    ("Mk 10 14", "Mk 10:14"),
    ("Mk 25; 5:28", "Mk 5:25, 28"),
    ("Mt 11-27", "Mt 11:27"),
    ("Mt 16:2 1-23", "Mt 16:21-23"),
    ("Mt 8:11 10:5-7", "Mt 8:11; 10:5-7"),
    ("Mt 4:19. 21", "Mt 4:19, 21"),
    ("Mt 2:56", "Mt 25:6"),
    ("Mt 25:13, 26, 30, 31 46", "Mt 25:13, 26, 30, 31-46"),
    ("Lk 2:61", "Lk 2:51"),
    ("Lk 6:6-g", "Lk 6:6-9"),
    ("Lk 1:26-38. 54-55", "Lk 1:26-38, 54-55"),
    ("Dt 6:45", "Deut 6:4-5"),
    ("Deut 31:9. 24", "Deut 31:9, 24"),
    ("Is 45:51", "Isa 45:5-7"),
    ("2 Macc 7:22-21, 28", "2 Macc 7:22-23, 28"),
    ("Lk 22:43; Macc 10:29-30", "Lk 22:43; 2 Macc 10:29-30"),
    ("Heb 10:19-2.", "Heb 10:19-20"),
    ("I Jn 2:1 Heb 7:25", "1 Jn 2:1; Heb 7:25"),
    ("Rev 20:12 2 Pt 3:12-13", "Rev 20:12; 2 Pt 3:12-13"),
    ("Eph 1:4. 5:27", "Eph 1:4; 5:27"),
    ("Eph 314", "Eph 3:14"),
    ("Eph 5:21b: 4", "Eph 5:21b-6:4"),
    ("Gal 4:1-7. 21-31", "Gal 4:1-7, 21-31"),
    ("2 Cor 1:3 7", "2 Cor 1:3-7"),
    ("2 Cor 17.", "2 Cor 3:17."),
    ("1 Tim 5; cf. 8:9; 2 Tim 3", "1 Tim 1:5; cf. 3:9; 2 Tim 1:3"),
    ("Jas 113", "Jas 1:13"),
    ("Jas 515", "Jas 5:15"),
    ("Gen 128-31", "Gen 1:28-31"),
    ("Deut 32:34; CT 8:6", "Deut 32:34; Song 8:6"),
    ("Song 1:7; cf. 3:14", "Song 1:7; cf. 3:1-4"),
    ("Ex 15:1 cf. 3:14", "Ex 15:1; cf. 3:14"),
    ("Cf. 18:16-33.", "Cf. Gen 18:16-33."),
    ("\u21d2 2:13", "2:13"),
)


@dataclass(frozen=True)
class RawParagraphRecord:
    """Intermediate in-memory parsed representation of a single CCC paragraph."""

    paragraph: int
    page_file: str
    headings: Tuple[str, ...]
    parentheticals: Tuple[str, ...]
    footnotes: Tuple[str, ...]


def write_deterministic_json(path: Path, payload: Any) -> None:
    """Write UTF-8 JSON without BOM using consistent 2-space formatting and LF endings."""
    path.parent.mkdir(parents=True, exist_ok=True)
    serialized = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(serialized)


def fetch_or_read_bytes(
    url: str,
    dest_path: Path,
    *,
    skip_download: bool,
    fallback_paths: Sequence[Path] = (),
) -> bytes:
    """Load cached bytes or download from `url` when `skip_download` is False."""
    for candidate in (dest_path, *fallback_paths):
        if candidate.exists():
            return candidate.read_bytes()
    if skip_download:
        raise FileNotFoundError(
            f"Missing cached file {dest_path} and --skip-download is enabled."
        )
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    data = urllib.request.urlopen(req, timeout=30).read()
    dest_path.write_bytes(data)
    return data


def _title_case_caps(text: str) -> str:
    """Convert an uppercase CCC heading string into clean Title Case."""
    words = text.split(" ")
    out: List[str] = []
    for idx, word in enumerate(words):
        prefix_q = ""
        suffix_q = ""
        core = word
        while core and core[0] in '"(\'':
            prefix_q += core[0]
            core = core[1:]
        while core and core[-1] in '").,:;!?\'':
            suffix_q = core[-1] + suffix_q
            core = core[:-1]
        if not core:
            out.append(word)
            continue

        low = core.lower()
        prev_colon = idx > 0 and out[-1].endswith(":")
        prev_dash = idx > 0 and out[-1] in {"-", "--"}
        prev_label = idx > 0 and out[-1].lower().rstrip(":") in {
            "part",
            "section",
            "chapter",
            "article",
        }
        if low in ROMAN_HEADING_TOKENS and (suffix_q.startswith(".") or prev_label):
            formatted = low.upper()
        elif low == "i" and not suffix_q.startswith("."):
            formatted = "I"
        elif idx > 0 and not prev_colon and not prev_dash and not prefix_q and low in MINOR_TITLE_WORDS:
            formatted = low
        elif "'" in low:
            head, tail = low.split("'", 1)
            formatted = f"{head.capitalize()}'{tail}"
        elif "-" in low:
            formatted = "-".join(
                seg.capitalize() if i == 0 or seg not in MINOR_TITLE_WORDS else seg
                for i, seg in enumerate(low.split("-"))
            )
        else:
            formatted = low.capitalize()
        out.append(f"{prefix_q}{formatted}{suffix_q}")
    return " ".join(out)


def format_ccc_heading(raw: str) -> str:
    """Normalize a Vatican CCC heading into clean, readable ASCII Title Case."""
    text = re.sub(r"\s+", " ", raw.strip())
    text = text.replace("AGAlN", "AGAIN").replace(" -- ", " - ")
    text = text.replace("\u2014", ", ").replace("\u2013", "-")

    text = re.sub(
        r"^PART\s+(ONE|TWO|THREE|FOUR)\s*:\s*",
        lambda m: {
            "ONE": "Part I: ",
            "TWO": "Part II: ",
            "THREE": "Part III: ",
            "FOUR": "Part IV: ",
        }[m.group(1).upper()],
        text,
        flags=re.IGNORECASE,
    )

    prefix = ""
    rest = text
    m_part = re.match(r"^(Part (?:I|II|III|IV):\s*)(.*)$", rest)
    if m_part:
        prefix = m_part.group(1)
        rest = m_part.group(2)

    if rest.upper() == "SECTION TWO I. THE CREEDS":
        return f"{prefix}Section Two: The Creeds".strip()

    m_div = re.match(
        r"^(Article\s+\d+|SECTION\s+(?:ONE|TWO|THREE|FOUR)|"
        r"CHAPTER\s+(?:ONE|TWO|THREE|FOUR|FIVE|SIX)|"
        r"Paragraph\s+\d+\.?)\s+(.*)$",
        rest,
        re.IGNORECASE,
    )
    if m_div:
        lbl_parts = m_div.group(1).rstrip(".").split()
        head_fmt = f"{lbl_parts[0].capitalize()} {lbl_parts[1].capitalize()}"
        body = m_div.group(2)
        if body == body.upper():
            body = _title_case_caps(body)
        return f"{prefix}{head_fmt}: {body}".strip()

    if rest == rest.upper():
        rest = _title_case_caps(rest)
    return f"{prefix}{rest}".strip()


def extract_index_page_order(index_html: str) -> List[str]:
    """Return ordered, deduplicated `__P*.HTM` filenames from `_INDEX.HTM`."""
    ordered: List[str] = []
    seen: Set[str] = set()
    for match in _INDEX_LINK_RE.finditer(index_html):
        fname = match.group(1).upper()
        if fname not in seen:
            seen.add(fname)
            ordered.append(fname)
    return ordered


def extract_page_headings(page_html: str) -> Tuple[str, ...]:
    """Extract formatted hierarchical TOC headings from a Vatican CCC `__P*.HTM` page."""
    raw_items: List[str] = []
    m_ul = _TOP_UL_RE.search(page_html)
    if m_ul:
        for item in _LI_ITEM_RE.findall(m_ul.group(1)):
            clean = htmllib.unescape(re.sub(r"<[^>]+>", " ", item))
            clean = re.sub(r"\s+", " ", clean).strip()
            if clean:
                raw_items.append(clean)
    if not raw_items:
        m_meta = _META_PART_RE.search(page_html)
        if m_meta and m_meta.group(1).strip():
            raw_items = [
                part.strip()
                for part in htmllib.unescape(m_meta.group(1)).split(" > ")
                if part.strip()
            ]
    return tuple(format_ccc_heading(item) for item in raw_items)


def _extract_page_body_and_footnotes(page_html: str) -> Tuple[str, Dict[str, str]]:
    """Extract body text with `@@FN:<key>@@` tokens and `$KEY -> footnote` mapping."""
    m_start = re.search(r"<hr\s+size=1\s+noshade>", page_html, re.IGNORECASE)
    body = page_html[m_start.end():] if m_start else page_html

    m_fn_hr = re.search(r"<hr\s+size=1\s+width=30%\s+align=left\s*/?>", body, re.IGNORECASE)
    if m_fn_hr:
        fn_block = body[m_fn_hr.end():]
        body = body[:m_fn_hr.start()]
    else:
        fn_block = ""
        m_end = re.search(r"<center><br><br><hr\s+size=1\s+width=70%>", body, re.IGNORECASE)
        if m_end:
            body = body[:m_end.start()]

    footnotes: Dict[str, str] = {}
    for match in _FN_BLOCK_DEF_RE.finditer(fn_block):
        key = match.group(1).upper()
        ftxt = htmllib.unescape(re.sub(r"<[^>]+>", " ", match.group(3)))
        ftxt = re.sub(r"\[ETML:[^\]]+\]", "", ftxt)
        ftxt = re.sub(r"\s+", " ", ftxt).strip()
        if ftxt:
            footnotes[key] = ftxt

    body_marked = _FN_MARKER_RE.sub(
        lambda m: f" @@FN:{m.group(1).upper()}@@ ",
        body,
    )
    body_marked = re.sub(r"</p\s*>|<p\b[^>]*>|<br\s*/?>", "\n", body_marked, flags=re.IGNORECASE)
    body_txt = htmllib.unescape(re.sub(r"<[^>]+>", "", body_marked))
    body_txt = re.sub(r"\[ETML:[^\]]+\]", "", body_txt)
    return body_txt, footnotes


def parse_vatican_archive(
    vatican_dir: Path,
    *,
    skip_download: bool,
    fallback_dir: Optional[Path] = None,
) -> Dict[int, RawParagraphRecord]:
    """
    Load `_INDEX.HTM` and all `__P*.HTM` pages into 2,865 in-memory paragraph records.

    Never writes raw prose to the repository; returns only structural metadata,
    parenthetical citation snippets, and footnotes for citation extraction.
    """
    fallback_list = (fallback_dir / "_INDEX.HTM",) if fallback_dir else ()
    idx_bytes = fetch_or_read_bytes(
        VATICAN_INDEX_URL,
        vatican_dir / "_INDEX.HTM",
        skip_download=skip_download,
        fallback_paths=fallback_list,
    )
    idx_html = idx_bytes.decode("iso-8859-1", errors="replace")
    pages = extract_index_page_order(idx_html)
    if not pages:
        raise ValueError("No __P*.HTM page links found in _INDEX.HTM.")

    def _load_page(pg_name: str) -> Tuple[str, str]:
        fb = (fallback_dir / pg_name,) if fallback_dir else ()
        raw_bytes = fetch_or_read_bytes(
            f"{VATICAN_BASE_URL}{pg_name}",
            vatican_dir / pg_name,
            skip_download=skip_download,
            fallback_paths=fb,
        )
        return pg_name, raw_bytes.decode("iso-8859-1", errors="replace")

    page_htmls: Dict[str, str] = {}
    if skip_download:
        for pg in pages:
            _, text = _load_page(pg)
            page_htmls[pg] = text
    else:
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            for pg, text in pool.map(_load_page, pages):
                page_htmls[pg] = text

    records: Dict[int, RawParagraphRecord] = {}
    expected = 1
    pending_pre_fns: List[str] = []

    for pg in pages:
        page_html = page_htmls[pg]
        headings = extract_page_headings(page_html)
        body_txt, footnotes = _extract_page_body_and_footnotes(page_html)

        found_on_page: List[Tuple[int, int, int]] = []
        pos = 0
        while expected <= TOTAL_PARAGRAPHS:
            pat = re.compile(
                rf"(?:^|(?<=[\.\?\!\"])\s+|(?<=\n))\s*{expected}"
                rf"(?!\s*[.\):,-]\s*(?:\d|I|LORD|You|Remember|Honor))(?=\s)",
                re.MULTILINE,
            )
            m = pat.search(body_txt, pos)
            if not m:
                break
            found_on_page.append((expected, m.start(), m.end()))
            pos = m.end()
            expected += 1

        if not found_on_page:
            for fn_txt in footnotes.values():
                pending_pre_fns.append(fn_txt)
            continue

        for idx, (p_num, _st, en) in enumerate(found_on_page):
            seg_end = found_on_page[idx + 1][1] if idx + 1 < len(found_on_page) else len(body_txt)
            seg = body_txt[en:seg_end]
            fn_keys = _FN_TOKEN_RE.findall(seg)
            fn_texts = [footnotes[k] for k in fn_keys if k in footnotes]

            if idx == 0:
                pre_seg = body_txt[: found_on_page[0][1]]
                pre_keys = _FN_TOKEN_RE.findall(pre_seg)
                fn_texts = (
                    pending_pre_fns
                    + [footnotes[k] for k in pre_keys if k in footnotes]
                    + fn_texts
                )
                pending_pre_fns = []

            clean_seg = _FN_TOKEN_RE.sub("", seg)
            clean_seg = re.sub(r"\s+", " ", clean_seg).strip()
            parens = tuple(m.group(1) for m in re.finditer(r"\(([^)]{2,120})\)", clean_seg))
            records[p_num] = RawParagraphRecord(
                paragraph=p_num,
                page_file=pg,
                headings=headings,
                parentheticals=parens,
                footnotes=tuple(fn_texts),
            )

    if len(records) != TOTAL_PARAGRAPHS or expected != TOTAL_PARAGRAPHS + 1:
        missing = [n for n in range(1, TOTAL_PARAGRAPHS + 1) if n not in records]
        raise ValueError(
            f"Expected paragraphs 1..{TOTAL_PARAGRAPHS}, extracted {len(records)} "
            f"(first missing: {missing[:10]})."
        )
    return records


def parse_cross_reference_page(cr_html: str) -> List[Tuple[int, Optional[int]]]:
    """
    Parse factual `(start, end)` paragraph cross-reference tuples from a `cr/<N>.htm` page.

    Contiguous section ranges up to MAX_CONTIGUOUS_XREF_RANGE paragraphs stay ranges;
    corrupted cross-part hyphenated pairs (e.g., 519-2849 or 2659-2836) split into
    two individual endpoints.
    """
    m_body = _CR_BODY_RE.search(cr_html)
    chunk = m_body.group(1) if m_body else cr_html
    parsed: List[Tuple[int, Optional[int]]] = []
    for raw_tok in _CR_ANCHOR_RE.findall(chunk):
        tok = htmllib.unescape(raw_tok).strip()
        if tok.isdigit():
            val = int(tok)
            if 1 <= val <= TOTAL_PARAGRAPHS:
                parsed.append((val, None))
            continue
        m_range = re.match(r"^(\d{1,4})\s*-\s*(\d{1,4})$", tok)
        if m_range:
            a = int(m_range.group(1))
            b = int(m_range.group(2))
            if not (1 <= a <= TOTAL_PARAGRAPHS and 1 <= b <= TOTAL_PARAGRAPHS):
                continue
            if b < a:
                parsed.append((a, None))
                parsed.append((b, None))
            elif (b - a) > MAX_CONTIGUOUS_XREF_RANGE:
                parsed.append((a, None))
                parsed.append((b, None))
            elif a == b:
                parsed.append((a, None))
            else:
                parsed.append((a, b))
    return parsed


def load_marginal_cross_references(
    scb_dir: Path,
    *,
    skip_download: bool,
    skip_cross_refs: bool = False,
) -> Dict[int, List[Tuple[int, Optional[int]]]]:
    """Load Second Edition CCC marginal cross-references keyed by source paragraph."""
    if skip_cross_refs:
        return {}

    toc_path = scb_dir / "ccc_toc2.htm"
    if skip_download and not toc_path.exists():
        # Allow local offline caches that provide cr/*.htm directly without ccc_toc2.htm
        cr_dir = scb_dir / "cr"
        if not cr_dir.exists():
            return {}
        xrefs: Dict[int, List[Tuple[int, Optional[int]]]] = {}
        for cf in sorted(cr_dir.glob("*.htm")):
            if cf.stem.isdigit():
                src_n = int(cf.stem)
                items = parse_cross_reference_page(cf.read_text(encoding="utf-8", errors="replace"))
                if items:
                    xrefs[src_n] = items
        return xrefs

    toc_html = fetch_or_read_bytes(
        SCB_TOC_URL, toc_path, skip_download=skip_download
    ).decode("utf-8", errors="replace")
    sec_files = sorted(set(_SCB_SECTION_RE.findall(toc_html)))

    def _fetch_sec(rel_name: str) -> str:
        return fetch_or_read_bytes(
            f"{SCB_BASE_URL}{rel_name}",
            scb_dir / rel_name,
            skip_download=skip_download,
        ).decode("utf-8", errors="replace")

    cr_nums: Set[int] = set()
    if skip_download:
        for sf in sec_files:
            sec_txt = _fetch_sec(sf)
            for m in _SCB_CR_LINK_RE.findall(sec_txt):
                cr_nums.add(int(m))
    else:
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            for sec_txt in pool.map(_fetch_sec, sec_files):
                for m in _SCB_CR_LINK_RE.findall(sec_txt):
                    cr_nums.add(int(m))

    def _fetch_cr(num: int) -> Tuple[int, List[Tuple[int, Optional[int]]]]:
        cr_html = fetch_or_read_bytes(
            f"{SCB_BASE_URL}cr/{num}.htm",
            scb_dir / "cr" / f"{num}.htm",
            skip_download=skip_download,
        ).decode("utf-8", errors="replace")
        return num, parse_cross_reference_page(cr_html)

    xref_map: Dict[int, List[Tuple[int, Optional[int]]]] = {}
    sorted_nums = sorted(n for n in cr_nums if 1 <= n <= TOTAL_PARAGRAPHS)
    if skip_download:
        for num in sorted_nums:
            k, items = _fetch_cr(num)
            if items:
                xref_map[k] = items
    else:
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            for k, items in pool.map(_fetch_cr, sorted_nums):
                if items:
                    xref_map[k] = items
    return xref_map


def repair_ccc_citation_text(raw: str) -> str:
    """Repair known Vatican ENG0015 OCR/transcription glitches before Scripture parsing."""
    text = re.sub(r"\[ETML:[^\]]+\]", "", raw)
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return ""

    for bad, good in _EXACT_CITATION_REPAIRS:
        if bad in text:
            text = text.replace(bad, good)

    # OCR 'l' for numeral '1' before Bible book names or after ':'
    text = re.sub(
        r"\bl\s+(Cor|Pt|Pet|Tim|Tm|Jn|John|Sam|Sm|Kgs|Kg|Mac|Macc|Thes|Thess|Chr)\b",
        r"1 \1",
        text,
    )
    text = re.sub(r"(\d+):l\b", r"\1:1", text)
    text = text.replace("-ll.", "-11.")
    text = text.replace("-ll", "-11")

    # OCR 'In' for 'Jn' strictly when followed by chapter:verse
    text = re.sub(r"(?<![A-Za-z0-9])(1|2|3)?\s*In(?=\s+\d+:\d+)", lambda m: f"{m.group(1) + ' ' if m.group(1) else ''}Jn", text)
    # OCR 'Cal' for 'Gal' strictly when followed by chapter:verse
    text = re.sub(r"\bCal(?=\s+\d+:\d+)", "Gal", text)
    # OCR 'eh' for 'Neh' strictly when followed by chapter:verse
    text = re.sub(r"\beh(?=\s+\d+:\d+)", "Neh", text)
    # OCR 'Th 2:13' -> '1 Thess 2:13'
    text = re.sub(r"(?<![A-Za-z0-9])Th(?=\s+\d+:\d+)", "1 Thess", text)
    # Remove '(LXX)' inside citation chains like 'Dt (LXX) 32:8' or '; (LXX) 32:8'
    text = re.sub(r"\s*\(LXX\)\s*", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def load_douay_rheims_node_ids(repo_root: Path) -> Optional[Set[str]]:
    """Load valid canonical node IDs from corpus/works/douay-rheims if present."""
    dr_dir = repo_root / "corpus" / "works" / "douay-rheims"
    manifest_path = dr_dir / "manifest.json"
    if not manifest_path.exists():
        return None
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    valid: Set[str] = set()
    for rel_name in manifest.get("files", []):
        book_path = dr_dir / rel_name
        if not book_path.exists():
            continue
        book = json.loads(book_path.read_text(encoding="utf-8"))
        osis = book.get("osis")
        if not osis:
            continue
        for ch_key, ch_map in book.get("chapters", {}).items():
            valid.add(f"douay-rheims:{osis}.{ch_key}")
            for v_key in ch_map:
                valid.add(f"douay-rheims:{osis}.{ch_key}.{v_key}")
    return valid


def extract_paragraph_citations(
    parser: CitationParser,
    record: RawParagraphRecord,
    internal_xrefs: Sequence[Tuple[int, Optional[int]]],
    valid_dr_nodes: Optional[Set[str]] = None,
) -> Tuple[List[Dict[str, Any]], int, int]:
    """
    Extract deduplicated Scripture citations (modern -> douay-rheims) and
    internal CCC cross-references for a single paragraph node.
    """
    citations: List[Dict[str, Any]] = []
    seen_scripture: Set[Tuple[str, Tuple[str, ...]]] = set()
    scripture_count = 0

    source_snippets: List[str] = [*record.parentheticals, *record.footnotes]
    for snippet in source_snippets:
        cleaned = repair_ccc_citation_text(snippet)
        if not cleaned:
            continue
        ctx = CitationContext(scheme="modern")
        parsed_items: List[ParsedCitation] = parser.extract_citations(
            cleaned, scheme="modern", context=ctx
        )
        for cit in parsed_items:
            if valid_dr_nodes is not None:
                for tid in cit.targets:
                    if tid not in valid_dr_nodes:
                        raise ValueError(
                            f"Unresolved Douay-Rheims target {tid!r} in CCC {record.paragraph} "
                            f"from {snippet!r}"
                        )
            sig = (cit.target, tuple(cit.targets))
            if sig in seen_scripture:
                continue
            seen_scripture.add(sig)
            citations.append(cit.to_dict(include_dual_label=False))
            scripture_count += 1

    seen_ccc: Set[Tuple[int, Optional[int]]] = set()
    ccc_count = 0
    for start_p, end_p in internal_xrefs:
        if start_p == record.paragraph and end_p is None:
            continue
        if (start_p, end_p) in seen_ccc:
            continue
        seen_ccc.add((start_p, end_p))
        if end_p is None:
            targets = [f"{WORK_SLUG}:{start_p}"]
            entry: Dict[str, Any] = {
                "label": f"CCC {start_p}",
                "target_work": WORK_SLUG,
                "paragraph": start_p,
                "relationship": "cross_reference",
                "target": targets[0],
                "targets": targets,
            }
        else:
            targets = [f"{WORK_SLUG}:{p}" for p in range(start_p, end_p + 1)]
            entry = {
                "label": f"CCC {start_p}-{end_p}",
                "target_work": WORK_SLUG,
                "paragraph": start_p,
                "paragraph_end": end_p,
                "relationship": "cross_reference",
                "target": targets[0],
                "targets": targets,
            }
        citations.append(entry)
        ccc_count += 1

    return citations, scripture_count, ccc_count


def assign_structural_fields(headings: Tuple[str, ...]) -> Tuple[int, Dict[str, Any]]:
    """Map formatted heading tuple into `(part_index, factual_hierarchy_dict)`."""
    if not headings:
        raise ValueError("Missing structural headings for CCC paragraph.")
    top = headings[0]
    if top == "Prologue":
        part_num = 0
    elif top.startswith("Part I:"):
        part_num = 1
    elif top.startswith("Part II:"):
        part_num = 2
    elif top.startswith("Part III:"):
        part_num = 3
    elif top.startswith("Part IV:"):
        part_num = 4
    else:
        raise ValueError(f"Unrecognized CCC top division heading: {top!r}")

    part_title = DIVISION_FILES[part_num][1]
    meta: Dict[str, Any] = {
        "part": part_num,
        "part_title": part_title,
    }
    subsection_parts: List[str] = []
    for item in headings[1:]:
        if item.startswith("Section ") and "section_title" not in meta:
            meta["section_title"] = item
        elif item.startswith("Chapter ") and "chapter_title" not in meta:
            meta["chapter_title"] = item
        elif item.startswith("Article ") and "article_title" not in meta:
            meta["article_title"] = item
        else:
            subsection_parts.append(item)

    if subsection_parts:
        meta["subsection_title"] = " > ".join(subsection_parts)
    meta["breadcrumb"] = " > ".join([part_title, *headings[1:]])
    return part_num, meta


def update_catalog(
    repo_root: Path,
    division_count: int,
    node_count: int,
) -> None:
    """Register or update `catechism-ccc` in `corpus/catalog.json` deterministically."""
    catalog_path = repo_root / "corpus" / "catalog.json"
    if catalog_path.exists():
        catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    else:
        catalog = {
            "schema_version": SCHEMA_VERSION,
            "project": "Canon Contextus",
            "website": "https://canoncontextus.org",
            "license": "The Unlicense (Public Domain)",
            "works": [],
        }

    entry: Dict[str, Any] = {
        "work": WORK_SLUG,
        "work_title": WORK_TITLE,
        "text_status": TEXT_STATUS,
        "language": "en",
        "citation_scheme": "modern",
        "division_count": division_count,
        "paragraph_count": node_count,
        "node_count": node_count,
        "manifest": f"works/{WORK_SLUG}/manifest.json",
    }

    existing_works: List[Dict[str, Any]] = [
        w for w in catalog.get("works", []) if isinstance(w, dict) and w.get("work") != WORK_SLUG
    ]
    existing_works.append(entry)
    catalog["works"] = existing_works
    write_deterministic_json(catalog_path, catalog)


def build_catechism_ccc_corpus(
    repo_root: Path,
    source_dir: Path,
    catalog: VersificationCatalog,
    *,
    skip_download: bool = False,
    skip_cross_refs: bool = False,
) -> Dict[str, int]:
    """Build all 5 division JSON files, `manifest.json`, and `catalog.json` entry."""
    vatican_dir = source_dir / "vatican"
    fallback_dir = source_dir if (source_dir / "_INDEX.HTM").exists() else None
    scb_dir = source_dir / "scborromeo"

    records = parse_vatican_archive(
        vatican_dir,
        skip_download=skip_download,
        fallback_dir=fallback_dir,
    )
    xrefs_by_para = load_marginal_cross_references(
        scb_dir,
        skip_download=skip_download,
        skip_cross_refs=skip_cross_refs,
    )

    citation_parser = CitationParser(catalog=catalog)
    valid_dr_nodes = load_douay_rheims_node_ids(repo_root)

    work_dir = repo_root / "corpus" / "works" / WORK_SLUG
    work_dir.mkdir(parents=True, exist_ok=True)
    for stale in work_dir.glob("*.json"):
        stale.unlink()

    nodes_by_part: Dict[int, List[Dict[str, Any]]] = {k: [] for k in DIVISION_FILES}
    total_scripture_cits = 0
    total_ccc_xrefs = 0

    for p_num in range(1, TOTAL_PARAGRAPHS + 1):
        rec = records[p_num]
        part_num, struct_meta = assign_structural_fields(rec.headings)
        cits, sc_cnt, cc_cnt = extract_paragraph_citations(
            citation_parser,
            rec,
            xrefs_by_para.get(p_num, ()),
            valid_dr_nodes=valid_dr_nodes,
        )
        total_scripture_cits += sc_cnt
        total_ccc_xrefs += cc_cnt

        node: Dict[str, Any] = {
            "id": f"{WORK_SLUG}:{p_num}",
            "paragraph": p_num,
            "label": f"CCC {p_num}",
            **struct_meta,
            "external_url": f"{VATICAN_BASE_URL}{rec.page_file}",
        }
        if cits:
            node["citations"] = cits
        nodes_by_part[part_num].append(node)

    files_list: List[str] = []
    for part_num in sorted(DIVISION_FILES.keys()):
        fname, part_title = DIVISION_FILES[part_num]
        files_list.append(fname)
        part_nodes = nodes_by_part[part_num]
        if not part_nodes:
            raise ValueError(f"Division {part_num} ({fname}) produced 0 nodes.")
        p_min = int(part_nodes[0]["paragraph"])
        p_max = int(part_nodes[-1]["paragraph"])
        division_payload: Dict[str, Any] = {
            "schema_version": SCHEMA_VERSION,
            "work": WORK_SLUG,
            "work_title": WORK_TITLE,
            "text_status": TEXT_STATUS,
            "part": part_num,
            "part_title": part_title,
            "paragraph_range": [p_min, p_max],
            "node_count": len(part_nodes),
            "nodes": part_nodes,
        }
        write_deterministic_json(work_dir / fname, division_payload)

    total_citations = total_scripture_cits + total_ccc_xrefs
    manifest_payload: Dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "work": WORK_SLUG,
        "work_title": WORK_TITLE,
        "text_status": TEXT_STATUS,
        "language": "en",
        "citation_scheme": "modern",
        "official_external_url": VATICAN_INDEX_URL,
        "primary_sources": [
            VATICAN_INDEX_URL,
            SCB_TOC_URL,
        ],
        "division_count": len(files_list),
        "paragraph_count": TOTAL_PARAGRAPHS,
        "node_count": TOTAL_PARAGRAPHS,
        "citation_count": total_citations,
        "scripture_citation_count": total_scripture_cits,
        "internal_cross_reference_count": total_ccc_xrefs,
        "files": files_list,
    }
    write_deterministic_json(work_dir / "manifest.json", manifest_payload)
    update_catalog(
        repo_root=repo_root,
        division_count=len(files_list),
        node_count=TOTAL_PARAGRAPHS,
    )

    return {
        "divisions": len(files_list),
        "nodes": TOTAL_PARAGRAPHS,
        "citations": total_citations,
        "scripture_citations": total_scripture_cits,
        "internal_cross_references": total_ccc_xrefs,
    }


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    default_root = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(
        description=(
            "Build the zero-prose factual structural and citation index for the "
            "1992 Catechism of the Catholic Church (catechism-ccc)."
        )
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=default_root,
        help="Path to the CanonContextus repository root",
    )
    parser.add_argument(
        "--source-dir",
        "--cache-dir",
        dest="source_dir",
        type=Path,
        default=None,
        help=(
            "External cache directory for downloaded source HTML "
            "(defaults to <repo-root>/.cache/catechism-ccc; never committed to Git)"
        ),
    )
    parser.add_argument(
        "--skip-download",
        action="store_true",
        help="Do not download missing HTML files; fail if required cache files are absent",
    )
    parser.add_argument(
        "--skip-cross-refs",
        action="store_true",
        help="Skip fetching Second Edition marginal CCC cross-reference pages",
    )
    return parser.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    args = parse_args(argv)
    repo_root = args.repo_root.resolve()
    source_dir = (args.source_dir or (repo_root / ".cache" / WORK_SLUG)).resolve()

    catalog = VersificationCatalog(repo_root / "corpus" / "versification")
    stats = build_catechism_ccc_corpus(
        repo_root=repo_root,
        source_dir=source_dir,
        catalog=catalog,
        skip_download=args.skip_download,
        skip_cross_refs=args.skip_cross_refs,
    )
    print(
        f"Indexed {WORK_SLUG}: {stats['divisions']} divisions, "
        f"{stats['nodes']} paragraph nodes, {stats['citations']} citations "
        f"({stats['scripture_citations']} Douay-Rheims Scripture, "
        f"{stats['internal_cross_references']} internal CCC cross-references)."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
