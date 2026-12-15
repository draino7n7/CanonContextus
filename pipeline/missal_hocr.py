#!/usr/bin/env python3
"""
Reusable two-column Latin-and-English hOCR geometric parsing engine for the
pre-1931 Roman Missal (`romanmissaladapt00unknuoft`).

Uses strictly the Python 3.11+ standard library. Computes tight word bounding
boxes from non-whitespace glyph (`ocrx_cinfo`) coordinates so ABBYY trailing-space
padding never distorts column boundaries, isolates full-width centered headings
and rubrics from dual-column parallel Latin/English blocks, reinforces narrow
dialogue splits with liturgical Latin/English token heuristics, splits
left-margin sidenotes from indented prose/collects, de-hyphenates wrapped lines,
and verifies pre-1931 provenance headers before ingestion.
"""

from __future__ import annotations

import gzip
import html
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple


_PAGE_SPLIT_RE = re.compile(r'(?=<div class="ocr_page")')
_BBOX_RE = re.compile(r"\bbbox\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)")
_XSIZE_RE = re.compile(r"\bx_size\s+([0-9]+(?:\.[0-9]+)?)")
_LINE_RE = re.compile(
    r'<span class="ocr_line"[^>]*title="([^"]*)"[^>]*>(.*?)(?=<span class="ocr_line"|</p>|</div>)',
    re.DOTALL,
)
_WORD_SPLIT_RE = re.compile(r'<span class="ocrx_word"\s*')
_WORD_PLAIN_RE = re.compile(r'^[^>]*title="([^"]*)"[^>]*>(.*?)</span>', re.DOTALL)
_CINFO_RE = re.compile(
    r'<span class="ocrx_cinfo"\s+title="x_bboxes\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)[^"]*">([^<]*)</span>'
)
_TAG_STRIP_RE = re.compile(r"<[^>]+>")


LATIN_FUNCTION_TOKENS: frozenset[str] = frozenset(
    {
        "et",
        "in",
        "ad",
        "de",
        "ex",
        "per",
        "cum",
        "pro",
        "non",
        "est",
        "sunt",
        "qui",
        "quae",
        "quod",
        "quem",
        "quibus",
        "tu",
        "te",
        "tibi",
        "tuum",
        "tuam",
        "tua",
        "tuo",
        "tuis",
        "tuae",
        "me",
        "mihi",
        "mea",
        "meum",
        "meo",
        "nos",
        "nobis",
        "nostrum",
        "nostri",
        "nostra",
        "dominus",
        "domine",
        "domini",
        "domino",
        "deus",
        "dei",
        "deo",
        "deum",
        "christum",
        "christo",
        "christi",
        "christus",
        "christe",
        "jesu",
        "jesum",
        "iesu",
        "sancti",
        "sancto",
        "sancte",
        "sanctus",
        "sancta",
        "sanctam",
        "pater",
        "patris",
        "patri",
        "patrem",
        "filii",
        "filio",
        "filium",
        "spiritus",
        "spiritu",
        "omnes",
        "omnia",
        "omnipotens",
        "omnipotentis",
        "saecula",
        "saeculorum",
        "secula",
        "seculorum",
        "gloria",
        "vobiscum",
        "oramus",
        "oremus",
        "dignum",
        "justum",
        "iustum",
        "vere",
        "autem",
        "enim",
        "sed",
        "ut",
        "ab",
        "sub",
        "super",
        "ego",
        "vos",
        "illis",
        "illo",
        "eius",
        "ejus",
        "ipsius",
        "semper",
        "nunc",
        "quaesumus",
        "miserere",
        "peccatis",
        "peccata",
        "peccatoribus",
        "corpus",
        "sanguis",
        "sanguinem",
        "hostiam",
        "calicem",
        "altare",
        "missa",
        "regnum",
        "caelis",
        "coelis",
        "caeli",
        "coeli",
        "terra",
        "terrae",
        "angelis",
        "archangelis",
        "beatae",
        "mariae",
        "ite",
        "benedicamus",
        "requiescant",
        "pace",
        "gratias",
        "sursum",
        "corda",
        "habemus",
        "agamus",
        "kyrie",
        "eleison",
        "praesta",
        "digneris",
        "aeterne",
        "aeternam",
        "vitam",
        "salutare",
        "aequum",
        "ubique",
        "omnium",
        "quidem",
        "quoniam",
        "propter",
        "secundum",
        "verbum",
        "principio",
        "apud",
        "omnibus",
        "fiat",
        "sit",
    }
)

ENGLISH_FUNCTION_TOKENS: frozenset[str] = frozenset(
    {
        "the",
        "and",
        "of",
        "to",
        "for",
        "that",
        "with",
        "thy",
        "thee",
        "thou",
        "thine",
        "our",
        "us",
        "we",
        "you",
        "ye",
        "my",
        "me",
        "is",
        "are",
        "be",
        "was",
        "were",
        "have",
        "hath",
        "has",
        "shall",
        "may",
        "will",
        "not",
        "from",
        "by",
        "through",
        "unto",
        "upon",
        "into",
        "before",
        "after",
        "all",
        "every",
        "who",
        "whom",
        "which",
        "this",
        "these",
        "those",
        "lord",
        "god",
        "father",
        "son",
        "holy",
        "ghost",
        "spirit",
        "christ",
        "jesus",
        "almighty",
        "everlasting",
        "eternal",
        "mercy",
        "peace",
        "sins",
        "soul",
        "priest",
        "clerk",
        "people",
        "altar",
        "mass",
        "prays",
        "saying",
        "said",
        "let",
        "make",
        "grant",
        "beseech",
        "world",
        "without",
        "end",
        "ever",
        "blessed",
        "virgin",
        "mary",
        "saints",
        "angels",
        "heaven",
        "earth",
        "bread",
        "wine",
        "chalice",
        "body",
        "blood",
        "sacrifice",
        "offering",
        "go",
        "ended",
        "thanks",
        "bless",
        "rest",
        "truly",
        "meet",
        "just",
        "right",
        "salutary",
        "worthy",
        "heart",
        "lips",
        "gospel",
        "word",
        "one",
        "also",
        "your",
        "his",
        "her",
        "its",
        "name",
        "glory",
        "kingdom",
    }
)

