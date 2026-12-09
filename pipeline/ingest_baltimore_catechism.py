#!/usr/bin/env python3
"""
Deterministic Zero-Dependency 1885 Baltimore Catechism No. 3 & Kinkead Study Encoder.

Ingests strictly unrestricted pre-1931 public-domain texts:
  1. Project Gutenberg eBook #14553 (A Catechism of Christian Doctrine, No. 3,
     prepared by the Third Plenary Council of Baltimore, 1885, supplemented by
     Rev. Thomas L. Kinkead; Benziger Brothers, Imprimaturs 1885, 1901, 1921):
     https://www.gutenberg.org/ebooks/14553
     https://www.gutenberg.org/cache/epub/14553/pg14553.txt
  2. Project Gutenberg eBook #14554 (An Explanation of the Baltimore Catechism
     of Christian Doctrine by Rev. Thomas L. Kinkead; Benziger Brothers, 1891):
     https://www.gutenberg.org/ebooks/14554
     https://www.gutenberg.org/cache/epub/14554/pg14554.txt
  3. Cross-verified against the pre-1931 Benziger Brothers scans on Internet Archive
     to restore authentic pre-1931 Eucharistic fast and Lenten discipline text
     where the PG reprint introduced post-1930 discipline updates:
     https://archive.org/details/baltimore-catechism-no.-3-kinkead-1921
     https://archive.org/details/explanationofbal00kinkiala

Produces:
  - corpus/works/baltimore-catechism/manifest.json
  - corpus/works/baltimore-catechism/00_Prayers.json
  - corpus/works/baltimore-catechism/01_On-the-End-of-Man.json .. 37_*.json (37 lessons)
  - Updates corpus/catalog.json

All scripts use only the Python 3.11+ standard library and are dedicated to the
public domain under The Unlicense.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
import json
from pathlib import Path
import re
import sys
from typing import Any, Dict, List, Optional, Sequence, Tuple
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

WORK_SLUG = "baltimore-catechism"
WORK_TITLE = "Baltimore Catechism No. 3 (1885)"
TEXT_STATUS = "public_domain"
SCHEMA_VERSION = "1.0.0"

PG14553_DETAILS_URL = "https://www.gutenberg.org/ebooks/14553"
PG14553_TXT_URL = "https://www.gutenberg.org/cache/epub/14553/pg14553.txt"
PG14554_DETAILS_URL = "https://www.gutenberg.org/ebooks/14554"
PG14554_TXT_URL = "https://www.gutenberg.org/cache/epub/14554/pg14554.txt"
IA_BC3_1921_URL = "https://archive.org/details/baltimore-catechism-no.-3-kinkead-1921"
IA_EXPL_1891_URL = "https://archive.org/details/explanationofbal00kinkiala"

USER_AGENT = "CanonContextus-Ingest/1.0 (+https://canoncontextus.org)"

PRELIMINARY_PRAYER_HEADINGS: Tuple[Tuple[str, str], ...] = (
    ("The Lord's Prayer.", "The Lord's Prayer"),
    ("The Angelical Salutation.", "The Angelical Salutation"),
    ("The Apostles' Creed.", "The Apostles' Creed"),
    ("The Confiteor.", "The Confiteor"),
    ("An Act of Faith.", "An Act of Faith"),
    ("An Act of Hope.", "An Act of Hope"),
    ("An Act of Love.", "An Act of Love"),
    ("An Act of Contrition.", "An Act of Contrition"),
    ("The Blessing before Meals.", "The Blessing before Meals"),
    ("Grace after Meals.", "Grace after Meals"),
    (
        "The Manner in which a Lay Person is to Baptize in Case of Necessity:",
        "The Manner in Which a Lay Person Is to Baptize in Case of Necessity",
    ),
)

PRAYER_EXPLANATION_HEADINGS: Dict[str, int] = {
    "THE LORD'S PRAYER": 1,
    "THE ANGELICAL SALUTATION": 2,
    "THE APOSTLES' CREED": 3,
    "THE CONFITEOR": 4,
    "AN ACT OF FAITH": 5,
    "AN ACT OF HOPE": 6,
    "AN ACT OF LOVE": 7,
    "AN ACT OF CONTRITION": 8,
    "THE BLESSING BEFORE MEALS": 9,
    "GRACE AFTER MEALS": 10,
    "THE MANNER IN WHICH A LAY PERSON IS TO BAPTIZE IN CASE OF NECESSITY": 11,
}

PRAYER_QA_SECTION_HEADINGS: Dict[str, str] = {
    "THE LORD'S PRAYER.": "The Lord's Prayer",
    "THE ANGELICAL SALUTATION.": "The Angelical Salutation",
    "THE APOSTLES' CREED.": "The Apostles' Creed",
    "THE CONFITEOR.": "The Confiteor",
    "AN ACT OF FAITH.": "An Act of Faith",
    "AN ACT OF HOPE.": "An Act of Hope",
    "AN ACT OF LOVE.": "An Act of Love",
    "AN ACT OF CONTRITION.": "An Act of Contrition",
    "THE BLESSING BEFORE MEALS.": "The Blessing before Meals",
    "GRACE AFTER MEALS.": "Grace after Meals",
    "THE MANNER IN WHICH A LAY PERSON IS TO BAPTIZE IN CASE OF NECESSITY.": (
        "The Manner in Which a Lay Person Is to Baptize in Case of Necessity"
    ),
    "CATECHISM.": "Catechism",
}

LESSON_ORDINALS: Tuple[str, ...] = (
    "FIRST",
    "SECOND",
    "THIRD",
    "FOURTH",
    "FIFTH",
    "SIXTH",
    "SEVENTH",
    "EIGHTH",
    "NINTH",
    "TENTH",
    "ELEVENTH",
    "TWELFTH",
    "THIRTEENTH",
    "FOURTEENTH",
    "FIFTEENTH",
    "SIXTEENTH",
    "SEVENTEENTH",
    "EIGHTEENTH",
    "NINETEENTH",
    "TWENTIETH",
    "TWENTY-FIRST",
    "TWENTY-SECOND",
    "TWENTY-THIRD",
    "TWENTY-FOURTH",
    "TWENTY-FIFTH",
    "TWENTY-SIXTH",
    "TWENTY-SEVENTH",
    "TWENTY-EIGHTH",
    "TWENTY-NINTH",
    "THIRTIETH",
    "THIRTY-FIRST",
    "THIRTY-SECOND",
    "THIRTY-THIRD",
    "THIRTY-FOURTH",
    "THIRTY-FIFTH",
    "THIRTY-SIXTH",
    "THIRTY-SEVENTH",
)
ORDINAL_TO_LESSON: Dict[str, int] = {
    name: idx for idx, name in enumerate(LESSON_ORDINALS, start=1)
}

MINOR_TITLE_WORDS = frozenset({"a", "an", "and", "at", "for", "from", "in", "of", "on", "or", "the", "to", "upon", "was", "which"})

# Verified pre-1931 answers from the Benziger Brothers 1921 edition (Internet Archive:
# baltimore-catechism-no.-3-kinkead-1921, pp. 192-194 and 299-300) restoring the
# eight discipline questions altered in the post-1930 reprint underlying PG #14553.
PRE1931_QA_ANSWER_OVERRIDES: Dict[int, str] = {
    901: (
        "To make a good Communion it is necessary to be in the state of sanctifying "
        "grace and to be fasting from midnight."
    ),
    905: (
        "The fast necessary for Holy Communion is the abstaining from midnight from "
        "everything which is taken as food or drink."
    ),
    906: (
        "Medicine taken by necessity or food taken by accident, or anything that "
        "enters our body and is there changed, breaks the fast for Holy Communion, "
        "even if only a crumb or drop be taken."
    ),
    907: "Anyone in danger of death is allowed to receive Communion when not fasting.",
    1338: (
        "It is permitted on fast days, besides the one full meal, to take two ounces "
        "of food in the morning and eight ounces in the evening, provided we take only "
        "the kind of food allowed at such times."
    ),
    1339: (
        "All persons who have completed their twenty-first year and have not yet begun "
        "their sixtieth, and whose age, health and occupation will permit them to fast."
    ),
    1341: (
        "One who doubts whether or not he is obliged to fast should consult his "
        "confessor in the Sacrament of Penance and follow the advice he gives."
    ),
    1344: (
        "By days of abstinence I mean days on which we are forbidden to eat flesh-meat, "
        "but are allowed the usual number of meals. All the Fridays of the year are "
        "days of abstinence except when a Holyday of obligation falls on a Friday "
        "outside of Lent."
    ),
}

# Verified 1891 Benziger Brothers explanations (Internet Archive:
# explanationofbal00kinkiala, pp. 233 and 338-339) restoring the two Council
# explanation notes altered in the post-1930 reprint underlying PG #14554.
PRE1931_COUNCIL_NOTES_OVERRIDES: Dict[int, List[str]] = {
    254: [
        '"Midnight"--that is, twelve o\'clock at night; but you should not take '
        "anything, especially solid food, for a little while before twelve, so as to "
        "be sure of the time, and also not to have little particles of food in your "
        "mouth after twelve. If you find some little pieces of food in your mouth in "
        "the morning, when you are going to holy Communion, spit them out, and your "
        "fast will not be broken. One drop of anything taken even in necessity or by "
        "mistake after twelve will prevent you from going to holy Communion. What, "
        "then, are you to do if, without thinking, you break your fast? Do not go to "
        "Communion that morning, but fast from twelve the next night, and go the "
        "following morning. But never, never, on any account, go to holy Communion "
        "when you have broken your fast. Never let fear or shame or anything else make "
        "you do such a thing. It is no shame to break your fast by mistake; but it is "
        "a great sin to knowingly go to Communion after breaking your fast."
    ],
    393: [
        '"One full meal," with a collation, or very light meal (eight ounces), in '
        "the evening. Tea, coffee, water, or liquids taken at this collation are not "
        "included in the eight ounces. We are also allowed, in the morning, a small "
        "piece of bread (weighing not more than two ounces) and a cup of tea, coffee, "
        "or chocolate. They, therefore, who follow the above regulations obey the "
        "precept of fasting. If it is more convenient to take the full meal in the "
        "evening and the collation at noon, the order may be inverted; but flesh-meat "
        "should not be eaten by those who are obliged to fast before twelve o'clock as "
        "a general rule, even on days on which by dispensation it is allowed at the "
        'principal meal. I say "those who are obliged to fast," because they who are '
        "excused can, where the dispensation is granted, use flesh-meat more than once "
        "a day and at any hour, on days when it is allowed to all at the principal "
        "meal. Fish and flesh must not be used at the same meal on fast-days, nor even "
        "on the Sundays of Lent. Those who, for sufficient reasons, are excused from "
        "the obligation of fasting, are not on that account freed from the law of "
        "abstinence, for all who have come to the use of reason are bound to abstain "
        "from flesh-meat on days when it is forbidden. In general, the following "
        "persons are excused from fasting: (1) those who are not yet twenty-one or "
        "over sixty years of age; (2) those whose infirmity, condition, or occupation "
        "renders it impossible or dangerous for them to fast. If you think you should "
        "be excused from fasting or abstaining, state your reasons to your confessor "
        "and ask his advice. Any day on which the Church forbids the use of "
        "flesh-meat becomes the same as Friday. On a fast-day, therefore, you have "
        "to look both to the quantity and the kind of food, while on a day of "
        "abstinence, as Friday, you have to look only to the kind, and may take as "
        "much as you please of anything but flesh-meat. Every fast-day is a day of "
        "abstinence, but every day of abstinence is not a fast-day."
    ],
}

_TRANSCRIBER_NOTE_RE = re.compile(r"\{T\.N\.:[^}]*\}")
_POST1930_BRACKET_NOTE_RE = re.compile(r"\s*\[In 1966[^\]]*\]")
_HTML_TAG_RE = re.compile(r"<[A-Za-z/][^>]*>")
_Q_HEADER_RE = re.compile(r"^Q\.\s*(\d+)\.?\s*(?:\{(\d+)\}\s*)?(.*)$")
_LESSON_HDR_RE = re.compile(r"^LESSON\s+([A-Z-]+)\.$")


@dataclass
class ParsedPrayer:
    """One of the 11 preliminary prayers / lay baptism instructions."""

    number: int
    title: str
    text: str
    notes: List[str] = field(default_factory=list)


@dataclass
class ParsedQuestion:
    """Single Baltimore Catechism No. 3 Q&A entry."""

    lesson: int
    number: int
    question: str
    text: str
    section_title: Optional[str] = None
    council_question: Optional[int] = None
    notes: List[str] = field(default_factory=list)


@dataclass
class ParsedLesson:
    """Logical section (0 for Prayers/Intro, 1..37 for Lessons 1..37)."""

    lesson: int
    title: str
    prayers: List[ParsedPrayer] = field(default_factory=list)
    intro_paragraphs: List[str] = field(default_factory=list)
    questions: List[ParsedQuestion] = field(default_factory=list)


@dataclass
class KinkeadExplanationData:
    """Structured 1891 Kinkead study explanations extracted from PG #14554."""

    prayer_notes: Dict[int, List[str]] = field(default_factory=dict)
    lesson_intros: Dict[int, List[str]] = field(default_factory=dict)
    council_notes: Dict[int, List[str]] = field(default_factory=dict)


