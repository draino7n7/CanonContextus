#!/usr/bin/env python3
"""
Liturgical Mass specifications and printed-page mappings for the Common of the Saints,
Votive Masses, Marriage Order/Nuptial Mass, Occasional Prayers, and Masses for the Dead
of the pre-1931 Roman Missal (`romanmissaladapt00unknuoft`).

Defines ordered `CommuneVotiveMassSpec` entries for:
- `06_Common-of-the-Saints.json` (`division = "commune"`):
  - BVM Saturday Masses I to V (`pp. 286-293`, leaves `367..374`)
  - Vigil of an Apostle & Common of Apostles (`pp. 293-298`, leaves `374..379`)
  - Common of One Martyr & Many Martyrs + Supplements (`pp. 298-323`, leaves `379..404`)
  - Common of Confessor-Bishop, Doctors, Confessor not a Bishop, Abbots (`pp. 323-338`, leaves `404..419`)
  - Common of Virgins & Holy Women (`pp. 339-349`, leaves `420..431`)
  - Dedication of a Church & Altar (`pp. 350-353`, leaves `431..434`)
  - Common Masses for Many Confessors (`pp. 353a-353e`, leaves `435..439`)
- `07_Votive-Masses-and-Masses-for-the-Dead.json` (`division = "votive"`):
  - Votive Masses general rubrics through Propagation of the Faith (`pp. 354-368j`, leaves `441..465`)
  - Order of Marriage and Marriage Mass Pro Sponsis (`pp. 369-374`, leaves `466..471`)
  - Prayers for Various Purposes / Orationes Diversae 1 to 10 (`pp. 374-377`, leaves `471..474`)
  - Masses for the Dead / Requiem Mass incl. Dies Irae (`pp. 553-563`, leaves `664..674`)
  - The Absolution and Burial Prayers (`pp. 564-565`, leaves `675..676`)
  - All Souls' Day Three Masses (`pp. 565a-565b`, leaves `677..678`)
"""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Dict, List, Optional, Tuple

import missal_tempora_spec
from missal_tempora_spec import LeafSlice


@dataclass(frozen=True)
class CommuneVotiveMassSpec:
    """Metadata and exact source leaf slices for one Common, Votive, Marriage, or Dead entry."""

    mass_id: str
    title: str
    division: str  # "commune" | "votive"
    season: str
    liturgical_color: str
    slices: Tuple[LeafSlice, ...]
    liturgical_rank: Optional[str] = None
    feast_date: Optional[str] = None
    default_preface: Optional[str] = None