# Common English compounds whose hyphen must survive line-wrap de-hyphenation.
PRESERVED_HYPHEN_COMPOUNDS: frozenset[str] = frozenset(
    {
        "all-cleansing",
        "all-holy",
        "all-merciful",
        "all-powerful",
        "all-pure",
        "all-seeing",
        "anti-pope",
        "arch-bishop",
        "ash-wednesday",
        "black-letter",
        "co-eternal",
        "co-operation",
        "corpus-christi",
        "double-major",
        "easter-day",
        "easter-eve",
        "easter-monday",
        "easter-tide",
        "easter-time",
        "easter-tuesday",
        "easter-week",
        "ember-day",
        "ember-days",
        "ever-blessed",
        "ever-glorious",
        "ever-living",
        "ever-virgin",
        "extra-liturgical",
        "first-born",
        "first-class",
        "first-fruits",
        "good-friday",
        "high-priest",
        "holy-week",
        "latin-english",
        "life-giver",
        "low-sunday",
        "mass-book",
        "maundy-thursday",
        "mid-lent",
        "new-born",
        "new-testament",
        "non-privileged",
        "octave-day",
        "old-testament",
        "only-begotten",
        "over-much",
        "palm-sunday",
        "passion-sunday",
        "passion-tide",
        "passion-time",
        "post-communion",
        "pre-1931",
        "rogation-day",
        "rogation-days",
        "self-same",
        "semi-double",
        "semi-doubles",
        "sun-day",
        "sunday-office",
        "thrice-holy",
        "trinity-sunday",
        "two-column",
        "two-fold",
        "week-day",
        "week-days",
        "well-beloved",
        "well-pleasing",
        "whit-monday",
        "whit-sunday",
        "whit-tuesday",
        "whitsun-eve",
        "whitsun-week",
    }
)

# Post-1930 copyright/edition markers that abort pre-1931 provenance checks.
_POST_1930_REJECTION_PATTERNS: Tuple[Tuple[re.Pattern[str], str], ...] = (
    (
        re.compile(
            r"(?:copyright|©)\s*(?:,|\s)*19(?:3[1-9]|[4-9]\d)|(?:copyright|©)\s*(?:,|\s)*20\d\d",
            re.IGNORECASE,
        ),
        "post-1930 copyright notice",
    ),
    (
        re.compile(
            r"all\s+rights\s+reserved.{0,80}(?:19(?:3[1-9]|[4-9]\d)|20\d\d)",
            re.IGNORECASE | re.DOTALL,
        ),
        "post-1930 rights reservation",
    ),
    (
        re.compile(
            r"\b(?:imprimatur|nihil\s+obstat)\b.{0,120}\b19(?:3[1-9]|[4-9]\d)\b",
            re.IGNORECASE | re.DOTALL,
        ),
        "post-1930 imprimatur date",
    ),
    (
        re.compile(
            r"\b(?:pope\s+pius\s+xii|pope\s+john\s+xxiii|pope\s+paul\s+vi|1962\s+missal|missale\s+romanum\s+1962)\b",
            re.IGNORECASE,
        ),
        "post-1930 papal or liturgical edition marker",
    ),
    (
        re.compile(
            r"\b(?:confraternity\s+of\s+christian\s+doctrine|new\s+american\s+bible|revised\s+standard\s+version|jerusalem\s+bible)\b",
            re.IGNORECASE,
        ),
        "post-1930 modern translation marker",
    ),
    (
        re.compile(
            r"(?:christian\s+classics\s+ethereal\s+library|</?ThML\b|\bccel\.org\b)",
            re.IGNORECASE,
        ),
        "restricted CCEL/ThML markup marker",
    ),
)


@dataclass(frozen=True)
class HocrWord:
    """Word token parsed from hOCR with tight non-whitespace bounding box."""

    x0: int
    y0: int
    x1: int
    y1: int
    text: str

    @property
    def mid_x(self) -> float:
        return (self.x0 + self.x1) / 2.0

    @property
    def height(self) -> int:
        return max(1, self.y1 - self.y0)


@dataclass
class HocrLine:
    """Single visual OCR line with word boxes and font height metadata."""

    x0: int
    y0: int
    x1: int
    y1: int
    page_width: int
    page_height: int
    x_size: float = 0.0
    words: List[HocrWord] = field(default_factory=list)

    @property
    def text(self) -> str:
        return " ".join(w.text for w in self.words)

    @property
    def width(self) -> int:
        return max(0, self.x1 - self.x0)

    @property
    def height(self) -> int:
        return max(1, self.y1 - self.y0)

    @property
    def mid_x(self) -> float:
        return (self.x0 + self.x1) / 2.0


@dataclass(frozen=True)
class ColumnLine:
    """Geometrically classified line on a single or two-column Missal page."""

    kind: str  # "2col", "left", "right", "full"
    y0: int
    y1: int
    x0: int
    x1: int
    x_size: float
    left_text: str
    right_text: str
    full_text: str
    words: Tuple[HocrWord, ...] = ()
    gutter_gap: int = -1