def write_deterministic_json(path: Path, payload: Any) -> None:
    """Write UTF-8 JSON (without BOM, LF line endings) with indent=2 and trailing newline."""
    path.parent.mkdir(parents=True, exist_ok=True)
    serialized = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(serialized)


def resolve_or_download_source(
    url: str,
    source_dir: Path,
    filename: str,
    skip_download: bool = False,
) -> Path:
    """Locate cached source text under `source_dir` or download it when missing."""
    candidates = (
        source_dir / "baltimore-catechism" / filename,
        source_dir / filename,
    )
    for cand in candidates:
        if cand.exists() and cand.stat().st_size > 0:
            return cand

    dest = candidates[0]
    if skip_download:
        raise FileNotFoundError(
            f"Missing cached source file {dest} (also checked {candidates[1]}) and --skip-download is set."
        )
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = resp.read()
    dest.write_bytes(data)
    return dest


def format_lesson_title(raw_title: str) -> str:
    """Convert an uppercase Baltimore Catechism lesson heading into clean title case."""
    cleaned = re.sub(r"\s+", " ", raw_title.strip()).rstrip(".")
    # Replace ASCII double-hyphen separators (e.g. Lesson 31) with a colon per project style
    cleaned = re.sub(r"\s*--\s*", ": ", cleaned)
    words = cleaned.split(" ")
    formatted: List[str] = []
    for idx, word in enumerate(words):
        if "-" in word:
            subparts = word.split("-")
            formatted.append("-".join(p.capitalize() for p in subparts))
            continue
        prev_ended_colon = idx > 0 and formatted[-1].endswith(":")
        low = word.lower()
        if idx > 0 and not prev_ended_colon and low in MINOR_TITLE_WORDS:
            formatted.append(low)
            continue
        if "'" in low:
            head, tail = low.split("'", 1)
            formatted.append(f"{head.capitalize()}'{tail}")
        else:
            formatted.append(low.capitalize())
    return " ".join(formatted)


