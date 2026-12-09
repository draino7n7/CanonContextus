#!/usr/bin/env python3
"""
Book alias index and scheme-aware regex matcher for Catholic Scripture citations.

Builds on top of `pipeline/versification.py` (`VersificationCatalog`) without
duplicating the 73-book canon definition, adding pre-1931 Douay-Rheims / Trent /
Baltimore traditional forms (`St. Matt.`, `III Kings`, `1 Paralip.`, `Eccli.`, etc.)
as well as modern USCCB / RSVCE / CCC forms (`1 Sm`, `Sir`, `Rv`, etc.).
"""

from __future__ import annotations

from pathlib import Path
import re
import sys
from typing import Dict, Iterable, List, Optional, Set, Tuple

try:
    from ..versification import BookInfo, VALID_SCHEMES, VersificationCatalog
except ImportError:
    _PIPELINE_DIR = str(Path(__file__).resolve().parent.parent)
    if _PIPELINE_DIR not in sys.path:
        sys.path.insert(0, _PIPELINE_DIR)
    from versification import BookInfo, VALID_SCHEMES, VersificationCatalog

# Books where English "modern" translations (RSVCE / NRSV / KJV) occasionally
# retain Vulgate/LXX chapter boundaries rather than Hebrew/NABRE boundaries
# (e.g., Mal 4:5 vs Mal 3:23, Joel 2:28 vs Joel 3:1, Gen 31:55 vs Gen 32:1).
ENGLISH_MODERN_BOUNDARY_BOOKS: Set[str] = {
    "Gen",
    "Exod",
    "Lev",
    "Num",
    "Deut",
    "1Sam",
    "1Kgs",
    "Neh",
    "Esth",
    "Job",
    "Eccl",
    "Song",
    "Isa",
    "Jer",
    "Dan",
    "Joel",
    "Hag",
    "Mal",
}

# Supplemental traditional pre-1931 Vulgate / Challoner / Trent / Baltimore aliases
# mapped to OSIS IDs. Note: 1-4 Kings and 1-2 Esdras obey the active scheme first.
SUPPLEMENTAL_VULGATE_ALIASES: Dict[str, Tuple[str, ...]] = {
    "Gen": ("Genes", "Gen."),
    "Exod": ("Exo",),
    "Lev": ("Levit",),
    "Num": ("Numb",),
    "Deut": ("Deuter", "Deuteron"),
    "Josh": ("Josue",),
    "Judg": ("Judges",),
    "1Sam": ("1 Regum", "1 King", "1 Kg"),
    "2Sam": ("2 Regum", "2 King", "2 Kg"),
    "1Kgs": ("3 Regum", "3 King", "3 Kg"),
    "2Kgs": ("4 Regum", "4 King", "4 Kg"),
    "1Chr": ("1 Paralipom", "1 Para"),
    "2Chr": ("2 Paralipom", "2 Para"),
    "Ezra": ("1 Esdra",),
    "Neh": ("2 Esdra", "Nehemias"),
    "Tob": ("Tobi", "Tobit"),
    "Ps": ("Psa", "Psal"),
    "Eccl": ("Eccles.",),
    "Song": ("Cant. of Cant.", "Cant. Cant.", "Canticle", "Canticles"),
    "Wis": ("Wisdom",),
    "Sir": ("Ecclesiasticus",),
    "Isa": ("Isaias",),
    "Jer": ("Jeremias",),
    "Lam": ("Lament", "Lamentations"),
    "Bar": ("Baruch",),
    "Ezek": ("Ezechiel",),
    "Dan": ("Daniel",),
    "Hos": ("Osee",),
    "Obad": ("Abd", "Abdias"),
    "Jonah": ("Jonas",),
    "Mic": ("Mich", "Micheas"),
    "Nah": ("Nahum",),
    "Hab": ("Habac", "Habacuc"),
    "Zeph": ("Sophon", "Sophonias"),
    "Hag": ("Aggeus",),
    "Zech": ("Zachar", "Zacharias"),
    "Mal": ("Malach", "Malachias"),
    "1Macc": ("1 Machab", "1 Machabees"),
    "2Macc": ("2 Machab", "2 Machabees"),
    "Matt": ("St. Matt", "St. Mt", "St. Matthew", "S. Matt", "S. Mt", "Saint Matthew"),
    "Mark": ("Marc", "St. Mark", "St. Mk", "S. Mark", "S. Mk", "Saint Mark"),
    "Luke": ("Luc", "St. Luke", "St. Lk", "St. Luc", "S. Luke", "S. Lk", "Saint Luke"),
    "John": ("Joan", "Joann", "St. John", "St. Jn", "St. Joan", "S. John", "S. Jn", "S. Joan", "Saint John"),
    "Acts": ("Act",),
    "1Cor": ("1 Corin",),
    "2Cor": ("2 Corin",),
    "Gal": ("Galat",),
    "Eph": ("Ephes",),
    "Phil": ("Philipp", "Philip"),
    "Col": ("Coloss",),
    "Heb": ("Hebr",),
    "Jas": ("Jac", "Jam", "St. James", "St. Jas", "S. James"),
    "1Pet": ("1 St. Pet", "1 St. Peter", "1 S. Pet", "1 P"),
    "2Pet": ("2 St. Pet", "2 St. Peter", "2 S. Pet", "2 P"),
    "1John": ("1 Joan", "1 St. John", "1 St. Jn", "1 S. John", "1 J"),
    "2John": ("2 Joan", "2 St. John", "2 St. Jn", "2 S. John", "2 J"),
    "3John": ("3 Joan", "3 St. John", "3 St. Jn", "3 S. John", "3 J"),
    "Jude": ("St. Jude", "S. Jude", "Saint Jude"),
    "Rev": ("Apocal", "Apocalypse"),
}