@dataclass
class PageZone:
    """Cohesive vertical zone on a page: either two-column or full-width."""

    kind: str  # "2col" or "full"
    y0: int
    y1: int
    left_lines: List[str] = field(default_factory=list)
    right_lines: List[str] = field(default_factory=list)
    full_lines: List[ColumnLine] = field(default_factory=list)


def parse_hocr_pages(chocr_path: Path) -> List[str]:
    """Load `<div class="ocr_page"...` chunks from `.chocr.html.gz` or `.html`."""
    if chocr_path.suffix.lower() == ".gz":
        with gzip.open(chocr_path, "rt", encoding="utf-8", errors="replace") as handle:
            raw_html = handle.read()
    else:
        raw_html = chocr_path.read_text(encoding="utf-8", errors="replace")
    pages = _PAGE_SPLIT_RE.split(raw_html)
    return [page for page in pages if page.startswith('<div class="ocr_page"')]


def _extract_word_from_block(block: str, line_box: Tuple[int, int, int, int]) -> Optional[HocrWord]:
    """Build an `HocrWord` using tight non-whitespace glyph `x_bboxes` when present."""
    chars: List[Tuple[int, int, int, int, str]] = []
    for match in _CINFO_RE.finditer(block):
        ch = html.unescape(match.group(5))
        if ch.strip():
            chars.append(
                (
                    int(match.group(1)),
                    int(match.group(2)),
                    int(match.group(3)),
                    int(match.group(4)),
                    ch,
                )
            )
    if chars:
        return HocrWord(
            x0=min(c[0] for c in chars),
            y0=min(c[1] for c in chars),
            x1=max(c[2] for c in chars),
            y1=max(c[3] for c in chars),
            text="".join(c[4] for c in chars),
        )

    # Synthetic/compact hOCR fixtures may omit `ocrx_cinfo` and put bbox directly on `ocrx_word`.
    plain_m = _WORD_PLAIN_RE.match(block)
    if not plain_m:
        return None
    title, inner = plain_m.group(1), plain_m.group(2)
    text = html.unescape(_TAG_STRIP_RE.sub("", inner)).strip()
    if not text:
        return None
    bbox_m = _BBOX_RE.search(title)
    if bbox_m:
        wx0, wy0, wx1, wy1 = map(int, bbox_m.groups())
    else:
        wx0, wy0, wx1, wy1 = line_box
    return HocrWord(x0=wx0, y0=wy0, x1=wx1, y1=wy1, text=text)


def extract_page_plain_text(page_html: str) -> str:
    """Extract clean reading-order plain text from one raw hOCR page."""
    _, _, lines = extract_page_lines(page_html, strip_headers=False)
    return "\n".join(line.text for line in lines if line.text)


def strip_running_headers_and_footers(
    lines: Sequence[HocrLine],
    page_width: int,
    page_height: int,
) -> List[HocrLine]:
    """
    Filter top running titles/folio numbers and bottom sheet signature marks while
    preserving body prose on pages where top body lines sit unusually high (`y0 ~ 0.049*ph`).
    """
    header_y = int(page_height * 0.062)
    top_edge_y = int(page_height * 0.044)
    footer_y = int(page_height * 0.925)
    max_sig_w = int(page_width * 0.09)
    kept: List[HocrLine] = []
    for line in lines:
        if line.y0 < header_y:
            if line.y0 < top_edge_y:
                continue
            lowercase_words = sum(
                1
                for w in line.words
                if len(re.sub(r"[^A-Za-z]", "", w.text)) >= 3
                and re.search(r"[a-z]{2}", w.text) is not None
                and w.text.lower() not in {"vii", "viii", "xii", "xiii", "xvi", "xvii"}
            )
            if lowercase_words < 2:
                continue
        if line.y0 > footer_y and line.width < max_sig_w:
            continue
        kept.append(line)
    return kept


def classify_language_hints(text: str) -> Tuple[int, int]:
    """Return `(latin_score, english_score)` based on liturgical function words and endings."""
    tokens = re.findall(r"[A-Za-z]+", text.lower())
    lat = 0
    eng = 0
    for tok in tokens:
        if tok in LATIN_FUNCTION_TOKENS:
            lat += 2
        if tok in ENGLISH_FUNCTION_TOKENS:
            eng += 2
        if len(tok) >= 5:
            if tok.endswith(("orum", "arum", "ibus", "amus", "emus", "atis", "mini", "ntur")):
                lat += 1
            elif tok.endswith(("eth", "est", "ness", "tion", "ment")) and tok not in {"est"}:
                eng += 1
    return lat, eng


def _merge_same_baseline_fragments(lines: Sequence[HocrLine]) -> List[HocrLine]:
    """Merge horizontal line fragments on the same visual baseline unless split across columns."""
    ordered = sorted(lines, key=lambda ln: (ln.y0, ln.x0))
    merged: List[HocrLine] = []
    for ln in ordered:
        if not merged:
            merged.append(ln)
            continue
        prev = merged[-1]
        y_overlap = min(prev.y1, ln.y1) - max(prev.y0, ln.y0)
        min_h = min(prev.height, ln.height)
        x_gap = ln.x0 - prev.x1
        if min_h > 0 and y_overlap >= 0.45 * min_h and -15 <= x_gap <= 24:
            lat_a, eng_a = classify_language_hints(prev.text)
            lat_b, eng_b = classify_language_hints(ln.text)
            if not (lat_a > eng_a and eng_b > lat_b):
                combined_words = sorted(prev.words + ln.words, key=lambda w: w.x0)
                merged[-1] = HocrLine(
                    x0=min(prev.x0, ln.x0),
                    y0=min(prev.y0, ln.y0),
                    x1=max(prev.x1, ln.x1),
                    y1=max(prev.y1, ln.y1),
                    page_width=prev.page_width,
                    page_height=prev.page_height,
                    x_size=max(prev.x_size, ln.x_size),
                    words=combined_words,
                )
                continue
        merged.append(ln)
    return merged


