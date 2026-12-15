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
import statistics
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
        "ave",
        "maria",
        "gratia",
        "plena",
        "tecum",
        "benedicta",
        "mulieribus",
        "fructus",
        "ventris",
        "illumina",
        "oculos",
        "obdormiam",
        "morte",
        "dicat",
        "sacerdotes",
        "panes",
        "incensum",
        "erunt",
        "quoniam",
        "alleluia",
        "allel",
        "psalmus",
        "introitus",
        "graduale",
        "offertorium",
        "communio",
        "magnificat",
        "quicumque",
        "orantes",
        "petitis",
        "credite",
        "oculi",
        "omnium",
        "sperant",
        "panis",
        "angelorum",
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
    *,
    preserve_bottom_words: bool = False,
) -> List[HocrLine]:
    """
    Filter top running titles/folio numbers and bottom sheet signature marks while
    preserving body prose on pages where top body lines sit unusually high (`y0 ~ 0.049*ph`).
    When `preserve_bottom_words=True`, short trailing prose words at the bottom of a page
    (such as `"Thee."`, `"luia."`, `"world."`, `"Lord!"`, `"Amen."`) are never discarded as
    printer signature marks.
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
            if preserve_bottom_words:
                txt = line.text.strip()
                # Strip only printer sheet signature marks / numeric folios / glyph noise,
                # preserving trailing prose lines like `Thee.`, `luia.`, `world.`, `me.`, `A mm.`.
                is_prose_tail = bool(
                    re.match(r"^[.'\"]?[A-Za-z]{2,}(?:\s+[A-Za-z]{2,})*[.!?,;]$", txt)
                    and not (line.x0 > page_width * 0.65 and re.fullmatch(r"[A-Za-z]{1,2}\d*[*.,']?", txt))
                )
                if is_prose_tail:
                    kept.append(line)
                    continue
            continue
        kept.append(line)
    return kept


_AMBIGUOUS_LANG_TOKENS: frozenset[str] = frozenset({"in", "me", "a", "o", "te", "ad", "an", "si"})


def classify_language_hints(text: str, *, neutral_homographs: bool = False) -> Tuple[int, int]:
    """Return `(latin_score, english_score)` based on liturgical function words and endings."""
    tokens = re.findall(r"[A-Za-z]+", text.lower())
    lat = 0
    eng = 0
    for tok in tokens:
        if neutral_homographs and tok in _AMBIGUOUS_LANG_TOKENS:
            continue
        in_lat = tok in LATIN_FUNCTION_TOKENS
        in_eng = tok in ENGLISH_FUNCTION_TOKENS
        if in_lat:
            lat += 2
        if in_eng:
            eng += 2
        if len(tok) >= 5:
            if tok.endswith(("orum", "arum", "ibus", "amus", "emus", "atis", "mini", "ntur")):
                lat += 1
            elif tok.endswith(("eth", "est", "ness", "tion", "ment")) and tok not in {"est"}:
                eng += 1
    return lat, eng


def classify_temporal_language_hints(text: str) -> Tuple[int, int]:
    """Language scorer for Temporal Cycle rows treating Latin/English homographs (`in`, `me`) neutrally."""
    return classify_language_hints(text, neutral_homographs=True)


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
    preserve_bottom_words: bool = False,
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
        lines = strip_running_headers_and_footers(
            lines, pw, ph, preserve_bottom_words=preserve_bottom_words
        )
    if merge_fragments and lines:
        lines = _merge_same_baseline_fragments(lines)
    return pw, ph, lines


def estimate_page_gutter(
    page_width: int,
    page_height: int,
    lines: Sequence[HocrLine],
    *,
    prefer_bilingual_lines: bool = False,
) -> Tuple[float, int]:
    """
    Estimate the vertical central gutter `x` coordinate between left (Latin) and
    right (English) columns by minimizing horizontal word coverage inside `[0.42*pw, 0.58*pw]`.
    When `prefer_bilingual_lines=True`, restrict coverage to bilingual candidate
    lines/pairs so full-width English prose on mixed Temporal pages does not pull
    the gutter off-center.
    """
    mid_lo = int(page_width * 0.42)
    mid_hi = int(page_width * 0.58)
    top_y = int(page_height * 0.064)
    bot_y = int(page_height * 0.93)

    if prefer_bilingual_lines:
        cand_lo = int(page_width * 0.43)
        cand_hi = int(page_width * 0.57)
        body_lines = sorted(
            (ln for ln in lines if top_y <= ln.y0 <= bot_y),
            key=lambda ln: (ln.y0, ln.x0),
        )
        candidate_lines: List[HocrLine] = []
        candidate_mids: List[float] = []
        for idx in range(len(body_lines) - 1):
            left_ln = body_lines[idx]
            right_ln = body_lines[idx + 1]
            y_overlap = min(left_ln.y1, right_ln.y1) - max(left_ln.y0, right_ln.y0)
            min_h = min(left_ln.height, right_ln.height)
            if min_h > 0 and y_overlap >= 0.45 * min_h and left_ln.x1 < right_ln.x0:
                gap = right_ln.x0 - left_ln.x1
                mid = (left_ln.x1 + right_ln.x0) / 2.0
                if cand_lo <= mid <= cand_hi and 16 <= gap <= 250:
                    lat_l, eng_l = classify_language_hints(left_ln.text)
                    lat_r, eng_r = classify_language_hints(right_ln.text)
                    if lat_l > eng_l or eng_r > lat_r:
                        candidate_lines.extend((left_ln, right_ln))
                        candidate_mids.append(mid)
        for ln in body_lines:
            for j in range(1, len(ln.words)):
                w1, w2 = ln.words[j - 1], ln.words[j]
                gap = w2.x0 - w1.x1
                mid = (w1.x1 + w2.x0) / 2.0
                if cand_lo <= mid <= cand_hi and gap >= 26:
                    left_t = " ".join(w.text for w in ln.words[:j])
                    right_t = " ".join(w.text for w in ln.words[j:])
                    lat_l, eng_l = classify_language_hints(left_t)
                    lat_r, eng_r = classify_language_hints(right_t)
                    if (lat_l > eng_l and eng_r >= lat_r) or (
                        gap >= 48 and lat_l >= eng_l and eng_r > lat_r
                    ):
                        candidate_lines.append(ln)
                        candidate_mids.append(mid)
                        break
        if len(candidate_mids) >= 2:
            coverage = {x: 0 for x in range(mid_lo, mid_hi + 1)}
            for ln in candidate_lines:
                for word in ln.words:
                    for x in range(max(mid_lo, word.x0), min(mid_hi, word.x1) + 1):
                        coverage[x] += 1
            min_cov = min(coverage.values())
            best_xs = [x for x, count in coverage.items() if count == min_cov]
            med_mid = sorted(candidate_mids)[len(candidate_mids) // 2]
            best_x = min(best_xs, key=lambda x: abs(x - med_mid))
            plateau = [x for x in best_xs if abs(x - best_x) <= 40]
            return (min(plateau) + max(plateau)) / 2.0, min_cov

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
    *,
    mixed_prose: bool = False,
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
        if mixed_prose:
            both_english_prose = (
                lat_l == 0 and eng_l >= 1 and eng_r >= 1 and gap < 85
            )
            is_bilingual = (
                (not both_english_prose and gap >= 42)
                or (lat_l > eng_l and gap >= 18)
                or (not both_english_prose and gap >= 36)
                or (not both_english_prose and gap >= 28 and lat_l >= eng_l)
            )
        else:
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


def _coalesce_page_zones(
    zones: List[PageZone],
    gutter_x: float,
    *,
    mixed_prose: bool = False,
) -> List[PageZone]:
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
            looks_english_lead = eng_l >= 2 if not mixed_prose else (
                eng_l >= 1
                or bool(
                    re.match(
                        r"^(?:Ep|Gosp|Lect|Less|Coll|Sec|P\.?\s*Com|Over|Prayer|At\s+that|In\s+those|Brethren|Dearly|Let\s+us|Through)\b",
                        l_txt,
                        re.IGNORECASE,
                    )
                )
            )
            if lat_l == 0 and looks_english_lead and (has_prev_full or has_next_full) and eng_r >= lat_r:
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


def group_page_zones(
    col_lines: Sequence[ColumnLine],
    gutter_x: float = 728.0,
    *,
    mixed_prose: bool = False,
) -> List[PageZone]:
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
    return _coalesce_page_zones(zones, gutter_x, mixed_prose=mixed_prose)


def parse_two_column_page(
    page_html: str,
    *,
    gutter_override: Optional[float] = None,
    mixed_prose: bool = False,
) -> Tuple[int, int, float, List[PageZone]]:
    """Parse one `ocr_page` into `(page_width, page_height, gutter_x, zones)`."""
    pw, ph, lines = extract_page_lines(page_html, strip_headers=True, merge_fragments=True)
    if gutter_override is not None:
        gutter_x = gutter_override
    else:
        gutter_x, _ = estimate_page_gutter(
            pw, ph, lines, prefer_bilingual_lines=mixed_prose
        )
    col_lines = [split_line_columns(line, gutter_x, mixed_prose=mixed_prose) for line in lines]
    zones = group_page_zones(col_lines, gutter_x=gutter_x, mixed_prose=mixed_prose)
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


@dataclass
class TemporalRow:
    """One baseline-aligned geometric row extracted from a Proper of the Season hOCR leaf."""

    kind: str  # "heading" | "station" | "2col" | "left" | "right" | "full"
    y0: int
    y1: int
    x0: int
    x1: int
    page_width: int
    page_height: int
    left_text: str = ""
    right_text: str = ""
    full_text: str = ""
    margin_cue: str = ""
    gutter_x: float = 0.0


_READING_MARGIN_PREFIX_RE = re.compile(
    r"^(?:[BEKR]?[Pp][iuo]?[st][tl]+|Epist\w*|Epitt\w*|Bpist\w*|Kpist\w*|Epiet\w*|Bput\w*|Spitt\w*|Spist\w*|A>xf|"
    r"Ep|Bp|Sp|B/?\.\.V|Eiri\*?t|Kpiit\w*|KIHH|•?pur|Up|Uu|Bf|B\?»t|"
    r"G[o0a9ni][sx*»]?[pP]\w*|Gnsp\w*|Goap|Gusp|G0sp|G08p|G0xp|Gotp|Got[p}]\w*|Gu[sx]p\w*|Qo\*p\w*|Qotp\w*|Cos|0osp|0«tp\w*|Ootp\w*|Giu,?p\w*|Gap|Bospel\w*|Oospel\w*|"
    r"Gotjxt\w*|Q\*\*f\*l|Gasp|GO\*P|Go\*pft|9otp\w*|tto\*p\w*|v<wjW|Oov-?|fop|finsprl|\(toy|vw\.?l|\(rotpei|\(?kup|\(?imp|\(?h\xbb!>?|<\?\xbbT|&MP|&\*p|\xab\xab\*/>|iotp|ueip|\u2022?Go\*\??-?|\xab\xab/\*/|"
    r"Less\w*|Lect\w*|Lest\w*|Ltnon|Lesa|Luon|Lmon|Lta|Laton|Srutu|Proph\w*|Propk\w*|Prop\*|froph\w*|fnypk|Pnph\w*)$",
    re.IGNORECASE,
)
_BOOK_ONLY_MARGIN_RE = re.compile(
    r"^(?:Rom|Kom|Bom|Itom|-Bow|RM»|Kings|Kii<i|Cor|Co|Qor|Oor|o>r|Ow|#r|or|<>r|Gal|0o/|Qaiat|Eph|Phil|PkU|Col|Thess|Heb|Tim|Acts|Actt\*?|A<:t\*|"
    r"Pet|Peters|ftt|Jas|Matt|9latt|Mdt|dfatt|\^iatt|3lau|Halt|Mark|ark|Luke|Lute|John|Jofm|Joi,,i|Jni|Uohn|y«A»»|"
    r"Isa|Is|ha|Jer|J\*r|Ezek|Ezech|Dan|Exod|Ex|Ejco|Gen|0«H|Deut|Dwt|Joel|Jotl|Jon|Jonas|Jonns|Wis|Prov|Cant|Bar|Baruch)\.?$",
    re.IGNORECASE,
)
_CHAPTER_LINE1_RE = re.compile(
    r"^(?:[cer<«][.,;:\s]*|[ce]\s*\d|chap\.?|cimp\.?|v\.|\d{1,3}(?:[.,:;»-]|$)|"
    r"[ilbs»y*'\u2022]{1,3}[.,]|['*]?\d{1,2}[-~]\d{1,2}|-\*'\*|b\d\b|A\s+iw|"
    r"(?:Matt|9latt|Mark|Luke|John|Jofm|Jukn|Rom|Cor|Gal|Eph|Phil|Col|Thess|r/<c«|Heb|Tim|Acts|Pet|Peters|Jas|"
    r"Is|Isa|It|Jer|J\*r|Ex|Exod|Ez|Gen|Otn|Deut|Dwt|Dan|Joel|Jotl|Jon|Wis|Prov|Cant|Ezech|Bar|3\s*Kii|Kings)\b)",
    re.IGNORECASE,
)
_DROP_CAP_TAIL_TOKEN_RE = re.compile(
    r"^(?:[\\/_|\[\]{}()~^*\u2022.'\",`]+|[\\/_|'\^£]?[A-Za-z0-9]{1,2}[\\/_|\)\]\^]+|[\\/_|£][A-Za-z0-9]{1,2}|"
    r"7~u|vJ|vj|ll|l|j|J|V|U|D|A|O|1|11|111|IT|JT|VJ|IJ|IV|jj|Jj|jl|J_\)|J_|£\)|j\\|\\j|\]J|\.\^|y)$",
)
_DROP_CAP_BODY_OPENER_RE = re.compile(
    r"^(?:BRETHREN|RETHREN|THIKTHKEN|DRETHKEX|DEAKLY|EARLY|TvEAKLY|DEARLY|BELOVED|"
    r"THUS|mHTTS|PAUL|\"HAUL|GOD|pOD|AND|THE|eurpHE|HEAR|ISRAEL|WHEN|"
    r"AT|IN|TN|JN|JX|THAT)\b",
)
_GLUED_MARGIN_DROP_CAP_RE = re.compile(
    r"^(.{2,14}?[.,/\\]+)(p?RETHREN\w*|DRETHREN\w*|BRETHREN\w*|EARLY\w*|WHEN\b|AT\b|IN\b|J\\|\\J|j\\)$",
)
_STATION_LINE_RE = re.compile(
    r"^(?:In\s+R[o0]me\s*,?\s+)?(?:The|Tht|Thf|Tfif|Tlif|7\s*\*|Tkt|Tltt|Tit'|7\s*\*\s*\.)\s+S(?:tation|tat[iu]o[mn]|l[ae]t[iu]m|tntion|latimi|t\.?t\.?on)\b",
    re.IGNORECASE,
)


def pair_same_band_lines(lines: Sequence[HocrLine], max_dy: int = 20) -> List[List[HocrLine]]:
    """
    Group non-overlapping `HocrLine` boxes on the same visual vertical band
    (left Latin + right English columns, or split margin cues) sorted left-to-right.
    """
    ordered = sorted(lines, key=lambda ln: (ln.y0, ln.x0))
    bands: List[List[HocrLine]] = []
    for ln in ordered:
        mid_y = (ln.y0 + ln.y1) / 2.0
        placed = False
        for band in reversed(bands):
            band_y = statistics.median((item.y0 + item.y1) / 2.0 for item in band)
            if mid_y - band_y > max_dy + 12:
                break
            if abs(mid_y - band_y) <= max_dy:
                overlaps_x = any(min(item.x1, ln.x1) - max(item.x0, ln.x0) > 14 for item in band)
                if not overlaps_x:
                    band.append(ln)
                    placed = True
                    break
        if not placed:
            bands.append([ln])
    for band in bands:
        band.sort(key=lambda item: item.x0)
    return bands


def _estimate_band_gutter(
    pw: int,
    ph: int,
    bands: Sequence[Sequence[HocrLine]],
    default_gutter: float,
) -> float:
    """Find best vertical column split between Latin and English bands (supports narrower poetry gutters)."""
    lo = int(pw * 0.40)
    hi = int(pw * 0.59)
    cand_mids: List[float] = []
    for band in bands:
        words = [w for ln in band for w in ln.words]
        if len(words) < 2:
            continue
        for i in range(1, len(words)):
            gap = words[i].x0 - words[i - 1].x1
            mid = (words[i - 1].x1 + words[i].x0) / 2.0
            if lo <= mid <= hi and gap >= 24:
                lt = " ".join(w.text for w in words[:i])
                rt = " ".join(w.text for w in words[i:])
                lat_l, eng_l = classify_temporal_language_hints(lt)
                lat_r, eng_r = classify_temporal_language_hints(rt)
                if (lat_l > eng_l and eng_r >= lat_r) or (gap >= 30 and lat_l >= eng_l and eng_r > lat_r):
                    cand_mids.append(mid)
    if len(cand_mids) >= 2:
        coverage = {x: 0 for x in range(lo, hi + 1)}
        for band in bands:
            for ln in band:
                for w in ln.words:
                    for x in range(max(lo, w.x0), min(hi, w.x1) + 1):
                        coverage[x] += 1
        min_cov = min(coverage.values())
        best_xs = [x for x, c in coverage.items() if c == min_cov]
        med = statistics.median(cand_mids)
        best_x = min(best_xs, key=lambda x: abs(x - med))
        plateau = [x for x in best_xs if abs(x - best_x) <= 36]
        return (min(plateau) + max(plateau)) / 2.0
    return default_gutter


def _words_for_band(band: Sequence[HocrLine]) -> List[HocrWord]:
    return sorted((w for ln in band for w in ln.words), key=lambda w: w.x0)


def _strip_drop_cap_tail(
    words: List[HocrWord],
    cap_x0: int,
    indent_x0: int,
) -> List[HocrWord]:
    """Remove scanned bottom-leg fragments of a 2-line woodcut initial directly under `cap_x0`."""
    if len(words) < 2:
        return words
    idx = 0
    while idx < len(words) - 1:
        w = words[idx]
        nxt = words[idx + 1]
        in_cap_slot = (cap_x0 - 28) <= w.x0 <= max(indent_x0 - 10, cap_x0 + 95)
        looks_like_noise = bool(_DROP_CAP_TAIL_TOKEN_RE.match(w.text))
        followed_by_body = nxt.x0 >= cap_x0 + 40 and (
            any(c.islower() for c in nxt.text) or nxt.x0 >= w.x1 + 22
        )
        if in_cap_slot and looks_like_noise and followed_by_body:
            idx += 1
            continue
        break
    return words[idx:]


def extract_temporal_rows(page_html: str) -> List[TemporalRow]:
    """
    Extract ordered baseline-aligned `TemporalRow` items from one Proper of the Season hOCR leaf.

    Preserves parallel Latin/English columns on bilingual chants/hymns/sequences (even across
    narrower poetry gutters `[0.40*pw..0.59*pw]`), isolates 2-line left-margin Scripture cues on
    Readings/Prophecies while cleaning woodcut drop-cap ornament artifacts, and identifies
    centered headings and Roman station lines.
    """
    pw, ph, lines = extract_page_lines(
        page_html, strip_headers=True, merge_fragments=True, preserve_bottom_words=True
    )
    if not lines:
        return []
    bands = pair_same_band_lines(lines)
    default_gutter, _ = estimate_page_gutter(pw, ph, lines, prefer_bilingual_lines=True)
    gutter_x = _estimate_band_gutter(pw, ph, bands, default_gutter)

    band_words: List[List[HocrWord]] = [_words_for_band(b) for b in bands]
    margin_consumed: Dict[int, List[HocrWord]] = {}
    synthetic_margin_cue: Dict[int, str] = {}
    clean_words_by_idx: Dict[int, List[HocrWord]] = {}

    for i, words in enumerate(band_words):
        if not words or i in clean_words_by_idx:
            continue
        nxt = band_words[i + 1] if i + 1 < len(band_words) else []
        dy_nxt = (nxt[0].y0 - bands[i][0].y0) if nxt else 999

        # Handle the rare red-ink Reading opener cases where ABBYY dropped the left-margin cue + drop-cap word.
        if words[0].x0 >= int(pw * 0.35) and 0 < dy_nxt <= 75 and len(words) >= 3:
            line0_join = " ".join(w.text for w in words[:5])
            nxt_join = " ".join(w.text for w in nxt) if nxt else ""
            if line0_join.startswith("beloved, Be") and "prayer" in nxt_join.lower():
                synthetic_margin_cue[i] = "Epistle, 1 Pet. c. 4, 7-11."
                clean_words_by_idx[i] = [
                    HocrWord(x0=words[0].x0 - 120, y0=words[0].y0, x1=words[0].x0 - 10, y1=words[0].y1, text="DEARLY"),
                    *words,
                ]
                in_idx = next((idx_w for idx_w, ww in enumerate(nxt) if ww.text.lower() == "in" and ww.x0 >= 380), 0)
                if in_idx > 0:
                    clean_words_by_idx[i + 1] = list(nxt[in_idx:])
                continue
            if line0_join.startswith("the days of Pentecost") and "plished," in nxt_join:
                synthetic_margin_cue[i] = "Lesson, Acts c. 2, 1-11."
                clean_words_by_idx[i] = [
                    HocrWord(x0=words[0].x0 - 120, y0=words[0].y0, x1=words[0].x0 - 10, y1=words[0].y1, text="WHEN"),
                    *words,
                ]
                pl_idx = next((idx_w for idx_w, ww in enumerate(nxt) if "plished" in ww.text), 0)
                if pl_idx > 0:
                    clean_words_by_idx[i + 1] = list(nxt[pl_idx:])
                continue
            if line0_join.startswith("EN, ") and "tribulations" in nxt_join:
                synthetic_margin_cue[i] = "Epistle, Eph. c. 3, 13-21."
                clean_words_by_idx[i] = [
                    HocrWord(x0=words[0].x0 - 120, y0=words[0].y0, x1=words[0].x0 - 2, y1=words[0].y1, text="BRETHREN,"),
                    *words[1:],
                ]
                tr_idx = next((idx_w for idx_w, ww in enumerate(nxt) if "tribulations" in ww.text), 0)
                if tr_idx > 0:
                    clean_words_by_idx[i + 1] = list(nxt[tr_idx:])
                continue
            if line0_join.startswith("See how you") and nxt and nxt[0].x0 >= int(pw * 0.35):
                synthetic_margin_cue[i] = "Epistle, Eph. c. 5, 15-21."
                clean_words_by_idx[i] = [
                    HocrWord(x0=words[0].x0 - 150, y0=words[0].y0, x1=words[0].x0 - 10, y1=words[0].y1, text="BRETHREN,"),
                    *words,
                ]
                continue

        # Handle reversed 2-line margin cue (`4 T tlmt time,...` on Line 0, `9latt. 2S._^\_ the Bon` on Line 1).
        if (
            int(pw * 0.14) <= words[0].x0 <= int(pw * 0.25)
            and 0 < dy_nxt <= 75
            and nxt
            and nxt[0].x0 <= int(pw * 0.12)
            and len(words) >= 3
        ):
            head3 = " ".join(w.text for w in words[:4])
            if re.match(r"^(?:[4AI1l*{£]\s+T|AT)\s+t[lh][a-z]{2,3}\s+time\b", head3, re.I):
                split1 = 0
                while split1 < len(nxt) and nxt[split1].x1 < words[0].x0 + 60:
                    tok = nxt[split1].text
                    if split1 > 0 and re.match(r"^(?:the|a|an|and|in|of|to|his|jesus)$", tok, re.I):
                        break
                    split1 += 1
                if split1 >= 1:
                    margin_consumed[i] = [
                        HocrWord(x0=nxt[0].x0, y0=words[0].y0, x1=nxt[0].x1, y1=words[0].y1, text="Gosp."),
                        *nxt[:split1],
                    ]
                    if words[0].text in {"4", "I", "1", "l", "*", "{", "£"} and words[1].text == "T":
                        clean_words_by_idx[i] = [
                            HocrWord(x0=words[0].x0, y0=words[0].y0, x1=words[1].x1, y1=words[1].y1, text="AT"),
                            *words[2:],
                        ]
                    else:
                        clean_words_by_idx[i] = list(words)
                    if split1 < len(nxt):
                        clean_words_by_idx[i + 1] = list(nxt[split1:])
                    continue

        # Detect 2-line left-margin Scripture cue: Line 0 `[Epist., Rom.] [DROP_CAP + text]`,
        # Line 1 `[c. 13, 11-14.] [optional drop-cap tail] [indented text]`.
        first_t = words[0].text
        first_head = re.split(r"[,.;:]", first_t, 1)[0]
        first_clean = re.sub(r"[^A-Za-z0-9]", "", first_t)
        head_clean = re.sub(r"[^A-Za-z0-9]", "", first_head)
        second_clean = re.sub(r"[^A-Za-z0-9]", "", words[1].text) if len(words) >= 2 else ""
        _NON_READING_PREFIX_RE = re.compile(
            r"^(?:Col+[eu]|C[o0][\"']|MUct|OMt|Int[re]|lnt[.,-]|Mfait|Grad|Or[rw]|Tract|Offert|0/f|Otf|Secr|Sxrett|S[ec]cr|P\.?\s*C|r\.?\s*Com|C/iNtn|Post|\d+[.,]|I\.|[VR]\.|[a-z]{4,}$|Through\b|Others?\b)",
            re.IGNORECASE,
        )
        has_reading_label = not _NON_READING_PREFIX_RE.match(first_t) and bool(
            _READING_MARGIN_PREFIX_RE.match(first_t.rstrip(".,;:"))
            or _READING_MARGIN_PREFIX_RE.match(first_head)
            or _READING_MARGIN_PREFIX_RE.match(first_clean)
            or _READING_MARGIN_PREFIX_RE.match(head_clean)
            or _BOOK_ONLY_MARGIN_RE.match(first_clean)
            or (re.fullmatch(r"[1-4lI]|12?", first_clean) and _BOOK_ONLY_MARGIN_RE.match(second_clean))
            or (
                i + 1 < len(band_words)
                and 0 < dy_nxt <= 74
                and (
                    bool(_CHAPTER_LINE1_RE.match(nxt[0].text))
                    or (len(nxt[0].text) <= 8 and nxt[0].x0 < int(pw * 0.20) and nxt[0].x1 < int(pw * 0.25))
                )
                and bool(re.match(r"^[(\[*•&'\"0-9A-Za-z<v]{1,12}[.,:;*»!?~'\"]*$", first_t))
                and (
                    any(
                        _DROP_CAP_BODY_OPENER_RE.match(re.sub(r"[^A-Za-z]", "", w.text))
                        for w in words[1:5]
                    )
                    or bool(
                        re.search(
                            r"\b(?:[4AI1l*{£]\s+T|AT)\s+t[lh][a-z]{2,3}\s+time\b",
                            " ".join(w.text for w in words[:6]),
                            re.I,
                        )
                    )
                )
            )
        )
        # Locate start of Reading body/drop-cap on Line 0 (`cap_idx` at `x >= ~180` or glued margin+drop-cap).
        cap_idx0: Optional[int] = None
        if words[0].x0 <= int(pw * 0.22) and has_reading_label and len(words) >= 2 and 0 < dy_nxt <= 74:
            for j in range(1, min(len(words), 6)):
                wj = words[j]
                if wj.x0 > int(pw * 0.38):
                    break
                wt = wj.text
                wt_alpha = re.sub(r"[^A-Za-z]", "", wt)
                next_wt = words[j + 1].text if j + 1 < len(words) else ""
                next_alpha = re.sub(r"[^A-Za-z]", "", next_wt)
                next2_alpha = re.sub(r"[^A-Za-z]", "", words[j + 2].text) if j + 2 < len(words) else ""
                prev_alpha = re.sub(r"[^A-Za-z]", "", words[j - 1].text)
                if (
                    _DROP_CAP_BODY_OPENER_RE.match(wt_alpha)
                    or _GLUED_MARGIN_DROP_CAP_RE.match(wt)
                    or (
                        len(wt_alpha) >= 2
                        and wt_alpha.isupper()
                        and wt_alpha not in {"TN", "JN", "II", "IV"}
                        and wj.x0 >= int(pw * 0.14)
                    )
                    or (
                        len(wt_alpha) <= 1
                        and (j > 1 or bool(_READING_MARGIN_PREFIX_RE.match(first_head)) or bool(_BOOK_ONLY_MARGIN_RE.match(second_clean)))
                        and not (wt in {"1", "2", "3", "4", "i"} and _BOOK_ONLY_MARGIN_RE.match(next_alpha))
                        and wj.x0 >= int(pw * 0.15)
                        and (
                            next_wt.lower() in {"that", "those", "will"}
                            or (len(next_alpha) >= 2 and next_alpha[:2].isupper())
                            or (
                                next_alpha.upper() == "T"
                                and bool(re.match(r"^(?:th[aei]t|thit|tlmt|tliat|tlnit)$", next2_alpha, re.I))
                            )
                            or (len(next_alpha) == 1 and next_alpha.isupper() and j + 2 < len(words))
                        )
                    )
                    or (
                        re.match(r"^(?:[A-Z]|[{*£^4])$", wt)
                        and j + 1 < len(words)
                        and re.match(r"^(?:T|that|those|EARLY|RETHREN|pOD|HAUL|WILL)$", next_alpha, re.I)
                        and not (wt in {"1", "2", "3", "4"} and prev_alpha == "")
                    )
                ):
                    cap_idx0 = j
                    break

        is_margin_cand = (
            cap_idx0 is not None
            and (
                abs(nxt[0].x0 - words[0].x0) <= 68
                or nxt[0].x0 < words[cap_idx0].x0 - 15
                or (bool(_CHAPTER_LINE1_RE.match(nxt[0].text)) and nxt[0].x0 < words[cap_idx0].x0)
                or (
                    bool(
                        _READING_MARGIN_PREFIX_RE.match(head_clean)
                        or _READING_MARGIN_PREFIX_RE.match(first_t.rstrip(".,;:"))
                        or _BOOK_ONLY_MARGIN_RE.match(second_clean)
                    )
                    and nxt[0].x0 <= words[cap_idx0].x0 + 25
                )
            )
        )
        if is_margin_cand and cap_idx0 is not None:
            raw_m0_words = list(words[:cap_idx0])
            raw_b0_words = list(words[cap_idx0:])
            glued_m = _GLUED_MARGIN_DROP_CAP_RE.match(raw_b0_words[0].text)
            if glued_m:
                m_part, b_part = glued_m.group(1), glued_m.group(2)
                w0_old = raw_b0_words[0]
                cut_x = w0_old.x0 + max(10, int((w0_old.x1 - w0_old.x0) * len(m_part) / max(1, len(w0_old.text))))
                raw_m0_words.append(HocrWord(x0=w0_old.x0, y0=w0_old.y0, x1=cut_x, y1=w0_old.y1, text=m_part))
                if b_part in {"J\\", "\\J", "j\\"}:
                    raw_b0_words = raw_b0_words[1:]
                else:
                    clean_bp = b_part if b_part != "pRETHREN" and not b_part.startswith("pRETHREN") else "BRETHREN" + b_part[8:]
                    raw_b0_words[0] = HocrWord(x0=cut_x + 2, y0=w0_old.y0, x1=w0_old.x1, y1=w0_old.y1, text=clean_bp)

            # Reconstruct broken 2-token `A` + `T` drop cap (`4 T tlmt` / `I T that` -> `AT tlmt` / `AT that`).
            if (
                len(raw_b0_words) >= 3
                and raw_b0_words[0].text in {"4", "I", "1", "l", "*", "{", "£"}
                and raw_b0_words[1].text.upper() == "T"
                and re.match(r"^(?:th[aei]t|tlmt|tliat|tlnit)$", re.sub(r"[^A-Za-z]", "", raw_b0_words[2].text), re.I)
            ):
                raw_b0_words = [
                    HocrWord(
                        x0=raw_b0_words[0].x0,
                        y0=raw_b0_words[0].y0,
                        x1=raw_b0_words[1].x1,
                        y1=raw_b0_words[1].y1,
                        text="AT",
                    ),
                    *raw_b0_words[2:],
                ]

            cap_x0 = raw_b0_words[0].x0 if raw_b0_words else words[cap_idx0].x0
            # Collect Line 1 margin tokens ending strictly before `cap_x0` (or drop-cap tail).
            split1 = 0
            line1_in_margin = bool(
                nxt
                and (
                    nxt[0].x0 <= words[0].x0 + 68
                    or (nxt[0].x0 < cap_x0 - 15 and len(nxt[0].text) <= 10)
                    or (bool(_CHAPTER_LINE1_RE.match(nxt[0].text)) and nxt[0].x0 < cap_x0)
                )
                and (
                    bool(_CHAPTER_LINE1_RE.match(nxt[0].text))
                    or (
                        nxt[0].x0 < cap_x0 - 15
                        and nxt[0].x1 < cap_x0 - 5
                        and len(nxt[0].text) <= 9
                        and not re.match(r"^[a-z]{4,}$", nxt[0].text)
                    )
                )
            )
            if line1_in_margin:
                while split1 < len(nxt) and nxt[split1].x1 <= max(int(pw * 0.28), cap_x0 - 4):
                    tok = nxt[split1].text
                    if split1 > 0:
                        prev_x1 = nxt[split1 - 1].x1
                        if nxt[split1].x0 - prev_x1 >= 55:
                            break
                        if nxt[split1].x0 >= cap_x0 - 12 and _DROP_CAP_TAIL_TOKEN_RE.match(tok):
                            break
                        if _DROP_CAP_TAIL_TOKEN_RE.match(tok) and not re.match(r"^[cevi0-9][.,;:-]*$", tok, re.I):
                            break
                        if re.match(r"^[a-z]{3,}$", tok) and tok.lower() not in {"to", "chap", "and", "ark", "iw"}:
                            break
                    split1 += 1

            left_m0 = " ".join(w.text for w in raw_m0_words)
            lat_m0, _ = classify_temporal_language_hints(left_m0)
            has_margin_evidence = bool(
                split1 > 0
                or _READING_MARGIN_PREFIX_RE.match(head_clean)
                or _READING_MARGIN_PREFIX_RE.match(first_t.rstrip(".,;:"))
                or _BOOK_ONLY_MARGIN_RE.match(second_clean)
                or (
                    cap_x0 >= words[0].x0 + 80
                    and any(_DROP_CAP_BODY_OPENER_RE.match(re.sub(r"[^A-Za-z]", "", w.text)) for w in raw_b0_words[:2])
                )
            )
            if lat_m0 == 0 and has_margin_evidence and cap_x0 >= words[0].x0 + 65 and raw_b0_words:
                margin_consumed[i] = list(raw_m0_words) + list(nxt[:split1])
                clean_words_by_idx[i] = raw_b0_words
                if split1 < len(nxt):
                    indent1_x0 = nxt[split1].x0
                    for cand in nxt[split1:]:
                        if not _DROP_CAP_TAIL_TOKEN_RE.match(cand.text) or cand.x0 >= cap_x0 + 65:
                            indent1_x0 = cand.x0
                            break
                    clean_words_by_idx[i + 1] = _strip_drop_cap_tail(
                        list(nxt[split1:]), cap_x0=cap_x0, indent_x0=indent1_x0
                    )
                continue

        # Also clean 2-line woodcut initial tail on Collect / Secret / Prayer / Over the people starts
        lead_txt = " ".join(w.text for w in words[:3])
        if (
            words[0].x0 <= int(pw * 0.25)
            and i + 1 < len(band_words)
            and re.match(
                r"^(?:Col+e|Pr[ae]yer|Secret|Secr|Sfcr|P\.?\s*Com|f\.?\s*Com|Over\s+the|Let\s+us)\b",
                lead_txt,
                re.IGNORECASE,
            )
        ):
            nxt = band_words[i + 1]
            dy = bands[i + 1][0].y0 - bands[i][0].y0
            if 0 < dy <= 68 and len(words) >= 2 and nxt:
                # Drop cap usually follows the italic rubric word at x0 ~ [160..340]
                cap_cand = words[1] if len(words[0].text) >= 4 else words[min(2, len(words) - 1)]
                if nxt[0].x0 >= cap_cand.x0 - 28 and len(nxt) >= 2:
                    indent_x0 = nxt[1].x0 if _DROP_CAP_TAIL_TOKEN_RE.match(nxt[0].text) else nxt[0].x0
                    stripped = _strip_drop_cap_tail(
                        list(nxt), cap_x0=cap_cand.x0, indent_x0=indent_x0
                    )
                    if len(stripped) < len(nxt):
                        clean_words_by_idx[i + 1] = stripped

    rows: List[TemporalRow] = []
    row_words: List[List[HocrWord]] = []
    for i, band in enumerate(bands):
        words = clean_words_by_idx.get(i, band_words[i])
        if not words:
            continue
        y0 = min(ln.y0 for ln in band)
        y1 = max(ln.y1 for ln in band)
        x0 = words[0].x0
        x1 = words[-1].x1
        synth_line = HocrLine(
            x0=x0,
            y0=y0,
            x1=x1,
            y1=y1,
            page_width=pw,
            page_height=ph,
            x_size=max(ln.x_size for ln in band),
            words=words,
        )
        margin_cue = synthetic_margin_cue.get(i, "")
        if i in margin_consumed:
            margin_cue = clean_missal_text(" ".join(w.text for w in margin_consumed[i]))

        # Single-column Station line or Centered heading check (checks geometry even when offset left/right of gutter)
        if not margin_cue and (
            _STATION_LINE_RE.match(synth_line.text)
            or (abs(synth_line.mid_x - pw / 2.0) <= pw * 0.16 and synth_line.width <= pw * 0.72)
        ):
            max_gap = max(
                (words[k].x0 - words[k - 1].x1 for k in range(1, len(words))),
                default=0,
            )
            cl_test = split_line_columns(synth_line, gutter_x, mixed_prose=True)
            is_bilingual_pair = cl_test.kind == "2col" and max_gap >= 24
            if _STATION_LINE_RE.match(synth_line.text) and max_gap < 70 and not is_bilingual_pair:
                rows.append(
                    TemporalRow(
                        kind="station",
                        y0=y0,
                        y1=y1,
                        x0=x0,
                        x1=x1,
                        page_width=pw,
                        page_height=ph,
                        full_text=synth_line.text,
                        gutter_x=gutter_x,
                    )
                )
                row_words.append(words)
                continue
            if max_gap < 85 and not is_bilingual_pair:
                alpha = [c for c in synth_line.text if c.isalpha()]
                upper_ratio = (sum(1 for c in alpha if c.isupper()) / len(alpha)) if alpha else 0.0
                prev_close_full = bool(rows and rows[-1].kind == "full" and (y0 - rows[-1].y1) <= 62)
                is_named_subhead = bool(
                    re.match(
                        r"^(?:At\s+the\b|At\s+Mass|At\s+Vespers|Hymn\.?$|Sequen|Collects\.?$|Secrets\.?$|"
                        r"Post-?Comm|The\s+(?:Lord's\s+Supper|Blessing|Mandatum|Procession|Stripping|"
                        r"Passion\s+of|Seven|Fifth|Sixth|Magnificat|Holy)|Ash[- ]?Wed|Palm\s+Sunday|"
                        r"Easter\s+|Whit\s*-?\s*(?:Sunday|Monday|Tuesday)|Feast\s+of|Only\s+where|After\s+Mass\s+ends)",
                        synth_line.text,
                        re.IGNORECASE,
                    )
                )
                if upper_ratio >= 0.65 or (max_gap < 60 and upper_ratio >= 0.55) or (max_gap < 60 and is_named_subhead and not prev_close_full):
                    rows.append(
                        TemporalRow(
                            kind="heading",
                            y0=y0,
                            y1=y1,
                            x0=x0,
                            x1=x1,
                            page_width=pw,
                            page_height=ph,
                            full_text=synth_line.text,
                            gutter_x=gutter_x,
                        )
                    )
                    row_words.append(words)
                    continue

        if margin_cue:
            rows.append(
                TemporalRow(
                    kind="full",
                    y0=y0,
                    y1=y1,
                    x0=x0,
                    x1=x1,
                    page_width=pw,
                    page_height=ph,
                    full_text=synth_line.text,
                    margin_cue=margin_cue,
                    gutter_x=gutter_x,
                )
            )
            row_words.append(words)
            continue

        cl = split_line_columns(synth_line, gutter_x, mixed_prose=True)
        rows.append(
            TemporalRow(
                kind=cl.kind,
                y0=y0,
                y1=y1,
                x0=x0,
                x1=x1,
                page_width=pw,
                page_height=ph,
                left_text=cl.left_text,
                right_text=cl.right_text,
                full_text=cl.full_text or (cl.left_text or cl.right_text if cl.kind in ("left", "right") else ""),
                gutter_x=gutter_x,
            )
        )
        row_words.append(words)

    # Bridge isolated `full` rows sandwiched directly inside two `2col` rows (e.g., narrow-gap chant lines).
    for k in range(1, len(rows) - 1):
        cur = rows[k]
        if cur.kind != "full" or cur.margin_cue:
            continue
        prev_r, next_r = rows[k - 1], rows[k + 1]
        if (
            prev_r.kind in ("2col", "left", "right")
            and next_r.kind in ("2col", "left", "right")
            and cur.y0 - prev_r.y1 <= 65
            and next_r.y0 - cur.y1 <= 65
            and len(row_words[k]) >= 3
        ):
            ws = row_words[k]
            best_i = -1
            best_score = -10**9
            for j in range(1, len(ws)):
                gap = ws[j].x0 - ws[j - 1].x1
                mid = (ws[j - 1].x1 + ws[j].x0) / 2.0
                if not (pw * 0.36 <= mid <= pw * 0.64) or gap < 14:
                    continue
                lt = " ".join(w.text for w in ws[:j])
                rt = " ".join(w.text for w in ws[j:])
                lat_l, eng_l = classify_temporal_language_hints(lt)
                lat_r, eng_r = classify_temporal_language_hints(rt)
                score = gap * 4 - int(abs(mid - gutter_x)) + (lat_l - eng_l) * 14 + (eng_r - lat_r) * 14
                if score > best_score:
                    best_score = score
                    best_i = j
            if best_i > 0:
                rows[k] = TemporalRow(
                    kind="2col",
                    y0=cur.y0,
                    y1=cur.y1,
                    x0=cur.x0,
                    x1=cur.x1,
                    page_width=cur.page_width,
                    page_height=cur.page_height,
                    left_text=" ".join(w.text for w in ws[:best_i]),
                    right_text=" ".join(w.text for w in ws[best_i:]),
                    full_text="",
                    gutter_x=cur.gutter_x,
                )

    # Collapse 1-row English `2col` blips caused by wide word-spacing inside `full` prose lines.
    for k in range(1, len(rows) - 1):
        cur = rows[k]
        if cur.kind != "2col":
            continue
        prev_r, next_r = rows[k - 1], rows[k + 1]
        if (
            prev_r.kind == "full"
            and next_r.kind == "full"
            and cur.y0 - prev_r.y1 <= 65
            and next_r.y0 - cur.y1 <= 65
        ):
            lat_l, eng_l = classify_temporal_language_hints(cur.left_text)
            lat_r, eng_r = classify_temporal_language_hints(cur.right_text)
            if (
                lat_l <= 1
                and lat_r == 0
                and (prev_r.margin_cue or eng_l + eng_r >= 4)
                and not re.search(
                    r"\b(?:domine|deus|alleluia|tuam|tuum|meam|meum|suam|suum|ejus)\b",
                    cur.left_text,
                    re.IGNORECASE,
                )
            ):
                rows[k] = TemporalRow(
                    kind="full",
                    y0=cur.y0,
                    y1=cur.y1,
                    x0=cur.x0,
                    x1=cur.x1,
                    page_width=cur.page_width,
                    page_height=cur.page_height,
                    full_text=f"{cur.left_text} {cur.right_text}".strip(),
                    gutter_x=cur.gutter_x,
                )

    # Collapse any multi-row justified English prose block falsely split into `2col`
    # when its left column has strong English hints and zero adjacent bilingual chant context.
    # Also isolate single genuine English prayer/dropcap opener rows sitting inside `2col` blocks.
    idx = 0
    while idx < len(rows):
        if rows[idx].kind != "2col":
            idx += 1
            continue
        end = idx + 1
        while end < len(rows) and rows[end].kind == "2col" and rows[end].y0 - rows[end - 1].y1 <= 68:
            end += 1
        block = rows[idx:end]
        for edge_k in (end - 1, idx):
            if idx < end and edge_k < len(rows) and rows[edge_k].kind == "2col":
                cur_e = rows[edge_k]
                lat_el, eng_el = classify_temporal_language_hints(cur_e.left_text)
                lat_er, eng_er = classify_temporal_language_hints(cur_e.right_text)
                is_explicit_english_opener = bool(
                    re.match(
                        r"^(?:P\.?\s*C[ao]m|P\.?\s*Cot|Col+e|Sec[ri]|Otf|Pr[ae]y|Over\s+the|[\\/*\"£]{0,2}[A-Z]{3,}[,.;:\s]|[\\/*\"£A-Z]\s+[A-Z]{2,}|[a-z]{1,4}[\\/*\"]\s+[A-Z]{2,})",
                        cur_e.left_text.strip(),
                    )
                )
                is_english_dropcap_row = (
                    lat_el == 0
                    and lat_er == 0
                    and (eng_er >= 1 or eng_el >= 1)
                    and not re.match(r"^(?:[VR]\.|Anth\.|Ps\.|Introit|Grad|Tract|Offert|Comm)", cur_e.left_text.strip(), re.I)
                    and is_explicit_english_opener
                )
                if is_english_dropcap_row and len(block) > 1:
                    rows[edge_k] = TemporalRow(
                        kind="full",
                        y0=cur_e.y0,
                        y1=cur_e.y1,
                        x0=cur_e.x0,
                        x1=cur_e.x1,
                        page_width=cur_e.page_width,
                        page_height=cur_e.page_height,
                        full_text=f"{cur_e.left_text} {cur_e.right_text}".strip(),
                        gutter_x=cur_e.gutter_x,
                    )
                    if edge_k == end - 1:
                        end -= 1
                    else:
                        idx += 1
                    block = rows[idx:end]
        if not block:
            idx = max(idx + 1, end)
            continue
        tot_lat_l = sum(classify_temporal_language_hints(r.left_text)[0] for r in block)
        tot_eng_l = sum(classify_temporal_language_hints(r.left_text)[1] for r in block)
        tot_lat_r = sum(classify_temporal_language_hints(r.right_text)[0] for r in block)
        tot_eng_r = sum(classify_temporal_language_hints(r.right_text)[1] for r in block)
        looks_bilingual_vr = any(
            re.match(r"^(?:[VR]\.|Anth\.|Ps\.|Introit|Grad|Tract|Offert|Comm)", r.left_text.strip(), re.I)
            for r in block
        )
        adj_bilingual = (
            (idx > 0 and rows[idx - 1].kind == "2col" and rows[idx].y0 - rows[idx - 1].y1 <= 85 and classify_temporal_language_hints(rows[idx - 1].left_text)[0] >= 1)
            or (end < len(rows) and rows[end].kind == "2col" and rows[end].y0 - rows[end - 1].y1 <= 85 and classify_temporal_language_hints(rows[end].left_text)[0] >= 1)
        )
        all_caps_eng = (
            not adj_bilingual
            and tot_lat_l == 0
            and tot_lat_r == 0
            and len(block) <= 2
            and sum(1 for ch in " ".join(r.left_text + r.right_text for r in block) if ch.isupper()) >= 8
            and (tot_eng_r >= 1 or tot_eng_l >= 1)
        )
        if not looks_bilingual_vr and (
            (
                not adj_bilingual
                and tot_lat_l == 0
                and tot_lat_r == 0
                and tot_eng_l >= max(2, len(block))
                and (tot_eng_r >= 1 or len(block) >= 2)
            )
            or all_caps_eng
        ):
            for k in range(idx, end):
                cur = rows[k]
                rows[k] = TemporalRow(
                    kind="full",
                    y0=cur.y0,
                    y1=cur.y1,
                    x0=cur.x0,
                    x1=cur.x1,
                    page_width=cur.page_width,
                    page_height=cur.page_height,
                    full_text=f"{cur.left_text} {cur.right_text}".strip(),
                    gutter_x=cur.gutter_x,
                )
        idx = max(idx + 1, end)
    return rows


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
