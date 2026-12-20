#!/usr/bin/env python3
"""
Sanctoral Cycle parser for Part I (Winter-Spring) of the Proper of the Saints
(`04_Proper-of-the-Saints-Winter-Spring.json`, `division: "sancti"`) in the
pre-1931 Westminster Roman Missal (`romanmissaladapt00unknuoft`).

Pipeline per Mass:

1. Extract hOCR rows inside the Mass leaf slices (`missal_hocr`).
2. Split the rows into proper parts (Introit, Collect, Epistle or Lesson, Gradual,
   Gospel, Offertory, Secret, Communion, Post-Communion, commemorations, and
   reference stubs) with fuzzy label detection plus liturgical order inference.
3. Restore the text programmatically with `missal_aligner` (Douay-Rheims verses for
   Scripture readings, already ingested Roman Missal passages for recurring prayers
   and chants, lexicon plus bigram repair for the rest), then apply the compact
   errata in `missal_sancti_repairs`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Set, Tuple

import missal_aligner as aligner
import missal_commune_votive_spec as cvs
import missal_hocr
import missal_lexicon
import missal_sancti_repairs
import missal_sancti_spec
import missal_sancti_summer_repairs
import missal_sancti_summer_spec
import missal_tempora_parser as mtp
import missal_tempora_repairs
import missal_tempora_spec as mts

# ----------------------------------------------------------------------------
# Data structures and constants
# ----------------------------------------------------------------------------


@dataclass
class _Part:
    key: str
    title: str
    chant: bool = False
    reading: bool = False
    reference: bool = False
    en: List[str] = field(default_factory=list)
    la: List[str] = field(default_factory=list)
    rubrics: List[str] = field(default_factory=list)
    cues: List[str] = field(default_factory=list)
    manual: bool = False  # text is a page-image-verified entry and bypasses the OCR restorer
    poetry: bool = False
    stanza_start: bool = False


@dataclass
class _Line:
    kind: str  # "chant" or "text"
    en: str
    la: str = ""
    cue: str = ""
    starts: bool = True  # first line of a printed paragraph (text lines only)


_RANK: Dict[str, int] = {
    "introit": 0, "collect": 1, "commemoration_collect": 1, "epistle": 2, "lesson": 2, "gradual": 3,
    "tract": 3, "alleluia": 3, "gospel": 4, "offertory": 5, "secret": 6, "commemoration_secret": 6,
    "preface": 6, "communion": 7, "postcommunion": 8, "commemoration_postcommunion": 8,
}

_TITLES: Dict[str, str] = {
    "introit": "Introit", "collect": "Collect", "epistle": "Epistle", "lesson": "Lesson",
    "gradual": "Gradual", "tract": "Tract", "alleluia": "Alleluia", "gospel": "Gospel",
    "offertory": "Offertory", "secret": "Secret", "communion": "Communion",
    "postcommunion": "Post-Communion", "preface": "Preface",
    "commemoration_collect": "Commemoration Collect", "commemoration_secret": "Commemoration Secret",
    "commemoration_postcommunion": "Commemoration Post-Communion", "mass_reference": "Mass Reference",
}

_LABEL_WORDS: Tuple[Tuple[str, str], ...] = (
    ("introit", "introit"), ("collect", "collect"), ("epistle", "epistle"), ("lesson", "lesson"),
    ("gradual", "gradual"), ("tract", "tract"), ("alleluia", "alleluia"), ("gospel", "gospel"),
    ("offertory", "offertory"), ("offert", "offertory"), ("secret", "secret"),
    ("communion", "communion"), ("preface", "preface"), ("postcommunion", "postcommunion"),
)
_JUNK = r"[\s.,;:\-*|\\/'\"`~\u2022\u00ab\u00bb]*"
_LABEL_TOKEN_RE = re.compile(rf"^{_JUNK}([^\s.,:;]{{2,14}})\s*([.,:;])?\s*(.*)$", re.DOTALL)
_PCOM_RE = re.compile(rf"^{_JUNK}[Pp/9fFrl1][.,]?\s*[CcOQ0][A-Za-z0-9*]{{1,3}}[.,:]?\s+(?=\S)")
_REF_RE = re.compile(r"(?:\bpa[g\u00ab]e\b|\bpage\s*\d|\bp\.\s*\d|\bpp\.\s*\d|&c\b|\bsame\b.*\bMass\b)", re.IGNORECASE)
_INCIPIT_RE = re.compile(
    rf"^{_JUNK}(?:[A-Za-z]\s+)?(?:A\s*T|L\s*T|AT)\s+that\s+(?:time|tune)|^{_JUNK}(?:I\s*N|IN)\s+those\s+days|"
    rf"^{_JUNK}(?:Brethren|BRETHREN|DUETHREN|IkRETUIiBN|Dearly\s+beloved|Beloved\b)",
    re.IGNORECASE,
)
_PRAYER_END_RE = re.compile(r"(?:Through|Who\s+(?:liveth|livest|with)|\bAmen\b)")
_INLINE_SPLIT_RE = re.compile(
    r"(?:(?<=[.!?:])|(?<=\u2014)|(?<=-))\s*(?:[\u2014\-]\s*)?(?=(?:Gradual|Offert|Offrrt|Oomm|Comm|Gospel|Gotpel|Ootpel|Secret|Spittle|Epistle|Lesson)\b[.,]?\s)"
)
_HEAD_RE = re.compile(r"^\W*(?:Nov|Dec|D[ae]c|glee|Jan|Feb)[a-z.]*\W{0,3}[0-9IlOo!]{1,2}", re.IGNORECASE)
_RUBRIC_TAIL_RE = re.compile(
    r"\s*(?:\(?\s*(?:Comm(?:em)?\.?|Commemoration)\s*(?:of|o/|qf|\.)\s*[^.]{0,40}\.?\)?|\(\s*In\s+Advent[^)]*\)?)\s*$", re.IGNORECASE
)
_COMMEM_START_RE = re.compile(r"^(?:For\s+)?Commem(?:oration)?\.?\s+of\b", re.IGNORECASE)
_COMM_TOKENS = {"comm", "oomm", "camm", "conn", "oom", "comn", "comrn", "ctnnm", "conm", "cmm", "omm"}

PARA_BREAK = "\u00b6"  # errata marker forcing a paragraph break inside a merged OCR paragraph
_REPAIR_CACHE: Dict[Tuple[str, bool], str] = {}


def _is_summer_autumn_id(ident: str) -> bool:
    """Return True for Part II Summer-Autumn Sanctoral IDs (Jul 1 to Nov 28), excluding Nov 29-30 in Part I."""
    bare = ident.split(":", 1)[1] if ":" in ident else ident
    if bare.startswith(("sancti.07_", "sancti.08_", "sancti.09_", "sancti.10_")):
        return True
    return bare.startswith("sancti.11_") and not bare.startswith(("sancti.11_29", "sancti.11_30"))


def _line_errata(mass_id: str, text: str) -> str:
    if _is_summer_autumn_id(mass_id):
        return missal_sancti_summer_repairs.apply_line_errata(mass_id, text)
    return missal_sancti_repairs.apply_line_errata(mass_id, text)


def _node_errata(local_id: str, text: str) -> str:
    if _is_summer_autumn_id(local_id):
        return missal_sancti_summer_repairs.apply_node_errata(local_id, text)
    return missal_sancti_repairs.apply_node_errata(local_id, text)


def _phrase_errata(text: str, *, latin: bool = False, summer: bool = False) -> str:
    if summer:
        return missal_sancti_summer_repairs.apply_phrase_errata(text, latin=latin)
    return missal_sancti_repairs.apply_phrase_errata(text, latin=latin)


def _manual_parts(mass_id: str) -> List[missal_sancti_repairs.ManualPart]:
    if _is_summer_autumn_id(mass_id):
        return missal_sancti_summer_repairs.manual_parts(mass_id)
    return missal_sancti_repairs.manual_parts(mass_id)


def _has_rubric_override(local_id: str) -> bool:
    if _is_summer_autumn_id(local_id):
        return missal_sancti_summer_repairs.has_rubric_override(local_id)
    return missal_sancti_repairs.has_rubric_override(local_id)


def _rubric_override(local_id: str) -> List[str]:
    if _is_summer_autumn_id(local_id):
        return missal_sancti_summer_repairs.rubric_override(local_id)
    return missal_sancti_repairs.rubric_override(local_id)


def _generic_repair(text: str, *, latin: bool) -> str:
    key = (text, latin)
    hit = _REPAIR_CACHE.get(key)
    if hit is None:
        hit = missal_tempora_repairs.apply_temporal_text_repairs("", text, is_latin=latin, apply_node_repairs=False)
        _REPAIR_CACHE[key] = hit
    return hit


_EN_MARK = {"the", "and", "of", "to", "that", "which", "who", "with", "from", "through", "is", "are", "for", "this", "page", "mass", "lord", "his", "her", "our", "thy", "thee", "may", "us", "we", "by", "or"}
_LA_MARK = {"et", "ut", "cum", "qui", "quae", "est", "sunt", "domini", "domino", "deus", "dei", "me", "te", "non", "ejus", "tuo", "tui", "omnes", "super", "quia", "mea", "meo"}


def _is_mostly_english(text: str) -> bool:
    toks = [t.lower() for t in re.findall(r"[A-Za-z]+", text)]
    en = sum(1 for t in toks if t in _EN_MARK)
    la = sum(1 for t in toks if t in _LA_MARK)
    return en >= 2 and en > la * 2


def _label_of(token: str, thresh: float = 0.74) -> Optional[str]:
    """Fuzzy match a single leading token to a Mass part label."""
    low = re.sub(r"[^a-z]", "", token.lower())
    if len(low) < 4:
        return None
    best: Optional[str] = None
    best_sim = 0.0
    for word, key in _LABEL_WORDS:
        if len(low) < min(5, len(word)):
            continue
        sim = aligner.similarity(low, word)
        if sim >= thresh and sim > best_sim:
            best, best_sim = key, sim
    return best


def detect_label(text: str) -> Optional[Tuple[str, str]]:
    """Return (part key, remaining text) when `text` starts with a printed part label."""
    m = _LABEL_TOKEN_RE.match(text)
    if m:
        tok, punct, rest = m.group(1), m.group(2), m.group(3)
        key = _label_of(tok)
        if key and punct:
            return key, rest.lstrip(" ,;:").strip()
        lowtok = re.sub(r"[^a-z]", "", tok.lower())
        if lowtok in _COMM_TOKENS and punct and not re.match(r"^(?:of|o/|qf|ofA)\b", rest, re.IGNORECASE):
            return "communion", rest.lstrip(" ,;:").strip()
    pm = _PCOM_RE.match(text)
    if pm:
        return "postcommunion", text[pm.end():].strip()
    return None


def _is_prayer_closed(lines: Sequence[str]) -> bool:
    tail = " ".join(lines)[-110:]
    last = None
    for last in _PRAYER_END_RE.finditer(tail):
        pass
    return last is not None and len(tail) - last.start() <= 95


def _is_reference_text(text: str) -> bool:
    if len(text) >= 260:
        return False
    if re.search(r"\bpa[g\u00ab^]e\b|\bpage\s*\d|\bp\.\s*\d|\bpp\.\s*\d|\bsame\b.*\bMass\b", text, re.IGNORECASE):
        return True
    return "&c" in text and len(text) < 110 and not _PRAYER_END_RE.search(text)


def _is_heading(text: str) -> bool:
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return True
    if _HEAD_RE.match(text) and not re.search(r"\b(?:Mass|page|Introit|Collect)\b", text):
        return True
    upper = sum(1 for c in letters if c.isupper())
    return upper / len(letters) >= 0.7 and len(text) < 90 and not re.search(r"\b(?:GOD|LORD|WE|MAY|GRANT)\b", text)


class _State:
    """Tracks the liturgical position inside one Mass while splitting rows into parts."""

    def __init__(self) -> None:
        self.parts: List[_Part] = []
        self.current: Optional[_Part] = None
        self.max_rank = -1
        self.seen: Set[str] = set()
        self.pending_rubrics: List[str] = []
        self.count: Dict[str, int] = {}

    def begin(self, key: str, *, chant: bool = False, reading: bool = False, reference: bool = False) -> _Part:
        n = self.count.get(key, 0) + 1
        self.count[key] = n
        part_key = key if n == 1 else f"{key}_{n:02d}"
        title = _TITLES.get(key, key.title())
        part = _Part(key=part_key, title=title if n == 1 else f"{title} ({n})", chant=chant, reading=reading, reference=reference)
        part.rubrics.extend(self.pending_rubrics)
        self.pending_rubrics.clear()
        self.parts.append(part)
        self.current = part
        self.max_rank = max(self.max_rank, _RANK.get(key, self.max_rank))
        self.seen.add(key)
        return part


def _prayer_slot(state: _State) -> str:
    r = state.max_rank
    if r <= 1:
        slot = "collect"
    elif r <= 5:
        slot = "secret"
    elif r == 6:
        slot = "secret" if "communion" not in state.seen and "preface" not in state.seen else "postcommunion"
    else:
        slot = "postcommunion"
    return slot if slot not in state.seen else f"commemoration_{slot}"


def _chant_slot(state: _State) -> str:
    r = state.max_rank
    if r <= 0 and "introit" not in state.seen:
        return "introit"
    if r <= 3:
        return "gradual"
    if r <= 5:
        return "offertory"
    return "communion"


def _row_lines(spec: missal_sancti_spec.SanctiMassSpec, raw_pages: Sequence[str]) -> List[_Line]:
    """Convert hOCR rows of one Mass into `_Line` objects carrying paragraph-start geometry."""
    lines: List[_Line] = []
    last_chant: Optional[_Line] = None
    seen_y: List[Tuple[int, int]] = []
    prev: Optional[Any] = None
    prev_edge = 0
    for sl in spec.slices:
        rows = [
            r for r in missal_hocr.extract_temporal_rows(raw_pages[sl.leaf])
            if r.y0 >= sl.y_min and (sl.y_max is None or r.y0 <= sl.y_max)
        ]
        full = [r for r in rows if r.kind in {"full", "left"}]
        xs0 = sorted(r.x0 for r in full)
        xs1 = sorted(r.x1 for r in full)
        margin = xs0[len(xs0) // 4] if xs0 else 0
        edge = xs1[(len(xs1) * 85) // 100] if xs1 else 0
        flow = [r for r in rows if r.kind in {"full", "left", "heading"}]
        indent = {id(r): r.x0 > margin + 60 for r in flow}
        for row in rows:
            if any(lf == sl.leaf and abs(row.y0 - y) <= 12 for lf, y in seen_y[-2:]):
                continue
            if row.kind not in {"2col", "heading"} and lines and lines[-1].kind == "text" and prev is not None:
                prev_words = set(re.findall(r"[a-z]{4,}", lines[-1].en.lower()))
                cur_words = set(re.findall(r"[a-z]{4,}", (row.full_text or "").lower()))
                if 0 < row.y0 - prev.y0 <= 20 and len(prev_words & cur_words) >= 2 and row.x0 >= prev.x0:
                    # ABBYY emitted the same printed line twice with a slight offset: keep the longer reading
                    if len(row.full_text or "") > len(lines[-1].en):
                        lines[-1].en = _line_errata(spec.mass_id, _generic_repair(row.full_text or "", latin=False))
                    prev, prev_edge = row, edge
                    continue
            seen_y.append((sl.leaf, row.y0))
            cue = (row.margin_cue or "").strip()
            if row.kind == "2col":
                left = _line_errata(spec.mass_id, _generic_repair(row.left_text or "", latin=True))
                right = _line_errata(spec.mass_id, _generic_repair(row.right_text or "", latin=False))
                left_label = detect_label(left)
                if left.startswith(PARA_BREAK):  # errata marker: this "chant" row is really running English text
                    lines.append(_Line("text", f"{left[1:]} {right}".strip(), cue=cue, starts=False))
                    last_chant = None
                    prev = None
                    continue
                if (
                    (left_label and left_label[0] in {"collect", "secret", "postcommunion"})
                    or re.match(r"^\W*pa[g\u00ab^]e\b", right, re.IGNORECASE)
                    or (_is_mostly_english(left) and _is_mostly_english(right))
                ):
                    lines.append(_Line("text", f"{left} {right}".strip(), cue=cue))
                    last_chant = None
                else:
                    last_chant = _Line("chant", right, left, cue)
                    lines.append(last_chant)
                prev = None
                continue
            raw = (row.full_text or row.left_text or row.right_text or "").strip()
            if not raw:
                continue
            if row.kind == "left" and last_chant is not None and not _is_mostly_english(raw):
                last_chant.la = f"{last_chant.la} {_generic_repair(raw, latin=True)}".strip()
                continue
            text = _generic_repair(raw, latin=False)
            if not text:
                continue
            k = flow.index(row) if row in flow else -1
            nxt = flow[k + 1] if 0 <= k < len(flow) - 1 else None
            was_indented = prev is not None and indent.get(id(prev), False)
            if prev is not None and id(prev) not in indent:
                was_indented = False
            dropcap_pair = indent.get(id(row), False) and nxt is not None and indent.get(id(nxt), False) and not was_indented
            labelled = detect_label(text) is not None and bool(_LABEL_TOKEN_RE.match(text).group(2) if _LABEL_TOKEN_RE.match(text) else False)
            continues = text[:1].islower() or (
                bool(lines) and lines[-1].kind == "text" and bool(re.search(r"(?:-|[A-Za-z,])$", lines[-1].en))
            )
            starts = prev is None or prev.x1 < prev_edge - 70 or ((dropcap_pair or labelled) and not continues)
            lines.append(_Line("text", text, cue=cue, starts=starts))
            prev, prev_edge = row, edge
            if row.kind != "left":
                last_chant = None
    return lines


def _clean_chant_label(la: str) -> Tuple[str, str]:
    """Strip a printed chant label from the Latin column and report which chant it names."""
    m = re.match(rf"^{_JUNK}([A-Za-z\u00ab\u00bb*]{{2,10}})[.,:]?\s+", la)
    if m:
        tok = re.sub(r"[^a-z]", "", m.group(1).lower())
        key = _label_of(m.group(1))
        if key in {"introit", "gradual", "tract", "alleluia", "offertory"}:
            return key, la[m.end():]
        if tok in _COMM_TOKENS:
            return "communion", la[m.end():]
    return "", la


def _paragraph_items(spec: missal_sancti_spec.SanctiMassSpec, raw_pages: Sequence[str]) -> List[_Line]:
    """Merge consecutive text lines into paragraphs; chant rows stay individual."""
    items: List[_Line] = []
    for ln in _row_lines(spec, raw_pages):
        if ln.kind == "text" and items and items[-1].kind == "text" and not ln.starts:
            items[-1].en = _join_lines([items[-1].en, ln.en])
            items[-1].cue = items[-1].cue or ln.cue
        else:
            items.append(ln)
    out: List[_Line] = []
    for it in items:
        if it.kind == "text":
            it.en = _line_errata(spec.mass_id, it.en).strip()
            if not it.en:
                continue
        if it.kind == "text" and PARA_BREAK in it.en:
            chunks = [c.strip() for c in it.en.split(PARA_BREAK) if c.strip()]
            out.extend(_Line("text", c, cue=it.cue if k == 0 else "") for k, c in enumerate(chunks))
        else:
            out.append(it)
    return out


def segment_mass(spec: missal_sancti_spec.SanctiMassSpec, raw_pages: Sequence[str]) -> List[_Part]:
    """Split one Mass into ordered `_Part` objects (raw, uncleaned text lines)."""
    state = _State()
    for ln in _paragraph_items(spec, raw_pages):
        if ln.kind == "chant":
            label, la_rest = _clean_chant_label(ln.la)
            cur = state.current
            if label == "alleluia" and cur is not None and cur.chant and cur.key.split("_")[0] in {"gradual", "tract", "alleluia"}:
                label = ""  # the Alleluia verse belongs to the Gradual block it follows
            if label or cur is None or not cur.chant:
                cur = state.begin(label or _chant_slot(state), chant=True)
            if la_rest.strip():
                cur.la.append(la_rest.strip())
            if ln.en.strip():
                cur.en.append(ln.en.strip())
            continue
        text = ln.en
        if not state.parts and not state.pending_rubrics and _is_heading(text):
            continue
        if ln.cue and re.search(r"Gosp|Epist|Less|Spit|Ootp|Goep|Qotp", ln.cue, re.IGNORECASE) and not detect_label(text):
            text = f"{ln.cue} {text}"
        segments = [
            piece.strip()
            for s in _INLINE_SPLIT_RE.split(text) if s and s.strip()
            for piece in _split_inline_labels(s)
            if piece.strip()
        ] or [text]
        for seg in segments:
            _handle_paragraph(state, seg)
    if state.pending_rubrics:
        if state.parts:
            state.parts[-1].rubrics.extend(state.pending_rubrics)
        else:
            state.begin("mass_reference", reference=True).en.extend(state.pending_rubrics)
        state.pending_rubrics.clear()
    return state.parts


def _handle_paragraph(state: _State, seg: str) -> None:
    cur = state.current
    lab = detect_label(seg)
    if lab is not None:
        key, rest = lab
        reading = key in {"epistle", "lesson", "gospel"}
        if key in {"collect", "secret", "postcommunion"} and key in state.seen:
            key = {"collect": "commemoration_collect", "secret": "commemoration_secret", "postcommunion": "commemoration_postcommunion"}[key]
        reference = key == "preface" or (bool(rest) and _is_reference_text(rest) and len(rest) < 200)
        part = state.begin(key, reading=reading and not reference, reference=reference)
        if rest:
            part.en.append(rest)
            if reading or reference:
                part.cues.append(rest)
        return
    if cur is not None and cur.reading and not cur.reference and not _INCIPIT_RE.match(seg) and not _is_prayer_like(seg):
        cur.en.append(seg)
        return
    if _INCIPIT_RE.match(seg):
        at_that_time = re.match(rf"^{_JUNK}(?:[A-Za-z]\s+)?(?:A\s*T|L\s*T|AT)\s+that", seg, re.IGNORECASE)
        key = "gospel" if (at_that_time or state.max_rank >= 3) else "epistle"
        part = state.begin(key, reading=True)
        part.en.append(seg)
        return
    if _is_prayer_like(seg) or (
        _COMMEM_START_RE.match(seg) and len(seg) > 70 and re.search(r"\b[A-Z]{2,}\b", seg[:140]) and not _is_reference_text(seg[:70])
    ):
        part = state.begin(_prayer_slot(state))
        part.en.append(seg)
        return
    if cur is not None and cur.chant:
        cur.rubrics.append(seg)
        state.current = None  # the next chant row after an interrupting rubric opens a new chant part
        return
    if _is_reference_text(seg) or len(seg) < 60:
        if not state.parts:
            part = state.begin("mass_reference", reference=True)
            part.en.append(seg)
        elif state.current is not None and state.current.key == "mass_reference":
            state.current.en.append(seg)
        else:
            state.parts[-1].rubrics.append(seg)
        return
    # a long unlabeled paragraph that is neither prayer nor reading is an English-only chant
    part = state.begin(_chant_slot(state), chant=True)
    part.en.append(seg)


def _split_inline_labels(text: str) -> List[str]:
    """Split run-in reference labels after an em-dash (`world\u2014 Gradual, ...`), tolerating OCR noise."""
    parts = re.split(r"\s*\u2014\s*", text)
    if len(parts) == 1:
        return [text]
    out = [parts[0]]
    canon = {"offertory": "Offert.", "gradual": "Gradual,", "communion": "Comm.", "gospel": "Gospel,", "epistle": "Epistle,",
             "lesson": "Lesson,", "secret": "Secret,", "tract": "Tract,", "introit": "Introit,", "preface": "Preface,"}
    for tail in parts[1:]:
        m = _LABEL_TOKEN_RE.match(tail)
        key = _label_of(m.group(1), 0.55) if m and m.group(2) else None
        if key is None and re.match(r"^[Oo0]/?[a-z]{1,3}t\b", tail):
            key = "offertory"
        if key and m:
            out.append(f"{canon.get(key, key.title() + ',')} {m.group(3)}".strip())
        else:
            out[-1] = f"{out[-1]}, {tail}"
    return out


def _is_prayer_like(text: str) -> bool:
    """Prayers end with a printed `Through ... &c.` formula (OCR tolerant)."""
    return len(text) > 70 and _is_prayer_closed([text]) and not _is_reference_text(text[:60])


# ----------------------------------------------------------------------------
# Text restoration
# ----------------------------------------------------------------------------

_DR_CHAPTER_CACHE: Dict[int, List[Tuple[str, str]]] = {}


def _dr_chapter_passages(corpus: aligner.ReferenceCorpus) -> List[Tuple[str, str]]:
    key = id(corpus)
    if key not in _DR_CHAPTER_CACHE:
        chapters: Dict[Tuple[str, int], List[Tuple[int, str]]] = {}
        for (osis, ch, v), txt in corpus.dr_verses.items():
            chapters.setdefault((osis, ch), []).append((v, txt))
        _DR_CHAPTER_CACHE[key] = [
            (f"douay-rheims:{o}.{c}", " ".join(t for _, t in sorted(vs))) for (o, c), vs in sorted(chapters.items())
        ]
    return _DR_CHAPTER_CACHE[key]


_CLOSER_RE = re.compile(
    r"\b(Through(?:\s+the\s+same)?|Who(?:\s+with\s+Thee)?\s+liveth(?:\s+and\s+reigneth)?)[\s,.\u2014-]*([^\sA-Za-z0-9]*(?:[A-Za-z0-9\u00ab\u00bb]{1,3}[-.]?){1,2}[^\sA-Za-z0-9]*)\.?(?=\s|$)"
)
_CLOSER_WORDS = {"our", "the", "him", "his", "her", "thy", "who", "and", "for", "this", "that", "all", "thee", "you", "them", "one", "god", "its", "may", "unto"}


def _normalize_closers(text: str) -> str:
    """Normalize OCR variants of the printed abbreviation `&c.` after `Through` and `Who liveth`."""

    def repl(m: re.Match[str]) -> str:
        tok = re.sub(r"[^A-Za-z]", "", m.group(2)).lower()
        if tok in _CLOSER_WORDS or (tok == "" and not re.search(r"\d", m.group(2))):
            return m.group(0)
        return f"{m.group(1)} &c."

    return _CLOSER_RE.sub(repl, text)


def _hygiene(text: str) -> str:
    """Drop isolated scan noise that survives correction (`!**`, stray asterisks and bullets)."""
    text = re.sub(r"[!*]{2,}", "", text)
    text = re.sub(r"(?<=\w)\*+(?=[\s,.;:!?]|$)", "", text)
    text = re.sub(r"(?:^|\s)\*+(?=\s|$)", " ", text)
    return re.sub(r"\s{2,}", " ", text).strip()


def _join_hyphenation(text: str) -> str:
    return re.sub(r"(?<=[a-z])-\s+(?=[a-z])", "", text)


class Restorer:
    """Bundle of reference data and correctors shared by all Masses of a run."""

    def __init__(self, repo_root: Path) -> None:
        self.corpus = aligner.ReferenceCorpus(repo_root)
        protected = missal_sancti_repairs.PROTECTED_WORDS | missal_sancti_summer_repairs.PROTECTED_WORDS
        en_protected = set(protected) | set(missal_lexicon.ENGLISH_EMBEDDED_LATIN_RUBRICS) | set(missal_lexicon.SANCTI_EMBEDDED_LATIN_RUBRICS)
        self.en_corrector = aligner.TokenCorrector(self.corpus.en_vocab, self.corpus.en_freq, self.corpus.en_bigrams, en_protected)
        self.la_corrector = aligner.TokenCorrector(self.corpus.la_vocab, self.corpus.la_freq, self.corpus.la_bigrams, protected)
        self.en_finder = aligner.PassageFinder(
            list(self.corpus.missal_en_passages) + _dr_chapter_passages(self.corpus), self.corpus.en_vocab
        )
        self.la_finder = aligner.PassageFinder(self.corpus.missal_la_passages, self.corpus.la_vocab)

    def restore_english(self, text: str, *, dr_targets: Sequence[str] = (), allow_passage: bool = True) -> str:
        text = missal_sancti_repairs.apply_phrase_errata(_normalize_closers(_join_hyphenation(text)))
        if dr_targets:
            ref = aligner.dr_reference_text(self.corpus, dr_targets)
            if ref:
                text, _, _ = aligner.restore_from_reference(text, ref, self.corpus.en_vocab)
        elif allow_passage:
            hit = self.en_finder.best(text)
            if hit is not None:
                text, _, _ = aligner.restore_from_reference(
                    text, hit[1], self.corpus.en_vocab, min_similarity=0.6, trust_gaps=False
                )
        text, _ = self.en_corrector.correct_text(text)
        return _hygiene(_normalize_closers(missal_sancti_repairs.apply_phrase_errata(text)))

    def restore_latin(self, text: str) -> str:
        text = missal_sancti_repairs.apply_phrase_errata(_join_hyphenation(text), latin=True)
        hit = self.la_finder.best(text, min_words=5)
        if hit is not None:
            text, _, _ = aligner.restore_from_reference(
                text, hit[1], self.corpus.la_vocab, min_similarity=0.6, trust_gaps=False
            )
        text, _ = self.la_corrector.correct_text(text)
        return _hygiene(missal_sancti_repairs.apply_phrase_errata(text, latin=True))


def _join_lines(lines: Sequence[str]) -> str:
    out = ""
    for ln in lines:
        ln = ln.strip()
        if not ln:
            continue
        out = out[:-1] + ln if out.endswith("-") and ln[:1].islower() else f"{out} {ln}".strip()
    return out


def _dr_targets(citations: Sequence[Dict[str, Any]]) -> List[str]:
    out: List[str] = []
    for c in citations:
        ts = c.get("targets") or ([c.get("target")] if c.get("target") else [])
        out.extend(str(t) for t in ts if str(t).startswith("douay-rheims:"))
    return out


def _split_rubric_tail(text: str) -> Tuple[str, List[str]]:
    """Move trailing commemoration rubrics such as `Comm. of Advent.` out of prayer text."""
    m = _RUBRIC_TAIL_RE.search(text)
    if m and m.start() > 40:
        return text[: m.start()].rstrip(), [text[m.start():].strip(" ()")]
    return text, []


def _finish_punct(text: str) -> str:
    text = text.strip().rstrip(",;")
    if text and not re.search(r"[.!?:;)\"'\u201d\u2019]$", text):
        text += "."
    return text


def _override(local_id: str, suffix: str = "") -> Optional[str]:
    if _is_summer_autumn_id(local_id):
        return missal_sancti_summer_repairs.full_text_override(f"{local_id}{suffix}")
    return missal_sancti_repairs.full_text_override(f"{local_id}{suffix}")


def parts_to_nodes(
    spec: missal_sancti_spec.SanctiMassSpec,
    parts: Sequence[_Part],
    restorer: Restorer,
    citation_parser: Any,
    valid_dr_nodes: Set[str],
    build_node_fn: Callable[..., Dict[str, Any]],
) -> List[Dict[str, Any]]:
    nodes: List[Dict[str, Any]] = []
    for part in parts:
        local_id = f"{spec.mass_id}.{part.key}"
        raw_en = _join_lines(part.en)
        rubrics = [missal_sancti_repairs.apply_phrase_errata(r) for r in part.rubrics]
        cue_sources = [missal_sancti_repairs.normalize_cue(c) for c in part.cues]
        base = re.sub(r"_\d+$", "", part.key)
        title = part.title
        latin_text: Optional[str] = None
        incipit: Optional[str] = None
        notes: List[str] = []
        citations: List[Dict[str, Any]] = []
        if _has_rubric_override(local_id):
            rubrics = _rubric_override(local_id)
        if part.manual and not part.reading:
            if part.reference and part.key != "mass_reference":
                title = f"{title} (Reference)"
            text = _override(local_id) or raw_en
            if part.reference:
                cue_clauses = [
                    missal_sancti_repairs.normalize_cue(cl.strip())
                    for cl in re.split(r"[;]", text)
                    if cl.strip()
                ]
                scripture_refs = [
                    missal_sancti_repairs.normalize_cue(f"{re.sub(r'^Wisdom\b', 'Wisd.', m.group(1))}.")
                    for m in re.finditer(
                        r"\b((?:[12]\s*)?(?:Matt|Mark|Luke|John|Acts|Rom|Cor|Gal|Eph|Phil|Col|Thess|Tim|Titus|Heb|Jas|Pet(?:er)?|Ecclus|Prov|Wisd?(?:om)?|Cant|Isa|Ezech|Jer|Apoc)\.?[ \t]+\d{1,3})\b",
                        text,
                    )
                ]
                sources = [missal_sancti_repairs.normalize_cue(text)] + cue_clauses + scripture_refs + cue_sources
            else:
                sources = ()
            la_raw = _override(local_id, "#la") or _join_lines(part.la)
            if la_raw:
                latin_text = la_raw
                if part.poetry:
                    incipit = "Stabat Mater dolorosa" if part.key == "sequence_01" else None
                else:
                    incipit = mtp.extract_latin_incipit(latin_text)
        elif part.reference:
            if part.key != "mass_reference":
                title = f"{title} (Reference)"
            text = _override(local_id) or restorer.restore_english(raw_en, allow_passage=False)
            text = _finish_punct(_node_errata(local_id, text))
            sources = [missal_sancti_repairs.normalize_cue(text)] + cue_sources
        elif part.reading:
            if part.manual and raw_en.startswith("dr:"):
                cue_text = raw_en[3:].strip()
                probe = build_node_fn(
                    local_id=local_id, mass_id=spec.mass_id, title=title, text=cue_text, citation_parser=citation_parser,
                    valid_dr_nodes=valid_dr_nodes, citation_sources=[cue_text],
                )
                citations = list(probe.get("citations", []))
                dr_tgts = _dr_targets(citations)
                exact_parts: List[str] = []
                for tgt in dr_tgts:
                    parts_t = tgt.split(":", 1)[1].split(".")
                    if len(parts_t) == 3 and parts_t[1].isdigit() and parts_t[2].isdigit():
                        vtxt = restorer.corpus.dr_verses.get((parts_t[0], int(parts_t[1]), int(parts_t[2])))
                        if vtxt:
                            exact_parts.append(vtxt)
                text = " ".join(exact_parts) if exact_parts else aligner.dr_reference_text(restorer.corpus, dr_tgts, pad=0)
                text = _finish_punct(_node_errata(local_id, text))
                dr_labels = [str(c["label"]) for c in citations if str(c.get("target", "")).startswith("douay-rheims:") and c.get("label")]
                if dr_labels:
                    notes = [f"{title}: {'; '.join(dr_labels)}"]
                sources = ()
            else:
                sources = cue_sources + [raw_en[:200]]
                probe = build_node_fn(
                    local_id=local_id, mass_id=spec.mass_id, title=title, text=raw_en, citation_parser=citation_parser,
                    valid_dr_nodes=valid_dr_nodes, citation_sources=sources,
                )
                aligned = mtp._align_reading_citations_with_douay_rheims(
                    part_key=base, eng_text=probe["text"], cues=[" ".join(cue_sources)],
                    existing_cits=list(probe.get("citations", [])), valid_dr_nodes=valid_dr_nodes,
                )
                citations = list(aligned or probe.get("citations", []))
                text = restorer.restore_english(raw_en, dr_targets=_dr_targets(citations))
                text = _finish_punct(_node_errata(local_id, text))
                dr_labels = [str(c["label"]) for c in citations if str(c.get("target", "")).startswith("douay-rheims:") and c.get("label")]
                if dr_labels:
                    notes = [f"{title}: {'; '.join(dr_labels)}"]
                sources = ()
        elif part.chant:
            text = _override(local_id) or (restorer.restore_english(raw_en) if raw_en else "")
            text = _finish_punct(_node_errata(local_id, text)) if text else ""
            la_raw = _join_lines(part.la)
            if la_raw or _override(local_id, "#la"):
                latin_text = _override(local_id, "#la") or restorer.restore_latin(la_raw)
                latin_text = _node_errata(f"{local_id}#la", latin_text)
                incipit = mtp.extract_latin_incipit(latin_text)
            sources = ()
        else:
            text = _override(local_id) or restorer.restore_english(raw_en)
            text, tail = _split_rubric_tail(text)
            rubrics = rubrics + tail
            text = _finish_punct(_node_errata(local_id, text))
            sources = ()
        node = build_node_fn(
            local_id=local_id, mass_id=spec.mass_id, title=title, text=text, latin_text=latin_text,
            latin_incipit=incipit, rubrics=rubrics, notes=notes or None,
            poetry=part.poetry, stanza_start=part.stanza_start,
            citation_parser=citation_parser,
            valid_dr_nodes=valid_dr_nodes, citation_sources=sources,
        )
        if citations:
            node["citations"] = citations
        elif (local_id.startswith("sancti.05_") or _is_summer_autumn_id(local_id)) and node.get("citations"):
            filtered = [
                c for c in node["citations"]
                if not (
                    str(c.get("target", "")).startswith("douay-rheims:")
                    and c.get("raw")
                    and re.search(rf"{re.escape(str(c['raw']))}\s*,\s*(?:Pope|King|German|Bishop|Emperor)\b", text)
                )
            ]
            if filtered:
                node["citations"] = filtered
            else:
                node.pop("citations", None)
        nodes.append(node)
    return nodes


def _manual_part(
    key: str,
    kind: str,
    en: str,
    la: str,
    rubrics: Sequence[str],
    *,
    mass_id: str = "",
) -> _Part:
    base = re.sub(r"_\d+$", "", key)
    n = re.search(r"_(\d+)$", key)
    is_seq = base == "sequence" and mass_id == "sancti.09_15_seven_sorrows_bvm"
    if is_seq:
        stanza_no = int(n.group(1)) if n else 1
        title = f"Sequence: Stabat Mater dolorosa (Stanza {stanza_no})"
        en = en.replace(" // ", "\n")
        la = la.replace(" // ", "\n")
    else:
        title = _TITLES.get(base, base.replace("_", " ").title())
        if n and int(n.group(1)) > 1:
            title = f"{title} ({int(n.group(1))})"
    return _Part(
        key=key, title=title, chant=kind == "chant", reading=kind == "reading", reference=kind == "ref",
        en=[en] if en else [], la=[la] if la else [], rubrics=list(rubrics), manual=True,
        poetry=is_seq, stanza_start=is_seq,
    )


def parse_sancti_mass(
    spec: missal_sancti_spec.SanctiMassSpec,
    raw_pages: Sequence[str],
    restorer: Restorer,
    citation_parser: Any,
    valid_dr_nodes: Set[str],
    build_node_fn: Callable[..., Dict[str, Any]],
) -> List[Dict[str, Any]]:
    manual = _manual_parts(spec.mass_id)
    if manual:
        parts = [_manual_part(*m, mass_id=spec.mass_id) for m in manual]
    else:
        parts = [p for p in segment_mass(spec, raw_pages) if p.en or p.la or p.rubrics]
    nodes = parts_to_nodes(spec, parts, restorer, citation_parser, valid_dr_nodes, build_node_fn)
    if spec.notes and nodes:
        existing = list(nodes[0].get("notes") or [])
        existing.extend(n for n in spec.notes if n not in existing)
        nodes[0]["notes"] = existing
    return nodes


def build_sancti_division(
    specs: Sequence[missal_sancti_spec.SanctiMassSpec],
    raw_pages: Sequence[str],
    citation_parser: Any,
    valid_dr_nodes: Set[str],
    work_slug: str,
    work_title: str,
    division_title: str,
    division_file_id: str,
    build_node_fn: Callable[..., Dict[str, Any]],
    repo_root: Path,
) -> Dict[str, Any]:
    restorer = Restorer(repo_root)
    all_nodes: List[Dict[str, Any]] = []
    mass_index: List[Dict[str, Any]] = []
    for spec in specs:
        nodes = parse_sancti_mass(spec, raw_pages, restorer, citation_parser, valid_dr_nodes, build_node_fn)
        all_nodes.extend(nodes)
        incipit = next((str(n["latin_incipit"]) for n in nodes if n.get("latin_incipit")), "")
        entry: Dict[str, Any] = {
            "mass_id": spec.mass_id,
            "mass_title": spec.mass_title,
            "division": "sancti",
            "division_title": division_title,
            "season": "sancti",
            "feast_date": spec.feast_date,
            "liturgical_color": spec.liturgical_color,
        }
        if incipit:
            entry["latin_incipit"] = incipit
        if spec.liturgical_rank:
            entry["liturgical_rank"] = spec.liturgical_rank
        if spec.roman_station:
            entry["roman_station"] = spec.roman_station
        if nodes:
            entry["start_node"] = nodes[0]["id"]
            entry["node_count"] = len(nodes)
        mass_index.append(entry)
    return {
        "schema_version": "1.0.0",
        "work": work_slug,
        "work_title": work_title,
        "division": "sancti",
        "division_title": division_title,
        "section_id": division_file_id,
        "source_edition": "The Roman Missal Adapted to the Use of the Laity (Westminster 1913/1920 Edition)",
        "mass_index": mass_index,
        "nodes": all_nodes,
    }


# ----------------------------------------------------------------------------
# Intra-Missal cross references
# ----------------------------------------------------------------------------

def _normalize_sancti_preface_target(context: str) -> Optional[str]:
    low = context.lower()
    m_num = re.search(r"\bno\.?\s*(\d{1,2})\b", low)
    if m_num:
        num = int(m_num.group(1))
        if num in cvs.ORDO_PREFACE_NUM_TO_NODE:
            return cvs.ORDO_PREFACE_NUM_TO_NODE[num]
    if "b.v.m" in low or "b. v. m." in low or "virgin" in low or "immaculate" in low or "espousal" in low or "mary" in low or "lourdes" in low or "expectation" in low:
        return cvs.ORDO_PREFACE_NUM_TO_NODE[10]
    if "nativity" in low:
        return cvs.ORDO_PREFACE_NUM_TO_NODE[3]
    if "epiphany" in low:
        return cvs.ORDO_PREFACE_NUM_TO_NODE[4]
    if "lent" in low:
        return cvs.ORDO_PREFACE_NUM_TO_NODE[5]
    if "cross" in low:
        return cvs.ORDO_PREFACE_NUM_TO_NODE[6]
    if "easter" in low:
        return cvs.ORDO_PREFACE_NUM_TO_NODE[7]
    if "ascension" in low:
        return cvs.ORDO_PREFACE_NUM_TO_NODE[8]
    if "pentecost" in low or "whitsun" in low or "holy ghost" in low:
        return cvs.ORDO_PREFACE_NUM_TO_NODE[9]
    if "apostle" in low:
        return cvs.ORDO_PREFACE_NUM_TO_NODE[11]
    if "joseph" in low:
        return cvs.ORDO_PREFACE_NUM_TO_NODE[12]
    if "common" in low:
        return cvs.ORDO_PREFACE_NUM_TO_NODE[2]
    return None


def _match_sancti_specific_part(context: str, target_mass: str) -> Optional[str]:
    low = context.lower()
    if "introit" in low:
        return f"roman-missal:{target_mass}.introit"
    if "gradual" in low:
        return f"roman-missal:{target_mass}.gradual"
    if "tract" in low:
        return f"roman-missal:{target_mass}.tract"
    if "epistle" in low or "lesson" in low:
        return f"roman-missal:{target_mass}.epistle"
    if "gospel" in low:
        return f"roman-missal:{target_mass}.gospel"
    if "offert" in low:
        return f"roman-missal:{target_mass}.offertory"
    if "secret" in low and "post" not in low:
        return f"roman-missal:{target_mass}.secret"
    if "p. com" in low or "post-comm" in low or "postcomm" in low:
        return f"roman-missal:{target_mass}.postcommunion"
    if re.search(r"\bcomm(?:union|\.)\b", low) and "commem" not in low:
        return f"roman-missal:{target_mass}.communion"
    if "collect" in low or "prayer" in low or "commem" in low:
        return f"roman-missal:{target_mass}.collect"
    return None


def resolve_sancti_cross_references(
    payload: Dict[str, Any],
    all_node_targets: Set[str],
    all_mass_first_nodes: Dict[str, str],
) -> None:
    """Resolve printed Sanctoral intra-work cross-references against `all_node_targets`."""
    for node in payload.get("nodes", []):
        nid = str(node.get("id") or "")
        text_parts = [str(node.get("title") or ""), str(node.get("text") or "")]
        for rb in node.get("rubrics", ()) or ():
            text_parts.append(str(rb))
        for nt in node.get("notes", ()) or ():
            if "sibling scan" in str(nt).lower():
                continue
            text_parts.append(str(nt))
        combined = " \n ".join(text_parts)

        existing: List[Dict[str, str]] = list(node.get("citations") or [])
        seen: Set[str] = {str(c.get("target") or "") for c in existing if c.get("target")}

        def _add(target: str, label: str) -> None:
            if not target or target == nid or target not in all_node_targets or target in seen:
                return
            seen.add(target)
            existing.append({"target": target, "label": label})

        for m in re.finditer(
            r"\bPreface\b(?:[^;\n.?!]|\.(?=\s*(?:V\.|M\.|No\.|\d|p\.|pp\.)|[A-Z]\.))*(?:\b(?:No\.?|page|p\.)\s*[0-9IVX]+(?:,\s*(?:page|p\.)\s*\d+)?)?",
            combined,
            re.IGNORECASE,
        ):
            pref_tgt = _normalize_sancti_preface_target(m.group(0))
            if pref_tgt:
                _add(pref_tgt, m.group(0).strip(" .,;:"))

        page_pat = re.compile(r"\bp(?:ages?|p\.)?\.?\s*(\d{1,3}[a-dA-D]?)\b", re.IGNORECASE)
        for m in page_pat.finditer(combined):
            pkey = m.group(1).lower()
            raw_before = combined[max(0, m.start() - 75) : m.start()]
            raw_after = combined[m.end() : m.end() + 20]
            if ";" in raw_before:
                raw_before = raw_before.rsplit(";", 1)[1]
            if ";" in raw_after:
                raw_after = raw_after.split(";", 1)[0]
            prefix_ctx = (raw_before + m.group(0) + raw_after).strip()
            num_m = re.match(r"^(\d+)", pkey)
            if not num_m:
                continue
            pnum = int(num_m.group(1))
            if re.search(r"Supplement|Appendix", prefix_ctx, re.IGNORECASE):
                continue

            if 1 <= pnum <= 32:
                low_pctx = prefix_ctx.lower()
                if pnum >= 14 and "preface" in low_pctx:
                    pref_slice = prefix_ctx[low_pctx.rfind("preface"):]
                    pref_tgt = _normalize_sancti_preface_target(pref_slice)
                    if pref_tgt:
                        _add(pref_tgt, f"Ordinary of the Mass p. {m.group(1)}")
                        continue
                if pnum == 18 and "secret" in low_pctx and "preface" not in low_pctx:
                    ordo_sec = "roman-missal:ordo.offertory.06_additional_secrets"
                    if ordo_sec in all_node_targets:
                        _add(ordo_sec, f"Ordinary of the Mass p. {m.group(1)}")
                        continue
                ordo_tgt = cvs.resolve_ordo_page_target(pnum, context=prefix_ctx)
                if ordo_tgt:
                    _add(ordo_tgt, f"Ordinary of the Mass p. {m.group(1)}")
            elif 33 <= pnum <= 285:
                if nid.startswith("roman-missal:sancti.04_"):
                    low_t = prefix_ctx.lower()
                    if pkey == "192" and ("amen, amen" in low_t or "weep" in low_t) and "roman-missal:easter_3.gospel" in all_node_targets:
                        _add("roman-missal:easter_3.gospel", f"Proper of the Season p. {m.group(1)}")
                        continue
                    if pkey == "198" and ("rogation" in low_t or "litany" in low_t) and "roman-missal:rogation_days.intro" in all_node_targets:
                        _add("roman-missal:rogation_days.intro", f"Proper of the Season p. {m.group(1)}")
                        continue
                if nid.startswith("roman-missal:sancti.05_") and pkey == "59" and "dec. 27" in prefix_ctx.lower() and "roman-missal:st_john_evangelist.intro" in all_node_targets:
                    _add("roman-missal:st_john_evangelist.intro", f"Proper of the Season p. {m.group(1)}")
                    continue
                if nid.startswith("roman-missal:sancti.06_") and pkey == "235" and "i reckon" in prefix_ctx.lower() and "roman-missal:pentecost_4.epistle" in all_node_targets:
                    _add("roman-missal:pentecost_4.epistle", f"Proper of the Season p. {m.group(1)}")
                    continue
                if _is_summer_autumn_id(nid):
                    low_t = prefix_ctx.lower()
                    sa_temp_map: Tuple[Tuple[str, bool, str], ...] = (
                        ("57", "dec. 26" in low_t, "roman-missal:st_stephen.intro"),
                        ("63", "heb. 5" in low_t or "high-priest" in low_t or "high priest" in low_t, "roman-missal:st_thomas_of_canterbury.epistle"),
                        ("64", "john 10" in low_t or "good shepherd" in low_t, "roman-missal:st_thomas_of_canterbury.gospel"),
                        ("94", "1 cor. 13" in low_t or "if i speak" in low_t, "roman-missal:quinquagesima.epistle"),
                        ("95", "knowledge be destroyed" in low_t or "6th line" in low_t, "roman-missal:quinquagesima.epistle"),
                        ("98", "vinegar" in low_t or "gospel" in low_t, "roman-missal:sexagesima_friday_passion.gospel"),
                        ("104", "exhibit" in low_t or "epistle" in low_t or "2 cor. 6" in low_t, "roman-missal:lent_1_sunday.epistle"),
                        ("110", "john 5" in low_t, "roman-missal:lent_1_ember_friday.gospel"),
                        ("116", "jesus took" in low_t or "gospel" in low_t, "roman-missal:lent_2_sunday.gospel"),
                        ("124", "passion sunday" in low_t or "heb. 9" in low_t, "roman-missal:passion_sunday.epistle"),
                        ("135", "let this mind" in low_t or "epistle" in low_t, "roman-missal:palm_sunday.epistle"),
                        ("200", "unto every one of us" in low_t or "epistle" in low_t, "roman-missal:ascension_vigil.intro"),
                        ("214", "acts 5" in low_t or "by the hands" in low_t, "roman-missal:pentecost_ember_wednesday.lesson_02"),
                        ("229", "wonder not" in low_t or "epistle" in low_t, "roman-missal:pentecost_2.epistle"),
                        ("235", "4th sunday" in low_t or "epistle" in low_t, "roman-missal:pentecost_4.epistle"),
                        ("255", "matt. 6" in low_t or "14th sunday" in low_t, "roman-missal:pentecost_14.gospel"),
                        ("273", "matt. 22" in low_t or "19th sunday" in low_t, "roman-missal:pentecost_19.gospel"),
                        ("281", "23rd sunday" in low_t or "epistle" in low_t, "roman-missal:pentecost_23.epistle"),
                    )
                    matched_sat = next((tgt for pk, cond, tgt in sa_temp_map if pkey == pk and cond and tgt in all_node_targets), None)
                    if matched_sat:
                        _add(matched_sat, f"Proper of the Season p. {m.group(1)}")
                        continue
                t_mass = mts.resolve_book_page_to_mass(pkey, context=prefix_ctx)
                if t_mass:
                    cand = _match_sancti_specific_part(prefix_ctx, t_mass)
                    if cand and cand in all_node_targets:
                        _add(cand, f"Proper of the Season p. {m.group(1)}")
                    elif t_mass in all_mass_first_nodes:
                        _add(all_mass_first_nodes[t_mass], f"Proper of the Season p. {m.group(1)}")
            elif 286 <= pnum <= 377:
                if pkey == "331" and "luke 12" in prefix_ctx.lower() and "roman-missal:commune.confessor_not_bishop_1.gospel" in all_node_targets:
                    _add("roman-missal:commune.confessor_not_bishop_1.gospel", f"Roman Missal p. {m.group(1)}")
                    continue
                if nid.startswith("roman-missal:sancti.03_"):
                    if pkey == "323" and "statuit" in prefix_ctx.lower() and "roman-missal:commune.confessor_bishop_1.introit" in all_node_targets:
                        _add("roman-missal:commune.confessor_bishop_1.introit", f"Roman Missal p. {m.group(1)}")
                        continue
                    if pkey == "327" and "in medio" in prefix_ctx.lower() and "roman-missal:commune.doctors.introit" in all_node_targets:
                        _add("roman-missal:commune.doctors.introit", f"Roman Missal p. {m.group(1)}")
                        continue
                    if pkey == "331" and "os justi" in prefix_ctx.lower() and "roman-missal:commune.confessor_not_bishop_1.introit" in all_node_targets:
                        _add("roman-missal:commune.confessor_not_bishop_1.introit", f"Roman Missal p. {m.group(1)}")
                        continue
                    if pkey == "347" and node.get("mass_id") == "sancti.03_06_sts_perpetua_and_felicitas" and "roman-missal:commune.holy_woman_martyr_not_virgin.introit" in all_node_targets:
                        _add("roman-missal:commune.holy_woman_martyr_not_virgin.introit", f"Roman Missal p. {m.group(1)}")
                        continue
                if nid.startswith("roman-missal:sancti.04_"):
                    low_ctx = prefix_ctx.lower()
                    apr_map: Tuple[Tuple[str, bool, str], ...] = (
                        ("295", "mihi autem" in low_ctx, "roman-missal:commune.apostles.introit"),
                        ("302", "in virtute" in low_ctx, "roman-missal:commune.one_martyr_not_bishop_1.introit"),
                        ("304", "laetabitur" in low_ctx, "roman-missal:commune.one_martyr_not_bishop_2.introit"),
                        ("305", "mindful" in low_ctx, "roman-missal:commune.one_martyr_not_bishop_2.epistle"),
                        ("307", "mart" in low_ctx or "secret" in low_ctx, "roman-missal:commune.one_martyr_easter.secret_1"),
                        ("308", "sancti tui" in low_ctx, "roman-missal:commune.many_martyrs_easter.introit"),
                        ("309", "intret" in low_ctx, "roman-missal:commune.many_martyrs_1.introit"),
                        ("318", "apoc" in low_ctx or "no. 7" in low_ctx, "roman-missal:commune.many_martyrs_supplements.lesson_7"),
                        ("321", "no. 4" in low_ctx or "gospel" in low_ctx, "roman-missal:commune.many_martyrs_supplements.gospel_4"),
                        ("326", "sacerdotes" in low_ctx, "roman-missal:commune.confessor_bishop_2.collect"),
                        ("327", "in medio" in low_ctx, "roman-missal:commune.doctors.introit"),
                        ("328", "no. 1" in low_ctx or "just shall give" in low_ctx, "roman-missal:commune.doctors.lesson_1"),
                        ("329", "no. 1" in low_ctx or "os justi" in low_ctx, "roman-missal:commune.doctors.gradual_1"),
                        ("330", "no. 4" in low_ctx or "easter" in low_ctx, "roman-missal:commune.doctors.alleluia"),
                        ("331", "os justi" in low_ctx, "roman-missal:commune.confessor_not_bishop_1.introit"),
                        ("334", "gain" in low_ctx or "epistle" in low_ctx, "roman-missal:commune.confessor_not_bishop_1.epistle_2"),
                        ("335", "justus ut palma" in low_ctx, "roman-missal:commune.confessor_not_bishop_2.introit"),
                        ("344", "dilexisti" in low_ctx, "roman-missal:commune.virgin_not_martyr_1.introit"),
                    )
                    matched_apr = next((tgt for pk, cond, tgt in apr_map if pkey == pk and cond and tgt in all_node_targets), None)
                    if matched_apr:
                        _add(matched_apr, f"Roman Missal p. {m.group(1)}")
                        continue
                if nid.startswith("roman-missal:sancti.05_"):
                    low_ctx = prefix_ctx.lower()
                    is_may24 = node.get("mass_id") == "sancti.05_24_our_lady_help_of_christians"
                    is_may26 = node.get("mass_id") == "sancti.05_26_st_philip_neri"
                    if pkey == "290" and is_may24 and "salve" in low_ctx:
                        for tgt in (
                            "roman-missal:commune.bvm_pentecost_to_advent.introit",
                            "roman-missal:commune.bvm_pentecost_to_advent.collect_help_of_christians",
                            "roman-missal:commune.bvm_pentecost_to_advent.secret_help_of_christians",
                            "roman-missal:commune.bvm_pentecost_to_advent.postcommunion_help_of_christians",
                        ):
                            _add(tgt, f"Roman Missal p. {m.group(1)}")
                        continue
                    if pkey == "322" and "no. 1" in low_ctx and "no. 2" in low_ctx:
                        for tgt in (
                            "roman-missal:commune.many_martyrs_supplements.offertory_1",
                            "roman-missal:commune.many_martyrs_supplements.communion_2",
                        ):
                            _add(tgt, f"Roman Missal p. {m.group(1)}")
                        continue
                    may_map: Tuple[Tuple[str, bool, str], ...] = (
                        ("290", "virga jesse" in low_ctx, "roman-missal:commune.bvm_easter_to_pentecost.alleluia"),
                        ("295", "constitues" in low_ctx, "roman-missal:commune.apostles.gradual_1"),
                        ("300", is_may26 and "comm." in low_ctx, "roman-missal:commune.one_martyr_bishop_1.secret"),
                        ("301", is_may26 and "commem" in low_ctx, "roman-missal:commune.one_martyr_bishop_1.postcommunion"),
                        ("306", "just shall stand" in low_ctx, "roman-missal:commune.one_martyr_easter.lesson"),
                        ("307", "confitebuntur" in low_ctx, "roman-missal:commune.one_martyr_easter.offertory"),
                        ("308", "sancti tui" in low_ctx, "roman-missal:commune.many_martyrs_easter.introit"),
                        ("309", "gaudete" in low_ctx, "roman-missal:commune.many_martyrs_easter.communion"),
                        ("310", "gloriosus" in low_ctx, "roman-missal:commune.many_martyrs_1.gradual"),
                        ("312", "sapientiam" in low_ctx, "roman-missal:commune.many_martyrs_2.introit"),
                        ("313", "salus" in low_ctx, "roman-missal:commune.many_martyrs_3.introit"),
                        ("318", "apoc" in low_ctx or "no. 7" in low_ctx, "roman-missal:commune.many_martyrs_supplements.lesson_7"),
                        ("318", "no. 6" in low_ctx, "roman-missal:commune.many_martyrs_supplements.epistle_6"),
                        ("323", "statuit" in low_ctx, "roman-missal:commune.confessor_bishop_1.introit"),
                        ("325", "sacerdotes" in low_ctx, "roman-missal:commune.confessor_bishop_2.introit"),
                        ("326", "graciously hearken" in low_ctx, "roman-missal:commune.confessor_bishop_2.collect"),
                        ("327", "in medio" in low_ctx, "roman-missal:commune.doctors.introit"),
                        ("327", "may the yearly" in low_ctx, "roman-missal:commune.confessor_bishop_2.secret"),
                        ("327", "rewarder" in low_ctx, "roman-missal:commune.confessor_bishop_2.postcommunion"),
                        ("327", "matt. 24" in low_ctx, "roman-missal:commune.confessor_bishop_2.gospel"),
                        ("328", "no. 1" in low_ctx or "just shall give" in low_ctx, "roman-missal:commune.doctors.lesson_1"),
                        ("328", "no. 2" in low_ctx or "i desired" in low_ctx, "roman-missal:commune.doctors.lesson_2"),
                        ("329", "no. 2" in low_ctx or "ecce sacerdos" in low_ctx, "roman-missal:commune.doctors.gradual_2"),
                        ("331", "os justi" in low_ctx, "roman-missal:commune.confessor_not_bishop_1.introit"),
                        ("333", "luke 12" in low_ctx or "let your loins" in low_ctx, "roman-missal:commune.confessor_not_bishop_1.gospel"),
                        ("344", "dilexisti" in low_ctx, "roman-missal:commune.virgin_not_martyr_1.introit"),
                        ("346", "vultum" in low_ctx, "roman-missal:commune.virgin_not_martyr_2.introit"),
                        ("348", "cognovi" in low_ctx, "roman-missal:commune.holy_woman_not_martyr.introit"),
                        ("350", "1 tim" in low_ctx or "epistle" in low_ctx, "roman-missal:commune.holy_woman_not_martyr.epistle_2"),
                    )
                    matched_may = next((tgt for pk, cond, tgt in may_map if pkey == pk and cond and tgt in all_node_targets), None)
                    if matched_may:
                        _add(matched_may, f"Roman Missal p. {m.group(1)}")
                        continue
                if nid.startswith("roman-missal:sancti.06_"):
                    low_ctx = prefix_ctx.lower()
                    jun_map: Tuple[Tuple[str, bool, str], ...] = (
                        ("295", "mihi autem" in low_ctx, "roman-missal:commune.apostles.introit"),
                        ("296", "in omnem" in low_ctx or "no. 3" in low_ctx, "roman-missal:commune.apostles.gradual_3"),
                        ("297", "constitues" in low_ctx or "no. 3" in low_ctx, "roman-missal:commune.apostles.offertory_3"),
                        ("297", "unto me indeed" in low_ctx or "no. 1" in low_ctx, "roman-missal:commune.apostles.offertory_1"),
                        ("298", "vos qui secuti" in low_ctx, "roman-missal:commune.apostles.communion"),
                        ("298", "statuit" in low_ctx, "roman-missal:commune.one_martyr_bishop_1.introit"),
                        ("299", "luke 14" in low_ctx, "roman-missal:commune.one_martyr_bishop_1.gospel"),
                        ("300", "veritas" in low_ctx, "roman-missal:commune.one_martyr_bishop_1.offertory"),
                        ("321", "fidelis" in low_ctx, "roman-missal:commune.confessor_bishop_1.communion"),
                        ("309", "intret" in low_ctx, "roman-missal:commune.many_martyrs_1.introit"),
                        ("310", "wisd. 3" in low_ctx, "roman-missal:commune.many_martyrs_1.lesson"),
                        ("310", "gloriosus" in low_ctx, "roman-missal:commune.many_martyrs_1.gradual"),
                        ("311", "luke 21" in low_ctx, "roman-missal:commune.many_martyrs_1.gospel"),
                        ("312", "sapientiam" in low_ctx, "roman-missal:commune.many_martyrs_2.introit"),
                        ("312", "wisd. 5" in low_ctx, "roman-missal:commune.many_martyrs_2.lesson"),
                        ("313", "salus" in low_ctx, "roman-missal:commune.many_martyrs_3.introit"),
                        ("313", "luke 6" in low_ctx, "roman-missal:commune.many_martyrs_2.gospel"),
                        ("314", "clamaverunt" in low_ctx, "roman-missal:commune.many_martyrs_3.gradual"),
                        ("314", "salus" in low_ctx, "roman-missal:commune.many_martyrs_3.collect"),
                        ("314", "heb. 10" in low_ctx, "roman-missal:commune.many_martyrs_3.epistle"),
                        ("314", "matt. 24" in low_ctx, "roman-missal:commune.many_martyrs_3.gospel"),
                        ("316", "no. 2" in low_ctx or "multae" in low_ctx, "roman-missal:commune.many_martyrs_supplements.introit_2"),
                        ("316", "no. 3" in low_ctx or "loquetur" in low_ctx, "roman-missal:commune.many_martyrs_supplements.introit_3"),
                        ("316", "no. 5" in low_ctx or "clamaverunt" in low_ctx, "roman-missal:commune.many_martyrs_supplements.introit_5"),
                        ("317", "no. 3" in low_ctx or "rom. 5" in low_ctx, "roman-missal:commune.many_martyrs_supplements.epistle_3"),
                        ("318", "no. 6" in low_ctx, "roman-missal:commune.many_martyrs_supplements.epistle_6"),
                        ("319", "no. 3" in low_ctx or "no. 8" in low_ctx or "these are men" in low_ctx, "roman-missal:commune.many_martyrs_supplements.lesson_8"),
                        ("319", "no. 2" in low_ctx or "justorum" in low_ctx, "roman-missal:commune.many_martyrs_supplements.gradual_2"),
                        ("320", "no. 3" in low_ctx or "confitebuntur" in low_ctx, "roman-missal:commune.many_martyrs_supplements.gradual_3"),
                        ("320", "no. 4" in low_ctx or "exultabunt" in low_ctx, "roman-missal:commune.many_martyrs_supplements.gradual_4"),
                        ("320", "no. 5" in low_ctx, "roman-missal:commune.many_martyrs_supplements.gradual_5"),
                        ("321", "matt. 11" in low_ctx, "roman-missal:commune.many_martyrs_supplements.gospel_1"),
                        ("321", "luke 11" in low_ctx, "roman-missal:commune.many_martyrs_supplements.gospel_2"),
                        ("321", "luke 10" in low_ctx, "roman-missal:commune.many_martyrs_supplements.gospel_3"),
                        ("321", "luke 12" in low_ctx, "roman-missal:commune.many_martyrs_supplements.gospel_4"),
                        ("322", "anima nostra" in low_ctx or "no. 1" in low_ctx, "roman-missal:commune.many_martyrs_supplements.offertory_1"),
                        ("322", "laetamini" in low_ctx or "offert., no 2" in low_ctx or "offert., no. 2" in low_ctx, "roman-missal:commune.many_martyrs_supplements.offertory_2"),
                        ("322", "mirabilis" in low_ctx or "no. 3" in low_ctx, "roman-missal:commune.many_martyrs_supplements.offertory_3"),
                        ("322", "no. 4" in low_ctx and "offert" in low_ctx, "roman-missal:commune.many_martyrs_supplements.offertory_4"),
                        ("322", "gloriabuntur" in low_ctx or "no. 5" in low_ctx, "roman-missal:commune.many_martyrs_supplements.offertory_5"),
                        ("322", "comm., no. 2" in low_ctx, "roman-missal:commune.many_martyrs_supplements.communion_2"),
                        ("322", "ego vos" in low_ctx or "comm., no. 4" in low_ctx, "roman-missal:commune.many_martyrs_supplements.communion_4"),
                        ("323", "justorum" in low_ctx or "no. 5" in low_ctx, "roman-missal:commune.many_martyrs_supplements.communion_5"),
                        ("323", "posuerunt" in low_ctx or "no. 6" in low_ctx, "roman-missal:commune.many_martyrs_supplements.communion_6"),
                        ("323", "et si coram" in low_ctx or "no. 8" in low_ctx, "roman-missal:commune.many_martyrs_supplements.communion_8"),
                        ("323", "statuit" in low_ctx, "roman-missal:commune.confessor_bishop_1.introit"),
                        ("324", "matt. 25" in low_ctx or "a man going" in low_ctx, "roman-missal:commune.confessor_bishop_1.gospel"),
                        ("325", "sacerdotes" in low_ctx, "roman-missal:commune.confessor_bishop_2.introit"),
                        ("326", "graciously hearken" in low_ctx, "roman-missal:commune.confessor_bishop_2.collect"),
                        ("327", "in medio" in low_ctx, "roman-missal:commune.doctors.introit"),
                        ("328", "no. 3" in low_ctx or "2 tim. 4" in low_ctx, "roman-missal:commune.doctors.epistle_3"),
                        ("329", "os justi" in low_ctx, "roman-missal:commune.doctors.gradual_1"),
                        ("331", "os justi" in low_ctx, "roman-missal:commune.confessor_not_bishop_1.introit"),
                        ("332", "blessed is the man" in low_ctx, "roman-missal:commune.confessor_not_bishop_1.lesson"),
                        ("332", "justus ut palma" in low_ctx, "roman-missal:commune.confessor_not_bishop_1.gradual"),
                        ("333", "luke 12" in low_ctx or "let your loins" in low_ctx, "roman-missal:commune.confessor_not_bishop_1.gospel"),
                        ("335", "spectacle" in low_ctx, "roman-missal:commune.confessor_not_bishop_2.epistle"),
                        ("337", "os justi" in low_ctx, "roman-missal:commune.abbots.introit"),
                        ("344", "dilexisti" in low_ctx, "roman-missal:commune.virgin_not_martyr_1.introit"),
                        ("348", "cognovi" in low_ctx, "roman-missal:commune.holy_woman_not_martyr.introit"),
                    )
                    matched_jun = next((tgt for pk, cond, tgt in jun_map if pkey == pk and cond and tgt in all_node_targets), None)
                    if matched_jun:
                        _add(matched_jun, f"Roman Missal p. {m.group(1)}")
                        continue
                if _is_summer_autumn_id(nid):
                    low_sa = prefix_ctx.lower()
                    if nid.startswith("roman-missal:sancti.09_24_our_lady_of_ransom") and pkey == "290" and "salve" in low_sa:
                        for tgt in (
                            "roman-missal:commune.bvm_pentecost_to_advent.introit",
                            "roman-missal:commune.bvm_pentecost_to_advent.collect_ransom",
                        ):
                            _add(tgt, f"Roman Missal p. {m.group(1)}")
                        continue
                    if nid.startswith("roman-missal:sancti.09_23_st_linus") and pkey == "341" and "may the mysteries" in low_sa:
                        for tgt in (
                            "roman-missal:commune.virgin_martyr_1.secret",
                            "roman-missal:commune.virgin_martyr_1.postcommunion",
                        ):
                            _add(tgt, f"Roman Missal p. {m.group(1)}")
                        continue
                    if nid.startswith("roman-missal:sancti.09_26_sts_cyprian_and_justina") and pkey == "313" and "we offer" in low_sa:
                        for tgt in (
                            "roman-missal:commune.many_martyrs_2.secret",
                            "roman-missal:commune.many_martyrs_2.postcommunion",
                        ):
                            _add(tgt, f"Roman Missal p. {m.group(1)}")
                        continue
                    if nid.startswith("roman-missal:sancti.09_30_st_jerome") and pkey == "327" and "in medio" in low_sa:
                        for tgt in (
                            "roman-missal:commune.doctors.introit",
                            "roman-missal:commune.doctors.epistle_3",
                            "roman-missal:commune.doctors.gradual_1",
                        ):
                            _add(tgt, f"Roman Missal p. {m.group(1)}")
                        continue
                    if nid.startswith("roman-missal:sancti.11_04_st_charles_borromeo") and pkey == "315" and "be appeased" in low_sa:
                        for tgt in (
                            "roman-missal:commune.many_martyrs_3.secret",
                            "roman-missal:commune.many_martyrs_3.postcommunion",
                        ):
                            _add(tgt, f"Roman Missal p. {m.group(1)}")
                        continue
                    if nid.startswith("roman-missal:sancti.11_10_st_andrew_avellino") and pkey == "313" and "we offer" in low_sa:
                        for tgt in (
                            "roman-missal:commune.many_martyrs_2.secret",
                            "roman-missal:commune.many_martyrs_2.postcommunion",
                        ):
                            _add(tgt, f"Roman Missal p. {m.group(1)}")
                        continue
                    if nid.startswith("roman-missal:sancti.11_10_st_andrew_avellino") and pkey == "322" and "no. 2" in low_sa and "no. 3" in low_sa:
                        for tgt in (
                            "roman-missal:commune.many_martyrs_supplements.offertory_2",
                            "roman-missal:commune.many_martyrs_supplements.communion_3",
                        ):
                            _add(tgt, f"Roman Missal p. {m.group(1)}")
                        continue
                    if nid.startswith("roman-missal:sancti.10_05_sts_placid_and_companions") and pkey == "312" and "sapientiam" in low_sa:
                        for tgt in (
                            "roman-missal:commune.many_martyrs_2.collect",
                            "roman-missal:commune.many_martyrs_2.secret",
                            "roman-missal:commune.many_martyrs_2.postcommunion",
                        ):
                            _add(tgt, f"Roman Missal p. {m.group(1)}")
                        continue
                    if nid.startswith("roman-missal:sancti.10_27_vigil_of_sts_simon_and_jude") and pkey == "307" and "john 15" in low_sa:
                        _add("roman-missal:commune.many_martyrs_easter.gospel", f"Roman Missal p. {m.group(1)}")
                        continue
                    if nid.startswith("roman-missal:sancti.11_21_presentation_bvm") and pkey == "290" and "salve" in low_sa:
                        _add("roman-missal:commune.bvm_pentecost_to_advent.introit", f"Roman Missal p. {m.group(1)}")
                        continue
                    sa_cv_map: Tuple[Tuple[str, bool, str], ...] = (
                        ("287", "luke 1" in low_sa, "roman-missal:commune.bvm_advent.gospel"),
                        ("290", "salve" in low_sa, "roman-missal:commune.bvm_pentecost_to_advent.introit"),
                        ("292", "benedicta" in low_sa or "mass v" in low_sa, "roman-missal:commune.bvm_pentecost_to_advent.gradual"),
                        ("292", "luke 11" in low_sa, "roman-missal:commune.bvm_pentecost_to_advent.gospel"),
                        ("293", "beata viscera" in low_sa, "roman-missal:commune.bvm_pentecost_to_advent.communion"),
                        ("293", "ego autem" in low_sa or "ego" in low_sa, "roman-missal:commune.vigil_of_apostle.introit"),
                        ("294", "john 15" in low_sa, "roman-missal:commune.many_martyrs_easter.gospel"),
                        ("295", "mihi autem" in low_sa, "roman-missal:commune.apostles.introit"),
                        ("295", "constitues" in low_sa, "roman-missal:commune.apostles.gradual_1"),
                        ("295", "ezech. 1" in low_sa or "likeness" in low_sa, "roman-missal:commune.apostles.lesson"),
                        ("296", "in omnem" in low_sa or "no. 3" in low_sa, "roman-missal:commune.apostles.gradual_3"),
                        ("297", "in omnem" in low_sa or "no. 2" in low_sa, "roman-missal:commune.apostles.offertory_2"),
                        ("297", nid.startswith(("roman-missal:sancti.10_", "roman-missal:sancti.11_")) and ("mihi autem" in low_sa or "no. 1" in low_sa), "roman-missal:commune.apostles.offertory_1"),
                        ("297", "luke 10" in low_sa or "lord appointed" in low_sa, "roman-missal:commune.apostles.gospel"),
                        ("298", "vos qui" in low_sa, "roman-missal:commune.apostles.communion"),
                        ("298", "statuit" in low_sa, "roman-missal:commune.one_martyr_bishop_1.introit"),
                        ("299", "luke 14" in low_sa, "roman-missal:commune.one_martyr_bishop_1.gospel"),
                        ("299", "inveni" in low_sa, "roman-missal:commune.one_martyr_bishop_1.gradual"),
                        ("300", "veritas" in low_sa, "roman-missal:commune.one_martyr_bishop_1.offertory"),
                        ("300", "domine quinque" in low_sa or "beatus servus" in low_sa, "roman-missal:commune.one_martyr_bishop_1.communion"),
                        ("301", "sacerdotes" in low_sa, "roman-missal:commune.one_martyr_bishop_2.introit"),
                        ("301", "collect" in low_sa, "roman-missal:commune.one_martyr_bishop_2.collect"),
                        ("302", "in virtute" in low_sa, "roman-missal:commune.one_martyr_not_bishop_1.introit"),
                        ("302", "matt. 16" in low_sa, "roman-missal:commune.one_martyr_not_bishop_1.gospel"),
                        ("302", "commem" in low_sa, "roman-missal:commune.one_martyr_bishop_2.secret"),
                        ("303", "lord led" in low_sa, "roman-missal:commune.one_martyr_not_bishop_1.lesson"),
                        ("304", "laetabitur" in low_sa, "roman-missal:commune.one_martyr_not_bishop_2.introit"),
                        ("304", "qui vult" in low_sa, "roman-missal:commune.one_martyr_not_bishop_1.communion"),
                        ("304", "receive" in low_sa, "roman-missal:commune.one_martyr_not_bishop_2.secret"),
                        ("304", "commem" in low_sa, "roman-missal:commune.one_martyr_not_bishop_2.secret"),
                        ("305", "mindful" in low_sa, "roman-missal:commune.one_martyr_not_bishop_2.epistle"),
                        ("305", "matt. 10" in low_sa, "roman-missal:commune.one_martyr_not_bishop_2.gospel"),
                        ("307", "john 15" in low_sa, "roman-missal:commune.many_martyrs_easter.gospel"),
                        ("309", "intret" in low_sa, "roman-missal:commune.many_martyrs_1.introit"),
                        ("310", "gloriosus" in low_sa, "roman-missal:commune.many_martyrs_1.gradual"),
                        ("312", "sapientiam" in low_sa, "roman-missal:commune.many_martyrs_2.introit"),
                        ("312", "anima nostra" in low_sa, "roman-missal:commune.many_martyrs_2.gradual"),
                        ("313", "salus" in low_sa, "roman-missal:commune.many_martyrs_3.introit"),
                        ("313", "luke 6" in low_sa, "roman-missal:commune.many_martyrs_2.gospel"),
                        ("313", "commem" in low_sa, "roman-missal:commune.many_martyrs_2.secret"),
                        ("314", "clamaverunt" in low_sa, "roman-missal:commune.many_martyrs_3.gradual"),
                        ("314", "heb. 10" in low_sa, "roman-missal:commune.many_martyrs_3.epistle"),
                        ("314", "sapientiam" in low_sa, "roman-missal:commune.many_martyrs_2.secret"),
                        ("316", "no. 4" in low_sa or "laudate" in low_sa, "roman-missal:commune.many_martyrs_supplements.introit_4"),
                        ("316", "no. 5" in low_sa or "clamaverunt" in low_sa, "roman-missal:commune.many_martyrs_supplements.introit_5"),
                        ("316", "no. 1" in low_sa, "roman-missal:commune.many_martyrs_supplements.epistle_1"),
                        ("317", "apoc. 7" in low_sa or "no. 4" in low_sa, "roman-missal:commune.many_martyrs_supplements.lesson_4"),
                        ("317", "no. 2" in low_sa or "god rendered" in low_sa, "roman-missal:commune.many_martyrs_supplements.lesson_2"),
                        ("318", "1 pet. 4" in low_sa or "no. 6" in low_sa, "roman-missal:commune.many_martyrs_supplements.epistle_6"),
                        ("319", "no. 8" in low_sa or "these are men" in low_sa, "roman-missal:commune.many_martyrs_supplements.lesson_8"),
                        ("319", "no. 1" in low_sa, "roman-missal:commune.many_martyrs_supplements.gradual_1"),
                        ("319", "no. 2" in low_sa or "justorum" in low_sa, "roman-missal:commune.many_martyrs_supplements.gradual_2"),
                        ("320", "vindica" in low_sa or "no. 5" in low_sa, "roman-missal:commune.many_martyrs_supplements.gradual_5"),
                        ("320", "exultabunt" in low_sa or "no. 4" in low_sa, "roman-missal:commune.many_martyrs_supplements.gradual_4"),
                        ("320", "matt. 11" in low_sa or "answering" in low_sa, "roman-missal:commune.many_martyrs_supplements.gospel_1"),
                        ("321", nid.startswith(("roman-missal:sancti.10_", "roman-missal:sancti.11_")) and ("luke 11" in low_sa or "no. 2" in low_sa or "beware" in low_sa), "roman-missal:commune.many_martyrs_supplements.gospel_2"),
                        ("321", "no. 4" in low_sa, "roman-missal:commune.many_martyrs_supplements.gospel_4"),
                        ("321", "no. 3" in low_sa, "roman-missal:commune.many_martyrs_supplements.gospel_3"),
                        ("322", "no. 1" in low_sa or "anima nostra" in low_sa, "roman-missal:commune.many_martyrs_supplements.offertory_1"),
                        ("322", "no. 2" in low_sa or "laetamini" in low_sa, "roman-missal:commune.many_martyrs_supplements.offertory_2"),
                        ("322", "no. 3" in low_sa and "offert" in low_sa, "roman-missal:commune.many_martyrs_supplements.offertory_3"),
                        ("322", "no. 4" in low_sa or "exultabunt" in low_sa, "roman-missal:commune.many_martyrs_supplements.offertory_4"),
                        ("322", "no. 5" in low_sa or "gloriabuntur" in low_sa, "roman-missal:commune.many_martyrs_supplements.offertory_5"),
                        ("322", "quicumque" in low_sa or "comm., no. 3" in low_sa, "roman-missal:commune.many_martyrs_supplements.communion_3"),
                        ("323", "justorum" in low_sa or "no. 5" in low_sa, "roman-missal:commune.many_martyrs_supplements.communion_5"),
                        ("323", "posuerunt" in low_sa or "no. 6" in low_sa, "roman-missal:commune.many_martyrs_supplements.communion_6"),
                        ("323", "quod dico" in low_sa or "no. 7" in low_sa, "roman-missal:commune.many_martyrs_supplements.communion_7"),
                        ("323", "statuit" in low_sa, "roman-missal:commune.confessor_bishop_1.introit"),
                        ("323", "behold a great priest" in low_sa, "roman-missal:commune.confessor_bishop_1.epistle"),
                        ("324", "ecce sacerdos" in low_sa, "roman-missal:commune.confessor_bishop_1.gradual"),
                        ("325", "sacerdotes" in low_sa, "roman-missal:commune.confessor_bishop_2.introit"),
                        ("325", "commem" in low_sa, "roman-missal:commune.confessor_bishop_2.secret"),
                        ("326", "sacerdotes ejus" in low_sa, "roman-missal:commune.confessor_bishop_2.gradual"),
                        ("327", "in medio" in low_sa, "roman-missal:commune.doctors.introit"),
                        ("327", nid.startswith(("roman-missal:sancti.10_", "roman-missal:sancti.11_")) and "veritas" in low_sa, "roman-missal:commune.confessor_bishop_1.offertory"),
                        ("327", "beatus servus" in low_sa, "roman-missal:commune.confessor_bishop_1.communion"),
                        ("327", "matt. 24" in low_sa, "roman-missal:commune.confessor_bishop_2.gospel"),
                        ("327", "may the yearly" in low_sa, "roman-missal:commune.confessor_bishop_2.secret"),
                        ("328", "no. 3" in low_sa, "roman-missal:commune.doctors.epistle_3"),
                        ("329", "os justi" in low_sa, "roman-missal:commune.doctors.gradual_1"),
                        ("331", "os justi" in low_sa, "roman-missal:commune.confessor_not_bishop_1.introit"),
                        ("332", "blessed is the man" in low_sa, "roman-missal:commune.confessor_not_bishop_1.lesson"),
                        ("332", "justus ut palma" in low_sa, "roman-missal:commune.confessor_not_bishop_1.gradual"),
                        ("333", "luke 12" in low_sa or "loins" in low_sa, "roman-missal:commune.confessor_not_bishop_1.gospel"),
                        ("333", "we offer" in low_sa, "roman-missal:commune.confessor_not_bishop_1.secret"),
                        ("333", "refreshed" in low_sa, "roman-missal:commune.confessor_not_bishop_1.postcommunion"),
                        ("333", "fidelis" in low_sa, "roman-missal:commune.confessor_bishop_1.communion"),
                        ("333", "commem" in low_sa, "roman-missal:commune.confessor_not_bishop_1.secret"),
                        ("334", "phil. 3" in low_sa, "roman-missal:commune.confessor_not_bishop_1.epistle_2"),
                        ("334", "luke 19" in low_sa or "nobleman" in low_sa, "roman-missal:commune.confessor_not_bishop_1.gospel_2"),
                        ("335", "1 cor. 4" in low_sa, "roman-missal:commune.confessor_not_bishop_2.epistle"),
                        ("335", "justus ut palma" in low_sa, "roman-missal:commune.confessor_not_bishop_2.introit"),
                        ("335", "os justi" in low_sa, "roman-missal:commune.confessor_not_bishop_2.gradual"),
                        ("336", "we beseech thee" in low_sa or "p. com" in low_sa, "roman-missal:commune.confessor_not_bishop_2.postcommunion"),
                        ("336", "in virtute" in low_sa, "roman-missal:commune.confessor_not_bishop_2.offertory"),
                        ("337", "os justi" in low_sa, "roman-missal:commune.abbots.introit"),
                        ("337", "domine, praevenisti" in low_sa, "roman-missal:commune.abbots.gradual"),
                        ("338", "matt. 19" in low_sa, "roman-missal:commune.abbots.gospel"),
                        ("339", "loquebar" in low_sa, "roman-missal:commune.virgin_martyr_1.introit"),
                        ("339", "ecclus. 51" in low_sa, "roman-missal:commune.virgin_martyr_1.lesson"),
                        ("339", "dilexisti" in low_sa, "roman-missal:commune.virgin_martyr_1.gradual"),
                        ("340", "matt. 25" in low_sa or "afferentur" in low_sa, "roman-missal:commune.virgin_martyr_1.gospel"),
                        ("341", "confundantur" in low_sa, "roman-missal:commune.virgin_martyr_1.communion"),
                        ("341", "receive" in low_sa, "roman-missal:commune.virgin_martyr_1.secret"),
                        ("341", "may the mysteries" in low_sa, "roman-missal:commune.virgin_martyr_1.postcommunion"),
                        ("341", "me expectaverunt" in low_sa, "roman-missal:commune.virgin_martyr_2.introit"),
                        ("341", "commem" in low_sa, "roman-missal:commune.virgin_martyr_2.secret"),
                        ("342", "matt. 13" in low_sa, "roman-missal:commune.virgin_martyr_2.gospel"),
                        ("343", "ecclus. 51" in low_sa or "lord my god" in low_sa, "roman-missal:commune.virgin_martyr_2.lesson"),
                        ("343", "many virgins" in low_sa, "roman-missal:commune.virgin_martyr_2.offertory"),
                        ("343", "diffusa" in low_sa, "roman-missal:commune.virgin_martyr_2.offertory"),
                        ("343", "commem" in low_sa, "roman-missal:commune.virgin_martyr_2.secret"),
                        ("344", "dilexisti" in low_sa, "roman-missal:commune.virgin_not_martyr_1.introit"),
                        ("345", "filiae regum" in low_sa, "roman-missal:commune.virgin_not_martyr_1.offertory"),
                        ("346", "1 cor. 7" in low_sa, "roman-missal:commune.virgin_not_martyr_2.epistle"),
                        ("347", "simile est" in low_sa, "roman-missal:commune.virgin_not_martyr_2.communion"),
                        ("348", "cognovi" in low_sa, "roman-missal:commune.holy_woman_not_martyr.introit"),
                        ("348", "valiant woman" in low_sa or "prov. 31" in low_sa, "roman-missal:commune.holy_woman_not_martyr.lesson"),
                        ("348", "feci judicium" in low_sa, "roman-missal:commune.virgin_martyr_2.communion"),
                        ("350", "honour widows" in low_sa or "epistle" in low_sa, "roman-missal:commune.holy_woman_not_martyr.epistle_2"),
                        ("351", "terribilis" in low_sa, "roman-missal:commune.dedication_of_church_day.introit"),
                        ("355", "gradual" in low_sa or "no. 1" in low_sa, "roman-missal:votive.holy_angels.gradual"),
                        ("356", "tract" in low_sa or "benedicite" in low_sa, "roman-missal:votive.holy_angels.tract"),
                        ("356", "no. 3" in low_sa or "verse" in low_sa, "roman-missal:votive.holy_angels.alleluia"),
                        ("361", "mark 11" in low_sa or "gospel" in low_sa, "roman-missal:votive.any_necessity.gospel"),
                    )
                    matched_sacv = next((tgt for pk, cond, tgt in sa_cv_map if pkey == pk and cond and tgt in all_node_targets), None)
                    if matched_sacv:
                        _add(matched_sacv, f"Roman Missal p. {m.group(1)}")
                        continue
                cv_mass = cvs.resolve_commune_votive_page_to_mass(pkey, context=prefix_ctx)
                if cv_mass:
                    cand = _match_sancti_specific_part(prefix_ctx, cv_mass)
                    if cand and cand in all_node_targets:
                        _add(cand, f"Roman Missal p. {m.group(1)}")
                    elif f"roman-missal:{cv_mass}.lesson" in all_node_targets and ("epistle" in prefix_ctx.lower() or (nid.startswith("roman-missal:sancti.04_") and "lesson" in prefix_ctx.lower())):
                        _add(f"roman-missal:{cv_mass}.lesson", f"Roman Missal p. {m.group(1)}")
                    elif cv_mass in all_mass_first_nodes:
                        _add(all_mass_first_nodes[cv_mass], f"Roman Missal p. {m.group(1)}")
            elif pkey == "565a" and "roman-missal:votive.all_souls_day.intro" in all_node_targets:
                _add("roman-missal:votive.all_souls_day.intro", f"All Souls' Day p. {m.group(1)}")
                continue
            elif 378 <= pnum <= 552:
                if pnum >= 465:
                    sa_tgt_map: Tuple[Tuple[str, bool, str], ...] = (
                        ("467", True, "roman-missal:sancti.07_02_visitation_bvm.introit"),
                        ("468", "beata es" in prefix_ctx.lower(), "roman-missal:sancti.07_02_visitation_bvm.offertory"),
                        ("469", "matt. 1" in prefix_ctx.lower() or "generation" in prefix_ctx.lower(), "roman-missal:sancti.07_02_visitation_bvm.gospel_nativity"),
                        ("469", "processus" in prefix_ctx.lower() or "martinian" in prefix_ctx.lower() or "469" in pkey, "roman-missal:sancti.07_02_visitation_bvm.commemoration_collect"),
                        ("474", "as the vine" in prefix_ctx.lower() or "ecclus. 24" in prefix_ctx.lower(), "roman-missal:sancti.07_16_our_lady_of_mount_carmel.lesson"),
                        ("477", "symphorosa" in prefix_ctx.lower(), "roman-missal:sancti.07_18_st_camillus_de_lellis.commemoration_collect"),
                        ("481", "apollinaris" in prefix_ctx.lower(), "roman-missal:sancti.07_23_st_apollinaris.introit"),
                        ("483", "matt. 20" in prefix_ctx.lower() or "july 25" in prefix_ctx.lower(), "roman-missal:sancti.07_25_st_james.gospel"),
                        ("487", "machabees" in prefix_ctx.lower(), "roman-missal:sancti.08_01_st_peters_chains.commemoration_collect_03"),
                        ("495", "soweth" in prefix_ctx.lower() or "epistle" in prefix_ctx.lower(), "roman-missal:sancti.08_10_st_lawrence.epistle"),
                        ("496", "john 12" in prefix_ctx.lower() or "amen" in prefix_ctx.lower(), "roman-missal:sancti.08_10_st_lawrence.gospel"),
                        ("497", "eusebius" in prefix_ctx.lower() or "collect" in prefix_ctx.lower(), "roman-missal:sancti.08_14_vigil_of_the_assumption.commemoration_collect"),
                        ("498", "assumption" in prefix_ctx.lower(), "roman-missal:sancti.08_15_assumption_bvm.introit"),
                        ("499", "assumption" in prefix_ctx.lower() or "gospel" in prefix_ctx.lower(), "roman-missal:sancti.08_15_assumption_bvm.gospel"),
                        ("499", "commem" in prefix_ctx.lower(), "roman-missal:sancti.08_15_assumption_bvm.secret"),
                        ("500", "dispersit" in prefix_ctx.lower(), "roman-missal:sancti.08_16_st_joachim.introit"),
                        ("512", "september" in prefix_ctx.lower() or "gradual" in prefix_ctx.lower(), "roman-missal:sancti.09_14_exaltation_of_holy_cross.gradual"),
                        ("513", "nicomedes" in prefix_ctx.lower(), "roman-missal:sancti.09_15_seven_sorrows_bvm.commemoration_collect"),
                        ("523", "michael" in prefix_ctx.lower() or "benedicite" in prefix_ctx.lower(), "roman-missal:sancti.09_29_st_michael.introit"),
                        ("524", "matt. 18" in prefix_ctx.lower() or "michaelmas" in prefix_ctx.lower(), "roman-missal:sancti.09_29_st_michael.gospel"),
                        ("525", "stetit" in prefix_ctx.lower() or "offert" in prefix_ctx.lower(), "roman-missal:sancti.09_29_st_michael.offertory"),
                        ("525", "benedicite" in prefix_ctx.lower() or "comm" in prefix_ctx.lower(), "roman-missal:sancti.09_29_st_michael.communion"),
                        ("526", "rosary" in prefix_ctx.lower() or "oct. 7" in prefix_ctx.lower() or "mass," in prefix_ctx.lower(), "roman-missal:sancti.10_07_most_holy_rosary.introit"),
                        ("526b", "october 1" in prefix_ctx.lower(), "roman-missal:sancti.10_01_st_remigius.mass_reference"),
                        ("527", "mihi autem" in prefix_ctx.lower() or "oct. 4" in prefix_ctx.lower(), "roman-missal:sancti.10_04_st_francis_of_assisi.introit"),
                        ("528", "epistle" in prefix_ctx.lower() and "gradual" in prefix_ctx.lower(), "roman-missal:sancti.10_04_st_francis_of_assisi.epistle"),
                        ("528", "offert" in prefix_ctx.lower() or "secret" in prefix_ctx.lower(), "roman-missal:sancti.10_04_st_francis_of_assisi.offertory"),
                        ("531", "edward" in prefix_ctx.lower() or "october 13" in prefix_ctx.lower(), "roman-missal:sancti.10_13_st_edward_the_confessor.mass_reference"),
                        ("541", "nov. 1" in prefix_ctx.lower() or "all saints" in prefix_ctx.lower(), "roman-missal:sancti.11_01_all_saints.introit"),
                        ("542", "octave" in prefix_ctx.lower(), "roman-missal:sancti.11_01_all_saints.collect"),
                        ("543", "matt. 5" in prefix_ctx.lower() or "all saints" in prefix_ctx.lower(), "roman-missal:sancti.11_01_all_saints.gospel"),
                        ("547", "josaphat" in prefix_ctx.lower() or "nov. 14" in prefix_ctx.lower(), "roman-missal:sancti.11_14_st_josaphat.introit"),
                        ("548", "gregory" in prefix_ctx.lower() or "nov. 17" in prefix_ctx.lower(), "roman-missal:sancti.11_17_st_gregory_the_wonderworker.mass_reference"),
                    )
                    matched_satgt = next((tgt for pk, cond, tgt in sa_tgt_map if pkey == pk and cond and tgt in all_node_targets), None)
                    if matched_satgt and not matched_satgt.startswith(f"roman-missal:{node.get('mass_id')}."):
                        _add(matched_satgt, f"Proper of the Saints p. {m.group(1)}")
                        continue
                    s_mass = missal_sancti_summer_spec.resolve_sancti_summer_page_to_mass(
                        pkey,
                        context=(combined if pkey == "552a" else prefix_ctx),
                    )
                else:
                    if _is_summer_autumn_id(nid):
                        low_ws = prefix_ctx.lower()
                        sa_ws_map: Tuple[Tuple[str, bool, str], ...] = (
                            ("384", "lord possessed" in low_ws, "roman-missal:sancti.12_08_immaculate_conception.lesson"),
                            ("389", "jan. 15" in low_ws or "justus" in low_ws, "roman-missal:sancti.01_15_st_paul_first_hermit.introit"),
                            ("419", "vultum tuum" in low_ws, "roman-missal:sancti.03_25_annunciation.introit"),
                            ("432", "nos autem" in low_ws, "roman-missal:sancti.05_03_finding_of_holy_cross.introit"),
                            ("461", "june 29" in low_ws or "octave" in low_ws, "roman-missal:sancti.06_29_sts_peter_and_paul.collect"),
                            ("462", "constitues" in low_ws, "roman-missal:sancti.06_29_sts_peter_and_paul.gradual"),
                            ("464", "sanctify" in low_ws, "roman-missal:sancti.06_30_commem_of_st_paul.secret"),
                            ("464", "partaken" in low_ws, "roman-missal:sancti.06_30_commem_of_st_paul.postcommunion"),
                        )
                        matched_saws = next((tgt for pk, cond, tgt in sa_ws_map if pkey == pk and cond and tgt in all_node_targets), None)
                        if matched_saws:
                            _add(matched_saws, f"Proper of the Saints p. {m.group(1)}")
                            continue
                    if nid.startswith("roman-missal:sancti.06_"):
                        low_s = prefix_ctx.lower()
                        jun_sancti_map: Tuple[Tuple[str, bool, str], ...] = (
                            ("390", "delivering" in low_s, "roman-missal:sancti.01_18_st_peters_chair_at_rome.collect"),
                            ("391", "may the prayer" in low_s, "roman-missal:sancti.01_18_st_peters_chair_at_rome.secret"),
                            ("392", "st. peter" in low_s, "roman-missal:sancti.01_18_st_peters_chair_at_rome.postcommunion"),
                            ("396", "scio cui" in low_s, "roman-missal:sancti.01_25_conversion_of_st_paul.introit"),
                            ("449", "barnabas" in low_s or "matt. 10" in low_s, "roman-missal:sancti.06_11_st_barnabas.gospel"),
                            ("456", ("octave" in low_s or "john" in low_s) and node.get("mass_id") != "sancti.06_24_nativity_of_st_john_the_baptist", "roman-missal:sancti.06_24_nativity_of_st_john_the_baptist.collect"),
                            ("458", "we place" in low_s, "roman-missal:sancti.06_24_nativity_of_st_john_the_baptist.secret"),
                            ("458", "john the baptist" in low_s and "we place" not in low_s, "roman-missal:sancti.06_24_nativity_of_st_john_the_baptist.postcommunion"),
                            ("460", "vigil" in low_s, "roman-missal:sancti.06_28_vigil_of_sts_peter_and_paul.collect"),
                        )
                        matched_js = next((tgt for pk, cond, tgt in jun_sancti_map if pkey == pk and cond and tgt in all_node_targets), None)
                        if matched_js:
                            _add(matched_js, f"Proper of the Saints p. {m.group(1)}")
                            continue
                    s_mass = missal_sancti_spec.resolve_sancti_page_to_mass(pkey, context=prefix_ctx)
                if s_mass and s_mass != node.get("mass_id"):
                    cand = _match_sancti_specific_part(prefix_ctx, s_mass)
                    if cand and cand in all_node_targets:
                        _add(cand, f"Proper of the Saints p. {m.group(1)}")
                    elif f"roman-missal:{s_mass}.lesson" in all_node_targets and "epistle" in prefix_ctx.lower():
                        _add(f"roman-missal:{s_mass}.lesson", f"Proper of the Saints p. {m.group(1)}")
                    elif s_mass in all_mass_first_nodes:
                        _add(all_mass_first_nodes[s_mass], f"Proper of the Saints p. {m.group(1)}")

        # Calendar pointers printed after St. Thomas (Dec. 24 to 31 and Jan. 1 to 10) lead into the Proper of the Season.
        for pattern, t_mass, lbl in (
            (r"Dec\.\s*24\s+to\s+31", "christmas_vigil", "Proper of the Season pp. 48-67 (Christmas Octave)"),
            (r"Jan\.\s*1\s+to\s+10", "circumcision", "Proper of the Season pp. 68-72 (Octave of Epiphany)"),
        ):
            if node.get("mass_id") == "sancti.12_21_st_thomas" and re.search(pattern, combined) and t_mass in all_mass_first_nodes:
                _add(all_mass_first_nodes[t_mass], lbl)

        if existing:
            node["citations"] = existing

