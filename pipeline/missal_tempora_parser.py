#!/usr/bin/env python3
"""
Temporal Cycle parser for the pre-1931 Roman Missal (`romanmissaladapt00unknuoft`).

Extracts all 146 Proper of the Season liturgies (`02_Proper-of-the-Season-Advent-to-Holy-Saturday.json`
and `03_Proper-of-the-Season-Easter-to-Pentecost-24.json`) chronologically from stitched
`missal_tempora_spec.TemporalMassSpec` leaf slices:
- Parallel Latin/English chants (`Introit`, `Gradual`, `Tract`, `Alleluia`, `Offertory`,
  `Communion`, `Anthem`, `Psalms`) with automatic `"latin_incipit"` extraction.
- Bilingual metered Poetry Sequences and Hymns (`Victimae paschali laudes`,
  `Veni Sancte Spiritus`, `Lauda Sion`, `Gloria, laus`, `Pange lingua`, `Crux fidelis`,
  `Ubi caritas`) split into stanza nodes setting `"poetry": true` and `"stanza_start": true`.
- Full-width English Readings (`Epistle`, `Lesson`, `Prophecy`, `Gospel`, `Passion`) and
  Prayers (`Collect`, `Prayer`, `Secret`, `Post-Communion`, `Over the people`) with clean
  2-line left-margin Scripture cue extraction and `"rubrics"` separation.
- Printed Vulgate Scripture citation resolution (`pipeline/citations/`, `scheme="vulgate"`) to
  `douay-rheims:<OSIS>.<Chapter>.<Verse>` and internal cross-reference resolution to
  `01_Ordinary-of-the-Mass.json` Prefaces / Additional Prayers and intra-Temporal Masses.
"""

from __future__ import annotations

import re
import statistics
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Sequence, Set, Tuple

import missal_hocr
import missal_repairs
import missal_tempora_repairs
import missal_tempora_spec


# Explicit bilingual poetry windows `(mass_id, leaf_slice_spec)` -> `(base_part_id, title_prefix, lines_per_stanza_hint)`.
@dataclass(frozen=True)
class PoetryWindow:
    mass_id: str
    part_base: str
    title_prefix: str
    slices: Tuple[missal_tempora_spec.LeafSlice, ...]
    latin_incipit: str
    is_sequence: bool = False
    break_mode: str = "gap"  # "gap" | "indent" | "stanza3"


POETRY_WINDOWS: Tuple[PoetryWindow, ...] = (
    PoetryWindow(
        mass_id="palm_sunday",
        part_base="procession_hymn",
        title_prefix="Procession Hymn: Gloria, laus, et honor",
        slices=(missal_tempora_spec.LeafSlice(213, 1200, None), missal_tempora_spec.LeafSlice(214, 0, 290)),
        latin_incipit="Gloria, laus, et honor",
        break_mode="gap",
    ),
    PoetryWindow(
        mass_id="maundy_thursday",
        part_base="procession_hymn",
        title_prefix="Procession Hymn: Pange, lingua, gloriosi",
        slices=(missal_tempora_spec.LeafSlice(231, 2030, None), missal_tempora_spec.LeafSlice(232, 0, 1530)),
        latin_incipit="Pange, lingua, gloriosi",
        break_mode="gap",
    ),
    PoetryWindow(
        mass_id="good_friday",
        part_base="crux_fidelis",
        title_prefix="Adoration Hymn: Crux fidelis (Refrain)",
        slices=(missal_tempora_spec.LeafSlice(244, 1380, 1720),),
        latin_incipit="Crux fidelis",
        break_mode="gap",
    ),
    PoetryWindow(
        mass_id="good_friday",
        part_base="adoration_hymn",
        title_prefix="Adoration Hymn: Pange, lingua, gloriosi praelium",
        slices=(missal_tempora_spec.LeafSlice(244, 1770, None), missal_tempora_spec.LeafSlice(245, 0, 2240)),
        latin_incipit="Pange, lingua, gloriosi",
        break_mode="gap",
    ),
    PoetryWindow(
        mass_id="easter_sunday",
        part_base="sequence",
        title_prefix="Sequence: Victimae paschali laudes",
        slices=(missal_tempora_spec.LeafSlice(253, 1970, None), missal_tempora_spec.LeafSlice(254, 0, 775)),
        latin_incipit="Victimae paschali laudes",
        is_sequence=True,
        break_mode="victimae",
    ),
    PoetryWindow(
        mass_id="pentecost",
        part_base="sequence",
        title_prefix="Sequence: Veni, Sancte Spiritus",
        slices=(missal_tempora_spec.LeafSlice(289, 1795, None), missal_tempora_spec.LeafSlice(290, 0, 980)),
        latin_incipit="Veni, Sancte Spiritus",
        is_sequence=True,
        break_mode="gap",
    ),
    PoetryWindow(
        mass_id="corpus_christi",
        part_base="sequence",
        title_prefix="Sequence: Lauda, Sion, Salvatorem",
        slices=(missal_tempora_spec.LeafSlice(307, 515, None), missal_tempora_spec.LeafSlice(308, 0, 2060)),
        latin_incipit="Lauda, Sion, Salvatorem",
        is_sequence=True,
        break_mode="lauda_sion",
    ),
)

_POETRY_WINDOWS_BY_MASS: Dict[str, List[PoetryWindow]] = {}
for _pw in POETRY_WINDOWS:
    _POETRY_WINDOWS_BY_MASS.setdefault(_pw.mass_id, []).append(_pw)