def extract_page_lines(
    page_html: str,
    *,
    strip_headers: bool = True,
    merge_fragments: bool = True,
) -> Tuple[int, int, List[HocrLine]]:
    """Parse word-level tight bounding boxes and `HocrLine`s from one `ocr_page` HTML chunk."""
    page_m = _BBOX_RE.search(page_html[:500])
    pw = int(page_m.group(3)) if page_m else 1456
    ph = int(page_m.group(4)) if page_m else 2404

    lines: List[HocrLine] = []
    for line_m in _LINE_RE.finditer(page_html):
        title, body = line_m.group(1), line_m.group(2)
        bbox_m = _BBOX_RE.search(title)
        if not bbox_m:
            continue
        lx0, ly0, lx1, ly1 = map(int, bbox_m.groups())
        xs_m = _XSIZE_RE.search(title)
        x_size = float(xs_m.group(1)) if xs_m else 0.0

        words: List[HocrWord] = []
        for wb in _WORD_SPLIT_RE.split(body)[1:]:
            word = _extract_word_from_block(wb, (lx0, ly0, lx1, ly1))
            if word is not None:
                words.append(word)
        if words:
            words.sort(key=lambda w: w.x0)
            lines.append(
                HocrLine(
                    x0=words[0].x0,
                    y0=ly0,
                    x1=words[-1].x1,
                    y1=ly1,
                    page_width=pw,
                    page_height=ph,
                    x_size=x_size,
                    words=words,
                )
            )

    if strip_headers:
        lines = strip_running_headers_and_footers(lines, pw, ph)
    if merge_fragments and lines:
        lines = _merge_same_baseline_fragments(lines)
    return pw, ph, lines


def estimate_page_gutter(
    page_width: int,
    page_height: int,
    lines: Sequence[HocrLine],
) -> Tuple[float, int]:
    """
    Estimate the vertical central gutter `x` coordinate between left (Latin) and
    right (English) columns by minimizing horizontal word coverage inside `[0.42*pw, 0.58*pw]`.
    """
    mid_lo = int(page_width * 0.42)
    mid_hi = int(page_width * 0.58)
    top_y = int(page_height * 0.064)
    bot_y = int(page_height * 0.93)
    coverage = {x: 0 for x in range(mid_lo, mid_hi + 1)}

    for ln in lines:
        if ln.y0 < top_y or ln.y0 > bot_y:
            continue
        for word in ln.words:
            start = max(mid_lo, word.x0)
            end = min(mid_hi, word.x1)
            for x in range(start, end + 1):
                coverage[x] += 1

    if not coverage:
        return page_width / 2.0, 0
    min_cov = min(coverage.values())
    best_xs = [x for x, count in coverage.items() if count == min_cov]
    return (min(best_xs) + max(best_xs)) / 2.0, min_cov


def _is_centered_heading(line: HocrLine, left_text: str, right_text: str, gap: int) -> bool:
    """Detect centered English/uppercase headings spanning across `gutter_x`."""
    if gap >= 52 or line.width > line.page_width * 0.65:
        return False
    center_err = abs(line.mid_x - (line.page_width / 2.0))
    if center_err > line.page_width * 0.14:
        return False
    lat_l, eng_l = classify_language_hints(left_text)
    lat_r, eng_r = classify_language_hints(right_text)
    if lat_l > eng_l and eng_r >= lat_r and lat_l >= 2:
        return False
    full = f"{left_text} {right_text}".strip()
    alpha = [c for c in full if c.isalpha()]
    upper_ratio = (sum(1 for c in alpha if c.isupper()) / len(alpha)) if alpha else 0.0
    if upper_ratio >= 0.55 and len(full) <= 85:
        return True
    if len(line.words) <= 5 and eng_l + eng_r >= lat_l and line.width < line.page_width * 0.45:
        return True
    return False


def _find_internal_column_split(
    words: Sequence[HocrWord],
    gutter_x: float,
    page_width: int,
) -> Optional[Tuple[int, int]]:
    """
    Find the best word split index `(split_idx, gap_px)` near `gutter_x` for
    lines where both Latin and English tokens share one `ocr_line`.
    """
    if len(words) < 2:
        return None
    cross_gutter = any(w.x0 < gutter_x - 8 and w.x1 > gutter_x + 8 for w in words)

    # First try splitting strictly at `gutter_x` when no word spans across it.
    if not cross_gutter:
        left_idx = [i for i, w in enumerate(words) if w.mid_x < gutter_x]
        if left_idx and len(left_idx) < len(words):
            split_i = left_idx[-1] + 1
            gap = words[split_i].x0 - words[split_i - 1].x1
            return split_i, gap

    # Fallback only for lines spanning across both columns (never purely left/right lines).
    if not (words[0].x0 < gutter_x - 80 and words[-1].x1 > gutter_x + 80):
        return None
    lo_x = page_width * 0.34
    hi_x = page_width * 0.72
    best_i = -1
    best_gap = -1
    for i in range(1, len(words)):
        gap = words[i].x0 - words[i - 1].x1
        gap_mid = (words[i - 1].x1 + words[i].x0) / 2.0
        if lo_x <= gap_mid <= hi_x and gap > best_gap:
            best_gap = gap
            best_i = i
    if best_i > 0 and best_gap >= 24:
        left_t = " ".join(w.text for w in words[:best_i])
        right_t = " ".join(w.text for w in words[best_i:])
        lat_l, eng_l = classify_language_hints(left_t)
        lat_r, eng_r = classify_language_hints(right_t)
        if lat_l > eng_l and eng_r > lat_r and eng_r >= 2:
            return best_i, best_gap
    return None


