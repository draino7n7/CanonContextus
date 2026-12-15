#!/usr/bin/env python3
"""
Deterministic bilingual parser for the Common of the Saints (`06`), Votive Masses,
Marriage Order / Nuptial Mass, Occasional Prayers, and Masses for the Dead (`07`)
of the pre-1931 Roman Missal (`romanmissaladapt00unknuoft`).

Reuses `missal_hocr` layout extraction, `missal_tempora_parser` poetry stanza extraction
and Douay-Rheims 4-gram shingle reading alignment, and `missal_commune_votive_repairs`
OCR normalization while keeping Proper of the Season (`02`/`03`) untouched.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import re
from typing import Any, Callable, Dict, List, Optional, Sequence, Set, Tuple

import missal_commune_votive_repairs
import missal_commune_votive_spec
import missal_hocr
import missal_repairs
import missal_tempora_parser
import missal_tempora_repairs
import missal_tempora_spec


# Dies Irae Sequence window inside Masses for the Dead (`L668` y=635 -> `L669` y<1330).
DIES_IRAE_POETRY_WINDOW = missal_tempora_parser.PoetryWindow(
    mass_id="votive.requiem",
    part_base="sequence",
    title_prefix="Sequence: Dies irae, dies illa",
    latin_incipit="Dies irae, dies illa",
    slices=(
        missal_tempora_spec.LeafSlice(668, 635, None),
        missal_tempora_spec.LeafSlice(669, 0, 1330),
    ),
    break_mode="stabat",
)


@dataclass
class _WorkingPart:
    part_key: str
    title: str
    is_chant: bool = False
    is_reading: bool = False
    force_latin_incipit: bool = False
    has_curated_cue: bool = False
    lat_lines: List[str] = field(default_factory=list)
    eng_lines: List[str] = field(default_factory=list)
    rubric_lines: List[str] = field(default_factory=list)
    margin_cues: List[str] = field(default_factory=list)


# Exact per-(leaf, y0-band) structural starts where historical chOCR drop-caps
# omitted or badly mangled the printed part label, or where numbered sub-sections begin.
# Format: (mass_id, leaf) -> tuple of (y_min, y_max, part_key, title, is_chant, is_reading, cue_hint)
_CURATED_PART_ANCHORS: Dict[Tuple[str, int], Tuple[Tuple[int, int, str, str, bool, bool, str], ...]] = {
    ("commune.bvm_advent", 367): (
        (545, 585, "introit", "Introit", True, False, ""),
        (1230, 1270, "lesson", "Lesson", False, True, "Lesson, Isa. 7:10-15"),
        (1755, 1795, "gradual", "Gradual", True, False, ""),
    ),
    ("commune.bvm_advent", 368): (
        (745, 785, "gospel", "Gospel", False, True, "Gospel, Luke 1:26-38"),
        (1955, 1995, "offertory", "Offertory", True, False, ""),
        (2195, 2235, "secret", "Secret", False, False, ""),
    ),
    ("commune.bvm_christmas_to_candlemas", 369): (
        (1125, 1165, "introit", "Introit", True, False, ""),
        (1555, 1595, "collect", "Collect (Reference)", False, False, ""),
        (1608, 1645, "epistle", "Epistle (Reference)", False, True, "Epistle, Titus 3:4-7"),
        (1660, 1700, "gradual", "Gradual", True, False, ""),
    ),
    ("commune.bvm_christmas_to_candlemas", 370): (
        (225, 265, "tract", "Tract (After Septuagesima)", True, False, ""),
        (700, 745, "gospel", "Gospel (Reference)", False, True, "Gospel, Luke 2:15-20"),
        (750, 795, "offertory", "Offertory", True, False, ""),
        (1000, 1040, "secret", "Secret (Reference)", False, False, ""),
        (1050, 1095, "preface", "Preface of the B. V. Mary", False, False, ""),
        (1105, 1145, "communion", "Communion", True, False, ""),
        (1255, 1295, "postcommunion", "Post-Communion (Reference)", False, False, ""),
    ),
    ("commune.bvm_candlemas_to_easter", 370): (
        (1435, 1480, "introit_collect_epistle", "Introit, Collect, and Epistle (Reference)", False, False, ""),
        (1490, 1525, "gradual", "Gradual", True, False, ""),
        (2110, 2145, "gospel", "Gospel (Reference)", False, True, "Gospel, Luke 11:27-28"),
        (2150, 2185, "offertory", "Offertory (Reference)", True, False, ""),
        (2190, 2225, "secret", "Secret (Reference)", False, False, ""),
        (2230, 2265, "communion", "Communion (Reference)", True, False, ""),
        (2268, 2310, "postcommunion", "Post-Communion (Reference)", False, False, ""),
    ),
    ("commune.bvm_easter_to_pentecost", 371): (
        (335, 375, "introit", "Introit", True, False, ""),
        (735, 780, "collect_and_epistle", "Collect and Epistle (Reference)", False, False, ""),
        (795, 840, "alleluia", "Paschal Alleluia", True, False, ""),
        (1220, 1260, "gospel", "Gospel", False, True, "Gospel, John 19:25-27"),
        (1560, 1605, "offertory", "Offertory", True, False, ""),
        (1810, 1850, "secret_to_postcommunion", "Secret, Preface, Communion, and Post-Communion (Reference)", False, False, ""),
    ),
    ("commune.bvm_pentecost_to_advent", 371): (
        (1990, 2030, "introit", "Introit", True, False, ""),
    ),
    ("commune.bvm_pentecost_to_advent", 372): (
        (350, 390, "collect", "Collect", False, False, ""),
        (735, 775, "collect_help_of_christians", "Collect: B. V. M. Help of Christians", False, False, ""),
        (1005, 1055, "collect_ransom", "Collect: B. V. M. of Ransom (Sept. 24)", False, False, ""),
        (1405, 1455, "collect_suffrage", "Collect: B. V. M. of Suffrage", False, False, ""),
        (1670, 1710, "collect_presentation", "Collect: Presentation of B. V. M. (Nov. 21)", False, False, ""),
        (2075, 2115, "lesson", "Lesson", False, True, "Lesson, Ecclus. 24:14-16"),
    ),
    ("commune.bvm_pentecost_to_advent", 373): (
        (265, 305, "gradual", "Gradual", True, False, ""),
        (835, 880, "gospel", "Gospel", False, True, "Gospel, Luke 11:27-28"),
        (1125, 1165, "offertory", "Offertory", True, False, ""),
        (1370, 1410, "secret", "Secret", False, False, ""),
        (1620, 1660, "secret_help_of_christians", "Secret: B. V. M. Help of Christians", False, False, ""),
        (1880, 1930, "secret_suffrage", "Secret: B. V. M. of Suffrage", False, False, ""),
        (2150, 2190, "preface", "Preface of the B. V. Mary", False, False, ""),
    ),
    ("commune.bvm_pentecost_to_advent", 374): (
        (190, 230, "communion", "Communion", True, False, ""),
        (345, 385, "postcommunion", "Post-Communion", False, False, ""),
        (645, 685, "postcommunion_help_of_christians", "Post-Communion: B. V. M. Help of Christians", False, False, ""),
        (935, 980, "postcommunion_suffrage", "Post-Communion: B. V. M. of Suffrage", False, False, ""),
    ),
    ("commune.vigil_of_apostle", 374): (
        (1400, 1445, "introit", "Introit", True, False, ""),
        (1725, 1765, "collect", "Collect", False, False, ""),
        (1970, 2015, "lesson", "Lesson", False, True, "Lesson, Ecclus. 44:25-45:9"),
    ),
    ("commune.vigil_of_apostle", 375): (
        (545, 585, "gradual", "Gradual", True, False, ""),
        (835, 875, "gospel", "Gospel", False, True, "Gospel, John 15:12-16"),
        (1450, 1495, "offertory", "Offertory", True, False, ""),
        (1625, 1665, "secret", "Secret", False, False, ""),
        (1960, 2000, "preface", "Common Preface", False, False, ""),
        (2015, 2055, "communion", "Communion", True, False, ""),
        (2185, 2230, "postcommunion", "Post-Communion", False, False, ""),
    ),
    ("commune.apostles", 376): (
        (415, 460, "introit", "Introit", True, False, ""),
        (905, 945, "lesson", "Lesson (Common to St. Matthew and St. Mark)", False, True, "Lesson, Ezek. 1:10-14"),
        (1625, 1665, "gradual_1", "1. Gradual (Apostles out of Easter)", True, False, ""),
    ),
    ("commune.apostles", 377): (
        (1060, 1105, "gradual_2", "2. Gradual (St. Thomas and St. Matthias)", True, False, ""),
        (2070, 2115, "gradual_3", "3. Gradual (St. Barnabas, St. Luke, St. Mark)", True, False, ""),
    ),
    ("commune.apostles", 378): (
        (690, 735, "gospel", "Gospel (St. Mark, St. Luke, and Others)", False, True, "Gospel, Luke 10:1-9"),
        (1525, 1565, "offertory_1", "1. Offertory (SS. Andrew, Peter, James, Bartholomew, Luke, Mark)", True, False, ""),
        (1830, 1870, "offertory_2", "2. Offertory (SS. Thomas, James, Simon and Jude, Peter and Paul)", True, False, ""),
        (2130, 2170, "offertory_3", "3. Offertory (SS. Matthias and Barnabas)", True, False, ""),
    ),
    ("commune.apostles", 379): (
        (355, 395, "secret", "Secret (Proper Notice)", False, False, ""),
        (425, 465, "preface", "Preface for Apostles", False, False, ""),
        (505, 545, "communion", "Communion", True, False, ""),
        (810, 850, "postcommunion", "Post-Communion (Proper Notice)", False, False, ""),
    ),
    ("commune.one_martyr_bishop_1", 379): (
        (1115, 1160, "introit", "Introit", True, False, ""),
        (1460, 1500, "collect", "Collect", False, False, ""),
        (1660, 1700, "epistle", "Epistle", False, True, "Epistle, James 1:12-18"),
    ),
    ("commune.one_martyr_bishop_1", 380): (
        (190, 235, "gradual", "Gradual", True, False, ""),
        (1455, 1500, "tract", "Tract (Septuagesima to Easter)", True, False, ""),
        (1855, 1895, "gospel", "Gospel", False, True, "Gospel, Luke 14:26-33"),
    ),
    ("commune.one_martyr_bishop_1", 381): (
        (830, 875, "offertory", "Offertory", True, False, ""),
        (1025, 1070, "secret", "Secret", False, False, ""),
        (1240, 1280, "communion", "Communion", True, False, ""),
    ),
    ("commune.one_martyr_bishop_1", 382): (
        (200, 245, "postcommunion", "Post-Communion", False, False, ""),
    ),
    ("commune.one_martyr_bishop_2", 382): (
        (615, 655, "introit", "Introit", True, False, ""),
        (955, 995, "collect", "Collect", False, False, ""),
        (1165, 1205, "epistle", "Epistle", False, True, "Epistle, 2 Cor. 1:3-7"),
        (1870, 1915, "gradual", "Gradual", True, False, ""),
    ),
    ("commune.one_martyr_bishop_2", 383): (
        (205, 245, "tract", "Tract (Septuagesima to Easter)", True, False, ""),
        (640, 680, "gospel", "Gospel", False, True, "Gospel, Matt. 16:24-27"),
        (1115, 1155, "offertory", "Offertory", True, False, ""),
        (1360, 1400, "secret", "Secret", False, False, ""),
        (1505, 1550, "communion", "Communion", True, False, ""),
        (1660, 1700, "postcommunion", "Post-Communion", False, False, ""),
    ),
    ("commune.one_martyr_not_bishop_1", 383): (
        (2060, 2100, "introit", "Introit", True, False, ""),
    ),
    ("commune.one_martyr_not_bishop_1", 384): (
        (445, 485, "collect", "Collect", False, False, ""),
        (645, 685, "lesson", "Lesson", False, True, "Lesson, Wisd. 10:10-14"),
        (1360, 1400, "gradual", "Gradual", True, False, ""),
        (1950, 1990, "gospel", "Gospel", False, True, "Gospel, Matt. 10:34-42"),
    ),
    ("commune.one_martyr_not_bishop_1", 385): (
        (750, 795, "offertory", "Offertory", True, False, ""),
        (955, 995, "secret", "Secret", False, False, ""),
        (1150, 1190, "communion", "Communion", True, False, ""),
        (1340, 1385, "postcommunion", "Post-Communion", False, False, ""),
    ),
    ("commune.one_martyr_not_bishop_2", 385): (
        (1695, 1735, "introit", "Introit", True, False, ""),
        (2080, 2120, "collect", "Collect", False, False, ""),
    ),
    ("commune.one_martyr_not_bishop_2", 386): (
        (185, 225, "epistle", "Epistle", False, True, "Epistle, 2 Tim. 2:8-10; 3:10-12"),
        (750, 795, "gradual", "Gradual", True, False, ""),
        (1330, 1365, "gospel", "Gospel", False, True, "Gospel, Matt. 10:26-32"),
        (1940, 1980, "offertory", "Offertory", True, False, ""),
        (2135, 2175, "secret", "Secret", False, False, ""),
    ),
    ("commune.one_martyr_not_bishop_2", 387): (
        (165, 205, "communion", "Communion", True, False, ""),
        (365, 405, "postcommunion", "Post-Communion", False, False, ""),
    ),
    ("commune.one_martyr_easter", 387): (
        (790, 830, "introit", "Introit", True, False, ""),
        (1235, 1275, "collect_bishop_1", "1. Collect (Martyr-Bishop)", False, False, ""),
        (1435, 1475, "collect_bishop_2", "2. Collect (Martyr-Bishop)", False, False, ""),
        (1655, 1700, "collect_1", "1. Collect (Martyr only)", False, False, ""),
        (1855, 1895, "collect_2", "2. Collect (Martyr only)", False, False, ""),
        (2070, 2110, "lesson", "Lesson", False, True, "Lesson, Wisd. 5:1-5"),
    ),
    ("commune.one_martyr_easter", 388): (
        (490, 530, "alleluia", "Paschal Alleluia", True, False, ""),
        (825, 865, "gospel", "Gospel", False, True, "Gospel, John 15:1-7"),
        (1525, 1565, "offertory", "Offertory", True, False, ""),
        (1720, 1765, "secret_bishop_1", "1. Secret (Martyr-Bishop)", False, False, ""),
        (1915, 1960, "secret_bishop_2", "2. Secret (Martyr-Bishop)", False, False, ""),
        (2110, 2150, "secret_1", "1. Secret (Martyr only)", False, False, ""),
    ),
    ("commune.one_martyr_easter", 389): (
        (160, 200, "secret_2", "2. Secret (Martyr only)", False, False, ""),
        (310, 350, "communion", "Communion", True, False, ""),
        (505, 545, "postcommunion_bishop_1", "1. Post-Communion (Martyr-Bishop)", False, False, ""),
        (745, 785, "postcommunion_bishop_2", "2. Post-Communion (Martyr-Bishop)", False, False, ""),
        (945, 985, "postcommunion_1", "1. Post-Communion (Martyr only)", False, False, ""),
        (1135, 1175, "postcommunion_2", "2. Post-Communion (Martyr only, Reference)", False, False, ""),
    ),
    ("commune.many_martyrs_easter", 389): (
        (1385, 1425, "introit", "Introit", True, False, ""),
        (1770, 1810, "collect", "Collect (Reference)", False, False, ""),
        (1890, 1930, "epistle", "Epistle (Reference)", False, True, "Epistle, 1 Pet. 1:3-7"),
        (1975, 2015, "alleluia", "Paschal Alleluia", True, False, ""),
    ),
    ("commune.many_martyrs_easter", 390): (
        (195, 235, "gospel", "Gospel", False, True, "Gospel, John 15:5-11"),
        (900, 945, "offertory", "Offertory", True, False, ""),
        (1115, 1155, "secret", "Secret (Reference)", False, False, ""),
        (1215, 1255, "communion", "Communion", True, False, ""),
        (1375, 1420, "postcommunion", "Post-Communion (Reference)", False, False, ""),
    ),
    ("commune.many_martyrs_1", 390): (
        (1730, 1775, "introit", "Introit", True, False, ""),
    ),
    ("commune.many_martyrs_1", 391): (
        (180, 220, "collect", "Collect", False, False, ""),
        (380, 420, "lesson", "Lesson", False, True, "Lesson, Wisd. 3:1-8"),
        (1090, 1135, "gradual", "Gradual", True, False, ""),
    ),
    ("commune.many_martyrs_1", 392): (
        (165, 205, "tract", "Tract (Septuagesima to Easter)", True, False, ""),
        (530, 575, "gospel", "Gospel", False, True, "Gospel, Luke 21:9-19"),
        (1495, 1540, "offertory", "Offertory", True, False, ""),
        (1760, 1800, "secret", "Secret", False, False, ""),
        (1975, 2020, "communion", "Communion", True, False, ""),
    ),
    ("commune.many_martyrs_1", 393): (
        (180, 225, "postcommunion", "Post-Communion", False, False, ""),
    ),
    ("commune.many_martyrs_2", 393): (
        (535, 580, "introit", "Introit", True, False, ""),
        (920, 960, "collect", "Collect", False, False, ""),
        (1120, 1165, "lesson", "Lesson", False, True, "Lesson, Wisd. 5:16-20"),
        (1600, 1645, "gradual", "Gradual", True, False, ""),
    ),
    ("commune.many_martyrs_2", 394): (
        (210, 255, "gospel", "Gospel", False, True, "Gospel, Luke 6:17-23"),
        (970, 1015, "offertory", "Offertory", True, False, ""),
        (1220, 1260, "secret", "Secret", False, False, ""),
        (1420, 1465, "communion", "Communion", True, False, ""),
        (1580, 1620, "postcommunion", "Post-Communion", False, False, ""),
    ),
    ("commune.many_martyrs_3", 394): (
        (1975, 2020, "introit", "Introit", True, False, ""),
    ),
    ("commune.many_martyrs_3", 395): (
        (200, 240, "collect", "Collect", False, False, ""),
        (445, 490, "epistle", "Epistle", False, True, "Epistle, Heb. 10:32-38"),
        (1065, 1110, "gradual", "Gradual", True, False, ""),
        (2080, 2120, "gospel", "Gospel", False, True, "Gospel, Matt. 24:3-13"),
    ),
    ("commune.many_martyrs_3", 396): (
        (870, 915, "offertory", "Offertory", True, False, ""),
        (1160, 1200, "secret", "Secret", False, False, ""),
        (1355, 1400, "communion", "Communion", True, False, ""),
        (1600, 1645, "postcommunion", "Post-Communion", False, False, ""),
    ),
    ("commune.many_martyrs_supplements", 396): (
        (1975, 2015, "introit_1", "1. Introit", True, False, ""),
    ),
    ("commune.many_martyrs_supplements", 397): (
        (155, 195, "introit_2", "2. Introit", True, False, ""),
        (530, 570, "introit_3", "3. Introit", True, False, ""),
        (830, 870, "introit_4", "4. Introit", True, False, ""),
        (1170, 1215, "introit_5", "5. Introit", True, False, ""),
        (1510, 1555, "epistle_1", "1. Epistle", False, True, "Epistle, Heb. 11:33-39"),
    ),
    ("commune.many_martyrs_supplements", 398): (
        (175, 215, "lesson_2", "2. Lesson", False, True, "Lesson, Wisd. 10:17-20"),
        (610, 650, "epistle_3", "3. Epistle", False, True, "Epistle, Rom. 5:1-5"),
        (1045, 1085, "lesson_4", "4. Lesson", False, True, "Lesson, Apoc. 7:13-17"),
        (1710, 1755, "epistle_5", "5. Epistle", False, True, "Epistle, James 1:2-12"),
    ),
    ("commune.many_martyrs_supplements", 399): (
        (620, 660, "epistle_6", "6. Epistle", False, True, "Epistle, 1 Pet. 4:13-19"),
        (1390, 1430, "lesson_7", "7. Lesson", False, True, "Lesson, Apoc. 19:1-9"),
    ),
    ("commune.many_martyrs_supplements", 400): (
        (335, 375, "lesson_8", "8. Lesson", False, True, "Lesson, Ecclus. 44:10-15"),
        (725, 765, "gradual_1", "1. Gradual", True, False, ""),
        (1225, 1265, "tract_1", "Tract (Septuagesima to Easter)", True, False, ""),
        (1480, 1520, "gradual_2", "2. Gradual", True, False, ""),
    ),
    ("commune.many_martyrs_supplements", 401): (
        (335, 375, "gradual_3", "3. Gradual", True, False, ""),
        (930, 975, "gradual_4", "4. Gradual", True, False, ""),
        (1490, 1530, "gradual_5", "5. Gradual", True, False, ""),
        (2055, 2095, "gospel_1", "1. Gospel", False, True, "Gospel, Matt. 11:25-30"),
    ),
    ("commune.many_martyrs_supplements", 402): (
        (580, 620, "gospel_2", "2. Gospel", False, True, "Gospel, Luke 11:47-51"),
        (1195, 1240, "gospel_3", "3. Gospel", False, True, "Gospel, Luke 10:16-20"),
        (1725, 1765, "gospel_4", "4. Gospel", False, True, "Gospel, Luke 12:1-8"),
    ),
    ("commune.many_martyrs_supplements", 403): (
        (470, 510, "offertory_1", "1. Offertory", True, False, ""),
        (650, 690, "offertory_2", "2. Offertory", True, False, ""),
        (790, 830, "offertory_3", "3. Offertory", True, False, ""),
        (1005, 1045, "offertory_4", "4. Offertory", True, False, ""),
        (1185, 1225, "offertory_5", "5. Offertory", True, False, ""),
        (1450, 1490, "communion_1", "1. Communion", True, False, ""),
        (1590, 1630, "communion_2", "2. Communion", True, False, ""),
        (1890, 1930, "communion_3", "3. Communion", True, False, ""),
        (2105, 2145, "communion_4", "4. Communion", True, False, ""),
    ),
    ("commune.many_martyrs_supplements", 404): (
        (140, 180, "communion_5", "5. Communion", True, False, ""),
        (390, 430, "communion_6", "6. Communion", True, False, ""),
        (730, 770, "communion_7", "7. Communion", True, False, ""),
        (945, 985, "communion_8", "8. Communion", True, False, ""),
    ),
    ("commune.confessor_bishop_1", 404): (
        (1520, 1565, "introit", "Introit", True, False, ""),
        (1900, 1945, "collect", "Collect", False, False, ""),
        (2105, 2145, "lesson", "Lesson", False, True, "Lesson, Ecclus. 44:16-45:20"),
    ),
    ("commune.confessor_bishop_1", 405): (
        (765, 810, "gradual", "Gradual", True, False, ""),
        (1225, 1265, "tract", "Tract (Septuagesima to Easter)", True, False, ""),
        (1685, 1725, "alleluia", "Paschal Alleluia", True, False, ""),
        (1875, 1915, "gospel", "Gospel", False, True, "Gospel, Matt. 25:14-23"),
    ),
    ("commune.confessor_bishop_1", 406): (
        (835, 875, "offertory", "Offertory", True, False, ""),
        (1080, 1120, "secret", "Secret", False, False, ""),
        (1240, 1280, "communion", "Communion", True, False, ""),
        (1480, 1525, "postcommunion", "Post-Communion", False, False, ""),
    ),
    ("commune.confessor_bishop_2", 406): (
        (1910, 1950, "introit", "Introit", True, False, ""),
    ),
    ("commune.confessor_bishop_2", 407): (
        (160, 200, "collect", "Collect", False, False, ""),
        (435, 475, "epistle", "Epistle", False, True, "Epistle, Heb. 7:23-27"),
        (970, 1010, "gradual", "Gradual", True, False, ""),
        (1575, 1615, "tract", "Tract (Septuagesima to Easter)", True, False, ""),
        (2030, 2070, "alleluia", "Paschal Alleluia", True, False, ""),
    ),
    ("commune.confessor_bishop_2", 408): (
        (145, 185, "gospel", "Gospel", False, True, "Gospel, Matt. 24:42-47"),
        (665, 705, "offertory", "Offertory", True, False, ""),
        (865, 905, "secret", "Secret", False, False, ""),
        (1155, 1195, "communion", "Communion", True, False, ""),
        (1440, 1480, "postcommunion", "Post-Communion", False, False, ""),
    ),
    ("commune.doctors", 408): (
        (1815, 1855, "introit", "Introit", True, False, ""),
    ),
    ("commune.doctors", 409): (
        (210, 250, "collect", "Collect", False, False, ""),
        (600, 640, "lesson_1", "1. Lesson", False, True, "Lesson, Ecclus. 39:6-14"),
        (1310, 1350, "lesson_2", "2. Lesson", False, True, "Lesson, Wisd. 7:7-14"),
        (2120, 2160, "epistle_3", "3. Epistle", False, True, "Epistle, 2 Tim. 4:1-8"),
    ),
    ("commune.doctors", 410): (
        (900, 940, "gradual_1", "1. Gradual", True, False, ""),
        (1820, 1860, "gradual_2", "2. Gradual", True, False, ""),
    ),
    ("commune.doctors", 411): (
        (765, 805, "tract", "Tract (Septuagesima to Easter)", True, False, ""),
        (1210, 1255, "alleluia", "Paschal Alleluia", True, False, ""),
        (1615, 1655, "gospel", "Gospel", False, True, "Gospel, Matt. 5:13-19"),
    ),
    ("commune.doctors", 412): (
        (350, 395, "offertory", "Offertory", True, False, ""),
        (785, 825, "secret", "Secret", False, False, ""),
        (980, 1020, "communion", "Communion", True, False, ""),
        (1605, 1645, "postcommunion", "Post-Communion", False, False, ""),
    ),
    ("commune.confessor_not_bishop_1", 412): (
        (2070, 2115, "introit", "Introit", True, False, ""),
    ),
    ("commune.confessor_not_bishop_1", 413): (
        (330, 370, "collect", "Collect", False, False, ""),
        (535, 575, "lesson", "Lesson", False, True, "Lesson, Ecclus. 31:8-11"),
        (1015, 1055, "gradual", "Gradual", True, False, ""),
        (1985, 2030, "tract", "Tract (Septuagesima to Easter)", True, False, ""),
    ),
    ("commune.confessor_not_bishop_1", 414): (
        (330, 370, "alleluia", "Paschal Alleluia", True, False, ""),
        (530, 570, "gospel", "Gospel", False, True, "Gospel, Luke 12:35-40"),
        (1240, 1280, "offertory", "Offertory", True, False, ""),
        (1435, 1475, "secret", "Secret", False, False, ""),
        (1630, 1670, "communion", "Communion", True, False, ""),
        (2175, 2215, "postcommunion", "Post-Communion", False, False, ""),
    ),
    ("commune.confessor_not_bishop_1", 415): (
        (490, 535, "epistle_2", "Another Epistle (Phil. 3:7-12)", False, True, "Epistle, Phil. 3:7-12"),
        (1200, 1240, "gospel_2", "Another Gospel (Luke 19:12-28)", False, True, "Gospel, Luke 19:12-28"),
    ),
    ("commune.confessor_not_bishop_2", 416): (
        (745, 790, "introit", "Introit", True, False, ""),
        (1235, 1275, "collect", "Collect", False, False, ""),
        (1445, 1485, "epistle", "Epistle", False, True, "Epistle, 1 Cor. 4:9-14"),
        (2205, 2245, "gradual", "Gradual", True, False, ""),
    ),
    ("commune.confessor_not_bishop_2", 417): (
        (710, 750, "alleluia", "Paschal Alleluia", True, False, ""),
        (975, 1015, "gospel", "Gospel", False, True, "Gospel, Luke 12:32-34"),
        (1320, 1360, "offertory", "Offertory", True, False, ""),
        (1615, 1655, "secret", "Secret", False, False, ""),
        (1825, 1865, "communion", "Communion", True, False, ""),
        (2115, 2155, "postcommunion", "Post-Communion", False, False, ""),
    ),
    ("commune.abbots", 418): (
        (350, 390, "introit", "Introit", True, False, ""),
        (735, 775, "collect", "Collect", False, False, ""),
        (935, 975, "lesson", "Lesson", False, True, "Lesson, Ecclus. 45:1-6"),
        (1410, 1450, "gradual", "Gradual", True, False, ""),
        (2205, 2245, "tract", "Tract (Septuagesima to Easter)", True, False, ""),
    ),
    ("commune.abbots", 419): (
        (575, 620, "alleluia", "Paschal Alleluia", True, False, ""),
        (855, 895, "gospel", "Gospel", False, True, "Gospel, Matt. 19:27-29"),
        (1345, 1385, "offertory", "Offertory", True, False, ""),
        (1645, 1685, "secret", "Secret", False, False, ""),
        (1810, 1850, "communion", "Communion", True, False, ""),
        (2105, 2145, "postcommunion", "Post-Communion", False, False, ""),
    ),
    ("commune.virgin_martyr_1", 420): (
        (370, 415, "introit", "Introit", True, False, ""),
        (810, 850, "collect", "Collect", False, False, ""),
        (1105, 1145, "lesson", "Lesson", False, True, "Lesson, Ecclus. 51:1-8, 12"),
        (2045, 2085, "gradual", "Gradual", True, False, ""),
    ),
    ("commune.virgin_martyr_1", 421): (
        (790, 830, "tract", "Tract (Septuagesima to Easter)", True, False, ""),
        (1370, 1415, "alleluia", "Paschal Alleluia", True, False, ""),
        (1610, 1650, "gospel", "Gospel", False, True, "Gospel, Matt. 25:1-13"),
    ),
    ("commune.virgin_martyr_1", 422): (
        (435, 480, "offertory", "Offertory", True, False, ""),
        (725, 765, "secret", "Secret", False, False, ""),
        (925, 965, "communion", "Communion", True, False, ""),
        (1525, 1565, "postcommunion", "Post-Communion", False, False, ""),
    ),
    ("commune.virgin_martyr_2", 422): (
        (1945, 1990, "introit", "Introit", True, False, ""),
    ),
    ("commune.virgin_martyr_2", 423): (
        (340, 380, "collect", "Collect", False, False, ""),
        (580, 620, "lesson", "Lesson", False, True, "Lesson, Ecclus. 51:13-17"),
        (1060, 1100, "gradual", "Gradual", True, False, ""),
        (1630, 1670, "alleluia", "Paschal Alleluia", True, False, ""),
        (1840, 1880, "gospel", "Gospel", False, True, "Gospel, Matt. 13:44-52"),
    ),
    ("commune.virgin_martyr_2", 424): (
        (665, 705, "offertory", "Offertory", True, False, ""),
        (870, 910, "secret", "Secret", False, False, ""),
        (1080, 1120, "communion", "Communion", True, False, ""),
        (1375, 1415, "postcommunion", "Post-Communion", False, False, ""),
    ),
    ("commune.many_virgin_martyrs", 424): (
        (1975, 2020, "collect", "Collect", False, False, ""),
    ),
    ("commune.many_virgin_martyrs", 425): (
        (185, 225, "secret", "Secret", False, False, ""),
        (475, 515, "postcommunion", "Post-Communion", False, False, ""),
    ),
    ("commune.virgin_not_martyr_1", 425): (
        (915, 955, "introit", "Introit", True, False, ""),
        (1350, 1390, "collect", "Collect", False, False, ""),
        (1545, 1590, "epistle", "Epistle", False, True, "Epistle, 2 Cor. 10:17-11:2"),
        (1880, 1925, "gradual", "Gradual", True, False, ""),
    ),
    ("commune.virgin_not_martyr_1", 426): (
        (405, 445, "tract", "Tract (Septuagesima to Easter)", True, False, ""),
        (1025, 1065, "alleluia", "Paschal Alleluia", True, False, ""),
        (1275, 1315, "gospel", "Gospel", False, True, "Gospel, Matt. 25:1-13"),
        (1365, 1410, "offertory", "Offertory", True, False, ""),
        (1600, 1645, "secret", "Secret", False, False, ""),
        (1800, 1840, "communion", "Communion", True, False, ""),
        (2135, 2175, "postcommunion", "Post-Communion", False, False, ""),
    ),
    ("commune.virgin_not_martyr_2", 427): (
        (405, 445, "introit", "Introit", True, False, ""),
        (880, 920, "collect", "Collect", False, False, ""),
        (1080, 1120, "epistle", "Epistle", False, True, "Epistle, 1 Cor. 7:25-34"),
        (2160, 2200, "gradual", "Gradual", True, False, ""),
    ),
    ("commune.virgin_not_martyr_2", 428): (
        (510, 550, "alleluia", "Paschal Alleluia", True, False, ""),
        (675, 715, "gospel", "Gospel", False, True, "Gospel, Matt. 13:44-52"),
        (730, 775, "offertory", "Offertory", True, False, ""),
        (1035, 1080, "secret", "Secret", False, False, ""),
        (1240, 1280, "communion", "Communion", True, False, ""),
        (1525, 1565, "postcommunion", "Post-Communion", False, False, ""),
    ),
    ("commune.holy_woman_martyr_not_virgin", 428): (
        (1940, 1985, "introit", "Introit (Reference)", True, False, ""),
        (1995, 2035, "collect", "Collect (Reference)", False, False, ""),
        (2125, 2165, "lesson", "Lesson (Reference)", False, True, "Lesson, Ecclus. 51:1-8, 12"),
        (2175, 2215, "gradual", "Gradual (Reference)", True, False, ""),
    ),
    ("commune.holy_woman_martyr_not_virgin", 429): (
        (180, 225, "gospel_and_offertory", "Gospel and Offertory (Reference)", False, True, "Gospel, Matt. 13:44-52"),
        (235, 275, "secret", "Secret (Reference)", False, False, ""),
        (325, 365, "communion", "Communion (Reference)", True, False, ""),
        (380, 420, "postcommunion", "Post-Communion (Reference)", False, False, ""),
    ),
    ("commune.holy_woman_not_martyr", 429): (
        (815, 855, "introit", "Introit", True, False, ""),
        (1245, 1285, "collect", "Collect", False, False, ""),
        (1395, 1440, "lesson", "Lesson", False, True, "Lesson, Prov. 31:10-31"),
    ),
    ("commune.holy_woman_not_martyr", 430): (
        (810, 855, "gradual", "Gradual", True, False, ""),
        (1460, 1500, "alleluia", "Paschal Alleluia", True, False, ""),
        (1695, 1735, "gospel", "Gospel (Reference)", False, True, "Gospel, Matt. 13:44-52"),
        (1770, 1810, "offertory", "Offertory", True, False, ""),
        (1970, 2015, "secret", "Secret", False, False, ""),
        (2170, 2210, "communion", "Communion", True, False, ""),
    ),
    ("commune.holy_woman_not_martyr", 431): (
        (340, 385, "postcommunion", "Post-Communion", False, False, ""),
        (600, 640, "epistle_2", "Another Epistle, for Widows", False, True, "Epistle, 1 Tim. 5:3-10"),
    ),
    ("commune.dedication_of_church_day", 431): (
        (1730, 1775, "collect", "Collect (Dedication of a Church)", False, False, ""),
        (2070, 2110, "secret", "Secret (Dedication of a Church)", False, False, ""),
    ),
    ("commune.dedication_of_church_day", 432): (
        (200, 240, "postcommunion", "Post-Communion (Dedication of a Church)", False, False, ""),
        (545, 595, "collect_altar", "Collect (Dedication of an Altar)", False, False, ""),
        (840, 880, "secret_altar", "Secret (Dedication of an Altar)", False, False, ""),
        (1040, 1080, "postcommunion_altar", "Post-Communion (Dedication of an Altar)", False, False, ""),
    ),
    ("commune.dedication_of_church", 432): (
        (1565, 1610, "introit", "Introit", True, False, ""),
        (1990, 2030, "collect", "Collect", False, False, ""),
    ),
    ("commune.dedication_of_church", 433): (
        (200, 240, "lesson", "Lesson", False, True, "Lesson, Apoc. 21:2-5"),
        (725, 765, "gradual", "Gradual", True, False, ""),
        (1295, 1340, "tract", "Tract (Septuagesima to Easter)", True, False, ""),
        (1685, 1725, "alleluia", "Paschal Alleluia", True, False, ""),
        (1900, 1940, "gospel", "Gospel", False, True, "Gospel, Luke 19:1-10"),
    ),
    ("commune.dedication_of_church", 434): (
        (675, 720, "offertory", "Offertory", True, False, ""),
        (1030, 1075, "secret", "Secret", False, False, ""),
        (1430, 1475, "communion", "Communion", True, False, ""),
        (1785, 1835, "postcommunion", "Post-Communion", False, False, ""),
    ),
    ("commune.many_confessors_bishops", 435): (
        (505, 545, "introit", "Introit", True, False, ""),
        (1010, 1050, "collect_1", "1. Collect", False, False, ""),
        (1285, 1325, "collect_2", "2. Collect", False, False, ""),
        (1605, 1645, "epistle", "Epistle (Reference)", False, True, "Epistle, Heb. 13:7-17"),
        (1720, 1760, "gradual", "Gradual", True, False, ""),
    ),
    ("commune.many_confessors_bishops", 436): (
        (215, 255, "tract", "Tract (Septuagesima to Easter)", True, False, ""),
        (635, 675, "alleluia", "Paschal Alleluia", True, False, ""),
        (960, 1000, "gospel", "Gospel (Reference)", False, True, "Gospel, Mark 13:33-37"),
        (1010, 1050, "offertory", "Offertory", True, False, ""),
        (1240, 1280, "secret_1", "1. Secret", False, False, ""),
        (1510, 1550, "secret_2", "2. Secret", False, False, ""),
        (1790, 1830, "communion", "Communion", True, False, ""),
        (2115, 2155, "postcommunion_1", "1. Post-Communion", False, False, ""),
    ),
    ("commune.many_confessors_bishops", 437): (
        (345, 385, "postcommunion_2", "2. Post-Communion", False, False, ""),
    ),
    ("commune.many_confessors_not_bishops", 437): (
        (935, 975, "introit", "Introit", True, False, ""),
        (1480, 1520, "collect_1", "1. Collect", False, False, ""),
        (1740, 1780, "collect_2", "2. Collect", False, False, ""),
        (2005, 2045, "lesson", "Lesson", False, True, "Lesson, Ecclus. 2:1-13"),
    ),
    ("commune.many_confessors_not_bishops", 438): (
        (565, 610, "gradual", "Gradual", True, False, ""),
        (1260, 1300, "tract", "Tract (Septuagesima to Easter)", True, False, ""),
        (1790, 1830, "alleluia", "Paschal Alleluia", True, False, ""),
        (2040, 2080, "gospel", "Gospel (Reference)", False, True, "Gospel, Luke 12:35-40"),
        (2090, 2130, "offertory", "Offertory", True, False, ""),
    ),
    ("commune.many_confessors_not_bishops", 439): (
        (190, 230, "secret_1", "1. Secret", False, False, ""),
        (565, 605, "secret_2", "2. Secret", False, False, ""),
        (795, 835, "communion", "Communion", True, False, ""),
        (1225, 1265, "postcommunion_1", "1. Post-Communion", False, False, ""),
        (1500, 1540, "postcommunion_2", "2. Post-Communion", False, False, ""),
    ),
    ("votive.blessed_trinity", 441): (
        (1365, 1405, "introit_collect", "Introit and Collect (Reference)", False, False, ""),
        (1415, 1455, "epistle", "Epistle", False, True, "Epistle, 2 Cor. 13:11-13"),
        (1665, 1705, "gradual", "Gradual (Reference)", False, False, ""),
        (1755, 1795, "tract", "Tract (Septuagesima to Easter)", True, False, ""),
    ),
    ("votive.blessed_trinity", 442): (
        (170, 215, "alleluia", "Paschal Alleluia (During Easter-time)", True, False, ""),
        (475, 515, "gospel", "Gospel (Reference)", False, True, "Gospel, John 15:26-16:4"),
        (530, 565, "offertory_secret", "Offertory and Secret (Reference)", False, False, ""),
        (580, 620, "preface", "Preface of the Blessed Trinity", False, False, ""),
        (635, 675, "communion_postcommunion", "Communion and Post-Communion (Reference)", False, False, ""),
    ),
    ("votive.thanksgiving", 442): (
        (765, 815, "rubrics", "Mass of Thanksgiving: Rubrics and Prayers", False, False, ""),
    ),
    ("votive.holy_angels", 442): (
        (1210, 1255, "introit_collect", "Introit and Collect (Reference)", False, False, ""),
        (1265, 1305, "lesson", "Lesson", False, True, "Lesson, Apoc. 5:11-14"),
        (1920, 1965, "gradual", "Gradual", True, False, ""),
    ),
    ("votive.holy_angels", 443): (
        (210, 250, "tract", "Tract (Septuagesima to Easter)", True, False, ""),
        (585, 630, "alleluia", "Paschal Alleluia (During Easter-time)", True, False, ""),
        (825, 865, "gospel", "Gospel (Reference)", False, True, "Gospel, John 1:47-51"),
        (955, 995, "offertory_secret", "Offertory and Secret (Reference)", False, False, ""),
        (1055, 1095, "communion", "Communion", True, False, ""),
        (1300, 1340, "postcommunion", "Post-Communion", False, False, ""),
        (1515, 1555, "rubrics_st_michael", "Votive Mass of St. Michael (Reference)", False, False, ""),
    ),
    ("votive.st_peter_and_paul", 443): (
        (1685, 1740, "rubrics", "Mass of SS. Peter and Paul: Rubrics and Cross-References", False, False, ""),
    ),
    ("votive.holy_ghost", 444): (
        (220, 260, "introit_collect", "Introit and Prayers (Reference)", False, False, ""),
        (355, 395, "lesson", "Lesson (Reference)", False, True, "Lesson, Acts 8:14-17"),
        (410, 450, "gradual", "Gradual and Sequence", True, False, ""),
        (940, 980, "tract", "Tract (Septuagesima to Easter)", True, False, ""),
        (1230, 1275, "alleluia", "Paschal Alleluia (During Easter-time)", True, False, ""),
        (1530, 1570, "gospel_to_postcommunion", "Gospel, Offertory, Secret, Preface, Communion, Post-Communion (Reference)", False, False, ""),
        (1720, 1765, "rubrics_grace", "To Implore the Grace of the Holy Ghost (Rubrics)", False, False, ""),
        (1850, 1895, "collect_grace", "Collect: To Implore the Grace of the Holy Ghost", False, False, ""),
        (2140, 2185, "secret_grace", "Secret: To Implore the Grace of the Holy Ghost", False, False, ""),
    ),
    ("votive.holy_ghost", 445): (
        (250, 295, "postcommunion_grace", "Post-Communion: To Implore the Grace of the Holy Ghost", False, False, ""),
    ),
    ("votive.blessed_sacrament", 445): (
        (580, 635, "rubrics", "Mass of the Blessed Sacrament: Rubrics and Cross-References", False, False, ""),
        (1305, 1345, "tract", "Tract (From Septuagesima to Easter)", True, False, ""),
        (1725, 1765, "alleluia", "Paschal Alleluia (During Easter-time)", True, False, ""),
    ),
    ("votive.holy_cross", 445): (
        (2145, 2185, "introit", "Introit (Reference)", False, False, ""),
    ),
    ("votive.holy_cross", 446): (
        (190, 235, "collect", "Collect", False, False, ""),
        (480, 520, "epistle", "Epistle (Reference)", False, True, "Epistle, Phil. 2:8-11"),
        (610, 650, "gradual", "Gradual (Reference)", False, False, ""),
        (740, 780, "tract", "Tract (From Septuagesima to Easter)", True, False, ""),
        (1145, 1185, "alleluia", "Paschal Alleluia (During Easter-time)", False, False, ""),
        (1235, 1275, "gospel", "Gospel", False, True, "Gospel, Matt. 20:17-19"),
        (1520, 1560, "offertory", "Offertory (Reference)", False, False, ""),
        (1570, 1610, "secret", "Secret", False, False, ""),
        (1765, 1805, "preface_communion_postcommunion", "Preface, Communion, and Post-Communion (Reference)", False, False, ""),
    ),
    ("votive.passion", 446): (
        (2065, 2105, "collect", "Collect", False, False, ""),
    ),
    ("votive.passion", 447): (
        (265, 305, "gradual_tract", "Gradual and Tract (Reference and Verse)", True, False, ""),
        (660, 700, "alleluia", "Paschal Alleluia (During Easter-time)", True, False, ""),
    ),
    ("votive.saint_mary", 447): (
        (920, 965, "rubrics", "Mass of Saint Mary: Rubrics", False, False, ""),
    ),
    ("votive.immaculate_conception", 447): (
        (1235, 1280, "rubrics", "Mass of the Immaculate Conception of the B. V. Mary: Rubrics", False, False, ""),
    ),
    ("votive.bishop_anniversary", 447): (
        (1635, 1675, "collect", "Collect, Secret, and Post-Communion (Reference)", False, False, ""),
        (1765, 1805, "epistle", "Epistle (Reference)", False, True, "Epistle, Heb. 5:1-4"),
        (1815, 1855, "gospel", "Gospel", False, True, "Gospel, Mark 13:33-37"),
    ),
    ("votive.any_necessity", 448): (
        (270, 315, "introit", "Introit (Reference)", True, False, ""),
        (325, 365, "collect", "Collect", False, False, ""),
        (530, 570, "lesson", "Lesson", False, True, "Lesson, Jer. 14:7-9"),
        (830, 875, "gradual", "Gradual", True, False, ""),
        (1315, 1355, "tract", "Tract (Septuagesima to Easter)", True, False, ""),
        (1780, 1820, "alleluia", "Paschal Alleluia (During Easter-time)", True, False, ""),
        (2070, 2110, "gospel", "Gospel", False, True, "Gospel, Mark 11:22-26"),
    ),
    ("votive.any_necessity", 449): (
        (515, 555, "offertory", "Offertory (Reference)", True, False, ""),
        (565, 605, "secret", "Secret", False, False, ""),
        (720, 760, "communion", "Communion (Reference)", True, False, ""),
        (780, 825, "postcommunion", "Post-Communion", False, False, ""),
    ),
    ("votive.good_death", 449): (
        (1095, 1135, "introit", "Introit", True, False, ""),
        (1555, 1595, "collect", "Collect", False, False, ""),
        (1945, 1985, "epistle", "Epistle", False, True, "Epistle, Rom. 14:7-12"),
    ),
    ("votive.good_death", 450): (
        (425, 465, "gradual", "Gradual", True, False, ""),
        (970, 1015, "alleluia", "Paschal Alleluia (During Easter-time)", True, False, ""),
        (1305, 1345, "gospel", "Gospel", False, True, "Gospel, Luke 21:34-36"),
        (1680, 1720, "offertory", "Offertory (Reference)", True, False, ""),
        (1730, 1775, "secret", "Secret", False, False, ""),
        (2070, 2110, "communion", "Communion (Reference)", True, False, ""),
        (2120, 2160, "postcommunion", "Post-Communion", False, False, ""),
    ),
    ("votive.peace", 451): (
        (495, 535, "introit", "Introit", True, False, ""),
        (940, 980, "collect", "Collect (Reference)", False, False, ""),
        (1000, 1040, "lesson", "Lesson", False, True, "Lesson, 2 Mach. 1:1-5"),
        (1520, 1560, "gradual", "Gradual", True, False, ""),
        (2015, 2055, "tract", "Tract (Septuagesima to Easter)", True, False, ""),
    ),
    ("votive.peace", 452): (
        (280, 320, "alleluia", "Paschal Alleluia (During Easter-time)", True, False, ""),
        (480, 520, "gospel", "Gospel (Reference)", False, True, "Gospel, John 20:19-23"),
        (570, 610, "offertory", "Offertory", True, False, ""),
        (815, 855, "secret", "Secret (Reference)", False, False, ""),
        (865, 905, "communion", "Communion", True, False, ""),
        (1015, 1055, "postcommunion", "Post-Communion (Reference)", False, False, ""),
    ),
    ("votive.sick", 452): (
        (1190, 1230, "introit", "Introit", True, False, ""),
        (1740, 1780, "collect", "Collect", False, False, ""),
        (1985, 2025, "epistle", "Epistle", False, True, "Epistle, James 5:13-16"),
    ),
    ("votive.sick", 453): (
        (335, 375, "gradual", "Gradual", True, False, ""),
        (715, 755, "tract", "Tract (Septuagesima to Easter)", True, False, ""),
        (1045, 1090, "alleluia", "Paschal Alleluia (During Easter-time)", True, False, ""),
        (1305, 1345, "gospel", "Gospel (Reference)", False, True, "Gospel, Matt. 8:5-13"),
        (1445, 1485, "offertory", "Offertory", True, False, ""),
        (1615, 1655, "secret", "Secret", False, False, ""),
        (1860, 1900, "communion", "Communion", True, False, ""),
        (2070, 2110, "postcommunion", "Post-Communion", False, False, ""),
    ),
    ("votive.pilgrims_travellers", 454): (
        (280, 320, "introit", "Introit", True, False, ""),
        (610, 650, "collect", "Collect", False, False, ""),
        (860, 900, "lesson", "Lesson", False, True, "Lesson, Gen. 28:10-22"),
        (1935, 1975, "gradual", "Gradual", True, False, ""),
    ),
    ("votive.pilgrims_travellers", 455): (
        (250, 290, "tract", "Tract (Septuagesima to Easter)", True, False, ""),
        (645, 690, "alleluia", "Paschal Alleluia (During Easter-time)", True, False, ""),
        (845, 885, "gospel", "Gospel", False, True, "Gospel, Matt. 10:7-14"),
        (1520, 1560, "offertory", "Offertory (Reference)", True, False, ""),
        (1585, 1625, "secret", "Secret", False, False, ""),
        (1920, 1960, "communion", "Communion (Reference)", True, False, ""),
        (1990, 2030, "postcommunion", "Post-Communion", False, False, ""),
    ),
    ("votive.pope_coronation", 456): (
        (190, 235, "rubrics", "Mass on the Day of the Creation and Coronation of a Pope", False, False, ""),
    ),
    ("votive.election_of_pope", 456): (
        (670, 710, "introit", "Introit", True, False, ""),
        (915, 955, "collect", "Collect", False, False, ""),
        (1245, 1285, "epistle", "Epistle", False, True, "Epistle, Heb. 4:16; 5:1-7"),
        (2085, 2125, "gradual", "Gradual", True, False, ""),
    ),
    ("votive.election_of_pope", 457): (
        (385, 425, "tract", "Tract (Septuagesima to Easter)", True, False, ""),
        (675, 715, "alleluia", "Paschal Alleluia (During Easter-time)", True, False, ""),
        (870, 910, "gospel", "Gospel (Reference)", False, True, "Gospel, John 14:15-21"),
        (925, 965, "offertory", "Offertory", True, False, ""),
        (1025, 1065, "secret", "Secret", False, False, ""),
        (1270, 1310, "communion", "Communion", True, False, ""),
        (1420, 1460, "postcommunion", "Post-Communion", False, False, ""),
    ),
    ("votive.ending_of_schism", 457): (
        (1860, 1900, "introit", "Introit", True, False, ""),
        (2110, 2145, "collect", "Collect", False, False, ""),
    ),
    ("votive.ending_of_schism", 458): (
        (420, 460, "epistle", "Epistle", False, True, "Epistle, Eph. 4:1-21"),
        (1895, 1935, "gradual", "Gradual (Reference)", True, False, ""),
        (1955, 1995, "gospel", "Gospel", False, True, "Gospel, John 17:11-23"),
    ),
    ("votive.ending_of_schism", 459): (
        (1000, 1040, "offertory", "Offertory", True, False, ""),
        (1150, 1190, "secret", "Secret", False, False, ""),
        (1350, 1390, "communion", "Communion", True, False, ""),
        (1460, 1500, "postcommunion", "Post-Communion", False, False, ""),
    ),
    ("votive.remission_of_sins", 459): (
        (1780, 1815, "introit", "Introit", True, False, ""),
        (2070, 2110, "collect", "Collect", False, False, ""),
    ),
    ("votive.remission_of_sins", 460): (
        (150, 190, "epistle", "Epistle", False, True, "Epistle, Rom. 7:22-25"),
        (475, 515, "gradual", "Gradual", True, False, ""),
        (765, 810, "tract", "Tract (Septuagesima to Holy Week)", True, False, ""),
        (1085, 1130, "alleluia", "Paschal Alleluia (During Easter-time)", True, False, ""),
        (1225, 1265, "gospel", "Gospel", False, True, "Gospel, Luke 11:9-13"),
        (1745, 1785, "offertory", "Offertory", True, False, ""),
        (1855, 1895, "secret", "Secret", False, False, ""),
        (2055, 2095, "communion", "Communion (Reference)", True, False, ""),
        (2105, 2145, "postcommunion", "Post-Communion", False, False, ""),
    ),
    ("votive.against_heathen", 461): (
        (235, 275, "introit", "Introit", True, False, ""),
        (535, 575, "collect", "Collect", False, False, ""),
        (780, 820, "lesson", "Lesson (Reference)", False, True, "Lesson, Esther 13:8-17"),
        (835, 875, "gradual", "Gradual", True, False, ""),
        (1080, 1120, "tract", "Tract (Septuagesima to Holy Week)", True, False, ""),
        (1455, 1495, "alleluia", "Paschal Alleluia (During Easter-time)", True, False, ""),
        (1650, 1690, "gospel", "Gospel (Reference)", False, True, "Gospel, Luke 11:5-13"),
        (1705, 1745, "offertory", "Offertory", True, False, ""),
        (1815, 1855, "secret", "Secret", False, False, ""),
        (2065, 2105, "communion", "Communion", True, False, ""),
    ),
    ("votive.against_heathen", 462): (
        (190, 230, "postcommunion", "Post-Communion", False, False, ""),
    ),
    ("votive.time_of_war", 462): (
        (585, 625, "introit", "Introit (Reference)", True, False, ""),
        (650, 690, "collect", "Collect", False, False, ""),
        (950, 990, "lesson", "Lesson", False, True, "Lesson, Jer. 42:1-12"),
        (1745, 1785, "gradual", "Gradual", True, False, ""),
        (2145, 2180, "alleluia", "Paschal Alleluia (During Easter-time)", True, False, ""),
    ),
    ("votive.time_of_war", 463): (
        (180, 220, "gospel", "Gospel", False, True, "Gospel, Matt. 24:3-8"),
        (745, 785, "offertory", "Offertory", True, False, ""),
        (900, 940, "secret", "Secret", False, False, ""),
        (1100, 1140, "communion", "Communion", True, False, ""),
        (1155, 1195, "postcommunion", "Post-Communion", False, False, ""),
    ),
    ("votive.mortality_and_pestilence", 463): (
        (1630, 1670, "introit", "Introit", True, False, ""),
        (1875, 1915, "collect", "Collect", False, False, ""),
        (2120, 2160, "lesson", "Lesson", False, True, "Lesson, 2 Kings 24:15-25"),
    ),
    ("votive.mortality_and_pestilence", 464): (
        (915, 955, "gradual", "Gradual", True, False, ""),
        (1320, 1360, "alleluia", "Paschal Alleluia (During Easter-time)", True, False, ""),
        (1460, 1500, "gospel", "Gospel (Reference)", False, True, "Gospel, Luke 4:38-44"),
        (1515, 1555, "offertory", "Offertory", True, False, ""),
        (1710, 1750, "secret", "Secret", False, False, ""),
        (1905, 1945, "communion", "Communion", True, False, ""),
        (2055, 2095, "postcommunion", "Post-Communion", False, False, ""),
    ),
    ("votive.sacred_heart", 465): (
        (680, 715, "gradual", "Gradual and Tract (Between Septuagesima and Passion Sunday)", True, False, ""),
        (1140, 1175, "alleluia", "Paschal Alleluia (During Easter-time)", True, False, ""),
    ),
    ("votive.propagation_of_the_faith", 465): (
        (1500, 1545, "rubrics", "Mass for the Propagation of the Faith: Rubrics", False, False, ""),
        (1645, 1690, "epistle", "Epistle", False, True, "Epistle, 1 Tim. 2:1-7"),
    ),
    ("votive.order_of_marriage", 466): (
        (600, 645, "question_of_consent", "The Order of Marriage: Consent and Handfasting", False, False, ""),
        (1905, 1945, "blessing_of_ring", "Blessing of the Gold, Silver, and Ring", True, False, ""),
    ),
    ("votive.order_of_marriage", 467): (
        (570, 610, "ring_vows", "Delivering the Ring and Versicles", True, False, ""),
        (2140, 2180, "prayer", "Prayer over the Spouses (Respice)", False, False, ""),
    ),
    ("votive.nuptial_mass", 468): (
        (820, 860, "introit", "Introit", True, False, ""),
        (1200, 1245, "collect", "Collect", False, False, ""),
        (1355, 1395, "epistle", "Epistle", False, True, "Epistle, Eph. 5:22-33"),
    ),
    ("votive.nuptial_mass", 469): (
        (265, 305, "gradual", "Gradual", True, False, ""),
        (740, 780, "tract", "Tract (Septuagesima to Ash Wednesday)", True, False, ""),
        (1125, 1170, "alleluia", "Paschal Alleluia (During Easter-time)", True, False, ""),
        (1330, 1370, "gospel", "Gospel", False, True, "Gospel, Matt. 19:3-6"),
        (1810, 1850, "offertory", "Offertory", True, False, ""),
        (2010, 2050, "secret", "Secret", False, False, ""),
    ),
    ("votive.nuptial_mass", 470): (
        (295, 335, "nuptial_blessing", "The Nuptial Blessing (After the Pater Noster)", False, False, ""),
        (2135, 2175, "communion", "Communion", True, False, ""),
    ),
    ("votive.nuptial_mass", 471): (
        (175, 215, "postcommunion", "Post-Communion", False, False, ""),
        (375, 420, "solemn_blessing", "Solemn Blessing before the Placeat", False, False, ""),
    ),
    ("votive.occasional_prayers", 471): (
        (1195, 1235, "intro", "Prayers for Various Purposes: Reference Note", False, False, ""),
        (1390, 1430, "prayer_01_collect", "1. For all Degrees of the Church: Collect", False, False, ""),
        (1680, 1720, "prayer_01_secret", "1. For all Degrees of the Church: Secret", False, False, ""),
        (1880, 1920, "prayer_01_postcommunion", "1. For all Degrees of the Church: Post-Communion", False, False, ""),
        (2145, 2185, "prayer_02_collect", "2. For Prelates and their Congregations: Collect", False, False, ""),
    ),
    ("votive.occasional_prayers", 472): (
        (335, 380, "prayer_02_secret", "2. For Prelates and their Congregations: Secret", False, False, ""),
        (580, 620, "prayer_02_postcommunion", "2. For Prelates and their Congregations: Post-Communion", False, False, ""),
        (935, 975, "prayer_03_collect", "3. For the Congregation and Family: Collect", False, False, ""),
        (1185, 1225, "prayer_03_secret", "3. For the Congregation and Family: Secret", False, False, ""),
        (1380, 1425, "prayer_03_postcommunion", "3. For the Congregation and Family: Post-Communion", False, False, ""),
        (1690, 1730, "prayer_04_collect", "4. For the Preservation of Concord: Collect", False, False, ""),
        (1895, 1935, "prayer_04_secret", "4. For the Preservation of Concord: Secret", False, False, ""),
        (2100, 2145, "prayer_04_postcommunion", "4. For the Preservation of Concord: Post-Communion", False, False, ""),
    ),
    ("votive.occasional_prayers", 473): (
        (255, 300, "prayer_05_collect", "5. In Time of Famine: Collect", False, False, ""),
        (500, 540, "prayer_05_secret", "5. In Time of Famine: Secret", False, False, ""),
        (795, 835, "prayer_05_postcommunion", "5. In Time of Famine: Post-Communion", False, False, ""),
        (1035, 1075, "prayer_06_collect", "6. For Rain: Collect", False, False, ""),
        (1235, 1275, "prayer_06_secret", "6. For Rain: Secret", False, False, ""),
        (1380, 1430, "prayer_06_postcommunion", "6. For Rain: Post-Communion", False, False, ""),
        (1620, 1665, "prayer_07_collect", "7. For Fine Weather: Collect", False, False, ""),
        (1820, 1860, "prayer_07_secret", "7. For Fine Weather: Secret", False, False, ""),
        (2110, 2150, "prayer_07_postcommunion", "7. For Fine Weather: Post-Communion", False, False, ""),
    ),
    ("votive.occasional_prayers", 474): (
        (235, 280, "prayer_08_collect", "8. Against Storms: Collect", False, False, ""),
        (385, 430, "prayer_08_secret", "8. Against Storms: Secret", False, False, ""),
        (580, 620, "prayer_08_postcommunion", "8. Against Storms: Post-Communion", False, False, ""),
        (885, 925, "prayer_09_collect", "9. Against Cattle Disease: Collect", False, False, ""),
        (1130, 1175, "prayer_09_secret", "9. Against Cattle Disease: Secret", False, False, ""),
        (1280, 1325, "prayer_09_postcommunion", "9. Against Cattle Disease: Post-Communion", False, False, ""),
        (1545, 1585, "prayer_10_collect", "10. For the Health and Safety of the Living: Collect", False, False, ""),
        (1735, 1775, "prayer_10_secret", "10. For the Health and Safety of the Living: Secret", False, False, ""),
        (2025, 2070, "prayer_10_postcommunion", "10. For the Health and Safety of the Living: Post-Communion", False, False, ""),
    ),
    ("votive.requiem", 664): (
        (715, 755, "introit", "Introit", True, False, ""),
        (1370, 1410, "collect_1", "1. Collect (On All Souls' Day)", False, False, ""),
        (1510, 1550, "collect_2_pope", "2. Collect (Decease, Burial, or Anniversary of a Pope)", False, False, ""),
        (1970, 2010, "collect_2_clergy", "2 B. Collect (Decease or Burial of a Bishop or Priest)", False, False, ""),
    ),
    ("votive.requiem", 665): (
        (285, 325, "collect_3", "3. Collect (Day of Decease or Burial, Lay Person)", False, False, ""),
        (840, 880, "collect_4", "4. Collect (3rd, 7th, and 30th Day)", False, False, ""),
        (1210, 1250, "collect_5", "5. Collect (On Anniversaries)", False, False, ""),
        (1610, 1650, "collect_6a", "6 A. Collect (For Deceased Bishops and Priests)", False, False, ""),
        (1925, 1965, "collect_6b", "6 B. Collect (For Deceased Brethren, Relatives, and Benefactors)", False, False, ""),
    ),
    ("votive.requiem", 666): (
        (235, 275, "collect_6c", "6 C. Collect (For All the Faithful Departed)", False, False, ""),
        (615, 655, "collect_7", "7. Collect (For a Man Deceased)", False, False, ""),
        (955, 995, "collect_8", "8. Collect (For a Woman Deceased)", False, False, ""),
        (1200, 1245, "collect_9", "9. Collect (For Those who Rest in the Churchyard)", False, False, ""),
        (1730, 1765, "epistle_1", "1. Epistle (All Souls' Day; Pope, Bishop)", False, True, "Epistle, 1 Cor. 15:51-57"),
    ),
    ("votive.requiem", 667): (
        (335, 375, "epistle_2", "2. Epistle (Day of Decease or Burial)", False, True, "Epistle, 1 Thess. 4:12-17"),
        (1105, 1145, "lesson_3", "3. Lesson (On Anniversaries)", False, True, "Lesson, 2 Mach. 12:43-46"),
        (1695, 1735, "lesson_4", "4. Lesson (Common Masses of the Dead)", False, True, "Lesson, Apoc. 14:13"),
        (1965, 2005, "gradual", "Gradual", True, False, ""),
    ),
    ("votive.requiem", 668): (
        (200, 240, "tract", "Tract", True, False, ""),
    ),
    ("votive.requiem", 669): (
        (1485, 1525, "gospel_1", "1. Gospel (On All Souls' Day, or for a Pope or Bishop)", False, True, "Gospel, John 5:25-29"),
        (2115, 2155, "gospel_2", "2. Gospel (On the Day of Decease or Burial)", False, True, "Gospel, John 11:21-27"),
    ),
    ("votive.requiem", 670): (
        (700, 735, "gospel_3", "3. Gospel (On Anniversaries)", False, True, "Gospel, John 6:37-40"),
        (1275, 1315, "gospel_4", "4. Gospel (In Common Masses of the Dead)", False, True, "Gospel, John 6:51-55"),
        (1845, 1885, "offertory", "Offertory", True, False, ""),
    ),
    ("votive.requiem", 671): (
        (970, 1005, "secret_1", "1. Secret (On All Souls' Day)", False, False, ""),
        (1110, 1150, "secret_2", "2. Secret (Pope, Bishop, or Priest)", False, False, ""),
        (1545, 1585, "secret_3", "3. Secret (Day of Decease or Burial, Lay Person)", False, False, ""),
        (1890, 1930, "secret_4", "4. Secret (3rd, 7th, and 30th Day)", False, False, ""),
        (2185, 2225, "secret_5", "5. Secret (On Anniversaries)", False, False, ""),
    ),
    ("votive.requiem", 672): (
        (535, 575, "secret_6a", "6 A. Secret (For Deceased Bishops and Priests)", False, False, ""),
        (885, 925, "secret_6b", "6 B. Secret (For Deceased Brethren, Relatives, and Benefactors)", False, False, ""),
        (1225, 1265, "secret_6c", "6 C. Secret (For All the Faithful Departed)", False, False, ""),
        (1525, 1565, "secret_7", "7. Secret (For a Man Deceased)", False, False, ""),
        (1780, 1820, "secret_8", "8. Secret (For a Woman Deceased)", False, False, ""),
        (2125, 2165, "secret_9", "9. Secret (For Those who Rest in the Churchyard)", False, False, ""),
    ),
    ("votive.requiem", 673): (
        (435, 475, "communion", "Communion", True, False, ""),
        (925, 965, "postcommunion_1", "1. Post-Communion (On All Souls' Day)", False, False, ""),
        (1080, 1120, "postcommunion_2", "2. Post-Communion (Pope, Bishop, or Priest)", False, False, ""),
        (1505, 1545, "postcommunion_3", "3. Post-Communion (Day of Decease or Burial, Lay Person)", False, False, ""),
        (1805, 1845, "postcommunion_4", "4. Post-Communion (3rd, 7th, and 30th Day)", False, False, ""),
        (2055, 2095, "postcommunion_5", "5. Post-Communion (On Anniversaries)", False, False, ""),
    ),
    ("votive.requiem", 674): (
        (340, 380, "postcommunion_6a", "6 A. Post-Communion (For Deceased Bishops and Priests)", False, False, ""),
        (680, 720, "postcommunion_6b", "6 B. Post-Communion (For Deceased Brethren, Relatives, and Benefactors)", False, False, ""),
        (1035, 1075, "postcommunion_6c", "6 C. Post-Communion (For All the Faithful Departed)", False, False, ""),
        (1330, 1370, "postcommunion_7", "7. Post-Communion (For a Man Deceased)", False, False, ""),
        (1635, 1675, "postcommunion_8", "8. Post-Communion (For a Woman Deceased)", False, False, ""),
        (1895, 1935, "postcommunion_9", "9. Post-Communion (For Those who Rest in the Churchyard)", False, False, ""),
        (2215, 2270, "dismissal_rubric", "Dismissal Rubric (Requiescant in pace)", False, False, ""),
    ),
    ("votive.absolution_for_the_dead", 675): (
        (785, 825, "prayer_non_intres", "Prayer before the Responsory (Non intres)", False, False, ""),
        (1275, 1315, "responsory_libera_me", "Responsory: Libera me, Domine", True, False, ""),
    ),
    ("votive.absolution_for_the_dead", 676): (
        (1135, 1175, "concluding_prayers", "Concluding Versicles and Prayer", False, False, ""),
        (1740, 1780, "anthem_in_paradisum", "Burial Anthem: In Paradisum", True, False, ""),
    ),
    ("votive.all_souls_day", 677): (
        (1610, 1645, "second_collect", "Second Mass: Collect", False, False, ""),
        (1835, 1875, "second_readings", "Second Mass: Epistle and Gospel", False, False, ""),
        (1900, 1940, "second_secret", "Second Mass: Secret", False, False, ""),
    ),
    ("votive.all_souls_day", 678): (
        (190, 230, "second_postcommunion", "Second Mass: Post-Communion", False, False, ""),
        (520, 560, "third_collect", "Third Mass: Collect", False, False, ""),
        (830, 870, "third_readings", "Third Mass: Epistle and Gospel", False, False, ""),
        (885, 925, "third_secret", "Third Mass: Secret", False, False, ""),
        (1190, 1230, "third_postcommunion", "Third Mass: Post-Communion", False, False, ""),
    ),
}


# Exact y-bands for pre-part rubrics and occasion/banner headers
# so they attach cleanly onto the following part's `rubrics` without bleeding into the previous prayer.
_PRE_RUBRIC_BANDS: Dict[Tuple[str, int], Tuple[Tuple[int, int], ...]] = {
    ("commune.bvm_advent", 367): ((220, 380),),
    ("commune.bvm_christmas_to_candlemas", 369): ((1035, 1090),),
    ("commune.bvm_candlemas_to_easter", 370): ((1360, 1405),),
    ("commune.bvm_pentecost_to_advent", 372): ((220, 330), (685, 710)),
    ("commune.bvm_pentecost_to_advent", 373): ((1565, 1595),),
    ("commune.bvm_pentecost_to_advent", 374): ((600, 625),),
    ("commune.vigil_of_apostle", 374): ((1300, 1330),),
    ("commune.apostles", 376): ((815, 880),),
    ("commune.apostles", 378): ((595, 655),),
    ("commune.one_martyr_bishop_1", 380): ((1370, 1450),),
    ("commune.one_martyr_bishop_2", 382): ((2210, 2260),),
    ("commune.many_martyrs_2", 393): ((2205, 2270),),
    ("commune.many_martyrs_supplements", 400): ((1175, 1222),),
    ("commune.doctors", 410): ((810, 865),),
    ("commune.confessor_not_bishop_2", 416): ((2155, 2190),),
    ("commune.virgin_martyr_1", 420): ((1950, 2015),),
    ("commune.holy_woman_not_martyr", 431): ((530, 560),),
    ("commune.many_confessors_not_bishops", 438): ((535, 565),),
    ("votive.holy_ghost", 444): ((895, 938),),
    ("votive.blessed_sacrament", 445): ((1680, 1720),),
    ("votive.peace", 451): ((1960, 2012),),
    ("votive.sick", 452): ((1515, 1660),),
    ("votive.sick", 453): ((670, 712),),
    ("votive.pilgrims_travellers", 455): ((185, 245),),
    ("votive.nuptial_mass", 468): ((610, 795),),
    ("votive.nuptial_mass", 469): ((650, 735),),
    ("votive.occasional_prayers", 471): ((1330, 1360), (2090, 2115)),
    ("votive.occasional_prayers", 472): ((870, 900), (1625, 1655)),
    ("votive.occasional_prayers", 473): ((190, 220), (980, 1005), (1560, 1585)),
    ("votive.occasional_prayers", 474): ((180, 205), (830, 855), (1485, 1510)),
    ("votive.requiem", 664): ((1240, 1330), (1420, 1480), (1800, 1940)),
    ("votive.requiem", 665): ((190, 255), (780, 815), (1150, 1185), (1515, 1585), (1865, 1900)),
    ("votive.requiem", 666): ((180, 210), (485, 590), (900, 930), (1150, 1185), (1545, 1700)),
    ("votive.requiem", 667): ((285, 315), (1055, 1085), (1640, 1675)),
    ("votive.requiem", 669): ((1390, 1455), (2065, 2095)),
    ("votive.requiem", 670): ((640, 675), (1225, 1255)),
    ("votive.requiem", 671): ((910, 950), (1020, 1080), (1455, 1520), (1840, 1875), (2135, 2165)),
    ("votive.requiem", 672): ((430, 510), (835, 865), (1175, 1205), (1475, 1505), (1730, 1760), (2075, 2105)),
    ("votive.requiem", 673): ((870, 900), (985, 1055), (1420, 1480), (1755, 1785), (2005, 2035)),
    ("votive.requiem", 674): ((235, 310), (630, 660), (980, 1010), (1280, 1310), (1580, 1610), (1840, 1870)),
    ("votive.absolution_for_the_dead", 676): ((1660, 1735),),
    ("votive.all_souls_day", 677): ((1505, 1575),),
    ("votive.all_souls_day", 678): ((420, 485),),
}


# Exact 19 stanza starting `(leaf, y0_min)` coordinates for Dies Irae (`L668..L669`).
_DIES_IRAE_STANZA_STARTS: Tuple[Tuple[int, int], ...] = (
    (668, 635),
    (668, 765),
    (668, 905),
    (668, 1080),
    (668, 1215),
    (668, 1390),
    (668, 1530),
    (668, 1705),
    (668, 1845),
    (668, 1985),
    (668, 2120),
    (669, 200),
    (669, 370),
    (669, 505),
    (669, 640),
    (669, 770),
    (669, 905),
    (669, 1035),
    (669, 1210),
)


# Generic ordered part label detector (handles OCR drop-caps, numbered variants, & Latin/English headers).
_CV_PART_PATTERNS: Tuple[Tuple[str, str, re.Pattern[str], bool, bool], ...] = (
    ("introit", "Introit", re.compile(
        r"^(?:(?:\d+|t)\s*\.\s*)?(?:[IlJfbMArt]?)(?:ntroit(?:us)?|ntreit|ntr[eo][il]?[ti]?|i?nt[rp][o0]i[tf]|troit|ntroil)[.,:;\s]*",
        re.IGNORECASE,
    ), True, False),
    ("introit", "Introit", re.compile(
        r"^(?:Aitrotf|Mroit|IntrU|totroit|fotioit|hitroit)[.,:;\s]*",
        re.IGNORECASE,
    ), True, False),
    ("collect", "Collect", re.compile(
        r"^(?:\d+\s*\.\s*)?(?:[COG(][o0]?(?:ll(?:ect|e[ac]t)\b|llect\b)|Coll\b|CriUct|CoitKt|ColUct)[.,:;\s]*(?:Mart\.[^:]{0,20}\.)?\s*",
        re.IGNORECASE,
    ), False, False),
    ("epistle", "Epistle", re.compile(
        r"^(?:\d+\s*\.\s*)?(?:Another\s+)?(?:Epist(?:le|ola)?|Epi[sx]t\w*|Bpist\w*|Spist\w*|Kpist\w*|Kpitt\w*|gpist\w*|fput\w*|Eput\w*|gf?intilt|Bpvtu|Ep\.)[.,:;\s]*",
        re.IGNORECASE,
    ), False, True),
    ("lesson", "Lesson", re.compile(
        r"^(?:\d+\s*\.\s*)?(?:Another\s+)?(?:Less(?:on|ons)?|Lect(?:io)?|Le[tcs][cs]?[oiu][nu]?|I\*?tM[ou]\*?|Ltuon|Leston|Lfsson|Letton|UMO\*)[.,:;\s]*",
        re.IGNORECASE,
    ), False, True),
    ("tract", "Tract", re.compile(
        r"^(?:\d+\s*\.\s*)?(?:Tract(?:us)?|T[rn]act|TV[ao]ct|Tr\.)[.,:;\s]*",
        re.IGNORECASE,
    ), True, False),
    ("gradual", "Gradual", re.compile(
        r"^(?:\d+\s*\.\s*)?(?:Grad(?:ual(?:e)?)?|Qrad(?:ual)?|ffrdual|tfradual|ftratluol|Grtuljuii|tfroduo/?|G[rv]ad[uv]al|0ra(?:du|dn|Aval))[.,:;\s]*",
        re.IGNORECASE,
    ), True, False),
    ("gospel", "Gospel", re.compile(
        r"^(?:\d+\s*\.\s*)?(?:Another\s+)?(?:Gosp(?:el)?|Qosp(?:el)?|Ootj?[xd]?l?|Oosp(?:el)?|Go[sx]?p[aei]l?|Uorptl|Co«pxJ|fhtjxt|9orpel|fkupfl|Gosp\.)[.,:;\s]*",
        re.IGNORECASE,
    ), False, True),
    ("offertory", "Offertory", re.compile(
        r"^(?:\d+\s*\.\s*)?(?:Offert(?:ory|orium)?|0ff[eo]?rt?|Off[eo]?rt\.?|Q/<[a-z*]+|O/?ert|0/tn|0/ert|0/trt|Offerl)[.,:;\s]*",
        re.IGNORECASE,
    ), True, False),
    ("secret", "Secret", re.compile(
        r"^(?:\d+\s*\.\s*)?(?:Secret(?:a|s)?|Secr\.?|S«cr\*?|Ster[ce]t|Stcnt|Stortt|Mteret|Iteret|teartt|tucr\*t|Btertt|Btcrt[i.]?|Pteret|A«rrt|eV\»\*|\*cr«t|\*\*\"\*')[.,:;\s]*(?:Mart\.[^:]{0,20}\.)?\s*",
        re.IGNORECASE,
    ), False, False),
    ("postcommunion", "Post-Communion", re.compile(
        r"^(?:\d+\s*\.?\s*)?(?:Post[- ]?Comm(?:union)?|P\.?\s*C(?:om(?:m)?|Om(?:m)?|OH|rn|Otm|Oem|Ow\*|o[«m])\.?|f\.?\s*C(?:om|omm|orns|Oom|Gm|Htm)\.?|r\.?\s*C(?:um|om)\.?|9\.?\s*Com\.?|P\.\s*Otm\.?)[.,:;\s]*(?:Mart\.[^:]{0,20}\.)?\s*",
        re.IGNORECASE,
    ), False, False),
    ("communion", "Communion", re.compile(
        r"^(?:\d+\s*\.\s*)?(?:Comm(?:unio(?:n)?)?(?!(?:on|em|end|un\w*\s+to))|Oomm(?:union)?|Qmm|0mm|Cbmm|Cvmm|Ctoam|Cmnm|CMM|Oofitm|OTTUPI|Com\.(?=\s|$)|Own\*|CM\*|CKW\*»)(?:[.,:;\s]+|$)",
        re.IGNORECASE,
    ), True, False),
    ("preface", "Preface", re.compile(
        r"^(?:The\s+)?(?:Common\s+)?Pref(?:ace|\.)\b[.,:;\s]*",
        re.IGNORECASE,
    ), False, False),
)


_BOOK_HEADING_NOISE_RE = re.compile(
    r"^(?:(?:THE\s+)?COMMON\s+OF\s+SAINTS|\(?ft?om+\w*\s+of\s+Saints[.,\s]*(?:Common\s+of\s+)?(?:the\s+)?(?:Virgin\s+\w+[.,]?\s*)?|"
    r"ANOTHER\s+MASS\s+OF\s+THE\s+SAME\s+COMMON|"
    r"A\s+(?:SECOND|THIRD)\s+MASS\s+OF\s+THE\s+SAME\s+COMMON|VOTIVE\s+MASSES|MASSES\s+FOR\s+THE\s+DEAD|"
    r"OF\s+THE\s+BLESSED\s+VIRGIN\s+MARY|[IVX]+\.\s+FROM\s+[A-Z]+\s+TO\s+[A-Z]+|"
    r"FOR\s+WIDOWS\.?|MASS\s+(?:OF|FOR|IN|AGAINST|TO\s+ASK|TO\s+OBTAIN)\b[A-Z\s.,']*)$",
    re.IGNORECASE,
)

_CHANT_INLINE_RUBRIC_RE = re.compile(
    r"^(?:[*+•t\\(]\s*)?(?:(?:[A-Z0-9et]+\.\s*)?(?:On\s+(?:th[ec]|tkt)\s+(?:feast|Hetut)|From\s+(?:Septuag|S[ei][fp]t)|After\s+Septuag|"
    r"In\s+(?:Easter|B[ae]tter)[- ]?time|During\s+(?:Easter|B[ae]tter|Ci\*ter)\s*[- ]?tim[eu])|"
    r"The\s+following\s+(?:is|at|Verses?|R[eu]s?p|R\w*tory)|Instead\s+of\s+th[ec]|As\s+in\s+the\s+|"
    r"To\s+the\s+above\s+on\s+|And\s+on\s+St\.|For\s+th[ec]\s+(?:other\s+)?(?:[Vv]erse|7th|V\.|ver\.)|"
    r"If\s+this\s+Mass|Repeat\s+Requiem|Then\s+the\s+Verse|Continuing\s+the\s+|Then,\s+finishing|"
    r"Priest\s+puts|common\s+to\s+th[ec]|St\.?\s+(?:Andrew|James|Bartholomew|Thomas|Matthias|Peter\s+Chrys|John\s+Chrys|Bonaventura)|"
    r"SS\.\s+Simon\s+and\s+Jude|Octave\s+of\s+SS?\.|T\w+\s+third\s+ver)",
    re.IGNORECASE,
)

_CHANT_LEADING_RUBRIC_RE = re.compile(
    r"^(?:[*+•t-]\s*)?(?:"
    r"(?:[A-Z0-9et]+\.\s*)?(?:During|In)\s+(?:Easter|B[ae]tter|Ci\*ter)\s*[- ]?tim[eu][^A-Za-z]*(?:,?\s*(?:the|to|tto|tke|Ik[:.]|JolUnctng|Gradual|instead\s+of\s+the\s+Gradual(?:\s*,?\s*is\s+said)?))*[.,:\s]*|"
    r"The\s+following\s+(?:Responsory|R[a-z]+tory)|"
    r"-?Hvt\s+knttl\.?\s*|"
    r"Then\s+the\s+Verse\s+[^.,:]+(?:,\s*&c\.)?|Continuing\s+the\s+[^.,:]+|Then,\s+finishing\s+the\s+[^.,:]+|"
    r"T\w+\s+third\s+ver[st]\w*\s*(?:runs\s+as\s+follows[:.]?)?|"
    r"St\.?\s+(?:Andrew|James|gt\.\s*Jamet|Bartholomew|Thomas|Matthias|Peter\s+Chrysolog\w*|Fti\w*\s+Mrytolog\w*|John\s+Chrys\w*|Bonaventura|Bmnvenhtra)\.?|"
    r"SS\.\s+Simon\s+and\s+Jude\.?|Sis\.\s+Simon\s+and\s+J\s*ude\.?|"
    r"Octave\s+of\s+SS?\.?\s+Peter\s+and\s+Paul\.?|"
    r"To\s+the\s+above\s+on\s+St\.?\s*|And\s+on\s+St\.?\s*Matthias['’]*\s*|"
    r"On\s+(?:th[ec]|tkt)\s+(?:feast|Hetut)\s+of\s+[^,;.:]+[.,:;]*|"
    r"(?:For|Par|Frr)\s+th[ec]\s+(?:other\s+)?(?:[Vv]erse|[Vv]\.|7th|Perte|ver\.|iMt\s+O!XM\*\s+Veru)(?:\s*,?\s*[^,:.;(]+)?(?:\s*\([^)]*\))?[.,:\s]*|"
    r"Instead\s+of\s+th[ec]\s+(?:Comm\.?|verse|V\.)(?:\s*,\s*[A-Za-z]+)?[.,:\s]*|"
    r"Iiiitead\s+of\s+th[ec]\s+(?:Coinn\*?|Ktm)[^,.:]*[.,:\s]*|"
    r"Inntad\s+of\s+th[ec]\s+KTM\s*"
    r")\s*",
    re.IGNORECASE,
)

_CHANT_TRAILING_RUBRIC_RE = re.compile(
    r"\s+((?:"
    r"Instead\s+of\s+th[ec]\b|"
    r"Iiiitead\s+of\s+th[ec]\b|"
    r"Inntad\s+of\s+th[ec]\b|"
    r"On\s+(?:th[ec]|tkt)\s+(?:feast|Hetut)\s+of\b|"
    r"From\s+(?:Septuag|S[ei][fp]t|Spt|Srpt|O[te]ptuag)[^.]*|"
    r"After\s+Septuag|"
    r"In\s+(?:Easter|B[ae]tter)[- ]?time|"
    r"During\s+(?:Easter|Ci\*ter)[- ]?time|"
    r"-?Hvt\s+knttl\.|"
    r"(?:&c\.|4c\.),\s*tuaoori.*|"
    r"To\s+the\s+above\s+on\s+|"
    r"The\s+following\b|"
    r"(?:For|Par|Frr)\s+th[ec]\s+(?:other\s+)?(?:V\.|7\.|Ver|Perte|ver\.)|"
    r"If\s+this\s+Mass|"
    r"Repeat\s+Requiem|"
    r"lie-prat\s+Beqoiem|"
    r"Then\s+the\s+Verse\b"
    r").*)$",
    re.IGNORECASE,
)

_RUBRIC_ENG_CONT_RE = re.compile(
    r"^(?:follows|repeated|added|day\b|only|said|omitted|Easter|Septuagesima|p\.\s*\d|page\s+\d|Tract|Comm\.|and\s+(?:then|on)|it\s+is\s+(?:then\s+)?said|thurible|"
    r"the\s+Tract|is\s+said|as\s+in\b|Gradual|which\s+may\s+be|be\s+omitted|Lord's\s+Prayer|out\s+of\s+Easter|"
    r"Bartholomew|Thomas|Matthias|James|Andrew|Simon|Jude|Barnabas|Luke|Paul|Mark|Expectation)",
    re.IGNORECASE,
)

_SUBSTANTIVE_INTRO_MASSES: Set[str] = {
    "commune.many_virgin_martyrs",
    "commune.dedication_of_church_day",
    "votive.general_rubrics",
    "votive.passion",
    "votive.bishop_anniversary",
    "votive.election_of_pope",
    "votive.sacred_heart",
    "votive.order_of_marriage",
    "votive.occasional_prayers",
    "votive.requiem",
    "votive.absolution_for_the_dead",
    "votive.all_souls_day",
}

def _split_chant_row_inline_rubrics(row_lat: str) -> Tuple[List[str], str]:
    """Extract leading or trailing inline English rubric phrases out of left-column Latin chant lines."""
    rubs: List[str] = []
    lat = row_lat.strip()
    if not lat:
        return rubs, ""
    while True:
        m_lead = _CHANT_LEADING_RUBRIC_RE.match(lat)
        if not m_lead:
            break
        frag = m_lead.group(0).strip()
        if not frag:
            break
        rubs.append(frag)
        lat = lat[m_lead.end() :].strip()
    m_trail = _CHANT_TRAILING_RUBRIC_RE.search(lat)
    if m_trail:
        frag = m_trail.group(1).strip()
        if frag:
            rubs.append(frag)
        lat = lat[: m_trail.start()].strip()
    return rubs, lat

_READING_MARGIN_CUE_RE = re.compile(
    r"\b(?:Gosp|Epist|Less|Matt|Mark|Luke|John|Acts|Rom|Cor|Gal|Eph|Phil|Col|Thess|Tim|Tit|Heb|Jam|Pet|Apoc|Wisd|Eccl|Prov|Isa|Jer|Ezek|Gen|Exod|Zach|Mach|Esth|Joel|Bar|Cant|Kings)\b",
    re.IGNORECASE,
)

_SEASONAL_TRACT_RUBRIC_RE = re.compile(
    r"^(?:\*?\s*\d+\.?\s*)?(?:After|From)\s+Septuag\w*\s+to\s+(?:Easter|Holy\s+Week)\b",
    re.IGNORECASE,
)

_EASTER_ALLELUIA_RUBRIC_RE = re.compile(
    r"^(?:\d+\.?\s*)?(?:In|During)\s+Easter[- ]?time\b",
    re.IGNORECASE,
)

_OCCASIONAL_CATEGORY_RE = re.compile(
    r"^(\d{1,2})\.\s+(?:For\s+all\s+Degrees|For\s+Prelates|For\s+the\s+(?:Congregation|Preservation|frrttrvation|Health)|In\s+Time\s+of\s+Famine|For\s+Rain|For\s+Fine\s+Weather|Against\s+(?:Storms|Cattle))",
    re.IGNORECASE,
)


def _unique_slug(base: str, used: Set[str]) -> str:
    if base not in used:
        used.add(base)
        return base
    idx = 2
    while f"{base}_{idx}" in used:
        idx += 1
    cand = f"{base}_{idx}"
    used.add(cand)
    return cand


_SINGLE_COL_ENGLISH_LEAVES: Set[int] = {448, 456, 457, 458, 459, 460, 461, 462, 463, 464, 465, 471, 472, 473, 474}

_LATIN_STRONG_TOK_RE = re.compile(
    r"\b(?:et|ad|ex|cum|non|est|sunt|qui|quae|quem|quod|quoniam|quia|autem|enim|propter|"
    r"Domini|Domino|Dominus|Dominum|Deo|Deus|Deum|ejus|tui|tua|tuam|tuis|tuum|tuo|mea|meam|meum|meus|suis|sua|suam|eorum|nobis|vobis|"
    r"nostra|nostrum|sancti|sanctorum|sanctus|sanctam|sancto|terra|terram|coeli|coelis|coelo|coelum|saecula|saeculum|saeculi|"
    r"alleluia|ps|regem|gloria|gloriam|virtute|salutare|justus|justitia|justitiam|misericordia|misericordiam|animam|anima|nomen|nomine)\b",
    re.IGNORECASE,
)
_ENGLISH_STRONG_TOK_RE = re.compile(
    r"\b(?:the|and|that|which|with|from|unto|them|their|they|this|these|those|shall|will|for|not|but|all|his|her|him|our|your|who|whom|whose|said|page|instead|after|during|from)\b",
    re.IGNORECASE,
)


def _split_full_chant_row_bilingual(
    page_lines: Sequence[missal_hocr.HocrLine],
    page_gutter: float,
    y0: int,
    strip_label: bool = False,
) -> Optional[Tuple[str, str]]:
    """
    When `extract_temporal_rows` merges the top drop-cap lines of a two-column chant
    as `row.kind == "full"`, recover the left Latin and right English halves by splitting
    the matched `HocrLine` words cleanly at `page_gutter`.
    """
    cand_lines = [ln for ln in page_lines if abs(ln.y0 - y0) <= 14]
    if not cand_lines:
        return None
    words = sorted((w for ln in cand_lines for w in ln.words), key=lambda w: w.x0)
    if not words:
        return None
    left_ws = [w for w in words if w.mid_x < page_gutter]
    right_ws = [w for w in words if w.mid_x >= page_gutter]
    if not left_ws or not right_ws:
        return None
    left_txt = " ".join(w.text for w in left_ws).strip()
    right_txt = " ".join(w.text for w in right_ws).strip()
    if not left_txt or not right_txt:
        return None
    if strip_label:
        for _, _, pat, _, _ in _CV_PART_PATTERNS:
            left_txt = pat.sub("", left_txt, count=1).strip()
            right_txt = pat.sub("", right_txt, count=1).strip()
    gap = right_ws[0].x0 - left_ws[-1].x1
    full_txt = f"{left_txt} {right_txt}".strip()
    if gap < 32.0:
        if len(_LATIN_STRONG_TOK_RE.findall(full_txt)) == 0:
            return None
        if re.match(r"^(?:\*?\s*\d+\.?\s*)?(?:Gradual|Offertory|Communion|Tract|Collect|Secret|Post-Comm|The\s+following|common\s+to|Priest\s+puts|From\s+Septuag|After\s+Septuag|During\s+Easter|In\s+Easter|On\s+the|To\s+the|And\s+on)\b", full_txt, re.IGNORECASE):
            return None
    if re.match(
        r"^(?:\*?\s*\d+\.?\s*)?(?:The\s+|From\s+|After\s+|During\s+|In\s+Easter|On\s+the\s+|Instead\s+|When\s+|If\s+|For\s+the\s+V|"
        r"(?:Gradual|Offertory|Communion)\s+(?:for|common\s+to)\b|common\s+to\b|Priest\s+puts\b)",
        full_txt,
        re.IGNORECASE,
    ):
        return None
    eng_hits = len(_ENGLISH_STRONG_TOK_RE.findall(left_txt))
    lat_hits = len(_LATIN_STRONG_TOK_RE.findall(left_txt))
    if eng_hits >= 2 and lat_hits == 0:
        return None
    if eng_hits > lat_hits + 1:
        return None
    if re.search(r"\bpage\s+\d+", f"{left_txt} {right_txt}", re.IGNORECASE):
        return None
    return (left_txt, right_txt)


def _detect_generic_part(
    row: missal_hocr.TemporalRow,
    current: Optional[_WorkingPart],
) -> Optional[Tuple[str, str, str, bool, bool]]:
    """Detect labeled liturgical part transition on row.right_text or row.full_text or row.left_text."""
    # Check primary English/full text first, then Latin cue for Introit/Gradual/Offert/Comm
    eng = (row.right_text or row.full_text or "").strip()
    lat = (row.left_text or "").strip()

    for txt_candidate in (eng, lat):
        cleaned = re.sub(r'^[\\/"\'«»•,*{}\s]+', "", txt_candidate)
        if not cleaned:
            continue
        for pkey, ptitle, pat, is_ch, is_rd in _CV_PART_PATTERNS:
            m = pat.match(cleaned)
            if not m:
                continue
            rem = cleaned[m.end() :].strip()
            # Avoid misclassifying cross-reference sentences mid-rubric like "Epistle and Gospel vary..."
            if re.match(r"^(?:varies|which|said\b|are\s+said|only\b|for\s+(?:the\s+)?following\b|and\s+Gospel|Verse)", rem, re.IGNORECASE):
                continue
            if pkey == "communion" and cleaned[:m.end()].strip().lower().startswith("communion"):
                if re.match(r"^(?:are\b|is\b|of\s+the|verses?\b)", rem, re.IGNORECASE):
                    continue
            if pkey == "collect" and (
                re.match(r"^(?:No\.\s*\d+|is\s+(?:not|said)|are\s+(?:said|omitted)|In\s+solemn|and\s+)", rem, re.IGNORECASE)
                or cleaned.lower().startswith("collaudatio")
            ):
                continue
            if pkey == "gradual" and (
                re.match(r"^(?:No\.?\s*\d+|is\s+(?:said|proper|omitted)|are\s+(?:said|omitted)|from\s+\*)", rem, re.IGNORECASE)
                or re.search(r"\bpage\s+\d+", rem, re.IGNORECASE)
            ):
                continue
            num_m = re.match(r"^(\d+)\s*\.", cleaned)
            if num_m:
                n = int(num_m.group(1))
                return f"{pkey}_{n}", f"{n}. {ptitle}", rem, is_ch, is_rd
            return pkey, ptitle, rem, is_ch, is_rd

    # Explicit "2. Another." prayer alternative right after collect / secret / postcommunion
    if current and re.match(r"^(?:[12I]\.\s*)?Another\.?(?:[.,:\s]|$)", re.sub(r'^[\\/"\'«»•,*{}\s]+', "", eng or lat)):
        base = re.sub(r"_\d+[a-c]?$", "", current.part_key)
        if base in {"collect", "secret", "postcommunion"} or base.endswith(("_collect", "_secret", "_postcommunion", "_1")):
            root = re.sub(r"_(?:1|2|bishop_\d+)$", "", current.part_key)
            cleaned = re.sub(r"^(?:[12I]\.\s*)?Another[.,:\s]*", "", re.sub(r'^[\\/"\'«»•,*{}\s]+', "", eng or lat)).strip()
            return f"{root}_2", f"2. {current.title.lstrip('0123456789. ')}", cleaned, False, False

    return None


def _extract_dies_irae_nodes(
    *,
    raw_pages: Sequence[str],
    mass_id: str,
    citation_parser: Any,
    valid_dr_nodes: Set[str],
    build_node_fn: Callable[..., Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """
    Extract all 19 aligned bilingual poetic stanzas of the Requiem Sequence *Dies irae*
    across `L668..L669` using combined-column TemporalRow streaming so left/right stanzas
    never drift or merge across scan gaps.
    """
    grouped_lat: List[List[str]] = [[] for _ in _DIES_IRAE_STANZA_STARTS]
    grouped_eng: List[List[str]] = [[] for _ in _DIES_IRAE_STANZA_STARTS]
    lead_rubrics: List[str] = []

    stanza_idx = -1
    for sl in DIES_IRAE_POETRY_WINDOW.slices:
        if sl.leaf >= len(raw_pages):
            continue
        rows = missal_hocr.extract_temporal_rows(raw_pages[sl.leaf])
        for row in rows:
            if row.y0 < sl.y_min or (sl.y_max is not None and row.y0 >= sl.y_max):
                continue
            lat = (row.left_text or "").strip()
            eng = (row.right_text or row.full_text or "").strip()
            plain = f"{lat} {eng}".strip()
            if not plain or re.match(r"^(?:Sequence\b|Amen\b)", plain, re.IGNORECASE):
                continue
            # Advance to the next stanza whenever `(sl.leaf, row.y0)` crosses its boundary
            while (
                stanza_idx + 1 < len(_DIES_IRAE_STANZA_STARTS)
                and sl.leaf == _DIES_IRAE_STANZA_STARTS[stanza_idx + 1][0]
                and row.y0 >= _DIES_IRAE_STANZA_STARTS[stanza_idx + 1][1]
            ):
                stanza_idx += 1
            if stanza_idx < 0:
                lead_rubrics.append(plain)
                continue
            if row.kind == "2col":
                if lat:
                    grouped_lat[stanza_idx].append(lat)
                if eng:
                    grouped_eng[stanza_idx].append(eng)
            elif row.kind == "left":
                if lat:
                    grouped_lat[stanza_idx].append(lat)
            elif row.kind == "right":
                if eng:
                    grouped_eng[stanza_idx].append(eng)
            else:
                if eng:
                    grouped_eng[stanza_idx].append(eng)

    out: List[Dict[str, Any]] = []
    for idx, (l_lines, e_lines) in enumerate(zip(grouped_lat, grouped_eng), start=1):
        local_id = f"{mass_id}.sequence_{idx:02d}"
        lat_lines_clean = [
            missal_commune_votive_repairs.apply_commune_votive_repairs(
                local_id,
                missal_repairs.repair_text_tokens(missal_hocr.clean_missal_text(ln), is_latin=True),
                is_latin=True,
            )
            for ln in l_lines
        ]
        eng_lines_clean = [
            missal_commune_votive_repairs.apply_commune_votive_repairs(
                local_id,
                missal_repairs.repair_text_tokens(missal_hocr.clean_missal_text(ln), is_latin=False),
                is_latin=False,
            )
            for ln in e_lines
        ]
        lat_clean = missal_commune_votive_repairs.apply_commune_votive_repairs(
            local_id,
            "\n".join(ln for ln in lat_lines_clean if ln),
            is_latin=True,
        )
        eng_clean = missal_commune_votive_repairs.apply_commune_votive_repairs(
            local_id,
            "\n".join(ln for ln in eng_lines_clean if ln),
            is_latin=False,
        )
        rubs = lead_rubrics if idx == 1 and lead_rubrics else None
        node = build_node_fn(
            local_id=local_id,
            mass_id=mass_id,
            title=f"Sequence: Dies irae, dies illa (Stanza {idx})",
            text=eng_clean,
            latin_text=lat_clean,
            latin_incipit="Dies irae, dies illa" if idx == 1 else None,
            rubrics=rubs,
            poetry=True,
            stanza_start=True,
            citation_parser=citation_parser,
            valid_dr_nodes=valid_dr_nodes,
            citation_sources=(),
        )
        out.append(node)
    return out


def _build_cv_node(
    *,
    spec: missal_commune_votive_spec.CommuneVotiveMassSpec,
    part_slug: str,
    title: str,
    eng_lines: Sequence[str],
    lat_lines: Sequence[str],
    rubric_lines: Sequence[str],
    margin_cues: Sequence[str],
    is_chant: bool,
    is_reading: bool,
    force_latin_incipit: bool,
    has_curated_cue: bool,
    citation_parser: Any,
    valid_dr_nodes: Set[str],
    build_node_fn: Callable[..., Dict[str, Any]],
) -> Optional[Dict[str, Any]]:
    local_id = f"{spec.mass_id}.{part_slug}"
    lat_joined = missal_hocr.dehyphenate_lines(lat_lines) if lat_lines else ""
    if lat_joined:
        lat_joined = missal_hocr.apply_missal_ocr_fixes(lat_joined, is_latin=True)
        lat_joined = missal_repairs.repair_text_tokens(lat_joined, is_latin=True)
        lat_joined = missal_commune_votive_repairs.apply_commune_votive_repairs(
            local_id, lat_joined, is_latin=True
        )

    eng_joined = missal_hocr.dehyphenate_lines(eng_lines) if eng_lines else ""
    if eng_joined:
        eng_joined = missal_hocr.apply_missal_ocr_fixes(eng_joined, is_latin=False)
        eng_joined = missal_repairs.repair_text_tokens(eng_joined, is_latin=False)
        eng_joined = missal_commune_votive_repairs.apply_commune_votive_repairs(
            local_id, eng_joined, is_latin=False
        )

    cleaned_rubrics = [
        missal_commune_votive_repairs.apply_commune_votive_repairs(
            local_id,
            missal_repairs.repair_text_tokens(missal_hocr.clean_missal_text(rb), is_latin=False),
            is_latin=False,
        )
        for rb in rubric_lines
        if rb and rb.strip()
    ]
    cleaned_rubrics = [rb for rb in cleaned_rubrics if rb]

    if not eng_joined and cleaned_rubrics:
        eng_joined = " ".join(cleaned_rubrics)
        cleaned_rubrics = []
    if not eng_joined and margin_cues:
        eng_joined = " ".join(margin_cues)
    if not eng_joined and lat_joined:
        eng_joined = title
    if not eng_joined:
        return None

    cue_sources = [
        (c if has_curated_cue else missal_tempora_repairs.normalize_scripture_cue_for_parser(c))
        for c in margin_cues
        if c
    ]
    opening_norm = missal_tempora_repairs.normalize_scripture_cue_for_parser(
        re.sub(r"^\d+[A-Ca-c]?\.\s*", "", eng_joined[:220])
    )
    if has_curated_cue:
        cit_sources = list(cue_sources)
    else:
        is_plain_prayer = (
            not is_reading
            and not is_chant
            and not part_slug.startswith(("epistle", "lesson", "gospel", "intro", "rubrics", "preface"))
        )
        if is_plain_prayer and not re.search(r"\b\d+\s*[:.,]\s*\d+\b", opening_norm):
            cit_sources = list(cue_sources)
        else:
            cit_sources = list(cue_sources) + [opening_norm]
            if cue_sources:
                comb = missal_tempora_repairs.combine_book_cue_with_opening(" ".join(cue_sources), eng_joined[:220])
                if comb:
                    cit_sources.append(comb)
            comb_in = missal_tempora_repairs.combine_book_cue_with_opening(opening_norm, eng_joined[:220])
            if comb_in:
                cit_sources.append(comb_in)

    notes = [
        missal_commune_votive_repairs.apply_commune_votive_repairs(
            local_id,
            missal_repairs.repair_text_tokens(
                missal_tempora_repairs.normalize_scripture_cue_for_parser(c), is_latin=False
            ),
            is_latin=False,
        ).lstrip("*.,:; ")
        for c in margin_cues
        if c
    ]
    notes = [n for n in notes if n]

    incipit: Optional[str] = None
    if (is_chant or force_latin_incipit) and lat_joined:
        lat_score = len(_LATIN_STRONG_TOK_RE.findall(lat_joined))
        eng_score = len(_ENGLISH_STRONG_TOK_RE.findall(lat_joined))
        if lat_score > 0 or eng_score <= 1:
            incipit = missal_tempora_parser.extract_latin_incipit(lat_joined)
            if incipit and len(_ENGLISH_STRONG_TOK_RE.findall(incipit)) >= 2 and lat_score == 0:
                incipit = None

    node = build_node_fn(
        local_id=local_id,
        mass_id=spec.mass_id,
        title=title,
        text=eng_joined,
        latin_text=lat_joined or None,
        latin_incipit=incipit or None,
        rubrics=cleaned_rubrics or None,
        notes=notes or None,
        citation_parser=citation_parser,
        valid_dr_nodes=valid_dr_nodes,
        citation_sources=cit_sources,
    )

    existing_cits = list(node.get("citations", []))
    has_resolved_dr = any(
        str(c.get("target", "")).startswith("douay-rheims:")
        for c in existing_cits
    )
    if is_reading and not (has_curated_cue and has_resolved_dr):
        aligned = missal_tempora_parser._align_reading_citations_with_douay_rheims(
            part_key=part_slug,
            eng_text=node["text"],
            cues=[*margin_cues, *cue_sources],
            existing_cits=existing_cits,
            valid_dr_nodes=valid_dr_nodes,
        )
        if aligned:
            node["citations"] = aligned
            existing_cits = aligned
    if is_reading and existing_cits:
        dr_labels = [
            str(c["label"])
            for c in existing_cits
            if str(c.get("target", "")).startswith("douay-rheims:") and c.get("label")
        ]
        if dr_labels:
            node["notes"] = [f"{title}: {'; '.join(dr_labels)}"]

    # Prune garbled margin cues on non-reading nodes or if uncleaned punctuation remains
    if not is_reading:
        node.pop("notes", None)
    elif node.get("notes"):
        clean_notes = [
            n for n in node["notes"]
            if not re.search(r"[*<>\\|^~•»«_]", n)
        ]
        if clean_notes:
            node["notes"] = clean_notes
        else:
            node.pop("notes", None)

    return node


def parse_commune_votive_mass(
    *,
    spec: missal_commune_votive_spec.CommuneVotiveMassSpec,
    raw_pages: Sequence[str],
    citation_parser: Any,
    valid_dr_nodes: Set[str],
    build_node_fn: Callable[..., Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Parse one Common, Votive, Marriage, Occasional Prayers, or Requiem entry into ordered nodes."""
    parts_out: List[Dict[str, Any]] = []
    used_slugs: Set[str] = set()
    current: Optional[_WorkingPart] = None
    intro_rubrics: List[str] = []
    pending_rubrics: List[str] = []
    occasion_ctx: Optional[Tuple[int, str]] = None
    emitted_dies_irae = False

    deferred_expectation_introit_ps: List[str] = []

    def _flush_intro() -> None:
        nonlocal intro_rubrics
        if not intro_rubrics or current is not None or parts_out:
            return
        joined = missal_hocr.dehyphenate_lines(intro_rubrics)
        cleaned = missal_commune_votive_repairs.apply_commune_votive_repairs(
            f"{spec.mass_id}.intro",
            missal_repairs.repair_text_tokens(joined, is_latin=False),
            is_latin=False,
        )
        if spec.mass_id not in _SUBSTANTIVE_INTRO_MASSES:
            if re.search(r"within\s+br|Allel|brac|braek|brnri|iuckttt|broa|r\s+brackets", cleaned, re.IGNORECASE):
                if re.search(r"during\s+(?:Easter|Satter)|in\s+brackets", cleaned, re.IGNORECASE):
                    pending_rubrics.append("The Alleluias in brackets are only said during Easter-time.")
                elif re.search(r"Easter[- ]?time\s+only", cleaned, re.IGNORECASE):
                    pending_rubrics.append("The Alleluias within brackets are said in Easter-time only.")
                else:
                    pending_rubrics.append("The Alleluias within brackets are only said in Easter-time.")
            elif re.search(r"locally\s+author", cleaned, re.IGNORECASE):
                pending_rubrics.append("Where locally authorized.")
            intro_rubrics = []
            return
        if spec.mass_id == "votive.occasional_prayers" and len(cleaned) <= 35:
            intro_rubrics = []
            return
        if cleaned and not (len(cleaned) <= 75 and _BOOK_HEADING_NOISE_RE.match(cleaned.strip(" ."))):
            used_slugs.add("intro")
            node = build_node_fn(
                local_id=f"{spec.mass_id}.intro",
                mass_id=spec.mass_id,
                title=f"{spec.title}: Rubrics",
                text=cleaned,
                citation_parser=citation_parser,
                valid_dr_nodes=valid_dr_nodes,
                citation_sources=[cleaned],
            )
            parts_out.append(node)
        intro_rubrics = []

    def _flush_current() -> None:
        nonlocal current
        if current is None:
            return
        slug = _unique_slug(current.part_key, used_slugs)
        node = _build_cv_node(
            spec=spec,
            part_slug=slug,
            title=current.title,
            eng_lines=current.eng_lines,
            lat_lines=current.lat_lines,
            rubric_lines=current.rubric_lines,
            margin_cues=current.margin_cues,
            is_chant=current.is_chant,
            is_reading=current.is_reading,
            force_latin_incipit=current.force_latin_incipit,
            has_curated_cue=current.has_curated_cue,
            citation_parser=citation_parser,
            valid_dr_nodes=valid_dr_nodes,
            build_node_fn=build_node_fn,
        )
        if node is not None:
            parts_out.append(node)
            # In Requiem Mass, insert explicit Preface rubric node right after Secret 9
            if spec.mass_id == "votive.requiem" and slug == "secret_9":
                pref_slug = _unique_slug("preface", used_slugs)
                pref_node = build_node_fn(
                    local_id=f"{spec.mass_id}.{pref_slug}",
                    mass_id=spec.mass_id,
                    title="Preface in Masses for the Dead",
                    text="Preface in Masses for the Dead (No. 13, leaf n662, Decree of Pope Benedict XV, April 9, 1919).",
                    latin_incipit="In quo nobis spes beatae resurrectionis",
                )
                pref_node["citations"] = [
                    {
                        "raw": "Preface No. 13",
                        "label": "Roman Missal, Preface No. 13 (Masses for the Dead)",
                        "scheme": "roman-missal",
                        "target": "roman-missal:ordo.prefaces.13_requiem",
                    }
                ]
                parts_out.append(pref_node)
        current = None

    for sl in spec.slices:
        if sl.leaf >= len(raw_pages):
            continue
        rows = missal_hocr.extract_temporal_rows(raw_pages[sl.leaf])
        pw, _ph, page_lines = missal_hocr.extract_page_lines(raw_pages[sl.leaf], strip_headers=True, merge_fragments=True)
        page_gutter = (
            missal_hocr.estimate_page_gutter(pw, _ph, page_lines, prefer_bilingual_lines=True)[0]
            if sl.leaf not in _SINGLE_COL_ENGLISH_LEAVES
            else pw * 0.5
        )
        anchors = _CURATED_PART_ANCHORS.get((spec.mass_id, sl.leaf), ())

        for row in rows:
            if row.y0 < sl.y_min or (sl.y_max is not None and row.y0 >= sl.y_max):
                continue
            is_single_col_row = (
                sl.leaf in _SINGLE_COL_ENGLISH_LEAVES
                or spec.mass_id == "votive.st_peter_and_paul"
                or (spec.mass_id == "votive.holy_cross" and (current is None or current.part_key != "tract"))
            )

            if spec.mass_id == "votive.requiem" and sl.leaf == 668 and 585 <= row.y0 < 635:
                _flush_intro()
                _flush_current()
                pending_rubrics.append("Sequence, which may be omitted in Common Masses.")
                continue

            # Check Dies Irae Sequence window inside Requiem Mass
            if (
                spec.mass_id == "votive.requiem"
                and (
                    (sl.leaf == 668 and row.y0 >= 635)
                    or (sl.leaf == 669 and row.y0 < 1330)
                )
            ):
                if not emitted_dies_irae:
                    _flush_intro()
                    _flush_current()
                    emitted_dies_irae = True
                    stanzas = _extract_dies_irae_nodes(
                        raw_pages=raw_pages,
                        mass_id=spec.mass_id,
                        citation_parser=citation_parser,
                        valid_dr_nodes=valid_dr_nodes,
                        build_node_fn=build_node_fn,
                    )
                    if stanzas and pending_rubrics:
                        stanzas[0]["rubrics"] = [*pending_rubrics, *(stanzas[0].get("rubrics") or [])]
                        pending_rubrics = []
                    for sn in stanzas:
                        sloc = sn["id"].split(":", 1)[-1]
                        used_slugs.add(sloc.split(".", 1)[-1])
                    parts_out.extend(stanzas)
                continue

            row_eng = (row.right_text or row.full_text or "").strip()
            row_lat = (row.left_text or "").strip()
            full_plain = (
                f"{row_lat} {row_eng}".strip()
                if row.kind == "2col"
                else (row.full_text or row_eng or row_lat).strip()
            )

            # Defer bottom-of-page Expectation Introit Ps. footnote on BVM Advent (`L367 y>=2080`)
            if spec.mass_id == "commune.bvm_advent" and sl.leaf == 367 and row.y0 >= 2080:
                if full_plain:
                    deferred_expectation_introit_ps.append(full_plain)
                continue

            # Route Requiem Introit trailing Repeat rubric (`L664 y=1085..1240`) to rubric_lines
            if spec.mass_id == "votive.requiem" and sl.leaf == 664 and 1085 <= row.y0 < 1240:
                if current is not None and current.part_key == "introit":
                    current.rubric_lines.append("Repeat Requiem aeternam, as far as the Ps.")
                    continue

            # Check pre-part rubric and category banner bands cleanly before any label matching
            pre_bands = _PRE_RUBRIC_BANDS.get((spec.mass_id, sl.leaf), ())
            if any(b_lo <= row.y0 < b_hi for b_lo, b_hi in pre_bands):
                _flush_intro()
                _flush_current()
                banner_cleaned = re.sub(
                    r"^\(?ft?om+\w*\s+of\s+Saints[.,\s]*(?:Common\s+of\s+)?(?:the\s+)?(?:Virgin\s+\w+[.,]?\s*)?",
                    "",
                    full_plain,
                    flags=re.IGNORECASE,
                ).strip()
                if banner_cleaned and not _BOOK_HEADING_NOISE_RE.match(banner_cleaned.strip(" .")):
                    pending_rubrics.append(banner_cleaned)
                continue

            # Check Orationes Diversae numbered category headers (`1. For all Degrees...` to `10. For the Health...`)
            if spec.mass_id == "votive.occasional_prayers" and row.kind in {"full", "heading"}:
                occ_m = _OCCASIONAL_CATEGORY_RE.match(row.full_text.strip())
                if occ_m:
                    _flush_intro()
                    _flush_current()
                    occasion_ctx = (int(occ_m.group(1)), row.full_text.strip().rstrip("."))
                    pending_rubrics.append(row.full_text.strip())
                    continue

            # Check curated explicit (leaf, y0) structural anchors
            anchor_hit = None
            for y_lo, y_hi, pk, ptitle, is_ch, is_rd, cue_hint in anchors:
                if y_lo <= row.y0 < y_hi:
                    anchor_hit = (pk, ptitle, is_ch, is_rd, cue_hint)
                    break

            if anchor_hit is not None:
                pk, ptitle, is_ch, is_rd, cue_hint = anchor_hit
                if current is None or current.part_key != pk:
                    _flush_intro()
                    _flush_current()
                    current = _WorkingPart(
                        part_key=pk,
                        title=ptitle,
                        is_chant=is_ch,
                        is_reading=is_rd,
                        has_curated_cue=bool(cue_hint),
                    )
                    if pending_rubrics:
                        current.rubric_lines.extend(pending_rubrics)
                        pending_rubrics = []
                    if cue_hint:
                        current.margin_cues.append(cue_hint)
                    elif row.margin_cue:
                        current.margin_cues.append(row.margin_cue)
                    stripped_eng = row_eng
                    stripped_lat = row_lat
                    for _, _, pat, _, _ in _CV_PART_PATTERNS:
                        stripped_eng = pat.sub("", stripped_eng, count=1).strip() if stripped_eng else ""
                        stripped_lat = pat.sub("", stripped_lat, count=1).strip() if stripped_lat else ""
                    if spec.mass_id == "votive.order_of_marriage" and sl.leaf == 467 and row.y0 < 995:
                        if full_plain:
                            current.eng_lines.append(full_plain)
                    elif row.kind == "heading":
                        if spec.mass_id == "votive.pope_coronation":
                            current.eng_lines.append(row.full_text.strip())
                        else:
                            current.rubric_lines.append(row.full_text.strip())
                    elif current.is_chant and row.kind == "2col" and not is_single_col_row:
                        if stripped_lat and stripped_lat != stripped_eng:
                            if _CHANT_INLINE_RUBRIC_RE.match(stripped_lat):
                                current.rubric_lines.append(f"{stripped_lat} {stripped_eng}".strip() if _RUBRIC_ENG_CONT_RE.match(stripped_eng) else stripped_lat)
                                if stripped_eng and not _RUBRIC_ENG_CONT_RE.match(stripped_eng):
                                    current.eng_lines.append(stripped_eng)
                            else:
                                lead_rubs, clean_lat = _split_chant_row_inline_rubrics(stripped_lat)
                                for rfrag in lead_rubs:
                                    current.rubric_lines.append(rfrag)
                                if clean_lat:
                                    current.lat_lines.append(clean_lat)
                                if stripped_eng:
                                    current.eng_lines.append(stripped_eng)
                        elif stripped_eng:
                            current.eng_lines.append(stripped_eng)
                    elif current.is_chant and not is_single_col_row:
                        split_res = _split_full_chant_row_bilingual(page_lines, page_gutter, row.y0, strip_label=True)
                        if split_res is not None:
                            lead_rubs, clean_lat = _split_chant_row_inline_rubrics(split_res[0])
                            for rfrag in lead_rubs:
                                current.rubric_lines.append(rfrag)
                            if clean_lat:
                                current.lat_lines.append(clean_lat)
                            current.eng_lines.append(split_res[1])
                        elif stripped_eng:
                            current.eng_lines.append(stripped_eng)
                    else:
                        joined_row = f"{stripped_lat} {stripped_eng}".strip() if row.kind == "2col" else stripped_eng
                        if joined_row:
                            current.eng_lines.append(joined_row)
                    continue

            # Seasonal Tract / Paschal Alleluia switches inside Masses
            if (
                _SEASONAL_TRACT_RUBRIC_RE.match(full_plain)
                or _EASTER_ALLELUIA_RUBRIC_RE.match(full_plain)
            ) and len(full_plain) <= 185:
                if _SEASONAL_TRACT_RUBRIC_RE.match(full_plain):
                    if current is None or not current.part_key.startswith("gradual"):
                        pending_rubrics.append(full_plain)
                        continue
                    if re.search(r"(?:\bpage\s+\d+\b|\bas\s+above\b|\bas\s+in\b|\bis\s+No\.|\bpreceding\s+Mass\b|\bat\s+p\.|substitute\s+the\s+Tract)", full_plain, re.IGNORECASE):
                        current.rubric_lines.append(full_plain)
                        continue
                    _flush_current()
                    current = _WorkingPart(part_key="tract", title="Tract (Septuagesima to Easter)", is_chant=True)
                    m_tr = re.search(r"^(.*?\bTract[.,:\s]+)(.+)$", full_plain, re.IGNORECASE)
                    if m_tr:
                        current.rubric_lines.append(m_tr.group(1).strip())
                        current.eng_lines.append(m_tr.group(2).strip())
                    else:
                        current.rubric_lines.append(full_plain)
                    continue
                if _EASTER_ALLELUIA_RUBRIC_RE.match(full_plain):
                    if re.search(r"(?:\bas\s+No\.|\bas\s+at\s+No\.|\bat\s+No\.\s*\d+,?\s*page)", full_plain, re.IGNORECASE):
                        if current is not None:
                            current.rubric_lines.append(full_plain)
                        else:
                            pending_rubrics.append(full_plain)
                        continue
                    if current is not None and re.search(r"the\s+two\s+usual\s+alleluias", full_plain, re.IGNORECASE):
                        current.rubric_lines.append(full_plain)
                        continue
                    _flush_current()
                    current = _WorkingPart(part_key="alleluia", title="Paschal Alleluia (During Easter-time)", is_chant=True)
                    m_al = re.search(r"^(.*?(?:and\s+then|is\s+said(?:\s+from\s+\*|,?\s*in\s+place\s+of\s+the\s+Gradual)?)[.,:\s]+)(.+)$", full_plain, re.IGNORECASE)
                    if m_al and len(m_al.group(2).strip()) >= 8 and not m_al.group(2).strip().lower().startswith("page "):
                        current.rubric_lines.append(m_al.group(1).strip())
                        current.eng_lines.append(m_al.group(2).strip())
                    else:
                        current.rubric_lines.append(full_plain)
                    continue

            # Generic part label detection
            lbl_hit = _detect_generic_part(row, current)
            if lbl_hit is not None:
                pk, ptitle, rem, is_ch, is_rd = lbl_hit
                if spec.mass_id == "votive.occasional_prayers" and occasion_ctx is not None:
                    num, cat_lbl = occasion_ctx
                    pk = f"prayer_{num:02d}_{pk}"
                    ptitle = f"{cat_lbl}: {ptitle}"
                if current is None or current.part_key != pk:
                    _flush_intro()
                    _flush_current()
                    current = _WorkingPart(
                        part_key=pk,
                        title=ptitle,
                        is_chant=is_ch,
                        is_reading=is_rd,
                        has_curated_cue=False,
                    )
                    if pending_rubrics:
                        current.rubric_lines.extend(pending_rubrics)
                        pending_rubrics = []
                    if row.margin_cue:
                        current.margin_cues.append(row.margin_cue)
                    if current.is_chant and row.kind == "2col" and not is_single_col_row:
                        clean_l = row_lat
                        for _, _, pat, _, _ in _CV_PART_PATTERNS:
                            clean_l = pat.sub("", clean_l, count=1).strip()
                        if clean_l and clean_l != rem:
                            current.lat_lines.append(clean_l)
                        if rem:
                            current.eng_lines.append(rem)
                    elif current.is_chant and not is_single_col_row:
                        split_res = _split_full_chant_row_bilingual(page_lines, page_gutter, row.y0, strip_label=True)
                        if split_res is not None:
                            current.lat_lines.append(split_res[0])
                            current.eng_lines.append(split_res[1])
                        elif rem:
                            current.eng_lines.append(rem)
                    else:
                        clean_l = row_lat
                        for _, _, pat, _, _ in _CV_PART_PATTERNS:
                            clean_l = pat.sub("", clean_l, count=1).strip()
                        joined_rem = f"{clean_l} {rem}".strip() if (row.kind == "2col" and clean_l and clean_l != rem) else (rem or clean_l)
                        if joined_rem:
                            current.eng_lines.append(joined_rem)
                    continue

            # Margin cue with no label in text -> start Reading ONLY when cue looks like a Scripture/Reading cue
            if (
                row.margin_cue
                and _READING_MARGIN_CUE_RE.search(row.margin_cue)
                and (
                    current is None
                    or not current.part_key.startswith(("epistle", "lesson", "gospel"))
                )
            ):
                _flush_intro()
                _flush_current()
                cue_low = row.margin_cue.lower()
                if any(k in cue_low for k in ("gosp", "matt", "mark", "luke", "john")):
                    pk, ptitle = "gospel", "Gospel"
                elif "less" in cue_low or any(k in cue_low for k in ("wisd", "eccl", "prov", "apoc", "isa", "jer", "mach", "ezek", "gen", "esth")):
                    pk, ptitle = "lesson", "Lesson"
                else:
                    pk, ptitle = "epistle", "Epistle"
                current = _WorkingPart(part_key=pk, title=ptitle, is_chant=False, is_reading=True)
                if pending_rubrics:
                    current.rubric_lines.extend(pending_rubrics)
                    pending_rubrics = []
                current.margin_cues.append(row.margin_cue)
                if row_eng:
                    current.eng_lines.append(row_eng)
                continue

            # Accumulate content into active part or intro_rubrics
            if current is None:
                if row.kind == "heading" and not parts_out and _BOOK_HEADING_NOISE_RE.match(row.full_text.strip(" .")):
                    continue
                if row.kind == "2col" and re.match(r"^(?:Common|of\s+the|ANOTHER\s+MASS)", full_plain, re.IGNORECASE) and not parts_out:
                    continue
                if full_plain:
                    intro_rubrics.append(full_plain)
                continue

            if not current.has_curated_cue and row.margin_cue and row.margin_cue not in current.margin_cues:
                current.margin_cues.append(row.margin_cue)

            if spec.mass_id == "votive.order_of_marriage" and sl.leaf == 467 and row.y0 < 995:
                if full_plain:
                    if row.y0 >= 950:
                        current.rubric_lines.append("Hereupon the Priest says:")
                    else:
                        current.eng_lines.append(full_plain)
                continue

            if current.is_chant and row.kind == "2col" and not is_single_col_row:
                lat_eng_hits = len(_ENGLISH_STRONG_TOK_RE.findall(row_lat)) if row_lat else 0
                lat_lat_hits = len(_LATIN_STRONG_TOK_RE.findall(row_lat)) if row_lat else 0
                if row_lat and (
                    _CHANT_INLINE_RUBRIC_RE.match(row_lat)
                    or (lat_eng_hits >= 2 and lat_lat_hits == 0)
                    or (lat_eng_hits > lat_lat_hits + 1)
                ):
                    if _RUBRIC_ENG_CONT_RE.match(row_eng) or (len(row_eng.split()) <= 4 and re.search(r"[.:]$", row_eng)):
                        if full_plain:
                            current.rubric_lines.append(full_plain)
                    else:
                        current.rubric_lines.append(row_lat)
                        if row_eng:
                            current.eng_lines.append(row_eng)
                    continue
                if row_lat:
                    lead_rubs, clean_lat = _split_chant_row_inline_rubrics(row_lat)
                    for rfrag in lead_rubs:
                        current.rubric_lines.append(rfrag)
                    if clean_lat:
                        current.lat_lines.append(clean_lat)
                if row_eng:
                    current.eng_lines.append(row_eng)
            elif current.is_chant and row.kind == "left" and not is_single_col_row:
                lat_eng_hits = len(_ENGLISH_STRONG_TOK_RE.findall(row_lat)) if row_lat else 0
                lat_lat_hits = len(_LATIN_STRONG_TOK_RE.findall(row_lat)) if row_lat else 0
                if (
                    _CHANT_INLINE_RUBRIC_RE.match(row_lat)
                    or (row_lat == "MitJuUut vt")
                    or (lat_eng_hits >= 1 and lat_lat_hits == 0)
                    or (re.search(r"For\s+th[ec]\b|Instead\s+of\b|Then\s+the\b", row_lat, re.IGNORECASE) and lat_lat_hits == 0)
                ):
                    current.rubric_lines.append(row_lat)
                else:
                    lead_rubs, clean_lat = _split_chant_row_inline_rubrics(row_lat)
                    for rfrag in lead_rubs:
                        current.rubric_lines.append(rfrag)
                    if clean_lat and current.lat_lines and (
                        (len(clean_lat) > 20 and re.search(r"\b(?:Domini|Dominus|Deo|Deus|ejus|tuam|mea|meum|noster|nostra|et|in|ad|per|Christum|Amen|alleluia)\b", clean_lat))
                        or not current.eng_lines
                    ):
                        current.lat_lines.append(clean_lat)
                    elif clean_lat:
                        current.eng_lines.append(clean_lat)
            elif row.kind == "2col":
                if full_plain:
                    current.eng_lines.append(full_plain)
            elif row.kind == "left":
                if row_lat:
                    current.eng_lines.append(row_lat)
            elif row.kind == "right":
                if row_eng:
                    current.eng_lines.append(row_eng)
            elif row.kind == "heading":
                htxt = row.full_text.strip()
                if htxt and not _BOOK_HEADING_NOISE_RE.match(htxt.strip(" .")):
                    if spec.mass_id == "votive.pope_coronation":
                        current.eng_lines.append(htxt)
                    else:
                        current.rubric_lines.append(htxt)
            else:
                ft = row.full_text.strip()
                if current.is_chant and ft and _CHANT_INLINE_RUBRIC_RE.match(ft):
                    current.rubric_lines.append(ft)
                elif current.is_chant and not is_single_col_row:
                    split_res = _split_full_chant_row_bilingual(page_lines, page_gutter, row.y0, strip_label=False)
                    if split_res is not None:
                        lead_rubs, clean_lat = _split_chant_row_inline_rubrics(split_res[0])
                        for rfrag in lead_rubs:
                            current.rubric_lines.append(rfrag)
                        if clean_lat:
                            current.lat_lines.append(clean_lat)
                        current.eng_lines.append(split_res[1])
                    elif ft:
                        if re.search(r"\b(?:feasts?|common\s+to|Gradual\s+for|Offertory\s+for|Priest\s+puts|thurible|instead\s+of|From\s+Septuag|Easter)\b", ft, re.IGNORECASE):
                            current.rubric_lines.append(ft)
                        else:
                            current.eng_lines.append(ft)
                elif ft:
                    current.eng_lines.append(ft)

    _flush_intro()
    _flush_current()
    if deferred_expectation_introit_ps and parts_out and parts_out[0]["id"].endswith(".introit"):
        parts_out[0]["rubrics"] = [
            *(parts_out[0].get("rubrics") or []),
            "On the feast of the Expectation, Dec. 18, the Introit Ps. is as follows: Coeli enarrant gloriam Dei, et opera manuum ejus annuntiat firmamentum. (The heavens tell forth the glory of God, and the firmament announceth the work of His hands.)",
        ]
    return parts_out