COMMUNE_SPECS: Tuple[CommuneVotiveMassSpec, ...] = (
    CommuneVotiveMassSpec(
        mass_id="commune.bvm_advent",
        title="Of the Blessed Virgin Mary: I. From Advent to Christmas (Rorate coeli)",
        division="commune",
        season="advent",
        liturgical_color="White",
        default_preface="roman-missal:ordo.prefaces.10_blessed_virgin",
        slices=(LeafSlice(367, 0, None), LeafSlice(368, 0, None), LeafSlice(369, 0, 960)),
    ),
    CommuneVotiveMassSpec(
        mass_id="commune.bvm_christmas_to_candlemas",
        title="Of the Blessed Virgin Mary: II. From Christmas to Candlemas (Vultum tuum)",
        division="commune",
        season="christmas",
        liturgical_color="White",
        default_preface="roman-missal:ordo.prefaces.10_blessed_virgin",
        slices=(LeafSlice(369, 1000, None), LeafSlice(370, 0, 1340)),
    ),
    CommuneVotiveMassSpec(
        mass_id="commune.bvm_candlemas_to_easter",
        title="Of the Blessed Virgin Mary: III. From Candlemas to Easter (Salve, sancta Parens)",
        division="commune",
        season="lent",
        liturgical_color="White",
        default_preface="roman-missal:ordo.prefaces.10_blessed_virgin",
        slices=(LeafSlice(370, 1340, None),),
    ),
    CommuneVotiveMassSpec(
        mass_id="commune.bvm_easter_to_pentecost",
        title="Of the Blessed Virgin Mary: IV. From Easter to Pentecost (Salve, sancta Parens)",
        division="commune",
        season="easter",
        liturgical_color="White",
        default_preface="roman-missal:ordo.prefaces.10_blessed_virgin",
        slices=(LeafSlice(371, 200, 1890),),
    ),
    CommuneVotiveMassSpec(
        mass_id="commune.bvm_pentecost_to_advent",
        title="Of the Blessed Virgin Mary: V. From Pentecost to Advent (Salve, sancta Parens)",
        division="commune",
        season="after_pentecost",
        liturgical_color="White",
        default_preface="roman-missal:ordo.prefaces.10_blessed_virgin",
        slices=(
            LeafSlice(371, 1890, None),
            LeafSlice(372),
            LeafSlice(373),
            LeafSlice(374, 0, 1250),
        ),
    ),
    CommuneVotiveMassSpec(
        mass_id="commune.vigil_of_apostle",
        title="On the Vigil of an Apostle (Ego autem)",
        division="commune",
        season="commune",
        liturgical_rank="Vigil",
        liturgical_color="Violet",
        default_preface="roman-missal:ordo.prefaces.02_common",
        slices=(LeafSlice(374, 1250, None), LeafSlice(375)),
    ),
    CommuneVotiveMassSpec(
        mass_id="commune.apostles",
        title="Common of Apostles and of Evangelists (Mihi autem)",
        division="commune",
        season="commune",
        liturgical_color="Red",
        default_preface="roman-missal:ordo.prefaces.11_apostles",
        slices=(
            LeafSlice(376),
            LeafSlice(377),
            LeafSlice(378),
            LeafSlice(379, 0, 900),
        ),
    ),
    CommuneVotiveMassSpec(
        mass_id="commune.one_martyr_bishop_1",
        title="Common of One Martyr that is a Bishop: Mass I (Statuit ei Dominus)",
        division="commune",
        season="commune",
        liturgical_color="Red",
        default_preface="roman-missal:ordo.prefaces.02_common",
        slices=(
            LeafSlice(379, 900, None),
            LeafSlice(380),
            LeafSlice(381),
            LeafSlice(382, 0, 490),
        ),
    ),
    CommuneVotiveMassSpec(
        mass_id="commune.one_martyr_bishop_2",
        title="Common of One Martyr that is a Bishop: Mass II (Sacerdotes Dei)",
        division="commune",
        season="commune",
        liturgical_color="Red",
        default_preface="roman-missal:ordo.prefaces.02_common",
        slices=(LeafSlice(382, 490, None), LeafSlice(383, 0, 1885)),
    ),
    CommuneVotiveMassSpec(
        mass_id="commune.one_martyr_not_bishop_1",
        title="Common of One Martyr that is not a Bishop: Mass I (In virtute tua)",
        division="commune",
        season="commune",
        liturgical_color="Red",
        default_preface="roman-missal:ordo.prefaces.02_common",
        slices=(
            LeafSlice(383, 1885, None),
            LeafSlice(384),
            LeafSlice(385, 0, 1580),
        ),
    ),
    CommuneVotiveMassSpec(
        mass_id="commune.one_martyr_not_bishop_2",
        title="Common of One Martyr that is not a Bishop: Mass II (Laetabitur justus)",
        division="commune",
        season="commune",
        liturgical_color="Red",
        default_preface="roman-missal:ordo.prefaces.02_common",
        slices=(
            LeafSlice(385, 1580, None),
            LeafSlice(386),
            LeafSlice(387, 0, 595),
        ),
    ),
    CommuneVotiveMassSpec(
        mass_id="commune.one_martyr_easter",
        title="Common of One Martyr in Easter-time (Protexisti me)",
        division="commune",
        season="easter",
        liturgical_color="White",
        default_preface="roman-missal:ordo.prefaces.07_easter",
        slices=(
            LeafSlice(387, 595, None),
            LeafSlice(388),
            LeafSlice(389, 0, 1240),
        ),
    ),
    CommuneVotiveMassSpec(
        mass_id="commune.many_martyrs_easter",
        title="Common of Many Martyrs in Easter-time (Sancti tui)",
        division="commune",
        season="easter",
        liturgical_color="White",
        default_preface="roman-missal:ordo.prefaces.07_easter",
        slices=(LeafSlice(389, 1240, None), LeafSlice(390, 0, 1510)),
    ),
    CommuneVotiveMassSpec(
        mass_id="commune.many_martyrs_1",
        title="Common of Many Martyrs out of Easter-time: Mass I (Intret in conspectu)",
        division="commune",
        season="commune",
        liturgical_color="Red",
        default_preface="roman-missal:ordo.prefaces.02_common",
        slices=(
            LeafSlice(390, 1510, None),
            LeafSlice(391),
            LeafSlice(392),
            LeafSlice(393, 0, 415),
        ),
    ),
    CommuneVotiveMassSpec(
        mass_id="commune.many_martyrs_2",
        title="Common of Many Martyrs out of Easter-time: Mass II (Sapientiam Sanctorum)",
        division="commune",
        season="commune",
        liturgical_color="Red",
        default_preface="roman-missal:ordo.prefaces.02_common",
        slices=(LeafSlice(393, 415, None), LeafSlice(394, 0, 1830)),
    ),
    CommuneVotiveMassSpec(
        mass_id="commune.many_martyrs_3",
        title="Common of Many Martyrs out of Easter-time: Mass III (Salus autem Justorum)",
        division="commune",
        season="commune",
        liturgical_color="Red",
        default_preface="roman-missal:ordo.prefaces.02_common",
        slices=(
            LeafSlice(394, 1830, None),
            LeafSlice(395),
            LeafSlice(396, 0, 1820),
        ),
    ),
    CommuneVotiveMassSpec(
        mass_id="commune.many_martyrs_supplements",
        title="Other Common Introits, Epistles, Graduals, Gospels, Offertories, and Communions for Feasts of Martyrs",
        division="commune",
        season="commune",
        liturgical_color="Red",
        slices=(
            LeafSlice(396, 1820, None),
            LeafSlice(397),
            LeafSlice(398),
            LeafSlice(399),
            LeafSlice(400),
            LeafSlice(401),
            LeafSlice(402),
            LeafSlice(403),
            LeafSlice(404, 0, 1230),
        ),
    ),
    CommuneVotiveMassSpec(
        mass_id="commune.confessor_bishop_1",
        title="Common of a Confessor that is a Bishop: Mass I (Statuit ei Dominus)",
        division="commune",
        season="commune",
        liturgical_color="White",
        default_preface="roman-missal:ordo.prefaces.02_common",
        slices=(
            LeafSlice(404, 1230, None),
            LeafSlice(405),
            LeafSlice(406, 0, 1720),
        ),
    ),
    CommuneVotiveMassSpec(
        mass_id="commune.confessor_bishop_2",
        title="Common of a Confessor that is a Bishop: Mass II (Sacerdotes tui)",
        division="commune",
        season="commune",
        liturgical_color="White",
        default_preface="roman-missal:ordo.prefaces.02_common",
        slices=(
            LeafSlice(406, 1720, None),
            LeafSlice(407),
            LeafSlice(408, 0, 1665),
        ),
    ),
    CommuneVotiveMassSpec(
        mass_id="commune.doctors",
        title="Common of Doctors (In medio Ecclesiae)",
        division="commune",
        season="commune",
        liturgical_color="White",
        default_preface="roman-missal:ordo.prefaces.02_common",
        slices=(
            LeafSlice(408, 1665, None),
            LeafSlice(409),
            LeafSlice(410),
            LeafSlice(411),
            LeafSlice(412, 0, 1830),
        ),
    ),
    CommuneVotiveMassSpec(
        mass_id="commune.confessor_not_bishop_1",
        title="Common of a Confessor that is not a Bishop: Mass I (Os justi)",
        division="commune",
        season="commune",
        liturgical_color="White",
        default_preface="roman-missal:ordo.prefaces.02_common",
        slices=(
            LeafSlice(412, 1830, None),
            LeafSlice(413),
            LeafSlice(414),
            LeafSlice(415),
            LeafSlice(416, 0, 560),
        ),
    ),
    CommuneVotiveMassSpec(
        mass_id="commune.confessor_not_bishop_2",
        title="Common of a Confessor that is not a Bishop: Mass II (Justus ut palma)",
        division="commune",
        season="commune",
        liturgical_color="White",
        default_preface="roman-missal:ordo.prefaces.02_common",
        slices=(LeafSlice(416, 560, None), LeafSlice(417)),
    ),
    CommuneVotiveMassSpec(
        mass_id="commune.abbots",
        title="Common of Abbots (Os justi)",
        division="commune",
        season="commune",
        liturgical_color="White",
        default_preface="roman-missal:ordo.prefaces.02_common",
        slices=(LeafSlice(418), LeafSlice(419)),
    ),
    CommuneVotiveMassSpec(
        mass_id="commune.virgin_martyr_1",
        title="Common of a Virgin that is a Martyr: Mass I (Loquebar)",
        division="commune",
        season="commune",
        liturgical_color="Red",
        default_preface="roman-missal:ordo.prefaces.02_common",
        slices=(LeafSlice(420), LeafSlice(421), LeafSlice(422, 0, 1750)),
    ),
    CommuneVotiveMassSpec(
        mass_id="commune.virgin_martyr_2",
        title="Common of a Virgin that is a Martyr: Mass II (Me exspectaverunt)",
        division="commune",
        season="commune",
        liturgical_color="Red",
        default_preface="roman-missal:ordo.prefaces.02_common",
        slices=(
            LeafSlice(422, 1750, None),
            LeafSlice(423),
            LeafSlice(424, 0, 1650),
        ),
    ),
    CommuneVotiveMassSpec(
        mass_id="commune.many_virgin_martyrs",
        title="Common of Many Virgins-Martyrs",
        division="commune",
        season="commune",
        liturgical_color="Red",
        default_preface="roman-missal:ordo.prefaces.02_common",
        slices=(LeafSlice(424, 1650, None), LeafSlice(425, 0, 680)),
    ),
    CommuneVotiveMassSpec(
        mass_id="commune.virgin_not_martyr_1",
        title="Common of One Virgin who is not a Martyr: Mass I (Dilexisti)",
        division="commune",
        season="commune",
        liturgical_color="White",
        default_preface="roman-missal:ordo.prefaces.02_common",
        slices=(LeafSlice(425, 680, None), LeafSlice(426)),
    ),
    CommuneVotiveMassSpec(
        mass_id="commune.virgin_not_martyr_2",
        title="Common of One Virgin who is not a Martyr: Mass II (Vultum tuum)",
        division="commune",
        season="commune",
        liturgical_color="White",
        default_preface="roman-missal:ordo.prefaces.02_common",
        slices=(LeafSlice(427), LeafSlice(428, 0, 1750)),
    ),
    CommuneVotiveMassSpec(
        mass_id="commune.holy_woman_martyr_not_virgin",
        title="Common of Holy Women who are Martyrs but not Virgins (Me exspectaverunt)",
        division="commune",
        season="commune",
        liturgical_color="Red",
        default_preface="roman-missal:ordo.prefaces.02_common",
        slices=(LeafSlice(428, 1750, None), LeafSlice(429, 0, 560)),
    ),
    CommuneVotiveMassSpec(
        mass_id="commune.holy_woman_not_martyr",
        title="Common of a Holy Woman neither a Virgin nor a Martyr (Cognovi)",
        division="commune",
        season="commune",
        liturgical_color="White",
        default_preface="roman-missal:ordo.prefaces.02_common",
        slices=(
            LeafSlice(429, 560, None),
            LeafSlice(430),
            LeafSlice(431, 0, 1465),
        ),
    ),
    CommuneVotiveMassSpec(
        mass_id="commune.dedication_of_church_day",
        title="On the Day of the Dedication of a Church and of an Altar",
        division="commune",
        season="commune",
        liturgical_color="White",
        default_preface="roman-missal:ordo.prefaces.02_common",
        slices=(LeafSlice(431, 1465, None), LeafSlice(432, 0, 1345)),
    ),
    CommuneVotiveMassSpec(
        mass_id="commune.dedication_of_church",
        title="On the Anniversary of the Dedication of a Church (Terribilis est)",
        division="commune",
        season="commune",
        liturgical_color="White",
        default_preface="roman-missal:ordo.prefaces.02_common",
        slices=(LeafSlice(432, 1345, None), LeafSlice(433), LeafSlice(434)),
    ),
    CommuneVotiveMassSpec(
        mass_id="commune.many_confessors_bishops",
        title="Common Mass for Many Confessors who are also Bishops (Sacerdotes Sion)",
        division="commune",
        season="commune",
        liturgical_color="White",
        default_preface="roman-missal:ordo.prefaces.02_common",
        slices=(LeafSlice(435), LeafSlice(436), LeafSlice(437, 0, 670)),
    ),
    CommuneVotiveMassSpec(
        mass_id="commune.many_confessors_not_bishops",
        title="Common Mass for Many Confessors not Bishops (Confiteantur tibi)",
        division="commune",
        season="commune",
        liturgical_color="White",
        default_preface="roman-missal:ordo.prefaces.02_common",
        slices=(LeafSlice(437, 670, None), LeafSlice(438), LeafSlice(439)),
    ),
)