def split_line_columns(
    line: HocrLine,
    gutter_x: float,
) -> ColumnLine:
    """
    Classify one `HocrLine` deterministically as `"2col"`, `"left"`, `"right"`, or `"full"`
    using glyph bounding boxes relative to `gutter_x` and Latin/English function-word hints.
    """
    words = tuple(line.words)
    split_res = _find_internal_column_split(words, gutter_x, line.page_width)
    if split_res is not None:
        split_i, gap = split_res
        left_text = " ".join(w.text for w in words[:split_i])
        right_text = " ".join(w.text for w in words[split_i:])

        if _is_centered_heading(line, left_text, right_text, gap):
            return ColumnLine(
                kind="full",
                y0=line.y0,
                y1=line.y1,
                x0=line.x0,
                x1=line.x1,
                x_size=line.x_size,
                left_text="",
                right_text="",
                full_text=line.text,
                words=words,
                gutter_gap=gap,
            )

        lat_l, eng_l = classify_language_hints(left_text)
        lat_r, eng_r = classify_language_hints(right_text)
        both_english_prose = eng_l >= 2 and eng_r >= 2 and lat_l == 0
        is_bilingual = (
            gap >= 42
            or (lat_l > eng_l and gap >= 18)
            or (gap >= 36 and not both_english_prose)
            or (gap >= 28 and not both_english_prose and lat_l >= eng_l)
        )
        if is_bilingual:
            return ColumnLine(
                kind="2col",
                y0=line.y0,
                y1=line.y1,
                x0=line.x0,
                x1=line.x1,
                x_size=line.x_size,
                left_text=left_text,
                right_text=right_text,
                full_text="",
                words=words,
                gutter_gap=gap,
            )

    # Purely on one side of the gutter without crossing words
    if all(w.mid_x < gutter_x for w in words):
        return ColumnLine(
            kind="left",
            y0=line.y0,
            y1=line.y1,
            x0=line.x0,
            x1=line.x1,
            x_size=line.x_size,
            left_text=line.text,
            right_text="",
            full_text="",
            words=words,
        )
    if all(w.mid_x >= gutter_x for w in words):
        return ColumnLine(
            kind="right",
            y0=line.y0,
            y1=line.y1,
            x0=line.x0,
            x1=line.x1,
            x_size=line.x_size,
            left_text="",
            right_text=line.text,
            full_text="",
            words=words,
        )

    return ColumnLine(
        kind="full",
        y0=line.y0,
        y1=line.y1,
        x0=line.x0,
        x1=line.x1,
        x_size=line.x_size,
        left_text="",
        right_text="",
        full_text=line.text,
        words=words,
    )


def _should_absorb_single_sided_into_full(
    zones: Sequence[PageZone],
    idx: int,
    col_lines: Sequence[ColumnLine],
) -> bool:
    """
    Determine whether a `"left"` or `"right"` line is actually the short trailing
    last line of a full-width paragraph (e.g., `"Lord. Amen."`) rather than a
    two-column line.
    """
    cur = col_lines[idx]
    if cur.kind not in ("left", "right"):
        return False
    prev_full = bool(zones and zones[-1].kind == "full" and cur.y0 - zones[-1].y1 <= 90)
    if not prev_full:
        return False
    if cur.kind == "left":
        # Check if a nearby "right" line pairs with this left line in dual-column layout.
        for j in range(max(0, idx - 3), min(len(col_lines), idx + 4)):
            if j != idx and col_lines[j].kind in ("right", "2col") and abs(col_lines[j].y0 - cur.y0) <= 65:
                return False
        return True
    # cur.kind == "right": centered short rubric continuation right below full rubric
    if abs((cur.x0 + cur.x1) / 2.0 - 728.0) < 220 and cur.x0 < 560:
        return True
    return False


def _try_split_for_2col_bridge(
    cl: ColumnLine,
    gutter_x: float,
) -> Optional[Tuple[str, str]]:
    """Split an unsplit line sandwiched inside a 2-column zone at the best gap near `gutter_x`."""
    words = cl.words
    if len(words) < 2 or cl.x1 - cl.x0 < gutter_x * 0.7:
        return None
    full_t = cl.full_text
    alpha = [c for c in full_t if c.isalpha()]
    if alpha and sum(1 for c in alpha if c.isupper()) / len(alpha) >= 0.65:
        return None
    best_i = -1
    best_score = -10**9
    for i in range(1, len(words)):
        gap = words[i].x0 - words[i - 1].x1
        mid = (words[i - 1].x1 + words[i].x0) / 2.0
        dist = abs(mid - gutter_x)
        if dist > 180:
            continue
        left_t = " ".join(w.text for w in words[:i])
        right_t = " ".join(w.text for w in words[i:])
        lat_l, eng_l = classify_language_hints(left_t)
        lat_r, eng_r = classify_language_hints(right_t)
        if gap < 38 and lat_l == 0 and lat_r == 0 and (eng_l >= 2 and eng_r >= 1 or eng_r >= 2 and eng_l >= 1):
            continue
        score = gap * 4 - int(dist) + (lat_l - eng_l) * 15 + (eng_r - lat_r) * 15
        if score > best_score:
            best_score = score
            best_i = i
    if best_i <= 0:
        return None
    return (
        " ".join(w.text for w in words[:best_i]),
        " ".join(w.text for w in words[best_i:]),
    )