def lesson_filename(lesson_num: int, lesson_title: str) -> str:
    """Return deterministic filename for lesson `lesson_num`."""
    if lesson_num == 0:
        return "00_Prayers.json"
    no_apos = lesson_title.replace("'", "")
    slug_title = re.sub(r"[^A-Za-z0-9]+", "-", no_apos).strip("-")
    return f"{lesson_num:02d}_{slug_title}.json"


def _collapse_paragraph_lines(lines: Sequence[str]) -> str:
    """Join wrapped lines inside a paragraph while preserving explicit numbered list lines."""
    blocks: List[str] = []
    cur_lines: List[str] = []
    for raw in lines:
        stripped = raw.strip()
        if not stripped:
            if cur_lines:
                blocks.append(re.sub(r"\s+", " ", " ".join(cur_lines)).strip())
                cur_lines = []
            continue
        # Preserve numbered sub-items (e.g. Q. 895) or liturgical dialogue line breaks cleanly
        is_list_item = bool(re.match(r"^\d+\.\s+", stripped))
        if is_list_item and cur_lines:
            blocks.append(re.sub(r"\s+", " ", " ".join(cur_lines)).strip())
            cur_lines = [stripped]
        else:
            cur_lines.append(stripped)
    if cur_lines:
        blocks.append(re.sub(r"\s+", " ", " ".join(cur_lines)).strip())
    return "\n\n".join(blocks)


