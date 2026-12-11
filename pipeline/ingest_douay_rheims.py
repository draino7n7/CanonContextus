#!/usr/bin/env python3
"""
Deterministic Zero-Dependency 1899 Douay-Rheims Catholic Bible & TSK Cross-Reference Encoder.

Ingests strictly unrestricted pre-1931 public-domain sources:
  1. eBible.org engDRA USFM (Douay-Rheims 1899 American Edition):
     https://ebible.org/find/details.php?id=engDRA
     https://ebible.org/Scriptures/engDRA_usfm.zip
  2. Project Gutenberg eBook #1581 (1899 Douay-Rheims with Bishop Challoner's
     annotations and Sirach / Lamentations Prologues):
     https://www.gutenberg.org/ebooks/1581
     https://www.gutenberg.org/cache/epub/1581/pg1581.txt
  3. CrossWire Public-Domain Treasury of Scripture Knowledge (c. 1880) + eBible.org
     Public-Domain KJV slot alignment (eng-kjv2006) mapped via VersificationCatalog
     to canonical douay-rheims:<OSIS>.<Chapter>.<Verse> node IDs:
     https://www.crosswire.org/sword/modules/ModInfo.jsp?modName=TSK
     https://ebible.org/find/details.php?id=eng-kjv2006

Produces:
  - corpus/works/douay-rheims/manifest.json
  - corpus/works/douay-rheims/OT-01_Genesis.json .. NT-27_Revelation.json (73 files)
  - corpus/links/scripture_cross_references_01_pentateuch.json .. _06_epistles_apocalypse.json
  - Updates corpus/catalog.json

All scripts use only the Python 3.11+ standard library and are dedicated to the
public domain under The Unlicense.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import re
import struct
import sys
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple
import urllib.request
import zipfile
import zlib

if __package__ in (None, ""):
    _PIPELINE_DIR = str(Path(__file__).resolve().parent)
    if _PIPELINE_DIR not in sys.path:
        sys.path.insert(0, _PIPELINE_DIR)
    from citations import CitationContext, CitationParser, serialize_citations
    from versification import BookInfo, VersificationCatalog
else:
    from .citations import CitationContext, CitationParser, serialize_citations
    from .versification import BookInfo, VersificationCatalog

WORK_SLUG = "douay-rheims"
WORK_TITLE = "Douay-Rheims Catholic Bible (1899)"
TEXT_STATUS = "public_domain"
SCHEMA_VERSION = "1.0.0"

ENGDRA_DETAILS_URL = "https://ebible.org/find/details.php?id=engDRA"
ENGDRA_USFM_ZIP_URL = "https://ebible.org/Scriptures/engDRA_usfm.zip"
PG1581_DETAILS_URL = "https://www.gutenberg.org/ebooks/1581"
PG1581_TXT_URL = "https://www.gutenberg.org/cache/epub/1581/pg1581.txt"
TSK_DETAILS_URL = "https://www.crosswire.org/sword/modules/ModInfo.jsp?modName=TSK"
TSK_ZIP_URL = "https://www.crosswire.org/ftpmirror/pub/sword/packages/rawzip/TSK.zip"
ENGKJV_DETAILS_URL = "https://ebible.org/find/details.php?id=eng-kjv2006"
ENGKJV_USFM_ZIP_URL = "https://ebible.org/Scriptures/eng-kjv2006_usfm.zip"

USER_AGENT = "CanonContextus-Ingest/1.0 (+https://canoncontextus.org)"

_STRONGS_RE = re.compile(r"\\w\s+([^|\\]+?)\|[^\\]*?\\w\*")
_USFM_FOOTNOTE_RE = re.compile(r"\\f\s+(.*?)\\f\*", re.DOTALL)
_USFM_XREF_RE = re.compile(r"\\x\s+(.*?)\\x\*", re.DOTALL)
_USFM_INLINE_SUBMARKER_RE = re.compile(r"\\[a-zA-Z0-9+*-]+\s*")
_HTML_TAG_RE = re.compile(r"<[A-Za-z/][^>]*>")

_PG_CHAPTER_HDR_RE = re.compile(r"^([A-Za-z0-9 ’'.,-]+?)\s+Chapter\s+(\d+)\s*$")
_PG_VERSE_RE = re.compile(r"^(\d+|9a):(\d+)\.?\s*(.*)$", re.DOTALL)
_PG_ALL_CAPS_RE = re.compile(r"^[A-Z0-9 ,.’'\-:;]+$")

_SCRIPREF_RE = re.compile(r'<scripRef(?:\s+passage="[^"]*")?>(.*?)</scripRef>', re.DOTALL)

POETIC_WHOLE_BOOKS: Set[str] = {"Ps", "Song", "Prov", "Wis"}
POETIC_PROLOGUE_BOOKS: Set[str] = {"Sir", "Lam"}
_PS118_SECTION_HEADERS: Set[str] = {
    "ALEPH.", "BETH.", "GIMEL.", "DALETH.", "HE.", "VAU.", "ZAIN.", "HETH.",
    "TETH.", "JOD.", "CAPH.", "LAMED.", "MEM.", "NUN.", "SAMECH.", "AIN.",
    "PHE.", "SADE.", "COPH.", "RES.", "SIN.", "TAU.", "THAU.",
}
_SENTENCE_END_RE = re.compile(r'[.?!][\'")\]’”*]*$')
_COLON_SUBORD_RE = re.compile(
    r"^(?:Who|Whom|Whose|Which|Where|Whereby|Wherein|Whereof|That|Until|Till|Although|Though)\b"
)
_TRANSITION_OPENER_RE = re.compile(
    r"^(?:And it came to pass|Now it came to pass|In those days|After these things|"
    r"And after these things|After this|The next day|In the meantime|When therefore|"
    r"And when|Now when|But when|Then |Therefore |Moreover |Nevertheless |Wherefore |"
    r"Now |And the Lord|And Jesus|Then Jesus|Jesus therefore|And Mary|And he said|"
    r"And they said|Hear |Thus saith|Amen, amen|Finally|Lastly)\b"
)
_EXPLANATORY_OPENER_RE = re.compile(r"^(?:For |Because )")

PROSE_MIN_PARAGRAPH_VERSES = 4
PROSE_TARGET_PARAGRAPH_VERSES = 7
PROSE_MAX_PARAGRAPH_VERSES = 12
POETRY_MAX_STANZA_VERSES = 14

# Mapping from CrossWire TSK book abbreviations to canonical OSIS IDs
TSK_BOOK_MAP: Dict[str, str] = {
    "Ge": "Gen",
    "Ex": "Exod",
    "Le": "Lev",
    "Nu": "Num",
    "De": "Deut",
    "Jos": "Josh",
    "Josh": "Josh",
    "Jud": "Judg",
    "Judg": "Judg",
    "Ru": "Ruth",
    "1Sa": "1Sam",
    "2Sa": "2Sam",
    "1Ki": "1Kgs",
    "2Ki": "2Kgs",
    "1Ch": "1Chr",
    "2Ch": "2Chr",
    "Ezr": "Ezra",
    "Ne": "Neh",
    "Es": "Esth",
    "Job": "Job",
    "Ps": "Ps",
    "Pr": "Prov",
    "Ec": "Eccl",
    "So": "Song",
    "Isa": "Isa",
    "Jer": "Jer",
    "La": "Lam",
    "Eze": "Ezek",
    "Da": "Dan",
    "Ho": "Hos",
    "Joe": "Joel",
    "Am": "Amos",
    "Ob": "Obad",
    "Jon": "Jonah",
    "Mic": "Mic",
    "Na": "Nah",
    "Hab": "Hab",
    "Zep": "Zeph",
    "Hag": "Hag",
    "Zec": "Zech",
    "Mal": "Mal",
    "Mt": "Matt",
    "Mr": "Mark",
    "Lu": "Luke",
    "Joh": "John",
    "Ac": "Acts",
    "Ro": "Rom",
    "1Co": "1Cor",
    "2Co": "2Cor",
    "Ga": "Gal",
    "Eph": "Eph",
    "Php": "Phil",
    "Col": "Col",
    "1Th": "1Thess",
    "2Th": "2Thess",
    "1Ti": "1Tim",
    "2Ti": "2Tim",
    "Tit": "Titus",
    "Phm": "Phlm",
    "Heb": "Heb",
    "Jas": "Jas",
    "1Pe": "1Pet",
    "2Pe": "2Pet",
    "1Jo": "1John",
    "2Jo": "2John",
    "3Jo": "3John",
    "Jude": "Jude",
    "Re": "Rev",
}

SINGLE_CHAPTER_OSIS: Set[str] = {"Obad", "Phlm", "2John", "3John", "Jude"}

# Logical division buckets to keep every corpus/links/*.json file well below 50 MB
LINK_DIVISIONS: Tuple[Tuple[str, str, Tuple[int, int]], ...] = (
    (
        "scripture_cross_references_01_pentateuch.json",
        "Treasury of Scripture Knowledge Cross-References: Pentateuch (Genesis to Deuteronomy)",
        (1, 5),
    ),
    (
        "scripture_cross_references_02_historical.json",
        "Treasury of Scripture Knowledge Cross-References: Historical Books (Josue to Esther)",
        (6, 19),
    ),
    (
        "scripture_cross_references_03_wisdom.json",
        "Treasury of Scripture Knowledge Cross-References: Wisdom & Psalms (Job to Ecclesiasticus)",
        (20, 26),
    ),
    (
        "scripture_cross_references_04_prophets.json",
        "Treasury of Scripture Knowledge Cross-References: Prophetic Books & Machabees (Isaias to 2 Machabees)",
        (27, 46),
    ),
    (
        "scripture_cross_references_05_gospels_acts.json",
        "Treasury of Scripture Knowledge Cross-References: Gospels & Acts (Matthew to Acts)",
        (47, 51),
    ),
    (
        "scripture_cross_references_06_epistles_apocalypse.json",
        "Treasury of Scripture Knowledge Cross-References: Epistles & Apocalypse (Romans to Apocalypse)",
        (52, 73),
    ),
)


@dataclass
class ParsedUSFMBook:
    """In-memory representation of a parsed USFM book."""

    usfm_id: str
    chapters: Dict[str, Dict[str, Dict[str, Any]]]


def write_deterministic_json(path: Path, payload: Any) -> None:
    """Write UTF-8 JSON (without BOM, LF line endings) with indent=2, ensure_ascii=False, and trailing newline."""
    path.parent.mkdir(parents=True, exist_ok=True)
    serialized = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(serialized)


def download_if_missing(url: str, dest: Path, skip_download: bool = False) -> Path:
    """Download `url` to `dest` if missing, or raise FileNotFoundError when `skip_download` is True."""
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    if skip_download:
        raise FileNotFoundError(
            f"Missing cached source file {dest} and --skip-download is set."
        )
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = resp.read()
    dest.write_bytes(data)
    return dest


def ensure_usfm_dir(
    source_dir: Path,
    usfm_dir_override: Optional[Path] = None,
    skip_download: bool = False,
) -> Path:
    """Locate or download and extract the engDRA USFM directory."""
    if usfm_dir_override is not None:
        if not usfm_dir_override.exists():
            raise FileNotFoundError(f"USFM directory does not exist: {usfm_dir_override}")
        return usfm_dir_override

    extracted = source_dir / "engDRA" / "usfm"
    if extracted.exists() and any(extracted.glob("*.usfm")):
        return extracted

    zip_path = download_if_missing(
        ENGDRA_USFM_ZIP_URL,
        source_dir / "engDRA" / "engDRA_usfm.zip",
        skip_download=skip_download,
    )
    extracted.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path) as zf:
        zf.extractall(extracted)
    return extracted


def ensure_engkjv_usfm_dir(
    source_dir: Path,
    skip_download: bool = False,
) -> Path:
    """Locate or download and extract the public-domain eng-kjv2006 USFM directory."""
    kjv_usfm_dir = source_dir / "eng_kjv" / "usfm"
    if kjv_usfm_dir.exists() and any(kjv_usfm_dir.glob("*.usfm")):
        return kjv_usfm_dir

    kjv_zip = download_if_missing(
        ENGKJV_USFM_ZIP_URL,
        source_dir / "eng_kjv" / "eng-kjv2006_usfm.zip",
        skip_download=skip_download,
    )
    kjv_usfm_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(kjv_zip) as zf:
        zf.extractall(kjv_usfm_dir)
    return kjv_usfm_dir


def _clean_usfm_note_payload(raw_note: str, note_kind: str) -> str:
    """Clean internal USFM markers from an extracted \\f or \\x note block."""
    # Remove caller token at start ("+ ", "- ", or single caller token)
    text = raw_note.strip()
    text = re.sub(r"^(?:[+-]|[a-zA-Z0-9])\s+", "", text)
    if note_kind == "f":
        # Drop \fr reference tag if duplicated before \ft, or turn \fr into readable prefix
        text = re.sub(r"\\fqa\s*", "", text)
        text = re.sub(r"\\fq\s*", "", text)
        text = re.sub(r"\\ft\s*", "", text)
        text = re.sub(r"\\fr\s*", "", text)
        text = re.sub(r"\\fk\s*", "", text)
    else:
        text = re.sub(r"\\xo\s*", "", text)
        text = re.sub(r"\\xt\s*", "", text)
    text = _USFM_INLINE_SUBMARKER_RE.sub("", text)
    text = _HTML_TAG_RE.sub("", text)
    return re.sub(r"\s+", " ", text).strip()


def clean_usfm_fragment(raw_text: str) -> Tuple[str, List[str], List[str]]:
    """
    Strip Strong's tags and inline USFM/HTML markers from a verse line fragment,
    extracting any inline \\f ... \\f* footnotes and \\x ... \\x* cross-references.
    """
    footnotes: List[str] = []
    xrefs: List[str] = []

    def _collect_f(match: re.Match[str]) -> str:
        cleaned = _clean_usfm_note_payload(match.group(1), "f")
        if cleaned:
            footnotes.append(cleaned)
        return " "

    def _collect_x(match: re.Match[str]) -> str:
        cleaned = _clean_usfm_note_payload(match.group(1), "x")
        if cleaned:
            xrefs.append(cleaned)
        return " "

    text = _USFM_FOOTNOTE_RE.sub(_collect_f, raw_text)
    text = _USFM_XREF_RE.sub(_collect_x, text)
    text = _STRONGS_RE.sub(r"\1", text)
    # Strip any residual USFM markers such as \+w, \nd, \add, \wj, etc.
    text = re.sub(r"\\\+?[a-zA-Z0-9]+\*?", " ", text)
    text = _HTML_TAG_RE.sub("", text)
    text = re.sub(r"\s+([,.;:?!])", r"\1", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text, footnotes, xrefs


def parse_usfm_book(usfm_text: str) -> ParsedUSFMBook:
    """Parse a single USFM book file into chapters -> verses with extracted USFM notes/xrefs."""
    id_match = re.search(r"^\\id\s+(\S+)", usfm_text, re.MULTILINE)
    if not id_match:
        raise ValueError("Missing \\id header in USFM file.")
    usfm_id = id_match.group(1).strip().upper()

    chapters: Dict[str, Dict[str, Dict[str, Any]]] = {}
    cur_ch: Optional[str] = None
    cur_v: Optional[str] = None
    text_parts: List[str] = []
    notes_acc: List[str] = []
    xrefs_acc: List[str] = []

    def _flush() -> None:
        nonlocal text_parts, notes_acc, xrefs_acc
        if cur_ch is None or cur_v is None:
            return
        combined = re.sub(r"\s+", " ", " ".join(text_parts)).strip()
        combined = re.sub(r"\s+([,.;:?!])", r"\1", combined)
        entry: Dict[str, Any] = {"text": combined}
        if notes_acc:
            entry["usfm_footnotes"] = list(notes_acc)
        if xrefs_acc:
            entry["usfm_xrefs"] = list(xrefs_acc)
        chapters[cur_ch][cur_v] = entry
        text_parts = []
        notes_acc = []
        xrefs_acc = []

    skip_prefixes = ("\\id", "\\usfm", "\\ide", "\\sts", "\\rem", "\\h", "\\toc", "\\mt", "\\cl", "\\is", "\\ip", "\\iot", "\\io")

    for line in usfm_text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        m_ch = re.match(r"^\\c\s+(\S+)", stripped)
        if m_ch:
            _flush()
            cur_ch = m_ch.group(1).strip()
            chapters.setdefault(cur_ch, {})
            cur_v = None
            continue

        m_v = re.match(r"^\\v\s+(\d+)\s*(.*)$", stripped)
        if m_v:
            _flush()
            if cur_ch is None:
                raise ValueError(f"Verse {m_v.group(1)} encountered before \\c chapter header in {usfm_id}.")
            cur_v = m_v.group(1)
            cleaned, fns, xrs = clean_usfm_fragment(m_v.group(2))
            if cleaned:
                text_parts.append(cleaned)
            notes_acc.extend(fns)
            xrefs_acc.extend(xrs)
            continue

        if stripped.startswith(skip_prefixes):
            continue

        if cur_v is not None:
            # Strip leading paragraph/poetry markers like \p, \q1, \q2, \m, \li1
            body_line = re.sub(r"^\\[a-zA-Z]+\d*\*?\s*", "", stripped)
            if body_line:
                cleaned, fns, xrs = clean_usfm_fragment(body_line)
                if cleaned:
                    text_parts.append(cleaned)
                notes_acc.extend(fns)
                xrefs_acc.extend(xrs)

    _flush()
    return ParsedUSFMBook(usfm_id=usfm_id, chapters=chapters)


def parse_pg1581_challoner_notes_and_prologues(
    pg_text: str, catalog: VersificationCatalog
) -> Tuple[Dict[Tuple[str, str, str], List[str]], Dict[str, str]]:
    """
    Extract Bishop Challoner's authentic footnotes and the Sirach / Lamentations
    Prologues from Project Gutenberg eBook #1581, aligned to 1899 Vulgate verse IDs.

    Returns:
      - notes_by_coord: {(osis, chapter_str, verse_str): [note1, ...]}
      - prologues: {"Sir": prologue_text, "Lam": prologue_text}
    """
    start_marker = "*** START OF THE PROJECT GUTENBERG"
    end_marker = "*** END OF THE PROJECT GUTENBERG"
    start_idx = pg_text.find(start_marker)
    end_idx = pg_text.find(end_marker)
    if start_idx != -1 and end_idx != -1:
        body = pg_text[start_idx:end_idx]
    else:
        body = pg_text

    genesis_start = body.find("THE BOOK OF GENESIS")
    if genesis_start == -1:
        raise ValueError("Could not locate 'THE BOOK OF GENESIS' in Project Gutenberg #1581 text.")
    body_main = body[genesis_start:]
    paras = re.split(r"\r?\n\s*\r?\n", body_main)

    # Extract Prologues for Ecclesiasticus (Sir) and Lamentations (Lam)
    prologues: Dict[str, str] = {}
    for idx, raw_p in enumerate(paras):
        pf = re.sub(r"\s+", " ", raw_p.strip())
        if pf == "THE PROLOGUE." and idx + 1 < len(paras):
            next_pf = re.sub(r"\s+", " ", paras[idx + 1].strip())
            if next_pf.startswith("The knowledge of many and great things"):
                prologues["Sir"] = next_pf
        elif pf == "PREFACE" and idx + 1 < len(paras):
            next_pf = re.sub(r"\s+", " ", paras[idx + 1].strip())
            if next_pf.startswith("And it came to pass, after Israel"):
                prologues["Lam"] = next_pf
                if idx + 2 < len(paras):
                    note_pf = re.sub(r"\s+", " ", paras[idx + 2].strip())
                    if note_pf.startswith("And it came to pass, etc."):
                        prologues["Lam_note"] = note_pf

    # Identify next-book header/intro paragraphs that precede "<NextBook> Chapter 1"
    is_frontmatter = [False] * len(paras)
    ps118_headers = {
        "ALEPH.", "BETH.", "GIMEL.", "DALETH.", "HE.", "VAU.", "ZAIN.", "HETH.",
        "TETH.", "JOD.", "CAPH.", "LAMED.", "MEM.", "NUN.", "SAMECH.", "AIN.",
        "PHE.", "SADE.", "COPH.", "RES.", "SIN.", "THAU.",
        "THE PARABLES OF SOLOMON", "THE PRAYER OF JEREMIAS THE PROPHET",
    }
    for i, raw_p in enumerate(paras):
        pf = re.sub(r"\s+", " ", raw_p.strip())
        if not pf:
            continue
        if _PG_ALL_CAPS_RE.match(pf) and len(pf) > 3 and pf not in ps118_headers:
            for j in range(i, min(len(paras), i + 8)):
                pj = re.sub(r"\s+", " ", paras[j].strip())
                m_ch = _PG_CHAPTER_HDR_RE.match(pj)
                if m_ch and m_ch.group(2) == "1":
                    for k in range(i, j):
                        is_frontmatter[k] = True
                    break

    by_vtitle: Dict[str, BookInfo] = {b.vulgate_title: b for b in catalog.all_books()}
    title_alias = {"Psalms": "Psalms", "Acts": "Acts of the Apostles"}

    notes_by_coord: Dict[Tuple[str, str, str], List[str]] = {}
    if "Lam_note" in prologues:
        notes_by_coord[("Lam", "P", "1")] = [prologues.pop("Lam_note")]

    cur_book: Optional[str] = None
    cur_ch: Optional[int] = None
    cur_verse: Optional[int] = None
    cur_v_prefix: Optional[str] = None

    for i, raw_p in enumerate(paras):
        if is_frontmatter[i]:
            continue
        p = raw_p.strip()
        if not p:
            continue
        pf = re.sub(r"\s+", " ", p)

        m_ch = _PG_CHAPTER_HDR_RE.match(pf)
        if m_ch:
            mapped_title = title_alias.get(m_ch.group(1), m_ch.group(1))
            binfo = by_vtitle.get(mapped_title)
            if binfo is None:
                binfo = catalog.get_book(mapped_title, scheme="vulgate")
            cur_book = binfo.osis
            cur_ch = int(m_ch.group(2))
            cur_verse = None
            cur_v_prefix = None
            continue

        if cur_book is None or cur_ch is None:
            continue

        m_v = _PG_VERSE_RE.match(pf)
        if m_v and (m_v.group(1) == str(cur_ch) or (cur_book == "Ps" and cur_ch == 9 and m_v.group(1) == "9a")):
            cur_v_prefix = m_v.group(1)
            cur_verse = int(m_v.group(2))
            continue

        if cur_verse is None:
            continue

        # Exclude structural dividers / non-footnote verse continuations in PG 1581
        if cur_book == "Ps" and cur_ch == 118 and _PG_ALL_CAPS_RE.match(pf):
            continue
        if cur_book == "Ps" and cur_ch == 9 and pf.startswith("Psalm 10 according to the Hebrews"):
            continue
        if pf in {"THE PARABLES OF SOLOMON", "THE PRAYER OF JEREMIAS THE PROPHET"}:
            continue
        if cur_book == "Job" and cur_ch == 31 and pf == "The words of Job are ended.":
            continue
        if cur_book == "Neh" and cur_ch == 7 and pf.startswith("(Hitherto is related"):
            continue

        # Align PG 1581 chapter/verse quirks onto exact 1899 Vulgate engDRA coordinates
        target_ch = cur_ch
        target_v = cur_verse
        if cur_book == "Ps" and cur_v_prefix == "9a":
            target_ch = 9
            target_v = 21 + cur_verse
        elif cur_book == "Ps" and cur_ch == 115:
            target_v = cur_verse - 9
        elif cur_book == "Ps" and cur_ch == 147:
            target_v = cur_verse - 11

        # Split merged Judg 19:10 / Ver. 16 footnote cleanly onto its respective verse
        split_ver = re.search(r"\u2014\s*Ver\.\s*(\d+)\.\s*(.+)$", pf)
        if split_ver:
            head_note = pf[: split_ver.start()].strip()
            split_v_str = split_ver.group(1)
            split_note = split_ver.group(2).strip()
            if head_note:
                notes_by_coord.setdefault((cur_book, str(target_ch), str(target_v)), []).append(head_note)
            if split_note:
                notes_by_coord.setdefault((cur_book, str(target_ch), split_v_str), []).append(split_note)
        else:
            notes_by_coord.setdefault((cur_book, str(target_ch), str(target_v)), []).append(pf)

    return notes_by_coord, prologues


def parse_pg1581_ps118_stanzas(pg_text: Optional[str]) -> Set[int]:
    """
    Extract Psalm 118 (`ALEPH` through `THAU`/`TAU`) 8-verse acrostic stanza openings
    from Project Gutenberg eBook #1581 text.
    """
    default_stanzas = {1 + 8 * i for i in range(22)}
    if not pg_text:
        return default_stanzas

    start_marker = "*** START OF THE PROJECT GUTENBERG"
    end_marker = "*** END OF THE PROJECT GUTENBERG"
    start_idx = pg_text.find(start_marker)
    end_idx = pg_text.find(end_marker)
    body = pg_text[start_idx:end_idx] if start_idx != -1 and end_idx != -1 else pg_text

    ch118_match = re.search(r"Psalms Chapter 118\b(.*)$", body, re.DOTALL)
    if not ch118_match:
        return default_stanzas
    section = ch118_match.group(1)
    next_ch = re.search(r"Psalms Chapter 119\b", section)
    if next_ch:
        section = section[: next_ch.start()]

    stanza_starts: Set[int] = set()
    expect_verse = False
    for raw_p in re.split(r"\r?\n\s*\r?\n", section):
        pf = re.sub(r"\s+", " ", raw_p.strip())
        if not pf:
            continue
        if pf in _PS118_SECTION_HEADERS:
            expect_verse = True
            continue
        if expect_verse:
            m_v = re.match(r"^118:(\d+)\.", pf)
            if m_v:
                stanza_starts.add(int(m_v.group(1)))
                expect_verse = False

    return stanza_starts if len(stanza_starts) == 22 else default_stanzas


def is_poetic_verse(osis: str, ch_key: str, verse_num: int) -> bool:
    """Return True when a Douay-Rheims verse belongs to a poetic/psalter book or section."""
    if osis in POETIC_WHOLE_BOOKS:
        return True
    if osis in POETIC_PROLOGUE_BOOKS:
        return ch_key != "P"
    if osis == "Job":
        ch_num = int(ch_key)
        return (3 <= ch_num <= 41) or (ch_num == 42 and 1 <= verse_num <= 6)
    return False


def parse_engkjv_flow_markers(
    kjv_usfm_dir: Path, catalog: VersificationCatalog
) -> Tuple[Dict[str, Dict[str, Set[int]]], Dict[str, Dict[str, Set[int]]]]:
    """
    Parse `\\p` paragraph markers and `\\b` poetic stanza markers from public-domain
    `eng-kjv2006` USFM files and map them to Douay-Rheims Vulgate coordinates via
    `VersificationCatalog`.
    """
    _, _, kjv_max_v = _build_kjv_slots_and_bounds(kjv_usfm_dir, catalog)
    by_usfm = {b.usfm: b for b in catalog.all_books()}
    kjv_p: Dict[str, Dict[str, Set[int]]] = {}
    kjv_b: Dict[str, Dict[str, Set[int]]] = {}

    for usfm_path in sorted(kjv_usfm_dir.glob("*.usfm")):
        raw = usfm_path.read_text(encoding="utf-8")
        m_id = re.search(r"^\\id\s+(\S+)", raw, re.MULTILINE)
        if not m_id:
            continue
        binfo = by_usfm.get(m_id.group(1).strip().upper())
        if binfo is None:
            continue

        cur_ch: Optional[int] = None
        pending_p = False
        pending_b = False

        for line in raw.splitlines():
            stripped = line.strip()
            if not stripped:
                continue
            m_ch = re.match(r"^\\c\s+(\d+)", stripped)
            if m_ch:
                cur_ch = int(m_ch.group(1))
                pending_p = False
                pending_b = False
                continue
            if stripped == "\\p":
                pending_p = True
                continue
            if stripped == "\\b":
                pending_b = True
                continue
            m_v = re.match(r"^\\v\s+(\d+)", stripped)
            if m_v and cur_ch is not None:
                v_num = int(m_v.group(1))
                if pending_p or pending_b:
                    mapped_ids = kjv_to_vulgate_ids(
                        binfo.osis, cur_ch, v_num, catalog, kjv_max_v
                    )
                    if mapped_ids:
                        _, coord = mapped_ids[0].split(":", 1)
                        d_osis, d_ch, d_v = coord.split(".")
                        d_v_int = int(d_v)
                        if pending_p:
                            kjv_p.setdefault(d_osis, {}).setdefault(d_ch, set()).add(d_v_int)
                        if pending_b:
                            kjv_b.setdefault(d_osis, {}).setdefault(d_ch, set()).add(d_v_int)
                pending_p = False
                pending_b = False

    return kjv_p, kjv_b


def _is_valid_prose_break(verses: Dict[str, Dict[str, Any]], verse_num: int) -> bool:
    """Return True when breaking before `verse_num` does not split a sentence mid-clause."""
    if verse_num <= 1 or str(verse_num - 1) not in verses:
        return True
    prev_txt = str(verses[str(verse_num - 1)]["text"]).strip()
    cur_txt = str(verses[str(verse_num)]["text"]).strip()
    if _SENTENCE_END_RE.search(prev_txt):
        return True
    if prev_txt.endswith(":") and not _COLON_SUBORD_RE.match(cur_txt):
        return True
    return False


def _subdivide_long_span(
    verses: Dict[str, Dict[str, Any]],
    span_start: int,
    span_end_exclusive: int,
    min_verses: int = PROSE_MIN_PARAGRAPH_VERSES,
    target_verses: int = PROSE_TARGET_PARAGRAPH_VERSES,
    max_verses: int = PROSE_MAX_PARAGRAPH_VERSES,
) -> List[int]:
    """
    Deterministically split an unbroken span `[span_start, span_end_exclusive)` at
    terminal sentence boundaries (`[.?!]`) into comfortable multi-verse sections.
    """
    breaks: List[int] = []
    cur = span_start
    while span_end_exclusive - cur > max_verses:
        lo = cur + min_verses
        hi = min(span_end_exclusive - min_verses, cur + max_verses)
        candidates = [
            v
            for v in range(lo, hi + 1)
            if _SENTENCE_END_RE.search(str(verses[str(v - 1)]["text"]).strip())
        ]
        if not candidates:
            candidates = [
                v
                for v in range(lo, span_end_exclusive - min_verses + 1)
                if _SENTENCE_END_RE.search(str(verses[str(v - 1)]["text"]).strip())
            ]
            if not candidates:
                break

        best_v = candidates[0]
        best_score = -(10**9)
        for v in candidates:
            cur_txt = str(verses[str(v)]["text"]).strip()
            score = -abs((v - cur) - target_verses)
            if _TRANSITION_OPENER_RE.match(cur_txt):
                score += 8
            if _EXPLANATORY_OPENER_RE.match(cur_txt):
                score -= 4
            if score > best_score:
                best_score = score
                best_v = v
        breaks.append(best_v)
        cur = best_v

    return breaks


def compute_chapter_flow_flags(
    osis: str,
    ch_key: str,
    verses: Dict[str, Dict[str, Any]],
    kjv_p: Dict[str, Dict[str, Set[int]]],
    kjv_b: Dict[str, Dict[str, Set[int]]],
    ps118_stanzas: Set[int],
) -> Tuple[Set[int], Set[int], Set[int]]:
    """
    Compute `(paragraph_starts, poetic_verses, stanza_starts)` for a single chapter.

    Ensures `paragraph_starts` and `poetic_verses` are strictly disjoint, `stanza_starts`
    is a subset of `poetic_verses`, and prose paragraphs never split mid-sentence.
    """
    v_nums = sorted(int(k) for k in verses.keys())
    prose_vs = [v for v in v_nums if not is_poetic_verse(osis, ch_key, v)]
    poetic_vs = [v for v in v_nums if is_poetic_verse(osis, ch_key, v)]

    para_starts: Set[int] = set()
    if prose_vs:
        p_lo, p_hi = prose_vs[0], prose_vs[-1] + 1
        para_starts.add(p_lo)
        if osis == "Esth" and ch_key == "10" and 4 in prose_vs:
            para_starts.add(4)
        if osis == "Dan" and ch_key == "3":
            for dv in (25, 51, 91):
                if dv in prose_vs:
                    para_starts.add(dv)

        raw_kjv_p = sorted(
            v for v in kjv_p.get(osis, {}).get(ch_key, set()) if p_lo < v < p_hi
        )
        for v in raw_kjv_p:
            if _is_valid_prose_break(verses, v):
                para_starts.add(v)
            else:
                for off in range(1, 4):
                    nv = v + off
                    if nv < p_hi and _is_valid_prose_break(verses, nv):
                        if not any(abs(nv - ex) <= 1 for ex in para_starts):
                            para_starts.add(nv)
                        break

        sorted_p = sorted(para_starts)
        bounds = [*sorted_p, p_hi]
        for idx in range(len(sorted_p)):
            para_starts.update(_subdivide_long_span(verses, bounds[idx], bounds[idx + 1]))

    stanza_starts: Set[int] = set()
    if poetic_vs:
        q_lo, q_hi = poetic_vs[0], poetic_vs[-1] + 1
        stanza_starts.add(q_lo)

        if osis == "Ps":
            if ch_key == "118":
                stanza_starts.update(v for v in ps118_stanzas if q_lo <= v < q_hi)
            else:
                for v in sorted(kjv_b.get("Ps", {}).get(ch_key, set())):
                    if q_lo < v < q_hi:
                        prev_txt = str(verses[str(v - 1)]["text"]).strip()
                        if prev_txt and prev_txt[-1].isalpha():
                            for off in range(1, 3):
                                nv = v + off
                                if nv < q_hi and _SENTENCE_END_RE.search(
                                    str(verses[str(nv - 1)]["text"]).strip()
                                ):
                                    stanza_starts.add(nv)
                                    break
                        else:
                            stanza_starts.add(v)
        elif osis == "Lam" and ch_key == "3":
            prev_prefix: Optional[str] = None
            for v in poetic_vs:
                prefix = str(verses[str(v)]["text"]).split(".", 1)[0].strip()
                if prefix != prev_prefix:
                    stanza_starts.add(v)
                    prev_prefix = prefix
        else:
            raw_kjv_stanzas = sorted(
                v for v in kjv_p.get(osis, {}).get(ch_key, set()) if q_lo < v < q_hi
            )
            for v in raw_kjv_stanzas:
                if _is_valid_prose_break(verses, v):
                    stanza_starts.add(v)
                else:
                    for off in range(1, 3):
                        nv = v + off
                        if nv < q_hi and _is_valid_prose_break(verses, nv):
                            stanza_starts.add(nv)
                            break

            sorted_s = sorted(stanza_starts)
            bounds = [*sorted_s, q_hi]
            for idx in range(len(sorted_s)):
                stanza_starts.update(
                    _subdivide_long_span(
                        verses,
                        bounds[idx],
                        bounds[idx + 1],
                        min_verses=PROSE_MIN_PARAGRAPH_VERSES,
                        target_verses=PROSE_TARGET_PARAGRAPH_VERSES,
                        max_verses=POETRY_MAX_STANZA_VERSES,
                    )
                )

    return para_starts, set(poetic_vs), stanza_starts


def _build_valid_node_sets(
    parsed_books: Dict[str, ParsedUSFMBook]
) -> Tuple[Set[str], Set[str]]:
    """Build exact sets of valid verse-level and chapter-level canonical node IDs."""
    valid_verses: Set[str] = set()
    valid_chapters: Set[str] = set()
    for osis, book in parsed_books.items():
        for ch_key, verses in book.chapters.items():
            valid_chapters.add(f"{WORK_SLUG}:{osis}.{ch_key}")
            for v_key in verses:
                valid_verses.add(f"{WORK_SLUG}:{osis}.{ch_key}.{v_key}")
    return valid_verses, valid_chapters


def _extract_verse_citations(
    parser: CitationParser,
    catalog: VersificationCatalog,
    osis: str,
    ch_key: str,
    notes: Sequence[str],
    xrefs: Sequence[str],
    valid_verses: Set[str],
    valid_chapters: Set[str],
) -> List[Dict[str, Any]]:
    """Extract, validate, and deduplicate Vulgate citations from footnotes and USFM xrefs."""
    binfo = catalog.get_book(osis, scheme="vulgate")
    ch_val: Any = "P" if ch_key == "P" else int(ch_key)
    seen_keys: Set[Tuple[str, str, Tuple[str, ...]]] = set()
    collected: List[Dict[str, Any]] = []

    for source_text in [*notes, *xrefs]:
        ctx = CitationContext(scheme="vulgate", book=binfo, chapter=ch_val)
        extracted = parser.extract_citations(source_text, scheme="vulgate", context=ctx)
        for cit in extracted:
            valid_targets = [
                t
                for t in cit.targets
                if (t in valid_verses if cit.granularity == "verse" else t in valid_chapters)
            ]
            if not valid_targets:
                continue
            item = cit.to_dict(include_dual_label=False)
            item["target"] = valid_targets[0]
            item["targets"] = valid_targets
            dedup_key = (item["target"], item["raw"], tuple(valid_targets))
            if dedup_key in seen_keys:
                continue
            seen_keys.add(dedup_key)
            collected.append(item)

    return collected


def build_douay_rheims_corpus(
    repo_root: Path,
    usfm_dir: Path,
    pg_path: Optional[Path],
    catalog: VersificationCatalog,
    source_dir: Optional[Path] = None,
    kjv_usfm_dir: Optional[Path] = None,
    skip_download: bool = False,
) -> Dict[str, Any]:
    """
    Build all 73 Douay-Rheims book JSON payloads and manifest.json, and register
    `douay-rheims` in `corpus/catalog.json`.
    """
    by_usfm: Dict[str, BookInfo] = {b.usfm: b for b in catalog.all_books()}
    parsed_by_osis: Dict[str, ParsedUSFMBook] = {}

    for usfm_file in sorted(usfm_dir.glob("*.usfm")):
        parsed = parse_usfm_book(usfm_file.read_text(encoding="utf-8"))
        binfo = by_usfm.get(parsed.usfm_id)
        if binfo is None:
            continue
        parsed_by_osis[binfo.osis] = parsed

    if len(parsed_by_osis) != 73:
        raise ValueError(f"Expected 73 canonical USFM books, parsed {len(parsed_by_osis)}.")

    pg_notes: Dict[Tuple[str, str, str], List[str]] = {}
    pg_prologues: Dict[str, str] = {}
    pg_text: Optional[str] = None
    if pg_path is not None and pg_path.exists():
        pg_text = pg_path.read_text(encoding="utf-8")
        pg_notes, pg_prologues = parse_pg1581_challoner_notes_and_prologues(
            pg_text, catalog
        )

    resolved_kjv_dir = kjv_usfm_dir or ensure_engkjv_usfm_dir(
        source_dir or (repo_root / ".cache"),
        skip_download=skip_download,
    )
    kjv_p, kjv_b = parse_engkjv_flow_markers(resolved_kjv_dir, catalog)
    ps118_stanzas = parse_pg1581_ps118_stanzas(pg_text)

    # Inject Sirach & Lamentations Prologues ("P") when available and marked has_prologue
    for binfo in catalog.all_books():
        if binfo.has_prologue and binfo.osis in pg_prologues:
            pbook = parsed_by_osis[binfo.osis]
            if "P" not in pbook.chapters:
                new_chapters: Dict[str, Dict[str, Dict[str, Any]]] = {
                    "P": {"1": {"text": pg_prologues[binfo.osis]}}
                }
                new_chapters.update(pbook.chapters)
                pbook.chapters = new_chapters

    valid_verses, valid_chapters = _build_valid_node_sets(parsed_by_osis)
    citation_parser = CitationParser(catalog=catalog)

    work_dir = repo_root / "corpus" / "works" / WORK_SLUG
    work_dir.mkdir(parents=True, exist_ok=True)

    manifest_files: List[str] = []
    total_verses = 0
    total_footnotes = 0
    total_citations = 0

    for binfo in catalog.all_books():
        pbook = parsed_by_osis[binfo.osis]
        # Verify numeric chapter/verse counts against books.json
        for ch_str, exp_count in binfo.vulgate_chapter_verses.items():
            actual_verses = pbook.chapters.get(ch_str, {})
            if len(actual_verses) != exp_count:
                raise ValueError(
                    f"{binfo.osis} chapter {ch_str}: expected {exp_count} verses per books.json, "
                    f"found {len(actual_verses)}."
                )

        ordered_chapters: Dict[str, Dict[str, Dict[str, Any]]] = {}
        ordered_ch_keys: List[str] = []
        if "P" in pbook.chapters:
            ordered_ch_keys.append("P")
        ordered_ch_keys.extend(
            sorted((k for k in pbook.chapters if k != "P"), key=lambda x: int(x))
        )

        for ch_key in ordered_ch_keys:
            ch_verses = pbook.chapters[ch_key]
            para_starts, poetic_vs, stanza_starts = compute_chapter_flow_flags(
                osis=binfo.osis,
                ch_key=ch_key,
                verses=ch_verses,
                kjv_p=kjv_p,
                kjv_b=kjv_b,
                ps118_stanzas=ps118_stanzas,
            )
            out_ch: Dict[str, Dict[str, Any]] = {}
            for v_key in sorted(ch_verses.keys(), key=lambda x: int(x)):
                raw_v = ch_verses[v_key]
                v_text = raw_v["text"]
                if not v_text:
                    raise ValueError(f"Empty verse text at {binfo.osis} {ch_key}:{v_key}.")

                combined_notes: List[str] = []
                for note in raw_v.get("usfm_footnotes", []):
                    if note not in combined_notes:
                        combined_notes.append(note)
                for note in pg_notes.get((binfo.osis, ch_key, v_key), []):
                    if note not in combined_notes:
                        combined_notes.append(note)

                usfm_xrefs: List[str] = raw_v.get("usfm_xrefs", [])
                cits = _extract_verse_citations(
                    parser=citation_parser,
                    catalog=catalog,
                    osis=binfo.osis,
                    ch_key=ch_key,
                    notes=combined_notes,
                    xrefs=usfm_xrefs,
                    valid_verses=valid_verses,
                    valid_chapters=valid_chapters,
                )

                v_num = int(v_key)
                verse_obj: Dict[str, Any] = {"text": v_text}
                if v_num in para_starts:
                    verse_obj["paragraph_start"] = True
                if v_num in poetic_vs:
                    verse_obj["poetry"] = True
                if v_num in stanza_starts:
                    verse_obj["stanza_start"] = True
                if combined_notes:
                    verse_obj["footnotes"] = combined_notes
                    total_footnotes += len(combined_notes)
                if cits:
                    verse_obj["citations"] = cits
                    total_citations += len(cits)
                out_ch[v_key] = verse_obj
                total_verses += 1
            ordered_chapters[ch_key] = out_ch

        filename = f"{binfo.code}.json"
        manifest_files.append(filename)
        book_payload = {
            "schema_version": SCHEMA_VERSION,
            "work": WORK_SLUG,
            "work_title": WORK_TITLE,
            "text_status": TEXT_STATUS,
            "order": binfo.order,
            "testament": binfo.testament,
            "testament_order": binfo.testament_order,
            "code": binfo.code,
            "book": binfo.osis,
            "osis": binfo.osis,
            "usfm": binfo.usfm,
            "vulgate_title": binfo.vulgate_title,
            "modern_title": binfo.modern_title,
            "deuterocanonical": binfo.deuterocanonical,
            "has_prologue": binfo.has_prologue,
            "chapters": ordered_chapters,
        }
        write_deterministic_json(work_dir / filename, book_payload)

    manifest_payload = {
        "schema_version": SCHEMA_VERSION,
        "work": WORK_SLUG,
        "work_title": WORK_TITLE,
        "text_status": TEXT_STATUS,
        "language": "en",
        "edition": "The Holy Bible, Translated from the Latin Vulgate, revised by Bishop Richard Challoner (1749-1752), published by John Murphy Company, Baltimore, 1899",
        "imprimatur": "James Cardinal Gibbons, Archbishop of Baltimore (September 1, 1899)",
        "versification_scheme": "vulgate",
        "primary_sources": [
            ENGDRA_DETAILS_URL,
            PG1581_DETAILS_URL,
        ],
        "book_count": len(manifest_files),
        "verse_count": total_verses,
        "footnote_count": total_footnotes,
        "citation_count": total_citations,
        "files": manifest_files,
    }
    write_deterministic_json(work_dir / "manifest.json", manifest_payload)
    update_master_catalog(repo_root / "corpus" / "catalog.json")

    return {
        "books": len(manifest_files),
        "verses": total_verses,
        "footnotes": total_footnotes,
        "citations": total_citations,
        "valid_verses": valid_verses,
    }


def update_master_catalog(catalog_path: Path) -> None:
    """Register `douay-rheims` in `corpus/catalog.json` idempotently."""
    if catalog_path.exists():
        catalog_data = json.loads(catalog_path.read_text(encoding="utf-8"))
    else:
        catalog_data = {
            "schema_version": SCHEMA_VERSION,
            "project": "Canon Contextus",
            "website": "https://canoncontextus.org",
            "license": "The Unlicense (Public Domain)",
            "works": [],
        }

    entry = {
        "work": WORK_SLUG,
        "work_title": WORK_TITLE,
        "text_status": TEXT_STATUS,
        "language": "en",
        "versification_scheme": "vulgate",
        "book_count": 73,
        "manifest": f"works/{WORK_SLUG}/manifest.json",
    }
    works = [w for w in catalog_data.get("works", []) if w.get("work") != WORK_SLUG]
    works.insert(0, entry)
    catalog_data["works"] = works
    write_deterministic_json(catalog_path, catalog_data)


def _read_zcom_entries(tsk_mod_dir: Path, prefix: str) -> List[str]:
    """Decode a CrossWire SWORD zCom testament archive using Python stdlib zlib/struct."""
    bzs = (tsk_mod_dir / f"{prefix}.bzs").read_bytes()
    bzv = (tsk_mod_dir / f"{prefix}.bzv").read_bytes()
    bzz = (tsk_mod_dir / f"{prefix}.bzz").read_bytes()

    blocks = [
        zlib.decompress(bzz[off : off + csz])
        for off, csz, _ in (
            struct.unpack("<III", bzs[i : i + 12]) for i in range(0, len(bzs), 12)
        )
    ]
    entries: List[str] = []
    for i in range(0, len(bzv), 10):
        blk_idx, start, size = struct.unpack("<IIH", bzv[i : i + 10])
        if size == 0:
            entries.append("")
        else:
            entries.append(blocks[blk_idx][start : start + size].decode("utf-8", errors="replace"))
    return entries


def _build_kjv_slots_and_bounds(
    kjv_usfm_dir: Path, catalog: VersificationCatalog
) -> Tuple[List[Optional[Tuple[str, int, int]]], List[Optional[Tuple[str, int, int]]], Dict[str, Dict[int, int]]]:
    """Build exact KJV SWORD zCom slot arrays and per-chapter verse maxima from eng-kjv2006 USFM."""
    by_usfm = {b.usfm: b for b in catalog.all_books()}
    kjv_max_v: Dict[str, Dict[int, int]] = {}
    ot_slots: List[Optional[Tuple[str, int, int]]] = [None, None]
    nt_slots: List[Optional[Tuple[str, int, int]]] = [None, None]

    for p in sorted(kjv_usfm_dir.glob("*.usfm")):
        raw = p.read_text(encoding="utf-8")
        m_id = re.search(r"^\\id\s+(\S+)", raw, re.MULTILINE)
        if not m_id:
            continue
        binfo = by_usfm.get(m_id.group(1).strip().upper())
        if binfo is None:
            continue
        kjv_max_v.setdefault(binfo.osis, {})
        slots = ot_slots if binfo.testament == "OT" else nt_slots
        slots.append(None)  # book intro slot
        cur_ch: Optional[int] = None
        for line in raw.splitlines():
            mc = re.match(r"^\\c\s+(\d+)", line)
            if mc:
                cur_ch = int(mc.group(1))
                kjv_max_v[binfo.osis][cur_ch] = 0
                slots.append(None)  # chapter intro slot
            mv = re.match(r"^\\v\s+(\d+)", line)
            if mv and cur_ch is not None:
                v_num = int(mv.group(1))
                kjv_max_v[binfo.osis][cur_ch] = max(kjv_max_v[binfo.osis][cur_ch], v_num)
                slots.append((binfo.osis, cur_ch, v_num))

    return ot_slots, nt_slots, kjv_max_v


def kjv_to_vulgate_ids(
    osis: str,
    ch: int,
    v: int,
    catalog: VersificationCatalog,
    kjv_max_v: Dict[str, Dict[int, int]],
) -> List[str]:
    """
    Bridge a KJV (Protestant English) (osis, chapter, verse) coordinate via
    VersificationCatalog to canonical `douay-rheims:<OSIS>.<Chapter>.<Verse>` node IDs.
    """
    max_kjv = kjv_max_v.get(osis, {}).get(ch)
    if max_kjv is not None and (v < 1 or v > max_kjv):
        return []

    # Books where KJV follows Latin Vulgate chapter boundaries rather than Hebrew/NABRE
    if osis in {"Gen", "Exod", "Lev", "Deut", "1Kgs", "Isa", "Jer", "Joel", "Mal"}:
        max_v = catalog.get_book(osis).max_vulgate_verse(ch)
        if max_v is not None:
            return [f"{WORK_SLUG}:{osis}.{ch}.{min(v, max_v)}"]

    if osis == "Num":
        if ch == 12 and v == 16:
            return [f"{WORK_SLUG}:Num.13.1"]
        if ch == 13:
            return [f"{WORK_SLUG}:Num.13.{min(v + 1, 34)}"]
        if ch == 29 and v == 40:
            return [f"{WORK_SLUG}:Num.30.1"]
        if ch == 30:
            return [f"{WORK_SLUG}:Num.30.{min(v + 1, 17)}"]
        max_v = catalog.get_book("Num").max_vulgate_verse(ch)
        if max_v is not None:
            return [f"{WORK_SLUG}:Num.{ch}.{min(v, max_v)}"]

    if osis == "Neh":
        max_v = catalog.get_book("Neh").max_vulgate_verse(ch)
        if max_v is not None:
            return [f"{WORK_SLUG}:Neh.{ch}.{min(v, max_v)}"]

    if osis == "Dan" and ch == 3 and 24 <= v <= 30:
        return [f"{WORK_SLUG}:Dan.3.{v + 67}"]

    if osis == "Hos":
        if ch == 13 and v == 16:
            return [f"{WORK_SLUG}:Hos.14.1"]
        if ch == 14:
            return [f"{WORK_SLUG}:Hos.14.{min(v + 1, 10)}"]
        max_v = catalog.get_book("Hos").max_vulgate_verse(ch)
        if max_v is not None:
            return [f"{WORK_SLUG}:Hos.{ch}.{min(v, max_v)}"]

    if osis == "Jonah":
        if ch == 1 and v == 17:
            return [f"{WORK_SLUG}:Jonah.2.1"]
        if ch == 2:
            return [f"{WORK_SLUG}:Jonah.2.{min(v + 1, 11)}"]

    if osis == "Mic":
        if ch == 5 and v >= 14:
            return [f"{WORK_SLUG}:Mic.5.{min(v - 1, 14)}"]
        max_v = catalog.get_book("Mic").max_vulgate_verse(ch)
        if max_v is not None:
            return [f"{WORK_SLUG}:Mic.{ch}.{min(v, max_v)}"]

    if osis == "Rev":
        if ch == 12 and v <= 17:
            return [f"{WORK_SLUG}:Rev.12.{v}"]
        if ch == 13 and v == 1:
            return [f"{WORK_SLUG}:Rev.12.18", f"{WORK_SLUG}:Rev.13.1"]

    try:
        mapped = catalog.convert(osis, ch, v, from_scheme="modern", to_scheme="vulgate")
        end_v = mapped.verse_end if mapped.verse_end is not None else mapped.verse
        return [f"{WORK_SLUG}:{mapped.osis}.{mapped.chapter}.{vv}" for vv in range(mapped.verse, end_v + 1)]
    except ValueError:
        max_v = catalog.get_book(osis).max_vulgate_verse(ch)
        if max_v is not None:
            return [f"{WORK_SLUG}:{osis}.{ch}.{min(v, max_v)}"]
        return []


def _split_tsk_clauses(inner: str) -> List[str]:
    """Split a TSK <scripRef> body on semicolons and commas that introduce a new book or chapter:verse."""
    clauses: List[str] = []
    for semi_part in inner.split(";"):
        part = semi_part.strip()
        if not part or part.startswith("*"):
            continue
        # Split on comma only when followed by a book abbreviation or <ch>:<v>
        sub_parts = re.split(r",\s*(?=(?:[1-3]?[A-Za-z]+\s+\d+|\d+:))", part)
        for sp in sub_parts:
            cleaned = sp.strip().rstrip(".")
            if cleaned and not cleaned.startswith("*"):
                clauses.append(cleaned)
    return clauses


def _parse_tsk_verse_spec(
    osis: str, ch: int, spec_str: str
) -> List[Tuple[int, int, Optional[int], Optional[int]]]:
    """
    Parse a TSK verse list/range (e.g. '6,9', '22-24', '1-28:19') into
    (ch_start, v_start, ch_end, v_end) tuples.
    """
    results: List[Tuple[int, int, Optional[int], Optional[int]]] = []
    for chunk in spec_str.split(","):
        chunk = chunk.strip()
        if not chunk:
            continue
        # Cross-chapter range like "1-28:1-19" or "22-4:22"
        m_cross = re.match(r"^(\d+)-(\d+):(?:\d+-)?(\d+)$", chunk)
        if m_cross:
            v1, c2, v2 = int(m_cross.group(1)), int(m_cross.group(2)), int(m_cross.group(3))
            results.append((ch, v1, c2, v2))
            continue
        m_rng = re.match(r"^(\d+)-(\d+)$", chunk)
        if m_rng:
            v1, v2 = int(m_rng.group(1)), int(m_rng.group(2))
            results.append((ch, v1, ch, v2 if v2 >= v1 else None))
            continue
        m_single = re.match(r"^(\d+)$", chunk)
        if m_single:
            results.append((ch, int(m_single.group(1)), None, None))
            continue
    return results


def build_tsk_cross_reference_links(
    repo_root: Path,
    source_dir: Path,
    catalog: VersificationCatalog,
    valid_verses: Set[str],
    skip_download: bool = False,
) -> Dict[str, int]:
    """
    Extract CrossWire Public-Domain Treasury of Scripture Knowledge cross-references,
    map source and target coordinates to canonical `douay-rheims:<OSIS>.<Chapter>.<Verse>`
    IDs, verify target existence, and write canonical division files under `corpus/links/`.
    """
    tsk_extracted = source_dir / "crosswire_tsk" / "extracted"
    tsk_mod_dir = tsk_extracted / "modules" / "comments" / "zcom" / "tsk"
    if not (tsk_mod_dir / "ot.bzs").exists():
        zip_path = download_if_missing(
            TSK_ZIP_URL,
            source_dir / "crosswire_tsk" / "TSK.zip",
            skip_download=skip_download,
        )
        tsk_extracted.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(zip_path) as zf:
            zf.extractall(tsk_extracted)

    kjv_usfm_dir = ensure_engkjv_usfm_dir(source_dir, skip_download=skip_download)

    ot_slots, nt_slots, kjv_max_v = _build_kjv_slots_and_bounds(kjv_usfm_dir, catalog)
    ot_txt = _read_zcom_entries(tsk_mod_dir, "ot")
    nt_txt = _read_zcom_entries(tsk_mod_dir, "nt")

    book_order_by_osis: Dict[str, int] = {b.osis: b.order for b in catalog.all_books()}
    edges_by_division: Dict[str, Dict[Tuple[str, str], Optional[str]]] = {
        fname: {} for fname, _, _ in LINK_DIVISIONS
    }

    def _division_for_osis(osis: str) -> str:
        order = book_order_by_osis[osis]
        for fname, _, (lo, hi) in LINK_DIVISIONS:
            if lo <= order <= hi:
                return fname
        raise KeyError(f"No link division mapped for book '{osis}' (order={order}).")

    for slots, txts in ((ot_slots, ot_txt), (nt_slots, nt_txt)):
        for idx, entry_text in enumerate(txts):
            if idx >= len(slots):
                break
            sv = slots[idx]
            if sv is None or not entry_text:
                continue
            src_osis, src_ch, src_v = sv
            src_ids = [
                sid
                for sid in kjv_to_vulgate_ids(src_osis, src_ch, src_v, catalog, kjv_max_v)
                if sid in valid_verses
            ]
            if not src_ids:
                continue

            for m_ref in _SCRIPREF_RE.finditer(entry_text):
                inner = m_ref.group(1).strip()
                if not inner or inner.isdigit() or inner.startswith("*"):
                    continue

                cur_book = src_osis
                cur_ch = src_ch
                for clause in _split_tsk_clauses(inner):
                    # Handle cross-book span such as "1Sa 1:1- 2Ch 36:23"
                    m_xbook = re.match(r"^([1-3]?[A-Za-z]+)\s+(\d+):(\d+)\s*-\s*([1-3]?[A-Za-z]+)\s+(\d+):(\d+)$", clause)
                    if m_xbook and m_xbook.group(1) in TSK_BOOK_MAP and m_xbook.group(4) in TSK_BOOK_MAP:
                        b1 = TSK_BOOK_MAP[m_xbook.group(1)]
                        c1, v1 = int(m_xbook.group(2)), int(m_xbook.group(3))
                        b2 = TSK_BOOK_MAP[m_xbook.group(4)]
                        c2, v2 = int(m_xbook.group(5)), int(m_xbook.group(6))
                        cur_book, cur_ch = b1, c1
                        t_ids = kjv_to_vulgate_ids(b1, c1, v1, catalog, kjv_max_v)
                        b1_title = catalog.get_book(b1).vulgate_title
                        b2_title = catalog.get_book(b2).vulgate_title
                        label = f"{b1_title} {c1}:{v1} to {b2_title} {c2}:{v2}"
                        for s_id in src_ids:
                            s_osis = s_id.split(":", 1)[1].split(".", 1)[0]
                            div_name = _division_for_osis(s_osis)
                            for t_id in t_ids:
                                if t_id in valid_verses and t_id != s_id:
                                    edges_by_division[div_name].setdefault((s_id, t_id), label)
                        continue

                    m_bk = re.match(r"^([1-3]?[A-Za-z]+)\s+(.+)$", clause)
                    specs: List[Tuple[int, int, Optional[int], Optional[int]]] = []
                    if m_bk and m_bk.group(1) in TSK_BOOK_MAP:
                        cur_book = TSK_BOOK_MAP[m_bk.group(1)]
                        rest = m_bk.group(2).strip()
                        if cur_book in SINGLE_CHAPTER_OSIS and ":" not in rest:
                            cur_ch = 1
                            specs = _parse_tsk_verse_spec(cur_book, cur_ch, rest)
                        else:
                            m_cv = re.match(r"^(\d+):(.+)$", rest)
                            if m_cv:
                                cur_ch = int(m_cv.group(1))
                                specs = _parse_tsk_verse_spec(cur_book, cur_ch, m_cv.group(2))
                            elif re.match(r"^\d+(?:-\d+)?$", rest):
                                ch_nums = [int(x) for x in rest.split("-")]
                                cur_ch = ch_nums[0]
                                end_ch_opt = ch_nums[1] if len(ch_nums) > 1 else None
                                max_end = kjv_max_v.get(cur_book, {}).get(end_ch_opt or cur_ch, 1)
                                specs = [(cur_ch, 1, end_ch_opt or cur_ch, max_end)]
                    else:
                        m_cv = re.match(r"^(\d+):(.+)$", clause)
                        if m_cv:
                            cur_ch = int(m_cv.group(1))
                            specs = _parse_tsk_verse_spec(cur_book, cur_ch, m_cv.group(2))
                        elif re.match(r"^[\d,\s:-]+$", clause):
                            specs = _parse_tsk_verse_spec(cur_book, cur_ch, clause)

                    b_title = catalog.get_book(cur_book).vulgate_title
                    for c_start, v_start, c_end, v_end in specs:
                        t_ids = kjv_to_vulgate_ids(cur_book, c_start, v_start, catalog, kjv_max_v)
                        range_label: Optional[str] = None
                        if v_end is not None and (c_end != c_start or v_end != v_start):
                            # Resolve target range end in Vulgate coordinates for clean dual-compatible label
                            end_ids = kjv_to_vulgate_ids(cur_book, c_end or c_start, v_end, catalog, kjv_max_v)
                            if t_ids and end_ids:
                                _, t1_ch, t1_v = t_ids[0].split(":", 1)[1].split(".")
                                _, t2_ch, t2_v = end_ids[-1].split(":", 1)[1].split(".")
                                if t1_ch == t2_ch:
                                    range_label = f"{b_title} {t1_ch}:{t1_v}-{t2_v}"
                                else:
                                    range_label = f"{b_title} {t1_ch}:{t1_v}-{t2_ch}:{t2_v}"
                        for s_id in src_ids:
                            s_osis = s_id.split(":", 1)[1].split(".", 1)[0]
                            div_name = _division_for_osis(s_osis)
                            for t_id in t_ids:
                                if t_id in valid_verses and t_id != s_id:
                                    existing = edges_by_division[div_name].get((s_id, t_id))
                                    if existing is None and range_label is not None:
                                        edges_by_division[div_name][(s_id, t_id)] = range_label
                                    elif (s_id, t_id) not in edges_by_division[div_name]:
                                        edges_by_division[div_name][(s_id, t_id)] = None

    links_dir = repo_root / "corpus" / "links"
    links_dir.mkdir(parents=True, exist_ok=True)
    # Remove any old single-file or stale link dumps created earlier if regenerating
    counts: Dict[str, int] = {}

    def _edge_sort_key(item: Tuple[Tuple[str, str], Optional[str]]) -> Tuple[int, int, int, str, str]:
        src, tgt = item[0]
        s_osis, s_ch, s_v = src.split(":", 1)[1].split(".")
        return (book_order_by_osis[s_osis], int(s_ch), int(s_v), src, tgt)

    for fname, title, _ in LINK_DIVISIONS:
        edge_map = edges_by_division[fname]
        sorted_items = sorted(edge_map.items(), key=_edge_sort_key)
        links_list: List[Dict[str, str]] = []
        for (src, tgt), label in sorted_items:
            obj: Dict[str, str] = {
                "source": src,
                "target": tgt,
                "relationship": "cross_reference",
            }
            if label:
                obj["label"] = label
            links_list.append(obj)

        payload = {
            "schema_version": SCHEMA_VERSION,
            "link_set": fname.removesuffix(".json"),
            "title": title,
            "source_dataset": "Treasury of Scripture Knowledge (c. 1880, Public Domain via CrossWire TSK)",
            "provenance_url": TSK_DETAILS_URL,
            "edge_count": len(links_list),
            "links": links_list,
        }
        write_deterministic_json(links_dir / fname, payload)
        counts[fname] = len(links_list)

    return counts


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    default_root = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(
        description="Deterministically ingest the 1899 Douay-Rheims Bible, Challoner footnotes, and public-domain TSK cross-references."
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
        help="Local cache directory for downloaded source archives (defaults to <repo-root>/.cache)",
    )
    parser.add_argument(
        "--usfm-dir",
        type=Path,
        default=None,
        help="Optional explicit directory containing engDRA *.usfm files",
    )
    parser.add_argument(
        "--skip-download",
        action="store_true",
        help="Do not download missing archives; fail if required source files are absent in --source-dir",
    )
    parser.add_argument(
        "--skip-links",
        action="store_true",
        help="Skip generating standalone corpus/links/*.json TSK cross-reference files",
    )
    return parser.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    args = parse_args(argv)
    repo_root = args.repo_root.resolve()
    source_dir = (args.source_dir or (repo_root / ".cache")).resolve()

    catalog = VersificationCatalog(repo_root / "corpus" / "versification")
    usfm_dir = ensure_usfm_dir(
        source_dir=source_dir,
        usfm_dir_override=args.usfm_dir.resolve() if args.usfm_dir else None,
        skip_download=args.skip_download,
    )
    pg_path = download_if_missing(
        PG1581_TXT_URL,
        source_dir / "pg1581" / "pg1581.txt",
        skip_download=args.skip_download,
    )

    stats = build_douay_rheims_corpus(
        repo_root=repo_root,
        usfm_dir=usfm_dir,
        pg_path=pg_path,
        catalog=catalog,
        source_dir=source_dir,
        skip_download=args.skip_download,
    )
    print(
        f"Ingested douay-rheims: {stats['books']} books, {stats['verses']} verses/prologues, "
        f"{stats['footnotes']} footnotes, {stats['citations']} extracted citations."
    )

    if not args.skip_links:
        link_counts = build_tsk_cross_reference_links(
            repo_root=repo_root,
            source_dir=source_dir,
            catalog=catalog,
            valid_verses=stats["valid_verses"],
            skip_download=args.skip_download,
        )
        total_edges = sum(link_counts.values())
        print(f"Generated {len(link_counts)} link files totaling {total_edges} cross-reference edges.")

    return 0


if __name__ == "__main__":
    sys.exit(main())