# Supplemental modern USCCB / RSVCE / CCC aliases
SUPPLEMENTAL_MODERN_ALIASES: Dict[str, Tuple[str, ...]] = {
    "Gen": ("Ge",),
    "Exod": ("Exo",),
    "Deut": ("De",),
    "1Sam": ("1 S",),
    "2Sam": ("2 S",),
    "1Kgs": ("1 K", "1 Kg", "1 Ki"),
    "2Kgs": ("2 K", "2 Kg", "2 Ki"),
    "Neh": ("Nehemiah",),
    "Tob": ("Tobit",),
    "Song": ("Song of Songs", "Song of Solomon", "SoS", "Sg"),
    "Sir": ("Sirach",),
    "Isa": ("Isaiah",),
    "Jer": ("Jeremiah",),
    "Ezek": ("Ezekiel",),
    "Hos": ("Hosea",),
    "Obad": ("Obadiah", "Ob"),
    "Mic": ("Micah",),
    "Hab": ("Habakkuk",),
    "Zeph": ("Zephaniah", "Zp"),
    "Hag": ("Haggai",),
    "Zech": ("Zechariah", "Zc"),
    "Mal": ("Malachi", "Ml"),
    "1Macc": ("1 Maccabees",),
    "2Macc": ("2 Maccabees",),
    "Matt": ("Matthew", "St. Matt", "St. Matthew"),
    "Mark": ("Mark", "St. Mark"),
    "Luke": ("Luke", "Lc", "St. Luke"),
    "John": ("John", "St. John"),
    "Rom": ("Ro",),
    "1Cor": ("1 Corinthians",),
    "2Cor": ("2 Corinthians",),
    "Gal": ("Galatians",),
    "Eph": ("Ephesians", "Ep"),
    "Phil": ("Philippians",),
    "Col": ("Colossians",),
    "1Thess": ("1 Thessalonians",),
    "2Thess": ("2 Thessalonians",),
    "1Tim": ("1 Timothy",),
    "2Tim": ("2 Timothy",),
    "Phlm": ("Philemon",),
    "Heb": ("Hebrews",),
    "Jas": ("James",),
    "1Pet": ("1 Peter",),
    "2Pet": ("2 Peter",),
    "1John": ("1 John",),
    "2John": ("2 John",),
    "3John": ("3 John",),
    "Jude": ("Jude",),
    "Rev": ("Revelation",),
}