# Part-heading matching rules `(canonical_part_key, display_title, regex, is_chant)`.
# Common nouns require explicit rubric punctuation (`[.,:;]`) so prose tokens like
# "the Gospel of God" or "prophecy, O Son of man" never split readings mid-paragraph.
_PART_LABEL_PATTERNS: Tuple[Tuple[str, str, re.Pattern[str], bool], ...] = (
    ("introit", "Introit", re.compile(r"^(?:Introit|Introti|Introit[.,]|Intruit|IntraiL|Intnit|Introlt|Irtroit|Ivtroit|htroit|lntroit|tntroit|Intrift|7»<roif|tniroit|tninit|Mfait|btroit|strait|Strait|utroit|ntroit|fntroif|fatroit|tutroit|fiurott|hurtnt|ht\.-oit|lati-oit|lMir,?t|l,t\.-ttit|t\.-ttit|ink-nit|Mnrit|Mrrft|Utrxt|Mroit|fntrmt|fm;-it|Jntrott|Jnfrit|Mt-oit|httroit|Mrt,?it|Intrrit|Mtm\*|I['’]?[it]['’]?wt)[.,:;\s]+", re.IGNORECASE), True),
    ("introit", "Introit", re.compile(r"^(?:Introit|Introti|Intruit|IntraiL|Intnit|Introlt|Irtroit|Ivtroit|htroit|lntroit|tntroit|Intrift|Mfait|btroit|strait|Strait|utroit|ntroit|fntroif|fatroit|tutroit|fiurott|hurtnt|lati-oit|lMir,?t|l,t\.-ttit|t\.-ttit|Mnrit|Mrrft|Utrxt|Mroit|fntrmt|fm;-it|Jntrott|Jnfrit|Mt-oit|httroit|Mrt,?it|Intrrit|Mtm\*|I['’]?[it]['’]?wt)\b[.,:;]*\s*$", re.IGNORECASE), True),
    ("postcommunion", "Post-Communion", re.compile(r"^(?:P\.?\s*(?:C(?:om|OM|o\s*IKS|on|em|ot[*]?|mn)|O>[wm])|f\.?\s*Com|1'\.?\s*Co\s*IKS|<\?\.?\s*Com|'\.?\s*0m-|Post[- ]?Comm(?:union)?)[.,:;\s]+", re.IGNORECASE), False),
    ("postcommunion", "Post-Communion", re.compile(r"^[•'\.]\s*(?:COM|Com)\.(?:\s+|$)"), False),
    ("communion", "Communion", re.compile(r"^(?:Comm(?:union)?|Comm\.|Com\.|Oomm|C[o0][wm]+m?|Cmnm|Cb«|Cvmm|CtoMM|Ctowm|Cnmut|Contm|CWiiu|Cunt|Ckfwt)[.,:;]+(?:\s+|$)", re.IGNORECASE), True),
    ("prayer_over_people", "Prayer over the People", re.compile(r"^Over\s+th[ec]\s+p[eo0]{2,}pl[ec]\b[.,:;\s]*", re.IGNORECASE), False),
    ("collect", "Collect", re.compile(r"^(?:Col+[eu]c?t?s?|Collsct|Colltct|ColUct|Coilect|Cotlert|CalUct|MUct|OMtet|OelUct|Cnlltctt|CotiKt|CMrct|Dotlert|Cdltct|Cwa\.1|Wltct|cotltct|OolUct|<\?oii,?ct|OriUet|Cvlltct|ColUet|Coitm|Co\"\"-\'|Co[\"']{2}-['’]?)[.,:;]+(?:\s+|$)", re.IGNORECASE), False),
    ("collect", "Collect", re.compile(r"^\(Wert\.\s+"), False),
    ("prayer", "Prayer", re.compile(r"^(?:Prayer|frayer)[.,:;]+(?:\s+|$)", re.IGNORECASE), False),
    ("epistle", "Epistle", re.compile(r"^(?:Epist(?:le)?|Epi[ts]t?|Epittit|Epitt|Bpist|Kpist|Kpitt|Kpiitir|Epiet|Bputir|Bput(?:\.\^)?|Spitt|Spist|Sp[Uu]ti|Eiri\*t|Fji\*tU|B/\.\.V|Bp\.|Sp\.|Ep\.|Up\.|Uu\.|Bpi\.t\.|A>xf\.|Brittle|gpitt)[.,:;\s^]+", re.IGNORECASE), False),
    ("lesson", "Lesson", re.compile(r"^(?:[Ll]esson|Less|Lect|Lest|Lta|Laton|Ltnon|Lesa|Luon|Lmon|TsewH|LfMon|LCUOH|U\*\*n|I\*\*™|Luson|Ltuvn|Lttvm|Lttvn|fawn|lAitoni)[.,:;]+(?:\s+|$)"), False),
    ("prophecy", "Prophecy", re.compile(r"^(?:(?:First|Second|Third|Fourth|Fifth|Sixth|Seventh|Eighth|Ninth|Tenth|Eleventh|Twelfth|Tlrird|fir\*\s*fropktfy)\s+Proph[ec]c?[iy]|fir\*\s*fropktfy|Prophecy\s+\d+|Proph\.\s*\d*|Propk\.?\s*\d*|froph\.?\s*\d*|fnypk\.?\s*\d*|Prop\*\.\s*\*|Pnph\.?\s*\d*)[.,:;\s•]+", re.IGNORECASE), False),
    ("gradual", "Gradual", re.compile(r"^(?:Grad(?:ual)?|Gradwil|GraJuxl|GnuL|GracL|GrtuiunL|Gftvdktii|\(?hadual|Tiraiiuai|Orruiuai|Orwlual|&rad|\(irmlnal|Gi-adunl|ftra\.?itiai|GnutwU|Gr['’]?o\'?liioi|Gro['’]liioi|lrl[.,'’]+l)[.,:;\s]+", re.IGNORECASE), True),
    ("tract", "Tract", re.compile(r"^(?:Tract|Trart|Trad|TVorf|Traft|TVact|fft\^t|\(?trod)[.,:;\s]+", re.IGNORECASE), True),
    ("sequence", "Sequence", re.compile(r"^(?:Sequen(?:ce|t)|Stqutnce|f>tqv\.fn<e|Ssquenet)[.,:;\s]+", re.IGNORECASE), True),
    ("gospel", "Gospel", re.compile(r"^(?:Gosp(?:el)?|Goap|Gusp|G0sp|G08p|G0xp|Gotp|Ootp|Qotp|9o\*p|Go»p|Go\*p\?l|Qo\*p(?:tl)?|0<tp|0«tp|Ooip|ueip|Bospel|Oospel|Giu,?p|Gap|Gasp|GO\*P|Go\*pft|•?Go\*\?-?|Q\*\*f\*l|0M\]»\.,y«\*M|«<MP|\(rotpei|\(?imp|\(?kup|\(?h»!|<\?»T|&MP|&\*p|Qorprl|tinspel|ikuptl|Gf\)o[^\s]*|fio\*l\*i|fhtf|G\*rl|ffosp)[.,:;]*\s+", re.IGNORECASE), False),
    ("passion", "The Passion", re.compile(r"^(?:\"?T[hi]?[ce]\s+Pa(?:ss?i|ad|x+i?)on\s+of\s+[Oo]ur\s+Lord\b)", re.IGNORECASE), False),
    ("offertory", "Offertory", re.compile(r"^(?:Offert(?:ory)?|Offeri|Ofert|Offtrt|Ojfert|Gffert|0/rrt|0/erL|0ffert|ofrrt|Off-\.rtory|O/trtonj|fijfertttry|ncrn\.|0/trt\.|Ojfe'i't\.?|Of\s*en\.|Ofierto(?:,-\s*!!)?|0/rrtufn|n/\.?,inrt|\('/rtm-y|Ofvrt)[.,:;\s]+", re.IGNORECASE), True),
    ("secret", "Secret", re.compile(r"^(?:Secret|Secrt|Sfcrtt|Beertt|Seer\.|5\*cr«<|flcrn|Stcrtt|8tcrt|5\*cr««|Beeret|S-ent|Sxrett|Swrt|&cret|tkcrtt|Seertt|S[ec]crets?)[.,:;]+(?:\s+|$)", re.IGNORECASE), False),
    ("preface", "Preface", re.compile(r"^(?:Preface|frt/act|Pneface)[.,:;\s]+", re.IGNORECASE), False),
    ("anthem", "Anthem", re.compile(r"^(?:(?:Another\s+)?Anthem(?!s\b)|A\s*nth?\.|Anih\.|Antk\.|Ar\.th\.|JniA\.|HOSANNA\s+Filio)[.,:;\s]*", re.IGNORECASE), True),
    ("hymn", "Hymn", re.compile(r"^(?:Hymn|HYMN)[.,:;\s]*$", re.IGNORECASE), True),
)

_ORDINAL_TO_INT: Dict[str, int] = {
    "first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6,
    "seventh": 7, "eighth": 8, "ninth": 9, "tenth": 10, "eleventh": 11, "twelfth": 12,
    "tlrird": 3, "fir": 1,
}

# Section-level contextual prefixes (Palm Sunday, Ash Wednesday, Holy Week).
_SECTION_CONTEXT_HEADINGS: Tuple[Tuple[re.Pattern[str], str, str], ...] = (
    (re.compile(r"AT\s+THE\s+BLESSING\s+OF\s+THE\s+ASHES", re.IGNORECASE), "blessing_ashes", "Blessing of the Ashes"),
    (re.compile(r"AT\s+THE\s+BLESSING\s+OF\s+THE\s+PALMS", re.IGNORECASE), "blessing_palms", "Blessing of the Palms"),
    (re.compile(r"AT\s+THE\s+PROCESSION", re.IGNORECASE), "procession", "The Procession"),
    (re.compile(r"AT\s+TH[EKH]\s+MA(?:SS|W)", re.IGNORECASE), "mass", "At the Mass"),
    (re.compile(r"AT\s+VESPERS", re.IGNORECASE), "vespers", "At Vespers"),
    (re.compile(r"THE\s+STRIPPING\s+OF\s+THE\s+ALTARS", re.IGNORECASE), "stripping_altars", "The Stripping of the Altars"),
    (re.compile(r"THE\s+MAUNDY\s+OR\s+.*WASHING\s+OF\s+THE\s+FEET", re.IGNORECASE), "mandatum", "The Maundy (Washing of the Feet)"),
    (re.compile(r"OF\s+THE\s+NEW\s+FIRE", re.IGNORECASE), "new_fire", "Blessing of the New Fire"),
    (re.compile(r"BL[BE]SS[IL][HN]G?\s+(?:OR|OF)\s+TH[EH]\s+PAS[OC]H?A[JL]+\s+CANDL", re.IGNORECASE), "paschal_candle", "Blessing of the Paschal Candle"),
    (re.compile(r"THE\s+BLESSING\s+OF\s+T[HR]?[EUH]B?\s+FONT", re.IGNORECASE), "blessing_font", "Blessing of the Font"),
    (re.compile(r"AT\s+T[HR]?[EUH]B?\s+LITANY", re.IGNORECASE), "litany", "At the Litany"),
    (re.compile(r"^VBSPHBJB|^VESPERS\.?$", re.IGNORECASE), "vespers", "Vespers"),
    (re.compile(r"THE\s+TWELVE\s+PROPHECIES", re.IGNORECASE), "prophecies", "The Prophecies"),
)

_RUBRIC_ONLY_LINE_RE = re.compile(
    r"^(?:Other\s+(?:Collects?|Secrets?|Post[- ]?Comm|P\.?\s*Com\.?)|Others,\s+p\.|Otiier[ts],|Coilerti,|Cnllfcti|"
    r"(?:2nd|3rd|Second|Third)\s+(?:Collect|Secret|Post[- ]?Comm)|"
    r"Gloria\s+in\s+excelsis|No\s+other\s+Collect|"
    r"The\s+Credo\s+is\s+(?:not\s+)?said|Through\s+this\s+day|"
    r"Preface(?:,\s*No\.|\s+of\s+|\s+No\.)|From\s+this\s+day\s+to|"
    r"Here\s+the\s+Munda\s+cor|As\s+to\s+feasts\s+falling|"
    r"After\s+the\s+Kyrie|4/ttr\s+the\s+Eyrie|"
    r"Then\s+are\s+(?:sung|said)|Tken\s+art\s+ran|"
    r"No\s+feast\s+is\s+either|Mass\s+as\s+on\s+)",
    re.IGNORECASE,
)

# Page-based Preface map -> `01_Ordinary-of-the-Mass.json` node IDs.
PREFACE_NUMBER_TO_NODE: Dict[int, str] = {
    1: "roman-missal:ordo.prefaces.01_trinity",
    2: "roman-missal:ordo.prefaces.02_common",
    3: "roman-missal:ordo.prefaces.03_nativity",
    4: "roman-missal:ordo.prefaces.04_epiphany",
    5: "roman-missal:ordo.prefaces.05_lent",
    6: "roman-missal:ordo.prefaces.06_holy_cross",
    7: "roman-missal:ordo.prefaces.07_easter",
    8: "roman-missal:ordo.prefaces.08_ascension",
    9: "roman-missal:ordo.prefaces.09_pentecost",
    10: "roman-missal:ordo.prefaces.10_blessed_virgin",
    11: "roman-missal:ordo.prefaces.11_apostles",
    12: "roman-missal:ordo.prefaces.12_st_joseph",
    13: "roman-missal:ordo.prefaces.13_requiem",
}


