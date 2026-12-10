#!/usr/bin/env python3
"""
Catholic Scripture Citation Parser & Free-Text Extractor.

Supports both:
  - "vulgate": Pre-1931 Douay-Rheims / Catechism of Trent / Baltimore Catechism
    styles (Roman numeral chapters, traditional Douay-Rheims book names and
    abbreviations, chap./ch./ver./v./vv./ff./ibid. carry-overs, comma/semicolon chains)
  - "modern": Modern Catholic / USCCB / RSVCE / CCC / OSIS styles (Arabic
    chapter:verse notation, verse sub-letters like 13a, Sirach Prologue, Esther
    Greek Additions A-F, plus English modern chapter-boundary fallback such as Mal 4:5)

Integrates directly with `pipeline/versification.py` (`VersificationCatalog`) to
produce structured metadata and canonical `douay-rheims:<OSIS>.<Chapter>.<Verse>`
node IDs conforming to REQ-DATA-03, REQ-DATA-05, and REQ-VERS-02.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from functools import lru_cache
import json
from pathlib import Path
import re
import sys
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

if __package__ in (None, ""):
    _PIPELINE_DIR = str(Path(__file__).resolve().parent.parent)
    if _PIPELINE_DIR not in sys.path:
        sys.path.insert(0, _PIPELINE_DIR)
    from citations.aliases import (
        BookIndex,
        ENGLISH_MODERN_BOUNDARY_BOOKS,
        PROSE_RISKY_SHORT_CODES,
    )
    from versification import (
        BookInfo,
        DEFAULT_VERSIFICATION_DIR,
        MappedReference,
        ScriptureReference,
        VALID_SCHEMES,
        VersificationCatalog,
    )
else:
    from .aliases import (
        BookIndex,
        ENGLISH_MODERN_BOUNDARY_BOOKS,
        PROSE_RISKY_SHORT_CODES,
    )
    try:
        from ..versification import (
            BookInfo,
            DEFAULT_VERSIFICATION_DIR,
            MappedReference,
            ScriptureReference,
            VALID_SCHEMES,
            VersificationCatalog,
        )
    except ImportError:
        _PIPELINE_DIR = str(Path(__file__).resolve().parent.parent)
        if _PIPELINE_DIR not in sys.path:
            sys.path.insert(0, _PIPELINE_DIR)
        from versification import (
            BookInfo,
            DEFAULT_VERSIFICATION_DIR,
            MappedReference,
            ScriptureReference,
            VALID_SCHEMES,
            VersificationCatalog,
        )

_ROMAN_STRICT_RE = re.compile(
    r"^(?:C{0,3}(?:XC|XL|L?X{0,3})(?:IX|IV|V?I{0,3}))$",
    re.IGNORECASE,
)
_ROMAN_TOKEN_RE = re.compile(r"[IVXLCDMivxlcdm]+(?![A-Za-z0-9])")
_ROMAN_VALUES: Dict[str, int] = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100}

_CANONICAL_ID_RE = re.compile(
    r"douay-rheims:([A-Za-z0-9]+)\.([PpAaBbCcDdEeFf]|\d+)\.(\d+)"
)
_DASH_CLASS = r"[-\u2013\u2014]"
_RANGE_CONN_RE = re.compile(r"\s*(?:[-\u2013\u2014]|\bto\b)\s*", re.IGNORECASE)
_FOLLOWING_RE = re.compile(
    r"(?:\s*(?:ff\.?|sqq?\.?)|\s+f\.?)(?![A-Za-z])",
    re.IGNORECASE,
)
_QUALIFIER_RE = re.compile(
    r"(?:cf\.?|cfr\.?|confer|see\s+also|see|vide|comp\.?|compare|also|viz\.?|e\.g\.)(?![A-Za-z])",
    re.IGNORECASE,
)
_IBID_RE = re.compile(r"(?:ibidem|ibid\.?|ib\.?|id\.?)(?![A-Za-z])", re.IGNORECASE)
_CHAP_KW_RE = re.compile(r"(?:chapter|chap\.?|ch\.?|cap\.?|c\.)(?![A-Za-z])", re.IGNORECASE)
_VERSE_KW_RE = re.compile(r"(?:vers\.?|ver\.?|vv\.?|v\.)(?![A-Za-z])", re.IGNORECASE)
_PROL_RE = re.compile(
    r"(?:[Pp][Rr][Oo][Ll][Oo][Gg][Uu][Ee]|[Pp][Rr][Oo][Ll]\.?|P(?=\s*[:.,]|\s+\d|$)|p(?=\s*:))"
)
_VERSE_TOKEN_RE = re.compile(
    r"(\d+)(?:([a-f])(?![A-Za-z0-9]))?(?![0-9]|(?!(?:ff\.?|sqq?\.?)(?![A-Za-z]))[A-Za-z])",
    re.IGNORECASE,
)
_SUBVERSE_END_RE = re.compile(r"([a-f])(?![A-Za-z0-9])", re.IGNORECASE)
_ESTH_ADD_CH_RE = re.compile(r"([A-Fa-f])(?=\s*[:.,]|\s+\d)")

_LEADIN_CONNECTOR_RE = re.compile(
    r"^(?:[;,]|(?:\band\b|\bor\b|&))",
    re.IGNORECASE,
)
_PROSE_TITLE_BLOCK_RE = re.compile(
    r"\b(?:Pope|King|Queen|Emperor|Empress|Prince|Princess|Duke|Duchess|"
    r"Cardinal|Card\.?|Archbishop|Bishop|Patriarch|Father|Fr\.?|Brother|Sister|"
    r"President|Mr\.?|Mrs\.?|Dr\.?)\s+$",
    re.IGNORECASE,
)
_PROSE_TITLE_BOOKS: set[str] = {
    "John",
    "1John",
    "2John",
    "3John",
    "Jas",
    "1Pet",
    "2Pet",
    "Mark",
    "Luke",
    "Acts",
    "Jude",
    "Titus",
    "Job",
    "Ruth",
    "Joel",
    "Amos",
    "1Sam",
    "2Sam",
    "1Kgs",
    "2Kgs",
}
_PROSE_TRAILING_UNIT_RE = re.compile(
    r"^\s*(?:items?|times?|points?|miles?|years?|months?|weeks?|days?|hours?|"
    r"minutes?|seconds?|men|women|people|persons?|percent|%|was|were|is|are|"
    r"has|have|had|of|for|to|by|at|on)\b",
    re.IGNORECASE,
)
_PROSE_LEADIN_BEFORE_RE = re.compile(
    r"(?:cf\.?|see(?:\s+also)?|vide|comp\.?|compare|in|from|read|[(\[;])\s*$",
    re.IGNORECASE,
)
_NON_SCRIPTURE_RESET_RE = re.compile(
    r"(?:\bSess\.|\bDenz\.|\bSumma\b|\bTract\.|\bHom\.|\bEpist\.|\bCouncil\s+of\b|"
    r"\bCan\.|\bcan\.|\bfol\.|\bpp?\.|\bnn?\.|\bart\.|\bq\.|\bPL\b|\bPG\b|"
    r"\bSt\.\s+(?:Augustine|Thomas|Chrysostom|Jerome|Ambrose|Gregory|Leo|Bernard|"
    r"Basil|Cyprian|Irenaeus|Ignatius|Athanasius)\b|\bOrigen\b|\bTertullian\b|\bEusebius\b)"
)
_PROSE_CARRY_ANCHOR_RE = re.compile(
    r"(?<![A-Za-z0-9])(?:(?:ibidem|ibid\.?|ib\.?)|"
    r"(?:vers\.?|ver\.?|vv\.?|v\.)\s*\d+|"
    r"(?:chapter|chap\.?|ch\.?|cap\.?)\s*(?:\d+|[IVXLCDM]+\b))",
    re.IGNORECASE,
)
_RELATIVE_CHAPTER_RESET_RE = re.compile(
    r"\b(?:following|next|preceding|previous)\s+chapter\b",
    re.IGNORECASE,
)


class CitationParseError(ValueError):
    """Raised when a structured citation string cannot be parsed or validated."""


def parse_roman_numeral(token: str) -> Optional[int]:
    """Parse an uppercase or lowercase Roman numeral (1..399), or return None."""
    clean = token.strip().rstrip(".")
    if not clean or not _ROMAN_STRICT_RE.match(clean):
        return None
    upper = clean.upper()
    total = 0
    prev = 0
    for ch in reversed(upper):
        val = _ROMAN_VALUES.get(ch)
        if val is None:
            return None
        if val < prev:
            total -= val
        else:
            total += val
            prev = val
    return total if 1 <= total <= 399 else None


@dataclass(frozen=True)
class ParsedCitation:
    """Structured Catholic Scripture citation resolved to canonical Douay-Rheims IDs."""

    raw: str
    label: str
    scheme: str
    osis: str
    book_title: str
    chapter: Union[int, str]
    verse: Optional[int]
    target: str
    targets: Tuple[str, ...]
    vulgate_chapter: Union[int, str]
    vulgate_verse: Optional[int]
    granularity: str = "verse"
    verse_end: Optional[int] = None
    chapter_end: Optional[Union[int, str]] = None
    vulgate_chapter_end: Optional[Union[int, str]] = None
    vulgate_verse_end: Optional[int] = None
    subverse: Optional[str] = None
    subverse_end: Optional[str] = None
    following: bool = False
    qualifier: Optional[str] = None
    dual_label: str = ""
    exact: bool = True
    is_superscription: bool = False
    carried_over: bool = False
    span: Optional[Tuple[int, int]] = None
    note: Optional[str] = None

    @property
    def canonical_node_id(self) -> str:
        """Alias for primary canonical node ID (`target`)."""
        return self.target

    def to_dict(self, include_dual_label: bool = False) -> Dict[str, Any]:
        """Serialize into a compact, corpus-ready JSON dictionary (REQ-DATA-03/05)."""
        payload: Dict[str, Any] = {
            "raw": self.raw,
            "label": self.label,
            "scheme": self.scheme,
            "osis": self.osis,
            "chapter": self.chapter,
        }
        if self.chapter_end is not None and self.chapter_end != self.chapter:
            payload["chapter_end"] = self.chapter_end
        if self.verse is not None:
            payload["verse"] = self.verse
        if self.verse_end is not None:
            payload["verse_end"] = self.verse_end
        if self.subverse is not None:
            payload["subverse"] = self.subverse
        if self.subverse_end is not None:
            payload["subverse_end"] = self.subverse_end
        if self.following:
            payload["following"] = True
        if self.granularity != "verse":
            payload["granularity"] = self.granularity
        if self.qualifier is not None:
            payload["qualifier"] = self.qualifier
        payload["target"] = self.target
        payload["targets"] = list(self.targets)
        if self.is_superscription:
            payload["is_superscription"] = True
        if not self.exact:
            payload["exact"] = False
        if self.note is not None:
            payload["note"] = self.note
        if include_dual_label and self.dual_label:
            payload["dual_label"] = self.dual_label
        return payload


@dataclass
class CitationContext:
    """Contextual state for resolving carry-over citations (`ibid.`, `ver. 12`, `; vii. 4`)."""

    scheme: str = "modern"
    book: Optional[BookInfo] = None
    chapter: Optional[Union[int, str]] = None
    last_granularity: str = "verse"
    last_chapter_style: str = "arabic"
    last_citation: Optional[ParsedCitation] = None

    def reset(self) -> None:
        """Clear active book and chapter carry-over context."""
        self.book = None
        self.chapter = None
        self.last_granularity = "verse"
        self.last_chapter_style = "arabic"
        self.last_citation = None


@dataclass
class _VerseSpec:
    verse: int
    verse_end: Optional[int] = None
    chapter_end: Optional[Union[int, str]] = None
    subverse: Optional[str] = None
    subverse_end: Optional[str] = None
    following: bool = False


class CitationParser:
    """
    Scheme-aware Catholic Scripture citation parser and prose/footnote extractor.

    Integrates directly with `VersificationCatalog` to resolve Vulgate (pre-1931)
    and Modern (USCCB / RSVCE / CCC / OSIS) citations to canonical `douay-rheims`
    node IDs.
    """

    def __init__(
        self,
        versification_dir: Optional[Path] = None,
        catalog: Optional[VersificationCatalog] = None,
    ) -> None:
        self.catalog = catalog or VersificationCatalog(versification_dir)
        self.book_index = BookIndex(self.catalog)
        self._modern_verse_cache: Dict[str, Dict[Union[int, str], List[int]]] = {}

    def _skip_ws(self, text: str, pos: int) -> int:
        n = len(text)
        while pos < n and text[pos].isspace():
            pos += 1
        return pos

    def _modern_verses_by_chapter(self, book: BookInfo) -> Dict[Union[int, str], List[int]]:
        """Compute and cache valid Modern verse numbers per chapter for a book."""
        cached = self._modern_verse_cache.get(book.osis)
        if cached is not None:
            return cached

        chapters: Dict[Union[int, str], Set[int]] = {}
        for ch_key, max_v in book.vulgate_chapter_verses.items():
            v_ch: Union[int, str] = int(ch_key) if ch_key.isdigit() else ch_key
            for v_v in range(1, max_v + 1):
                mapped = self.catalog.convert(
                    book.osis, v_ch, v_v, from_scheme="vulgate", to_scheme="modern"
                )
                if mapped.is_superscription or mapped.verse < 1:
                    continue
                bucket = chapters.setdefault(mapped.chapter, set())
                end_v = mapped.verse_end if mapped.verse_end is not None else mapped.verse
                for mv in range(mapped.verse, end_v + 1):
                    bucket.add(mv)

        sorted_map: Dict[Union[int, str], List[int]] = {
            ch: sorted(vs) for ch, vs in chapters.items()
        }
        self._modern_verse_cache[book.osis] = sorted_map
        return sorted_map

    def _convert_verse(
        self,
        book: BookInfo,
        chapter: Union[int, str],
        verse: int,
        scheme: str,
    ) -> MappedReference:
        """Convert a single (book, chapter, verse) in `scheme` to a Vulgate MappedReference."""
        if scheme == "vulgate":
            try:
                return self.catalog.convert(
                    book.osis, chapter, verse, from_scheme="vulgate", to_scheme="vulgate"
                )
            except ValueError as exc:
                raise CitationParseError(str(exc)) from exc

        try:
            return self.catalog.convert(
                book.osis, chapter, verse, from_scheme="modern", to_scheme="vulgate"
            )
        except ValueError as primary_exc:
            # Graceful fallback for English modern translations (RSVCE / NRSV / KJV)
            # that follow Vulgate chapter boundaries (e.g., Mal 4:5 vs Mal 3:23).
            if book.osis in ENGLISH_MODERN_BOUNDARY_BOOKS:
                if book.osis == "Esth" and not (isinstance(chapter, int) and 10 <= chapter <= 16):
                    raise CitationParseError(str(primary_exc)) from primary_exc
                try:
                    book.validate_vulgate_coordinates(chapter, verse)
                except ValueError:
                    raise CitationParseError(str(primary_exc)) from primary_exc
                note = "English modern chapter boundary resolved via Vulgate coordinates"
                source = ScriptureReference(
                    osis=book.osis,
                    chapter=chapter,
                    verse=verse,
                    scheme="modern",
                    note=note,
                )
                target = ScriptureReference(
                    osis=book.osis,
                    chapter=chapter,
                    verse=verse,
                    scheme="vulgate",
                    note=note,
                )
                return MappedReference(
                    source=source,
                    target=target,
                    canonical_node_id=target.canonical_node_id,
                    exact=False,
                )
            raise CitationParseError(str(primary_exc)) from primary_exc

    def _expand_verse_coordinates(
        self,
        book: BookInfo,
        ch_start: Union[int, str],
        v_start: int,
        ch_end: Optional[Union[int, str]],
        v_end: Optional[int],
        scheme: str,
    ) -> List[Tuple[Union[int, str], int]]:
        """Enumerate (chapter, verse) tuples covered by a single or cross-chapter verse range."""
        if ch_end is None and v_end is None:
            return [(ch_start, v_start)]

        end_ch = ch_end if ch_end is not None else ch_start
        end_v = v_end if v_end is not None else v_start

        if end_ch == ch_start:
            if end_v < v_start:
                raise CitationParseError(
                    f"Reversed verse range {ch_start}:{v_start}-{end_v} for '{book.osis}'."
                )
            return [(ch_start, v) for v in range(v_start, end_v + 1)]

        # Cross-chapter range
        if ch_start == "P" and isinstance(end_ch, int):
            if end_ch < 1:
                raise CitationParseError(f"Invalid cross-chapter range {ch_start}..{end_ch}.")
            ch_sequence: List[Union[int, str]] = ["P", *range(1, end_ch + 1)]
        elif isinstance(ch_start, int) and isinstance(end_ch, int):
            if end_ch < ch_start:
                raise CitationParseError(
                    f"Reversed chapter range {ch_start}..{end_ch} for '{book.osis}'."
                )
            ch_sequence = list(range(ch_start, end_ch + 1))
        else:
            raise CitationParseError(
                f"Unsupported cross-chapter range {ch_start!r}..{end_ch!r} for '{book.osis}'."
            )

        coords: List[Tuple[Union[int, str], int]] = []
        modern_verses = (
            self._modern_verses_by_chapter(book) if scheme == "modern" else {}
        )

        for idx, ch in enumerate(ch_sequence):
            if ch == "P":
                # Prologue cross-chapter ranges start at v_start up to the prologue's verses
                if idx == 0:
                    coords.append(("P", v_start))
                continue

            if scheme == "vulgate":
                max_v = book.max_vulgate_verse(ch)
                if max_v is None:
                    raise CitationParseError(
                        f"Vulgate '{book.osis}' has no chapter {ch}."
                    )
            else:
                vs = modern_verses.get(ch)
                if vs:
                    max_v = vs[-1]
                elif book.osis in ENGLISH_MODERN_BOUNDARY_BOOKS:
                    max_v = book.max_vulgate_verse(ch)
                    if max_v is None:
                        raise CitationParseError(
                            f"Modern '{book.osis}' has no chapter {ch}."
                        )
                else:
                    raise CitationParseError(f"Modern '{book.osis}' has no chapter {ch}.")

            first_v = v_start if idx == 0 else 1
            last_v = end_v if idx == len(ch_sequence) - 1 else max_v
            if last_v < first_v or last_v > max_v:
                raise CitationParseError(
                    f"Verse range out of bounds in '{book.osis}' chapter {ch}: {first_v}..{last_v} (max {max_v})."
                )
            for v in range(first_v, last_v + 1):
                coords.append((ch, v))
        return coords

    @staticmethod
    def _format_book_display(book: BookInfo, scheme: str, chapter_range: bool = False) -> str:
        if book.osis == "Ps":
            return "Psalms" if chapter_range else "Psalm"
        return book.vulgate_title if scheme == "vulgate" else book.modern_title

    def _build_label(
        self,
        book: BookInfo,
        scheme: str,
        chapter: Union[int, str],
        chapter_end: Optional[Union[int, str]] = None,
        verse: Optional[int] = None,
        verse_end: Optional[int] = None,
        subverse: Optional[str] = None,
        subverse_end: Optional[str] = None,
        following: bool = False,
    ) -> str:
        is_multi_ch = chapter_end is not None and chapter_end != chapter and verse is None
        title = self._format_book_display(book, scheme, chapter_range=is_multi_ch)
        ch_str = "Prologue" if chapter == "P" else str(chapter)

        if verse is None:
            if chapter_end is not None and chapter_end != chapter:
                end_str = "Prologue" if chapter_end == "P" else str(chapter_end)
                return f"{title} {ch_str}-{end_str}"
            return f"{title} {ch_str}"

        v_start_str = f"{verse}{subverse or ''}"
        if chapter_end is not None and chapter_end != chapter and verse_end is not None:
            ch_end_str = "Prologue" if chapter_end == "P" else str(chapter_end)
            v_end_str = f"{verse_end}{subverse_end or ''}"
            suffix = " ff." if following else ""
            return f"{title} {ch_str}:{v_start_str}-{ch_end_str}:{v_end_str}{suffix}"

        if verse_end is not None:
            v_end_str = f"{verse_end}{subverse_end or ''}"
            suffix = " ff." if following else ""
            return f"{title} {ch_str}:{v_start_str}-{v_end_str}{suffix}"

        if subverse and subverse_end:
            suffix = " ff." if following else ""
            return f"{title} {ch_str}:{verse}{subverse}-{subverse_end}{suffix}"

        suffix = " ff." if following else ""
        return f"{title} {ch_str}:{v_start_str}{suffix}"

    def _build_dual_label_for_citation(
        self,
        book: BookInfo,
        v_ch: Union[int, str],
        v_v: Optional[int],
        v_ch_end: Optional[Union[int, str]],
        v_v_end: Optional[int],
        exact: bool,
    ) -> str:
        if v_v is None:
            return self.catalog.format_dual_label(book.osis, v_ch)
        if v_v_end is None and (v_ch_end is None or v_ch_end == v_ch) and exact:
            return self.catalog.format_dual_label(book.osis, v_ch, v_v)

        if v_v_end is None:
            return self.catalog.format_dual_label(book.osis, v_ch, v_v)

        v_title = "Psalm" if book.osis == "Ps" else book.vulgate_title
        v_ch_str = "Prologue" if v_ch == "P" else str(v_ch)
        if v_ch_end is not None and v_ch_end != v_ch:
            v_end_ch_str = "Prologue" if v_ch_end == "P" else str(v_ch_end)
            v_coord = f"{v_title} {v_ch_str}:{v_v}-{v_end_ch_str}:{v_v_end}"
        else:
            v_coord = f"{v_title} {v_ch_str}:{v_v}-{v_v_end}"

        end_ch_actual = v_ch_end if v_ch_end is not None else v_ch
        m_start = self.catalog.convert(book.osis, v_ch, v_v, "vulgate", "modern")
        m_end = self.catalog.convert(book.osis, end_ch_actual, v_v_end, "vulgate", "modern")

        m_ch_str = "Prologue" if m_start.chapter == "P" else str(m_start.chapter)
        m_start_v = "Title" if m_start.is_superscription else str(m_start.verse)
        m_end_v_num = m_end.verse_end if m_end.verse_end is not None else m_end.verse
        m_end_v = "Title" if m_end.is_superscription else str(m_end_v_num)

        if m_end.chapter != m_start.chapter:
            m_end_ch_str = "Prologue" if m_end.chapter == "P" else str(m_end.chapter)
            m_coord = f"{book.modern_abbrev} {m_ch_str}:{m_start_v}-{m_end_ch_str}:{m_end_v}"
        elif m_start.is_superscription and not m_end.is_superscription:
            m_coord = f"{book.modern_abbrev} {m_ch_str} Title-{m_end_v}"
        elif m_end_v == m_start_v:
            m_coord = f"{book.modern_abbrev} {m_ch_str}:{m_start_v}"
        else:
            m_coord = f"{book.modern_abbrev} {m_ch_str}:{m_start_v}-{m_end_v}"

        differs = (
            book.vulgate_title != book.modern_title
            or m_start.chapter != v_ch
            or m_start.verse != v_v
            or m_end.chapter != end_ch_actual
            or m_end_v_num != v_v_end
            or m_start.is_superscription
            or m_end.is_superscription
            or not exact
        )
        if differs:
            return f"{v_coord} (Modern {m_coord})"
        return v_coord

    def _resolve_verse_citation(
        self,
        raw: str,
        book: BookInfo,
        scheme: str,
        chapter: Union[int, str],
        spec: _VerseSpec,
        qualifier: Optional[str],
        carried_over: bool,
        span: Optional[Tuple[int, int]],
    ) -> ParsedCitation:
        coords = self._expand_verse_coordinates(
            book=book,
            ch_start=chapter,
            v_start=spec.verse,
            ch_end=spec.chapter_end,
            v_end=spec.verse_end,
            scheme=scheme,
        )

        targets: List[str] = []
        seen_targets: set[str] = set()
        mapped_refs: List[MappedReference] = []

        for c_ch, c_v in coords:
            mapped = self._convert_verse(book, c_ch, c_v, scheme=scheme)
            mapped_refs.append(mapped)
            t_end = mapped.verse_end if mapped.verse_end is not None else mapped.verse
            for vv in range(mapped.verse, t_end + 1):
                cid = f"douay-rheims:{mapped.osis}.{mapped.chapter}.{vv}"
                if cid not in seen_targets:
                    seen_targets.add(cid)
                    targets.append(cid)

        first = mapped_refs[0]
        last = mapped_refs[-1]
        v_ch = first.chapter
        v_v = first.verse
        v_ch_end = last.chapter if last.chapter != v_ch else None
        last_v_num = last.verse_end if last.verse_end is not None else last.verse
        v_v_end: Optional[int] = (
            last_v_num if (last_v_num != v_v or v_ch_end is not None) else None
        )

        all_exact = all(m.exact for m in mapped_refs)
        notes = [m.note for m in mapped_refs if m.note]
        note_str = notes[0] if notes else None

        is_sup = False
        if scheme == "vulgate":
            # Check whether this Vulgate verse corresponds to a Modern Psalm superscription
            try:
                mod_check = self.catalog.convert(
                    book.osis, v_ch, v_v, from_scheme="vulgate", to_scheme="modern"
                )
                is_sup = mod_check.is_superscription
            except ValueError:
                is_sup = False

        label = self._build_label(
            book=book,
            scheme=scheme,
            chapter=chapter,
            chapter_end=spec.chapter_end,
            verse=spec.verse,
            verse_end=spec.verse_end,
            subverse=spec.subverse,
            subverse_end=spec.subverse_end,
            following=spec.following,
        )
        dual = self._build_dual_label_for_citation(
            book=book,
            v_ch=v_ch,
            v_v=v_v,
            v_ch_end=v_ch_end,
            v_v_end=v_v_end,
            exact=all_exact,
        )

        return ParsedCitation(
            raw=raw,
            label=label,
            scheme=scheme,
            osis=book.osis,
            book_title=self._format_book_display(book, scheme),
            chapter=chapter,
            verse=spec.verse,
            target=targets[0],
            targets=tuple(targets),
            vulgate_chapter=v_ch,
            vulgate_verse=v_v,
            granularity="verse",
            verse_end=spec.verse_end,
            chapter_end=spec.chapter_end,
            vulgate_chapter_end=v_ch_end,
            vulgate_verse_end=v_v_end,
            subverse=spec.subverse,
            subverse_end=spec.subverse_end,
            following=spec.following,
            qualifier=qualifier,
            dual_label=dual,
            exact=all_exact,
            is_superscription=is_sup,
            carried_over=carried_over,
            span=span,
            note=note_str,
        )

    def _resolve_chapter_citation(
        self,
        raw: str,
        book: BookInfo,
        scheme: str,
        chapter: Union[int, str],
        chapter_end: Optional[Union[int, str]],
        qualifier: Optional[str],
        carried_over: bool,
        span: Optional[Tuple[int, int]],
    ) -> ParsedCitation:
        end_ch = chapter_end if chapter_end is not None else chapter
        if chapter == "P":
            if not book.has_prologue:
                raise CitationParseError(f"Book '{book.osis}' does not have a prologue chapter.")
            if end_ch != "P":
                raise CitationParseError(f"Unsupported prologue chapter range {chapter}..{end_ch}.")
            ch_list: List[Union[int, str]] = ["P"]
        elif book.osis == "Esth" and isinstance(chapter, str) and chapter in {"A", "B", "C", "D", "E", "F"}:
            if scheme != "modern":
                raise CitationParseError(
                    f"Esther Addition '{chapter}' is only valid in scheme='modern'."
                )
            ch_list = [chapter]
        else:
            if not isinstance(chapter, int) or not isinstance(end_ch, int):
                raise CitationParseError(f"Invalid chapter specification {chapter!r}..{end_ch!r}.")
            if end_ch < chapter:
                raise CitationParseError(f"Reversed chapter range {chapter}-{end_ch} for '{book.osis}'.")
            ch_list = list(range(chapter, end_ch + 1))

        targets: List[str] = []
        seen: set[str] = set()
        exact = True
        note: Optional[str] = None
        modern_verses = self._modern_verses_by_chapter(book) if scheme == "modern" else {}

        for ch in ch_list:
            if ch == "P":
                cid = f"douay-rheims:{book.osis}.P"
                if cid not in seen:
                    seen.add(cid)
                    targets.append(cid)
                continue

            if scheme == "vulgate":
                if not isinstance(ch, int) or str(ch) not in book.vulgate_chapter_verses:
                    raise CitationParseError(
                        f"Vulgate '{book.vulgate_title}' ({book.osis}) has no chapter {ch} "
                        f"(valid 1..{book.vulgate_chapters})."
                    )
                cid = f"douay-rheims:{book.osis}.{ch}"
                if cid not in seen:
                    seen.add(cid)
                    targets.append(cid)
                continue

            # scheme == "modern"
            if book.osis == "Ps":
                if not isinstance(ch, int) or not (1 <= ch <= 150):
                    raise CitationParseError(f"Modern Psalm {ch} is out of bounds (1..150).")
                vs = modern_verses.get(ch, [])
                for mv in vs:
                    mapped = self.catalog.convert("Ps", ch, mv, "modern", "vulgate")
                    cid = f"douay-rheims:Ps.{mapped.chapter}"
                    if cid not in seen:
                        seen.add(cid)
                        targets.append(cid)
            elif book.osis == "Esth" and isinstance(ch, str) and ch in {"A", "B", "C", "D", "E", "F"}:
                vs = modern_verses.get(ch, [])
                for mv in vs:
                    mapped = self.catalog.convert("Esth", ch, mv, "modern", "vulgate")
                    cid = f"douay-rheims:Esth.{mapped.chapter}"
                    if cid not in seen:
                        seen.add(cid)
                        targets.append(cid)
            elif isinstance(ch, int) and 1 <= ch <= book.modern_chapters:
                vs = modern_verses.get(ch, [])
                if vs:
                    for mv in vs:
                        mapped = self.catalog.convert(book.osis, ch, mv, "modern", "vulgate")
                        cid = f"douay-rheims:{book.osis}.{mapped.chapter}"
                        if cid not in seen:
                            seen.add(cid)
                            targets.append(cid)
                else:
                    cid = f"douay-rheims:{book.osis}.{ch}"
                    if cid not in seen:
                        seen.add(cid)
                        targets.append(cid)
            elif (
                book.osis in ENGLISH_MODERN_BOUNDARY_BOOKS
                and isinstance(ch, int)
                and 1 <= ch <= book.vulgate_chapters
            ):
                cid = f"douay-rheims:{book.osis}.{ch}"
                if cid not in seen:
                    seen.add(cid)
                    targets.append(cid)
                exact = False
                note = "English modern chapter boundary resolved via Vulgate coordinates"
            else:
                raise CitationParseError(
                    f"Modern '{book.modern_title}' ({book.osis}) has no chapter {ch}."
                )

        first_ch_str = targets[0].rsplit(".", 1)[-1]
        v_ch: Union[int, str] = int(first_ch_str) if first_ch_str.isdigit() else first_ch_str
        last_ch_str = targets[-1].rsplit(".", 1)[-1]
        v_ch_end_val: Union[int, str] = int(last_ch_str) if last_ch_str.isdigit() else last_ch_str
        v_ch_end: Optional[Union[int, str]] = v_ch_end_val if v_ch_end_val != v_ch else None

        label = self._build_label(
            book=book,
            scheme=scheme,
            chapter=chapter,
            chapter_end=chapter_end,
            verse=None,
        )
        dual = self.catalog.format_dual_label(book.osis, v_ch)

        return ParsedCitation(
            raw=raw,
            label=label,
            scheme=scheme,
            osis=book.osis,
            book_title=self._format_book_display(book, scheme),
            chapter=chapter,
            verse=None,
            target=targets[0],
            targets=tuple(targets),
            vulgate_chapter=v_ch,
            vulgate_verse=None,
            granularity="chapter",
            chapter_end=chapter_end if chapter_end != chapter else None,
            vulgate_chapter_end=v_ch_end,
            qualifier=qualifier,
            dual_label=dual,
            exact=exact,
            carried_over=carried_over,
            span=span,
            note=note,
        )

    def _parse_chapter_token(
        self,
        text: str,
        pos: int,
        book: BookInfo,
        scheme: str,
        allow_prologue: bool = True,
    ) -> Optional[Tuple[Union[int, str], int, str]]:
        """
        Parse a chapter token (Arabic, Roman, Prologue, or Esther A..F) at `pos`.
        Returns (normalized_chapter, end_pos, style) where style is 'roman' or 'arabic'.
        """
        n = len(text)
        pos = self._skip_ws(text, pos)
        if pos >= n:
            return None

        # Prologue
        if allow_prologue and book.has_prologue:
            m_prol = _PROL_RE.match(text, pos)
            if m_prol:
                end = m_prol.end()
                return "P", end, "arabic"

        # Esther Additions A..F in modern scheme
        if book.osis == "Esth" and scheme == "modern":
            m_esth = _ESTH_ADD_CH_RE.match(text, pos)
            if m_esth:
                return m_esth.group(1).upper(), m_esth.end(), "arabic"

        # Arabic chapter
        m_num = re.match(r"(\d+)(?![A-Za-z0-9])", text[pos:])
        if m_num:
            val = int(m_num.group(1))
            if val < 1:
                return None
            return val, pos + m_num.end(), "arabic"

        # Roman numeral chapter
        m_rom = _ROMAN_TOKEN_RE.match(text, pos)
        if m_rom:
            rom_tok = m_rom.group(0)
            val = parse_roman_numeral(rom_tok)
            if val is None:
                return None
            end = m_rom.end()
            # Consume optional trailing period on Roman numeral (e.g. "vi.")
            if end < n and text[end] == ".":
                end += 1
            return val, end, "roman"

        return None

    def _parse_verse_spec(
        self,
        text: str,
        pos: int,
        book: BookInfo,
        chapter: Union[int, str],
        scheme: str,
    ) -> Optional[Tuple[_VerseSpec, int]]:
        """Parse `<verse>[sub] ([-|to] [<ch_end><sep>]<verse_end>[sub])? [ff.|sq.|sqq.]?`."""
        pos = self._skip_ws(text, pos)
        m_start = _VERSE_TOKEN_RE.match(text, pos)
        if not m_start:
            return None

        v_start = int(m_start.group(1))
        sub_start = m_start.group(2).lower() if m_start.group(2) else None
        end_pos = m_start.end()

        v_end: Optional[int] = None
        ch_end: Optional[Union[int, str]] = None
        sub_end: Optional[str] = None

        m_conn = _RANGE_CONN_RE.match(text, end_pos)
        if m_conn:
            after_conn = m_conn.end()
            # Check for cross-chapter range first: e.g. "-2:3" or "- vii. 4"
            cross_parsed = self._try_cross_chapter_end(text, after_conn, book, scheme)
            if cross_parsed is not None:
                ch_end, v_end, sub_end, end_pos = cross_parsed
            else:
                m_vend = _VERSE_TOKEN_RE.match(text, after_conn)
                if m_vend:
                    v_end = int(m_vend.group(1))
                    sub_end = m_vend.group(2).lower() if m_vend.group(2) else None
                    end_pos = m_vend.end()
                elif sub_start is not None:
                    m_sub_end = _SUBVERSE_END_RE.match(text, after_conn)
                    if m_sub_end:
                        sub_end = m_sub_end.group(1).lower()
                        end_pos = m_sub_end.end()

        following = False
        m_fol = _FOLLOWING_RE.match(text, end_pos)
        if m_fol:
            following = True
            end_pos = m_fol.end()

        return (
            _VerseSpec(
                verse=v_start,
                verse_end=v_end,
                chapter_end=ch_end,
                subverse=sub_start,
                subverse_end=sub_end,
                following=following,
            ),
            end_pos,
        )

    def _try_cross_chapter_end(
        self,
        text: str,
        pos: int,
        book: BookInfo,
        scheme: str,
    ) -> Optional[Tuple[Union[int, str], int, Optional[str], int]]:
        """Check whether `pos` holds `<chapter_end><sep><verse_end>` for cross-chapter range."""
        ch_res = self._parse_chapter_token(text, pos, book, scheme, allow_prologue=False)
        if ch_res is None:
            return None
        ch_end, after_ch, ch_style = ch_res
        cur = after_ch
        if cur >= len(text):
            return None

        # Must have explicit chapter-verse separator or verse keyword before verse_end.
        # For Arabic numerals, commas delimit verse lists (e.g., "11:17-18, 24"), not ch:v.
        sep_pat = r"\s*(?::|\.)\s*" if ch_style == "arabic" else r"\s*(?::|\.|,)\s*"
        sep_match = re.match(sep_pat, text[cur:])
        kw_match = re.match(r"\s+(?:vers\.?|ver\.?|vv\.?|v\.)\s*", text[cur:], re.IGNORECASE)
        if kw_match:
            cur += kw_match.end()
        elif sep_match:
            cur += sep_match.end()
        elif ch_style == "roman" and text[cur].isspace():
            cur = self._skip_ws(text, cur)
        else:
            return None

        m_vend = _VERSE_TOKEN_RE.match(text, cur)
        if not m_vend:
            return None
        v_end = int(m_vend.group(1))
        sub_end = m_vend.group(2).lower() if m_vend.group(2) else None
        return ch_end, v_end, sub_end, m_vend.end()

    def _looks_like_new_book(self, text: str, pos: int, scheme: str, prose: bool) -> bool:
        pos = self._skip_ws(text, pos)
        if pos >= len(text):
            return False
        return self.book_index.match_at(text, pos, scheme=scheme, prose=prose) is not None

    def _looks_like_chapter_sep_and_verse(
        self, text: str, pos: int, book: BookInfo, scheme: str
    ) -> bool:
        """Check if `pos` holds `<chapter> <sep> <verse>` (e.g., `7:37` or `vii. 4`)."""
        ch_res = self._parse_chapter_token(text, pos, book, scheme, allow_prologue=True)
        if ch_res is None:
            return False
        _, after_ch, ch_style = ch_res
        cur = after_ch
        if cur >= len(text):
            return False
        if re.match(r"\s*(?::|\.)\s*\d", text[cur:]):
            return True
        if re.match(r"\s*,\s*(?:(?:vers\.?|ver\.?|vv\.?|v\.)\s*)?\d", text[cur:], re.IGNORECASE):
            # Exclude comma-separated verse lists like "54, 56" where ch_res matched digits
            # Only True here if ch_res was Roman/Prol OR followed by verse kw / another comma-verse
            if ch_style == "roman" or ch_res[0] == "P":
                return True
            # For Arabic "2, 7" after ";", check if there is a separator right after digit
            return False
        if re.match(r"\s+(?:vers\.?|ver\.?|vv\.?|v\.)\s*\d", text[cur:], re.IGNORECASE):
            return True
        if (ch_style == "roman" or ch_res[0] == "P") and re.match(r"\s+\d", text[cur:]):
            return True
        return False

    def _parse_after_book(
        self,
        text: str,
        pos: int,
        book: BookInfo,
        scheme: str,
        item_start: int,
        qualifier: Optional[str],
        ctx: CitationContext,
        prose: bool,
        matched_book_text: str,
    ) -> Optional[Tuple[ParsedCitation, int]]:
        """Parse chapter and/or verse specification immediately after matching `book`."""
        n = len(text)
        cur = pos
        if cur < n and text[cur] == ",":
            cur += 1
        cur = self._skip_ws(text, cur)

        # Optional "chap." / "ch." / "c." keyword
        has_chap_kw = False
        m_ckw = _CHAP_KW_RE.match(text, cur)
        if m_ckw:
            tok_lower = m_ckw.group(0).rstrip(".").lower()
            if tok_lower != "c":
                has_chap_kw = True
                cur = self._skip_ws(text, m_ckw.end())
            else:
                # Disambiguate "c." ("chap.") vs Roman 100 ("Ps. c. 1"):
                after_c = self._skip_ws(text, m_ckw.end())
                next_ch = self._parse_chapter_token(text, after_c, book, scheme)
                if next_ch is not None:
                    after_next = self._skip_ws(text, next_ch[1])
                    has_more_sep = (
                        after_next < n and text[after_next] in {":", ".", ","}
                    ) or bool(_VERSE_KW_RE.match(text, after_next))
                    if 100 > book.vulgate_chapters or has_more_sep:
                        has_chap_kw = True
                        cur = after_c

        if cur < n and text[cur] == ",":
            cur += 1
        cur = self._skip_ws(text, cur)

        # Single-chapter books: Jude, Phlm, Obad, 2John, 3John
        if book.vulgate_chapters == 1 and not has_chap_kw:
            # Explicit verse keyword: "Jude v. 9", "Jude ver. 9", "Jude vv. 9-11"
            m_vkw = _VERSE_KW_RE.match(text, cur)
            if m_vkw:
                after_vkw = self._skip_ws(text, m_vkw.end())
                v_spec_res = self._parse_verse_spec(text, after_vkw, book, 1, scheme)
                if v_spec_res is not None:
                    v_spec, end_pos = v_spec_res
                    raw = text[item_start:end_pos]
                    cit = self._resolve_verse_citation(
                        raw=raw,
                        book=book,
                        scheme=scheme,
                        chapter=1,
                        spec=v_spec,
                        qualifier=qualifier,
                        carried_over=False,
                        span=(item_start, end_pos),
                    )
                    ctx.book = book
                    ctx.chapter = 1
                    ctx.last_granularity = "verse"
                    ctx.last_chapter_style = "arabic"
                    ctx.last_citation = cit
                    return cit, end_pos

            # Check explicit "1:9" / "i. 9" vs single-number "Jude 9"
            ch_res = self._parse_chapter_token(text, cur, book, scheme, allow_prologue=False)
            if ch_res is not None:
                ch_val, after_ch, ch_style = ch_res
                after_ch_ws = self._skip_ws(text, after_ch)
                if ch_val == 1 and (
                    (after_ch < n and text[after_ch] in {":", "."})
                    or (
                        after_ch < n
                        and text[after_ch] == ","
                        and not self._looks_like_new_book(text, after_ch + 1, scheme, prose)
                        and bool(_VERSE_TOKEN_RE.match(text, self._skip_ws(text, after_ch + 1)))
                    )
                    or bool(_VERSE_KW_RE.match(text, after_ch_ws))
                    or (ch_style == "roman" and after_ch_ws > after_ch and bool(_VERSE_TOKEN_RE.match(text, after_ch_ws)))
                ):
                    sep_pos = after_ch
                    if sep_pos < n and text[sep_pos] in {":", ".", ","}:
                        sep_pos += 1
                    sep_pos = self._skip_ws(text, sep_pos)
                    m_vkw2 = _VERSE_KW_RE.match(text, sep_pos)
                    if m_vkw2:
                        sep_pos = self._skip_ws(text, m_vkw2.end())
                    v_spec_res = self._parse_verse_spec(text, sep_pos, book, 1, scheme)
                    if v_spec_res is not None:
                        v_spec, end_pos = v_spec_res
                        raw = text[item_start:end_pos]
                        cit = self._resolve_verse_citation(
                            raw=raw,
                            book=book,
                            scheme=scheme,
                            chapter=1,
                            spec=v_spec,
                            qualifier=qualifier,
                            carried_over=False,
                            span=(item_start, end_pos),
                        )
                        ctx.book = book
                        ctx.chapter = 1
                        ctx.last_granularity = "verse"
                        ctx.last_chapter_style = ch_style
                        ctx.last_citation = cit
                        return cit, end_pos

                # Single number after single-chapter book -> verse number (e.g. "Jude 9", "2 Jn 5")
                v_spec_res = self._parse_verse_spec(text, cur, book, 1, scheme)
                if v_spec_res is not None:
                    v_spec, end_pos = v_spec_res
                    if prose and _PROSE_TRAILING_UNIT_RE.match(text[end_pos:]):
                        return None
                    raw = text[item_start:end_pos]
                    cit = self._resolve_verse_citation(
                        raw=raw,
                        book=book,
                        scheme=scheme,
                        chapter=1,
                        spec=v_spec,
                        qualifier=qualifier,
                        carried_over=False,
                        span=(item_start, end_pos),
                    )
                    ctx.book = book
                    ctx.chapter = 1
                    ctx.last_granularity = "verse"
                    ctx.last_chapter_style = "arabic"
                    ctx.last_citation = cit
                    return cit, end_pos

        # Multi-chapter book (or single-chapter book with explicit "chap. 1"):
        ch_res = self._parse_chapter_token(text, cur, book, scheme, allow_prologue=True)
        if ch_res is None:
            return None
        ch_val, after_ch, ch_style = ch_res
        raw_ch_tok = text[cur:after_ch].strip()

        if prose and matched_book_text.rstrip(".").lower() in PROSE_RISKY_SHORT_CODES:
            # Modern 2-letter English-word lookalikes ("Is", "Am", "Ho", "Ob") in prose
            # must use Arabic chapters with explicit ':' / '.' or chapter/verse keywords.
            if ch_style != "arabic":
                return None

        # Look for chapter-verse separator
        after_ch_ws = self._skip_ws(text, after_ch)
        verse_pos: Optional[int] = None
        has_explicit_verse_sep = False

        if after_ch < n and text[after_ch] in {":", "."}:
            cand = self._skip_ws(text, after_ch + 1)
            m_vkw = _VERSE_KW_RE.match(text, cand)
            if m_vkw:
                cand = self._skip_ws(text, m_vkw.end())
            if _VERSE_TOKEN_RE.match(text, cand):
                verse_pos = cand
                has_explicit_verse_sep = True
        elif after_ch < n and text[after_ch] == ",":
            cand = self._skip_ws(text, after_ch + 1)
            m_vkw = _VERSE_KW_RE.match(text, cand)
            if m_vkw:
                cand = self._skip_ws(text, m_vkw.end())
                if _VERSE_TOKEN_RE.match(text, cand):
                    verse_pos = cand
                    has_explicit_verse_sep = True
            elif not self._looks_like_new_book(text, cand, scheme, prose):
                # Do not treat comma + Roman chapter list (", vi., vii.") as verse
                m_rom_next = _ROMAN_TOKEN_RE.match(text, cand)
                is_roman_ch_next = (
                    m_rom_next is not None
                    and parse_roman_numeral(m_rom_next.group(0)) is not None
                    and (
                        m_rom_next.end() >= n
                        or text[m_rom_next.end()] in {".", ",", ";", " "}
                    )
                )
                if not is_roman_ch_next and _VERSE_TOKEN_RE.match(text, cand):
                    # Risky 2-letter prose codes ("Is", "Am", "Ho", "Ob") require colon/period/ver.
                    if not (
                        prose
                        and matched_book_text.rstrip(".").lower() in PROSE_RISKY_SHORT_CODES
                        and ch_style == "arabic"
                    ):
                        verse_pos = cand
                        has_explicit_verse_sep = True
        elif _VERSE_KW_RE.match(text, after_ch_ws):
            m_vkw = _VERSE_KW_RE.match(text, after_ch_ws)
            assert m_vkw is not None
            cand = self._skip_ws(text, m_vkw.end())
            if _VERSE_TOKEN_RE.match(text, cand):
                verse_pos = cand
                has_explicit_verse_sep = True
        elif (ch_style == "roman" or ch_val == "P") and after_ch_ws > after_ch:
            # Avoid English pronoun "I" without trailing dot (e.g. "Am I 2...") in prose
            if not (prose and raw_ch_tok == "I" and not has_chap_kw):
                if _VERSE_TOKEN_RE.match(text, after_ch_ws):
                    verse_pos = after_ch_ws
                    has_explicit_verse_sep = True

        if verse_pos is not None:
            v_spec_res = self._parse_verse_spec(text, verse_pos, book, ch_val, scheme)
            if v_spec_res is not None:
                v_spec, end_pos = v_spec_res
                raw = text[item_start:end_pos]
                cit = self._resolve_verse_citation(
                    raw=raw,
                    book=book,
                    scheme=scheme,
                    chapter=ch_val,
                    spec=v_spec,
                    qualifier=qualifier,
                    carried_over=False,
                    span=(item_start, end_pos),
                )
                ctx.book = book
                ctx.chapter = v_spec.chapter_end if v_spec.chapter_end is not None else ch_val
                ctx.last_granularity = "verse"
                ctx.last_chapter_style = ch_style
                ctx.last_citation = cit
                return cit, end_pos

        # Chapter-only (or chapter-range) citation
        if prose:
            short_norm = matched_book_text.rstrip(".").lower()
            if short_norm in PROSE_RISKY_SHORT_CODES and not has_chap_kw:
                return None
            if (
                raw_ch_tok == "I"
                and not has_chap_kw
                and not (after_ch < n and text[after_ch] in {"-", "\u2013", "\u2014"})
            ):
                return None
            if not has_chap_kw and ch_style == "arabic":
                has_book_dot = matched_book_text.endswith(".")
                if not has_book_dot:
                    prefix_before = text[max(0, item_start - 20):item_start]
                    if not _PROSE_LEADIN_BEFORE_RE.search(prefix_before):
                        return None
                    if _PROSE_TRAILING_UNIT_RE.match(text[after_ch:]):
                        return None

        # Check chapter range: e.g. "Matt 5-7" or "Gen. i.-iii."
        ch_end: Optional[Union[int, str]] = None
        end_pos = after_ch
        m_conn = _RANGE_CONN_RE.match(text, end_pos)
        if m_conn:
            ch_end_res = self._parse_chapter_token(
                text, m_conn.end(), book, scheme, allow_prologue=False
            )
            if ch_end_res is not None:
                # Ensure end chapter is not immediately followed by :verse (which would be invalid here)
                after_end_ch = ch_end_res[1]
                if not (after_end_ch < n and text[after_end_ch] == ":"):
                    ch_end = ch_end_res[0]
                    end_pos = after_end_ch

        if prose and _PROSE_TRAILING_UNIT_RE.match(text[end_pos:]):
            return None

        raw = text[item_start:end_pos]
        cit = self._resolve_chapter_citation(
            raw=raw,
            book=book,
            scheme=scheme,
            chapter=ch_val,
            chapter_end=ch_end,
            qualifier=qualifier,
            carried_over=False,
            span=(item_start, end_pos),
        )
        ctx.book = book
        ctx.chapter = ch_end if ch_end is not None else ch_val
        ctx.last_granularity = "chapter"
        ctx.last_chapter_style = ch_style
        ctx.last_citation = cit
        return cit, end_pos

    def _parse_continuation(
        self,
        text: str,
        pos: int,
        saw_semicolon: bool,
        item_start: int,
        qualifier: Optional[str],
        ctx: CitationContext,
        prose: bool,
    ) -> Optional[Tuple[ParsedCitation, int]]:
        """Parse a contextual carry-over item (`ibid.`, `ver. 12`, `; vii. 4`, `, 56`)."""
        if ctx.book is None:
            return None
        book = ctx.book
        scheme = ctx.scheme
        n = len(text)
        cur = pos

        has_ibid = False
        m_ibid = _IBID_RE.match(text, cur)
        if m_ibid:
            has_ibid = True
            cur = m_ibid.end()
            if cur < n and text[cur] == ",":
                cur += 1
            cur = self._skip_ws(text, cur)

        # Optional "chap." keyword
        m_ckw = _CHAP_KW_RE.match(text, cur)
        if m_ckw:
            cur = self._skip_ws(text, m_ckw.end())
            ch_res = self._parse_chapter_token(text, cur, book, scheme, allow_prologue=True)
            if ch_res is None:
                return None
            ch_val, after_ch, ch_style = ch_res
            after_ch_ws = self._skip_ws(text, after_ch)
            verse_pos: Optional[int] = None
            if after_ch < n and text[after_ch] in {":", "."}:
                cand = self._skip_ws(text, after_ch + 1)
                m_vkw = _VERSE_KW_RE.match(text, cand)
                if m_vkw:
                    cand = self._skip_ws(text, m_vkw.end())
                if _VERSE_TOKEN_RE.match(text, cand):
                    verse_pos = cand
            elif after_ch < n and text[after_ch] == ",":
                cand = self._skip_ws(text, after_ch + 1)
                m_vkw = _VERSE_KW_RE.match(text, cand)
                if m_vkw:
                    cand = self._skip_ws(text, m_vkw.end())
                if _VERSE_TOKEN_RE.match(text, cand):
                    verse_pos = cand
            elif _VERSE_KW_RE.match(text, after_ch_ws):
                m_vkw = _VERSE_KW_RE.match(text, after_ch_ws)
                assert m_vkw is not None
                cand = self._skip_ws(text, m_vkw.end())
                if _VERSE_TOKEN_RE.match(text, cand):
                    verse_pos = cand
            elif ch_val == "P" and after_ch_ws > after_ch:
                if _VERSE_TOKEN_RE.match(text, after_ch_ws):
                    verse_pos = after_ch_ws

            if verse_pos is not None:
                v_spec_res = self._parse_verse_spec(text, verse_pos, book, ch_val, scheme)
                if v_spec_res is not None:
                    v_spec, end_pos = v_spec_res
                    cit = self._resolve_verse_citation(
                        raw=text[item_start:end_pos],
                        book=book,
                        scheme=scheme,
                        chapter=ch_val,
                        spec=v_spec,
                        qualifier=qualifier,
                        carried_over=True,
                        span=(item_start, end_pos),
                    )
                    ctx.chapter = v_spec.chapter_end if v_spec.chapter_end is not None else ch_val
                    ctx.last_granularity = "verse"
                    ctx.last_chapter_style = ch_style
                    ctx.last_citation = cit
                    return cit, end_pos

            cit = self._resolve_chapter_citation(
                raw=text[item_start:after_ch],
                book=book,
                scheme=scheme,
                chapter=ch_val,
                chapter_end=None,
                qualifier=qualifier,
                carried_over=True,
                span=(item_start, after_ch),
            )
            ctx.chapter = ch_val
            ctx.last_granularity = "chapter"
            ctx.last_chapter_style = ch_style
            ctx.last_citation = cit
            return cit, after_ch

        # Check explicit verse keyword ("ver.", "vers.", "vv.", "v.")
        m_vkw = _VERSE_KW_RE.match(text, cur)
        if m_vkw:
            kw_bare = m_vkw.group(0).rstrip(".").lower()
            # In Roman-chapter style after a semicolon (without ibid.), "v. 17" can mean chapter 5, verse 17
            treat_as_roman_ch5 = (
                kw_bare == "v"
                and not has_ibid
                and saw_semicolon
                and ctx.last_chapter_style == "roman"
                and self._looks_like_chapter_sep_and_verse(text, cur, book, scheme)
            )
            if not treat_as_roman_ch5:
                active_ch = ctx.chapter if ctx.chapter is not None else (1 if book.vulgate_chapters == 1 else None)
                if active_ch is None:
                    return None
                v_pos = self._skip_ws(text, m_vkw.end())
                v_spec_res = self._parse_verse_spec(text, v_pos, book, active_ch, scheme)
                if v_spec_res is None:
                    return None
                v_spec, end_pos = v_spec_res
                cit = self._resolve_verse_citation(
                    raw=text[item_start:end_pos],
                    book=book,
                    scheme=scheme,
                    chapter=active_ch,
                    spec=v_spec,
                    qualifier=qualifier,
                    carried_over=True,
                    span=(item_start, end_pos),
                )
                ctx.chapter = v_spec.chapter_end if v_spec.chapter_end is not None else active_ch
                ctx.last_granularity = "verse"
                ctx.last_citation = cit
                return cit, end_pos

        # Check new chapter + verse (e.g. "; vii. 4", "; 7:37", ", 2:7")
        if self._looks_like_chapter_sep_and_verse(text, cur, book, scheme):
            ch_res = self._parse_chapter_token(text, cur, book, scheme, allow_prologue=True)
            assert ch_res is not None
            ch_val, after_ch, ch_style = ch_res
            sep_pos = after_ch
            if sep_pos < n and text[sep_pos] in {":", ".", ","}:
                sep_pos += 1
            sep_pos = self._skip_ws(text, sep_pos)
            m_vkw2 = _VERSE_KW_RE.match(text, sep_pos)
            if m_vkw2:
                sep_pos = self._skip_ws(text, m_vkw2.end())
            v_spec_res = self._parse_verse_spec(text, sep_pos, book, ch_val, scheme)
            if v_spec_res is not None:
                v_spec, end_pos = v_spec_res
                cit = self._resolve_verse_citation(
                    raw=text[item_start:end_pos],
                    book=book,
                    scheme=scheme,
                    chapter=ch_val,
                    spec=v_spec,
                    qualifier=qualifier,
                    carried_over=True,
                    span=(item_start, end_pos),
                )
                ctx.chapter = v_spec.chapter_end if v_spec.chapter_end is not None else ch_val
                ctx.last_granularity = "verse"
                ctx.last_chapter_style = ch_style
                ctx.last_citation = cit
                return cit, end_pos

        # Check Roman chapter-only continuation (e.g. "Matt. v., vi., vii." or "John vi. 54; vii.")
        m_rom = _ROMAN_TOKEN_RE.match(text, cur)
        if m_rom and parse_roman_numeral(m_rom.group(0)) is not None:
            ch_val = parse_roman_numeral(m_rom.group(0))
            assert ch_val is not None
            end_pos = m_rom.end()
            if end_pos < n and text[end_pos] == ".":
                end_pos += 1
            cit = self._resolve_chapter_citation(
                raw=text[item_start:end_pos],
                book=book,
                scheme=scheme,
                chapter=ch_val,
                chapter_end=None,
                qualifier=qualifier,
                carried_over=True,
                span=(item_start, end_pos),
            )
            ctx.chapter = ch_val
            ctx.last_granularity = "chapter"
            ctx.last_chapter_style = "roman"
            ctx.last_citation = cit
            return cit, end_pos

        # Check bare Arabic verse/chapter continuation (e.g. ", 56", ", 13a", "; ibid. 58", "Gen. 1; 2")
        m_verse = _VERSE_TOKEN_RE.match(text, cur)
        if m_verse:
            if saw_semicolon and not has_ibid and ctx.last_granularity == "chapter" and m_verse.group(2) is None:
                ch_val = int(m_verse.group(1))
                end_pos = m_verse.end()
                cit = self._resolve_chapter_citation(
                    raw=text[item_start:end_pos],
                    book=book,
                    scheme=scheme,
                    chapter=ch_val,
                    chapter_end=None,
                    qualifier=qualifier,
                    carried_over=True,
                    span=(item_start, end_pos),
                )
                ctx.chapter = ch_val
                ctx.last_granularity = "chapter"
                ctx.last_chapter_style = "arabic"
                ctx.last_citation = cit
                return cit, end_pos

            if ctx.chapter is not None:
                v_spec_res = self._parse_verse_spec(text, cur, book, ctx.chapter, scheme)
                if v_spec_res is not None:
                    v_spec, end_pos = v_spec_res
                    cit = self._resolve_verse_citation(
                        raw=text[item_start:end_pos],
                        book=book,
                        scheme=scheme,
                        chapter=ctx.chapter,
                        spec=v_spec,
                        qualifier=qualifier,
                        carried_over=True,
                        span=(item_start, end_pos),
                    )
                    ctx.chapter = v_spec.chapter_end if v_spec.chapter_end is not None else ctx.chapter
                    ctx.last_granularity = "verse"
                    ctx.last_citation = cit
                    return cit, end_pos

        # Standalone "ibid." repeating the previous citation
        if has_ibid and ctx.last_citation is not None:
            prev = ctx.last_citation
            end_pos = m_ibid.end() if m_ibid else cur
            raw = text[item_start:end_pos]
            cit = ParsedCitation(
                raw=raw,
                label=prev.label,
                scheme=prev.scheme,
                osis=prev.osis,
                book_title=prev.book_title,
                chapter=prev.chapter,
                verse=prev.verse,
                target=prev.target,
                targets=prev.targets,
                vulgate_chapter=prev.vulgate_chapter,
                vulgate_verse=prev.vulgate_verse,
                granularity=prev.granularity,
                verse_end=prev.verse_end,
                chapter_end=prev.chapter_end,
                vulgate_chapter_end=prev.vulgate_chapter_end,
                vulgate_verse_end=prev.vulgate_verse_end,
                subverse=prev.subverse,
                subverse_end=prev.subverse_end,
                following=prev.following,
                qualifier=qualifier,
                dual_label=prev.dual_label,
                exact=prev.exact,
                is_superscription=prev.is_superscription,
                carried_over=True,
                span=(item_start, end_pos),
                note=prev.note,
            )
            ctx.last_citation = cit
            return cit, end_pos

        return None

    def _parse_canonical_id_at(
        self, text: str, pos: int, scheme: str, ctx: CitationContext
    ) -> Optional[Tuple[ParsedCitation, int]]:
        m = _CANONICAL_ID_RE.match(text, pos)
        if not m:
            return None
        osis_tok, ch_tok, v_tok = m.groups()
        try:
            book = self.catalog.get_book(osis_tok, scheme="vulgate")
        except KeyError:
            return None
        ch: Union[int, str] = ch_tok.upper() if ch_tok.isalpha() else int(ch_tok)
        v_num = int(v_tok)
        cit = self._resolve_verse_citation(
            raw=m.group(0),
            book=book,
            scheme="vulgate",
            chapter=ch,
            spec=_VerseSpec(verse=v_num),
            qualifier=None,
            carried_over=False,
            span=(m.start(), m.end()),
        )
        # Keep requested scheme context updated if vulgate ID appeared
        ctx.book = book
        ctx.chapter = ch
        ctx.last_granularity = "verse"
        ctx.last_chapter_style = "arabic"
        ctx.last_citation = cit
        return cit, m.end()

    def _consume_chain(
        self,
        text: str,
        start_pos: int,
        ctx: CitationContext,
        prose: bool,
        strict: bool,
    ) -> Tuple[List[ParsedCitation], int]:
        """Parse one or more chained citations starting at `start_pos`."""
        n = len(text)
        pos = start_pos
        results: List[ParsedCitation] = []
        first_item = True
        saw_semicolon = False

        while pos < n:
            last_good_pos = pos
            pos = self._skip_ws(text, pos)
            if pos >= n:
                return results, last_good_pos

            if not first_item:
                saw_semicolon = False
                consumed_sep = False
                while pos < n:
                    m_sep = _LEADIN_CONNECTOR_RE.match(text[pos:])
                    if not m_sep:
                        break
                    if ";" in m_sep.group(0):
                        saw_semicolon = True
                    pos = self._skip_ws(text, pos + m_sep.end())
                    consumed_sep = True
                if not consumed_sep:
                    return results, last_good_pos

            # Optional leading qualifier ("cf.", "see", "also", etc.)
            qualifier: Optional[str] = None
            while pos < n:
                m_qual = _QUALIFIER_RE.match(text, pos)
                if not m_qual:
                    break
                qualifier = m_qual.group(0).strip().rstrip(".").lower()
                pos = self._skip_ws(text, m_qual.end())

            if pos >= n:
                if strict and first_item:
                    raise CitationParseError(f"Incomplete citation near qualifier in {text!r}.")
                return results, last_good_pos

            item_start = pos

            # Canonical node ID?
            cid_res = self._parse_canonical_id_at(text, pos, ctx.scheme, ctx)
            if cid_res is not None:
                cit, pos = cid_res
                results.append(cit)
                first_item = False
                continue

            # Explicit book match?
            book_match = self.book_index.match_at(text, pos, scheme=ctx.scheme, prose=prose)
            if book_match is not None:
                book, after_book, matched_book_text = book_match
                if prose and book.osis in _PROSE_TITLE_BOOKS:
                    prefix_win = text[max(0, pos - 25):pos]
                    if _PROSE_TITLE_BLOCK_RE.search(prefix_win):
                        if first_item:
                            return [], start_pos
                        return results, last_good_pos

                saved_ctx = (
                    ctx.book,
                    ctx.chapter,
                    ctx.last_granularity,
                    ctx.last_chapter_style,
                    ctx.last_citation,
                )
                try:
                    parsed_after = self._parse_after_book(
                        text=text,
                        pos=after_book,
                        book=book,
                        scheme=ctx.scheme,
                        item_start=item_start,
                        qualifier=qualifier,
                        ctx=ctx,
                        prose=prose,
                        matched_book_text=matched_book_text,
                    )
                except CitationParseError:
                    ctx.book, ctx.chapter, ctx.last_granularity, ctx.last_chapter_style, ctx.last_citation = saved_ctx
                    if strict:
                        raise
                    if first_item:
                        return [], start_pos
                    return results, last_good_pos

                if parsed_after is None:
                    ctx.book, ctx.chapter, ctx.last_granularity, ctx.last_chapter_style, ctx.last_citation = saved_ctx
                    if strict and first_item:
                        raise CitationParseError(
                            f"Missing or invalid chapter/verse after book {matched_book_text!r} in {text!r}."
                        )
                    if first_item:
                        return [], start_pos
                    return results, last_good_pos

                cit, pos = parsed_after
                results.append(cit)
                first_item = False
                continue

            # Contextual carry-over continuation (`ibid.`, `ver. 12`, `; vii. 4`, `, 56`)
            try:
                cont_res = self._parse_continuation(
                    text=text,
                    pos=pos,
                    saw_semicolon=saw_semicolon,
                    item_start=item_start,
                    qualifier=qualifier,
                    ctx=ctx,
                    prose=prose,
                )
            except CitationParseError:
                if strict:
                    raise
                if first_item:
                    return [], start_pos
                return results, last_good_pos

            if cont_res is not None:
                cit, pos = cont_res
                results.append(cit)
                first_item = False
                continue

            if strict and (first_item or pos < n):
                raise CitationParseError(
                    f"Unrecognized Scripture citation syntax at offset {pos}: {text[pos:]!r}"
                )
            return results, last_good_pos

        return results, pos

    def parse_citations(
        self,
        text: str,
        scheme: str = "modern",
        context: Optional[CitationContext] = None,
        strict: bool = True,
    ) -> List[ParsedCitation]:
        """
        Parse a structured citation string or multi-reference chain into ParsedCitation items.

        Supports semicolon/comma chains and carry-over (`ibid.`, `ver. 12`, `; vii. 4`).
        """
        if scheme not in VALID_SCHEMES:
            raise ValueError(f"Invalid scheme {scheme!r}; expected one of {sorted(VALID_SCHEMES)}.")
        if not text or not text.strip():
            return []

        ctx = context if context is not None else CitationContext(scheme=scheme)
        ctx.scheme = scheme

        start = self._skip_ws(text, 0)
        results, end_pos = self._consume_chain(
            text=text,
            start_pos=start,
            ctx=ctx,
            prose=False,
            strict=strict,
        )
        end_pos = self._skip_ws(text, end_pos)
        if end_pos < len(text) and text[end_pos] == ".":
            end_pos = self._skip_ws(text, end_pos + 1)

        if strict and end_pos < len(text):
            raise CitationParseError(
                f"Trailing unparsed citation text at offset {end_pos}: {text[end_pos:]!r}"
            )
        if strict and not results:
            raise CitationParseError(f"No valid Scripture citation found in {text!r}.")
        return results

    def parse_citation(
        self,
        citation: str,
        scheme: str = "modern",
        context: Optional[CitationContext] = None,
    ) -> ParsedCitation:
        """Parse a single structured citation string into one ParsedCitation."""
        results = self.parse_citations(citation, scheme=scheme, context=context, strict=True)
        if len(results) != 1:
            raise CitationParseError(
                f"Expected a single citation, found {len(results)} in {citation!r}; use parse_citations()."
            )
        return results[0]

    def extract_citations(
        self,
        text: str,
        scheme: str = "modern",
        context: Optional[CitationContext] = None,
    ) -> List[ParsedCitation]:
        """
        Extract all valid Scripture citations from free-text prose or footnotes.

        Handles inline citations, parenthetical chains, and contextual `ibid.` /
        `ver.` carry-overs while ignoring non-citation English prose, page numbers,
        Patristic/Council citations, and secular/papal Roman numerals.
        """
        if scheme not in VALID_SCHEMES:
            raise ValueError(f"Invalid scheme {scheme!r}; expected one of {sorted(VALID_SCHEMES)}.")
        if not text or not text.strip():
            return []

        ctx = context if context is not None else CitationContext(scheme=scheme)
        ctx.scheme = scheme

        results: List[ParsedCitation] = []
        n = len(text)
        pos = 0
        last_match_end = 0

        while pos < n:
            # Find earliest candidate among: canonical ID, book name, or carry-over anchor
            cand_positions: List[Tuple[int, str]] = []

            m_cid = _CANONICAL_ID_RE.search(text, pos)
            if m_cid:
                cand_positions.append((m_cid.start(), "cid"))

            book_search = self.book_index.search_next(text, pos, scheme=scheme, prose=True)
            if book_search is not None:
                cand_positions.append((book_search[1], "book"))

            if ctx.book is not None:
                m_carry = _PROSE_CARRY_ANCHOR_RE.search(text, pos)
                if m_carry:
                    cand_positions.append((m_carry.start(), "carry"))

            if not cand_positions:
                break

            cand_positions.sort(key=lambda item: item[0])
            next_pos, kind = cand_positions[0]

            # Reset carry-over context if intervening text cites a non-Scriptural work or new paragraph
            gap = text[last_match_end:next_pos]
            if "\n\n" in gap or "\r\n\r\n" in gap or _NON_SCRIPTURE_RESET_RE.search(gap):
                ctx.reset()
                if kind == "carry":
                    pos = next_pos + 1
                    continue

            if kind == "carry" and _RELATIVE_CHAPTER_RESET_RE.search(gap):
                ctx.chapter = None
                pos = next_pos + 1
                continue

            if kind == "carry" and ctx.book is None:
                pos = next_pos + 1
                continue

            # For carry anchors in prose, ignore leading "ver." at footnote start if no context
            if kind == "carry":
                # Check whether a qualifier precedes the carry anchor within a few chars
                chain_items, end_pos = self._consume_chain(
                    text=text,
                    start_pos=next_pos,
                    ctx=ctx,
                    prose=True,
                    strict=False,
                )
                if chain_items:
                    results.extend(chain_items)
                    last_match_end = end_pos
                    pos = end_pos
                else:
                    pos = next_pos + 1
                continue

            chain_items, end_pos = self._consume_chain(
                text=text,
                start_pos=next_pos,
                ctx=ctx,
                prose=True,
                strict=False,
            )
            if chain_items:
                results.extend(chain_items)
                last_match_end = end_pos
                pos = end_pos
            else:
                # Advance past failed candidate start
                if kind == "book" and book_search is not None:
                    pos = max(next_pos + 1, book_search[2])
                else:
                    pos = next_pos + 1

        return results


@lru_cache(maxsize=1)
def get_default_parser() -> CitationParser:
    """Return a cached CitationParser backed by corpus/versification/."""
    return CitationParser()


def parse_citation(
    citation: str,
    scheme: str = "modern",
    context: Optional[CitationContext] = None,
) -> ParsedCitation:
    """Parse a single structured citation string using the default CitationParser."""
    return get_default_parser().parse_citation(citation, scheme=scheme, context=context)


def parse_citations(
    text: str,
    scheme: str = "modern",
    context: Optional[CitationContext] = None,
    strict: bool = True,
) -> List[ParsedCitation]:
    """Parse a structured citation string or chain using the default CitationParser."""
    return get_default_parser().parse_citations(
        text, scheme=scheme, context=context, strict=strict
    )


def extract_citations(
    text: str,
    scheme: str = "modern",
    context: Optional[CitationContext] = None,
) -> List[ParsedCitation]:
    """Extract all valid Scripture citations from prose/footnotes using the default CitationParser."""
    return get_default_parser().extract_citations(text, scheme=scheme, context=context)


def serialize_citations(
    citations: Sequence[ParsedCitation], include_dual_label: bool = False
) -> List[Dict[str, Any]]:
    """Convert a sequence of ParsedCitation items into corpus-ready JSON dictionaries."""
    return [c.to_dict(include_dual_label=include_dual_label) for c in citations]


def main(argv: Optional[Sequence[str]] = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    arg_parser = argparse.ArgumentParser(
        description="Parse or extract Catholic Scripture citations (Vulgate or Modern)."
    )
    arg_parser.add_argument(
        "text",
        help="Citation string or prose/footnote text to parse.",
    )
    arg_parser.add_argument(
        "--scheme",
        choices=sorted(VALID_SCHEMES),
        default="modern",
        help="Input versification scheme (default: modern).",
    )
    arg_parser.add_argument(
        "--mode",
        choices=("parse", "extract"),
        default="parse",
        help="Parsing mode: 'parse' for citation strings or 'extract' for prose/footnotes.",
    )
    arg_parser.add_argument(
        "--versification-dir",
        type=Path,
        default=DEFAULT_VERSIFICATION_DIR,
        help="Path to corpus/versification directory.",
    )
    arg_parser.add_argument(
        "--dual-label",
        action="store_true",
        help="Include 'dual_label' in JSON output.",
    )
    args = arg_parser.parse_args(argv)

    parser = CitationParser(versification_dir=args.versification_dir)
    try:
        if args.mode == "parse":
            items = parser.parse_citations(args.text, scheme=args.scheme, strict=True)
        else:
            items = parser.extract_citations(args.text, scheme=args.scheme)
    except CitationParseError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    payload = serialize_citations(items, include_dual_label=args.dual_label)
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