def _coalesce_page_zones(zones: List[PageZone], gutter_x: float) -> List[PageZone]:
    """Smooth isolated single-line misclassifications inside surrounding full or 2-column blocks."""
    # Pass 1: absorb 1-line English `"2col"` blips back into neighboring `"full"` blocks.
    pass1: List[PageZone] = []
    for i, z in enumerate(zones):
        if z.kind == "2col" and len(z.left_lines) == 1 and len(z.right_lines) == 1:
            l_txt, r_txt = z.left_lines[0], z.right_lines[0]
            lat_l, eng_l = classify_language_hints(l_txt)
            lat_r, eng_r = classify_language_hints(r_txt)
            has_prev_full = bool(pass1 and pass1[-1].kind == "full" and z.y0 - pass1[-1].y1 <= 65)
            has_next_full = bool(i + 1 < len(zones) and zones[i + 1].kind == "full" and zones[i + 1].y0 - z.y1 <= 65)
            if lat_l == 0 and eng_l >= 2 and (has_prev_full or has_next_full) and eng_r >= lat_r:
                combined = ColumnLine(
                    kind="full",
                    y0=z.y0,
                    y1=z.y1,
                    x0=0,
                    x1=0,
                    x_size=0.0,
                    left_text="",
                    right_text="",
                    full_text=f"{l_txt} {r_txt}".strip(),
                )
                if has_prev_full:
                    pass1[-1].y1 = max(pass1[-1].y1, z.y1)
                    pass1[-1].full_lines.append(combined)
                else:
                    pass1.append(PageZone(kind="full", y0=z.y0, y1=z.y1, full_lines=[combined]))
                continue
        if pass1 and z.kind == pass1[-1].kind == "full" and z.y0 - pass1[-1].y1 <= 85:
            pass1[-1].y1 = max(pass1[-1].y1, z.y1)
            pass1[-1].full_lines.extend(z.full_lines)
        else:
            pass1.append(z)

    # Pass 2: bridge 1-line `"full"` blips sandwiched inside two `"2col"` zones.
    out: List[PageZone] = []
    for i, z in enumerate(pass1):
        if (
            z.kind == "full"
            and len(z.full_lines) == 1
            and out
            and out[-1].kind == "2col"
            and i + 1 < len(pass1)
            and pass1[i + 1].kind == "2col"
            and z.y0 - out[-1].y1 <= 65
            and pass1[i + 1].y0 - z.y1 <= 65
        ):
            split_pair = _try_split_for_2col_bridge(z.full_lines[0], gutter_x)
            if split_pair is not None:
                out[-1].y1 = max(out[-1].y1, z.y1)
                if split_pair[0]:
                    out[-1].left_lines.append(split_pair[0])
                if split_pair[1]:
                    out[-1].right_lines.append(split_pair[1])
                continue
        if out and z.kind == out[-1].kind == "2col" and z.y0 - out[-1].y1 <= 85:
            out[-1].y1 = max(out[-1].y1, z.y1)
            out[-1].left_lines.extend(z.left_lines)
            out[-1].right_lines.extend(z.right_lines)
        else:
            out.append(z)
    return out


def group_page_zones(col_lines: Sequence[ColumnLine], gutter_x: float = 728.0) -> List[PageZone]:
    """Group classified lines vertically into coherent `"full"` and `"2col"` page zones."""
    zones: List[PageZone] = []
    for idx, cl in enumerate(col_lines):
        if cl.kind == "full" or _should_absorb_single_sided_into_full(zones, idx, col_lines):
            text_val = cl.full_text or cl.left_text or cl.right_text
            if zones and zones[-1].kind == "full" and cl.y0 - zones[-1].y1 <= 85:
                zones[-1].y1 = max(zones[-1].y1, cl.y1)
                zones[-1].full_lines.append(
                    ColumnLine(
                        kind="full",
                        y0=cl.y0,
                        y1=cl.y1,
                        x0=cl.x0,
                        x1=cl.x1,
                        x_size=cl.x_size,
                        left_text="",
                        right_text="",
                        full_text=text_val,
                        words=cl.words,
                        gutter_gap=cl.gutter_gap,
                    )
                )
            else:
                zones.append(
                    PageZone(
                        kind="full",
                        y0=cl.y0,
                        y1=cl.y1,
                        full_lines=[
                            ColumnLine(
                                kind="full",
                                y0=cl.y0,
                                y1=cl.y1,
                                x0=cl.x0,
                                x1=cl.x1,
                                x_size=cl.x_size,
                                left_text="",
                                right_text="",
                                full_text=text_val,
                                words=cl.words,
                                gutter_gap=cl.gutter_gap,
                            )
                        ],
                    )
                )
            continue

        # Two-column content line ("2col", "left", or "right")
        if not zones or zones[-1].kind != "2col":
            zones.append(PageZone(kind="2col", y0=cl.y0, y1=cl.y1))
        zone = zones[-1]
        zone.y1 = max(zone.y1, cl.y1)
        if cl.left_text:
            zone.left_lines.append(cl.left_text)
        if cl.right_text:
            zone.right_lines.append(cl.right_text)
    return _coalesce_page_zones(zones, gutter_x)


def parse_two_column_page(
    page_html: str,
    *,
    gutter_override: Optional[float] = None,
) -> Tuple[int, int, float, List[PageZone]]:
    """Parse one `ocr_page` into `(page_width, page_height, gutter_x, zones)`."""
    pw, ph, lines = extract_page_lines(page_html, strip_headers=True, merge_fragments=True)
    if gutter_override is not None:
        gutter_x = gutter_override
    else:
        gutter_x, _ = estimate_page_gutter(pw, ph, lines)
    col_lines = [split_line_columns(line, gutter_x) for line in lines]
    zones = group_page_zones(col_lines, gutter_x=gutter_x)
    return pw, ph, gutter_x, zones