def extract_latin_incipit(latin_text: str, max_words: int = 4) -> str:
    """Extract clean opening Latin incipit phrase (stripping initial liturgical labels/rubrics)."""
    cleaned = missal_hocr.clean_missal_text(latin_text)
    # Remove bracketed rubrics and residual part labels (`Offeri.`, `Introit.`, `Ps.`, `V.`) at start
    cleaned = re.sub(r"^\([^)]+\)\s*", "", cleaned)
    cleaned = re.sub(
        r"^(?:[VR]\.|Anth\.|Ps\.|Introit\.|Intruit\.|Ivtroit\.|Jntroit\.|btroit\.|lati-oit\.|fatroit\.|lMir,t\.|Strait\.|tutroit\.|fiurott\.|fntroif\.|hurtnt\.|Mrrft\.|Utrxt\.|Gradual\.|GrtuiunL\.|Gftvdktii\.|Tract\.|Offert(?:ory)?\.|ofrrt\.|Offeri\.|Of\s*en\.|Comm(?:union)?\.)\s*",
        "",
        cleaned,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(r"&c\.?", " ", cleaned)
    words = re.findall(r"[A-Za-z][A-Za-z'\-]*", cleaned)
    if not words:
        return ""
    chosen = words[:max_words]
    out = " ".join(chosen)
    if len(out) > 2:
        out = out[0].upper() + out[1:]
    return out


def _in_poetry_window(leaf: int, y0: int, windows: Sequence[PoetryWindow]) -> Optional[PoetryWindow]:
    for win in windows:
        for sl in win.slices:
            if sl.leaf == leaf and y0 >= sl.y_min and (sl.y_max is None or y0 < sl.y_max):
                return win
    return None


def _join_wrapped_lines_poetry(lines: Sequence[Tuple[int, int, str]], *, break_mode: str, skip_refrain_re: Optional[re.Pattern[str]] = None) -> List[List[str]]:
    """
    Group raw left- or right-column poetry lines into clean stanzas, rejoining overflow
    wrapped rhyme fragments (e.g. `[tur`, `{eth`, `[true :`) onto the preceding verse line
    while preserving `(y_start, y_end)` so wrapped fragments do not fabricate stanza gaps.
    """
    # Each filtered entry stores `(y_start, y_end, x0, text)`.
    filtered: List[Tuple[int, int, int, str]] = []
    for y0, x0, raw_txt in lines:
        txt = raw_txt.strip()
        if not txt:
            continue
        if skip_refrain_re and skip_refrain_re.match(txt):
            filtered.append((y0, y0, x0, "__REFRAIN_BREAK__"))
            continue
        if filtered and filtered[-1][3] != "__REFRAIN_BREAK__":
            pys, pye, px, pt = filtered[-1]
            looks_wrap_bracket = bool(re.match(r"^[\[{][A-Za-z,;:.!?'\s]+$", txt))
            prev_ends_hyphen = pt.rstrip().endswith("-")
            looks_short_cont = (
                len(txt) <= 12
                and not txt[0].isupper()
                and not re.match(r"^(?:Amen|Allel)", txt, re.IGNORECASE)
            )
            if looks_wrap_bracket:
                frag = txt.lstrip("[{ ").strip()
                filtered[-1] = (pys, y0, px, f"{pt} {frag}".strip())
                continue
            if prev_ends_hyphen and len(txt) <= 22:
                filtered[-1] = (pys, y0, px, f"{pt.rstrip('-')}{txt}")
                continue
            if looks_short_cont and x0 > px + 25 and abs(y0 - pye) <= 46:
                filtered[-1] = (pys, y0, px, f"{pt} {txt}".strip())
                continue
        filtered.append((y0, y0, x0, txt))

    stanzas: List[List[str]] = []
    cur: List[str] = []
    prev_y_end: Optional[int] = None
    dys = [
        filtered[k][0] - filtered[k - 1][1]
        for k in range(1, len(filtered))
        if filtered[k][3] != "__REFRAIN_BREAK__"
        and filtered[k - 1][3] != "__REFRAIN_BREAK__"
        and 18 <= (filtered[k][0] - filtered[k - 1][1]) <= 90
    ]
    base_dy = statistics.median(dys) if dys else 40.0
    gap_thresh = max(49.0, base_dy * 1.24)

    for ys, ye, x0, txt in filtered:
        if txt == "__REFRAIN_BREAK__":
            if cur:
                stanzas.append(cur)
                cur = []
            prev_y_end = None
            continue
        if not cur:
            cur.append(txt)
            prev_y_end = ye
            continue
        dy = ys - prev_y_end if prev_y_end is not None else 0
        # For *Victimae paschali*, cut stanzas cleanly across shared vertical `y_val` bands:
        # Band 0 (`<10000` on Leaf 253) -> `Victimae..dux vitae`; Leaf 254 (`>=10000`):
        # `Dic nobis..Angelicos` (`<10440`), `Surrexit` (`10440..10585`), `Scimus` (`>=10585`).
        should_split = False
        if break_mode == "victimae":
            prev_band = (
                0 if prev_y_end is not None and prev_y_end < 10000
                else (1 if prev_y_end is not None and prev_y_end < 10440 else (2 if prev_y_end is not None and prev_y_end < 10585 else 3))
            )
            cur_band = 0 if ys < 10000 else (1 if ys < 10440 else (2 if ys < 10585 else 3))
            if cur_band != prev_band:
                should_split = True
        elif dy < 0 or dy >= gap_thresh:
            # In *Lauda Sion* (`L307->L308`), the 7th double-tercet (`Sub diversis` + `Caro cibus`)
            # straddles the page boundary (`prev_y_end < 10000 <= ys`), and `Cum Isaac` (`L308 y~1473`)
            # continues stanza 11 (`Ecce Panis`).
            is_lauda_page_split = break_mode == "lauda_sion" and prev_y_end is not None and prev_y_end < 10000 <= ys
            if not is_lauda_page_split and not re.match(r"^(?:Cum|Cnm)\s+I[iswu]", txt, re.IGNORECASE):
                should_split = True
        if should_split:
            stanzas.append(cur)
            cur = [txt]
        else:
            cur.append(txt)
        prev_y_end = ye
    if cur:
        stanzas.append(cur)
    return stanzas


def _extract_poetry_window_nodes(
    win: PoetryWindow,
    raw_pages: Sequence[str],
    mass_id: str,
    citation_parser: Any,
    valid_dr_nodes: Set[str],
    build_node_fn: Callable[..., Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Extract aligned bilingual poetic stanzas from a `PoetryWindow`."""
    left_stream: List[Tuple[int, int, str]] = []
    right_stream: List[Tuple[int, int, str]] = []

    for leaf_idx_pos, sl in enumerate(win.slices):
        pw, ph, lines = missal_hocr.extract_page_lines(raw_pages[sl.leaf], strip_headers=True, merge_fragments=True)
        sliced = [ln for ln in lines if ln.y0 >= sl.y_min and (sl.y_max is None or ln.y0 < sl.y_max)]
        if not sliced:
            continue
        # Detect tight gutter specifically inside this poetry slice
        lo_x = int(pw * 0.39)
        hi_x = int(pw * 0.56)
        cov = {x: 0 for x in range(lo_x, hi_x + 1)}
        for ln in sliced:
            for w in ln.words:
                for x in range(max(lo_x, w.x0), min(hi_x, w.x1) + 1):
                    cov[x] += 1
        min_cov = min(cov.values())
        zero_xs = [x for x, c in cov.items() if c == min_cov]
        gutter = (min(zero_xs) + max(zero_xs)) / 2.0

        y_offset = leaf_idx_pos * 10000
        bands = missal_hocr.pair_same_band_lines(sliced, max_dy=18)
        for band in bands:
            words = sorted((w for ln in band for w in ln.words), key=lambda w: w.x0)
            if not words:
                continue
            y_val = y_offset + min(ln.y0 for ln in band)
            full_t = " ".join(w.text for w in words)
            # Check single centered line like "Gloria, laus &c.  All glory &c." or "Amen. Alleluia."
            if re.match(r"^(?:Amen|Arncn|Amen\.\s*Allel|Amen\.\s*Amen|Hymn\.)", full_t, re.IGNORECASE):
                continue
            left_ws = [w for w in words if w.mid_x < gutter]
            right_ws = [w for w in words if w.mid_x >= gutter]
            if left_ws:
                lt = " ".join(w.text for w in left_ws).strip()
                if lt and not re.match(r"^(?:Hymn\.?|Sequen[ct]\.?)$", lt, re.IGNORECASE):
                    left_stream.append((y_val, left_ws[0].x0, lt))
            if right_ws:
                rt = " ".join(w.text for w in right_ws).strip()
                if rt and not re.match(r"^(?:Hymn\.?|Sequen[ct]\.?)$", rt, re.IGNORECASE):
                    right_stream.append((y_val, right_ws[0].x0, rt))

    refrain_re = (
        re.compile(r"^(?:Gloria,?\s+lau|All\s+glory\s*[&<$]|Amen\.\s*Allel|Ainen|Arncn)", re.IGNORECASE)
        if win.mass_id == "palm_sunday"
        else re.compile(r"^(?:Amen\.\s*Allel|Amen\.$|Arncn)", re.IGNORECASE)
    )
    lat_stanzas = _join_wrapped_lines_poetry(left_stream, break_mode=win.break_mode, skip_refrain_re=refrain_re)
    eng_stanzas = _join_wrapped_lines_poetry(right_stream, break_mode=win.break_mode, skip_refrain_re=refrain_re)

    # Pair stanzas 1:1 safely (merge tail or split if counts differ by 1 due to drop-cap page split)
    pair_count = min(len(lat_stanzas), len(eng_stanzas))
    if len(lat_stanzas) != len(eng_stanzas):
        if len(lat_stanzas) > pair_count:
            lat_stanzas[pair_count - 1] = [ln for st in lat_stanzas[pair_count - 1 :] for ln in st]
            lat_stanzas = lat_stanzas[:pair_count]
        if len(eng_stanzas) > pair_count:
            eng_stanzas[pair_count - 1] = [ln for st in eng_stanzas[pair_count - 1 :] for ln in st]
            eng_stanzas = eng_stanzas[:pair_count]

    nodes: List[Dict[str, Any]] = []
    for idx, (l_lines, e_lines) in enumerate(zip(lat_stanzas, eng_stanzas), start=1):
        local_id = f"{mass_id}.{win.part_base}_{idx:02d}"
        lat_lines_clean = [
            missal_tempora_repairs.apply_temporal_text_repairs(
                local_id,
                missal_repairs.repair_text_tokens(missal_hocr.clean_missal_text(line), is_latin=True),
                is_latin=True,
                apply_node_repairs=False,
                apply_post_repairs=False,
            )
            for line in l_lines
        ]
        eng_lines_clean = [
            missal_tempora_repairs.apply_temporal_text_repairs(
                local_id,
                missal_repairs.repair_text_tokens(missal_hocr.clean_missal_text(line), is_latin=False),
                is_latin=False,
                apply_node_repairs=False,
                apply_post_repairs=False,
            )
            for line in e_lines
        ]
        lat_clean = missal_tempora_repairs.apply_temporal_node_repairs(
            local_id, "\n".join(line for line in lat_lines_clean if line)
        )
        eng_clean = missal_tempora_repairs.apply_temporal_node_repairs(
            local_id, "\n".join(line for line in eng_lines_clean if line)
        )
        node = build_node_fn(
            local_id=local_id,
            mass_id=mass_id,
            title=f"{win.title_prefix} (Stanza {idx})",
            text=eng_clean,
            latin_text=lat_clean,
            latin_incipit=win.latin_incipit if idx == 1 else None,
            poetry=True,
            stanza_start=True,
            citation_parser=citation_parser,
            valid_dr_nodes=valid_dr_nodes,
            citation_sources=(),
        )
        nodes.append(node)
    return nodes


def _extract_benedicite_hymn_node(
    raw_pages: Sequence[str],
    mass_id: str,
    citation_parser: Any,
    valid_dr_nodes: Set[str],
    build_node_fn: Callable[..., Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Extract the two-column English *Hymn of the Three Children* (*Benedicite*, Leaves 121-122)
    on Ember Saturday of Advent by reading the left vertical column then the right vertical column
    across both leaves so alternating choir verses stay in canonical reading order.
    """
    specs = ((121, 1295, None), (122, 0, 460))
    pieces: List[str] = []
    for leaf_idx, ymin, ymax in specs:
        pw, _, lines = missal_hocr.extract_page_lines(raw_pages[leaf_idx], strip_headers=True, merge_fragments=True)
        left_col: List[str] = []
        right_col: List[str] = []
        for ln in sorted(lines, key=lambda x: (x.y0, x.x0)):
            if ln.y0 < ymin or (ymax is not None and ln.y0 >= ymax) or not ln.words:
                continue
            ws = sorted(ln.words, key=lambda w: w.x0)
            split_idx: Optional[int] = None
            best_gap = -1
            for j in range(1, len(ws)):
                mid = (ws[j - 1].x1 + ws[j].x0) / 2.0
                gap = ws[j].x0 - ws[j - 1].x1
                if pw * 0.36 <= mid <= pw * 0.64 and gap > best_gap:
                    best_gap = gap
                    split_idx = j
            if split_idx is not None and best_gap >= 12:
                lt = " ".join(w.text for w in ws[:split_idx]).strip()
                rt = " ".join(w.text for w in ws[split_idx:]).strip()
            else:
                lt = " ".join(w.text for w in ws if w.mid_x < pw * 0.495).strip()
                rt = " ".join(w.text for w in ws if w.mid_x >= pw * 0.495).strip()
            if lt:
                left_col.append(lt)
            if rt:
                right_col.append(rt)
        for col in (left_col, right_col):
            if not col:
                continue
            joined = missal_hocr.dehyphenate_lines(col)
            pieces.append(joined)

    full_eng = re.sub(r"^(?:Hymn|HYMN)[.,:;\s]+", "", " ".join(pieces).strip())
    local_id = f"{mass_id}.hymn"
    repaired = missal_tempora_repairs.apply_temporal_text_repairs(
        local_id,
        missal_repairs.repair_text_tokens(missal_hocr.clean_missal_text(full_eng), is_latin=False),
        is_latin=False,
    )
    return build_node_fn(
        local_id=local_id,
        mass_id=mass_id,
        title="Hymn of the Three Children (Benedicite)",
        text=repaired,
        latin_text=None,
        latin_incipit=None,
        citation_parser=citation_parser,
        valid_dr_nodes=valid_dr_nodes,
        citation_sources=("Dan. 3",),
    )


def _detect_part_label(text: str, *, allow_unmarked_collect: bool = False) -> Optional[Tuple[str, str, str, bool]]:
    """Return `(part_key, display_title, remainder_text, is_chant)` if row starts a liturgical part."""
    stripped = re.sub(r'^[\\/"\'«»•,*{}\s]+', "", text.strip())
    if not stripped:
        return None
    for part_key, title, pat, is_chant in _PART_LABEL_PATTERNS:
        m = pat.match(stripped)
        if m:
            matched_lbl = m.group(0)
            rem = stripped[m.end() :].strip()
            if part_key == "prophecy":
                num_m = re.search(r"(\d+)", matched_lbl)
                if num_m:
                    part_key = f"prophecy_{int(num_m.group(1)):02d}"
                    title = f"Prophecy {int(num_m.group(1))}"
                elif "prop*" in matched_lbl.lower():
                    part_key = "prophecy_08"
                    title = "Prophecy 8"
                else:
                    for word, val in _ORDINAL_TO_INT.items():
                        if word in matched_lbl.lower():
                            part_key = f"prophecy_{val:02d}"
                            title = f"Prophecy {val}"
                            break
            return part_key, title, rem, is_chant
    return None


@dataclass
class _WorkingPart:
    part_key: str
    title: str
    is_chant: bool
    lat_lines: List[str] = field(default_factory=list)
    eng_lines: List[str] = field(default_factory=list)
    rubric_lines: List[str] = field(default_factory=list)
    margin_cues: List[str] = field(default_factory=list)
    extra_cues: List[str] = field(default_factory=list)


def _unique_part_id(base: str, used: Set[str]) -> str:
    if base not in used:
        used.add(base)
        return base
    n = 2
    while f"{base}_{n:02d}" in used:
        n += 1
    cand = f"{base}_{n:02d}"
    used.add(cand)
    return cand


def _resolve_cross_references_for_node(
    node: Dict[str, Any],
    spec: missal_tempora_spec.TemporalMassSpec,
    all_page_targets: Dict[str, str],
) -> List[Dict[str, str]]:
    """
    Extract deterministic internal references to `01_Ordinary-of-the-Mass.json` Prefaces /
    Additional Prayers / Canon clauses and intra-Temporal Masses.
    Only target strings validated in the corpus build step should remain in `citations`.
    """
    blobs = [node.get("text", "")] + list(node.get("rubrics", []))
    combined = " ".join(b for b in blobs if b)
    refs: List[Dict[str, str]] = []
    seen_targets: Set[str] = set()

    def _add(tgt: str, display: str) -> None:
        if tgt == f"roman-missal:{node['id'].split(':', 1)[-1]}":
            return
        if tgt not in seen_targets:
            seen_targets.add(tgt)
            refs.append({"target": tgt, "display": display})

    # 1. Ordinary of the Mass Prefaces: `Preface No. 7`, `Preface of the Cross, No. 6`, `Trinity Preface`
    for m in re.finditer(r"Preface[^.\n]{0,40}?\bNo\.?\s*(\d{1,2})\b", combined, re.IGNORECASE):
        pref_no = int(m.group(1))
        if pref_no in PREFACE_NUMBER_TO_NODE:
            _add(PREFACE_NUMBER_TO_NODE[pref_no], f"Preface No. {pref_no}")
    if re.search(r"\bTrinity\s+Preface\b", combined, re.IGNORECASE):
        _add(PREFACE_NUMBER_TO_NODE[1], "Trinity Preface")
    if re.search(r"\bCommon\s+Preface\b|\bOrdinary\s+Preface\b", combined, re.IGNORECASE):
        _add(PREFACE_NUMBER_TO_NODE[2], "Common Preface")
    if re.search(r"\bEaster\s+Preface\b", combined, re.IGNORECASE):
        _add(PREFACE_NUMBER_TO_NODE[7], "Easter Preface")

    # 2. Additional Collects (p. 5), Additional Secrets (p. 13), Additional Post-Communions (p. 29-30), Munda cor (p. 7)
    if re.search(r"\b(?:Other\s+Collects?|Others|2nd\s+Collect|3rd\s+Collect|2nd\s+&\s+3rd\s+Collects?)[^.\n]{0,30}?\bp(?:age)?\.?\s*[56]\b", combined, re.IGNORECASE) or (
        node["id"].endswith(".collect") and re.search(r"\bOthers,\s*p(?:age)?\.?\s*[56]\b", combined, re.IGNORECASE)
    ):
        _add("roman-missal:ordo.preparatory.05_additional_collects", "Additional Collects (p. 5)")
    if re.search(r"\b(?:Other\s+Secrets?|Others)[^.\n]{0,25}?\bp(?:age)?\.?\s*1[234]\b", combined, re.IGNORECASE) or (
        "secret" in node["id"] and re.search(r"\bOthers,\s*p(?:age)?\.?\s*13\b", combined, re.IGNORECASE)
    ):
        _add("roman-missal:ordo.offertory.06_additional_secrets", "Additional Secrets (p. 13)")
    if re.search(r"\b(?:Other\s+P\.?\s*Com\.?|Others|Post-?Comm)[^.\n]{0,25}?\bp(?:age)?\.?\s*(?:29|30)\b", combined, re.IGNORECASE) or (
        "postcommunion" in node["id"] and re.search(r"\bOthers,\s*p(?:age)?\.?\s*(?:29|30)\b", combined, re.IGNORECASE)
    ):
        _add("roman-missal:ordo.concluding.01_ablutions_and_additional_postcommunions", "Additional Post-Communions (p. 29-30)")
    if re.search(r"\bMunda\s+cor\b", combined, re.IGNORECASE):
        _add("roman-missal:ordo.preparatory.06_epistle_and_gospel_prayers", "Munda cor meum (p. 7)")
    if re.search(r"\bCommunicantes\b", combined, re.IGNORECASE):
        _add("roman-missal:ordo.canon.02_communicantes", "Communicantes (p. 20)")
    if re.search(r"\b(?:Hanc\s+igitur|Quam\s+oblationem)\b", combined, re.IGNORECASE):
        _add("roman-missal:ordo.canon.03_hanc_igitur_and_quam_oblationem", "Hanc igitur (p. 21)")
    if re.search(r"\bGloria\s+in\s+excelsis\b", combined, re.IGNORECASE) and "no " not in combined.lower()[:40]:
        _add("roman-missal:ordo.preparatory.04_gloria_in_excelsis", "Gloria in excelsis")
    if re.search(r"\bMiserere\b.*\bp(?:age)?\.?\s*11\b", combined, re.IGNORECASE):
        _add("roman-missal:ordo.asperges.01_asperges_me", "Miserere (p. 11)")

    # 3. Direct Temporal page / Supplement page references (`p. 174`, `page 281`, `p. S. 90`, `Supplement, page 63`)
    supp_part_map: Dict[int, Tuple[str, str]] = {
        86: ("holy_saturday.prophecy_01", "Supplement p. S. 86 (Prophecy 1)"),
        87: ("holy_saturday.prophecy_01", "Supplement p. S. 87 (Prophecy 1)"),
        88: ("holy_saturday.prophecy_02", "Supplement p. S. 88 (Prophecy 2)"),
        89: ("holy_saturday.prophecy_02", "Supplement p. S. 89 (Prophecy 2)"),
        90: ("holy_saturday.prophecy_03", "Supplement p. S. 90 (Prophecy 3)"),
        91: ("holy_saturday.prophecy_03", "Supplement p. S. 91 (Prophecy 3)"),
        92: ("holy_saturday.prophecy_04", "Supplement p. S. 92 (Prophecy 4)"),
        93: ("holy_saturday.tract", "Supplement p. S. 93 (Tract)"),
        94: ("holy_saturday.prophecy_05", "Supplement p. S. 94 (Prophecy 5)"),
        95: ("holy_saturday.prophecy_06", "Supplement p. S. 95 (Prophecy 6)"),
        96: ("holy_saturday.prophecy_07", "Supplement p. S. 96 (Prophecy 7)"),
        97: ("holy_saturday.prophecy_08", "Supplement p. S. 97 (Prophecy 8)"),
        98: ("holy_saturday.tract_02", "Supplement p. S. 98 (Tract)"),
        99: ("holy_saturday.prophecy_11", "Supplement p. S. 99 (Prophecy 11)"),
    }
    for m in re.finditer(
        r"(?:Supplement,?\s*p(?:age)?\.?\s*S?\.?\s*|p(?:age)?\.?\s*[S8]\.?\s*)(\d{1,3})\b",
        combined,
        re.IGNORECASE,
    ):
        s_num = int(m.group(1))
        if s_num == 8 and "S" not in m.group(0).upper():
            continue
        if s_num in supp_part_map and "whitsun_eve" in node["id"]:
            part_id, disp = supp_part_map[s_num]
            _add(f"roman-missal:{part_id}", disp)
            continue
        pkey = f"s{s_num}"
        target_mass = missal_tempora_spec.resolve_book_page_to_mass(pkey)
        if target_mass:
            part_hint = _infer_part_hint(node["id"], combined[: m.start() + 30])
            cand = f"roman-missal:{target_mass}.{part_hint}" if part_hint else None
            if cand and cand in all_page_targets.values():
                _add(cand, f"Supplement p. S. {s_num}")
            elif target_mass in all_page_targets:
                _add(all_page_targets[target_mass], f"Supplement p. S. {s_num}")

    for m in re.finditer(r"\bp(?:ages?)?\.?\s*(\d{2,3}[a-cA-C]?)\b", combined, re.IGNORECASE):
        p_raw = m.group(1).lower()
        p_num_m = re.match(r"(\d+)", p_raw)
        if p_num_m and int(p_num_m.group(1)) >= 33 and int(p_num_m.group(1)) <= 285:
            target_mass = missal_tempora_spec.resolve_book_page_to_mass(p_raw)
            if target_mass and target_mass in all_page_targets:
                # Match specific part if evident (e.g. `Sequence, Victimae, p. 174` -> `easter_sunday.sequence_01`)
                ctx_slice = combined[max(0, m.start() - 45) : m.end()]
                specific = _match_specific_part_target(ctx_slice, target_mass)
                _add(specific or all_page_targets[target_mass], f"Roman Missal p. {m.group(1)}")

    return refs


def _infer_part_hint(node_id: str, context: str) -> str:
    low = context.lower()
    if "passion" in low:
        return "passion"
    if "sequence" in low or "victimae" in low or "veni sancte" in low or "lauda sion" in low:
        return "sequence_01"
    if "gradual" in low:
        return "gradual"
    if "tract" in low:
        return "tract"
    if "offert" in low:
        return "offertory"
    if "secret" in low:
        return "secret"
    if "comm" in low and "post" not in low:
        return "communion"
    if "post" in low or "p. com" in low:
        return "postcommunion"
    return ""


def _match_specific_part_target(context: str, target_mass: str) -> Optional[str]:
    low = context.lower()
    if "victimae" in low or "veni sancte" in low or "lauda sion" in low or "sequence" in low:
        return f"roman-missal:{target_mass}.sequence_01"
    if "gradual" in low:
        return f"roman-missal:{target_mass}.gradual"
    if "tract" in low:
        return f"roman-missal:{target_mass}.tract"
    if "offert" in low:
        return f"roman-missal:{target_mass}.offertory"
    if "secret" in low:
        return f"roman-missal:{target_mass}.secret"
    if "p. com" in low or "post-comm" in low:
        return f"roman-missal:{target_mass}.postcommunion"
    if "comm" in low:
        return f"roman-missal:{target_mass}.communion"
    if "gospel" in low:
        return f"roman-missal:{target_mass}.gospel"
    if "epist" in low:
        return f"roman-missal:{target_mass}.epistle"
    return None


def parse_temporal_mass(
    spec: missal_tempora_spec.TemporalMassSpec,
    raw_pages: Sequence[str],
    citation_parser: Any,
    valid_dr_nodes: Set[str],
    build_node_fn: Callable[..., Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Parse one `TemporalMassSpec` into ordered structured node dicts."""
    poetry_wins = _POETRY_WINDOWS_BY_MASS.get(spec.mass_id, [])
    emitted_poetry_windows: Set[str] = set()
    used_parts: Set[str] = set()
    parts_out: List[Dict[str, Any]] = []

    current: Optional[_WorkingPart] = None
    intro_rubrics: List[str] = []
    section_prefix = ""
    found_station = spec.roman_station or ""

    def _flush_current() -> None:
        nonlocal current
        if current is None:
            return
        if not current.lat_lines and not current.eng_lines and not current.rubric_lines and not current.margin_cues:
            current = None
            return

        base_id = (
            f"{section_prefix}_{current.part_key}"
            if section_prefix and not current.part_key.startswith(section_prefix)
            else current.part_key
        )
        part_slug = _unique_part_id(base_id, used_parts)
        local_id = f"{spec.mass_id}.{part_slug}"

        lat_joined = missal_hocr.dehyphenate_lines(current.lat_lines) if current.lat_lines else ""
        if lat_joined:
            lat_joined = missal_hocr.apply_missal_ocr_fixes(lat_joined, is_latin=True)
            lat_joined = missal_repairs.repair_text_tokens(lat_joined, is_latin=True)
            lat_joined = missal_tempora_repairs.apply_temporal_text_repairs(local_id, lat_joined, is_latin=True)

        eng_joined = missal_hocr.dehyphenate_lines(current.eng_lines) if current.eng_lines else ""
        if eng_joined:
            eng_joined = missal_hocr.apply_missal_ocr_fixes(eng_joined, is_latin=False)
            eng_joined = missal_repairs.repair_text_tokens(eng_joined, is_latin=False)
            eng_joined = missal_tempora_repairs.apply_temporal_text_repairs(local_id, eng_joined, is_latin=False)

        cleaned_rubrics = [
            missal_tempora_repairs.apply_temporal_text_repairs(
                local_id,
                missal_repairs.repair_text_tokens(missal_hocr.clean_missal_text(rb), is_latin=False),
                is_latin=False,
            )
            for rb in current.rubric_lines
            if rb and rb.strip()
        ]
        # Guarantee required non-empty `text` if a part consists only of rubrical directions.
        if not eng_joined and cleaned_rubrics:
            eng_joined = " ".join(cleaned_rubrics)
            cleaned_rubrics = []
        if not eng_joined and current.margin_cues:
            eng_joined = " ".join(current.margin_cues)
        if not eng_joined and lat_joined:
            eng_joined = current.title
        if not eng_joined:
            current = None
            return

        cue_sources = [
            missal_tempora_repairs.normalize_scripture_cue_for_parser(c)
            for c in current.margin_cues
            if c
        ]
        # Also run normalized citation parser over opening lines + combine separated Book & ch:v
        opening_norm = missal_tempora_repairs.normalize_scripture_cue_for_parser(eng_joined[:220])
        cit_sources = list(cue_sources) + [opening_norm]
        if cue_sources:
            combined_cue = missal_tempora_repairs.combine_book_cue_with_opening(
                " ".join(cue_sources), eng_joined[:220]
            )
            if combined_cue:
                cit_sources.append(combined_cue)
        combined_inline = missal_tempora_repairs.combine_book_cue_with_opening(
            opening_norm, eng_joined[:220]
        )
        if combined_inline:
            cit_sources.append(combined_inline)
        if cue_sources:
            reverse_cue = missal_tempora_repairs.combine_book_cue_with_opening(
                opening_norm, " ".join(cue_sources)
            )
            if reverse_cue:
                cit_sources.append(reverse_cue)
        # Attach clean normalized margin cue to notes when Scripture ref was printed in margin
        notes = [
            missal_tempora_repairs.apply_temporal_text_repairs(
                local_id,
                missal_repairs.repair_text_tokens(
                    missal_tempora_repairs.normalize_scripture_cue_for_parser(c), is_latin=False
                ),
                is_latin=False,
            ).lstrip("*.,:; ")
            for c in current.margin_cues
            if c
        ]
        notes = [n for n in notes if n]

        incipit: Optional[str] = None
        if current.is_chant and lat_joined:
            incipit = extract_latin_incipit(lat_joined)

        title_full = current.title
        if found_station and part_slug == "intro" and f"Station:" not in title_full:
            cleaned_rubrics.insert(0, f"Station: {found_station}.")

        node = build_node_fn(
            local_id=local_id,
            mass_id=spec.mass_id,
            title=title_full,
            text=eng_joined,
            latin_text=lat_joined or None,
            latin_incipit=incipit or None,
            rubrics=cleaned_rubrics or None,
            notes=notes or None,
            citation_parser=citation_parser,
            valid_dr_nodes=valid_dr_nodes,
            citation_sources=cit_sources,
        )
        parts_out.append(node)
        current = None

    def _flush_intro_rubrics() -> None:
        nonlocal intro_rubrics
        if not intro_rubrics and not found_station:
            return
        if current is not None or parts_out:
            return
        local_id = f"{spec.mass_id}.intro"
        used_parts.add("intro")
        joined_body = ""
        if intro_rubrics:
            raw_joined = missal_hocr.dehyphenate_lines(intro_rubrics)
            joined_body = missal_repairs.repair_text_tokens(
                missal_tempora_repairs.apply_temporal_text_repairs(
                    local_id,
                    raw_joined,
                    is_latin=False,
                    apply_post_repairs=False,
                ),
                is_latin=False,
            ).strip()
        rubric_list: List[str] = []
        if found_station:
            station_line = f"Station: {found_station}."
            rubric_list.append(station_line)
            if spec.roman_station and joined_body:
                joined_body = re.sub(
                    r"^.*?\bSt(?:ation|at\w*|lft\w*|l\w*)\.?\s+\S{0,8}\s*at\s+(?:St\.\s*)?[^.\n]+\.?\s*",
                    "",
                    joined_body,
                    flags=re.IGNORECASE,
                ).strip()
            if joined_body:
                joined_body = missal_tempora_repairs.apply_temporal_post_repairs(local_id, joined_body)
            if joined_body and joined_body != station_line:
                rubric_list.append(joined_body)
        elif joined_body:
            joined_body = missal_tempora_repairs.apply_temporal_post_repairs(local_id, joined_body)
            if joined_body:
                rubric_list.append(joined_body)
        text_val = " ".join(rubric_list) if rubric_list else spec.title
        # Avoid parsing Roman Station rubrics as Scripture books (e.g. `Ro,i.` -> `Rom. 1`)
        intro_cit_sources = (
            [text_val]
            if re.search(r"\b(?:Ps\.?|Psalm|Matt|Mark|Luke|John|Acts|Rom|Cor|Gal|Isa|Gen|Exod)\b", text_val)
            and not found_station
            else []
        )
        parts_out.append(
            build_node_fn(
                local_id=local_id,
                mass_id=spec.mass_id,
                title=f"{spec.title}: Rubrics and Station",
                text=text_val,
                rubrics=rubric_list or None,
                citation_parser=citation_parser if intro_cit_sources else None,
                valid_dr_nodes=valid_dr_nodes,
                citation_sources=intro_cit_sources,
            )
        )
        intro_rubrics = []

    emitted_benedicite = False
    for sl in spec.slices:
        if sl.leaf >= len(raw_pages):
            continue
        if spec.mass_id == "holy_saturday" and sl.leaf == 247:
            if current is not None and current.part_key.startswith("prophecy"):
                _flush_current()
        rows = missal_hocr.extract_temporal_rows(raw_pages[sl.leaf])
        for row in rows:
            if row.y0 < sl.y_min or (sl.y_max is not None and row.y0 >= sl.y_max):
                continue

            if spec.mass_id == "advent_ember_saturday" and (
                (sl.leaf == 121 and row.y0 >= 1295) or (sl.leaf == 122 and row.y0 < 460)
            ):
                if not emitted_benedicite:
                    _flush_intro_rubrics()
                    _flush_current()
                    emitted_benedicite = True
                    hymn_node = _extract_benedicite_hymn_node(
                        raw_pages, spec.mass_id, citation_parser, valid_dr_nodes, build_node_fn
                    )
                    used_parts.add("hymn")
                    parts_out.append(hymn_node)
                continue

            # Check whether row belongs inside a curated poetry Sequence/Hymn window
            pwin = _in_poetry_window(sl.leaf, row.y0, poetry_wins)
            if pwin is not None:
                if pwin.part_base not in emitted_poetry_windows:
                    _flush_intro_rubrics()
                    _flush_current()
                    emitted_poetry_windows.add(pwin.part_base)
                    poems = _extract_poetry_window_nodes(
                        pwin, raw_pages, spec.mass_id, citation_parser, valid_dr_nodes, build_node_fn
                    )
                    for pn in poems:
                        used_parts.add(pn["id"].split(".")[-1])
                    parts_out.extend(poems)
                continue

            if spec.mass_id == "good_friday":
                if sl.leaf == 239 and row.y0 >= 1480 and (current is None or current.part_key != "solemn_prayers") and "solemn_prayers" not in used_parts:
                    _flush_intro_rubrics()
                    _flush_current()
                    current = _WorkingPart(part_key="solemn_prayers", title="The Solemn Prayers", is_chant=False)
                elif sl.leaf == 241 and row.y0 >= 2000 and (current is None or current.part_key != "adoration_of_the_cross") and "adoration_of_the_cross" not in used_parts:
                    _flush_intro_rubrics()
                    _flush_current()
                    current = _WorkingPart(part_key="adoration_of_the_cross", title="The Adoration of the Cross", is_chant=True)
                elif sl.leaf == 246 and (current is None or current.part_key != "mass_of_the_presanctified") and "mass_of_the_presanctified" not in used_parts:
                    _flush_intro_rubrics()
                    _flush_current()
                    current = _WorkingPart(part_key="mass_of_the_presanctified", title="Mass of the Presanctified", is_chant=False)

            row_eng = row.right_text or row.full_text
            row_lat = row.left_text

            if row.kind == "station":
                st_clean = missal_repairs.repair_text_tokens(
                    missal_tempora_repairs.apply_temporal_text_repairs(spec.mass_id, row.full_text, is_latin=False),
                    is_latin=False,
                )
                if not found_station:
                    found_station = re.sub(r"^.*?\bat\s+", "", st_clean).rstrip(".")
                    intro_rubrics.append(st_clean)
                elif spec.roman_station:
                    # Avoid duplicating OCR-garbled `The Station is at ...` when clean Station metadata is already set.
                    rem_after_station = re.sub(
                        r"^.*?\bSt(?:ation|at\w*|lft\w*|l\w*)\.?\s+\S{0,8}\s*at\s+(?:St\.\s*)?[^.\n]+\.?\s*",
                        "",
                        st_clean,
                        flags=re.IGNORECASE,
                    ).strip()
                    if rem_after_station and rem_after_station != st_clean:
                        intro_rubrics.append(rem_after_station)
                    elif len(st_clean) > 22 and not re.search(r"\bStation\b.*\bat\b", st_clean, re.IGNORECASE):
                        intro_rubrics.append(st_clean)
                else:
                    intro_rubrics.append(st_clean)
                continue

            # Section headings (e.g. `AT THE BLESSING OF THE PALMS`, `AT THE MASS`)
            if row.kind == "heading":
                htxt = row.full_text.strip()
                matched_ctx = False
                for ctx_re, ctx_key, ctx_label in _SECTION_CONTEXT_HEADINGS:
                    if ctx_re.search(htxt):
                        _flush_current()
                        section_prefix = "" if ctx_key == "mass" else ctx_key
                        matched_ctx = True
                        break
                if matched_ctx:
                    continue
                # Check if standalone part heading like `Collects.`, `Secrets.`, `Hymn.`, `Sequent.`
                lbl_hit = _detect_part_label(htxt)
                if lbl_hit:
                    _flush_intro_rubrics()
                    _flush_current()
                    pk, ptitle, rem, is_ch = lbl_hit
                    current = _WorkingPart(part_key=pk, title=ptitle, is_chant=is_ch)
                    if rem:
                        current.eng_lines.append(rem)
                    continue
                # Ignore repeated Mass title headers (e.g. `FIRST SUNDAY OF ADVENT.`) at top of Mass
                if len(htxt) > 3 and not parts_out and current is None:
                    continue
                if current is not None:
                    current.rubric_lines.append(htxt)
                else:
                    intro_rubrics.append(htxt)
                continue

            # Christmastide Prayers has 3 grouped numbered sections (`Collects.`, `Secrets.`, `Post-Communions.`)
            if spec.mass_id == "christmastide_prayers" and re.match(r"^1\.\s+T[hl*]", row_eng):
                if current is not None and current.part_key == "secret":
                    _flush_current()
                    current = _WorkingPart(part_key="postcommunion", title="Post-Communion", is_chant=False)
                    current.eng_lines.append(row_eng)
                    continue

            # Holy Saturday Supplement Prophecies `1..12` (preserve exact numbers 01..12 regardless of OCR)
            if spec.mass_id == "holy_saturday":
                hs_prop: Optional[Tuple[str, str]] = None
                if sl.leaf == 1102 and re.search(r"beginning\s+God\s+created|iM'Xii\.iinii/", row_eng, re.I):
                    hs_prop = ("prophecy_01", "Prophecy 1")
                elif sl.leaf == 1104 and re.match(r"^2\.\s+.*Noe", row_eng):
                    hs_prop = ("prophecy_02", "Prophecy 2")
                elif sl.leaf == 1107 and re.search(r"tempted\s+Abraham", row_eng, re.I):
                    hs_prop = ("prophecy_03", "Prophecy 3")
                elif sl.leaf == 1108 and re.search(r"morning\s+wat", row_eng, re.I):
                    hs_prop = ("prophecy_04", "Prophecy 4")
                elif sl.leaf == 1109 and 1090 <= row.y0 <= 1140 and "inheritance" in row_eng.lower():
                    hs_prop = ("prophecy_05", "Prophecy 5")
                elif sl.leaf == 1110 and 820 <= row.y0 <= 870 and re.search(r"land|Isra|lanwl|Israel", row_eng, re.I):
                    hs_prop = ("prophecy_06", "Prophecy 6")
                elif sl.leaf == 1111 and re.search(r"hand\s+of\s+the\s+Lord", row_eng, re.I):
                    hs_prop = ("prophecy_07", "Prophecy 7")
                elif sl.leaf == 1112 and re.search(r"seven\s+women", row_eng, re.I):
                    hs_prop = ("prophecy_08", "Prophecy 8")
                elif sl.leaf == 1113 and 1830 <= row.y0 <= 1880 and re.search(r"Moses\s+wrote", row_eng, re.I):
                    hs_prop = ("prophecy_11", "Prophecy 11")
                elif sl.leaf == 1114 and row.y0 >= 2000 and re.search(r"Nabuchodon|King\s+Nab|12\s+I", row_eng, re.I):
                    hs_prop = ("prophecy_12", "Prophecy 12")
                if hs_prop is not None:
                    _flush_intro_rubrics()
                    _flush_current()
                    current = _WorkingPart(part_key=hs_prop[0], title=hs_prop[1], is_chant=False)
                    if row.margin_cue:
                        current.margin_cues.append(row.margin_cue)
                    current.eng_lines.append(row_eng)
                    continue

            # Margin Scripture cue on a Reading / Prophecy starts a new part immediately!
            if row.margin_cue:
                if (
                    spec.mass_id == "holy_saturday"
                    and sl.leaf in {1104, 1105, 1106}
                    and current is not None
                    and current.part_key == "prophecy_02"
                ):
                    current.margin_cues.append(row.margin_cue)
                    if row.full_text:
                        current.eng_lines.append(row.full_text)
                    continue
                _flush_intro_rubrics()
                _flush_current()
                cue_norm = missal_tempora_repairs.normalize_scripture_cue_for_parser(row.margin_cue)
                lbl_hit = _detect_part_label(cue_norm)
                if lbl_hit:
                    pk, ptitle, rem, is_ch = lbl_hit
                elif re.search(r"prophec", cue_norm, re.IGNORECASE) or "prophec" in section_prefix:
                    pk, ptitle, is_ch = "prophecy", "Prophecy", False
                elif re.search(r"\bthat\s+t[il]me\b", row.full_text[:45], re.IGNORECASE):
                    pk, ptitle, is_ch = "gospel", "Gospel", False
                elif re.match(
                    r"^(?:IN|TN|JN|JX)\s+those\s+days|^(?:THUS|mHTTS)\s+saith\b",
                    row.full_text.strip(),
                    re.IGNORECASE,
                ) and spec.season in {"lent", "holy_week", "ember_days"}:
                    pk, ptitle, is_ch = "lesson", "Lesson", False
                else:
                    pk, ptitle, is_ch = "epistle", "Epistle", False
                current = _WorkingPart(part_key=pk, title=ptitle, is_chant=is_ch)
                current.margin_cues.append(row.margin_cue)
                if row.full_text:
                    current.eng_lines.append(row.full_text)
                continue

            # Check for part starter on left column (`2col` / `left`) or single column (`full`)
            probe = row_lat if row.kind == "2col" and row_lat else row_eng
            lbl_hit = _detect_part_label(probe)
            if not lbl_hit and row.kind == "2col" and row_eng:
                probe = row_eng
                lbl_hit = _detect_part_label(probe)
            if (
                lbl_hit
                and row.kind == "2col"
                and probe == row_eng
                and current is not None
                and current.part_key == "anthem"
                and lbl_hit[0] == "anthem"
                and row_lat
                and row_lat[0].islower()
            ):
                current.lat_lines.append(row_lat)
                if lbl_hit[2]:
                    current.eng_lines.append(lbl_hit[2])
                continue
            if lbl_hit and spec.mass_id == "good_friday" and lbl_hit[0] in {"offertory", "secret", "communion", "postcommunion"}:
                lbl_hit = None
            if lbl_hit:
                _flush_intro_rubrics()
                _flush_current()
                pk, ptitle, rem_probe, is_ch = lbl_hit
                current = _WorkingPart(part_key=pk, title=ptitle, is_chant=is_ch)
                if row.kind == "2col":
                    if not is_ch:
                        # Non-chant splits (e.g. `Prophecy 9, Exod. 12. In || those days...` or
                        # `P. Com. We have partaken... || Lord...`) never emit Latin prose.
                        combined_parts = [p for p in (rem_probe, row_eng) if p]
                        combined = " ".join(combined_parts).strip()
                        if combined:
                            current.eng_lines.append(combined)
                        if rem_probe and re.search(r"\d|\bchap\.", rem_probe):
                            current.margin_cues.append(rem_probe)
                    elif probe == row_lat:
                        if rem_probe:
                            current.lat_lines.append(rem_probe)
                        eng_part = _detect_part_label(row_eng)
                        eng_val = eng_part[2] if eng_part else row_eng
                        if eng_val:
                            current.eng_lines.append(eng_val)
                    else:
                        if row_lat:
                            current.lat_lines.append(row_lat)
                        if rem_probe:
                            current.eng_lines.append(rem_probe)
                else:
                    if rem_probe:
                        current.eng_lines.append(rem_probe)
                    elif probe:
                        current.eng_lines.append(probe)
                continue

            # Structural flow fallback: a genuine bilingual `2col` chant block cannot silently
            # attach to a `full`-width non-chant prayer/reading, nor fall into `intro` before Mass chants.
            if spec.mass_id != "good_friday" and not (spec.mass_id == "holy_saturday" and sl.leaf >= 1102) and row.kind == "2col" and row_lat and row_eng:
                lat_h, eng_h = missal_hocr.classify_temporal_language_hints(row_lat)
                if lat_h > eng_h and lat_h >= 2:
                    auto_chant: Optional[Tuple[str, str]] = None
                    if current is None and section_prefix == "" and not parts_out:
                        auto_chant = ("introit", "Introit")
                    elif current is None and section_prefix in {"blessing_ashes", "blessing_palms", "paschal_candle"}:
                        auto_chant = ("anthem", "Anthem")
                    elif current is not None and not current.is_chant:
                        ck = current.part_key
                        if ck.startswith(("collect", "prayer", "epistle", "lesson", "prophecy")):
                            auto_chant = ("tract", "Tract") if "gradual" in used_parts or ck.startswith("prophecy") else ("gradual", "Gradual")
                        elif ck in {"gospel", "passion"}:
                            auto_chant = ("offertory", "Offertory")
                        elif ck in {"secret", "preface"}:
                            auto_chant = ("communion", "Communion")
                    if auto_chant is not None:
                        _flush_intro_rubrics()
                        _flush_current()
                        current = _WorkingPart(part_key=auto_chant[0], title=auto_chant[1], is_chant=True)
                        current.lat_lines.append(row_lat)
                        current.eng_lines.append(row_eng)
                        continue

            # Structural flow fallback: transition out of a `2col` chant into a `full` prose opening
            # when OCR severely mangled `Collect.` / `Epistle,` / `Gospel,` / `Secret.` / `P. Com.`.
            if spec.mass_id != "good_friday" and current is not None and current.is_chant and row.kind == "full" and not _RUBRIC_ONLY_LINE_RE.match(row.full_text):
                ft = row.full_text.strip()
                ft_gospel_probe = re.sub(r'^[\s^•*"«»\'\\/|{}()]+', "", ft)
                auto_prose: Optional[Tuple[str, str]] = None
                if re.match(r"^(?:[A-Za-z.*,<>\"^]+\s+)?(?:AT|A\s+T|[IJ*{]\s*T|T)\s+th[ae]t\s+t[il|ha][mn]e\b", ft_gospel_probe, re.IGNORECASE):
                    auto_prose = ("gospel", "Gospel")
                elif re.match(r"^(?:\.,\s*)?(?:[A-Za-z0-9.*,<>\"'^/\\|:-]+\s+){0,4}(?:BRETHREN|T\)RETHREN|pRETHREN|RETHREN|DRETHKEX|DEARLY|TvEAKLY|EARLY|PAUL,\s+a|GOD,\s+who)\b", ft):
                    auto_prose = ("epistle", "Epistle")
                elif re.match(r"^(?:IN|TN|JN|JX)\s+those\s+days|^(?:THUS|mHTTS)\s+saith\b", ft):
                    auto_prose = ("lesson", "Lesson")
                elif re.match(r"^(?:[OF0o]\\?\s+God|Almighty|Grant|Stir\s+up|Keep|O\s+Thou|T7\s+EEP|TJAVTNG|Having\s+received|May\s+Thy|Pour\s+forth|Refreshed|Filled\s+with|Mercifully|We\s+beseech)", ft, re.IGNORECASE):
                    if current.part_key == "introit":
                        auto_prose = ("collect", "Collect")
                    elif current.part_key == "offertory":
                        auto_prose = ("secret", "Secret")
                    elif current.part_key == "communion":
                        auto_prose = ("postcommunion", "Post-Communion")
                if auto_prose is not None:
                    _flush_intro_rubrics()
                    _flush_current()
                    current = _WorkingPart(part_key=auto_prose[0], title=auto_prose[1], is_chant=False)
                    current.eng_lines.append(row.full_text)
                    continue

            # Inside existing part (or pre-Introit intro rubric)
            if current is None:
                if not parts_out and row.kind == "full" and row.full_text.strip():
                    ft_pre = row.full_text.strip()
                    if re.match(
                        r"^(?:ROP\s+down|DROP\s+down|THOU\s+art\s+near|BE\s+mindful,\s+O\s+Lord|O\s+GOD,\s+when\s+Thou|T\s*ET\s+my\s+mouth|rpilK\s+charity|THE\s+charity\s+of\s+God|DICIT\s+Dominu[hs])",
                        ft_pre,
                        re.IGNORECASE,
                    ):
                        _flush_intro_rubrics()
                        current = _WorkingPart(part_key="introit", title="Introit", is_chant=False)
                        current.eng_lines.append(ft_pre)
                        continue
                    if intro_rubrics and re.search(r"(?:last\s+Sunday|p\.\s*70|Itwt\s+Sunday)", intro_rubrics[-1], re.IGNORECASE) and re.match(
                        r"^(?:[OF0o]\\?\s*God|A\s*LMIGHTY|GRANT)\b",
                        ft_pre,
                        re.IGNORECASE,
                    ):
                        _flush_intro_rubrics()
                        current = _WorkingPart(part_key="collect", title="Collect", is_chant=False)
                        current.eng_lines.append(ft_pre)
                        continue
                # Some pages begin immediately with collect/prayer after cross-ref rubric
                if parts_out and row.kind == "full" and _RUBRIC_ONLY_LINE_RE.match(row_eng):
                    parts_out[-1].setdefault("rubrics", []).append(row_eng)
                else:
                    intro_rubrics.append(row.full_text or f"{row_lat} {row_eng}".strip())
                continue

            if row.kind == "2col":
                if current.is_chant:
                    lat_h, eng_h = missal_hocr.classify_temporal_language_hints(row_lat)
                    lat_r, eng_r = missal_hocr.classify_temporal_language_hints(row_eng)
                    both_eng_rubric = bool(
                        row_lat
                        and lat_h == 0
                        and (
                            eng_h >= 2
                            or _RUBRIC_ONLY_LINE_RE.match(row_lat)
                            or "page " in row_lat.lower()
                            or "choir" in row_lat.lower()
                            or re.match(r"^(?:Two|T[wtv]o|Tt»o)\s+(?:Cantor|Oantor|Choir)", row_lat, re.IGNORECASE)
                            or (eng_h >= 1 and "middle of" in row_eng.lower())
                        )
                        and eng_r >= lat_r
                    )
                    if both_eng_rubric:
                        current.rubric_lines.append(f"{row_lat} {row_eng}".strip())
                    else:
                        if row_lat and not (eng_h > lat_h and lat_h == 0 and _RUBRIC_ONLY_LINE_RE.match(row_lat)):
                            lat_cleaned = re.sub(
                                r"^(?:Another(?:\s+Anthem)?|Gradual|Tract|Offert(?:ory)?|Secret|Collect|Post[- ]?Comm(?:union)?|Comm(?:union)?)\.\s+",
                                "",
                                row_lat.strip(),
                                flags=re.IGNORECASE,
                            )
                            lat_cleaned = re.sub(
                                r"(?:(?<=[.,;:])|^)\s*(?:Another(?:\s+Anthem)?|Gradual|Tract|Offert(?:ory)?|Secret|Collect|Post[- ]?Comm(?:union)?|Comm(?:union)?)\.?$",
                                "",
                                lat_cleaned,
                                flags=re.IGNORECASE,
                            ).strip()
                            if lat_cleaned and not re.match(r"^(?:p(?:age)?\.?\s*\d+|as\s+on\b|Others\b)", lat_cleaned, re.IGNORECASE):
                                current.lat_lines.append(lat_cleaned)
                        if row_eng:
                            current.eng_lines.append(row_eng)
                else:
                    combined = " ".join(p for p in (row_lat, row_eng) if p).strip()
                    if combined:
                        current.eng_lines.append(combined)
            elif row.kind == "left":
                # Could be continuation of Latin chant or narrow left English wrap
                lat_h, eng_h = missal_hocr.classify_temporal_language_hints(row.full_text)
                left_is_english_wrap = bool(
                    re.search(r"\b(?:whole|father|posture|earth|heaven|god|lord|men|page|no\.|chapter|other|collect|through|dwell)\b", row.full_text, re.IGNORECASE)
                    or re.match(r"^\s*No\.\s*\d", row.full_text, re.IGNORECASE)
                )
                if current.is_chant and current.lat_lines and (lat_h > eng_h or (lat_h == eng_h and not left_is_english_wrap)) and not _RUBRIC_ONLY_LINE_RE.match(row.full_text):
                    current.lat_lines.append(row.full_text)
                else:
                    current.eng_lines.append(row.full_text)
            elif row.kind == "right":
                current.eng_lines.append(row.full_text)
            else:
                if _RUBRIC_ONLY_LINE_RE.match(row.full_text):
                    current.rubric_lines.append(row.full_text)
                else:
                    current.eng_lines.append(row.full_text)

    _flush_intro_rubrics()
    _flush_current()
    return parts_out


def build_temporal_division(
    specs: Sequence[missal_tempora_spec.TemporalMassSpec],
    raw_pages: Sequence[str],
    citation_parser: Any,
    valid_dr_nodes: Set[str],
    work_slug: str,
    work_title: str,
    division_title: str,
    division_file_id: str,
    build_node_fn: Callable[..., Dict[str, Any]],
) -> Dict[str, Any]:
    """Build one complete Temporal Cycle JSON payload (`02_...` or `03_...`)."""
    all_nodes: List[Dict[str, Any]] = []
    mass_index: List[Dict[str, Any]] = []

    for spec in specs:
        nodes = parse_temporal_mass(
            spec=spec,
            raw_pages=raw_pages,
            citation_parser=citation_parser,
            valid_dr_nodes=valid_dr_nodes,
            build_node_fn=build_node_fn,
        )
        all_nodes.extend(nodes)
        m_entry: Dict[str, Any] = {
            "id": spec.mass_id,
            "title": spec.title,
            "division": "tempora",
            "season": spec.season,
            "liturgical_color": spec.liturgical_color,
        }
        if spec.liturgical_rank:
            m_entry["liturgical_rank"] = spec.liturgical_rank
        if spec.roman_station:
            m_entry["roman_station"] = spec.roman_station
        if spec.feast_date:
            m_entry["feast_date"] = spec.feast_date
        if nodes:
            m_entry["start_node"] = nodes[0]["id"]
            m_entry["node_count"] = len(nodes)
        mass_index.append(m_entry)

    return {
        "schema_version": "1.0.0",
        "work": work_slug,
        "work_title": work_title,
        "division": "tempora",
        "division_title": division_title,
        "section_id": division_file_id,
        "source_edition": "The Roman Missal Adapted to the Use of the Laity (Westminster 1913/1920 Edition)",
        "mass_index": mass_index,
        "nodes": all_nodes,
    }