def _clean_text(raw: str) -> str:
    """Remove PG transcriber notes, 1966 bracketed notes, HTML tags, and extra whitespace."""
    text = _TRANSCRIBER_NOTE_RE.sub("", raw)
    text = _POST1930_BRACKET_NOTE_RE.sub("", text)
    text = _HTML_TAG_RE.sub("", text)
    # Strip trailing editorial whitespace without corrupting internal paragraph breaks
    paras = [re.sub(r"\s+", " ", p).strip() for p in re.split(r"\n\s*\n", text)]
    return "\n\n".join(p for p in paras if p)


def parse_pg14553_no3(raw_text: str) -> List[ParsedLesson]:
    """
    Parse Project Gutenberg #14553 (Baltimore Catechism No. 3) into Lesson 0 (Prayers)
    and Lessons 1..37, applying verified pre-1931 restorations for post-1930 edits.
    """
    normalized = raw_text.replace("\r\n", "\n").replace("\r", "\n")
    start_m = re.search(r"(?m)^PRAYERS\s*$", normalized)
    if not start_m:
        raise ValueError("Could not locate 'PRAYERS' body header in PG #14553 text.")
    end_m = re.search(
        r"(?m)^(?:End of Project Gutenberg|\*\*\*\s*END OF THE PROJECT GUTENBERG)",
        normalized,
    )
    body = normalized[start_m.end() : end_m.start() if end_m else len(normalized)]
    body = _TRANSCRIBER_NOTE_RE.sub("", body)

    # Split preliminary prayer texts (before CATECHISM) from the Q&A section
    cat_m = re.search(r"(?m)^CATECHISM\s*$", body)
    if not cat_m:
        raise ValueError("Could not locate 'CATECHISM' Q&A start in PG #14553 text.")
    prayers_block = body[: cat_m.start()].strip()
    qa_block = body[cat_m.end() :].strip()

    prayers = _parse_preliminary_prayers(prayers_block)
    lesson_zero = ParsedLesson(
        lesson=0,
        title="Prayers and Introductory Catechism",
        prayers=prayers,
    )

    lessons: List[ParsedLesson] = [lesson_zero]
    current_lesson = lesson_zero
    current_section_title: Optional[str] = None
    seen_q_nums: set[int] = set()

    lines = qa_block.splitlines()
    i = 0
    n = len(lines)
    while i < n:
        stripped = lines[i].strip()
        if not stripped:
            i += 1
            continue

        if stripped in PRAYER_QA_SECTION_HEADINGS:
            current_section_title = PRAYER_QA_SECTION_HEADINGS[stripped]
            i += 1
            continue

        m_les = _LESSON_HDR_RE.match(stripped)
        if m_les:
            ord_tok = m_les.group(1)
            if ord_tok not in ORDINAL_TO_LESSON:
                raise ValueError(f"Unrecognized lesson ordinal {ord_tok!r} in PG #14553.")
            l_num = ORDINAL_TO_LESSON[ord_tok]
            i += 1
            title_lines: List[str] = []
            while i < n and lines[i].strip():
                title_lines.append(lines[i].strip())
                i += 1
            if not title_lines:
                raise ValueError(f"Missing lesson title after LESSON {ord_tok}.")
            l_title = format_lesson_title(" ".join(title_lines))
            current_lesson = ParsedLesson(lesson=l_num, title=l_title)
            lessons.append(current_lesson)
            current_section_title = None
            continue

        m_q = _Q_HEADER_RE.match(stripped)
        if m_q:
            q_num = int(m_q.group(1))
            council_q = int(m_q.group(2)) if m_q.group(2) else None
            q_lines = [m_q.group(3).strip()] if m_q.group(3).strip() else []
            i += 1
            a_lines: List[str] = []
            in_answer = False

            while i < n:
                nxt = lines[i]
                nxt_s = nxt.strip()
                if nxt_s in PRAYER_QA_SECTION_HEADINGS or _LESSON_HDR_RE.match(nxt_s):
                    break
                if _Q_HEADER_RE.match(nxt_s):
                    break

                if not in_answer:
                    if nxt_s.startswith("A. ") or nxt_s == "A.":
                        in_answer = True
                        a_lines.append(nxt_s[2:].strip())
                    elif not q_lines:
                        q_lines.append(nxt_s)
                    elif nxt_s and q_lines[-1].endswith("?"):
                        # Handle Q. 630 where upstream omitted the "A. " prefix
                        in_answer = True
                        a_lines.append(nxt_s)
                    elif nxt_s:
                        q_lines.append(nxt_s)
                else:
                    a_lines.append(nxt)
                i += 1

            q_text = re.sub(r"\s+", " ", " ".join(q_lines)).strip()
            a_text = PRE1931_QA_ANSWER_OVERRIDES.get(
                q_num, _collapse_paragraph_lines(a_lines)
            )
            if not q_text or not a_text:
                raise ValueError(f"Incomplete Q&A parsed at Q.{q_num} in Lesson {current_lesson.lesson}.")
            if q_num in seen_q_nums:
                raise ValueError(f"Duplicate question number Q.{q_num} in PG #14553.")
            seen_q_nums.add(q_num)

            current_lesson.questions.append(
                ParsedQuestion(
                    lesson=current_lesson.lesson,
                    number=q_num,
                    question=q_text,
                    text=a_text,
                    section_title=current_section_title if current_lesson.lesson == 0 else None,
                    council_question=council_q,
                )
            )
            continue

        raise ValueError(
            f"Unexpected unparsed line in PG #14553 (Lesson {current_lesson.lesson}): {stripped!r}"
        )

    return lessons