# Short two-letter English-word lookalikes that require an explicit verse
# separator (or chapter keyword) when scanning free-text prose.
PROSE_RISKY_SHORT_CODES: Set[str] = {"is", "am", "ho", "ob"}

_ROMAN_PREFIX_MAP: Dict[str, str] = {
    "i": "1",
    "ii": "2",
    "iii": "3",
    "iv": "4",
    "1st": "1",
    "2nd": "2",
    "3rd": "3",
    "4th": "4",
    "first": "1",
    "second": "2",
    "third": "3",
    "fourth": "4",
}

_NUMBERED_PREFIX_FORMS: Dict[str, str] = {
    "1": r"(?:1\.?\s*|I(?:\.\s*|\s+)|1st\s+|First\s+)",
    "2": r"(?:2\.?\s*|II(?:\.\s*|\s+)|2nd\s+|Second\s+)",
    "3": r"(?:3\.?\s*|III(?:\.\s*|\s+)|3rd\s+|Third\s+)",
    "4": r"(?:4\.?\s*|IV(?:\.\s*|\s+)|4th\s+|Fourth\s+)",
}

_NUMBERED_PREFIX_FORMS_ICASE: Dict[str, str] = {
    "1": r"(?:1\.?\s*|[Ii](?:\.\s*|\s+)|1st\s+|first\s+)",
    "2": r"(?:2\.?\s*|(?:II|ii)(?:\.\s*|\s+)|2nd\s+|second\s+)",
    "3": r"(?:3\.?\s*|(?:III|iii)(?:\.\s*|\s+)|3rd\s+|third\s+)",
    "4": r"(?:4\.?\s*|(?:IV|iv)(?:\.\s*|\s+)|4th\s+|fourth\s+)",
}


def normalize_book_key(raw: str) -> str:
    """Normalize a book title or abbreviation into a scheme-lookup key."""
    text = raw.strip().replace(".", " ")
    text = re.sub(r"\s+", " ", text).strip().lower()
    if text.startswith("the "):
        text = text[4:].strip()
    parts = text.split(" ", 1)
    if len(parts) == 2 and parts[0] in _ROMAN_PREFIX_MAP:
        text = f"{_ROMAN_PREFIX_MAP[parts[0]]} {parts[1]}"
    # Compact forms like "1cor", "1sam", "1kgs" -> "1 cor", "1 sam", "1 kgs"
    m = re.match(r"^([1-4])([a-z]+)$", text)
    if m:
        text = f"{m.group(1)} {m.group(2)}"
    return text


