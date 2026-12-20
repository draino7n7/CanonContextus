#!/usr/bin/env python3
"""
Structural specification of the Summer portion (July 1 to August 31) of Part II
(Summer-Autumn) of the Proper of the Saints (`05_Proper-of-the-Saints-Summer-Autumn.json`,
`division: "sancti"`) for the pre-1931 Westminster Roman Missal (`romanmissaladapt00unknuoft`).

Covers leaves 570..617 (printed pages 465..510, including tipped-in pages 470a and 470b),
containing all 62 printed Masses from the Feast of the Most Precious Blood (July 1) through
St. Raymund Nonnatus (August 31). Both August 2 (St. Alphonsus Liguori and St. Stephen I)
and August 17 (St. Hyacinth and Octave-day of St. Lawrence) carry two separately headed
Masses with unique `mass_id` values, matching the June 28 precedent in Winter-Spring.
"""

from __future__ import annotations

import re
from typing import Dict, Optional, Sequence, Tuple

from missal_sancti_spec import SanctiMassSpec
from missal_tempora_spec import LeafSlice

# Printed book page -> hOCR raw_pages leaf index for July-August Sanctoral cycle.
SANCTI_SA_PAGE_TO_LEAF: Dict[str, int] = {
    **{str(p): p + 105 for p in range(465, 471)},
    "470a": 576,
    "470b": 577,
    **{str(p): p + 107 for p in range(471, 511)},
}


