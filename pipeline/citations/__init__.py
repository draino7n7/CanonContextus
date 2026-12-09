#!/usr/bin/env python3
"""
Catholic Scripture Citation Parser Package (`pipeline/citations/`).

Provides structured citation parsing (`parse_citation`, `parse_citations`) and
free-text prose/footnote extraction (`extract_citations`) integrated directly
with `pipeline/versification.py` (`VersificationCatalog`).
"""

from __future__ import annotations

from .aliases import BookIndex, ENGLISH_MODERN_BOUNDARY_BOOKS, normalize_book_key
from .parser import (
    CitationContext,
    CitationParseError,
    CitationParser,
    ParsedCitation,
    VALID_SCHEMES,
    extract_citations,
    get_default_parser,
    main,
    parse_citation,
    parse_citations,
    parse_roman_numeral,
    serialize_citations,
)

__all__ = [
    "BookIndex",
    "CitationContext",
    "CitationParseError",
    "CitationParser",
    "ENGLISH_MODERN_BOUNDARY_BOOKS",
    "ParsedCitation",
    "VALID_SCHEMES",
    "extract_citations",
    "get_default_parser",
    "main",
    "normalize_book_key",
    "parse_citation",
    "parse_citations",
    "parse_roman_numeral",
    "serialize_citations",
]