def _stem_to_regex(stem: str, case_sensitive_prose: bool) -> str:
    """Convert a book stem string (e.g. 'St. Matt', '1 Cor') into a regex pattern."""
    clean = stem.strip().rstrip(".")
    # Separate optional leading 1..4 prefix
    prefix_pat = ""
    rest = clean
    m = re.match(r"^([1-4])\s+(.+)$", clean)
    if m:
        num, rest = m.group(1), m.group(2)
        prefix_map = _NUMBERED_PREFIX_FORMS if case_sensitive_prose else _NUMBERED_PREFIX_FORMS_ICASE
        prefix_pat = prefix_map[num]
    else:
        # Handle OSIS compact numbered identifiers like "1Sam", "1Cor", "2Macc"
        m2 = re.match(r"^([1-4])([A-Za-z].+)$", clean)
        if m2:
            num, rest = m2.group(1), m2.group(2)
            prefix_map = _NUMBERED_PREFIX_FORMS if case_sensitive_prose else _NUMBERED_PREFIX_FORMS_ICASE
            prefix_pat = prefix_map[num]

    # Build stem regex token by token
    tokens = rest.split()
    parts: List[str] = []
    honorific_prefix = ""
    start_idx = 0
    if tokens and tokens[0].rstrip(".").lower() in {"st", "s", "saint"}:
        first_bare = tokens[0].rstrip(".").lower()
        if first_bare == "st":
            honorific_prefix = r"(?:St(?:\.\s*|\s+))" if case_sensitive_prose else r"(?:st(?:\.\s*|\s+))"
        elif first_bare == "s":
            honorific_prefix = r"(?:S\.\s*)" if case_sensitive_prose else r"(?:s\.\s*)"
        else:
            honorific_prefix = r"(?:Saint\s+)" if case_sensitive_prose else r"(?:saint\s+)"
        start_idx = 1

    for tok in tokens[start_idx:]:
        has_dot = tok.endswith(".")
        bare = tok.rstrip(".")

        # Lowercase connectors inside multi-word book titles
        if bare.lower() in {"of", "the"}:
            parts.append(re.escape(bare))
            continue

        # Require uppercase initial in prose mode to avoid false positives on nouns
        if case_sensitive_prose and bare[0].isalpha():
            first = bare[0].upper()
            tail = re.escape(bare[1:])
            # Allow all-caps acronyms in prose (e.g., GEN, PS, JN) when single token
            if len(tokens) == 1 and not prefix_pat and len(bare) <= 5:
                word_pat = f"(?:{re.escape(first)}{tail}|{re.escape(bare.upper())})"
            else:
                word_pat = f"{re.escape(first)}{tail}"
        else:
            word_pat = re.escape(bare)

        if has_dot:
            word_pat += r"\.?"
        parts.append(word_pat)

    stem_pat = r"\s+".join(parts)
    # Allow optional trailing period on the book token
    return f"{prefix_pat}{honorific_prefix}{stem_pat}\\.?"


