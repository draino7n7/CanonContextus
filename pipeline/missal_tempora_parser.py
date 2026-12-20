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

import json
from pathlib import Path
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
    ("introit", "Introit", re.compile(r"^(?!\s*(?:Introit|Intruit|lntroit|Jutfoit)[,\s]+(?:Gradual|Grad\.|<Jrat|Jratluat))(?=(?:Introit|Introti|Introir|Introif|Intrmt|Intruit|IntraiL|Intnit|Introlt|Irtroit|Ivtroit|htroit|lntroit|tntroit|jntroit|Intrift|7»<roif|tniroit|tninit|Mfait|btroit|strait|Strait|utroit|ntroit|fntroif|fatroit|tutroit|fiurott|hurtnt|ht\.-oit|lati-oit|lMir,?t|l,t\.-ttit|t\.-ttit|ink-nit|Mnrit|Mrrft|Utrxt|Mroit|fntrmt|fm;-it|Jntrott|Jnfrit|Mt-oit|httroit|Mrt,?it|Intrrit|Mtm\*|I['’]?[it]['’]?wt|M[ti]r[o]?[aiu]?t|tntroik|fa\s+trait)(?:[.,:;\s*]|$))(?:Introit|Introti|Introir|Introif|Intrmt|Intruit|IntraiL|Intnit|Introlt|Irtroit|Ivtroit|htroit|lntroit|tntroit|jntroit|Intrift|7»<roif|tniroit|tninit|Mfait|btroit|strait|Strait|utroit|ntroit|fntroif|fatroit|tutroit|fiurott|hurtnt|ht\.-oit|lati-oit|lMir,?t|l,t\.-ttit|t\.-ttit|ink-nit|Mnrit|Mrrft|Utrxt|Mroit|fntrmt|fm;-it|Jntrott|Jnfrit|Mt-oit|httroit|Mrt,?it|Intrrit|Mtm\*|I['’]?[it]['’]?wt|M[ti]r[o]?[aiu]?t|tntroik|fa\s+trait)(?!\s*(?:,|and)\s*(?:Grad|Gradual|<Jrat|Jratluat)|,?\s*&c\.?\s*:?\s*Puer\b)(?:[.,:;\s*]+|$)", re.IGNORECASE), True),
    ("introit", "Introit", re.compile(r"^(?:Introit|Introti|Introir|Introif|Intrmt|Intruit|IntraiL|Intnit|Introlt|Irtroit|Ivtroit|htroit|lntroit|tntroit|jntroit|Intrift|Mfait|btroit|strait|Strait|utroit|ntroit|fntroif|fatroit|tutroit|fiurott|hurtnt|lati-oit|lMir,?t|l,t\.-ttit|t\.-ttit|Mnrit|Mrrft|Utrxt|Mroit|fntrmt|fm;-it|Jntrott|Jnfrit|Mt-oit|httroit|Mrt,?it|Intrrit|Mtm\*|I['’]?[it]['’]?wt|tntroik|fa\s+trait)(?:[.,:;\s*]+|$)", re.IGNORECASE), True),
    ("postcommunion", "Post-Communion", re.compile(r"^(?:(?:[PF/\\]+['’]?(?:\.\s*|\s+)|['’]?\.\s*)(?:\*+m|C(?:[au]m|[aou'»*]+n?|[ao]m|OM|o\s*IKS|on|em|ot[*]?|mn|in|m\*?|['’]?n)|[<(]?[*]?[mM]+[«•]*|«•»|O>[wm]|<\?«•»\.?|t[oa]\*)|f\.\s*(?:Com|O[bh][mn])|1['’]\.\s*C(?:om[».]*|o\s*IKS)|<\?\.\s*Com|\?\.\s*Com|\?\s*Com|'\.\s*0m-|'\.\s*Com|/\s*\\?['’]?\.\s*C[au]m|Post[- ]?Comm(?:union)?|Post[- ]?Com\.?|Pott-Comt?)(?:[.,:;*]+\s*|\s+)", re.IGNORECASE), False),
    ("postcommunion", "Post-Communion", re.compile(r"^(?:[•'\.]\s*(?:COM|Com)|0m-lfA-Y|P\.?\s*to\*[.,]?)(?:\.\s*|\s+|$)"), False),
    ("communion", "Communion", re.compile(r"^(?:The\s+C['’]?[ow»]m+|Comm(?:union)?|Comm\.|Com\.|Cam\.(?=\s+[A-Z])|[(,'’]+omm|C['’]?onwi|Oomm|O>nim|OMWTO|Camm|OMMNI|C[o0][wm]+m?|C['’]imm?\.|Cmnm|cnmm|Cb«|Cvmm|CtoMM|Ctowm|Cnmut|Contm|Comtu|CWiiu|Cunt|Ckfwt|C/iNtn|Comin|Cmmn|Cowim|I'oium|f\.,mm|t'ow>|Cmii\.>\*|to/nun|rvw»m|Om»|Ooi[,.»]+|On\*\.(?=\s+(?:Thou|The|Blessed|Amen|Father|He\b|Lord|O\b))|<\s*•[:,„]+\.?)(?:[.,:;*]+\s*|\s+)", re.IGNORECASE), True),
    ("prayer_over_people", "Prayer over the People", re.compile(r"^(?:Prayer\s+over\s+th[ec]\s+People|(?:Over|Orer|Ovf|°Vfr)\s+th[ect](?:\s+p[eo0]{2,}pl[ec]|\s+ptopit\.?|\s+peojrtc\.?|\s+people\.?)?(?=\s+(?:p[eo0]{2,}pl[ec]|[\"']*?(?:MAY|If\s*AY|I\s*f\s*AY|[IM]T\s*AY|GRANT|BE|ALMIGHTY|HELP|WE|O\s+GOD|PROTECT|p?eople))))[.,:;\s]*", re.IGNORECASE), False),
    ("collect", "Collect", re.compile(r"^(?:Col+[eu]c?t?s?|Collsct|Colltct|Colltrt|ColUct|Coilect|Cotlert|Colifct|CalUct|CoiUet|Coll[*]{2,}|Coitm|MUct|OMtet|OelUct|Cnlltctt|Cnl['’]?ect|CotiKt|CMrct|Dotlert|Cdltct|Cwa\.1|Wltct|cotltct|OolUct|Oolltct|Oolleet|<\?oii,?ct|OriUet|Cvlltct|ColUet|4Mhct|<\*U\*ct|Ml\*\*|Fniff(?=\.)|Co\"\"-\'|Co[\"']{2}-['’]?)(?:[.,:;*]+\s*|\s+(?=(?:ALMIGHTY|GOD|GRANT|O\s+GOD|STIR|INCLINE|KEEP|MAKE|p?RACIOUSLY|WE\b|BE\b|\"?[IM]T\s+AY|p\.|page\b|No\.|as\s+on))|\s*$)", re.IGNORECASE), False),
    ("collect", "Collect", re.compile(r"^\(Wert\.\s+"), False),
    ("prayer", "Prayer", re.compile(r"^(?:Prayer|frayer|Pray\*,-)(?:[.,:;]+(?:\s+|$)|\s*$)"), False),
    ("epistle", "Epistle", re.compile(r"^(?:(?-i:Up\.|Ep\.|Sp\.)(?=\s+(?:[12]\s*)?(?:BRETHREN|DEARLY|PAUL|I\s+beseech|GOD,|Rom|Cor|Gal|Eph|Phil|Col|Thess|Heb|Tim|Tit|Pet|Jas))|(?:Epist(?:le)?|Epi[ts]t?|Epittit|Epitt|Bpist|Kpist|Kpitt|Kpiitir|Epiet|Bputir|Bput(?:\.\^)?|Spitt|Spist|Sp[Uu]ti|Spittle(?=\s*,\s*Rom)|tp\.\.(?=\s*[iA-Z])|Eiri\*t|Fji\*tU|E['’]?p[*t.,]+|EP\*t|EPi»t|Epiitu|Bfitt|Brittle|B/\.\.V|Bp\.|Uu\.|Bpi\.t\.|B\?»t|A>xf\.|gpitt|£>«\.«<|EftlttU|KIHH[.,\\\s]+rvw|A>«/\.?\s*oal)(?:[.,:;^]+\s*|\s+))", re.IGNORECASE), False),
    ("lesson", "Lesson", re.compile(r"^(?:[Ll]esson|Less|Lect|Lest|Lta|Laton|Ltnon|Lttton|Lesa|Luon|Lmon|TsewH|Leuon|Isuon|LfMon|LCUOH|L\*\*f\.?|U\*\*n|I\*\*™|Luson|Ltuvn|Lttvm|Lttvn|fawn|lAitoni|Usfcm)(?:[.,:;,]+\s*|\s+(?=[A-Za-z0-9\\]))"), False),
    ("prophecy", "Prophecy", re.compile(r"^(?:(?:First|Second|Third|Fourth|Fifth|Sixth|Seventh|Eighth|Ninth|Tenth|Eleventh|Twelfth|Tlrird|fir\*\s*fropktfy)\s+Proph[ec]c?[iy]|fir\*\s*fropktfy|Prophecy\s+\d+|Proph\.\s*\d*|Propk\.?\s*\d*|froph\.?\s*\d*|fnypk\.?\s*\d*|Prop\*\.\s*\*|Pnph\.?\s*\d*)[.,:;\s•]+", re.IGNORECASE), False),
    ("gradual", "Gradual", re.compile(r"^(?:Grad(?:ual)?|Gradwil|GraJuxl|Grailutd|Grail|GnuL|GracL|GrtuiunL|Gftvdktii|Gmdnal|Qrwtuai|Gnulail|\(?hadual|Tiraiiuai|Orruiuai|Orwlual|&rad|\(irmlnal|Gi-adunl|G\s*r[ao][id]\.|Gmdu['’]?th[ae]|ftra\.?itiai|GnutwU|Gr['’]?o\'?liioi|Gro['’]liioi|lrl[.,'’]+l|OrnA\.)(?:[.,:;]+\s*|\s+)", re.IGNORECASE), True),
    ("tract", "Tract", re.compile(r"^(?:Tract|Trart|Trad|TVorf|Traft|TVact|fft\^t|\(?trod)[.,:;\s]+", re.IGNORECASE), True),
    ("sequence", "Sequence", re.compile(r"^(?:Sequen(?:ce|t)|Stqutnce|f>tqv\.fn<e|Ssquenet)[.,:;\s]+", re.IGNORECASE), True),
    ("gospel", "Gospel", re.compile(r"^(?:(?-i:Gospel)(?=(?:\s*[.,:;]|\s+(?-i:[A-Z])|\s+(?:as\s+on|from\s+the|Matt|Mark|Luke|John)))|Gosp|Gnsp\w*|Goap|Gusp|G0sp|G08p|G0xp|Gotp|Ootp|Qotp|9o\*p|9otp|Go»p|Go\*p\?l|Qo\*p(?:tl)?|0<tp|0«tp|Ooip|ueip|Bospel|Oospel|Giu,?p|Gap|Gasp|GO\*P|Go\*pft|tto\*p|v<wjW|Oov-?|fop|fingprl?t|finsprl|\(toy|vw\.?l|Go»,>|<\*\*\xbbT|•?Go\*\?-?|Q\*\*f\*l|0M\]»\.,y«\*M|«<MP|\(rotpei|\(?imp|\(?kup|\(?h»!>?|<\?»T|&MP|&\*p|Qorprl|tinspel|ikuptl|Gf\)o[^\s]*|fio\*l\*i|fhtf|G\*rl|ffosp|li>i-;\^l|Go\*!\*!|G°8Pi)(?:[.,:;]+\s*|\s+)", re.IGNORECASE), False),
    ("passion", "The Passion", re.compile(r"^(?:\"?T[hi]?[ce]\s+Pa(?:ss?i|ad|x+i?)on\s+of\s+[Oo]ur\s+Lord\b)", re.IGNORECASE), False),
    ("secret", "Secret", re.compile(r"^(?:Secret|Secrt|Secnt|Sccrft|Seci-?tt?|Sfcrtt[Ji]*|Soerrt[i]?|Beertt|Seer\*?|5\*cr«<|ncrn|8\*\*t|flcrn|Stcrtt|8tcrt|5\*cr««|Beeret|S-ent|Sxrett|Swrt|&crtt|&cret|&ertt|&rrei\*|9terei|tkcrtt|Seertt|Oteret|Otertt|Btcr\*|ftf(?=\.\s*(?:DE|BE|WE|MAY|GRANT|SANCTIFY))|S[ec]crets?)(?:\s*[.,:;*]+\s*|\s+(?=(?:[A-Z]|as\b|in\b|on\b|page\b|p\.|No\.))|\s*$)", re.IGNORECASE), False),
    ("offertory", "Offertory", re.compile(r"^(?:Offert(?:ory)?|Offer\s*-?[it]\.?|Off\*\s*-[il]\.?|Off'i-t|Off-\s*:\s*ft|Offi?\.?-[ft]t|Offeri|Oferi|Ofert|Offtrt|Offrrt|Ojfert|Gffert|0/rrt|0/erL|0/[Tt]t\*ry|0/[ef]r?t|0ffert|ofrrt|Off-\.rtory|O/trtonj|fijfertttry|0/trt\.|Otf'?\.t\.|Ojfe'i't\.?|Of\s*en\.|Ofierto(?:,-\s*!!)?|0/rrtufn|0/frtin-ft|n/\.?,inrt|\('/rtm-y|Ofvrt|f\)f\.,-u>r>/\.|Ciffn-toi-y|Oft,?\s*-?torn|»fftl-u>r»|fftl-u>r»|fftl-u>r|Offn-im-y|off[.,\\/-]+[a-z*\\-]+)(?:[.,:;]+\s*|\s+)", re.IGNORECASE), True),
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
    (re.compile(r"(?:AT\s+THE\s+)?BLESSING\s+OF\s+(?:THE\s+)?PALMS|THE\s+BLESSING\s+OF\s+PALMS", re.IGNORECASE), "blessing_palms", "Blessing of the Palms"),
    (re.compile(r"AT\s+THE\s+PROCESSION", re.IGNORECASE), "procession", "The Procession"),
    (re.compile(r"AT\s+TH[EKH]\s+MA(?:SS|W)|^AT\s+MA(?:SS|W)\.?$|^THE\s+MASS\.?$", re.IGNORECASE), "mass", "At the Mass"),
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
    r"Then\s+are\s+(?:sung|said)|Tken\s+art\s+ran|Lights\s+are\s+not\s+carried\s+at\s+the\s+Gospel|"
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
    cleaned = re.sub(
        r"(?:,\s*|\s+)as\s+(?:on|in)\s+p\.?\s*\d+\.?\s*$|[,.;:\s]*p\.?\s*(?:\d+\.?|[ivxlc]+\.?)?\s*$",
        "",
        cleaned,
        flags=re.IGNORECASE,
    )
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
                apply_node_repairs=True,
                apply_post_repairs=True,
            )
            for line in l_lines
        ]
        eng_lines_clean = [
            missal_tempora_repairs.apply_temporal_text_repairs(
                local_id,
                missal_repairs.repair_text_tokens(missal_hocr.clean_missal_text(line), is_latin=False),
                is_latin=False,
                apply_node_repairs=True,
                apply_post_repairs=True,
            )
            for line in e_lines
        ]
        lat_clean = missal_tempora_repairs.apply_temporal_text_repairs(
            local_id, "\n".join(line for line in lat_lines_clean if line), is_latin=True
        )
        eng_clean = missal_tempora_repairs.apply_temporal_text_repairs(
            local_id, "\n".join(line for line in eng_lines_clean if line), is_latin=False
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


def _detect_part_label(
    text: str,
    *,
    allow_unmarked_collect: bool = False,
    prev_part_key: str = "",
) -> Optional[Tuple[str, str, str, bool]]:
    """Return `(part_key, display_title, remainder_text, is_chant)` if row starts a liturgical part."""
    stripped = re.sub(r'^[\\/"\'«»•,*{}\s]+', "", text.strip())
    if not stripped:
        return None
    for part_key, title, pat, is_chant in _PART_LABEL_PATTERNS:
        m = pat.match(stripped)
        if m:
            matched_lbl = m.group(0)
            rem = stripped[m.end() :].strip()
            # Guard against OCR-corrupted `Secr.` (`Otf'.t.` / `Otkert.`) misread as a second Offertory prayer.
            if (
                part_key == "offertory"
                and prev_part_key == "offertory"
                and re.match(
                    r"^(?:[^A-Za-z]{0,5})?(?:GRANT|WE|DO\b|MAY\b|MERCIFULLY|SANCTIFY|RECEIVE|DECEIVE|APPEASED|BE\b|BLESS|HEAR|ACCEPT)",
                    rem,
                    re.IGNORECASE,
                )
            ):
                return "secret", "Secret", rem, False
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
    seen_full_prose: bool = False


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


_SUPPLEMENT_PAGE_RE = re.compile(
    r"(?:\b[Ss]upplement,?\s*(?:p(?:ages?)?\.?\s*)?(?:S\.?\s*)?|(?<![A-Za-z])p(?:ages?)?\.?\s+S\.?\s*|(?<![A-Za-z])p\.S\.?\s*)(\d{1,3})\b"
)

_DR_VERSE_CACHE: Optional[Dict[str, Dict[int, Dict[int, str]]]] = None
_DR_SHINGLE_INDEX_CACHE: Optional[Dict[Tuple[str, str, str, str], List[Tuple[str, int, int]]]] = None

_DR_ALIGNMENT_WORD_MAP: Dict[str, str] = {
    "shew": "show",
    "shewed": "showed",
    "sheweth": "showeth",
    "shewing": "showing",
    "ye": "you",
    "chanty": "charity",
    "tilled": "filled",
    "tiled": "filled",
    "raid": "said",
    "band": "hand",
    "bands": "hands",
    "tie": "he",
    "tile": "the",
    "deceive": "receive",
    "rates": "gates",
    "innocents": "innocence",
}

_PAIRED_BOOK_GROUPS: Dict[str, Tuple[str, ...]] = {
    "1Cor": ("1Cor", "2Cor"),
    "2Cor": ("2Cor", "1Cor"),
    "1Pet": ("1Pet", "2Pet"),
    "2Pet": ("2Pet", "1Pet"),
    "1Tim": ("1Tim", "2Tim"),
    "2Tim": ("2Tim", "1Tim"),
    "1Thess": ("1Thess", "2Thess"),
    "2Thess": ("2Thess", "1Thess"),
    "1John": ("1John", "2John", "3John", "John"),
    "John": ("John", "1John"),
    "Isa": ("Isa",),
    "Ezek": ("Ezek",),
}

_GOSPEL_BOOKS: Tuple[str, ...] = ("Matt", "Mark", "Luke", "John")
_EPISTLE_BOOKS: Tuple[str, ...] = (
    "Rom", "1Cor", "2Cor", "Gal", "Eph", "Phil", "Col",
    "1Thess", "2Thess", "1Tim", "2Tim", "Tit", "Philem", "Heb",
    "Jas", "1Pet", "2Pet", "1John", "2John", "3John", "Jude", "Acts", "Rev",
)

_DR_BOOK_ABBR_LABELS: Dict[str, str] = {
    "Gen": "Genesis", "Exod": "Exodus", "Lev": "Leviticus", "Num": "Numbers", "Deut": "Deuteronomy",
    "Jos": "Josue", "Judg": "Judges", "Ruth": "Ruth", "1Kgs": "1 Kings", "2Kgs": "2 Kings",
    "3Kgs": "3 Kings", "4Kgs": "4 Kings", "1Chr": "1 Paralipomenon", "2Chr": "2 Paralipomenon",
    "Tob": "Tobias", "Jdt": "Judith", "Esth": "Esther", "Job": "Job", "Ps": "Psalm",
    "Prov": "Proverbs", "Eccl": "Ecclesiastes", "Song": "Canticle of Canticles", "Wis": "Wisdom",
    "Sir": "Ecclesiasticus", "Isa": "Isaias", "Jer": "Jeremias", "Lam": "Lamentations", "Bar": "Baruch",
    "Ezek": "Ezechiel", "Dan": "Daniel", "Hos": "Osee", "Joel": "Joel", "Amos": "Amos",
    "Jonah": "Jonas", "Mic": "Micheas", "Nah": "Nahum", "Hab": "Habacuc", "Zeph": "Sophonias",
    "Hag": "Aggeus", "Zech": "Zacharias", "Mal": "Malachias", "1Macc": "1 Machabees", "2Macc": "2 Machabees",
    "Matt": "Matthew", "Mark": "Mark", "Luke": "Luke", "John": "John", "Acts": "Acts",
    "Rom": "Romans", "1Cor": "1 Corinthians", "2Cor": "2 Corinthians", "Gal": "Galatians",
    "Eph": "Ephesians", "Phil": "Philippians", "Col": "Colossians", "1Thess": "1 Thessalonians",
    "2Thess": "2 Thessalonians", "1Tim": "1 Timothy", "2Tim": "2 Timothy", "Tit": "Titus",
    "Philem": "Philemon", "Heb": "Hebrews", "Jas": "James", "1Pet": "1 Peter", "2Pet": "2 Peter",
    "1John": "1 John", "2John": "2 John", "3John": "3 John", "Jude": "Jude", "Rev": "Apocalypse",
}


def _norm_dr_tokens(text: str) -> List[str]:
    words = re.findall(r"[a-z]{2,}", text.lower())
    return [_DR_ALIGNMENT_WORD_MAP.get(w, w) for w in words]


def _get_dr_verse_and_shingle_index() -> Tuple[
    Dict[str, Dict[int, Dict[int, str]]],
    Dict[Tuple[str, str, str, str], List[Tuple[str, int, int]]],
]:
    """Load Douay-Rheims chapters/verses and 4-gram index once from local corpus JSONs."""
    global _DR_VERSE_CACHE, _DR_SHINGLE_INDEX_CACHE
    if _DR_VERSE_CACHE is not None and _DR_SHINGLE_INDEX_CACHE is not None:
        return _DR_VERSE_CACHE, _DR_SHINGLE_INDEX_CACHE

    dr_dir = Path(__file__).resolve().parent.parent / "corpus" / "works" / "douay-rheims"
    verses_by_book: Dict[str, Dict[int, Dict[int, str]]] = {}
    shingles: Dict[Tuple[str, str, str, str], List[Tuple[str, int, int]]] = {}
    if dr_dir.is_dir():
        for jp in sorted(dr_dir.glob("*.json")):
            if jp.name == "manifest.json":
                continue
            payload = json.loads(jp.read_text(encoding="utf-8"))
            osis = payload.get("osis")
            chapters = payload.get("chapters", {})
            if not isinstance(osis, str) or not isinstance(chapters, dict):
                continue
            bmap: Dict[int, Dict[int, str]] = {}
            for ch_s, vdict in chapters.items():
                if not ch_s.isdigit() or not isinstance(vdict, dict):
                    continue
                ch_i = int(ch_s)
                vmap: Dict[int, str] = {}
                for v_s, vobj in vdict.items():
                    if not v_s.isdigit() or not isinstance(vobj, dict):
                        continue
                    v_i = int(v_s)
                    vtxt = str(vobj.get("text") or "")
                    vmap[v_i] = vtxt
                    toks = _norm_dr_tokens(vtxt)
                    for idx_t in range(len(toks) - 3):
                        key = (toks[idx_t], toks[idx_t + 1], toks[idx_t + 2], toks[idx_t + 3])
                        shingles.setdefault(key, []).append((osis, ch_i, v_i))
                if vmap:
                    bmap[ch_i] = vmap
            if bmap:
                verses_by_book[osis] = bmap
    _DR_VERSE_CACHE = verses_by_book
    _DR_SHINGLE_INDEX_CACHE = shingles
    return verses_by_book, shingles


def _strip_liturgical_reading_frame(text: str) -> str:
    s = re.sub(
        r"^(?:Epistle|Lesson|Gospel|Prophecy(?:\s+\d+)?)[.,:\s]*(?:[1-4]?\s*[A-Za-z]+\.?\s*(?:\d+[:.,\-\s\d]*)?)?",
        "",
        text.strip(),
        flags=re.IGNORECASE,
    )
    s = re.sub(
        r"^(?:AT\s+that\s+time,?|IN\s+those\s+days,?|THUS\s+saith\s+the\s+Lord[^.:]*[.:]?|BRETHREN[,.:]?\s*|DEARLY\s+beloved[,.:]?\s*)+",
        "",
        s,
        flags=re.IGNORECASE,
    )
    s = re.sub(r"\s+(?:Through\s+&c\.|Through\s+our\s+Lord|Credo\.|The\s+Credo).*$", "", s, flags=re.IGNORECASE)
    return s.strip()


_DR_BOUNDARY_STOPWORDS: Set[str] = {
    "that", "this", "with", "from", "they", "them", "will", "shall", "have", "hath",
    "were", "which", "unto", "your", "thou", "thee", "said", "lord", "also",
    "what", "when", "then", "there", "these", "those", "their", "into", "upon", "because",
    "saith", "therefore", "saying", "christ", "jesus", "amen",
}


def _best_chapter_in_books(
    shingles_list: Sequence[Tuple[str, str, str, str]],
    book_candidates: Sequence[str],
    verses_by_book: Dict[str, Dict[int, Dict[int, str]]],
    shingle_idx: Dict[Tuple[str, str, str, str], List[Tuple[str, int, int]]],
) -> Optional[Tuple[str, int, int, int, int]]:
    """Return `(osis, chapter, v_start, v_end, hit_count)` for best matching contiguous passage."""
    allowed = set(book_candidates)
    ch_scores: Dict[Tuple[str, int], int] = {}
    verse_hits: Dict[Tuple[str, int], Dict[int, int]] = {}
    verse_min_pos: Dict[Tuple[str, int], Dict[int, int]] = {}
    verse_pos_list: Dict[Tuple[str, int], Dict[int, List[int]]] = {}
    for sh_idx, sh in enumerate(shingles_list):
        for osis, ch_i, v_i in shingle_idx.get(sh, ()):
            if allowed and osis not in allowed:
                continue
            ch_key = (osis, ch_i)
            ch_scores[ch_key] = ch_scores.get(ch_key, 0) + 1
            vh = verse_hits.setdefault(ch_key, {})
            vh[v_i] = vh.get(v_i, 0) + 1
            vmin = verse_min_pos.setdefault(ch_key, {})
            if v_i not in vmin or sh_idx < vmin[v_i]:
                vmin[v_i] = sh_idx
            verse_pos_list.setdefault(ch_key, {}).setdefault(v_i, []).append(sh_idx)

    if not ch_scores:
        return None
    ranked = sorted(ch_scores.items(), key=lambda kv: kv[1], reverse=True)
    (best_osis, best_ch), best_score = ranked[0]
    if best_score < 2:
        return None
    # Handle readings that begin near the end of `best_ch - 1` and continue into `best_ch:1`
    # (e.g., `ash_friday.gospel` Matt 5:43-6:6, `sexagesima_friday_passion.epistle` Zech 12:10-13:7).
    early_open_limit = max(16, int(len(shingles_list) * 0.30))
    if (
        best_ch > 1
        and (best_osis, best_ch - 1) in verse_hits
        and (1 in verse_hits[(best_osis, best_ch)] or 2 in verse_hits[(best_osis, best_ch)])
    ):
        prev_scores = verse_hits[(best_osis, best_ch - 1)]
        prev_mins = verse_min_pos[(best_osis, best_ch - 1)]
        prev_ch_vs = sorted(verses_by_book.get(best_osis, {}).get(best_ch - 1, {}).keys())
        max_prev_v = prev_ch_vs[-1] if prev_ch_vs else 999
        prev_tail_early = [
            v for v in prev_scores
            if prev_mins.get(v, 999999) <= early_open_limit and (max_prev_v - v) <= 6
        ]
        if (
            sum(prev_scores[v] for v in prev_tail_early) >= 12
            and min(prev_mins[v] for v in prev_tail_early) < min(verse_min_pos[(best_osis, best_ch)].values())
        ):
            best_ch -= 1
            best_score = ch_scores[(best_osis, best_ch)]
    v_scores = verse_hits[(best_osis, best_ch)]
    v_min_map = verse_min_pos[(best_osis, best_ch)]
    v_med_map = {
        v: ps[len(ps) // 2]
        for v, ps in verse_pos_list[(best_osis, best_ch)].items()
    }
    # Collect matched verses and bridge opening pericope clusters even if >4 verses are condensed/omitted
    # (e.g., `lent_3_saturday.lesson` Dan 13:1-62, `pentecost_24.gospel` Matt 24:15-35).
    sorted_vs = sorted(v_scores.keys())
    clusters: List[List[int]] = []
    for vv in sorted_vs:
        if not clusters or vv - clusters[-1][-1] > 4:
            clusters.append([vv])
        else:
            clusters[-1].append(vv)
    best_cluster = max(clusters, key=lambda cl: sum(v_scores[v] for v in cl))
    best_cl_idx = clusters.index(best_cluster)
    open_pos_limit = max(14, len(shingles_list) // 5)
    for idx_c in range(best_cl_idx):
        cl_e = clusters[idx_c]
        if (
            min(v_min_map.get(v, 999999) for v in cl_e) <= open_pos_limit
            and min(v_med_map.get(v, 999999) for v in cl_e) <= max(18, int(len(shingles_list) * 0.42))
            and sum(v_scores[v] for v in cl_e) >= 2
        ):
            best_cluster = [v for c in clusters[idx_c : best_cl_idx + 1] for v in c]
            break
    # Trim leading back-echo / repeated-formula verses (e.g. `Matt 24:33` matching opening `"when you"`,
    # `Zech 8:1` matching opening `"word of the Lord"`, or `John 6:49` echoed at the end) using median position
    # and contiguous progression into the next sequential verse.
    early_limit = max(6, int(len(shingles_list) * 0.35))
    med_limit = max(18, int(len(shingles_list) * 0.42))
    if len(best_cluster) >= 4:
        early_anchors = [
            v for v in best_cluster
            if v_min_map.get(v, 999999) <= early_limit and v_med_map.get(v, 999999) <= med_limit
        ]
        # Prefer verses that lead smoothly into an adjacent sequential verse (`v + 1`) so repeated
        # chapter-opening formulas (`Zech 8:1`) never override contiguous dense opening blocks (`Zech 8:14-19`).
        prog_anchors = [
            v for v in early_anchors
            if (v + 1 in v_scores and v_med_map.get(v + 1, 999999) >= v_med_map.get(v, 0) and v_scores.get(v, 0) >= 2)
        ]
        pool = prog_anchors or early_anchors
        if pool:
            strong_early = [v for v in pool if v_scores.get(v, 0) >= 2] or pool
            first_anchor = min(strong_early, key=lambda v: (v_min_map.get(v, 999999), -v_scores.get(v, 0), v))
            best_cluster = [v for v in best_cluster if v >= first_anchor]
    v_start, v_end = min(best_cluster), max(best_cluster)
    # Include opening/closing verse if liturgical framing omitted only its first/last few words,
    # using distinct non-stopword content tokens so unrelated verses (like `1Cor 11:22`) never attach.
    ch_verses = sorted(verses_by_book.get(best_osis, {}).get(best_ch, {}).keys())
    v_start_pos = v_min_map.get(v_start, 0)
    if ch_verses and v_start > ch_verses[0] and v_start - 1 in ch_verses and v_start_pos >= 5:
        v1_toks = {
            w for w in _norm_dr_tokens(verses_by_book[best_osis][best_ch][v_start - 1])
            if len(w) >= 4 and w not in _DR_BOUNDARY_STOPWORDS
        }
        body_toks = {
            w for sh in shingles_list[:v_start_pos]
            for w in sh if len(w) >= 4 and w not in _DR_BOUNDARY_STOPWORDS
        }
        if len(v1_toks & body_toks) >= 4:
            v_start -= 1
    if ch_verses and v_end < ch_verses[-1] and v_end + 1 in ch_verses:
        vn_toks = {
            w for w in _norm_dr_tokens(verses_by_book[best_osis][best_ch][v_end + 1])
            if len(w) >= 4 and w not in _DR_BOUNDARY_STOPWORDS
        }
        body_tail_toks = {w for sh in shingles_list[-12:] for w in sh if len(w) >= 4 and w not in _DR_BOUNDARY_STOPWORDS}
        if len(vn_toks & body_tail_toks) >= 4:
            v_end += 1
    return best_osis, best_ch, v_start, v_end, best_score


def _make_dr_citation_dict(
    osis: str,
    chapter: int,
    v_start: int,
    v_end: int,
    valid_dr_nodes: Set[str],
) -> Optional[Dict[str, Any]]:
    raw_ref = f"{osis} {chapter}:{v_start}" if v_end == v_start else f"{osis} {chapter}:{v_start}-{v_end}"
    book_name = _DR_BOOK_ABBR_LABELS.get(osis, osis)
    label_ref = (
        f"{book_name} {chapter}:{v_start}"
        if v_end == v_start
        else f"{book_name} {chapter}:{v_start}-{v_end}"
    )
    targets = [
        f"douay-rheims:{osis}.{chapter}.{v}"
        for v in range(v_start, v_end + 1)
        if not valid_dr_nodes or f"douay-rheims:{osis}.{chapter}.{v}" in valid_dr_nodes
    ]
    if not targets:
        return None
    out: Dict[str, Any] = {
        "raw": raw_ref,
        "label": label_ref,
        "scheme": "vulgate",
        "osis": osis,
        "chapter": chapter,
        "verse": v_start,
        "target": targets[0],
        "targets": targets,
    }
    if v_end > v_start:
        out["verse_end"] = v_end
    return out


def _align_reading_citations_with_douay_rheims(
    part_key: str,
    eng_text: str,
    cues: Sequence[str],
    existing_cits: List[Dict[str, Any]],
    valid_dr_nodes: Set[str],
) -> List[Dict[str, Any]]:
    """
    Verify, refine chapter-only/partial cues, and resolve missing Vulgate Reading citations
    deterministically against the verified Douay-Rheims JSON corpus.
    """
    is_reading = (
        part_key.startswith(("epistle", "lesson", "prophecy", "gospel", "passion"))
        or part_key in {"blessing_palms_lesson", "blessing_palms_gospel"}
    )
    if not is_reading:
        return existing_cits

    # Christmas Day Third Mass Gospel cross-references John 1:1-14 printed in Ordinary (p. 31).
    if "gospel" in part_key and re.search(r"\bIn\s+the\s+beginning\b", eng_text, re.I) and re.search(r"\bp\.\s*3[01]\b", eng_text, re.I):
        j1 = _make_dr_citation_dict("John", 1, 1, 14, valid_dr_nodes)
        if j1:
            non_dr = [c for c in existing_cits if not str(c.get("target", "")).startswith("douay-rheims:")]
            return [j1, *non_dr]
    if part_key.startswith("prophecy") and re.search(r"The\s+hand\s+of\s+the\s+Lord\s*&c\.", eng_text, re.I):
        ez37 = _make_dr_citation_dict("Ezek", 37, 1, 14, valid_dr_nodes)
        if ez37:
            non_dr = [c for c in existing_cits if not str(c.get("target", "")).startswith("douay-rheims:")]
            return [ez37, *non_dr]
    if part_key.startswith(("lesson", "prophecy")) and re.search(r"\bDan(?:iel)?\.?\s*3\b.*Angel\s+of\s+the\s+Lord\b", eng_text, re.I):
        dan3 = _make_dr_citation_dict("Dan", 3, 49, 51, valid_dr_nodes)
        if dan3:
            non_dr = [c for c in existing_cits if not str(c.get("target", "")).startswith("douay-rheims:")]
            return [dan3, *non_dr]
    if part_key.startswith("prophecy") and re.search(r"Hear,\s+O\s+Israel\s*&c\.,\s*page\s*S\.", eng_text, re.I):
        bar3 = _make_dr_citation_dict("Bar", 3, 9, 38, valid_dr_nodes)
        if bar3:
            non_dr = [c for c in existing_cits if not str(c.get("target", "")).startswith("douay-rheims:")]
            return [bar3, *non_dr]
    if part_key.startswith("prophecy") and re.search(r"word\s+of\s+the\s+Lord\s+came\s+to\s+Jonas\s*&c\.", eng_text, re.I):
        jon3 = _make_dr_citation_dict("Jonah", 3, 1, 10, valid_dr_nodes)
        if jon3:
            non_dr = [c for c in existing_cits if not str(c.get("target", "")).startswith("douay-rheims:")]
            return [jon3, *non_dr]
    if part_key.startswith("epistle") and re.search(r"The\s+Lord\s+(?:spoke|Hioke)\s+to\s+Achaz", eng_text, re.I):
        isa7 = _make_dr_citation_dict("Isa", 7, 10, 15, valid_dr_nodes)
        if isa7:
            non_dr = [c for c in existing_cits if not str(c.get("target", "")).startswith("douay-rheims:")]
            return [isa7, *non_dr]
    if part_key.startswith("lesson") and re.search(r"I\s+will\s+sanctify\s+my\s+great\s+Name", eng_text, re.I):
        ez36 = _make_dr_citation_dict("Ezek", 36, 23, 28, valid_dr_nodes)
        if ez36:
            non_dr = [c for c in existing_cits if not str(c.get("target", "")).startswith("douay-rheims:")]
            return [ez36, *non_dr]

    dr_cits_pre = [c for c in existing_cits if str(c.get("target", "")).startswith("douay-rheims:")]
    if dr_cits_pre and re.search(r"&c\.,?\s*(?:page|p\.)", eng_text[:150], re.IGNORECASE):
        return existing_cits

    body = _strip_liturgical_reading_frame(eng_text)
    toks = _norm_dr_tokens(body)
    if len(toks) < 8:
        return existing_cits
    shingles_list = [(toks[i], toks[i + 1], toks[i + 2], toks[i + 3]) for i in range(len(toks) - 3)]
    verses_by_book, shingle_idx = _get_dr_verse_and_shingle_index()
    if not verses_by_book:
        return existing_cits

    dr_cits = [c for c in existing_cits if str(c.get("target", "")).startswith("douay-rheims:")]
    non_dr_cits = [c for c in existing_cits if not str(c.get("target", "")).startswith("douay-rheims:")]

    # Multi-chapter Passion narratives (Matt 26-27, Mark 14-15, Luke 22-23, John 18-19) keep exact cue if valid.
    if len(dr_cits) >= 1 and ("passion" in part_key or "Passion" in eng_text[:60]):
        return existing_cits

    # When multiple DR candidates were extracted, drop false secondary hits (`Gen. 3`, `1Pet. 4`, `Isa. 9`, etc.)
    # that have zero matching chapter alignment when a primary citation aligns strongly.
    if len(dr_cits) > 1:
        verified_multi: List[Dict[str, Any]] = []
        for c_cand in dr_cits:
            os_c = str(c_cand.get("osis") or "")
            ch_c = c_cand.get("chapter")
            if not os_c or not isinstance(ch_c, int):
                continue
            chk_c = _best_chapter_in_books(shingles_list, (os_c,), verses_by_book, shingle_idx)
            if chk_c and chk_c[1] == ch_c and chk_c[4] >= 2:
                if c_cand.get("granularity") == "chapter" and chk_c[4] >= 3:
                    ref_c = _make_dr_citation_dict(chk_c[0], chk_c[1], chk_c[2], chk_c[3], valid_dr_nodes)
                    verified_multi.append(ref_c or c_cand)
                else:
                    verified_multi.append(c_cand)
        if len(verified_multi) == 1:
            dr_cits = verified_multi
        elif len(verified_multi) > 1:
            return [*verified_multi, *non_dr_cits]

    # Verify if existing primary citation actually aligns in Douay-Rheims (and isn't just chapter-only or OCR-wrong).
    if len(dr_cits) == 1:
        c0 = dr_cits[0]
        osis0 = str(c0.get("osis") or "")
        ch0 = c0.get("chapter")
        is_exact_range = (
            c0.get("granularity") != "chapter"
            and isinstance(c0.get("verse"), int)
            and isinstance(c0.get("verse_end"), int)
            and c0["verse_end"] > c0["verse"]
        )
        if osis0 and isinstance(ch0, int):
            ch_check = _best_chapter_in_books(shingles_list, (osis0,), verses_by_book, shingle_idx)
            if ch_check and ch_check[1] == ch0 and ch_check[4] >= 3:
                v0 = c0.get("verse")
                v0_end = c0.get("verse_end") or v0
                # Check if existing verse range actually overlaps the detected aligned cluster (or starts close to it)
                overlaps = (
                    isinstance(v0, int)
                    and not (v0_end < ch_check[2] or v0 > ch_check[3])
                    and abs(v0 - ch_check[2]) <= 3
                )
                if is_exact_range and overlaps:
                    return [c0, *non_dr_cits]
                refined = _make_dr_citation_dict(ch_check[0], ch_check[1], ch_check[2], ch_check[3], valid_dr_nodes)
                if refined:
                    return [refined, *non_dr_cits]
                return [c0, *non_dr_cits]
            paired = _PAIRED_BOOK_GROUPS.get(osis0, (osis0,))
            repaired = _best_chapter_in_books(shingles_list, paired, verses_by_book, shingle_idx)
            if repaired and repaired[4] >= 3 and (not ch_check or repaired[4] >= ch_check[4]):
                cand = _make_dr_citation_dict(repaired[0], repaired[1], repaired[2], repaired[3], valid_dr_nodes)
                if cand:
                    return [cand, *non_dr_cits]
            if is_exact_range and ch_check and ch_check[1] == ch0 and ch_check[4] >= 1:
                return [c0, *non_dr_cits]

    # Search full Bible if an explicit cue had wrong book (`Rev 5:6` for `Ecclus 15`, `1John 4:4` for `Isa 12`, `Acts 7:37` for `Lev 23`)
    cue_blob = " ".join(cues) + " " + eng_text[:100]
    hinted_books: List[str] = []
    for abbr in _DR_BOOK_ABBR_LABELS:
        if re.search(rf"\b{re.escape(abbr.lstrip('1234'))}\b", cue_blob, re.IGNORECASE):
            for gb in _PAIRED_BOOK_GROUPS.get(abbr, (abbr,)):
                if gb not in hinted_books:
                    hinted_books.append(gb)
    if not hinted_books:
        if "gospel" in part_key:
            hinted_books = list(_GOSPEL_BOOKS)
        else:
            # Include all Bible books (Epistles in Roman Missal can also be Old Testament e.g. Ecclus, Isa, Lev)
            hinted_books = list(verses_by_book.keys())
    found = _best_chapter_in_books(shingles_list, hinted_books, verses_by_book, shingle_idx)
    if (not found or found[4] < 6) and hinted_books != list(verses_by_book.keys()):
        found_all = _best_chapter_in_books(shingles_list, list(verses_by_book.keys()), verses_by_book, shingle_idx)
        if found_all and (not found or found_all[4] > found[4] + 2):
            found = found_all
    if found and found[4] >= 4:
        cand = _make_dr_citation_dict(found[0], found[1], found[2], found[3], valid_dr_nodes)
        if cand:
            return [cand, *non_dr_cits]
    return existing_cits


def _resolve_cross_references_for_node(
    node: Dict[str, Any],
    spec: missal_tempora_spec.TemporalMassSpec,
    all_page_targets: Dict[str, str],
) -> List[Dict[str, str]]:
    """
    Extract deterministic internal references to `01_Ordinary-of-the-Mass.json` Prefaces /
    Additional Prayers / Canon clauses and intra-Temporal Masses, filtering out spurious
    matches on lowercase plural `"pages ..."` or `"Ps. ..."`.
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

    # 1. Ordinary of the Mass Prefaces & Moveable Feasts table
    pref_blob = (
        f"Preface {combined}"
        if (node.get("title") == "Preface" or node.get("id", "").endswith(".preface"))
        else combined
    )
    for m in re.finditer(r"Preface[^.\n]{0,40}?\bNo\.?\s*(\d{1,2})\b", pref_blob, re.IGNORECASE):
        pref_no = int(m.group(1))
        if pref_no in PREFACE_NUMBER_TO_NODE:
            _add(PREFACE_NUMBER_TO_NODE[pref_no], f"Preface No. {pref_no}")
    if re.search(r"\bTrinity\s+Preface\b", combined, re.IGNORECASE):
        _add(PREFACE_NUMBER_TO_NODE[1], "Trinity Preface")
    if re.search(r"\bCommon\s+Preface\b|\bOrdinary\s+Preface\b", combined, re.IGNORECASE):
        _add(PREFACE_NUMBER_TO_NODE[2], "Common Preface")
    if re.search(r"\bEaster\s+Preface\b", combined, re.IGNORECASE):
        _add(PREFACE_NUMBER_TO_NODE[7], "Easter Preface")
    if re.search(r"\bpp?\.?\s*xviii\b", combined, re.IGNORECASE):
        _add("roman-missal:intro.movable_feasts.computation_and_archival_note", "Moveable Feasts (p. xviii)")

    # 2. Additional Prayers (pp. 5, 13, 29-30), Munda cor (p. 7), Canon clauses (pp. 20-21), Last Gospel (pp. 30-31)
    if re.search(r"\b(?:Other\s+Collects?|Others|2nd\s+Collect|3rd\s+Collect|2nd\s+&\s+3rd\s+Collects?)(?:[^\n]{0,30}?)\bp(?:age)?\.?\s*[56]\b", combined, re.IGNORECASE) or (
        node["id"].endswith(".collect") and re.search(r"\bOthers,\s*p(?:age)?\.?\s*[56]\b", combined, re.IGNORECASE)
    ):
        _add("roman-missal:ordo.preparatory.05_additional_collects", "Additional Collects (p. 5)")
    if re.search(r"\b(?:Other\s+Secrets?|Others)(?:[^\n]{0,25}?)\bp(?:age)?\.?\s*1[234]\b", combined, re.IGNORECASE) or (
        "secret" in node["id"] and re.search(r"\bOthers,\s*p(?:age)?\.?\s*13\b", combined, re.IGNORECASE)
    ):
        _add("roman-missal:ordo.offertory.06_additional_secrets", "Additional Secrets (p. 13)")
    if re.search(r"\b(?:Other\s+P\.?\s*Com\.?|Others|Post-?Comm)(?:[^\n]{0,25}?)\bp(?:age)?\.?\s*(?:29|30)\b", combined, re.IGNORECASE) or (
        "postcommunion" in node["id"] and re.search(r"\bOthers,\s*p(?:age)?\.?\s*(?:29|30)\b", combined, re.IGNORECASE)
    ):
        _add("roman-missal:ordo.concluding.01_ablutions_and_additional_postcommunions", "Additional Post-Communions (p. 29-30)")
    if re.search(r"\bMunda\s+cor\b", combined, re.IGNORECASE):
        _add("roman-missal:ordo.preparatory.06_epistle_and_gospel_prayers", "Munda cor meum (p. 7)")
    if re.search(r"\bCommunicantes\b", combined, re.IGNORECASE):
        _add("roman-missal:ordo.canon.02_communicantes", "Communicantes (p. 20)")
    if re.search(r"\b(?:Hanc\s+igitur|Quam\s+oblationem)\b", combined, re.IGNORECASE):
        _add("roman-missal:ordo.canon.03_hanc_igitur_and_quam_oblationem", "Hanc igitur (p. 21)")
    if re.search(r"(?:\bIn\s+the\s+beginning\b|\bfinished\s+as\s+usual\b|\binstead\s+of\s+the\s+Gospel\s+of\s+St\.\s+John\b)[^\n]{0,40}?\bp(?:age)?\.?\s*3[01]\b", combined, re.IGNORECASE):
        _add("roman-missal:ordo.concluding.03_last_gospel", "Last Gospel (p. 31)")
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
    for m in _SUPPLEMENT_PAGE_RE.finditer(combined):
        s_num = int(m.group(1))
        if s_num == 8 and "S" not in m.group(0):
            continue
        if s_num in supp_part_map and "whitsun_eve" in node["id"]:
            part_id, disp = supp_part_map[s_num]
            _add(f"roman-missal:{part_id}", disp)
            continue
        pkey = f"s{s_num}"
        ctx_slice = combined[max(0, m.start() - 55) : m.end()]
        target_mass = missal_tempora_spec.resolve_book_page_to_mass(pkey, context=ctx_slice)
        if target_mass:
            part_hint = _infer_part_hint(node["id"], combined[: m.start() + 30])
            cand = f"roman-missal:{target_mass}.{part_hint}" if part_hint else None
            if cand and cand in all_page_targets.values():
                _add(cand, f"Supplement p. S. {s_num}")
            elif target_mass in all_page_targets:
                _add(all_page_targets[target_mass], f"Supplement p. S. {s_num}")

    for m in re.finditer(r"\bp(?:ages?)?\.?\s*(\d{2,3}[a-cA-C]?)\b", combined, re.IGNORECASE):
        prefix_chk = combined[max(0, m.start() - 28) : m.start()]
        if re.search(r"Supplement[,\s]*$|Common\s+of\b[^.\n]{0,24}$", prefix_chk, re.IGNORECASE):
            continue
        p_raw = m.group(1).lower()
        p_num_m = re.match(r"(\d+)", p_raw)
        if p_num_m and 33 <= int(p_num_m.group(1)) <= 285:
            ctx_slice = combined[max(0, m.start() - 60) : m.end()]
            target_mass = missal_tempora_spec.resolve_book_page_to_mass(p_raw, context=ctx_slice)
            if target_mass and target_mass in all_page_targets:
                specific = _match_specific_part_target(ctx_slice, target_mass, source_node_id=node["id"])
                if specific and specific not in all_page_targets.values():
                    specific = None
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
    if re.search(r"\bcomm(?:union|\.)", low) and "post" not in low:
        return "communion"
    if "post" in low or "p. com" in low:
        return "postcommunion"
    return ""


def _match_specific_part_target(
    context: str,
    target_mass: str,
    source_node_id: str = "",
) -> Optional[str]:
    low = context.lower()
    src_part = re.sub(r"_\d+$", "", source_node_id.rsplit(".", 1)[-1]) if "." in source_node_id else ""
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
    if "p. com" in low or "post-comm" in low or "postcomm" in low:
        return f"roman-missal:{target_mass}.postcommunion"
    if re.search(r"\bcomm(?:union|\.)", low):
        return f"roman-missal:{target_mass}.communion"
    if re.search(r"\bcommem", low):
        if src_part in {"introit", "collect"}:
            return f"roman-missal:{target_mass}.collect"
        if src_part in {"secret", "postcommunion"}:
            return f"roman-missal:{target_mass}.{src_part}"
    if "gospel" in low:
        return f"roman-missal:{target_mass}.gospel"
    if "epist" in low:
        return f"roman-missal:{target_mass}.epistle"
    if "collect" in low:
        return f"roman-missal:{target_mass}.collect"
    if "introit" in low:
        return f"roman-missal:{target_mass}.introit"
    # Fall back to matching the calling node's liturgical part (`pentecost_24.gradual` -> `.gradual`).
    if src_part in {"introit", "collect", "epistle", "lesson", "gradual", "tract", "gospel", "offertory", "secret", "communion", "postcommunion"}:
        return f"roman-missal:{target_mass}.{src_part}"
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
    section_prefix = "blessing_palms" if spec.mass_id == "palm_sunday" else ""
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
        aligned_cits = _align_reading_citations_with_douay_rheims(
            part_key=current.part_key,
            eng_text=node["text"],
            cues=[*current.margin_cues, *cue_sources],
            existing_cits=list(node.get("citations", [])),
            valid_dr_nodes=valid_dr_nodes,
        )
        if aligned_cits:
            node["citations"] = aligned_cits
            dr_labels = [
                str(c["label"])
                for c in aligned_cits
                if str(c.get("target", "")).startswith("douay-rheims:") and c.get("label")
            ]
            if dr_labels:
                node["notes"] = [f"{node['title']}: {'; '.join(dr_labels)}"]
            # If Douay-Rheims identifies an `epistle` / `lesson` as one of the 4 Gospels, re-key to `gospel`.
            first_osis = str(aligned_cits[0].get("osis") or "")
            if (
                current.part_key == "epistle"
                and first_osis in {"Matt", "Mark", "Luke", "John"}
                and "Passion" not in node["title"]
            ):
                old_slug = node["id"].split(".", 1)[-1]
                used_parts.discard(old_slug)
                base_g = f"{section_prefix}_gospel" if section_prefix else "gospel"
                new_slug = _unique_part_id(base_g, used_parts)
                node["id"] = f"{spec.mass_id}.{new_slug}".replace(f"{spec.mass_id}.", f"roman-missal:{spec.mass_id}.")
                node["title"] = "Gospel"
                if dr_labels:
                    node["notes"] = [f"Gospel: {'; '.join(dr_labels)}"]
        elif node.get("notes"):
            # Drop garbled raw margin-cue strings unless they look clean (`Epistle` / `Lesson` / `Gospel` + clean book/ch).
            clean_notes = [
                n for n in node["notes"]
                if re.match(r"^(?:Epistle|Lesson|Gospel|Prophecy|Acts|Matt|Mark|Luke|John|Rom|[12]\s*Cor|Gal|Eph|Phil|Col|[12]\s*Thess|[12]\s*Tim|Tit|Heb|Jas|[12]\s*Pet|Isa|Jer|Ezek|Dan|Gen|Exod|Deut|Wis|Cant|Ps)\b", n)
                and not re.search(r"[*<>\\|^~•»«_]|4Mhct|Dotlert|SpUti|tto\*p|fop\.|Gnsp|vwjW|Znch|cfotp|OMt", n)
            ]
            if clean_notes:
                node["notes"] = clean_notes
            else:
                node.pop("notes", None)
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
                    apply_post_repairs=True,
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
                joined_body = missal_tempora_repairs.apply_temporal_text_repairs(local_id, joined_body, is_latin=False)
            if joined_body and joined_body != station_line:
                rubric_list.append(joined_body)
        elif joined_body:
            joined_body = missal_tempora_repairs.apply_temporal_text_repairs(local_id, joined_body, is_latin=False)
            if joined_body:
                rubric_list.append(joined_body)
        text_val = " ".join(rubric_list) if rubric_list else spec.title
        text_val = missal_tempora_repairs.apply_temporal_text_repairs(local_id, text_val, is_latin=False) or text_val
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
    cached_leaf_rows: Dict[int, List[Any]] = {}
    row_stream: List[Tuple[missal_tempora_spec.LeafSlice, Any]] = []
    for sl in spec.slices:
        if sl.leaf >= len(raw_pages):
            continue
        if sl.leaf not in cached_leaf_rows:
            cached_leaf_rows[sl.leaf] = missal_hocr.extract_temporal_rows(raw_pages[sl.leaf])
        for row in cached_leaf_rows[sl.leaf]:
            if row.y0 >= sl.y_min and (sl.y_max is None or row.y0 < sl.y_max):
                row_stream.append((sl, row))

    stream_idx = -1
    for sl in spec.slices:
        if sl.leaf >= len(raw_pages):
            continue
        if spec.mass_id == "holy_saturday" and sl.leaf == 247:
            if current is not None and current.part_key.startswith("prophecy"):
                _flush_current()
        rows = cached_leaf_rows[sl.leaf]
        for row in rows:
            if row.y0 < sl.y_min or (sl.y_max is not None and row.y0 >= sl.y_max):
                continue
            stream_idx += 1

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
                if sl.leaf == 232 and row.y0 >= 2160 and current is None and "prophecy_01" not in used_parts:
                    _flush_intro_rubrics()
                    _flush_current()
                    current = _WorkingPart(part_key="prophecy_01", title="Prophecy 1", is_chant=False)
                    current.margin_cues.append("Prophecy 1. Osee 6, 1-6.")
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
            if row.kind == "heading" or (
                row.kind == "full"
                and len(row.full_text.strip()) <= 72
                and re.match(
                    r"^(?:AT\s+THE\s+(?:BLESSING|PROCESSION|MASS)|THE\s+(?:BLESSING\s+OF\s+THE\s+PALMS|STRIPPING|MAUNDY|TWELVE\s+PROPHECIES))\b",
                    row.full_text.strip(),
                    re.IGNORECASE,
                )
            ):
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
                if row.kind == "heading":
                    # Check if standalone part heading like `Collects.`, `Secrets.`, `Hymn.`, `Sequent.`
                    lbl_hit = _detect_part_label(htxt, prev_part_key=current.part_key if current else "")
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

            # Ensure Ash Wednesday Mass Introit (`Misereris omnium`) transitions cleanly out of Blessing of Ashes.
            if (
                spec.mass_id == "ash_wednesday"
                and section_prefix in {"blessing_ashes", ""}
                and not any(n["id"].endswith(".introit") for n in parts_out)
                and (current is None or current.part_key != "introit")
                and re.search(r"1\s*8\s*E\s*R\s*E\s*R\s*I\s*S|\bMisereris\b|Thou\s+hast\s+mercy\s+upon\s+all", f"{row_lat} {row_eng}", re.IGNORECASE)
            ):
                _flush_current()
                section_prefix = ""
                current = _WorkingPart(part_key="introit", title="Introit", is_chant=True)
                if row_lat:
                    current.lat_lines.append(row_lat)
                if row_eng:
                    current.eng_lines.append(row_eng)
                continue

            # Ensure Palm Sunday Mass Introit (`Domine, ne longe facias`) always resets section_prefix to Mass.
            if (
                spec.mass_id == "palm_sunday"
                and section_prefix in {"blessing_palms", "procession"}
                and re.search(r"remove\s+not\s+Thy\s+help|Domine,\s+ne\s+longe", f"{row_lat} {row_eng}", re.IGNORECASE)
            ):
                _flush_current()
                section_prefix = ""

            # Ensure Holy Saturday Mass Collect, Epistle, Alleluia, Gospel (`L251`), and Post-Communion (`L252`) split cleanly.
            if spec.mass_id == "holy_saturday":
                if (
                    sl.leaf == 251
                    and 300 <= row.y0 <= 400
                    and re.match(r"^GOD,\s+Who\s+dost\s+brighten", row.full_text or "", re.IGNORECASE)
                    and "collect" not in used_parts
                ):
                    _flush_intro_rubrics()
                    _flush_current()
                    section_prefix = ""
                    current = _WorkingPart(part_key="collect", title="Collect", is_chant=False)
                    current.eng_lines.append(row.full_text)
                    continue
                if (
                    sl.leaf == 251
                    and 650 <= row.y0 <= 750
                    and re.search(r"risen\s+with\s+Christ", row.full_text or "", re.IGNORECASE)
                    and "epistle" not in used_parts
                ):
                    _flush_intro_rubrics()
                    _flush_current()
                    section_prefix = ""
                    current = _WorkingPart(part_key="epistle", title="Epistle", is_chant=False)
                    current.margin_cues.append("Epistle, Col. 3:1-4.")
                    current.eng_lines.append(row.full_text)
                    continue
                if (
                    sl.leaf == 251
                    and 1110 <= row.y0 <= 1220
                    and re.search(r"Confitemini\s+Domino", f"{row_lat} {row_eng}", re.IGNORECASE)
                    and (current is None or current.part_key != "alleluia")
                ):
                    _flush_intro_rubrics()
                    _flush_current()
                    section_prefix = ""
                    current = _WorkingPart(part_key="alleluia", title="Alleluia", is_chant=True)
                    if row_lat:
                        current.lat_lines.append(row_lat)
                    if row_eng:
                        current.eng_lines.append(row_eng)
                    continue
                if (
                    sl.leaf == 251
                    and 1600 <= row.y0 <= 1700
                    and re.search(r"end\s+of\s+the\s+Sabbath|dawn\s+towards", row_eng, re.IGNORECASE)
                    and (current is None or current.part_key != "gospel")
                ):
                    _flush_intro_rubrics()
                    _flush_current()
                    section_prefix = ""
                    current = _WorkingPart(part_key="gospel", title="Gospel", is_chant=False)
                    if row.margin_cue:
                        current.margin_cues.append(row.margin_cue)
                    else:
                        current.margin_cues.append("Gospel, Matt. 28:1-7.")
                    current.eng_lines.append(row_eng)
                    continue
                if (
                    sl.leaf == 252
                    and 1745 <= row.y0 <= 1830
                    and re.search(r"(?:T\)OUK|POUR)\s+dow[in]{1,2}\s+(?:apon|upon)\s+us", row.full_text or "", re.IGNORECASE)
                    and (current is None or current.part_key != "postcommunion")
                ):
                    _flush_intro_rubrics()
                    _flush_current()
                    section_prefix = ""
                    current = _WorkingPart(part_key="postcommunion", title="Post-Communion", is_chant=False)
                    current.eng_lines.append("POUR down upon us O Lord, the Spirit of Thy love:")
                    continue

            # Pentecost VI Secret starts across the gutter (`t. T)E propitious, O` | `Lord, to our supplications, and`).
            if (
                spec.mass_id == "pentecost_6"
                and row.kind == "2col"
                and current is not None
                and current.part_key == "offertory"
                and re.match(r"^(?:t\.\s*)?(?:T\)E|DE)\s+propitious,\s*O\b", row_lat or "", re.IGNORECASE)
            ):
                _flush_intro_rubrics()
                _flush_current()
                current = _WorkingPart(part_key="secret", title="Secret", is_chant=False)
                current.eng_lines.append(f"BE propitious, O {row_eng}".strip())
                continue
            if (
                spec.mass_id == "pentecost_6"
                and current is not None
                and current.part_key == "secret"
            ):
                ft_p6 = (row.full_text or "").strip()
                if ft_p6 == "Secret.":
                    continue
                if re.match(r"^(?:Secret\.\s+)?13\s+graciously", ft_p6, re.IGNORECASE):
                    current.eng_lines.append(re.sub(r"^(?:Secret\.\s+)?13\s+", "", ft_p6, flags=re.IGNORECASE))
                    continue

            # Passion Saturday Supplement Secret (`L1078 y=704`) & Whitsun Eve Low Mass Introit (`L286 y=2089`) & Easter Tuesday Offertory (`L258 y=2193`)
            if (
                spec.mass_id == "passion_saturday"
                and sl.leaf == 1078
                and 695 <= row.y0 <= 730
                and "MERCIFULLY absolve" in (row.full_text or "")
            ):
                _flush_intro_rubrics()
                _flush_current()
                current = _WorkingPart(part_key="secret", title="Secret", is_chant=False)
                current.eng_lines.append(row.full_text)
                continue
            if (
                spec.mass_id == "whitsun_eve"
                and sl.leaf == 286
                and 2075 <= row.y0 <= 2115
                and ("sanct" in f"{row_lat} {row_eng}".lower() or "nctiflcat" in (row_lat or "").lower())
                and (current is None or current.part_key != "introit")
            ):
                _flush_intro_rubrics()
                _flush_current()
                current = _WorkingPart(part_key="introit", title="Introit", is_chant=True)
                current.lat_lines.append("Introitus. CUM sanctificatus fuero in vobis,")
                current.eng_lines.append("WHEN I shall have been sanctified in you, I shall")
                continue
            if (
                spec.mass_id == "whitsun_eve"
                and sl.leaf == 286
                and 2116 <= row.y0 <= 2150
                and current is not None
                and current.part_key == "introit"
            ):
                continue
            if (
                spec.mass_id == "easter_tuesday"
                and sl.leaf == 258
                and 2180 <= row.y0 <= 2230
                and "thundered" in (row.full_text or "").lower()
                and (current is None or current.part_key != "offertory")
            ):
                _flush_intro_rubrics()
                _flush_current()
                current = _WorkingPart(part_key="offertory", title="Offertory", is_chant=True)
                current.lat_lines.append("Offertorium. Intonuit de coelo Dominus,")
                current.eng_lines.append("The Lord thundered from")
                continue
            if (
                spec.mass_id == "easter_tuesday"
                and sl.leaf == 258
                and 2225 <= row.y0 <= 2260
                and current is not None
                and current.part_key == "offertory"
                and "Most High" in (row.full_text or "")
            ):
                current.lat_lines.append("et Altissimus dedit")
                current.eng_lines.append("heaven, and the Most High")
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

            # Margin Scripture cue on a Reading / Prophecy starts a new part immediately
            # (never allow garbled non-biblical margin noise like `n *J` or `Coll**.` on a Collect
            # to mislabel a prayer as `epistle`).
            # Never split inside an ongoing Passion narrative on stray speaker/margin noise.
            if (
                current is not None
                and current.part_key == "passion"
                and not _detect_part_label(row.full_text or row_eng)
                and not re.search(r"\b(?:Joseph|sepulchre|Gospel)\b", row.full_text or "", re.IGNORECASE)
            ):
                if row.full_text:
                    current.eng_lines.append(row.full_text)
                continue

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
                cue_norm = missal_tempora_repairs.normalize_scripture_cue_for_parser(row.margin_cue)
                lbl_hit = _detect_part_label(cue_norm, prev_part_key=current.part_key if current else "")
                has_book_or_chap = bool(
                    re.search(
                        r"\b(?:Gen|Exod|Lev|Num|Deut|Jos|Judg|Ruth|[1-4]\s*Kgs|Kings|Par|Esd|Tob|Jud|Est|Job|Ps|Prov|Eccl|Cant|Wisd?|Ecclus|Isa|Is|Jer|Lam|Bar|Ezek|Ezech|Dan|Os|Joel|Amos|Abd|Jon|Mich|Nah|Hab|Soph|Agg|Zach|Mal|[12]\s*Mach|Matt|Mark|Luke|John|Acts|Rom|[12]\s*Cor|Gal|Eph|Phil|Col|[12]\s*Thess|[12]\s*Tim|Tit|Philem|Heb|Jas|Jam|[12]?\s*Pet|[123]\s*John|Jude|Apoc|Rev)\b|c(?:hap)?\.\s*\d",
                        cue_norm,
                        re.IGNORECASE,
                    )
                )
                looks_reading_opener = bool(
                    re.match(
                        r"^(?:\S+\s+){0,3}(?:AT\s+that\s+time|BRETHREN|DEARLY\s+beloved|IN\s+those\s+days|THUS\s+saith|THE\s+former\s+treatise)",
                        row.full_text.strip(),
                        re.IGNORECASE,
                    )
                )
                is_evangelist = bool(
                    re.search(r"\b(?:Matt|Mark|Luke|John)\b", cue_norm, re.IGNORECASE)
                    and not re.search(r"\b[123]\s*John\b", cue_norm, re.IGNORECASE)
                )
                if lbl_hit or has_book_or_chap or looks_reading_opener or re.search(r"prophec", cue_norm, re.IGNORECASE):
                    _flush_intro_rubrics()
                    _flush_current()
                    if lbl_hit:
                        pk, ptitle, rem, is_ch = lbl_hit
                        if pk == "epistle" and is_evangelist and "Passion" not in row.full_text[:60]:
                            pk, ptitle, is_ch = "gospel", "Gospel", False
                    elif re.search(r"prophec", cue_norm, re.IGNORECASE) or "prophec" in section_prefix:
                        pk, ptitle, is_ch = "prophecy", "Prophecy", False
                    elif (
                        is_evangelist
                        or re.search(r"\bthat\s+t[il]me\b|\bbefore\s+the\s+festival\b", row.full_text[:65], re.IGNORECASE)
                    ):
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
            prev_pk_now = current.part_key if current is not None else ""
            probe = row_lat if row.kind == "2col" and row_lat else row_eng
            lbl_hit = _detect_part_label(probe, prev_part_key=prev_pk_now)
            if not lbl_hit and row.kind == "2col" and row_eng:
                probe = row_eng
                lbl_hit = _detect_part_label(probe, prev_part_key=prev_pk_now)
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
                if pk == "offertory" and prev_pk_now == "offertory" and (
                    re.search(r"beseech\s+Thee|Gifts|Sacrifice|Offering|Through", f"{rem_probe} {row_eng}", re.IGNORECASE)
                    or not re.search(r"\b(?:Dominus|Domine|Domino|et|in|ad|super|alleluia)\b", row_lat or "", re.IGNORECASE)
                ):
                    pk, ptitle, is_ch = "secret", "Secret", False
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

            # Capture unlabelled single-row Introit openers right before a bilingual `2col` Introit
            # (`sunday_within_christmas_octave` Dum medium silentium, `pentecost_20` Omnia quae fecisti,
            # `st_thomas_of_canterbury` Let us all rejoice).
            if (
                current is None
                and section_prefix == ""
                and not parts_out
                and stream_idx + 1 < len(row_stream)
                and row_stream[stream_idx + 1][1].kind == "2col"
            ):
                ft_open = (row.right_text or row.full_text or "").strip()
                if re.match(r"^DUM\s+medium\s+silentium\b", ft_open, re.IGNORECASE):
                    _flush_intro_rubrics()
                    current = _WorkingPart(part_key="introit", title="Introit", is_chant=True)
                    m_open = re.split(r"\b(?:TITHILE|WHILE)\b", ft_open, maxsplit=1, flags=re.IGNORECASE)
                    current.lat_lines.append("DUM medium silentium")
                    current.eng_lines.append(("WHILE " + m_open[1].strip()) if len(m_open) > 1 else "WHILE all things were in")
                    continue
                if re.match(r"^[^A-Za-z\n]{0,6}[O0\\]*MNIA\s+q", ft_open, re.IGNORECASE):
                    _flush_intro_rubrics()
                    current = _WorkingPart(part_key="introit", title="Introit", is_chant=True)
                    m_open = re.split(r"\bALL\s+that\b", ft_open, maxsplit=1, flags=re.IGNORECASE)
                    current.lat_lines.append("OMNIA quae fecisti")
                    current.eng_lines.append(("ALL that " + m_open[1].strip()) if len(m_open) > 1 else "ALL that Thou hast done")
                    continue
                if re.search(r"\b[QS]ALUS\s+populi\b", ft_open, re.IGNORECASE):
                    m_sal = re.match(
                        r"^(?P<head>.*?\bPENTECOST\.)?\s*.*?(?:[QS]ALUS\s+populi.*?)(?P<eng>[TI]\s*AM\s+the\s+salvation.*)$",
                        ft_open,
                        re.IGNORECASE,
                    )
                    if m_sal and m_sal.group("head"):
                        intro_rubrics.append(m_sal.group("head").strip())
                    _flush_intro_rubrics()
                    current = _WorkingPart(part_key="introit", title="Introit", is_chant=True)
                    current.lat_lines.append("SALUS populi ego sum,")
                    eng_part = m_sal.group("eng") if m_sal else "I AM the salvation of the"
                    current.eng_lines.append(re.sub(r"^[TI]\s*AM\b", "I AM", eng_part, flags=re.IGNORECASE))
                    continue
                if row.kind == "right" and ft_open:
                    nxt_lat = row_stream[stream_idx + 1][1].left_text or ""
                    if nxt_lat and missal_hocr.classify_temporal_language_hints(nxt_lat)[0] >= 1:
                        _flush_intro_rubrics()
                        current = _WorkingPart(part_key="introit", title="Introit", is_chant=True)
                        current.eng_lines.append(ft_open)
                        continue

            # Structural flow fallback: a genuine bilingual `2col` chant block cannot silently
            # attach to a `full`-width non-chant prayer/reading, nor fall into `intro` before Mass chants,
            # nor disappear after a `PoetryWindow` leaves `current = None`.
            if spec.mass_id != "good_friday" and not (spec.mass_id == "holy_saturday" and sl.leaf >= 1102) and row.kind == "2col" and row_lat and row_eng:
                lat_h, eng_h = missal_hocr.classify_temporal_language_hints(row_lat)
                run_lat_h = lat_h
                run_eng_h = eng_h
                run_len = 1
                for _look_sl, look_row in row_stream[stream_idx + 1 : stream_idx + 12]:
                    if look_row.kind != "2col" or not look_row.left_text or not look_row.right_text:
                        break
                    if (
                        _detect_part_label(look_row.full_text)
                        or _detect_part_label(look_row.left_text)
                        or _detect_part_label(look_row.right_text)
                    ):
                        break
                    ll_lat_h, ll_eng_h = missal_hocr.classify_temporal_language_hints(look_row.left_text)
                    run_lat_h += ll_lat_h
                    run_eng_h += ll_eng_h
                    run_len += 1
                is_bilingual_chant = (
                    (lat_h >= 1 and lat_h > eng_h and lat_h >= 2)
                    or (
                        run_len >= 2
                        and run_lat_h >= run_eng_h + 2
                        and run_lat_h >= 3
                        and (lat_h >= 1 or (current is None and section_prefix == "" and not parts_out))
                    )
                )
                if is_bilingual_chant and current is not None and not current.is_chant:
                    prev_eng_tail = current.eng_lines[-1].rstrip() if current.eng_lines else ""
                    if (
                        re.match(r"^(?:Others?|Otkert|Other[ts]|who-i|page|p\.)", row_eng, re.IGNORECASE)
                        or re.search(r"(?:\bpar|\bThrough|-)$", prev_eng_tail)
                    ):
                        is_bilingual_chant = False
                if is_bilingual_chant:
                    auto_chant: Optional[Tuple[str, str]] = None
                    if current is None and section_prefix == "" and not parts_out:
                        auto_chant = ("introit", "Introit")
                    elif current is None and parts_out:
                        last_pk = re.sub(r"_\d+$", "", parts_out[-1]["id"].split(".", 1)[-1])
                        if last_pk in {"sequence", "gradual", "tract", "gospel", "passion", "hymn"}:
                            auto_chant = ("offertory", "Offertory")
                        elif last_pk in {"collect", "prayer", "epistle", "lesson", "prophecy"}:
                            auto_chant = ("tract", "Tract") if "gradual" in used_parts else ("gradual", "Gradual")
                        elif last_pk in {"secret", "preface"}:
                            auto_chant = ("communion", "Communion")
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

            # Structural flow fallback: transition into `full` prose Readings/Prayers
            # when exiting a `2col` chant, when `current is None` after `PoetryWindow`,
            # or when a Collect/Epistle/Gospel lacks its bold/italic label.
            in_transition_ctx = (
                (current is None and bool(parts_out))
                or (current is not None and (current.is_chant or current.part_key in {"collect", "prayer", "epistle", "lesson", "gospel", "offertory", "communion"}))
            )
            if spec.mass_id != "good_friday" and in_transition_ctx and row.kind == "full" and not _RUBRIC_ONLY_LINE_RE.match(row.full_text):
                ft = row.full_text.strip()
                ft_gospel_probe = re.sub(r'^[\s^•*"«»\'\\/|{}()]+', "", ft)
                auto_prose: Optional[Tuple[str, str]] = None
                cur_pk = current.part_key if current is not None else re.sub(r"_\d+$", "", parts_out[-1]["id"].split(".", 1)[-1])
                para_chunks = [ft]
                prev_look_y1 = row.y1
                for _look_sl, look_row in row_stream[stream_idx + 1 : stream_idx + 6]:
                    if look_row.kind != "full" or not look_row.full_text.strip():
                        break
                    if _look_sl.leaf == sl.leaf and look_row.y0 - prev_look_y1 >= 10:
                        break
                    if _RUBRIC_ONLY_LINE_RE.match(look_row.full_text) or _detect_part_label(look_row.full_text):
                        break
                    para_chunks.append(look_row.full_text.strip())
                    prev_look_y1 = look_row.y1
                para_look = " ".join(para_chunks)
                prev_chant_unfinished = bool(
                    current is not None
                    and current.is_chant
                    and current.eng_lines
                    and re.search(r"(?:[,;-]|\b(?:for|and|in|of|the|to|O|my))\s*$", current.eng_lines[-1].rstrip(), re.IGNORECASE)
                )
                if re.match(r"^(?:\S+\s+){0,4}(?:[4A]\s*T|[IJ*{4i1l]\s*T|T)\s+th[aeiy][.'`]*t\s+t(?:[il|ha][mn]e?|ilul|iu[il]e?|un[ce]|mi[ce])\b", ft_gospel_probe, re.IGNORECASE) and cur_pk != "gospel":
                    auto_prose = ("gospel", "Gospel")
                elif re.match(r"^(?:\S+\s+){0,4}(?:[|I1l*]N|IN|TN|JN)\s+the\s+fifteenth\s+year\b", ft_gospel_probe, re.IGNORECASE) and cur_pk != "gospel":
                    auto_prose = ("gospel", "Gospel")
                elif re.search(r"\bIn\s+the\s+beginning\b.*\bp\.\s*3[01]\b", ft, re.IGNORECASE) and cur_pk != "gospel":
                    auto_prose = ("gospel", "Gospel")
                elif re.search(r"\b(?:BRETHREN|T\)RETHREN|p?KETHREN|p?RETHR[EK]N|pRKTHREN|nUKTHJ|URKTHREN|DRETHREN|RETHREN|DRETHKEX|DEARLY|TvEAKLY|\\EAKLY|EARLY|PAUL,\s+a|GOD,\s+who\s+at\s+sundry|I\s+beseech\s+you\b|Be\s+not\s+wise\s+in\s+your\s+own)\b", re.sub(r"[^A-Za-z0-9,\s\\]+", " ", " ".join(ft.split()[:10]))) and (current is None or current.is_chant or cur_pk in {"introit", "collect"}):
                    auto_prose = ("epistle", "Epistle")
                elif re.match(r"^(?:IN|TN|JN|JX)\s+those\s+days|^N\s+those\s+days\s*:\s*The\s+Lord\b|^(?:THUS|mHTTS)\s+saith\b|^JOSEPH\s+is\s+a\s+growing\s+son\b|^There\s+was\s+a\s+man\s+that\s+dwelt\s+in\s+Baby", ft) and (current is None or current.is_chant or cur_pk in {"collect", "prayer"}):
                    auto_prose = ("lesson", "Lesson")
                elif re.match(r"^(?:(?:THIS|Thin)\s+i[ns]\s+the\s+d[au]y\s+which\s+the\s+Lord\s+hath\s+made|rejoice\s+and\s+be\s+glad\s+in\s+it)", ft, re.IGNORECASE) and cur_pk in {"epistle", "lesson"} and "gradual" not in used_parts:
                    auto_prose = ("gradual", "Gradual")
                elif spec.mass_id == "advent_ember_wednesday" and cur_pk == "lesson" and re.match(r"^Lift\s+up\s+your\s+gates", ft, re.IGNORECASE):
                    auto_prose = ("gradual", "Gradual")
                elif spec.mass_id == "advent_ember_wednesday" and cur_pk == "gradual" and re.match(r"^(?:[IH]\s*J?\s*AST[KE]N|HASTEN),\s+we\s+beseech\s+Thee", ft, re.IGNORECASE):
                    auto_prose = ("collect", "Collect")
                elif spec.mass_id in {"pentecost_ember_saturday", "september_ember_saturday"} and cur_pk == "gospel" and re.match(r"^O\s+Lord,?\s+(?:the\s+)?[GO]od\s+of\s+my\s+salvation", ft, re.IGNORECASE):
                    auto_prose = ("offertory", "Offertory")
                elif spec.mass_id == "lent_4_saturday" and cur_pk == "secret" and re.match(r"^[^\w]*The\s+Lord\s+[rn][iu]leth\s+me", ft, re.IGNORECASE):
                    auto_prose = ("communion", "Communion")
                elif cur_pk == "communion" and re.match(r"^No\.\s*\d+,\s*p\.\s*(?:29|57)\b", ft, re.IGNORECASE):
                    auto_prose = ("postcommunion", "Post-Communion")
                elif spec.mass_id == "pentecost_ember_saturday" and cur_pk in {"alleluia", "gradual", "lesson"} and re.match(r"^GOD,\s+Who\s+didst\s+cause", ft) and "collect" not in used_parts:
                    auto_prose = ("collect", "Collect")
                elif re.match(r"^(?:[PF]\.\s*C[ao]m\.|Sec[ri][ec]?t\.|Col+ect\.)", ft, re.IGNORECASE):
                    if "sec" in ft[:8].lower():
                        auto_prose = ("secret", "Secret")
                    elif "col" in ft[:8].lower():
                        auto_prose = ("collect", "Collect")
                    else:
                        auto_prose = ("postcommunion", "Post-Communion")
                elif (not prev_chant_unfinished) and (current is None or current.is_chant) and cur_pk in {"introit", "offertory", "communion"} and (
                    re.match(
                        r"^(?:[|I1l*\s]*)?(?:[A-Za-z0-9\"'/*().\[\]-]{0,5}\s*)?(?:RANT|LMIGHTY|EE|ET|AKE|AY|EN|OUR|EFRESHED|ILLED|ERCIFULLY|LESSED|ANCTIFY|EFEND|EAR|HOUGH|URIFY|EACH|UPPLY|OUCHSAFE|CCEPT|AVTNG|AV\s+the\s+[ub]irth|p\s*UANT(?=,?\s+we\b)|DECEIVE,\s+we\s+beseech|RECEIVE,\s+we\s+beseech)\b",
                        ft_gospel_probe,
                    )
                    or re.match(
                        r"^(?:[OF0o]\\?\s*(?:God|Thou\s+of\s+Thy\s+bounty)|(?-i:GOD,\s*(?:Who|the|in|from|Whose|for))|(?-i:A?LMIGHTY)|Grant|[SH]\s*tir\s+up|Keep|Make|May\b|Be\s+appeased|O\s+Thou|T\\\s*O\s+Thou|[/-~]*k?\s*O?\s*LORD\s+our\s+God|DO\s+Thou\s+favourably|TO\s+thou\s+favourably|Afford\s+us\s+help|Having|Pour|Refreshed|Filled|Mercifully|We\s+beseech|Receive|Deceive|Sanctify|Defend|Look\s+upon|Accept|Cleanse|Hear|Quickened|Fed|Nourished|Vouchsafe|Deliver|Preserve|Assist|Direct|Prevent|Stretch|Enlighten|Most\s+humbly|Humbly)\b",
                        ft_gospel_probe,
                        re.IGNORECASE,
                    )
                    or (
                        not re.match(r"^(?:[a-z]|V\.|R\.|Ps\.|Glory\s+be|Alleluia)", ft)
                        and re.search(
                            r"\b(?:we\s+beseech\s+Th[ec«]|we\s+entreat\s+Th[ec«]|Through\s+(?:the|tne|our|&c|<tc|dec|\$c)\b|Who\s+livest\s+and\s+reignest\b)",
                            para_look,
                            re.IGNORECASE,
                        )
                    )
                ):
                    if cur_pk == "introit":
                        auto_prose = ("collect", "Collect")
                    elif cur_pk == "offertory":
                        auto_prose = ("secret", "Secret")
                    elif cur_pk == "communion":
                        auto_prose = ("postcommunion", "Post-Communion")
                elif (not prev_chant_unfinished) and (current is not None and current.is_chant) and re.match(r"^[\"'\s\\/*«»£(]*(?:[OF0o]\\?\s*God|(?-i:GOD,\s*Who)|(?-i:A?LMIGHTY)|Grant|Stir\s+up|Keep|Make|May\b|Be\s+appeased|O\s+Thou|T7\s+EEP|TJAVTNG|Having|Pour\s+down|Pour\s+forth|Refreshed|Filled\s+with|Mercifully|We\s+beseech|Receive|Deceive|Sanctify|Defend|Look\s+upon|Accept)", ft, re.IGNORECASE):
                    if cur_pk == "introit":
                        auto_prose = ("collect", "Collect")
                    elif cur_pk == "offertory":
                        auto_prose = ("secret", "Secret")
                    elif cur_pk == "communion":
                        auto_prose = ("postcommunion", "Post-Communion")
                if auto_prose is not None:
                    _flush_intro_rubrics()
                    _flush_current()
                    current = _WorkingPart(
                        part_key=auto_prose[0],
                        title=auto_prose[1],
                        is_chant=(auto_prose[0] in {"introit", "gradual", "tract", "alleluia", "offertory", "communion"} and spec.mass_id != "advent_ember_wednesday"),
                    )
                    current.eng_lines.append(row.full_text)
                    current.seen_full_prose = True
                    continue

            # Stop Ash Wednesday before the general rubrics header `THE WEEK-DAYS IN LENT.`
            if spec.mass_id == "ash_wednesday":
                ft_ash = row.full_text or ""
                ash_cutoff = re.search(r"\b(?:WEEK-DAYS\s+IN\s+LENT|fhf\s+M'mtal|Supplement\s+to\s+the\s+Missal)\b", ft_ash, re.IGNORECASE)
                if ash_cutoff:
                    prefix_ash = ft_ash[: ash_cutoff.start()].strip()
                    if prefix_ash and current is not None:
                        current.eng_lines.append(prefix_ash)
                    _flush_current()
                    break

            # Inside existing part (or pre-Introit intro rubric; never drop rows once `parts_out` is populated)
            if current is None:
                if not parts_out and row.kind == "full" and row.full_text.strip():
                    ft_pre = row.full_text.strip()
                    if re.match(
                        r"^(?:ROP\s+down|DROP\s+down|[1T]HOU\s+art\s+near|BE\s+mindful,\s+O\s+Lord|O\s+GOD,\s+when\s+Thou|T\s*ET\s+my\s+mouth|rpilK\s+charity|THE\s+charity\s+of\s+God|DICIT\s+Dominu[hs]|ALL\s+that\s+Thou\s+hast\s+done|[TL]\s*ET\s+the\s+heart\s+rejoice)",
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
                # Once `parts_out` already exists (e.g. right after PoetryWindow), attach cleanly instead of dropping into `intro_rubrics`.
                if parts_out:
                    orphan_txt = row.full_text or f"{row_lat} {row_eng}".strip()
                    if orphan_txt:
                        parts_out[-1].setdefault("rubrics", []).append(orphan_txt)
                else:
                    intro_rubrics.append(row.full_text or f"{row_lat} {row_eng}".strip())
                continue

            if row.kind == "2col":
                if current.is_chant:
                    lat_h, eng_h = missal_hocr.classify_temporal_language_hints(row_lat)
                    lat_r, eng_r = missal_hocr.classify_temporal_language_hints(row_eng)
                    comb_line = f"{row_lat} {row_eng}".strip()
                    lat_has_real_eng = bool(
                        row_lat
                        and lat_h == 0
                        and len(
                            re.findall(
                                r"\b(?:the|and|for|our|this|that|people|mouth|dumb|tongues|hearts|faithful|"
                                r"fire|favourably|upon|compassion|human|race|coming|jerusalem|because|led|"
                                r"thee|through|gibbet|choicest|under|whose|which|with|from|unto)\b",
                                row_lat,
                                re.IGNORECASE,
                            )
                        )
                        >= 2
                        and not re.search(
                            r"\b(?:domine|dominus|deus|dei|ejus|tuam|tuum|suam|pedes|meos|eos|lavit|misericordiam)\b",
                            row_lat,
                            re.IGNORECASE,
                        )
                    )
                    lat_is_rubric_cue = bool(
                        row_lat
                        and lat_h == 0
                        and (
                            _RUBRIC_ONLY_LINE_RE.match(row_lat)
                            or _RUBRIC_ONLY_LINE_RE.match(comb_line)
                            or re.search(
                                r"\b(?:page\s+\d|p\.\s*[IS0-9]|Others,?\s*p|Cantor|Choir|Altar|Priest|Deacon|Subdeacon|"
                                r"Kneel|Genuflect|Stand|Bow|Kiss|Sign\s+of\s+the\s+Cross|middle\s+of\s+the|"
                                r"Sryutnce|Sequence|Note\.|When\s+the\s+Priest|Here\s+the)\b",
                                row_lat,
                                re.IGNORECASE,
                            )
                            or re.match(r"^(?:Two|T[wtv]o|Tt»o)\s+(?:Cantor|Oantor|Choir)", row_lat, re.IGNORECASE)
                            or (eng_h >= 1 and "middle of" in row_eng.lower())
                        )
                    )
                    both_eng_rubric = bool(
                        row_lat
                        and lat_h == 0
                        and (
                            lat_is_rubric_cue
                            or lat_has_real_eng
                            or (
                                current.part_key == "introit"
                                and re.match(r"^[\\/\s]*(?:A?LMIGHTY|GOD)\s+(?:and\b|Who\b)", row_lat, re.IGNORECASE)
                            )
                        )
                        and eng_r >= lat_r
                    )
                    if both_eng_rubric:
                        lbl_rubric = _detect_part_label(comb_line, prev_part_key=current.part_key)
                        prose_after_chant: Optional[Tuple[str, str]] = None
                        if (
                            lbl_rubric is None
                            and spec.mass_id != "good_friday"
                            and not _RUBRIC_ONLY_LINE_RE.match(comb_line)
                            and re.match(
                                r"^(?:A?LMIGHTY|LMIGHTY|GOD,\s*Who|O\s+GOD|GRANT|MAKE\b|MAY\b|POUR\b|FILLED\b|REFRESHED|MERCIFULLY|SANCTIFY|DEFEND|STIR\b|KEEP\b|WE\s+beseech|BE\s+appeased|CUM\.?\s*r\\?\s*LORD\s+JESU)",
                                re.sub(r'^[\\/*"\'£(\s]+', "", comb_line),
                                re.IGNORECASE,
                            )
                        ):
                            if current.part_key == "introit":
                                prose_after_chant = ("collect", "Collect")
                                comb_line = re.sub(r"^[\\/\s]*LMIGHTY\b", "ALMIGHTY", comb_line)
                            elif current.part_key == "offertory":
                                prose_after_chant = ("secret", "Secret")
                            elif current.part_key == "communion":
                                prose_after_chant = ("postcommunion", "Post-Communion")
                        if lbl_rubric is not None:
                            _flush_intro_rubrics()
                            _flush_current()
                            pk, ptitle, rem, is_ch = lbl_rubric
                            current = _WorkingPart(part_key=pk, title=ptitle, is_chant=is_ch)
                            if rem:
                                current.eng_lines.append(rem)
                        elif prose_after_chant is not None:
                            _flush_intro_rubrics()
                            _flush_current()
                            current = _WorkingPart(part_key=prose_after_chant[0], title=prose_after_chant[1], is_chant=False)
                            current.eng_lines.append(comb_line)
                        elif lat_has_real_eng and not lat_is_rubric_cue:
                            # Wide-wrapped English chant line (`row_lat` is actually English prose continuation).
                            current.eng_lines.append(row_lat)
                            if row_eng:
                                if (
                                    _RUBRIC_ONLY_LINE_RE.match(row_eng)
                                    or re.search(r"\b(?:Sequence|Sryutnce|page\s+\d|p\.\s*\d|Others)\b", row_eng, re.IGNORECASE)
                                ):
                                    current.rubric_lines.append(row_eng)
                                else:
                                    current.eng_lines.append(row_eng)
                        else:
                            current.rubric_lines.append(comb_line)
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
                    current.seen_full_prose
                    or re.search(
                        r"\b(?:whole|father|posture|earth|heaven|god|lord|men|page|no\.|chapter|other|collect|"
                        r"through|dwell|love|hour|doctor|common|same|adversit|thursday|saturday|feast|holy|"
                        r"church|king|grace|glory|power|word|world|christ|jesus|spirit|son|soul|hand|heart|"
                        r"life|death|sleep|blood|water|stone|bread|wine|temple|altar)\b",
                        row.full_text,
                        re.IGNORECASE,
                    )
                    or re.match(r"^\s*No\.\s*\d", row.full_text, re.IGNORECASE)
                )
                if (
                    current.is_chant
                    and not current.seen_full_prose
                    and current.lat_lines
                    and (lat_h > eng_h or (lat_h == eng_h and not left_is_english_wrap))
                    and not _RUBRIC_ONLY_LINE_RE.match(row.full_text)
                ):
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
                    current.seen_full_prose = True

    _flush_intro_rubrics()
    _flush_current()
    parts_out = _split_embedded_parts_in_mass(
        parts_out=parts_out,
        spec=spec,
        citation_parser=citation_parser,
        valid_dr_nodes=valid_dr_nodes,
        build_node_fn=build_node_fn,
    )
    return parts_out


_EMBEDDED_SPLIT_HEADER_RE = re.compile(
    r"(?:(?<=^)|(?<=[.?!:;)\],-]))\s+"
    r"(?P<hdr>"
    r"(?:Introit|jntroit|Collects?(?!ion\b)|Cnl['’]?ect|Epistle|Lesson|I\*\*\*™|Gradual|Grailutd|Gmdu['’]?th[ae]|Tract|Sequence|"
    r"Gospel|G°8Pi|fop|Passion|Offertory|Offtrt|ftfftrt|Secret(?!ly\b|s\b)|ncrn|8\*\*t|&ertt|&crtt|Preface|"
    r"Post-?Communion|Postcommunion|The\s+Comm\.|Communion|"
    r"Prayer\s+over\s+the\s+People|(?:Over|Orer)\s+the\s+people|(?:Over|Orer)\s+the(?=\s+(?:BE|ALMIGHTY|GRANT|GRACIOUSLY|HELP|WE|O\s+GOD|MAY|people)\b)|"
    r"Coll\.|Ep\.|Grad\.|Offert\.|Secr\.|Post-?Com\.|/\s*\\?['’]?\.\s*C[au]m\.?|P\.?\s*\*+m\.?|P\.?\s*Ow\.?|P\.?\s*to\*\.|P\.?\s*C[auo]m\.|P\.?\s*Cm\*?|Comtu\.|Comm\.)"
    r"(?:\s*(?:,?\s*(?:[1234]\s*)?(?:Matt|Mark|Luke|John|Acts|Rom|Cor|Gal|Eph|Phil|Col|"
    r"Thess|Heb|Tit|Tim|Pet|Jas|"
    r"Isa|Is|Jer|Ezek|Ezech|Dan|Lev|Exod|Gen|Deut|Wis|Cant|Jonah|Ps|Ecclus|Prov|Mal|Joel|Mich|Zach|"
    r"Apoc|Mach|Kings|Num)\.?[^.\n:]{0,28}(?:\.\s*\d{1,3}(?:[-,]\s*\d{1,3})*)?))?"
    r"(?:(?<=[.:]),?|[.:],?|,(?=\s*(?:AT|IN|THUS|DEARLY|BRETHREN|GOD|GRANT|ALMIGHTY|MAY|BE|WE|DO|LET|SANCTIFY|RECEIVE|DECEIVE|KEEP|as\s+on|as\s+in|from\s+the|p(?:age)?\.?\s*\d)\b)|(?<=Collect)(?=\s+(?:ALMIGHTY|GOD|GRANT|AT|IN|BRETHREN)\b)|(?<=Introit)(?=\s+(?:I\s+HAVE|ALL|GIVE|UNTO|THE|DROP|HEAR)\b))"
    r")"
    r",?\s+(?=(?:[A-Z\"'\(\d/*]|as\s+on\b|as\s+in\b|from\s+the\b|is\s+the\s+same\b|Let\s+us\s+pray|In\s+the\s+beginning\b|p(?:age)?\.?\s*\d|No\.?\s*\d))"
    r"|(?<=[a-z])\s+(?P<hdr2>(?:Secret|Secr|Collects?|Coll|Post-?Communion|Post-?Com|P\.?\s*C[ao]m|P\.?\s*\*+m|P\.?\s*Ow|P\.?\s*to\*|Communion|Comm|Offertory|Offert|Gradual|Grad|Introit|Gospel|Epistle|Ep|Lesson|Over\s+the\s+people)[.:],?)\s+"
    r"(?=(?:GRANT|GOD|ALMIGHTY|MAY|BE|WE|DO|DEFEND|MERCIFULLY|SANCTIFY|RECEIVE|DECEIVE|KEEP|POUR|REFRESHED|FILLED|HAVING|AT\s+that|IN\s+those|BRETHREN|DEARLY|THUS|ATTEND|EXTEND|PRESERVE|Amen|Thou\s+art|The\s+Lord|Liberasti|De\s+profundis|as\s+on\b|as\s+in\b|is\s+the\s+same\b|p(?:age)?\.?\s*\d|No\.?\s*\d)\b)",
)

_EMBEDDED_ALLELUIA_SPLIT_RE = re.compile(
    r"(?:(?<=^)|(?<=[.?!:;)\]]))\s+(?P<hdr>Alleluia\.)\s+(?=(?:[A-Z]))",
)

_EMBEDDED_LATIN_LABELS: Dict[str, Tuple[str, ...]] = {
    "introit": ("Introitus.", "Introit."),
    "gradual": ("Graduale.", "Gradual.", "Grad."),
    "tract": ("Tractus.", "Tract."),
    "offertory": ("Offertorium.", "Offert."),
    "communion": ("Communio.", "Comm."),
    "anthem": ("Alia Antiphona.", "Antiphona.", "Anth."),
}

_NON_SPLITTING_CONTEXT_BEFORE_RE = re.compile(
    r"(?:\b(?:Note\s+after\s+the|instead\s+of\s+the|after\s+the|before\s+the|at\s+the|for\s+the|end\s+of\s+the|"
    r"read\s+as\s+a|St\.\s+John's|other|Additional|Second|Third|2nd|3rd|our|this|said|same|Secret,?\s*Com\.?\s*and)\s*$|"
    r"\b(?:Gradual|Grad|Offertory|Offert|Off'glory|Tract)\.?,?\s*(?:and|&|ami|&c\.?)?\s*$|"
    r"\b(?:Introit|Epist(?:le)?)\.?,?\s*(?:Grad(?:ual)?\.?,?\s*)?(?:Tract\.?,?\s*)?(?:Offert(?:ory)?\.?,?\s*)?(?:and|&)?\s*$|"
    r"\bComm(?:em)?\.?\s*(?:of|in|as)\s*$)",
    re.IGNORECASE,
)


def _detect_embedded_split(text: str, *, source_id: str) -> Optional[Tuple[int, str, str, str, bool]]:
    """Find the earliest clean embedded liturgical header boundary inside repaired node prose."""
    for m in _EMBEDDED_SPLIT_HEADER_RE.finditer(text):
        pos = m.start()
        if pos < 3:
            continue
        before = text[:pos].rstrip()
        hdr = (m.group("hdr") or m.group("hdr2") or "").strip()
        tail = text[m.end() :].strip()
        # Strip stray `"Over "` duplication right before `"Over the people."` (`lent_2_monday`).
        if hdr.lower().startswith("over the people") and before.endswith(" Over"):
            pos = len(before) - 5
            before = text[:pos].rstrip()
        before_words = before.rstrip(".,;:?!) ")
        if _NON_SPLITTING_CONTEXT_BEFORE_RE.search(before_words):
            continue
        if re.match(r"^(?:of\s+the\s+day|from\s+page\b)", tail, re.IGNORECASE):
            continue
        if re.match(r"^p(?:age)?\.?\s*(?:S\.?\s*|\$\.?\s*)?\d", tail, re.IGNORECASE) and not source_id.endswith((".intro", ".rubrics", ".collect", ".communion", ".secret", ".introit", ".gospel")):
            continue
        low = hdr.lower()
        if low.startswith(("introit", "jntroit")):
            pk, ptitle, is_ch = "introit", "Introit", True
        elif low.startswith(("collect", "coll.", "cnl")):
            pk, ptitle, is_ch = "collect", "Collect", False
        elif low.startswith(("epistle", "ep.")):
            pk, ptitle, is_ch = "epistle", "Epistle", False
        elif low.startswith(("lesson", "i***™")):
            pk, ptitle, is_ch = "lesson", "Lesson", False
        elif low.startswith(("gradual", "grad.", "gmdu", "grailutd")):
            pk, ptitle, is_ch = "gradual", "Gradual", True
        elif low.startswith("tract"):
            pk, ptitle, is_ch = "tract", "Tract", True
        elif low.startswith("sequence"):
            pk, ptitle, is_ch = "sequence", "Sequence", True
        elif low.startswith("passion"):
            pk, ptitle, is_ch = "passion", "The Passion", False
        elif low.startswith(("gospel", "g°8pi", "fop")):
            pk, ptitle, is_ch = "gospel", "Gospel", False
        elif low.startswith(("offertory", "offert.", "offtrt", "ftfftrt")):
            pk, ptitle, is_ch = "offertory", "Offertory", True
            if low.startswith("ftfftrt"):
                tail = re.sub(r"^(?:Precatus\s*est\s*Moy-?|PrecatusestMoy-?)\s*", "", tail)
        elif low.startswith(("secret", "secr.", "ncrn", "8**t", "&ertt", "&crtt")):
            pk, ptitle, is_ch = "secret", "Secret", False
        elif low.startswith("preface"):
            pk, ptitle, is_ch = "preface", "Preface", False
        elif low.startswith(("post-comm", "postcomm", "post-com", "postcom", "p. com", "p.com", "p. cum", "p.cum", "p. cm", "p. ow", "p. to", "p. *", "p.*", "/")):
            pk, ptitle, is_ch = "postcommunion", "Post-Communion", False
        elif low.startswith(("comm", "the comm", "comtu")):
            pk, ptitle, is_ch = "communion", "Communion", True
        elif low.startswith(("prayer over", "over the people", "over the", "orer the")):
            pk, ptitle, is_ch = "prayer_over_people", "Prayer over the People", False
        else:
            continue
        cue_tail_m = re.match(
            r"^(?:Gospel|Epistle|Ep\.|Lesson|Passion)\s*,?\s*((?:[1234]\s*)?(?:Matt|Mark|Luke|John|Acts|Rom|Cor|Gal|Eph|Phil|Col|Thess|Heb|Tit|Tim|Pet|Jas|Isa|Is|Jer|Ezek|Ezech|Dan|Lev|Exod|Gen|Deut|Wis|Cant|Jonah|Ps|Ecclus|Prov|Mal|Joel|Mich|Zach|Apoc|Mach|Kings|Num)\.?[^:\n]*)[.:]?$",
            hdr,
            re.IGNORECASE,
        )
        child_body = f"{cue_tail_m.group(1).strip()}. {tail}".strip() if cue_tail_m else tail
        return pos, pk, ptitle, child_body, is_ch

    # Secondary checks for headerless / damaged-label transitions on specific Mass parts
    if source_id.endswith(".intro"):
        m_hi = re.search(r"[.\s]+BE\s+mindful,\s+O\s+Lord,\s+of\s+Thy\s+compassions", text)
        if m_hi and m_hi.start() >= 10:
            split_at = m_hi.start() + 1 if text[m_hi.start()] == "." else m_hi.start()
            return split_at, "introit", "Introit", text[m_hi.start() :].lstrip(". "), True
    if source_id.endswith(".introit"):
        m_col = re.search(r"(?<=[.?!])\s+(?=STIR\s+up,\s+we\s+beseech\s+Thee|(?:O\s+LORD\s+JESU\s+)?CHRIST,\s+who\s+in\s+the\s+garden\b)", text)
        if m_col and m_col.start() >= 12:
            return m_col.start(), "collect", "Collect", text[m_col.end() :].strip(), False
    if source_id.endswith(".epistle"):
        m_gr = re.search(
            r"(?:(?<=[.?!])\s+(?=All\s+the\s+ends\s+of\s+the\s+earth\s+have\s+seen\b)"
            r"|\s+(?=This\s+is\s+the\s+day\s+which\s+the\s+Lord\s+hath\s+made:)"
            r"|\s+(?:Timebunt\s+Gen-?\s+(?=The\s+Gentiles\s+shall\s+fear))"
            r"|\s+(?:L[ae]*tatus\s+su[mn]\s+(?:la|in)\s+(?=I\s+rejoiced))"
            r"|\s+(?:O[cou]{1,2}l?i\s+omni[ou]m\s+in\s+(?=The\s+eyes\s+of\s+all))"
            r"|\s+(?:Uberafitino,\s*Do-?\s+(?=Th[eo][su]\s+hast\s+delivered))"
            r")",
            text,
        )
        if m_gr and m_gr.start() >= 12:
            return m_gr.start(), "gradual", "Gradual", text[m_gr.end() :].strip(), True
    if source_id.endswith(".lesson") and "pentecost" in source_id:
        m_al = re.search(r"(?<=[.?!])\s+Alleluia,\s*alleluia\.\s*Emitte\s+Allel\.,\s*allel\.\s+(?=Send\s+forth\b)", text)
        if m_al and m_al.start() >= 12:
            return m_al.start(), "gradual", "Gradual", text[m_al.end() :].strip(), True
    if source_id.endswith(".gradual"):
        m_gsp = re.search(r"(?<=[.?!])\s+(?=V\.\s+The\s+Angel\s+Gabriel,\s+from\s+the\s+above-quoted\s+Mass\b)", text)
        if m_gsp and m_gsp.start() >= 12:
            child_txt = re.sub(r"^V\.\s+", "", text[m_gsp.end() :].strip())
            return m_gsp.start(), "gospel", "Gospel", child_txt, False
    if source_id.endswith(".gospel"):
        m_off = re.search(r"(?<=[.?!])\s+(?=I\s+h+ave\s+found\s+David,\s+my\s+servant\b)", text)
        if m_off and m_off.start() >= 12:
            return m_off.start(), "offertory", "Offertory", text[m_off.end() :].strip(), True
        m_asc = re.search(r"\s+Offertory\s+(?:Ascendit|Aficendit)\s+De[ua][sn]\s+in\s+(?=God\s+i[sf]\s+gone\s+[ou]p)", text)
        if m_asc and m_asc.start() >= 12:
            return m_asc.start(), "offertory", "Offertory", text[m_asc.end() :].strip(), True
    if source_id.endswith(".offertory"):
        m_sec = re.search(r"(?<=[.?!])\s+(?=(?:DO|TO)\s+[Tt]hou\s+favourably\s+regard\s+these\s+Sacrifices\b|[/]?O\s+LORD\s+our\s+God,\s+who\s+hast\s+ordained\b)", text)
        if m_sec and m_sec.start() >= 12:
            return m_sec.start(), "secret", "Secret", text[m_sec.end() :].strip(), False
    if source_id.endswith(".secret"):
        m_com = re.search(r"(?<=[.?!])\s+(?=They\s+have\s+pierced\s+my\s+hands\s+and\s+my\s+feet\b)", text)
        if m_com and m_com.start() >= 12:
            return m_com.start(), "communion", "Communion", text[m_com.end() :].strip(), True
    if source_id.endswith(".communion"):
        m_pc = re.search(r"(?<=[.?!])\s+(?=afford\s+us\s+help,\s+O\s+Lord\b)", text, re.IGNORECASE)
        if m_pc and m_pc.start() >= 12:
            return m_pc.start(), "postcommunion", "Post-Communion", text[m_pc.end() :].strip(), False

    m_phil = re.search(
        r"(?:(?<=^)|(?<=[.?!]))\s+(?:[12]\s*)?(?:Phil|Rom|Cor|Gal|Eph|Col|Thess|Heb|Pet|Jas)\.?\s+(?=(?:BRETHREN|DEARLY\s+beloved)\b)",
        text,
    )
    if m_phil and m_phil.start() >= 12 and source_id.endswith(".collect"):
        return m_phil.start(), "epistle", "Epistle", text[m_phil.start() :].strip(), False

    src_part = re.sub(r"_\d+$", "", source_id.split(".", 1)[-1])
    if src_part in {"epistle", "lesson", "prayer", "introit", "collect"}:
        for ma in _EMBEDDED_ALLELUIA_SPLIT_RE.finditer(text):
            if ma.start() < 12:
                continue
            tail_a = text[ma.end() :].strip()
            if re.match(r"^(?:Alleluia|Allel)[.,:;!\s]*$", tail_a, re.IGNORECASE):
                continue
            pk_a = "alleluia" if "pentecost_ember" in source_id else "gradual"
            pt_a = "Alleluia" if pk_a == "alleluia" else "Gradual"
            return ma.start(), pk_a, pt_a, tail_a, True
    return None


def _split_embedded_parts_in_mass(
    parts_out: List[Dict[str, Any]],
    spec: missal_tempora_spec.TemporalMassSpec,
    citation_parser: Any,
    valid_dr_nodes: Set[str],
    build_node_fn: Callable[..., Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """
    Post-repair pass splitting any residual liturgical headers exposed after node/token OCR repairs
    (for example `christmas_day.gradual`, `corpus_christi.introit`, `easter_tuesday.sequence`, `intro`).
    """
    if not parts_out:
        return parts_out

    used: Set[str] = {n["id"].split(".", 1)[-1] for n in parts_out}
    work_queue = list(parts_out)
    result: List[Dict[str, Any]] = []
    seen_split_keys: Set[Tuple[str, str]] = set()
    budget = max(40, len(parts_out) * 8)

    while work_queue:
        if budget <= 0:
            result.extend(work_queue)
            break
        budget -= 1
        node = work_queue.pop(0)
        if node.get("poetry"):
            result.append(node)
            continue

        txt = node.get("text", "")
        local_id = node["id"].split(":", 1)[-1]
        is_intro = local_id.endswith(".intro")
        hit_from_rubric = False
        hit = _detect_embedded_split(txt, source_id=local_id)

        if hit is None and is_intro:
            for r_txt in node.get("rubrics", []):
                r_hit = _detect_embedded_split(f". {r_txt}", source_id=local_id)
                if r_hit is not None:
                    hit = r_hit
                    hit_from_rubric = True
                    break

        if hit is None:
            result.append(node)
            continue

        pos, child_pk, child_title, child_body, child_is_chant = hit
        head_txt = txt if hit_from_rubric else txt[:pos].strip()
        if is_intro and not head_txt:
            head_txt = f"Station: {spec.roman_station}." if spec.roman_station else spec.title

        head_rubrics: List[str] = []
        for rb in node.get("rubrics", []):
            if rb in child_body or child_body[:35] in rb or (is_intro and "BE mindful, O Lord" in rb):
                cut_m = _EMBEDDED_SPLIT_HEADER_RE.search(f". {rb}")
                if not cut_m and is_intro:
                    cut_m = re.search(r"(?:\.Vary\s+Major's\.|BE\s+mindful,\s+O\s+Lord)", rb)
                prefix_rb = rb[: max(0, cut_m.start() - (2 if cut_m.re == _EMBEDDED_SPLIT_HEADER_RE else 0))].strip() if cut_m else ""
                if prefix_rb:
                    head_rubrics.append(prefix_rb)
            else:
                head_rubrics.append(rb)

        head_lat = node.get("latin_text") or ""
        child_lat: Optional[str] = None
        if child_is_chant and head_lat:
            if child_pk == "gradual" and re.match(r"^(?:Graduale\.|Grad\.|Gradual\.)", head_lat.strip()):
                child_lat = re.sub(r"^(?:Graduale\.|Grad\.|Gradual\.)\s*", "", head_lat.strip())
                head_lat = ""
            else:
                for marker in _EMBEDDED_LATIN_LABELS.get(child_pk, ()):
                    idx_la = head_lat.find(marker)
                    if idx_la > 12:
                        child_lat = head_lat[idx_la + len(marker) :].strip()
                        head_lat = head_lat[:idx_la].strip()
                        break

        head_local = node["id"].split(":", 1)[-1]
        head_part_base = re.sub(r"_\d+$", "", head_local.split(".", 1)[-1])
        head_cits = None if (is_intro and spec.roman_station) else citation_parser
        head_node = build_node_fn(
            local_id=head_local,
            mass_id=spec.mass_id,
            title=node["title"],
            text=missal_tempora_repairs.apply_temporal_text_repairs(head_local, head_txt, is_latin=False),
            latin_text=missal_tempora_repairs.apply_temporal_text_repairs(head_local, head_lat, is_latin=True) if head_lat else None,
            latin_incipit=extract_latin_incipit(head_lat) if (head_lat and node.get("latin_incipit")) else node.get("latin_incipit"),
            rubrics=head_rubrics or None,
            notes=(node.get("notes") or None) if is_intro else None,
            citation_parser=head_cits,
            valid_dr_nodes=valid_dr_nodes,
        )
        if head_cits is not None:
            aligned_head = _align_reading_citations_with_douay_rheims(
                part_key=head_part_base,
                eng_text=head_node["text"],
                cues=list(head_node.get("notes", [])),
                existing_cits=list(head_node.get("citations", [])),
                valid_dr_nodes=valid_dr_nodes,
            )
            if aligned_head:
                head_node["citations"] = aligned_head
                dr_h = [str(c["label"]) for c in aligned_head if str(c.get("target", "")).startswith("douay-rheims:") and c.get("label")]
                if dr_h:
                    head_node["notes"] = [f"{head_node['title']}: {'; '.join(dr_h)}"]
        recheck_head = (
            not hit_from_rubric
            and len(head_node["text"]) < len(txt)
            and _detect_embedded_split(head_node["text"], source_id=head_local) is not None
            and (head_local, f"{child_pk}:rehead") not in seen_split_keys
        )
        if not recheck_head:
            result.append(head_node)

        # If splitting `child_pk` produces a prefix right before an existing `<mass_id>.<child_pk>` node
        # (for example `advent_4.introit` or `sacred_heart_of_jesus.gradual`), merge them seamlessly.
        if (
            work_queue
            and work_queue[0]["id"] == f"roman-missal:{spec.mass_id}.{child_pk}"
            and not child_pk.startswith("prophecy")
        ):
            nxt_n = work_queue[0]
            nxt_local = nxt_n["id"].split(":", 1)[-1]
            nxt_tail_eng = nxt_n["text"]
            nxt_head_lat = child_lat or ""
            if child_pk == "gradual" and child_body == "Send forth":
                nxt_tail_eng = re.sub(r"^\s*crea-\s+", "", nxt_tail_eng)
            if child_pk == "gradual" and child_body.startswith("This is the day"):
                nxt_head_lat = "Haec dies quam fecit Dominus: exultemus et laetemur in ea. Dicant nunc"
            merged_eng = missal_tempora_repairs.apply_temporal_text_repairs(
                nxt_local,
                f"{child_body} {nxt_tail_eng}".strip(),
                is_latin=False,
            )
            merged_lat = (
                missal_tempora_repairs.apply_temporal_text_repairs(
                    nxt_local,
                    f"{nxt_head_lat} {nxt_n.get('latin_text') or ''}".strip(),
                    is_latin=True,
                )
                if (nxt_head_lat or nxt_n.get("latin_text"))
                else None
            )
            merged_node = build_node_fn(
                local_id=nxt_local,
                mass_id=spec.mass_id,
                title=nxt_n["title"],
                text=merged_eng,
                latin_text=merged_lat,
                latin_incipit=extract_latin_incipit(merged_lat) if (merged_lat and child_is_chant) else nxt_n.get("latin_incipit"),
                rubrics=nxt_n.get("rubrics"),
                notes=nxt_n.get("notes"),
                citation_parser=citation_parser,
                valid_dr_nodes=valid_dr_nodes,
            )
            aligned_m = _align_reading_citations_with_douay_rheims(
                part_key=child_pk,
                eng_text=merged_node["text"],
                cues=list(merged_node.get("notes", [])),
                existing_cits=list(merged_node.get("citations", [])),
                valid_dr_nodes=valid_dr_nodes,
            )
            if aligned_m:
                merged_node["citations"] = aligned_m
                dr_m = [str(c["label"]) for c in aligned_m if str(c.get("target", "")).startswith("douay-rheims:") and c.get("label")]
                if dr_m:
                    merged_node["notes"] = [f"{merged_node['title']}: {'; '.join(dr_m)}"]
            work_queue[0] = merged_node
            if recheck_head:
                seen_split_keys.add((head_local, f"{child_pk}:rehead"))
                work_queue.insert(0, head_node)
            continue

        # Ensure `[used]` does not collide if we create a second `postcommunion` / `secret` / etc.
        child_slug = _unique_part_id(child_pk, used)
        child_local = f"{spec.mass_id}.{child_slug}"
        repaired_child_eng = missal_tempora_repairs.apply_temporal_text_repairs(child_local, child_body, is_latin=False)
        repaired_child_lat = (
            missal_tempora_repairs.apply_temporal_text_repairs(child_local, child_lat, is_latin=True)
            if child_lat
            else None
        )
        child_cit_src = missal_tempora_repairs.normalize_scripture_cue_for_parser(repaired_child_eng[:240])
        child_node = build_node_fn(
            local_id=child_local,
            mass_id=spec.mass_id,
            title=child_title,
            text=repaired_child_eng,
            latin_text=repaired_child_lat,
            latin_incipit=extract_latin_incipit(repaired_child_lat) if (repaired_child_lat and child_is_chant) else None,
            citation_parser=citation_parser,
            valid_dr_nodes=valid_dr_nodes,
            citation_sources=[child_cit_src, repaired_child_eng],
        )
        aligned_child = _align_reading_citations_with_douay_rheims(
            part_key=child_pk,
            eng_text=child_node["text"],
            cues=[child_cit_src],
            existing_cits=list(child_node.get("citations", [])),
            valid_dr_nodes=valid_dr_nodes,
        )
        if aligned_child:
            child_node["citations"] = aligned_child
            dr_labels = [
                str(c["label"])
                for c in aligned_child
                if str(c.get("target", "")).startswith("douay-rheims:") and c.get("label")
            ]
            if dr_labels:
                child_node["notes"] = [f"{child_node['title']}: {'; '.join(dr_labels)}"]
        work_queue.insert(0, child_node)
        if recheck_head:
            seen_split_keys.add((head_local, f"{child_pk}:rehead"))
            work_queue.insert(0, head_node)

    for out_node in result:
        rbs = out_node.get("rubrics")
        if rbs:
            loc = out_node["id"].split(":", 1)[-1]
            cleaned_rbs = [
                missal_tempora_repairs.apply_temporal_text_repairs(loc, rb, is_latin=False)
                for rb in rbs
                if rb and rb.strip()
            ]
            out_node["rubrics"] = [rb for rb in cleaned_rbs if rb]
        cits = out_node.get("citations")
        if cits and len(cits) > 1:
            deduped: List[Dict[str, str]] = []
            seen_tgts: Set[str] = set()
            for c in cits:
                tgt = str(c.get("target") or "")
                if tgt and tgt not in seen_tgts:
                    seen_tgts.add(tgt)
                    deduped.append(c)
            out_node["citations"] = deduped
    return result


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
