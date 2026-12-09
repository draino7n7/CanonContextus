#!/usr/bin/env python3
"""
73-Book Catholic Canon Catalog & Bidirectional Vulgate-to-Modern Versification Resolver.

Maps deterministically between:
  - "vulgate": 1899 Douay-Rheims Catholic Bible (Clementine Vulgate numbering)
  - "modern": Modern Catholic / Hebrew versification (NABRE / Nova Vulgata / 1992 CCC)

Resolves references in either scheme to canonical node IDs:
  douay-rheims:<OSIS>.<Chapter>.<Verse>
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from functools import lru_cache
import json
from pathlib import Path
import re
import sys
from typing import Any, Dict, List, Optional, Set, Tuple, Union

VALID_SCHEMES: Set[str] = {"vulgate", "modern"}
DEFAULT_VERSIFICATION_DIR: Path = (
    Path(__file__).resolve().parent.parent / "corpus" / "versification"
)

_ROMAN_PREFIX_MAP: Dict[str, str] = {
    "i": "1",
    "ii": "2",
    "iii": "3",
    "iv": "4",
    "1st": "1",
    "2nd": "2",
    "3rd": "3",
    "4th": "4",
}

_CANONICAL_ID_RE = re.compile(
    r"^douay-rheims:([A-Za-z0-9]+)\.([PpAaBbCcDdEeFf]|\d+)\.(\d+)$"
)
_CITATION_FULL_RE = re.compile(
    r"^\s*(.+?)\s+(?:(Prologue|Prol\.?|P)|([A-Fa-f]|\d+))\s*[:.,]\s*(\d+)(?:\s*[-]\s*(\d+))?\s*$",
    re.IGNORECASE,
)
_CITATION_SINGLE_CH_RE = re.compile(
    r"^\s*(.+?)\s+(?:(Prologue|Prol\.?|P)\s+)?(\d+)(?:\s*[-]\s*(\d+))?\s*$",
    re.IGNORECASE,
)


def _normalize_key(raw: str) -> str:
    """Normalize a book title or abbreviation for scheme-aware lookup."""
    text = raw.strip().replace(".", " ")
    text = re.sub(r"\s+", " ", text).strip().lower()
    if text.startswith("the "):
        text = text[4:].strip()
    parts = text.split(" ", 1)
    if len(parts) == 2 and parts[0] in _ROMAN_PREFIX_MAP:
        text = f"{_ROMAN_PREFIX_MAP[parts[0]]} {parts[1]}"
    return text


def _normalize_chapter(chapter: Union[int, str], book: BookInfo) -> Union[int, str]:
    """Normalize chapter tokens into int, 'P' (prologue), or 'A'..'F' (Esther additions)."""
    if isinstance(chapter, int):
        return chapter
    token = str(chapter).strip()
    upper = token.upper()
    if upper in {"P", "PROL", "PROLOGUE"}:
        if not book.has_prologue:
            raise ValueError(f"Book '{book.osis}' does not have a prologue chapter.")
        return "P"
    if book.osis == "Esth" and upper in {"A", "B", "C", "D", "E", "F"}:
        return upper
    if token.isdigit():
        return int(token)
    raise ValueError(f"Invalid chapter {chapter!r} for book '{book.osis}'.")


@dataclass(frozen=True)
class SegmentRule:
    """Bidirectional verse-range correspondence between Vulgate and Modern coordinates."""

    v_chapter: Union[int, str]
    v_start: int
    v_end: int
    m_chapter: Union[int, str]
    m_start: int
    m_end: int
    note: Optional[str] = None


@dataclass(frozen=True)
class BookInfo:
    """Metadata for a single book in the 73-book Catholic canon."""

    order: int
    testament: str
    testament_order: int
    code: str
    osis: str
    usfm: str
    vulgate_title: str
    vulgate_abbrev: str
    vulgate_abbreviations: Tuple[str, ...]
    modern_title: str
    modern_abbrev: str
    modern_abbreviations: Tuple[str, ...]
    aliases: Tuple[str, ...]
    deuterocanonical: bool
    has_prologue: bool
    vulgate_chapters: int
    modern_chapters: int
    vulgate_chapter_verses: Dict[str, int]

    def max_vulgate_verse(self, chapter: Union[int, str]) -> Optional[int]:
        """Return max verse number for a Vulgate chapter, or None if prologue/unbounded."""
        if chapter == "P":
            return None
        return self.vulgate_chapter_verses.get(str(chapter))

    def validate_vulgate_coordinates(self, chapter: Union[int, str], verse: int) -> None:
        """Raise ValueError if (chapter, verse) is outside 1899 Douay-Rheims bounds."""
        if chapter == "P":
            if not self.has_prologue:
                raise ValueError(f"Book '{self.osis}' has no prologue chapter.")
            if verse < 1:
                raise ValueError(f"Prologue verse must be >= 1, got {verse}.")
            return
        if not isinstance(chapter, int):
            raise ValueError(
                f"Chapter {chapter!r} is not valid in Vulgate numbering for '{self.osis}'."
            )
        max_v = self.max_vulgate_verse(chapter)
        if max_v is None:
            raise ValueError(
                f"Vulgate '{self.vulgate_title}' ({self.osis}) has no chapter {chapter} "
                f"(valid range 1..{self.vulgate_chapters})."
            )
        if verse < 1 or verse > max_v:
            raise ValueError(
                f"Vulgate {self.osis} {chapter}:{verse} is out of bounds "
                f"(chapter {chapter} has verses 1..{max_v})."
            )


@dataclass(frozen=True)
class ScriptureReference:
    """Structured biblical reference within a specific versification scheme."""

    osis: str
    chapter: Union[int, str]
    verse: int
    scheme: str
    verse_end: Optional[int] = None
    is_superscription: bool = False
    note: Optional[str] = None

    @property
    def canonical_node_id(self) -> str:
        """Return canonical douay-rheims:<OSIS>.<Chapter>.<Verse> ID for Vulgate refs."""
        if self.scheme != "vulgate":
            raise ValueError(
                "canonical_node_id requires scheme='vulgate'; convert modern references first."
            )
        return f"douay-rheims:{self.osis}.{self.chapter}.{self.verse}"


@dataclass(frozen=True)
class MappedReference:
    """Result of resolving or converting a Scripture reference between schemes."""

    source: ScriptureReference
    target: ScriptureReference
    canonical_node_id: str
    exact: bool = True

    @property
    def osis(self) -> str:
        return self.target.osis

    @property
    def chapter(self) -> Union[int, str]:
        return self.target.chapter

    @property
    def verse(self) -> int:
        return self.target.verse

    @property
    def verse_end(self) -> Optional[int]:
        return self.target.verse_end

    @property
    def scheme(self) -> str:
        return self.target.scheme

    @property
    def is_superscription(self) -> bool:
        return self.target.is_superscription

    @property
    def note(self) -> Optional[str]:
        return self.target.note


class VersificationCatalog:
    """Loads 73-book canon metadata and Vulgate-Modern versification mappings."""

    def __init__(self, versification_dir: Optional[Path] = None) -> None:
        base_dir = versification_dir or DEFAULT_VERSIFICATION_DIR
        books_path = base_dir / "books.json"
        map_path = base_dir / "vulgate_modern_map.json"

        books_data = json.loads(books_path.read_text(encoding="utf-8"))
        map_data = json.loads(map_path.read_text(encoding="utf-8"))

        self._books: List[BookInfo] = []
        self._by_osis: Dict[str, BookInfo] = {}
        self._by_osis_lower: Dict[str, BookInfo] = {}
        self._by_usfm_upper: Dict[str, BookInfo] = {}
        self._by_code_lower: Dict[str, BookInfo] = {}
        self._vulgate_index: Dict[str, BookInfo] = {}
        self._modern_index: Dict[str, BookInfo] = {}
        self._alias_index: Dict[str, BookInfo] = {}

        for raw in books_data["books"]:
            book = BookInfo(
                order=int(raw["order"]),
                testament=str(raw["testament"]),
                testament_order=int(raw["testament_order"]),
                code=str(raw["code"]),
                osis=str(raw["osis"]),
                usfm=str(raw["usfm"]),
                vulgate_title=str(raw["vulgate_title"]),
                vulgate_abbrev=str(raw["vulgate_abbrev"]),
                vulgate_abbreviations=tuple(raw["vulgate_abbreviations"]),
                modern_title=str(raw["modern_title"]),
                modern_abbrev=str(raw["modern_abbrev"]),
                modern_abbreviations=tuple(raw["modern_abbreviations"]),
                aliases=tuple(raw.get("aliases", [])),
                deuterocanonical=bool(raw["deuterocanonical"]),
                has_prologue=bool(raw["has_prologue"]),
                vulgate_chapters=int(raw["vulgate_chapters"]),
                modern_chapters=int(raw["modern_chapters"]),
                vulgate_chapter_verses={
                    str(k): int(v) for k, v in raw["vulgate_chapter_verses"].items()
                },
            )
            self._books.append(book)
            self._by_osis[book.osis] = book
            self._by_osis_lower[book.osis.lower()] = book
            self._by_usfm_upper[book.usfm.upper()] = book
            self._by_code_lower[book.code.lower()] = book

            for key in (book.vulgate_title, book.vulgate_abbrev, *book.vulgate_abbreviations):
                self._vulgate_index.setdefault(_normalize_key(key), book)

            for key in (book.modern_title, book.modern_abbrev, *book.modern_abbreviations):
                self._modern_index.setdefault(_normalize_key(key), book)

            for key in book.aliases:
                self._alias_index.setdefault(_normalize_key(key), book)

        self._segments_by_osis: Dict[str, List[SegmentRule]] = {}
        self._vulgate_owned: Dict[str, Set[Tuple[Union[int, str], int]]] = {}
        self._modern_owned: Dict[str, Set[Tuple[Union[int, str], int]]] = {}

        psalm_segments: List[SegmentRule] = []
        for entry in map_data["psalms"]["entries"]:
            for seg in entry["segments"]:
                psalm_segments.append(self._parse_segment(seg))
        self._register_segments("Ps", psalm_segments)

        for rule in map_data["book_rules"]:
            osis = str(rule["osis"])
            segs = [self._parse_segment(s) for s in rule["segments"]]
            self._register_segments(osis, segs)

    @staticmethod
    def _parse_segment(seg: Dict[str, Any]) -> SegmentRule:
        return SegmentRule(
            v_chapter=seg["v_chapter"],
            v_start=int(seg["v_start"]),
            v_end=int(seg["v_end"]),
            m_chapter=seg["m_chapter"],
            m_start=int(seg["m_start"]),
            m_end=int(seg["m_end"]),
            note=seg.get("note"),
        )

    def _register_segments(self, osis: str, segments: List[SegmentRule]) -> None:
        self._segments_by_osis[osis] = segments
        v_set: Set[Tuple[Union[int, str], int]] = set()
        m_set: Set[Tuple[Union[int, str], int]] = set()
        for seg in segments:
            for vv in range(seg.v_start, seg.v_end + 1):
                v_set.add((seg.v_chapter, vv))
            if seg.m_start > 0:
                for mv in range(seg.m_start, seg.m_end + 1):
                    m_set.add((seg.m_chapter, mv))
        self._vulgate_owned[osis] = v_set
        self._modern_owned[osis] = m_set

    def all_books(self) -> List[BookInfo]:
        """Return all 73 canonical books in Catholic canonical order."""
        return list(self._books)

    def old_testament_books(self) -> List[BookInfo]:
        """Return the 46 Old Testament books in canonical order."""
        return [b for b in self._books if b.testament == "OT"]

    def new_testament_books(self) -> List[BookInfo]:
        """Return the 27 New Testament books in canonical order."""
        return [b for b in self._books if b.testament == "NT"]

    def get_book(self, identifier: str, scheme: Optional[str] = None) -> BookInfo:
        """
        Look up a book by OSIS ID, USFM ID, code, Vulgate title/abbrev, or Modern title/abbrev.

        When `scheme` is 'vulgate', titles like '1 Kings' resolve to 1 Samuel (Douay-Rheims).
        When `scheme` is 'modern' or None, '1 Kings' resolves to 1 Kings (3 Kings in Vulgate).
        Canonical OSIS IDs (such as '1Sam', '1Kgs', 'Ps') and 3-letter USFM codes ('1SA', '1KI')
        always resolve unambiguously regardless of scheme.
        """
        if scheme is not None and scheme not in VALID_SCHEMES:
            raise ValueError(f"Invalid scheme {scheme!r}; expected one of {sorted(VALID_SCHEMES)}.")

        raw = identifier.strip()
        if not raw:
            raise KeyError("Book identifier cannot be empty.")

        if raw in self._by_osis:
            return self._by_osis[raw]
        if raw.upper() in self._by_usfm_upper and len(raw) == 3:
            return self._by_usfm_upper[raw.upper()]
        if raw.lower() in self._by_code_lower:
            return self._by_code_lower[raw.lower()]
        if raw.lower() in self._by_osis_lower:
            return self._by_osis_lower[raw.lower()]

        norm = _normalize_key(raw)
        if scheme == "vulgate":
            for index in (self._vulgate_index, self._modern_index, self._alias_index):
                if norm in index:
                    return index[norm]
        else:
            for index in (self._modern_index, self._vulgate_index, self._alias_index):
                if norm in index:
                    return index[norm]

        raise KeyError(f"Unknown Catholic canonical book identifier: {identifier!r}")

    def _map_vulgate_to_modern(
        self, book: BookInfo, chapter: Union[int, str], verse: int
    ) -> Tuple[ScriptureReference, bool]:
        book.validate_vulgate_coordinates(chapter, verse)
        segments = self._segments_by_osis.get(book.osis, [])
        for seg in segments:
            if seg.v_chapter == chapter and seg.v_start <= verse <= seg.v_end:
                if seg.m_start == 0 and seg.m_end == 0:
                    return (
                        ScriptureReference(
                            osis=book.osis,
                            chapter=seg.m_chapter,
                            verse=0,
                            scheme="modern",
                            is_superscription=True,
                            note=seg.note,
                        ),
                        False,
                    )
                v_span = seg.v_end - seg.v_start
                m_span = seg.m_end - seg.m_start
                if v_span == m_span:
                    m_verse = seg.m_start + (verse - seg.v_start)
                    return (
                        ScriptureReference(
                            osis=book.osis,
                            chapter=seg.m_chapter,
                            verse=m_verse,
                            scheme="modern",
                            note=seg.note,
                        ),
                        True,
                    )
                if m_span == 0:
                    return (
                        ScriptureReference(
                            osis=book.osis,
                            chapter=seg.m_chapter,
                            verse=seg.m_start,
                            scheme="modern",
                            note=seg.note,
                        ),
                        False,
                    )
                return (
                    ScriptureReference(
                        osis=book.osis,
                        chapter=seg.m_chapter,
                        verse=seg.m_start,
                        verse_end=seg.m_end,
                        scheme="modern",
                        note=seg.note,
                    ),
                    False,
                )

        return (
            ScriptureReference(
                osis=book.osis,
                chapter=chapter,
                verse=verse,
                scheme="modern",
            ),
            True,
        )

    def _map_modern_to_vulgate(
        self, book: BookInfo, chapter: Union[int, str], verse: int
    ) -> Tuple[ScriptureReference, bool]:
        if verse < 1:
            raise ValueError(f"Modern verse must be >= 1, got {verse}.")

        segments = self._segments_by_osis.get(book.osis, [])
        for seg in segments:
            if seg.m_chapter == chapter and seg.m_start > 0 and seg.m_start <= verse <= seg.m_end:
                v_span = seg.v_end - seg.v_start
                m_span = seg.m_end - seg.m_start
                if v_span == m_span:
                    v_verse = seg.v_start + (verse - seg.m_start)
                    return (
                        ScriptureReference(
                            osis=book.osis,
                            chapter=seg.v_chapter,
                            verse=v_verse,
                            scheme="vulgate",
                            note=seg.note,
                        ),
                        True,
                    )
                if v_span == 0:
                    return (
                        ScriptureReference(
                            osis=book.osis,
                            chapter=seg.v_chapter,
                            verse=seg.v_start,
                            scheme="vulgate",
                            note=seg.note,
                        ),
                        False,
                    )
                return (
                    ScriptureReference(
                        osis=book.osis,
                        chapter=seg.v_chapter,
                        verse=seg.v_start,
                        verse_end=seg.v_end,
                        scheme="vulgate",
                        note=seg.note,
                    ),
                    False,
                )

        if book.osis == "Ps":
            raise ValueError(
                f"Modern Psalm {chapter}:{verse} is out of bounds for the 150-Psalm canon."
            )

        if isinstance(chapter, int) and chapter > book.modern_chapters:
            raise ValueError(
                f"Modern '{book.modern_title}' ({book.osis}) has {book.modern_chapters} chapter(s), "
                f"so chapter {chapter} does not exist in modern numbering."
            )

        owned_v = self._vulgate_owned.get(book.osis, set())
        if (chapter, verse) in owned_v:
            raise ValueError(
                f"Modern {book.osis} {chapter}:{verse} is out of bounds in modern numbering "
                f"(that verse coordinate belongs to a shifted Vulgate section)."
            )

        book.validate_vulgate_coordinates(chapter, verse)
        return (
            ScriptureReference(
                osis=book.osis,
                chapter=chapter,
                verse=verse,
                scheme="vulgate",
            ),
            True,
        )

    def convert(
        self,
        book: str,
        chapter: Union[int, str],
        verse: int,
        from_scheme: str = "modern",
        to_scheme: str = "vulgate",
    ) -> MappedReference:
        """Convert a Scripture coordinate between 'vulgate' and 'modern' schemes."""
        if from_scheme not in VALID_SCHEMES or to_scheme not in VALID_SCHEMES:
            raise ValueError(
                f"Schemes must be in {sorted(VALID_SCHEMES)}; got {from_scheme!r} -> {to_scheme!r}."
            )

        book_info = self.get_book(book, scheme=from_scheme)
        norm_ch = _normalize_chapter(chapter, book_info)

        if from_scheme == "vulgate":
            book_info.validate_vulgate_coordinates(norm_ch, verse)
            source = ScriptureReference(
                osis=book_info.osis,
                chapter=norm_ch,
                verse=verse,
                scheme="vulgate",
            )
            if to_scheme == "vulgate":
                return MappedReference(
                    source=source,
                    target=source,
                    canonical_node_id=source.canonical_node_id,
                    exact=True,
                )
            target, exact = self._map_vulgate_to_modern(book_info, norm_ch, verse)
            return MappedReference(
                source=source,
                target=target,
                canonical_node_id=source.canonical_node_id,
                exact=exact,
            )

        source = ScriptureReference(
            osis=book_info.osis,
            chapter=norm_ch,
            verse=verse,
            scheme="modern",
        )
        vulgate_ref, exact = self._map_modern_to_vulgate(book_info, norm_ch, verse)
        if to_scheme == "vulgate":
            return MappedReference(
                source=source,
                target=vulgate_ref,
                canonical_node_id=vulgate_ref.canonical_node_id,
                exact=exact,
            )

        return MappedReference(
            source=source,
            target=source,
            canonical_node_id=vulgate_ref.canonical_node_id,
            exact=True,
        )

    def parse_citation(self, citation: str, scheme: str = "modern") -> ScriptureReference:
        """Parse a human Scripture citation or canonical node ID into a ScriptureReference."""
        if scheme not in VALID_SCHEMES:
            raise ValueError(f"Invalid scheme {scheme!r}; expected one of {sorted(VALID_SCHEMES)}.")

        stripped = citation.strip()
        cid_match = _CANONICAL_ID_RE.match(stripped)
        if cid_match:
            osis_tok, ch_tok, v_tok = cid_match.groups()
            book_info = self.get_book(osis_tok, scheme="vulgate")
            norm_ch = _normalize_chapter(ch_tok, book_info)
            verse_num = int(v_tok)
            book_info.validate_vulgate_coordinates(norm_ch, verse_num)
            return ScriptureReference(
                osis=book_info.osis,
                chapter=norm_ch,
                verse=verse_num,
                scheme="vulgate",
            )

        full_match = _CITATION_FULL_RE.match(stripped)
        if full_match:
            book_tok, prol_tok, ch_tok, v_start_tok, v_end_tok = full_match.groups()
            book_info = self.get_book(book_tok, scheme=scheme)
            raw_ch: Union[int, str] = "P" if prol_tok else str(ch_tok)
            norm_ch = _normalize_chapter(raw_ch, book_info)
            v_start = int(v_start_tok)
            v_end = int(v_end_tok) if v_end_tok else None
            return ScriptureReference(
                osis=book_info.osis,
                chapter=norm_ch,
                verse=v_start,
                verse_end=v_end,
                scheme=scheme,
            )

        single_match = _CITATION_SINGLE_CH_RE.match(stripped)
        if single_match:
            book_tok, prol_tok, v_start_tok, v_end_tok = single_match.groups()
            book_info = self.get_book(book_tok, scheme=scheme)
            if prol_tok:
                norm_ch = _normalize_chapter("P", book_info)
            elif book_info.vulgate_chapters == 1:
                norm_ch = 1
            else:
                raise ValueError(
                    f"Missing verse separator in citation {citation!r} for multi-chapter book '{book_info.osis}'."
                )
            v_start = int(v_start_tok)
            v_end = int(v_end_tok) if v_end_tok else None
            return ScriptureReference(
                osis=book_info.osis,
                chapter=norm_ch,
                verse=v_start,
                verse_end=v_end,
                scheme=scheme,
            )

        raise ValueError(f"Unrecognized Scripture citation syntax: {citation!r}")

    def resolve_reference(
        self,
        citation: str,
        from_scheme: str = "modern",
        to_scheme: str = "vulgate",
    ) -> MappedReference:
        """Parse a citation string in `from_scheme` and convert it to `to_scheme`."""
        parsed = self.parse_citation(citation, scheme=from_scheme)
        return self.convert(
            book=parsed.osis,
            chapter=parsed.chapter,
            verse=parsed.verse,
            from_scheme=parsed.scheme,
            to_scheme=to_scheme,
        )

    def to_canonical_node_id(
        self,
        citation_or_book: str,
        chapter: Optional[Union[int, str]] = None,
        verse: Optional[int] = None,
        scheme: str = "modern",
    ) -> str:
        """Resolve a citation string or (book, chapter, verse) tuple to douay-rheims:<OSIS>.<Ch>.<V>."""
        if chapter is None and verse is None:
            return self.resolve_reference(
                citation_or_book, from_scheme=scheme, to_scheme="vulgate"
            ).canonical_node_id
        if chapter is None or verse is None:
            raise ValueError("Both chapter and verse must be provided when passing book coordinates.")
        return self.convert(
            book=citation_or_book,
            chapter=chapter,
            verse=verse,
            from_scheme=scheme,
            to_scheme="vulgate",
        ).canonical_node_id

    def format_dual_label(
        self,
        osis_or_book: str,
        vulgate_chapter: Union[int, str],
        vulgate_verse: Optional[int] = None,
    ) -> str:
        """
        Format a human-readable dual label showing Vulgate and Modern names/coordinates
        whenever they differ (e.g., 'Psalm 22:1 (Modern Ps 23:1)').
        """
        book = self.get_book(osis_or_book, scheme="vulgate")
        norm_ch = _normalize_chapter(vulgate_chapter, book)
        v_title = "Psalm" if book.osis == "Ps" else book.vulgate_title
        ch_label = "Prologue" if norm_ch == "P" else str(norm_ch)

        if vulgate_verse is None:
            if book.osis == "Ps":
                entries = [
                    seg
                    for seg in self._segments_by_osis["Ps"]
                    if seg.v_chapter == norm_ch and seg.m_start > 0
                ]
                mod_chs = sorted({int(seg.m_chapter) for seg in entries})
                mod_ch_str = "/".join(str(c) for c in mod_chs)
                if mod_ch_str != str(norm_ch):
                    return f"Psalm {norm_ch} (Modern Ps {mod_ch_str})"
                return f"Psalm {norm_ch}"
            if book.vulgate_title != book.modern_title:
                return f"{v_title} {ch_label} (Modern {book.modern_title} {ch_label})"
            return f"{v_title} {ch_label}"

        mapped = self.convert(
            book=book.osis,
            chapter=norm_ch,
            verse=vulgate_verse,
            from_scheme="vulgate",
            to_scheme="modern",
        )
        v_coord = f"{v_title} {ch_label}:{vulgate_verse}"
        m_ch_label = "Prologue" if mapped.chapter == "P" else str(mapped.chapter)
        if mapped.is_superscription:
            m_coord = f"{book.modern_abbrev} {m_ch_label} Title"
        elif mapped.verse_end is not None:
            m_coord = f"{book.modern_abbrev} {m_ch_label}:{mapped.verse}-{mapped.verse_end}"
        else:
            m_coord = f"{book.modern_abbrev} {m_ch_label}:{mapped.verse}"

        differs = (
            book.vulgate_title != book.modern_title
            or mapped.chapter != norm_ch
            or mapped.verse != vulgate_verse
            or mapped.verse_end is not None
            or mapped.is_superscription
        )
        if differs:
            return f"{v_coord} (Modern {m_coord})"
        return v_coord


@lru_cache(maxsize=1)
def get_default_catalog() -> VersificationCatalog:
    """Return a cached VersificationCatalog loaded from corpus/versification/."""
    return VersificationCatalog()


def get_book(identifier: str, scheme: Optional[str] = None) -> BookInfo:
    return get_default_catalog().get_book(identifier, scheme=scheme)


def convert(
    book: str,
    chapter: Union[int, str],
    verse: int,
    from_scheme: str = "modern",
    to_scheme: str = "vulgate",
) -> MappedReference:
    return get_default_catalog().convert(
        book=book,
        chapter=chapter,
        verse=verse,
        from_scheme=from_scheme,
        to_scheme=to_scheme,
    )


def parse_citation(citation: str, scheme: str = "modern") -> ScriptureReference:
    return get_default_catalog().parse_citation(citation, scheme=scheme)


def resolve_reference(
    citation: str,
    from_scheme: str = "modern",
    to_scheme: str = "vulgate",
) -> MappedReference:
    return get_default_catalog().resolve_reference(
        citation, from_scheme=from_scheme, to_scheme=to_scheme
    )


def to_canonical_node_id(
    citation_or_book: str,
    chapter: Optional[Union[int, str]] = None,
    verse: Optional[int] = None,
    scheme: str = "modern",
) -> str:
    return get_default_catalog().to_canonical_node_id(
        citation_or_book, chapter=chapter, verse=verse, scheme=scheme
    )


def format_dual_label(
    osis_or_book: str,
    vulgate_chapter: Union[int, str],
    vulgate_verse: Optional[int] = None,
) -> str:
    return get_default_catalog().format_dual_label(
        osis_or_book, vulgate_chapter=vulgate_chapter, vulgate_verse=vulgate_verse
    )


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(
        description="Resolve and convert Catholic Scripture citations between Vulgate and Modern versification."
    )
    parser.add_argument("citation", help="Citation string (e.g., 'Ps 23:1', 'John 6:53', '1 Kings 16:1')")
    parser.add_argument(
        "--from-scheme",
        choices=sorted(VALID_SCHEMES),
        default="modern",
        help="Input versification scheme (default: modern)",
    )
    parser.add_argument(
        "--to-scheme",
        choices=sorted(VALID_SCHEMES),
        default="vulgate",
        help="Target versification scheme (default: vulgate)",
    )
    parser.add_argument(
        "--versification-dir",
        type=Path,
        default=DEFAULT_VERSIFICATION_DIR,
        help="Path to corpus/versification directory",
    )
    args = parser.parse_args()

    catalog = VersificationCatalog(args.versification_dir)
    result = catalog.resolve_reference(
        args.citation, from_scheme=args.from_scheme, to_scheme=args.to_scheme
    )
    v_ch, v_vs = (
        (result.source.chapter, result.source.verse)
        if result.source.scheme == "vulgate"
        else (result.target.chapter, result.target.verse)
    )
    output = {
        "input": {
            "osis": result.source.osis,
            "chapter": result.source.chapter,
            "verse": result.source.verse,
            "scheme": result.source.scheme,
        },
        "output": {
            "osis": result.target.osis,
            "chapter": result.target.chapter,
            "verse": result.target.verse,
            "verse_end": result.target.verse_end,
            "scheme": result.target.scheme,
            "is_superscription": result.target.is_superscription,
        },
        "canonical_node_id": result.canonical_node_id,
        "dual_label": catalog.format_dual_label(result.osis, v_ch, v_vs),
        "exact": result.exact,
    }
    print(json.dumps(output, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