class BookIndex:
    """Scheme-aware book resolver and regex matcher backed by VersificationCatalog."""

    def __init__(self, catalog: VersificationCatalog) -> None:
        self.catalog = catalog
        self._vulgate_map: Dict[str, BookInfo] = {}
        self._modern_map: Dict[str, BookInfo] = {}
        self._alias_map: Dict[str, BookInfo] = {}
        self._prose_forms: Dict[str, Set[str]] = {"vulgate": set(), "modern": set()}
        self._all_forms: Set[str] = set()

        self._build_maps()
        self._structured_regex = self._compile_regex(self._all_forms, case_sensitive_prose=False)
        self._prose_regex_by_scheme: Dict[str, re.Pattern[str]] = {
            "vulgate": self._compile_regex(self._prose_forms["vulgate"], case_sensitive_prose=True),
            "modern": self._compile_regex(self._prose_forms["modern"], case_sensitive_prose=True),
        }

    def _register_form(
        self,
        raw_form: str,
        book: BookInfo,
        target_map: Dict[str, BookInfo],
        prose_schemes: Iterable[str],
    ) -> None:
        clean = raw_form.strip()
        if not clean:
            return
        norm = normalize_book_key(clean)
        target_map.setdefault(norm, book)
        self._all_forms.add(clean)
        for sch in prose_schemes:
            self._prose_forms[sch].add(clean)

    def _build_maps(self) -> None:
        for book in self.catalog.all_books():
            # Canonical OSIS & USFM are always available in both schemes
            self._register_form(book.osis, book, self._alias_map, ("vulgate", "modern"))
            self._register_form(book.usfm, book, self._alias_map, ("vulgate", "modern"))

            # Vulgate titles and abbreviations
            for v_form in (book.vulgate_title, book.vulgate_abbrev, *book.vulgate_abbreviations):
                self._register_form(v_form, book, self._vulgate_map, ("vulgate", "modern"))

            # Modern titles and abbreviations
            for m_form in (book.modern_title, book.modern_abbrev, *book.modern_abbreviations):
                # Keep 2-letter modern-only codes like "Is" out of vulgate prose extraction
                schemes: Tuple[str, ...] = (
                    ("modern",)
                    if normalize_book_key(m_form) in {"is", "ho", "ob"}
                    else ("vulgate", "modern")
                )
                self._register_form(m_form, book, self._modern_map, schemes)

            # Supplemental Vulgate forms
            for s_form in SUPPLEMENTAL_VULGATE_ALIASES.get(book.osis, ()):
                self._register_form(s_form, book, self._vulgate_map, ("vulgate", "modern"))

            # Supplemental Modern forms
            for s_form in SUPPLEMENTAL_MODERN_ALIASES.get(book.osis, ()):
                schemes = (
                    ("modern",)
                    if normalize_book_key(s_form) in {"is", "ho", "ob"}
                    else ("vulgate", "modern")
                )
                self._register_form(s_form, book, self._modern_map, schemes)

            # Catalog general aliases (skip overly long descriptive phrases in prose regex if needed,
            # though keeping them is harmless and helpful)
            for a_form in book.aliases:
                clean = a_form.strip()
                if not clean:
                    continue
                # Avoid parenthetical notes inside catalog alias labels like "(Douay-Rheims)"
                if "(" in clean:
                    clean = clean.split("(", 1)[0].strip()
                if clean:
                    self._register_form(clean, book, self._alias_map, ("vulgate", "modern"))

    @staticmethod
    def _compile_regex(forms: Set[str], case_sensitive_prose: bool) -> re.Pattern[str]:
        # Deduplicate normalized variants, keeping longest concrete patterns first
        seen_patterns: Set[str] = set()
        ordered: List[Tuple[int, str, str]] = []
        for form in forms:
            clean = form.strip().rstrip(".")
            if not clean:
                continue
            pat = _stem_to_regex(form, case_sensitive_prose=case_sensitive_prose)
            if pat in seen_patterns:
                continue
            seen_patterns.add(pat)
            # Prioritize numbered forms and longer forms first
            has_num = 1 if re.match(r"^[1-4](?:\s|[A-Za-z])", clean) else 0
            ordered.append((len(clean) + has_num * 5, clean.lower(), pat))

        ordered.sort(key=lambda item: (-item[0], item[1]))
        alternation = "|".join(item[2] for item in ordered)
        flags = 0 if case_sensitive_prose else re.IGNORECASE
        # Word boundary guards: not preceded by letter/digit, not followed by letter
        return re.compile(rf"(?<![A-Za-z0-9])(?:{alternation})(?![A-Za-z])", flags)

    def resolve(self, identifier: str, scheme: str = "modern") -> BookInfo:
        """Resolve a book string to BookInfo following the requested scheme priority."""
        if scheme not in VALID_SCHEMES:
            raise ValueError(f"Invalid scheme {scheme!r}; expected one of {sorted(VALID_SCHEMES)}.")
        raw = identifier.strip()
        if not raw:
            raise KeyError("Book identifier cannot be empty.")

        norm = normalize_book_key(raw)
        if scheme == "vulgate":
            order = (self._vulgate_map, self._modern_map, self._alias_map)
        else:
            order = (self._modern_map, self._vulgate_map, self._alias_map)
        for mapping in order:
            if norm in mapping:
                return mapping[norm]

        # Fall back directly to VersificationCatalog (e.g., OT-01_Genesis codes)
        return self.catalog.get_book(raw, scheme=scheme)

    def match_at(
        self, text: str, pos: int, scheme: str, prose: bool = False
    ) -> Optional[Tuple[BookInfo, int, str]]:
        """Attempt to match a book name starting strictly at `pos`."""
        regex = self._prose_regex_by_scheme[scheme] if prose else self._structured_regex
        m = regex.match(text, pos)
        if not m:
            return None
        matched_text = m.group(0)
        try:
            book = self.resolve(matched_text, scheme=scheme)
        except KeyError:
            return None
        return book, m.end(), matched_text

    def search_next(
        self, text: str, pos: int, scheme: str, prose: bool = True
    ) -> Optional[Tuple[BookInfo, int, int, str]]:
        """Find the next book match at or after `pos`."""
        regex = self._prose_regex_by_scheme[scheme] if prose else self._structured_regex
        m = regex.search(text, pos)
        if not m:
            return None
        matched_text = m.group(0)
        try:
            book = self.resolve(matched_text, scheme=scheme)
        except KeyError:
            return None
        return book, m.start(), m.end(), matched_text