def _parse_preliminary_prayers(prayers_block: str) -> List[ParsedPrayer]:
    """Parse the 11 unnumbered preliminary prayer / baptism instruction items in PG #14553."""
    heading_to_meta = {raw: (idx, clean) for idx, (raw, clean) in enumerate(PRELIMINARY_PRAYER_HEADINGS, start=1)}
    buckets: Dict[int, List[str]] = {}
    cur_idx: Optional[int] = None

    for line in prayers_block.splitlines():
        s = line.strip()
        if s in heading_to_meta:
            cur_idx = heading_to_meta[s][0]
            buckets.setdefault(cur_idx, [])
            continue
        if cur_idx is not None:
            buckets[cur_idx].append(line)

    prayers: List[ParsedPrayer] = []
    for idx, (_, clean_title) in enumerate(PRELIMINARY_PRAYER_HEADINGS, start=1):
        raw_lines = buckets.get(idx, [])
        body = _collapse_paragraph_lines(raw_lines)
        if not body:
            raise ValueError(f"Missing prayer prose for preliminary item {idx}: {clean_title}")
        prayers.append(ParsedPrayer(number=idx, title=clean_title, text=body))
    return prayers


def parse_pg14554_explanations(raw_text: str) -> KinkeadExplanationData:
    """
    Parse Project Gutenberg #14554 (Fr. Thomas L. Kinkead's 1891 Explanation of the
    Baltimore Catechism) into prayer notes, lesson intro paragraphs, and Council Q&A notes.
    """
    normalized = raw_text.replace("\r\n", "\n").replace("\r", "\n")
    start_m = re.search(r"(?m)^THE LORD'S PRAYER\s*$", normalized)
    end_m = re.search(r"(?m)^QUESTIONS ON THE EXPLANATIONS\s*$", normalized)
    if not start_m or not end_m:
        raise ValueError("Could not locate body boundaries in PG #14554 text.")
    body = normalized[start_m.start() : end_m.start()]
    blocks = [b.strip() for b in re.split(r"\n\s*\n", body) if b.strip()]

    result = KinkeadExplanationData()
    cur_prayer_num: Optional[int] = None
    prayer_blocks: Dict[int, List[str]] = {}
    in_catechism = False
    cur_lesson = 0
    cur_council_q: Optional[int] = None

    for block in blocks:
        if not in_catechism and block in PRAYER_EXPLANATION_HEADINGS:
            cur_prayer_num = PRAYER_EXPLANATION_HEADINGS[block]
            prayer_blocks.setdefault(cur_prayer_num, [])
            continue
        if block == "CATECHISM":
            in_catechism = True
            cur_prayer_num = None
            cur_lesson = 0
            cur_council_q = None
            continue
        if not in_catechism and cur_prayer_num is not None:
            prayer_blocks[cur_prayer_num].append(_clean_text(block))
            continue

        # Strictly match standalone "Lesson <N>" heading lines so wrapped prose references
        # such as "Lesson 8, Question 78.)" inside Lesson 22 are never mistaken for headers.
        block_lines = block.splitlines()
        m_les = re.match(r"^Lesson\s+(\d+)\s*$", block_lines[0].strip())
        if m_les:
            cur_lesson = int(m_les.group(1))
            cur_council_q = None
            continue

        if cur_lesson == 0:
            cleaned = _clean_text(block)
            if cleaned and not cleaned.startswith("Questions marked *"):
                result.lesson_intros.setdefault(0, []).append(cleaned)
            continue

        m_q = re.match(r"^\*?(\d+)\s+Q\.", block)
        if m_q:
            cur_council_q = int(m_q.group(1))
            result.council_notes.setdefault(cur_council_q, [])
            continue

        if block.startswith("{T.N.:") or block.startswith("NOTE--Wherever"):
            continue

        cleaned = _clean_text(block)
        if not cleaned:
            continue
        if cur_council_q is None:
            result.lesson_intros.setdefault(cur_lesson, []).append(cleaned)
        else:
            result.council_notes.setdefault(cur_council_q, []).append(cleaned)

    # Separate prayer recitation paragraphs from Kinkead's explanation paragraphs
    for p_num, p_list in prayer_blocks.items():
        if p_num == 4:
            # Confiteor has 3 prayer paragraphs before explanation begins
            expl = p_list[3:]
        elif p_num == 11:
            # Lay Baptism instruction has 3 instructional paragraphs and no extra commentary
            expl = p_list[3:]
        else:
            expl = p_list[1:]
        expl = [p for p in expl if p]
        if expl:
            result.prayer_notes[p_num] = expl

    # Restore verified 1891 Benziger Brothers text for post-1930 discipline edits
    for cq_num, override_notes in PRE1931_COUNCIL_NOTES_OVERRIDES.items():
        result.council_notes[cq_num] = list(override_notes)

    return result