SANCTI_SUMMER_AUTUMN_SPECS: Tuple[SanctiMassSpec, ...] = (
    # ================= JULY =================
    SanctiMassSpec(
        mass_id="sancti.07_01_most_precious_blood",
        feast_date="07-01",
        slice=5,
        mass_title="Feast of the Most Precious Blood of Our Lord",
        liturgical_color="Red",
        slices=(LeafSlice(570, 190, None), LeafSlice(571, 0, None)),
    ),
    SanctiMassSpec(
        mass_id="sancti.07_02_visitation_bvm",
        feast_date="07-02",
        slice=5,
        mass_title="The Visitation of the B. V. Mary",
        liturgical_color="White",
        slices=(LeafSlice(572, 160, None), LeafSlice(573, 0, None), LeafSlice(574, 0, None)),
    ),
    SanctiMassSpec(
        mass_id="sancti.07_03_octave_of_sts_peter_and_paul",
        feast_date="07-03",
        slice=5,
        mass_title="Octave of Sts. Peter and Paul (July 3 and 4)",
        liturgical_color="Red",
        slices=(LeafSlice(575, 150, 620),),
    ),
    SanctiMassSpec(
        mass_id="sancti.07_05_st_antony_mary_zaccaria",
        feast_date="07-05",
        slice=5,
        mass_title="St. Antony Mary Zaccaria, Priest",
        liturgical_color="White",
        slices=(LeafSlice(575, 640, None), LeafSlice(576, 0, None), LeafSlice(577, 0, 710)),
    ),
    SanctiMassSpec(
        mass_id="sancti.07_06_octave_day_of_sts_peter_and_paul",
        feast_date="07-06",
        slice=5,
        mass_title="Octave-Day of Sts. Peter and Paul, the Apostles",
        liturgical_color="Red",
        slices=(LeafSlice(577, 725, None), LeafSlice(578, 0, 980)),
    ),
    SanctiMassSpec(
        mass_id="sancti.07_07_sts_cyril_and_methodius",
        feast_date="07-07",
        slice=5,
        mass_title="Sts. Cyril and Methodius, Bishops: Apostles of Slavonia",
        liturgical_color="White",
        slices=(LeafSlice(578, 993, None),),
    ),
    SanctiMassSpec(
        mass_id="sancti.07_08_st_elizabeth_of_portugal",
        feast_date="07-08",
        slice=5,
        mass_title="St. Elizabeth, Queen of Portugal, Widow",
        liturgical_color="White",
        slices=(LeafSlice(579, 181, 635),),
    ),
    SanctiMassSpec(
        mass_id="sancti.07_10_seven_brothers",
        feast_date="07-10",
        slice=5,
        mass_title="The Seven Brothers; also the Virgins Rufina and Secunda; all Martyrs",
        liturgical_color="Red",
        slices=(LeafSlice(579, 648, 2120),),
    ),
    SanctiMassSpec(
        mass_id="sancti.07_11_st_pius_i",
        feast_date="07-11",
        slice=5,
        mass_title="St. Pius I, Pope and Martyr",
        liturgical_color="Red",
        slices=(LeafSlice(579, 2131, None),),
    ),
    SanctiMassSpec(
        mass_id="sancti.07_12_st_john_gualbert",
        feast_date="07-12",
        slice=5,
        mass_title="St. John Gualbert, Abbot",
        liturgical_color="White",
        slices=(LeafSlice(580, 177, 1770),),
    ),
    SanctiMassSpec(
        mass_id="sancti.07_13_st_anacletus",
        feast_date="07-13",
        slice=5,
        mass_title="St. Anacletus, Pope and Martyr",
        liturgical_color="Red",
        slices=(LeafSlice(580, 1780, 1950),),
    ),
    SanctiMassSpec(
        mass_id="sancti.07_14_st_bonaventura",
        feast_date="07-14",
        slice=5,
        mass_title="St. Bonaventura, Cardinal-Bishop of Albano and a Dr. of the Ch.",
        liturgical_color="White",
        slices=(LeafSlice(580, 1960, None),),
    ),
    SanctiMassSpec(
        mass_id="sancti.07_15_st_henry_ii",
        feast_date="07-15",
        slice=5,
        mass_title="St. Henry II, German Emperor",
        liturgical_color="White",
        slices=(LeafSlice(581, 193, 790),),
    ),
    SanctiMassSpec(
        mass_id="sancti.07_16_our_lady_of_mount_carmel",
        feast_date="07-16",
        slice=5,
        mass_title="Our Lady of Mount Carmel",
        liturgical_color="White",
        slices=(LeafSlice(581, 801, None), LeafSlice(582, 0, 1825)),
    ),
    SanctiMassSpec(
        mass_id="sancti.07_17_st_alexius",
        feast_date="07-17",
        slice=5,
        mass_title="St. Alexius, Confessor",
        liturgical_color="White",
        slices=(LeafSlice(582, 1836, None), LeafSlice(583, 0, 895)),
    ),
    SanctiMassSpec(
        mass_id="sancti.07_18_st_camillus_de_lellis",
        feast_date="07-18",
        slice=5,
        mass_title="St. Camillus of Lellis, Priest",
        liturgical_color="White",
        slices=(LeafSlice(583, 905, None), LeafSlice(584, 0, 1045)),
    ),
    SanctiMassSpec(
        mass_id="sancti.07_19_st_vincent_de_paul",
        feast_date="07-19",
        slice=5,
        mass_title="St. Vincent of Paul, Priest",
        liturgical_color="White",
        slices=(LeafSlice(584, 1055, 1900),),
    ),
    SanctiMassSpec(
        mass_id="sancti.07_20_st_jerome_emiliani",
        feast_date="07-20",
        slice=5,
        mass_title="St. Jerome Emiliani, Priest",
        liturgical_color="White",
        slices=(LeafSlice(584, 1910, None), LeafSlice(585, 0, None), LeafSlice(586, 0, 1325)),
    ),
    SanctiMassSpec(
        mass_id="sancti.07_21_st_praxedes",
        feast_date="07-21",
        slice=5,
        mass_title="St. Praxedes, Virgin",
        liturgical_color="White",
        slices=(LeafSlice(586, 1339, 1615),),
    ),
    SanctiMassSpec(
        mass_id="sancti.07_22_st_mary_magdalen",
        feast_date="07-22",
        slice=5,
        mass_title="St. Mary Magdalen",
        liturgical_color="White",
        slices=(LeafSlice(586, 1628, None), LeafSlice(587, 0, None), LeafSlice(588, 0, 1085)),
    ),
    SanctiMassSpec(
        mass_id="sancti.07_23_st_apollinaris",
        feast_date="07-23",
        slice=5,
        mass_title="St. Apollinaris, Bishop of Ravenna, Martyr",
        liturgical_color="Red",
        slices=(LeafSlice(588, 1098, None), LeafSlice(589, 0, 1995)),
    ),
    SanctiMassSpec(
        mass_id="sancti.07_24_vigil_of_st_james",
        feast_date="07-24",
        slice=5,
        mass_title="Vigil of St. James the Apostle",
        liturgical_rank="Vigil",
        liturgical_color="Violet",
        slices=(LeafSlice(589, 2005, None),),
    ),
    SanctiMassSpec(
        mass_id="sancti.07_25_st_james",
        feast_date="07-25",
        slice=5,
        mass_title="St. James the Apostle",
        liturgical_color="Red",
        slices=(LeafSlice(590, 160, None), LeafSlice(591, 0, 770)),
    ),
    SanctiMassSpec(
        mass_id="sancti.07_26_st_anne",
        feast_date="07-26",
        slice=5,
        mass_title="St. Anne, Mother of the B. V. Mary",
        liturgical_color="White",
        slices=(LeafSlice(591, 780, None), LeafSlice(592, 0, 520)),
    ),
    SanctiMassSpec(
        mass_id="sancti.07_27_st_pantaleon",
        feast_date="07-27",
        slice=5,
        mass_title="St. Pantaleon, Martyr",
        liturgical_color="Red",
        slices=(LeafSlice(592, 530, 685),),
    ),
    SanctiMassSpec(
        mass_id="sancti.07_28_sts_nazarius_celsus_victor_innocent",
        feast_date="07-28",
        slice=5,
        mass_title="Sts. Nazarius and Celsus, Martyrs; St. Victor I, Pope and Martyr; and St. Innocent I, Pope and Confessor",
        liturgical_color="Red",
        slices=(LeafSlice(592, 694, 1550),),
    ),
    SanctiMassSpec(
        mass_id="sancti.07_29_st_martha",
        feast_date="07-29",
        slice=5,
        mass_title="St. Martha, Virgin",
        liturgical_color="White",
        slices=(LeafSlice(592, 1560, None), LeafSlice(593, 0, 625)),
    ),
    SanctiMassSpec(
        mass_id="sancti.07_30_sts_abdon_and_sennen",
        feast_date="07-30",
        slice=5,
        mass_title="Sts. Abdon and Sennen, Martyrs",
        liturgical_color="Red",
        slices=(LeafSlice(593, 635, 1915),),
    ),
    SanctiMassSpec(
        mass_id="sancti.07_31_st_ignatius_of_loyola",
        feast_date="07-31",
        slice=5,
        mass_title="St. Ignatius of Loyola, Priest",
        liturgical_color="White",
        slices=(LeafSlice(593, 1926, None), LeafSlice(594, 0, 1450)),
    ),
    # ================= AUGUST =================
    SanctiMassSpec(
        mass_id="sancti.08_01_st_peters_chains",
        feast_date="08-01",
        slice=6,
        mass_title="St. Peter's Chains",
        liturgical_color="White",
        slices=(LeafSlice(594, 1460, None), LeafSlice(595, 0, 1140)),
    ),
    SanctiMassSpec(
        mass_id="sancti.08_02_st_alphonsus_liguori",
        feast_date="08-02",
        slice=6,
        mass_title="St. Alphonsus Liguori, Bishop of Sta. Agatha, and a Doctor of the Church",
        liturgical_color="White",
        slices=(LeafSlice(595, 1150, None), LeafSlice(596, 0, None), LeafSlice(597, 0, 480)),
    ),
    SanctiMassSpec(
        mass_id="sancti.08_02_st_stephen_i",
        feast_date="08-02",
        slice=6,
        mass_title="St. Stephen, Pope and Martyr",
        liturgical_color="Red",
        slices=(LeafSlice(597, 493, 1505),),
    ),
    SanctiMassSpec(
        mass_id="sancti.08_03_finding_of_st_stephen",
        feast_date="08-03",
        slice=6,
        mass_title="Finding of the Body of St. Stephen, the First Martyr",
        liturgical_color="Red",
        slices=(LeafSlice(597, 1519, 1805),),
    ),
    SanctiMassSpec(
        mass_id="sancti.08_04_st_dominic",
        feast_date="08-04",
        slice=6,
        mass_title="St. Dominic, Priest",
        liturgical_color="White",
        slices=(LeafSlice(597, 1818, None), LeafSlice(598, 0, 650)),
    ),
    SanctiMassSpec(
        mass_id="sancti.08_05_st_mary_of_the_snows",
        feast_date="08-05",
        slice=6,
        mass_title="Dedication of 'St. Mary of the Snows'",
        liturgical_color="White",
        slices=(LeafSlice(598, 663, 950),),
    ),
    SanctiMassSpec(
        mass_id="sancti.08_06_transfiguration",
        feast_date="08-06",
        slice=6,
        mass_title="The Transfiguration of Our Lord",
        liturgical_color="White",
        slices=(LeafSlice(598, 960, None), LeafSlice(599, 0, 1985)),
    ),
    SanctiMassSpec(
        mass_id="sancti.08_07_st_cajetan",
        feast_date="08-07",
        slice=6,
        mass_title="St. Cajetan, Priest",
        liturgical_color="White",
        slices=(LeafSlice(599, 1996, None), LeafSlice(600, 0, 1155)),
    ),
    SanctiMassSpec(
        mass_id="sancti.08_08_sts_cyriacus_largus_smaragdus",
        feast_date="08-08",
        slice=6,
        mass_title="Sts. Cyriacus, Largus and Smaragdus, Martyrs",
        liturgical_color="Red",
        slices=(LeafSlice(600, 1169, None), LeafSlice(601, 0, 1460)),
    ),
    SanctiMassSpec(
        mass_id="sancti.08_09_vigil_of_st_lawrence",
        feast_date="08-09",
        slice=6,
        mass_title="The Vigil of St. Laurence the Martyr",
        liturgical_rank="Vigil",
        liturgical_color="Violet",
        slices=(LeafSlice(601, 1470, None), LeafSlice(602, 0, 740)),
    ),
    SanctiMassSpec(
        mass_id="sancti.08_10_st_lawrence",
        feast_date="08-10",
        slice=6,
        mass_title="St. Laurence the Martyr, Deacon",
        liturgical_color="Red",
        slices=(LeafSlice(602, 750, None), LeafSlice(603, 0, 1875)),
    ),
    SanctiMassSpec(
        mass_id="sancti.08_11_sts_tiburtius_and_susanna",
        feast_date="08-11",
        slice=6,
        mass_title="Sts. Tiburtius and Susanna, Martyrs",
        liturgical_color="Red",
        slices=(LeafSlice(603, 1885, None), LeafSlice(604, 0, 560)),
    ),
    SanctiMassSpec(
        mass_id="sancti.08_12_st_clare",
        feast_date="08-12",
        slice=6,
        mass_title="St. Clare, Virgin",
        liturgical_color="White",
        slices=(LeafSlice(604, 571, 845),),
    ),
    SanctiMassSpec(
        mass_id="sancti.08_13_sts_hippolytus_and_cassian",
        feast_date="08-13",
        slice=6,
        mass_title="Sts. Hippolytus and Cassian, Martyrs",
        liturgical_color="Red",
        slices=(LeafSlice(604, 858, 1520),),
    ),
    SanctiMassSpec(
        mass_id="sancti.08_14_vigil_of_the_assumption",
        feast_date="08-14",
        slice=6,
        mass_title="Vigil of the Assumption of the B. V. M.",
        liturgical_rank="Vigil",
        liturgical_color="Violet",
        slices=(LeafSlice(604, 1531, None), LeafSlice(605, 0, 760)),
    ),
    SanctiMassSpec(
        mass_id="sancti.08_15_assumption_bvm",
        feast_date="08-15",
        slice=6,
        mass_title="The Assumption of the B. V. Mary",
        liturgical_color="White",
        slices=(LeafSlice(605, 770, None), LeafSlice(606, 0, None)),
    ),
    SanctiMassSpec(
        mass_id="sancti.08_16_st_joachim",
        feast_date="08-16",
        slice=6,
        mass_title="St. Joachim, Father of the B. V. Mary",
        liturgical_color="White",
        slices=(LeafSlice(607, 160, None), LeafSlice(608, 0, 830)),
    ),
    SanctiMassSpec(
        mass_id="sancti.08_17_st_hyacinth",
        feast_date="08-17",
        slice=6,
        mass_title="St. Hyacinth, Priest",
        liturgical_color="White",
        slices=(LeafSlice(608, 843, 1035),),
    ),
    SanctiMassSpec(
        mass_id="sancti.08_17_octave_day_of_st_lawrence",
        feast_date="08-17",
        slice=6,
        mass_title="Octave-Day of St. Laurence",
        liturgical_color="Red",
        slices=(LeafSlice(608, 1049, None), LeafSlice(609, 0, 780)),
    ),
    SanctiMassSpec(
        mass_id="sancti.08_18_octave_of_the_assumption",
        feast_date="08-18",
        slice=6,
        mass_title="Of the Octave of the Assumption",
        liturgical_color="White",
        slices=(LeafSlice(609, 793, 1760),),
    ),
    SanctiMassSpec(
        mass_id="sancti.08_19_octave_of_the_assumption_day5",
        feast_date="08-19",
        slice=6,
        mass_title="Of the Octave of the Assumption (August 19)",
        liturgical_color="White",
        slices=(LeafSlice(609, 1773, 2070),),
    ),
    SanctiMassSpec(
        mass_id="sancti.08_20_st_bernard",
        feast_date="08-20",
        slice=6,
        mass_title="St. Bernard, Abbot: A Doctor of the Church",
        liturgical_color="White",
        slices=(LeafSlice(609, 2082, None),),
    ),
    SanctiMassSpec(
        mass_id="sancti.08_21_st_jane_frances_de_chantal",
        feast_date="08-21",
        slice=6,
        mass_title="St. Jane Frances Fremiot de Chantal, Widow",
        liturgical_color="White",
        slices=(LeafSlice(610, 224, 1515),),
    ),
    SanctiMassSpec(
        mass_id="sancti.08_22_octave_day_of_the_assumption",
        feast_date="08-22",
        slice=6,
        mass_title="Octave-Day of the Assumption of B. V. M.",
        liturgical_color="White",
        slices=(LeafSlice(610, 1528, None),),
    ),
    SanctiMassSpec(
        mass_id="sancti.08_23_st_philip_benizi",
        feast_date="08-23",
        slice=6,
        mass_title="St. Philip Benizi, Priest (Also Vigil of St. Bartholomew the Apostle)",
        liturgical_color="White",
        slices=(LeafSlice(611, 201, 1020),),
    ),
    SanctiMassSpec(
        mass_id="sancti.08_24_st_bartholomew",
        feast_date="08-24",
        slice=6,
        mass_title="St. Bartholomew the Apostle",
        liturgical_color="Red",
        slices=(LeafSlice(611, 1030, None), LeafSlice(612, 0, 1225)),
    ),
    SanctiMassSpec(
        mass_id="sancti.08_25_st_louis_ix",
        feast_date="08-25",
        slice=6,
        mass_title="St. Louis IX, King of France",
        liturgical_color="White",
        slices=(LeafSlice(612, 1239, None),),
    ),
    SanctiMassSpec(
        mass_id="sancti.08_26_st_zephyrinus",
        feast_date="08-26",
        slice=6,
        mass_title="St. Zephyrinus, Pope and Martyr",
        liturgical_color="Red",
        slices=(LeafSlice(613, 173, 515),),
    ),
    SanctiMassSpec(
        mass_id="sancti.08_27_st_joseph_of_calasanz",
        feast_date="08-27",
        slice=6,
        mass_title="St. Joseph of Calasanz, Priest",
        liturgical_color="White",
        slices=(LeafSlice(613, 528, None), LeafSlice(614, 0, 440)),
    ),
    SanctiMassSpec(
        mass_id="sancti.08_28_st_augustine",
        feast_date="08-28",
        slice=6,
        mass_title="St. Augustine, Bishop of Hippo, and a Doctor of the Church",
        liturgical_color="White",
        slices=(LeafSlice(614, 451, 1720),),
    ),
    SanctiMassSpec(
        mass_id="sancti.08_29_beheading_of_st_john_the_baptist",
        feast_date="08-29",
        slice=6,
        mass_title="The Beheading of St. John Baptist",
        liturgical_color="Red",
        slices=(LeafSlice(614, 1732, None), LeafSlice(615, 0, None), LeafSlice(616, 0, 1060)),
    ),
    SanctiMassSpec(
        mass_id="sancti.08_30_st_rose_of_lima",
        feast_date="08-30",
        slice=6,
        mass_title="St. Rose of Lima, Virgin",
        liturgical_color="White",
        slices=(LeafSlice(616, 1071, None),),
    ),
    SanctiMassSpec(
        mass_id="sancti.08_31_st_raymund_nonnatus",
        feast_date="08-31",
        slice=6,
        mass_title="St. Raymund Nonnatus, Cardinal",
        liturgical_color="White",
        slices=(LeafSlice(617, 170, 680),),
    ),
)