def parse_single_column_with_marginalia(
    lines: Sequence[HocrLine],
    *,
    margin_max_x: int = 285,
    body_indent_min_x: int = 305,
) -> List[Tuple[str, str]]:
    """
    Split single-column indented items that place short numbered titles or sidenotes
    in the left margin (`x1 < margin_max_x`) alongside indented English prose (`x0 >= body_indent_min_x`).
    Returns `(margin_token, body_fragment)` tuples per line.
    """
    rows: List[Tuple[str, str]] = []
    for ln in lines:
        split_idx = -1
        for i in range(len(ln.words)):
            w = ln.words[i]
            if w.x1 < margin_max_x:
                if i + 1 < len(ln.words):
                    nxt = ln.words[i + 1]
                    if nxt.x0 >= body_indent_min_x and (nxt.x0 - w.x1) >= 24:
                        split_idx = i + 1
                elif i == len(ln.words) - 1 and w.x0 < margin_max_x - 35 and len(ln.words) <= 4:
                    split_idx = i + 1
            else:
                break
        if split_idx > 0 and split_idx <= 4:
            margin_txt = " ".join(w.text for w in ln.words[:split_idx])
            body_txt = " ".join(w.text for w in ln.words[split_idx:])
            rows.append((margin_txt, body_txt))
        else:
            rows.append(("", ln.text))
    return rows


def dehyphenate_lines(lines: Iterable[str]) -> str:
    """
    Join wrapped OCR lines into smooth prose, removing line-break hyphens while
    preserving genuine compound words (`only-begotten`, `all-holy`, `Easter-time`, etc.).
    """
    out = ""
    for raw in lines:
        part = raw.strip()
        if not part:
            continue
        if not out:
            out = part
            continue
        if out.endswith(("-\xad", "-", "¬")):
            trimmed = out.rstrip("-\xad¬")
            left_m = re.search(r"([A-Za-z]+)$", trimmed)
            right_m = re.match(r"^([A-Za-z]+)", part)
            if left_m and right_m:
                candidate = f"{left_m.group(1)}-{right_m.group(1)}".lower()
                if candidate in PRESERVED_HYPHEN_COMPOUNDS:
                    out = f"{trimmed}-{part}"
                    continue
            out = f"{trimmed}{part}"
        else:
            out = f"{out} {part}"
    return clean_missal_text(out)


_COMMON_LITURGICAL_LATIN_FIXES: Tuple[Tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\b(?:srecula|scecula|siecula|siKculorura|saculorum|seeculorum)\b", re.IGNORECASE), "saeculorum"),
    (re.compile(r"\b(?:Doinine|Domme|Douiine|Doiniiie)\b"), "Domine"),
    (re.compile(r"\b(?:Dominiun|Dominmn|Domiiiran)\b"), "Dominum"),
    (re.compile(r"\b(?:onmipotens|omiupotens|ommpotens|oinnipotenB)\b"), "omnipotens"),
    (re.compile(r"\b(?:Christtuu|Cbristuni|ChriHtiun)\b"), "Christum"),
    (re.compile(r"\b(?:Ainen|Arncn|Aineu|Amcn)\b"), "Amen"),
    (re.compile(r"\b(?:quaesiuuus|qnajsiuuus|qua'sumns|quiesunius)\b"), "quaesumus"),
    (re.compile(r"\b(?:Saneti|Saucti|Sancii)\b"), "Sancti"),
    (re.compile(r"\b(?:Sancto|Saucto)\b"), "Sancto"),
    (re.compile(r"\b(?:Spiritu|Sp1ritu|tqiiritu)\b"), "Spiritu"),
    (re.compile(r"\b(?:grutias|gratiaa)\b"), "gratias"),
)

_COMMON_LITURGICAL_ENGLISH_FIXES: Tuple[Tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\b(?:Holv|Hob\")\s+Ghost\b"), "Holy Ghost"),
    (re.compile(r"\b(?:Through|Throod|Throu&h)\s+Christ\s+(?:our|oar)\s+(?:Lord|I\s*-r<l)\b"), "Through Christ our Lord"),
    (re.compile(r"\bworld\s+with[- ]?out\s+end\b", re.IGNORECASE), "world without end"),
    (re.compile(r"\b(?:Aineu|Auieii|Am\.n|Ainen)\b"), "Amen"),
    (re.compile(r"\b(?:Alinighty|Aknighty|Aliiiight)\b"), "Almighty"),
    (re.compile(r"\bO\s+(?:Ix>rd|I\*ml|LOKD)\b"), "O Lord"),
    (re.compile(r"\b(?:Prlest|Prieat|Priett)\b"), "Priest"),
)


def apply_missal_ocr_fixes(
    text: str,
    *,
    is_latin: bool = False,
    normalize_ligatures: bool = True,
) -> str:
    """Apply safe, deterministic liturgical Latin/English OCR fixes and typography cleanup."""
    out = clean_missal_text(text)
    if normalize_ligatures:
        out = (
            out.replace("Æ", "Ae")
            .replace("Œ", "Oe")
            .replace("æ", "ae")
            .replace("œ", "oe")
        )
    patterns = _COMMON_LITURGICAL_LATIN_FIXES if is_latin else _COMMON_LITURGICAL_ENGLISH_FIXES
    for pat, repl in patterns:
        out = pat.sub(repl, out)
    return clean_missal_text(out)