def _resolve_cv_specific_part(
    ctx: str,
    cv_mass: str,
    all_node_targets: Set[str],
    source_node_id: str,
) -> Optional[str]:
    """Resolve explicit sub-part cues in `06_`/`07_` (such as Requiem Collect 6c, Tract, etc.)."""
    low = ctx.lower()
    if cv_mass == "votive.requiem":
        if any(tok in low for tok in ("no. 6 c", "no. 6c", "no. 0 c", "no. 0c", "o god, the creator")):
            if "secret" in low or "p. 561" in low or "page 561" in low:
                return "roman-missal:votive.requiem.secret_6c"
            if "post" in low or "p. com" in low or "p. 563" in low or "page 563" in low:
                return "roman-missal:votive.requiem.postcommunion_6c"
            return "roman-missal:votive.requiem.collect_6c"
        if "no. 3" in low or "o god, whose property" in low:
            if "p. 554" in low or "page 554" in low or "prayer" in low:
                return "roman-missal:votive.requiem.collect_3"
            if "epistle" in low or "2 mach" in low or "p. 556" in low:
                return "roman-missal:votive.requiem.lesson_3"
            if "gospel" in low or "p. 559" in low or "page 559" in low:
                return "roman-missal:votive.requiem.gospel_3"
        if "no. 4" in low:
            if "epistle" in low or "p. 556" in low:
                return "roman-missal:votive.requiem.lesson_4"
            if "gospel" in low or "p. 559" in low:
                return "roman-missal:votive.requiem.gospel_4"
        if "no. 1" in low:
            if "epistle" in low or "p. 556" in low:
                return "roman-missal:votive.requiem.epistle_1"
            if "gospel" in low or "p. 558" in low:
                return "roman-missal:votive.requiem.gospel_1"
    if "tract" in low:
        for cand_suffix in ("tract", "tract_1"):
            cand = f"roman-missal:{cv_mass}.{cand_suffix}"
            if cand in all_node_targets:
                return cand
    spec_part = missal_tempora_parser._match_specific_part_target(ctx, cv_mass, source_node_id=source_node_id)
    return spec_part if spec_part in all_node_targets else None