VOTIVE_SPECS: Tuple[CommuneVotiveMassSpec, ...] = (
    CommuneVotiveMassSpec(
        mass_id="votive.general_rubrics",
        title="Votive Masses: General Rubrics and Weekly Assignment",
        division="votive",
        season="votive",
        liturgical_color="White",
        slices=(LeafSlice(441, 0, 1280),),
    ),
    CommuneVotiveMassSpec(
        mass_id="votive.blessed_trinity",
        title="Votive Mass of the Blessed Trinity",
        division="votive",
        season="votive",
        liturgical_color="White",
        default_preface="roman-missal:ordo.prefaces.01_trinity",
        slices=(LeafSlice(441, 1280, None), LeafSlice(442, 0, 725)),
    ),
    CommuneVotiveMassSpec(
        mass_id="votive.thanksgiving",
        title="Votive Mass of Thanksgiving",
        division="votive",
        season="votive",
        liturgical_color="White",
        slices=(LeafSlice(442, 725, 1110),),
    ),
    CommuneVotiveMassSpec(
        mass_id="votive.holy_angels",
        title="Votive Mass of the Angels (and of St. Michael)",
        division="votive",
        season="votive",
        liturgical_color="White",
        slices=(LeafSlice(442, 1110, None), LeafSlice(443, 0, 1650)),
    ),
    CommuneVotiveMassSpec(
        mass_id="votive.st_peter_and_paul",
        title="Votive Mass of the Holy Apostles Peter and Paul",
        division="votive",
        season="votive",
        liturgical_color="Red",
        default_preface="roman-missal:ordo.prefaces.11_apostles",
        slices=(LeafSlice(443, 1650, None),),
    ),
    CommuneVotiveMassSpec(
        mass_id="votive.holy_ghost",
        title="Votive Mass of the Holy Ghost",
        division="votive",
        season="votive",
        liturgical_color="Red",
        default_preface="roman-missal:ordo.prefaces.09_pentecost",
        slices=(LeafSlice(444), LeafSlice(445, 0, 565)),
    ),
    CommuneVotiveMassSpec(
        mass_id="votive.blessed_sacrament",
        title="Votive Mass of the Blessed Sacrament of the Eucharist",
        division="votive",
        season="votive",
        liturgical_color="White",
        slices=(LeafSlice(445, 565, 2065),),
    ),
    CommuneVotiveMassSpec(
        mass_id="votive.holy_cross",
        title="Votive Mass of the Holy Cross",
        division="votive",
        season="votive",
        liturgical_color="Red",
        default_preface="roman-missal:ordo.prefaces.06_holy_cross",
        slices=(LeafSlice(445, 2065, None), LeafSlice(446, 0, 1880)),
    ),
    CommuneVotiveMassSpec(
        mass_id="votive.passion",
        title="Votive Mass of the Passion of Our Lord Jesus Christ",
        division="votive",
        season="votive",
        liturgical_color="Red",
        default_preface="roman-missal:ordo.prefaces.06_holy_cross",
        slices=(LeafSlice(446, 1880, None), LeafSlice(447, 0, 900)),
    ),
    CommuneVotiveMassSpec(
        mass_id="votive.saint_mary",
        title="Votive Mass of Saint Mary",
        division="votive",
        season="votive",
        liturgical_color="White",
        default_preface="roman-missal:ordo.prefaces.10_blessed_virgin",
        slices=(LeafSlice(447, 900, 1220),),
    ),
    CommuneVotiveMassSpec(
        mass_id="votive.immaculate_conception",
        title="Votive Mass of the Immaculate Conception of the B. V. Mary",
        division="votive",
        season="votive",
        liturgical_color="White",
        default_preface="roman-missal:ordo.prefaces.10_blessed_virgin",
        slices=(LeafSlice(447, 1220, 1455),),
    ),
    CommuneVotiveMassSpec(
        mass_id="votive.bishop_anniversary",
        title="Votive Mass on the Anniversary of a Bishop's Election or Consecration",
        division="votive",
        season="votive",
        liturgical_color="White",
        slices=(LeafSlice(447, 1455, None),),
    ),
    CommuneVotiveMassSpec(
        mass_id="votive.any_necessity",
        title="Votive Mass in Any Necessity (Salus populi)",
        division="votive",
        season="votive",
        liturgical_color="Violet",
        slices=(LeafSlice(448), LeafSlice(449, 0, 1000)),
    ),
    CommuneVotiveMassSpec(
        mass_id="votive.good_death",
        title="Votive Mass to Ask the Grace of a Good Death (Illumina oculos)",
        division="votive",
        season="votive",
        liturgical_color="Violet",
        slices=(LeafSlice(449, 1000, None), LeafSlice(450), LeafSlice(451, 0, 400)),
    ),
    CommuneVotiveMassSpec(
        mass_id="votive.peace",
        title="Votive Mass for Peace (Da pacem, Domine)",
        division="votive",
        season="votive",
        liturgical_color="Violet",
        slices=(LeafSlice(451, 400, None), LeafSlice(452, 0, 1095)),
    ),
    CommuneVotiveMassSpec(
        mass_id="votive.sick",
        title="Votive Mass for the Sick (Exaudi, Deus)",
        division="votive",
        season="votive",
        liturgical_color="Violet",
        slices=(LeafSlice(452, 1095, None), LeafSlice(453)),
    ),
    CommuneVotiveMassSpec(
        mass_id="votive.pilgrims_travellers",
        title="Votive Mass for Pilgrims or Travellers (Redime me)",
        division="votive",
        season="votive",
        liturgical_color="Violet",
        slices=(LeafSlice(454), LeafSlice(455)),
    ),
    CommuneVotiveMassSpec(
        mass_id="votive.pope_coronation",
        title="Votive Mass on the Day of the Creation and Coronation of a Pope",
        division="votive",
        season="votive",
        liturgical_color="White",
        slices=(LeafSlice(456, 0, 420),),
    ),
    CommuneVotiveMassSpec(
        mass_id="votive.election_of_pope",
        title="Votive Mass for the Election of the Supreme Pontiff (Sede Vacante)",
        division="votive",
        season="votive",
        liturgical_color="Violet",
        slices=(LeafSlice(456, 420, None), LeafSlice(457, 0, 1775)),
    ),
    CommuneVotiveMassSpec(
        mass_id="votive.ending_of_schism",
        title="Votive Mass for the Ending of Schism (Salvos nos fac)",
        division="votive",
        season="votive",
        liturgical_color="Violet",
        slices=(LeafSlice(457, 1775, None), LeafSlice(458), LeafSlice(459, 0, 1680)),
    ),
    CommuneVotiveMassSpec(
        mass_id="votive.remission_of_sins",
        title="Votive Mass to Obtain the Remission of Sins (Misereris omnium)",
        division="votive",
        season="votive",
        liturgical_color="Violet",
        slices=(LeafSlice(459, 1680, None), LeafSlice(460)),
    ),
    CommuneVotiveMassSpec(
        mass_id="votive.against_heathen",
        title="Votive Mass Against the Heathen (Exsurge)",
        division="votive",
        season="votive",
        liturgical_color="Violet",
        slices=(LeafSlice(461), LeafSlice(462, 0, 440)),
    ),
    CommuneVotiveMassSpec(
        mass_id="votive.time_of_war",
        title="Votive Mass in Time of War (Reminiscere)",
        division="votive",
        season="votive",
        liturgical_color="Violet",
        slices=(LeafSlice(462, 440, None), LeafSlice(463, 0, 1490)),
    ),
    CommuneVotiveMassSpec(
        mass_id="votive.mortality_and_pestilence",
        title="Votive Mass in Times of Mortality and Pestilence (Recordare)",
        division="votive",
        season="votive",
        liturgical_color="Violet",
        slices=(LeafSlice(463, 1490, None), LeafSlice(464)),
    ),
    CommuneVotiveMassSpec(
        mass_id="votive.sacred_heart",
        title="Votive Mass of the Most Sacred Heart (Seasonal Chants and Rubrics)",
        division="votive",
        season="votive",
        liturgical_color="White",
        slices=(LeafSlice(465, 0, 1420),),
    ),
    CommuneVotiveMassSpec(
        mass_id="votive.propagation_of_the_faith",
        title="Votive Mass for the Propagation of the Faith",
        division="votive",
        season="votive",
        liturgical_color="Violet",
        slices=(LeafSlice(465, 1420, None),),
    ),
    CommuneVotiveMassSpec(
        mass_id="votive.order_of_marriage",
        title="The Order of Marriage (Exhortation, Vows, and Blessing of the Ring)",
        division="votive",
        season="votive",
        liturgical_color="White",
        slices=(LeafSlice(466), LeafSlice(467), LeafSlice(468, 0, 515)),
    ),
    CommuneVotiveMassSpec(
        mass_id="votive.nuptial_mass",
        title="The Marriage Mass (Pro Sponsis: Deus Israel)",
        division="votive",
        season="votive",
        liturgical_color="White",
        default_preface="roman-missal:ordo.prefaces.02_common",
        slices=(
            LeafSlice(468, 515, None),
            LeafSlice(469),
            LeafSlice(470),
            LeafSlice(471, 0, 1050),
        ),
    ),
    CommuneVotiveMassSpec(
        mass_id="votive.occasional_prayers",
        title="Prayers for Various Purposes (Orationes Diversae, Nos. 1 to 10)",
        division="votive",
        season="votive",
        liturgical_color="Violet",
        slices=(LeafSlice(471, 1050, None), LeafSlice(472), LeafSlice(473), LeafSlice(474)),
    ),
    CommuneVotiveMassSpec(
        mass_id="votive.requiem",
        title="Masses for the Dead (Requiem Mass, Common and Particular Occasions)",
        division="votive",
        season="dead",
        liturgical_color="Black",
        default_preface="roman-missal:ordo.prefaces.13_requiem",
        slices=tuple(LeafSlice(li) for li in range(664, 675)),
    ),
    CommuneVotiveMassSpec(
        mass_id="votive.absolution_for_the_dead",
        title="The Absolution and Burial Prayers after Mass (Libera me and In Paradisum)",
        division="votive",
        season="dead",
        liturgical_color="Black",
        slices=(LeafSlice(675), LeafSlice(676)),
    ),
    CommuneVotiveMassSpec(
        mass_id="votive.all_souls_day",
        title="All Souls' Day (Nov. 2): Commemoration of all the Faithful Departed (Three Masses)",
        division="votive",
        season="dead",
        liturgical_rank="Double",
        liturgical_color="Black",
        feast_date="November 2",
        default_preface="roman-missal:ordo.prefaces.13_requiem",
        slices=(LeafSlice(677), LeafSlice(678)),
    ),
)