def extract_calendar_half_columns(page_html: str) -> List[Dict[str, str]]:
    """
    Split a two-half-page calendar leaf into ordered `(left_day, left_feast, right_day, right_feast)`
    rows using tight word bounding boxes.
    """
    pw, _, lines = extract_page_lines(page_html, strip_headers=True, merge_fragments=False)
    day_left_end = int(pw * 0.135)
    mid_end = int(pw * 0.49)
    day_right_end = int(pw * 0.59)
    rows: List[Dict[str, str]] = []
    for ln in sorted(lines, key=lambda item: (item.y0, item.x0)):
        d1 = " ".join(w.text for w in ln.words if w.mid_x < day_left_end)
        f1 = " ".join(w.text for w in ln.words if day_left_end <= w.mid_x < mid_end)
        d2 = " ".join(w.text for w in ln.words if mid_end <= w.mid_x < day_right_end)
        f2 = " ".join(w.text for w in ln.words if w.mid_x >= day_right_end)
        if d1 or f1 or d2 or f2:
            rows.append(
                {
                    "y0": str(ln.y0),
                    "left_day": clean_missal_text(d1),
                    "left_feast": clean_missal_text(f1),
                    "right_day": clean_missal_text(d2),
                    "right_feast": clean_missal_text(f2),
                }
            )
    return rows


def clean_missal_text(text: str) -> str:
    """Normalize typography and whitespace to clean UTF-8 ASCII punctuation with zero em-dashes."""
    cleaned = text
    cleaned = cleaned.replace("\u201c", '"').replace("\u201d", '"')
    cleaned = cleaned.replace("\u2018", "'").replace("\u2019", "'")
    cleaned = cleaned.replace("\u2014", ", ").replace("\u2013", "-")
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    cleaned = re.sub(r"\s+([,;:.!?])", r"\1", cleaned)
    return cleaned


def verify_pre1931_source_header(raw_pages: Sequence[str]) -> Dict[str, str]:
    """
    Inspect front-matter pages and sampled corpus text to guarantee the scan is
    the pre-1931 Westminster edition (`romanmissaladapt00unknuoft`) approved by
    Dom F. Thomas Bergh, O.S.B. and Canon Edmund Surmont, embodying Pius X's
    1911/1913 *Divino Afflatu* reform. Aborts with `ValueError` on post-1930
    copyright notices, modern translations, or restricted CCEL/ThML markup.
    """
    if not raw_pages:
        raise ValueError("Empty hOCR page stream; cannot verify pre-1931 Roman Missal header.")

    front_slice = raw_pages[: min(8, len(raw_pages))]
    front_text = "\n".join(extract_page_plain_text(p) for p in front_slice)
    normalized_front = re.sub(r"\s+", " ", front_text)

    # Check front-matter + sampled body pages for post-1930 rejection markers.
    sample_indices = sorted(
        set(list(range(min(12, len(raw_pages)))) + list(range(0, len(raw_pages), max(1, len(raw_pages) // 25))))
    )
    for page_idx in sample_indices:
        raw_page = raw_pages[page_idx]
        plain = extract_page_plain_text(raw_page)
        for corpus_blob in (raw_page, plain):
            for pat, reason in _POST_1930_REJECTION_PATTERNS:
                if pat.search(corpus_blob):
                    raise ValueError(
                        f"Pre-1931 copyright/provenance check failed on leaf index {page_idx}: "
                        f"detected {reason}."
                    )

    has_title = bool(
        re.search(r"\b(?:Roman|Missale|M1SSALK|MISSALE)\b", normalized_front, re.IGNORECASE)
        and re.search(r"\b(?:Laity|Missal|M1SSALK|Westminster|Pius\s+X|PIU8\s+X)\b", normalized_front, re.IGNORECASE)
    )
    has_nihil = bool(
        re.search(r"\b(?:Bergh|BKHGH|BKUGH)\b", normalized_front, re.IGNORECASE)
        and re.search(r"\bO\.S\.[BR]\.?,?\b", normalized_front, re.IGNORECASE)
    )
    has_imprimatur = bool(
        re.search(r"\b(?:Surmont|SUKMONT)\b", normalized_front, re.IGNORECASE)
        and re.search(r"\b(?:Vicarius|VlCAKIUB|Generalis|tlKNKKAl\.IS|Westmonasterii)\b", normalized_front, re.IGNORECASE)
    )
    has_reform = bool(
        re.search(r"(?:October\s+28,\s*1913|Oct\.\s*23,\s*1913|Nov\.\s*1,\s*1911|Divino\s+Afflatu|1913)", normalized_front, re.IGNORECASE)
    )

    missing: List[str] = []
    if not has_title:
        missing.append("title page markers (Roman Missal / Missale Romanum / Pius X)")
    if not has_nihil:
        missing.append("Nihil Obstat (F. Thos. Bergh, O.S.B.)")
    if not has_imprimatur:
        missing.append("Imprimatur (Edm. Canonicus Surmont, Vicarius Generalis)")
    if not has_reform:
        missing.append("pre-1931 Divino Afflatu / October 28, 1913 revision header")
    if missing:
        raise ValueError(
            "Pre-1931 source header verification failed; missing: " + "; ".join(missing)
        )

    return {
        "edition": "The Roman Missal Adapted to the Use of the Laity (Westminster 1913/1920 Edition)",
        "nihil_obstat": "F. Thos. Bergh, O.S.B., Censor Deputatus",
        "imprimatur": "Edm. Canonicus Surmont, Vicarius Generalis (Westmonasterii)",
        "reform_evidence": "Pope St. Pius X Divino Afflatu reform (Decree of October 28, 1913)",
    }