def resolve_commune_votive_cross_references(
    payload: Dict[str, Any],
    all_node_targets: Set[str],
    all_mass_first_nodes: Dict[str, str],
) -> None:
    """Resolve printed page cross-references inside `06_` and `07_` against valid Missal targets."""
    spec_by_id: Dict[str, missal_commune_votive_spec.CommuneVotiveMassSpec] = {
        s.mass_id: s for s in (*missal_commune_votive_spec.COMMUNE_SPECS, *missal_commune_votive_spec.VOTIVE_SPECS)
    }

    for node in payload.get("nodes", []):
        cits = list(node.get("citations", []))
        seen_tgts = {str(c.get("target") or "") for c in cits}
        combined = " ".join([node.get("text", ""), *(node.get("rubrics") or [])])
        src_mass_id = node.get("mass_id", "")

        def _add_ref(target: str, label: str, raw: str = "") -> None:
            if not target or target not in all_node_targets or target in seen_tgts or target == node["id"]:
                return
            seen_tgts.add(target)
            cits.append({
                "raw": raw or label,
                "label": label,
                "scheme": "roman-missal",
                "target": target,
            })

        # 1. Ordinary Prefaces (`Preface No. 10, page 17`)
        for m in re.finditer(r"Preface[^.\n]{0,30}\bNo\.?\s*(\d{1,2})\b", combined, re.IGNORECASE):
            num = int(m.group(1))
            tgt = missal_commune_votive_spec.ORDO_PREFACE_NUM_TO_NODE.get(num)
            if tgt:
                _add_ref(tgt, f"Roman Missal, Preface No. {num}", m.group(0))

        # 2. Printed page references (`page 291`, `p. 6`, `p. 353a`, `p. 556`, etc.)
        for m in re.finditer(r"\bp(?:ages?)?\.?\s*(\d{1,3}[a-jA-J]?)\b", combined, re.IGNORECASE):
            p_raw = m.group(1).lower()
            ctx = combined[max(0, m.start() - 70) : min(len(combined), m.end() + 25)]
            num_m = re.match(r"(\d+)", p_raw)
            if not num_m:
                continue
            p_num = int(num_m.group(1))

            if 1 <= p_num <= 31 and p_raw.isdigit():
                ordo_tgt = missal_commune_votive_spec.resolve_ordo_page_target(p_num, ctx)
                if ordo_tgt:
                    _add_ref(ordo_tgt, f"Roman Missal, Ordinary p. {m.group(1)}", m.group(0))
                continue

            if 33 <= p_num <= 285:
                if p_num == 230 and ("sacred heart" in ctx.lower() or src_mass_id == "votive.sacred_heart"):
                    sh_tgt = all_mass_first_nodes.get("sacred_heart_of_jesus")
                    if sh_tgt:
                        _add_ref(sh_tgt, f"Roman Missal, p. {m.group(1)}", m.group(0))
                        continue
                if p_num in (209, 210) and (src_mass_id == "votive.holy_ghost" or "whitsunday" in ctx.lower()):
                    t_mass = "pentecost"
                else:
                    t_mass = missal_tempora_spec.resolve_book_page_to_mass(p_raw, context=ctx)
                if t_mass and t_mass in all_mass_first_nodes:
                    spec_part = missal_tempora_parser._match_specific_part_target(ctx, t_mass, source_node_id=node["id"])
                    tgt = spec_part if spec_part in all_node_targets else all_mass_first_nodes[t_mass]
                    _add_ref(tgt, f"Roman Missal, p. {m.group(1)}", m.group(0))
                continue

            cv_mass = missal_commune_votive_spec.resolve_commune_votive_page_to_mass(p_raw, context=ctx)
            if cv_mass and cv_mass in all_mass_first_nodes:
                spec_part = _resolve_cv_specific_part(ctx, cv_mass, all_node_targets, node["id"])
                tgt = spec_part if (spec_part and spec_part in all_node_targets) else all_mass_first_nodes[cv_mass]
                _add_ref(tgt, f"Roman Missal, p. {m.group(1)}", m.group(0))

        # 3. Link `default_preface` on primary Introit / Rubrics nodes cleanly if not already cited
        spec = spec_by_id.get(src_mass_id)
        if spec and spec.default_preface and (node["id"].endswith(".introit") or node["id"].endswith(".preface")):
            if "Preface" in combined or node["id"].endswith(".preface"):
                _add_ref(spec.default_preface, "Roman Missal, Ordinary Preface")

        if cits:
            node["citations"] = cits