EXTENDED_PAGE_TO_LEAF: Dict[str, int] = {
    **missal_tempora_spec.PAGE_TO_LEAF,
    # Common of the Saints: pp. 286..353 -> leaves 367..434; pp. 353a..353e -> leaves 435..439
    **{str(leaf - 81): leaf for leaf in range(367, 435)},
    "353a": 435,
    "353b": 436,
    "353c": 437,
    "353d": 438,
    "353e": 439,
    # Votive Masses: pp. 354..368 -> leaves 441..455; pp. 368a..368j -> leaves 456..465; pp. 369..377 -> 466..474
    **{str(leaf - 87): leaf for leaf in range(441, 456)},
    **{f"368{chr(ord('a') + idx)}": 456 + idx for idx in range(10)},
    **{str(leaf - 97): leaf for leaf in range(466, 475)},
    # Masses for the Dead: pp. 553..565 -> leaves 664..676; All Souls pp. 565a..565b -> leaves 677..678
    **{str(leaf - 111): leaf for leaf in range(664, 677)},
    "565a": 677,
    "565b": 678,
}


ORDO_PREFACE_NUM_TO_NODE: Dict[int, str] = {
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


def resolve_ordo_page_target(page_num: int, context: str = "") -> Optional[str]:
    """Resolve Ordinary of the Mass printed pages (`pp. 5-31`) to canonical `ordo.*` node IDs."""
    low = context.lower()
    pref_m = re.search(r"preface[^.\n]{0,30}\bno\.?\s*(\d{1,2})\b", low)
    if pref_m:
        num = int(pref_m.group(1))
        if num in ORDO_PREFACE_NUM_TO_NODE:
            return ORDO_PREFACE_NUM_TO_NODE[num]
    if "apostles" in low and page_num in {14, 17, 18}:
        return ORDO_PREFACE_NUM_TO_NODE[11]
    if ("holy ghost" in low or "pentecost" in low) and page_num in {17, 18}:
        return ORDO_PREFACE_NUM_TO_NODE[9]
    if page_num in {5, 6, 7} or ("collect" in low and page_num <= 10):
        return "roman-missal:ordo.preparatory.05_additional_collects"
    if page_num in {13, 14} and "preface" not in low:
        return "roman-missal:ordo.offertory.06_additional_secrets"
    if 14 <= page_num <= 18:
        if "common preface" in low or page_num == 15:
            return ORDO_PREFACE_NUM_TO_NODE[2]
        if "trinity" in low or page_num == 14:
            return ORDO_PREFACE_NUM_TO_NODE[1]
        if "easter" in low:
            return ORDO_PREFACE_NUM_TO_NODE[7]
        if "virgin" in low or "b.v.m" in low or "b. v. m" in low or page_num == 17:
            return ORDO_PREFACE_NUM_TO_NODE[10]
        if "cross" in low:
            return ORDO_PREFACE_NUM_TO_NODE[6]
        return ORDO_PREFACE_NUM_TO_NODE[2]
    if page_num in {29, 30} or ("p. com" in low or "post-com" in low or "postcom" in low):
        return "roman-missal:ordo.concluding.01_ablutions_and_additional_postcommunions"
    if page_num == 31:
        if "beginning" in low or "gospel" in low:
            return "roman-missal:ordo.concluding.03_last_gospel"
        return "roman-missal:ordo.concluding.02_ite_missa_est_placeat_and_blessing"
    return None


def resolve_commune_votive_page_to_mass(page_key: str, context: str = "") -> Optional[str]:
    """Return the primary `commune.*` or `votive.*` mass_id located on a printed book page key."""
    norm = page_key.lower().replace(".", "").replace(" ", "")
    leaf = EXTENDED_PAGE_TO_LEAF.get(norm)
    if leaf is None:
        return None
    candidates: List[Tuple[int, CommuneVotiveMassSpec]] = []
    for spec in (*COMMUNE_SPECS, *VOTIVE_SPECS):
        for sl in spec.slices:
            if sl.leaf == leaf:
                y_hi = sl.y_max if sl.y_max is not None else 2404
                span = max(0, y_hi - sl.y_min)
                candidates.append((span, spec))
    if not candidates:
        return None
    low = context.lower()
    for _span, spec in sorted(candidates, key=lambda x: x[0], reverse=True):
        if "mass ii" in low and "mass ii" in spec.title.lower():
            return spec.mass_id
        if "mass v" in low and " v." in spec.title.lower():
            return spec.mass_id
        if "saint mary" in low and spec.mass_id == "votive.saint_mary":
            return spec.mass_id
        if "sacrament" in low and spec.mass_id == "votive.blessed_sacrament":
            return spec.mass_id
        if "dead" in low and spec.mass_id == "votive.requiem":
            return spec.mass_id
        if "marriage" in low or "wedding" in low:
            if spec.mass_id == "votive.nuptial_mass":
                return spec.mass_id
    return max(candidates, key=lambda item: item[0])[1].mass_id