def extract_node_citations(
    parser: CitationParser,
    texts: Sequence[str],
    valid_dr_nodes: Optional[set[str]] = None,
) -> List[Dict[str, Any]]:
    """Extract and deduplicate Vulgate Scripture citations across text fields of a node."""
    collected: List[ParsedCitation] = []
    seen_keys: set[Tuple[str, str, Tuple[str, ...]]] = set()
    for txt in texts:
        if not txt or not txt.strip():
            continue
        ctx = CitationContext(scheme="vulgate")
        for cit in parser.extract_citations(txt, scheme="vulgate", context=ctx):
            if valid_dr_nodes is not None:
                for tid in (cit.target, *cit.targets):
                    if tid not in valid_dr_nodes:
                        raise ValueError(
                            f"Resolved Scripture target {tid!r} from {cit.raw!r} does not exist in douay-rheims corpus."
                        )
            dedup_key = (cit.raw, cit.target, cit.targets)
            if dedup_key not in seen_keys:
                seen_keys.add(dedup_key)
                collected.append(cit)
    return serialize_citations(collected)


def load_douay_rheims_node_ids(repo_root: Path) -> Optional[set[str]]:
    """Load valid canonical node IDs from corpus/works/douay-rheims if present."""
    dr_dir = repo_root / "corpus" / "works" / "douay-rheims"
    manifest_path = dr_dir / "manifest.json"
    if not manifest_path.exists():
        return None
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    valid: set[str] = set()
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