def build_commune_or_votive_division(
    *,
    specs: Sequence[missal_commune_votive_spec.CommuneVotiveMassSpec],
    raw_pages: Sequence[str],
    citation_parser: Any,
    valid_dr_nodes: Set[str],
    work_slug: str,
    work_title: str,
    division_id: str,
    division_title: str,
    division_file_id: str,
    build_node_fn: Callable[..., Dict[str, Any]],
) -> Dict[str, Any]:
    """Build one complete `06_Common-of-the-Saints.json` or `07_Votive-Masses-and-Masses-for-the-Dead.json` payload."""
    all_nodes: List[Dict[str, Any]] = []
    mass_index: List[Dict[str, Any]] = []

    for spec in specs:
        nodes = parse_commune_votive_mass(
            spec=spec,
            raw_pages=raw_pages,
            citation_parser=citation_parser,
            valid_dr_nodes=valid_dr_nodes,
            build_node_fn=build_node_fn,
        )
        all_nodes.extend(nodes)
        incipit = ""
        for n in nodes:
            if n.get("latin_incipit"):
                incipit = str(n["latin_incipit"])
                break
        m_entry: Dict[str, Any] = {
            "mass_id": spec.mass_id,
            "mass_title": spec.title,
            "division": division_id,
            "division_title": division_title,
            "season": spec.season,
            "liturgical_color": spec.liturgical_color,
        }
        if incipit:
            m_entry["latin_incipit"] = incipit
        if spec.liturgical_rank:
            m_entry["liturgical_rank"] = spec.liturgical_rank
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
        "division": division_id,
        "division_title": division_title,
        "section_id": division_file_id,
        "source_edition": "The Roman Missal Adapted to the Use of the Laity (Westminster 1913/1920 Edition)",
        "mass_index": mass_index,
        "nodes": all_nodes,
    }