_SA_PAGE_CANDIDATE_RULES: Dict[str, Tuple[Tuple[Optional[str], str], ...]] = {
    "465": ((None, "sancti.07_01_most_precious_blood"),),
    "466": ((None, "sancti.07_01_most_precious_blood"),),
    "467": ((None, "sancti.07_02_visitation_bvm"),),
    "468": ((None, "sancti.07_02_visitation_bvm"),),
    "469": ((None, "sancti.07_02_visitation_bvm"),),
    "470": (
        (r"antony|zaccaria|5", "sancti.07_05_st_antony_mary_zaccaria"),
        (None, "sancti.07_03_octave_of_sts_peter_and_paul"),
    ),
    "470a": ((None, "sancti.07_05_st_antony_mary_zaccaria"),),
    "470b": (
        (r"octave|peter and paul|6|right hand", "sancti.07_06_octave_day_of_sts_peter_and_paul"),
        (None, "sancti.07_05_st_antony_mary_zaccaria"),
    ),
    "471": (
        (r"cyril|methodius|7", "sancti.07_07_sts_cyril_and_methodius"),
        (None, "sancti.07_06_octave_day_of_sts_peter_and_paul"),
    ),
    "472": (
        (r"seven brothers|rufina|secunda|10", "sancti.07_10_seven_brothers"),
        (r"pius|11", "sancti.07_11_st_pius_i"),
        (None, "sancti.07_08_st_elizabeth_of_portugal"),
    ),
    "473": (
        (r"anacletus|13", "sancti.07_13_st_anacletus"),
        (r"bonaventur|14", "sancti.07_14_st_bonaventura"),
        (None, "sancti.07_12_st_john_gualbert"),
    ),
    "474": (
        (r"carmel|16|vine", "sancti.07_16_our_lady_of_mount_carmel"),
        (None, "sancti.07_15_st_henry_ii"),
    ),
    "475": (
        (r"alexius|17", "sancti.07_17_st_alexius"),
        (None, "sancti.07_16_our_lady_of_mount_carmel"),
    ),
    "476": (
        (r"camillus|18", "sancti.07_18_st_camillus_de_lellis"),
        (None, "sancti.07_17_st_alexius"),
    ),
    "477": (
        (r"vincent|19", "sancti.07_19_st_vincent_de_paul"),
        (r"jerome|20", "sancti.07_20_st_jerome_emiliani"),
        (None, "sancti.07_18_st_camillus_de_lellis"),
    ),
    "478": ((None, "sancti.07_20_st_jerome_emiliani"),),
    "479": (
        (r"praxedes|21", "sancti.07_21_st_praxedes"),
        (r"magdalen|22", "sancti.07_22_st_mary_magdalen"),
        (None, "sancti.07_20_st_jerome_emiliani"),
    ),
    "480": ((None, "sancti.07_22_st_mary_magdalen"),),
    "481": (
        (r"apollinaris|23", "sancti.07_23_st_apollinaris"),
        (None, "sancti.07_22_st_mary_magdalen"),
    ),
    "482": (
        (r"vigil|24", "sancti.07_24_vigil_of_st_james"),
        (None, "sancti.07_23_st_apollinaris"),
    ),
    "483": ((None, "sancti.07_25_st_james"),),
    "484": (
        (r"anne|26", "sancti.07_26_st_anne"),
        (None, "sancti.07_25_st_james"),
    ),
    "485": (
        (r"pantaleon|27", "sancti.07_27_st_pantaleon"),
        (r"nazarius|celsus|28", "sancti.07_28_sts_nazarius_celsus_victor_innocent"),
        (r"martha|29", "sancti.07_29_st_martha"),
        (None, "sancti.07_26_st_anne"),
    ),
    "486": (
        (r"abdon|sennen|30", "sancti.07_30_sts_abdon_and_sennen"),
        (r"ignatius|31", "sancti.07_31_st_ignatius_of_loyola"),
        (None, "sancti.07_29_st_martha"),
    ),
    "487": (
        (r"chains|peter|machabees|aug", "sancti.08_01_st_peters_chains"),
        (None, "sancti.07_31_st_ignatius_of_loyola"),
    ),
    "488": (
        (r"alphonsus|liguori|2", "sancti.08_02_st_alphonsus_liguori"),
        (None, "sancti.08_01_st_peters_chains"),
    ),
    "489": ((None, "sancti.08_02_st_alphonsus_liguori"),),
    "490": (
        (r"stephen.*pope|sacerdotes ejus", "sancti.08_02_st_stephen_i"),
        (r"finding|3", "sancti.08_03_finding_of_st_stephen"),
        (r"dominic|4", "sancti.08_04_st_dominic"),
        (None, "sancti.08_02_st_alphonsus_liguori"),
    ),
    "491": (
        (r"snows|5", "sancti.08_05_st_mary_of_the_snows"),
        (r"transfig|6", "sancti.08_06_transfiguration"),
        (None, "sancti.08_04_st_dominic"),
    ),
    "492": (
        (r"cajetan|7", "sancti.08_07_st_cajetan"),
        (None, "sancti.08_06_transfiguration"),
    ),
    "493": (
        (r"cyriacus|largus|8", "sancti.08_08_sts_cyriacus_largus_smaragdus"),
        (None, "sancti.08_07_st_cajetan"),
    ),
    "494": (
        (r"vigil|9", "sancti.08_09_vigil_of_st_lawrence"),
        (None, "sancti.08_08_sts_cyriacus_largus_smaragdus"),
    ),
    "495": (
        (r"laurence|lawrence|10|soweth", "sancti.08_10_st_lawrence"),
        (None, "sancti.08_09_vigil_of_st_lawrence"),
    ),
    "496": (
        (r"tiburtius|susanna|11", "sancti.08_11_sts_tiburtius_and_susanna"),
        (None, "sancti.08_10_st_lawrence"),
    ),
    "497": (
        (r"clare|12", "sancti.08_12_st_clare"),
        (r"hippolytus|cassian|13", "sancti.08_13_sts_hippolytus_and_cassian"),
        (r"vigil|14|eusebius", "sancti.08_14_vigil_of_the_assumption"),
        (None, "sancti.08_11_sts_tiburtius_and_susanna"),
    ),
    "498": (
        (r"assumption|15", "sancti.08_15_assumption_bvm"),
        (None, "sancti.08_14_vigil_of_the_assumption"),
    ),
    "499": ((None, "sancti.08_15_assumption_bvm"),),
    "500": ((None, "sancti.08_16_st_joachim"),),
    "501": (
        (r"hyacinth", "sancti.08_17_st_hyacinth"),
        (r"laurence|lawrence|octave", "sancti.08_17_octave_day_of_st_lawrence"),
        (None, "sancti.08_16_st_joachim"),
    ),
    "502": (
        (r"agapitus|18", "sancti.08_18_octave_of_the_assumption"),
        (r"19", "sancti.08_19_octave_of_the_assumption_day5"),
        (r"bernard|20", "sancti.08_20_st_bernard"),
        (None, "sancti.08_17_octave_day_of_st_lawrence"),
    ),
    "503": (
        (r"octave-day|22|timothy", "sancti.08_22_octave_day_of_the_assumption"),
        (None, "sancti.08_21_st_jane_frances_de_chantal"),
    ),
    "504": (
        (r"bartholomew|24", "sancti.08_24_st_bartholomew"),
        (None, "sancti.08_23_st_philip_benizi"),
    ),
    "505": (
        (r"louis|25", "sancti.08_25_st_louis_ix"),
        (None, "sancti.08_24_st_bartholomew"),
    ),
    "506": (
        (r"joseph|calasanz|27", "sancti.08_27_st_joseph_of_calasanz"),
        (None, "sancti.08_26_st_zephyrinus"),
    ),
    "507": (
        (r"augustine|28|hermes", "sancti.08_28_st_augustine"),
        (r"beheading|john|29", "sancti.08_29_beheading_of_st_john_the_baptist"),
        (None, "sancti.08_27_st_joseph_of_calasanz"),
    ),
    "508": ((None, "sancti.08_29_beheading_of_st_john_the_baptist"),),
    "509": (
        (r"rose|30|felix|adauctus", "sancti.08_30_st_rose_of_lima"),
        (None, "sancti.08_29_beheading_of_st_john_the_baptist"),
    ),
    "510": ((None, "sancti.08_31_st_raymund_nonnatus"),),
}


def resolve_sancti_summer_page_to_mass(page_key: str, context: str = "") -> Optional[str]:
    """Resolve a printed Summer Sanctoral page reference (`465`..`510`, `470a/b`) to `mass_id`."""
    norm = re.sub(r"\s+", "", str(page_key or "").strip().lower())
    cands = _SA_PAGE_CANDIDATE_RULES.get(norm)
    if not cands:
        return None
    ctx_low = (context or "").lower()
    for pat, mid in cands:
        if pat is None:
            return mid
        if re.search(pat, ctx_low):
            return mid
    return cands[-1][1]


def specs_for_slice(slice_no: int, months: Optional[Sequence[str]] = None) -> Tuple[SanctiMassSpec, ...]:
    """Return the Summer-Autumn Masses assigned to one calendar slice (5 = July, 6 = August)."""
    return tuple(
        s for s in SANCTI_SUMMER_AUTUMN_SPECS
        if s.slice == slice_no and (months is None or s.feast_date[:2] in months)
    )