def update_catalog(repo_root: Path, lesson_count: int, question_count: int) -> None:
    """Register or update `baltimore-catechism` in corpus/catalog.json deterministically."""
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

    bc_entry = {
        "work": WORK_SLUG,
        "work_title": WORK_TITLE,
        "text_status": TEXT_STATUS,
        "language": "en",
        "citation_scheme": "vulgate",
        "lesson_count": lesson_count,
        "question_count": question_count,
        "manifest": f"works/{WORK_SLUG}/manifest.json",
    }

    existing_works: List[Dict[str, Any]] = [
        w for w in catalog.get("works", []) if isinstance(w, dict) and w.get("work") != WORK_SLUG
    ]
    existing_works.append(bc_entry)
    catalog["works"] = existing_works
    write_deterministic_json(catalog_path, catalog)


def build_baltimore_catechism_corpus(
    repo_root: Path,
    pg14553_path: Path,
    pg14554_path: Optional[Path],
    catalog: VersificationCatalog,
) -> Dict[str, int]:
    """Build all Baltimore Catechism JSON files, manifest, and catalog entry."""
    lessons = parse_pg14553_no3(pg14553_path.read_text(encoding="utf-8"))
    expl = (
        parse_pg14554_explanations(pg14554_path.read_text(encoding="utf-8"))
        if pg14554_path is not None
        else KinkeadExplanationData()
    )

    citation_parser = CitationParser(catalog=catalog)
    valid_dr_nodes = load_douay_rheims_node_ids(repo_root)

    work_dir = repo_root / "corpus" / "works" / WORK_SLUG
    work_dir.mkdir(parents=True, exist_ok=True)

    # Remove stale lesson JSON files when regenerating
    for stale in work_dir.glob("*.json"):
        stale.unlink()

    files_list: List[str] = []
    total_prayers = 0
    total_intros = 0
    total_questions = 0
    total_council_questions = 0
    total_nodes = 0
    total_notes = 0
    total_citations = 0

    for lesson in lessons:
        fname = lesson_filename(lesson.lesson, lesson.title)
        files_list.append(fname)
        nodes: List[Dict[str, Any]] = []

        # 1. Preliminary prayers (Lesson 0 only)
        for prayer in lesson.prayers:
            p_notes = expl.prayer_notes.get(prayer.number, [])
            p_cits = extract_node_citations(
                citation_parser, [prayer.text, *p_notes], valid_dr_nodes=valid_dr_nodes
            )
            node: Dict[str, Any] = {
                "id": f"{WORK_SLUG}:P.{prayer.number}",
                "type": "prayer",
                "lesson": 0,
                "prayer_number": prayer.number,
                "title": prayer.title,
                "text": prayer.text,
            }
            if p_notes:
                node["notes"] = p_notes
                total_notes += len(p_notes)
            if p_cits:
                node["citations"] = p_cits
                total_citations += len(p_cits)
            nodes.append(node)
            total_prayers += 1
            total_nodes += 1

        # 2. Optional 1891 Kinkead lesson/section introduction
        intro_paras = expl.lesson_intros.get(lesson.lesson, [])
        if intro_paras:
            intro_text = "\n\n".join(intro_paras)
            intro_cits = extract_node_citations(
                citation_parser, [intro_text], valid_dr_nodes=valid_dr_nodes
            )
            intro_title = (
                "Introduction to the Catechism"
                if lesson.lesson == 0
                else f"Lesson {lesson.lesson} Introduction"
            )
            intro_node: Dict[str, Any] = {
                "id": f"{WORK_SLUG}:L{lesson.lesson}.Intro",
                "type": "lesson_intro",
                "lesson": lesson.lesson,
                "title": intro_title,
                "text": intro_text,
            }
            if intro_cits:
                intro_node["citations"] = intro_cits
                total_citations += len(intro_cits)
            nodes.append(intro_node)
            total_intros += 1
            total_nodes += 1

        # 3. Numbered Q&A nodes
        for q in lesson.questions:
            q_notes = expl.council_notes.get(q.council_question, []) if q.council_question else []
            q_cits = extract_node_citations(
                citation_parser,
                [q.question, q.text, *q_notes],
                valid_dr_nodes=valid_dr_nodes,
            )
            q_node: Dict[str, Any] = {
                "id": f"{WORK_SLUG}:L{q.lesson}.Q{q.number}",
                "type": "qa",
                "lesson": q.lesson,
                "question_number": q.number,
            }
            if q.section_title:
                q_node["section_title"] = q.section_title
            if q.council_question is not None:
                q_node["council_question"] = q.council_question
                total_council_questions += 1
            q_node["question"] = q.question
            q_node["text"] = q.text
            if q_notes:
                q_node["notes"] = q_notes
                total_notes += len(q_notes)
            if q_cits:
                q_node["citations"] = q_cits
                total_citations += len(q_cits)
            nodes.append(q_node)
            total_questions += 1
            total_nodes += 1

        q_nums = [q.number for q in lesson.questions]
        lesson_payload: Dict[str, Any] = {
            "schema_version": SCHEMA_VERSION,
            "work": WORK_SLUG,
            "work_title": WORK_TITLE,
            "text_status": TEXT_STATUS,
            "lesson": lesson.lesson,
            "lesson_title": lesson.title,
            "question_range": [min(q_nums), max(q_nums)],
            "node_count": len(nodes),
            "nodes": nodes,
        }
        write_deterministic_json(work_dir / fname, lesson_payload)

    manifest_payload: Dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "work": WORK_SLUG,
        "work_title": WORK_TITLE,
        "text_status": TEXT_STATUS,
        "language": "en",
        "edition": (
            "A Catechism of Christian Doctrine, Prepared and Enjoined by Order of the "
            "Third Plenary Council of Baltimore (1885), No. 3, supplemented by Rev. Thomas L. "
            "Kinkead (Benziger Brothers, 1891/1921), paired with Kinkead's An Explanation "
            "of the Baltimore Catechism (Benziger Brothers, 1891)"
        ),
        "imprimatur": (
            "James Cardinal Gibbons, Archbishop of Baltimore (April 6, 1885); "
            "John Cardinal McCloskey, Archbishop of New York (April 6, 1885); "
            "Michael Augustine Corrigan, Archbishop of New York (September 5, 1891 & February 21, 1901); "
            "Patrick J. Hayes, Archbishop of New York (June 29, 1921)"
        ),
        "notes_source": "Rev. Thomas L. Kinkead, An Explanation of the Baltimore Catechism (Benziger Brothers, 1891)",
        "citation_scheme": "vulgate",
        "primary_sources": [
            PG14553_DETAILS_URL,
            PG14554_DETAILS_URL,
            IA_BC3_1921_URL,
            IA_EXPL_1891_URL,
        ],
        "section_count": len(lessons),
        "lesson_count": sum(1 for les in lessons if les.lesson > 0),
        "prayer_count": total_prayers,
        "intro_count": total_intros,
        "question_count": total_questions,
        "council_question_count": total_council_questions,
        "node_count": total_nodes,
        "note_count": total_notes,
        "citation_count": total_citations,
        "files": files_list,
    }
    write_deterministic_json(work_dir / "manifest.json", manifest_payload)
    update_catalog(
        repo_root=repo_root,
        lesson_count=manifest_payload["lesson_count"],
        question_count=total_questions,
    )

    return {
        "sections": len(lessons),
        "lessons": manifest_payload["lesson_count"],
        "prayers": total_prayers,
        "intros": total_intros,
        "questions": total_questions,
        "council_questions": total_council_questions,
        "nodes": total_nodes,
        "notes": total_notes,
        "citations": total_citations,
    }


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    default_root = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(
        description=(
            "Deterministically ingest the 1885 Baltimore Catechism No. 3 and Kinkead "
            "1891 explanations with parsed Douay-Rheims Scripture citations."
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
        help="Local cache directory for downloaded source texts (defaults to <repo-root>/.cache)",
    )
    parser.add_argument(
        "--skip-download",
        action="store_true",
        help="Do not download missing files; fail if required source files are absent in --source-dir",
    )
    parser.add_argument(
        "--no-explanations",
        action="store_true",
        help="Omit 1891 Kinkead study explanation notes from PG #14554",
    )
    return parser.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    args = parse_args(argv)
    repo_root = args.repo_root.resolve()
    source_dir = (args.source_dir or (repo_root / ".cache")).resolve()

    catalog = VersificationCatalog(repo_root / "corpus" / "versification")
    pg14553_path = resolve_or_download_source(
        PG14553_TXT_URL, source_dir, "pg14553.txt", skip_download=args.skip_download
    )
    pg14554_path: Optional[Path] = None
    if not args.no_explanations:
        pg14554_path = resolve_or_download_source(
            PG14554_TXT_URL, source_dir, "pg14554.txt", skip_download=args.skip_download
        )

    stats = build_baltimore_catechism_corpus(
        repo_root=repo_root,
        pg14553_path=pg14553_path,
        pg14554_path=pg14554_path,
        catalog=catalog,
    )
    print(
        f"Ingested {WORK_SLUG}: {stats['sections']} section files "
        f"({stats['lessons']} lessons, {stats['prayers']} prayers, {stats['intros']} intros), "
        f"{stats['questions']} Q&As ({stats['council_questions']} Council questions), "
        f"{stats['notes']} Kinkead explanation paragraphs, {stats['citations']} citations."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
