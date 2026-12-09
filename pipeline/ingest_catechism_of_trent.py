#!/usr/bin/env python3
"""
Deterministic Zero-Dependency 1923 Catechism of the Council of Trent Encoder.

Ingests strictly the verified pre-1931 public-domain 1923 First Edition English
translation by Rev. John A. McHugh, O.P., and Rev. Charles J. Callan, O.P.,
published by Joseph F. Wagner, Inc. (New York) and B. Herder (London), 1923
(Imprimatur: Patrick Cardinal Hayes, Archbishop of New York, January 3, 1923;
Nihil Obstat: Arthur J. Scanlan, S.T.D.):
  - Internet Archive item: https://archive.org/details/catechismofcounc0000jose
  - hOCR archive: https://archive.org/download/catechismofcounc0000jose/catechismofcounc0000jose_chocr.html.gz

Enforces pre-1931 provenance headers before ingestion (rejecting post-1930
revised editions or 1934+ copyright reprints), extracts clean UTF-8 prose,
structural headings/breadcrumbs, and translator/source footnotes, and parses
Vulgate Scripture citations via `pipeline/citations/` verified against the
ingested 1899 Douay-Rheims Bible (`corpus/works/douay-rheims/`).

Produces:
  - corpus/works/catechism-of-trent/manifest.json
  - corpus/works/catechism-of-trent/00_Introductory.json
  - corpus/works/catechism-of-trent/01_Part-1_The-Creed.json
  - corpus/works/catechism-of-trent/02_Part-2_The-Sacraments.json
  - corpus/works/catechism-of-trent/03_Part-3_The-Commandments.json
  - corpus/works/catechism-of-trent/04_Part-4_Prayer.json
  - Updates corpus/catalog.json

All scripts use only the Python 3.11+ standard library and are dedicated to the
public domain under The Unlicense.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
import gzip
import html as htmllib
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

WORK_SLUG = "catechism-of-trent"
WORK_TITLE = "Catechism of the Council of Trent (1923)"
TEXT_STATUS = "public_domain"
SCHEMA_VERSION = "1.0.0"

IA_DETAILS_URL = "https://archive.org/details/catechismofcounc0000jose"
IA_CHOCR_URL = (
    "https://archive.org/download/catechismofcounc0000jose/"
    "catechismofcounc0000jose_chocr.html.gz"
)
IA_PAGE_NUMBERS_URL = (
    "https://archive.org/download/catechismofcounc0000jose/"
    "catechismofcounc0000jose_page_numbers.json"
)
USER_AGENT = "CanonContextus-Ingest/1.0 (+https://canoncontextus.org)"

XHEIGHT_CHARS = frozenset("acemnorsuvwxz")

DIVISION_FILES: Dict[int, Tuple[str, str]] = {
    0: ("00_Introductory.json", "Introductory"),
    1: ("01_Part-1_The-Creed.json", "Part I: The Creed"),
    2: ("02_Part-2_The-Sacraments.json", "Part II: The Sacraments"),
    3: ("03_Part-3_The-Commandments.json", "Part III: The Commandments"),
    4: ("04_Part-4_Prayer.json", "Part IV: Prayer"),
}


@dataclass(frozen=True)
class ChapterSpec:
    """Deterministic leaf boundaries and canonical chapter metadata for the 1923 edition."""

    start_leaf: int
    end_leaf: int
    part: int
    chapter: int
    part_title: str
    chapter_title: str
    chapter_quote: Optional[str] = None


CHAPTER_SPECS: Tuple[ChapterSpec, ...] = (
    ChapterSpec(67, 77, 0, 1, "Introductory", "Introductory"),
    ChapterSpec(77, 80, 1, 1, "Part I: The Creed", "Faith and the Creed in General"),
    ChapterSpec(
        80, 97, 1, 2, "Part I: The Creed",
        'Article I: "I Believe in God, the Father Almighty, Creator of Heaven and Earth"',
        '"I believe in God, the Father Almighty, Creator of heaven and earth."',
    ),
    ChapterSpec(
        97, 107, 1, 3, "Part I: The Creed",
        'Article II: "And in Jesus Christ, His Only Son, Our Lord"',
        '"And in Jesus Christ, His only Son, our Lord."',
    ),
    ChapterSpec(
        107, 116, 1, 4, "Part I: The Creed",
        'Article III: "Who Was Conceived by the Holy Ghost, Born of the Virgin Mary"',
        '"Who was conceived by the Holy Ghost, born of the Virgin Mary."',
    ),
    ChapterSpec(
        116, 128, 1, 5, "Part I: The Creed",
        'Article IV: "Suffered under Pontius Pilate, Was Crucified, Dead, and Buried"',
        '"Suffered under Pontius Pilate, was crucified, dead, and buried."',
    ),
    ChapterSpec(
        128, 139, 1, 6, "Part I: The Creed",
        'Article V: "He Descended into Hell, the Third Day He Rose Again from the Dead"',
        '"He descended into hell, the third day He rose again from the dead."',
    ),
    ChapterSpec(
        139, 146, 1, 7, "Part I: The Creed",
        'Article VI: "He Ascended into Heaven, Sitteth at the Right Hand of God the Father Almighty"',
        '"He ascended into heaven, sitteth at the right hand of God the Father Almighty."',
    ),
    ChapterSpec(
        146, 154, 1, 8, "Part I: The Creed",
        'Article VII: "From Thence He Shall Come to Judge the Living and the Dead"',
        '"From thence He shall come to judge the living and the dead."',
    ),
    ChapterSpec(
        154, 162, 1, 9, "Part I: The Creed",
        'Article VIII: "I Believe in the Holy Ghost"',
        '"I believe in the Holy Ghost."',
    ),
    ChapterSpec(
        162, 179, 1, 10, "Part I: The Creed",
        'Article IX: "I Believe in the Holy Catholic Church; the Communion of Saints"',
        '"I believe in the Holy Catholic Church; the communion of saints."',
    ),
    ChapterSpec(
        179, 186, 1, 11, "Part I: The Creed",
        'Article X: "The Forgiveness of Sins"',
        '"The forgiveness of sins."',
    ),
    ChapterSpec(
        186, 198, 1, 12, "Part I: The Creed",
        'Article XI: "The Resurrection of the Body"',
        '"The resurrection of the body."',
    ),
    ChapterSpec(
        198, 207, 1, 13, "Part I: The Creed",
        'Article XII: "Life Everlasting"',
        '"Life everlasting."',
    ),
    ChapterSpec(207, 227, 2, 1, "Part II: The Sacraments", "The Sacraments in General"),
    ChapterSpec(227, 265, 2, 2, "Part II: The Sacraments", "The Sacrament of Baptism"),
    ChapterSpec(265, 279, 2, 3, "Part II: The Sacraments", "The Sacrament of Confirmation"),
    ChapterSpec(279, 327, 2, 4, "Part II: The Sacraments", "The Sacrament of the Eucharist"),
    ChapterSpec(327, 373, 2, 5, "Part II: The Sacraments", "The Sacrament of Penance"),
    ChapterSpec(373, 383, 2, 6, "Part II: The Sacraments", "The Sacrament of Extreme Unction"),
    ChapterSpec(383, 404, 2, 7, "Part II: The Sacraments", "The Sacrament of Holy Orders"),
    ChapterSpec(404, 422, 2, 8, "Part II: The Sacraments", "The Sacrament of Matrimony"),
    ChapterSpec(423, 432, 3, 1, "Part III: The Commandments", "The Decalogue in General"),
    ChapterSpec(
        432, 448, 3, 2, "Part III: The Commandments",
        "The First Commandment",
        '"I am the Lord thy God, who brought thee out of the land of Egypt, out of the house of bondage. Thou shalt not have strange gods before me. Thou shalt not make to thyself a graven thing, nor the likeness of any thing that is in heaven above, or in the earth beneath, nor of those things that are in the waters under the earth. Thou shalt not adore them, nor serve them. I am the Lord thy God, mighty, jealous, visiting the iniquity of the fathers upon the children, to the third and fourth generation of them that hate me, and showing mercy unto thousands of them that love me, and keep my commandments."',
    ),
    ChapterSpec(
        448, 462, 3, 3, "Part III: The Commandments",
        "The Second Commandment",
        '"Thou shalt not take the name of the Lord thy God in vain."',
    ),
    ChapterSpec(
        462, 474, 3, 4, "Part III: The Commandments",
        "The Third Commandment",
        '"Remember that thou keep holy the sabbath day. Six days shalt thou labour, and do all thy works; but on the seventh day is the sabbath of the Lord thy God; thou shalt do no work on it, neither thou nor thy son, nor thy daughter, nor thy man-servant, nor thy maid-servant, nor thy beast, nor the stranger that is within thy gates. For in six days the Lord made heaven and earth, and the sea, and all things that are in them, and rested on the seventh day; wherefore the Lord blessed the seventh day and sanctified it."',
    ),
    ChapterSpec(
        474, 486, 3, 5, "Part III: The Commandments",
        "The Fourth Commandment",
        '"Honour thy father and thy mother, that thou mayest be long-lived upon the land which the Lord thy God will give thee."',
    ),
    ChapterSpec(
        486, 497, 3, 6, "Part III: The Commandments",
        "The Fifth Commandment",
        '"Thou shalt not kill."',
    ),
    ChapterSpec(
        497, 506, 3, 7, "Part III: The Commandments",
        "The Sixth Commandment",
        '"Thou shalt not commit adultery."',
    ),
    ChapterSpec(
        506, 520, 3, 8, "Part III: The Commandments",
        "The Seventh Commandment",
        '"Thou shalt not steal."',
    ),
    ChapterSpec(
        520, 532, 3, 9, "Part III: The Commandments",
        "The Eighth Commandment",
        '"Thou shalt not bear false witness against thy neighbour."',
    ),
    ChapterSpec(
        532, 542, 3, 10, "Part III: The Commandments",
        "The Ninth and Tenth Commandments",
        '"Thou shalt not covet thy neighbour\'s house: neither shalt thou desire his wife, nor his servant, nor his hand-maid, nor his ox, nor his ass, nor anything that is his."',
    ),
    ChapterSpec(543, 567, 4, 1, "Part IV: Prayer", "Prayer in General"),
    ChapterSpec(
        567, 579, 4, 2, "Part IV: Prayer",
        'Opening Words of the Lord\'s Prayer: "Our Father Who Art in Heaven"',
        '"Our Father who art in heaven."',
    ),
    ChapterSpec(
        579, 585, 4, 3, "Part IV: Prayer",
        'First Petition: "Hallowed Be Thy Name"',
        '"Hallowed be thy name."',
    ),
    ChapterSpec(
        585, 595, 4, 4, "Part IV: Prayer",
        'Second Petition: "Thy Kingdom Come"',
        '"Thy kingdom come."',
    ),
    ChapterSpec(
        595, 606, 4, 5, "Part IV: Prayer",
        'Third Petition: "Thy Will Be Done"',
        '"Thy will be done."',
    ),
    ChapterSpec(
        606, 618, 4, 6, "Part IV: Prayer",
        'Fourth Petition: "Give Us This Day Our Daily Bread"',
        '"Give us this day our daily bread."',
    ),
    ChapterSpec(
        618, 631, 4, 7, "Part IV: Prayer",
        'Fifth Petition: "And Forgive Us Our Debts, as We Forgive Our Debtors"',
        '"And forgive us our debts, as we forgive our debtors."',
    ),
    ChapterSpec(
        631, 643, 4, 8, "Part IV: Prayer",
        'Sixth Petition: "And Lead Us Not into Temptation"',
        '"And lead us not into temptation."',
    ),
    ChapterSpec(
        643, 651, 4, 9, "Part IV: Prayer",
        'Seventh Petition: "But Deliver Us from Evil"',
        '"But deliver us from evil."',
    ),
    ChapterSpec(
        651, 656, 4, 10, "Part IV: Prayer",
        'The Seal of the Lord\'s Prayer: "Amen"',
        '"Amen."',
    ),
)

MINOR_TITLE_WORDS = frozenset(
    {
        "a", "an", "and", "as", "at", "by", "for", "from", "in",
        "into", "is", "nor", "of", "on", "or", "the", "to", "unto",
        "upon", "with",
    }
)

# Genuine hyphenated compounds split across line breaks in 1923 McHugh & Callan prose
HYPHEN_COMPOUND_PREFIXES = frozenset(
    {
        "all", "co", "every", "ex", "fellow", "first", "full", "god",
        "half", "ill", "non", "one", "over", "self", "so", "well",
    }
)
HYPHEN_COMPOUND_WORDS = frozenset(
    {
        "all-wise", "every-day", "fellow-citizens", "fellow-creatures",
        "fellow-men", "fellow-servants", "first-begotten", "first-born",
        "first-fruits", "in-law", "marriage-tie", "non-catholic",
        "one-fourth", "self-denial", "self-love", "so-called",
        "son-in-law", "well-known",
    }
)

# Verified OCR word replacements in body prose from the 1923 scan (verified against
# the 1923 plates and context; zero modern copyright changes).
BODY_WORD_OCR_FIXES: Tuple[Tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\b1s\b"), "is"),
    (re.compile(r"\bts\b"), "is"),
    (re.compile(r"\btt\b"), "it"),
    (re.compile(r"\bJt\b"), "It"),
    (re.compile(r"\bMis\b"), "His"),
    (re.compile(r"\bmis\b"), "his"),
    (re.compile(r"\bwrth\b"), "with"),
    (re.compile(r"\ba8\b"), "as"),
    (re.compile(r"\bappropenicGt\b"), "appropriately"),
    (re.compile(r"\bwith wack\b"), "with which"),
    (re.compile(r"\b1 Fearne\b"), "I fear?"),
    (re.compile(r"\bthe ‘?Selats\b"), "the Saints"),
    (re.compile(r"\bnot as a naw\b"), "not as a man"),
    (re.compile(r"\bwipteth\b"), "tempteth"),
    (re.compile(r"\b-mame\b"), "name"),
    (re.compile(r"\bofiothers\b"), "of others"),
    (re.compile(r"\btothe\b"), "to the"),
    (re.compile(r"\bour’Lord\b"), "our Lord"),
    (re.compile(r"\bis not Hales that\b"), "is not unjust, that"),
    (re.compile(r"\bwe have distady said\b"), "we have distinctly said"),
    (re.compile(r"\bwmpassibility\b"), "impassibility"),
    (re.compile(r"\bwmpressed\b"), "impressed"),
    (re.compile(r"\bwuncondemned\b"), "uncondemned"),
    (re.compile(r"\bwos\b"), "was"),
    (re.compile(r"\btumes\b"), "times"),
    (re.compile(r"\bhumself\b"), "himself"),
    (re.compile(r"\bviches\b"), "riches"),
    (re.compile(r"\bplaims\b"), "plains"),
    (re.compile(r"\bSpint\b"), "Spirit"),
    (re.compile(r"\bat Faster\b"), "at Easter"),
    (re.compile(r"\bimsensible\b"), "insensible"),
    (re.compile(r"\bimstruction\b"), "instruction"),
    (re.compile(r"\bSsatisfaction\b"), "satisfaction"),
    (re.compile(r"\byeason\b"), "reason"),
    (re.compile(r"\binto heil\b"), "into hell"),
    (re.compile(r"\bovr Lord\b"), "our Lord"),
    (re.compile(r"\bcircuumspection\b"), "circumspection"),
    (re.compile(r"\bone fath\b"), "one faith"),
    (re.compile(r"\bimiquity\b"), "iniquity"),
    (re.compile(r"\bbehe!d\b"), "behold"),
    (re.compile(r"\bhwving\b"), "living"),
    (re.compile(r"\bstich\b"), "such"),
    (re.compile(r"\bcommuitteth\b"), "committeth"),
    (re.compile(r"\bafflcteth\b"), "afflicteth"),
    (re.compile(r"\bntimerous\b"), "numerous"),
    (re.compile(r"\bthe Kather\b"), "the Father"),
    (re.compile(r"\bceztain\b"), "certain"),
    (re.compile(r"\blkewnse\b"), "likewise"),
    (re.compile(r"\bthe:-Jews\b"), "the Jews"),
    (re.compile(r"\barisén\b"), "arisen"),
    (re.compile(r"\bimn\b"), "him"),
    (re.compile(r"\b_ner\b"), "ner"),
    (re.compile(r"\bof-\s+being\b"), "of being"),
    (re.compile(r"\b([JT])\s+am the Lord\b"), "I am the Lord"),
    (re.compile(r"\bamong\.\s+you,"), "among you,"),
    (re.compile(r"\bfree,\s*from\b"), "free from"),
    (re.compile(r"\bwish\.\s+to\b"), "wish to"),
    (re.compile(r"\bgravity\.\s+and\b"), "gravity and"),
)

# Verified leaf-level footnote OCR repairs from the 1923 plates (matching the exact
# Scripture / Patristic / Summa references printed on those pages).
LEAF_FOOTNOTE_REPAIRS: Dict[int, Tuple[Tuple[str, str], ...]] = {
    68: (
        (r"\$2°Pet\.\s*1,\s*97,", "2 Pet. i. 17."),
        (r'"Is,\s*xlix\.\s*6\.\s*XT\s*uke\s*x\.\s*16\.', "Isa. xlix. 6. Luke x. 16."),
    ),
    75: ((r"se\s+Woltin\./\s*18,?", "2 Tim. iv. 2."),),
    78: ((r"W2\\\s*Com,\s*Maly:\s*lv\.\s*2:", "2 Cor. iii. 5."),),
    81: ((r"\*Thid\.", "Ibid."), (r"2s,\s*cxyv\.\s*10\.", "Ps. cxv. 10.")),
    84: (
        (r"Ps\.\s*xivii\.\s*11", "Ps. cxlvii. 11."),
        (r"Heb\.\s*dy\.\s*13\.\s*Ds\.\s*cxliy\.\s*16\.", "Heb. iv. 13. Ps. cxliv. 16."),
    ),
    94: (
        (r"Ps,\s*Cli\.\s*£20\.", "Ps. cii. 20."),
        (r"@2\s*Pet\.\s*aid\.", "2 Pet. ii. 4."),
    ),
    102: ((r"PR\s+siicici\s+ad,\s*Luke\s+is\s+32,33:", "Ps. cix. 4. Luke i. 32, 33."),),
    115: ((r"ate\s+Cor\s+11,17\.", "1 Cor. ii. 7."),),
    118: ((r"“1\.\s*Gorei\s*20", "1 Cor. ii. 8."),),
    127: ((r"Gal\s*e113;", "Gal. iii. 13."),),
    131: ((r":\s*xf\s*‘\s*i\s*:\s*oa\.\s*", ""), (r"‘Coli\s*a8,\s*-\s*eager", "Col. i. 13.")),
    136: (
        (r"ST\s+Pet\s+deg\s+sds", "1 Pet. i. 3, 4."),
        (r"4\.\s*Gor\.\s*XV\.\s*21\.", "1 Cor. xv. 21."),
    ),
    143: (
        (r"4s\s+wept\s*;\s*a\s*‘\s*", ""),
        (r"mie\s+ie\s+24,\s*De\s+lade\s+Sah\s+Pita\s+xine\s*@", "Ps. cix. 1. 1 Pet. iii. 22."),
    ),
    157: (
        (r"or\s+Corn\s+1,713\.\s*%y\s+John\s+v\.\s+7\.\s*IST\s+COL:\s*sVic\s*10\)", "1 Cor. i. 13. 1 John v. 7. 1 Cor. vi. 19."),
        (r"as\s+A\s+MESS\s+11\.\s*Lenya\s+COL\s+atl\)\s*Ofek\s+Cor\.\s*ii\.\s*10\.", "1 Cor. vi. 11. 2 Cor. iii. 6. 1 Cor. ii. 10."),
        (r"42\s+Pets\s+As\.\s*21\.\s*Wis\.\s+1\.57;", "2 Pet. i. 21. Wis. i. 7."),
    ),
    168: ((r"i\s+on\s+ms\s*:", ""), (r"“Eph\s+i\s+5\s+“Eph\s+28\s+23", "Eph. iv. 5. Eph. i. 22, 23.")),
    190: ((r"Aa\s+Corey\s+22,\s*2\s*John\s+v\.\s*20\.", "1 Cor. xv. 22. John v. 29."),),
    191: ((r"#2,\s*Cor,\s*\.v\.,10,", "2 Cor. v. 10."),),
    206: ((r"wy\s+COrnix\.50:", "2 Cor. ix. 6."),),
    217: ((r"Eph\.\s*y\.\s*25,\s*20\.", "Eph. v. 25, 26."),),
    224: (
        (r"oe\s+iii,\s*16;", "Matt. iii. 16;"),
        (r"cts\s+ii,\s*2,\s*3\.\s*al\.\s*iv\.\s*9\.", "Acts ii. 2, 3. Gal. iv. 9."),
    ),
    240: ((r"wit:\s*Pet\.\s*2", "1 Pet. ii. 2."),),
    246: ((r"Acts\s+vill,\s*38;", "Acts viii. 38;"),),
    281: (
        (r"SPS\.\s*Cx!\s*3\.\s*Tay\s+Cor,\s*x16;", "Ps. cx. 3. 1 Cor. x. 16."),
        (r'\*"\)\s*Cor;\s*xi,\s*20,', "1 Cor. xi. 20."),
    ),
    284: ((r"aul\s+COL\.\.a1\s+20s", "Col. i. 20."),),
    291: ((r"Luke\s+xii\.\s*20", "Luke xxii. 20"), (r"=Tuke\s+xxii\.\s*20", "Luke xxii. 20")),
    294: ((r"John\s+xvii\.\s*o\.", "John xvii. 9."),),
    296: ((r"“1:\s*Cor\s+16:", "1 Cor. x. 16."),),
    311: ((r'"1\s+Cot\.\s*1:20;', "1 Cor. xi. 29."), (r"Bain\s+Core\)\s*xi\s+20\.", "1 Cor. xi. 29.")),
    315: ((r"\*\s*Exod\.\s*XVis\s*21,\s*22,4,", "Exod. xvi. 21, 22."),),
    404: ((r"\*1\s+Cor,\s*ving\.\s*-\*h\.\s*Corevil\.\s*27;", "1 Cor. vii. 9. 1 Cor. vii. 27."),),
    432: ((r"(?:2\s+)?Ps\.\s*ei:?", "Ps. xciv. 7."),),
    436: ((r"\*\s*Dan:\s*x14:", "Dan. x. 13."),),
    452: ((r"\*2Corchiat", "2 Cor. i. 23."),),
    461: ((r"Matt\.\s*xii\.\s*206\.", "Matt. xii. 36."),),
    469: ((r"%\s*Thess\.\s*iv\.\s*II,", "1 Thess. iv. 11."),),
    480: ((r"er\s+Dime\s+v\.37,", "Matt. v. 37."),),
    482: (
        (r"Ps,\s*cxix\.\s*Y;\s*#1\s+Tim\s+Wes\.", "Ps. cxix. 7. 1 Tim. iv. 8."),
        (r"Psexixa:s:\s*Phil\s+ahr\s*#2\s+Cor\s+svi2:", "Ps. cxix. 5. Phil. i. 23. 2 Cor. v. 2."),
    ),
    487: ((r"\*\s*Ps:\s*¢\.\s*8:", "Ps. c. 8."),),
    499: (
        (r"Pin\s+Core\s+Ve\s+0:\s*PE\s+pn,\s*Vv\.\s*3\.\s*41\s*Core\s+Vi\.\s*9;", "1 Cor. v. 9. Eph. v. 3. 1 Cor. vi. 9;"),
    ),
    500: ((r"2\.\s*Cor\s+viited\s+ce\s+Corevaralo:", "2 Cor. vii. 1. 1 Thess. iv. 3."),),
    501: ((r"71\s+Cor\.\s*vi\.\s*15,\s*TO", "1 Cor. vi. 15, 19."),),
    507: ((r"22\)\s*Cor=vicel0,", "1 Cor. vi. 10."),),
    515: (
        (r"\*\s*Luke\s+xvi\.\s*0\.\s*\}\s*Lake\s+\(vie\s*35\.07\s*i\s+S\.\s*Cxt\.S\.\.\s*“2\s*Thess,\s*/iii\.\)7\.", "Luke xvi. 9. Luke vi. 35. Ps. cxi. 5. 2 Thess. iii. 7."),
    ),
    525: ((r"sac\s+v\.20:\s*™\s*Ps\.\s*clx\.\s*5\.", "Isa. v. 20. Ps. cxl. 5."),),
    550: ((r'"Ps\.\s*xliny\s+1s:', "Ps. xlix. 15."),),
    554: ((r"Sy\s+Tim\.\s*ii\.\s*\*\s*Gol,\s*iv\.'3\.", "1 Tim. ii. 1, 2. Col. iv. 3."),),
    558: ((r"©\s*Ps\.\s*nln\.\s*1S;", "Ps. xlix. 15."),),
    562: (
        (r"“An\s+Jonni\s+iS:", "1 John v. 14."),
        (r"OI\s+Pagid", "Ps. cxliv. 18."),
        (r"SEeb\.\.\s*say\.", "Heb. vii. 25."),
        (r"Tuk\s+ii", "Luke xi. 9."),
        (r"5\s*\|\s*€\s*XVii\.\s*5\.", "Mark xi. 24."),
    ),
    572: ((r"John\s+1\.012\.283;", "John i. 12, 13;"),),
    613: ((r"“VY\s+uke\s+iv\.\s*1\.", "Luke iv. 6."), (r"™1z\s+Tim\.\s*vi\.\s*17\.", "1 Tim. vi. 17.")),
    620: (
        (r"‘\s*3\s*;\s*S\s+be\s*", ""),
        (r"a\s+of\s+Trent:\s*Seaman\s+De\s+hate\s+Scene", "a Council of Trent: Sess. vi. De Just. c. 16."),
    ),
    624: ((r"PD\s+Stolecvainnse", "Matt. xviii. 23."),),
    625: ((r"psi\s+cx\s+4\.", "Ps. cxl. 4."),),
    629: ((r"ers\s+i\s+8\.\s*PSN\.\s*7,\s*st", "1 John i. 8. Ps. l. 7."),),
    631: ((r"12\s+Pet\.\s*ii\.\s*21\.", "2 Pet. ii. 21."),),
    642: ((r"#\s*Apoc\.\s*Sele\s*TO\s+Apoc,\s*xvii\.\s*14\.", "Apoc. xii. 10, 11. Apoc. xvii. 14."),),
    647: ((r"2\s+Cor\.\s*Xi1\.\s*17\.", "2 Cor. xii. 7."),),
    652: (
        (r"ORS\s+Xx:\s*Ae\s*", "Ps. xx. 4. "),
        (r"APS\)\s*aw\.", "Ps. v. 5."),
        (r"Ps\.\s*xaxiil\.\s*0;", "Ps. xxxiii. 9."),
    ),
}

_HTML_TAG_RE = re.compile(r"<[A-Za-z/][^>]*>")
_USFM_MARKER_RE = re.compile(r"\\[A-Za-z0-9+*_-]+")
_FN_CUES_RE = re.compile(
    r"(?:Summa\s+Theol|Catholic\s+Encycl|Code\s+of\s+Canon|Theol\.\s+Mor|De\s+Civ|Gratian|Decret|Sess\.|Roman\s+Missal|"
    r"Council\s+of\s+Trent|Conc\.\s*(?:of\s+)?Trent|De\s+fide|Ad\.\s*Pop\.\s*Antioch|"
    r"^\s*[*°®™©†‡“”\"'a-f1-9.]{1,4}\s*(?:On |See |For |Cf\.|Ibid|Thid|In |De )"
    r"|(?:^|\s)[*°®™©“”\"'a-f1-9]{0,3}\s*(?:(?:1|2|3|4)\s+)?(?:Gen|Exod|Lev|Ley|Num|Deut|Josue|Judg|Ruth|Kings|Paralip|Esd|Tob|Judith|Esth|Job|Ps|Psa|Prov|Proy|Eccl|Cant|Wis|Is|Isa|Jer|Lam|Bar|Ez|Ezech|Dan|Os|Joel|Amos|Abd|Jon|Mich|Nah|Hab|Soph|Agg|Zach|Mal|Mach|Matt|Mait|Mark|Luke|Tuke|Lake|John|Joun|Acts|Rom|Cor|Gor|Gal|Eph|Phil|Philipp|Col|Gol|Thess|Tim|Tit|Philem|Heb|James|Jas|Pet|Jude|Apoc|Apoe)[.,]?\s+[ivxlcdmIVXLCDM0-9]+"
    r"|(?:^|\s)[“”\"'*°®™©†‡]+\s*(?:Eph|Col|Gal|Phil|Heb|Rom|Ps)\s+[ivxlcdm0-9]+)",
)


@dataclass
class HocrLine:
    """Single OCR line parsed from hOCR with layout geometry."""

    x0: int
    y0: int
    x1: int
    y1: int
    xs: float
    xh: int
    pw: int
    raw_txt: str
    cinfo_words: List[List[Tuple[int, int, int, int, float, str]]]


@dataclass
class ParsedParagraph:
    """Single numbered paragraph node extracted for a chapter."""

    part: int
    chapter: int
    paragraph: int
    part_title: str
    chapter_title: str
    section_title: Optional[str]
    breadcrumb: str
    text: str
    page_indices: List[int] = field(default_factory=list)
    superscript_counts: Dict[int, int] = field(default_factory=dict)
    footnotes: List[str] = field(default_factory=list)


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
    aliases: Sequence[str] = (),
) -> Path:
    """Locate cached source file under `source_dir` or download it when missing."""
    candidates: List[Path] = []
    for name in (filename, *aliases):
        candidates.append(source_dir / WORK_SLUG / name)
        candidates.append(source_dir / name)
    for cand in candidates:
        if cand.exists() and cand.stat().st_size > 0:
            return cand

    dest = source_dir / WORK_SLUG / filename
    if skip_download:
        raise FileNotFoundError(
            f"Missing cached source file {dest} (also checked {candidates[1]}) and --skip-download is set."
        )
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = resp.read()
    dest.write_bytes(data)
    return dest


def format_heading_title(raw_title: str) -> str:
    """Convert an ALL-CAPS or Title-Case subheading into clean readable Title Case."""
    cleaned = re.sub(r"\s+", " ", raw_title.strip())
    cleaned = cleaned.replace("“", '"').replace("”", '"').replace("‘", "'").replace("’", "'")
    cleaned = cleaned.replace("\u2014", ", ").replace("\u2013", "-")
    cleaned = re.sub(r"^['\"]?([a-z]+)\s+([^A-Za-z0-9]*)([A-Z])", lambda m: m.group(0), cleaned)
    # Fix common OCR typos inside headings
    cleaned = cleaned.replace("OFTHE", "OF THE").replace("OCF THE", "OF THE")
    cleaned = cleaned.replace("WILE", "WILL").replace("ries ie NEED", "NEED")
    cleaned = re.sub(r'^"?[TJ]\s+am the Lord', lambda m: m.group(0).replace("T ", "I ").replace("J ", "I "), cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if not cleaned.isupper():
        return cleaned

    words = cleaned.split(" ")
    out: List[str] = []
    for idx, word in enumerate(words):
        prefix_q = ""
        suffix_q = ""
        core = word
        while core and core[0] in '"(\'':
            prefix_q += core[0]
            core = core[1:]
        while core and core[-1] in '").,:;!?\'':
            suffix_q = core[-1] + suffix_q
            core = core[:-1]
        if not core:
            out.append(word)
            continue
        low = core.lower()
        prev_ended_colon = idx > 0 and out[-1].endswith(":")
        if idx > 0 and not prev_ended_colon and not prefix_q and low in MINOR_TITLE_WORDS:
            formatted = low
        elif "'" in low:
            head, tail = low.split("'", 1)
            formatted = f"{head.capitalize()}'{tail}"
        elif "-" in low:
            formatted = "-".join(p.capitalize() for p in low.split("-"))
        else:
            formatted = low.capitalize()
        out.append(f"{prefix_q}{formatted}{suffix_q}")
    return " ".join(out)


def normalize_quotes_and_dashes(text: str) -> str:
    """Normalize curly typography to clean ASCII quotes/apostrophes and spaces."""
    s = text.replace("“", '"').replace("”", '"').replace("‘", "'").replace("’", "'")
    s = re.sub(r"\s*--\s*", ", ", s)
    s = s.replace("\u2014", ", ").replace("\u2013", "-")
    s = re.sub(r"\s+", " ", s).strip()
    return s


def verify_pre1931_source_header(raw_pages: Sequence[str]) -> None:
    """
    Inspect front-matter pages of the hOCR stream to guarantee we are ingesting the
    verified 1923 First Edition (pre-1931 public domain) and never a 1934+ reprint.
    """
    front_chunks: List[str] = []
    for phtml in raw_pages[:15]:
        words = [
            htmllib.unescape(m.group(1))
            for m in re.finditer(r'<span class="ocrx_cinfo"[^>]*>([^<]*)</span>', phtml)
        ]
        # Re-read per-word spans for readable verification
        line_words: List[str] = []
        for wb in re.split(r'<span class="ocrx_word" ', phtml)[1:]:
            w = "".join(
                htmllib.unescape(cm.group(1))
                for cm in re.finditer(r'<span class="ocrx_cinfo"[^>]*>([^<]*)</span>', wb)
            )
            if w:
                line_words.append(w)
        front_chunks.append(" ".join(line_words))
    front_text = "\n".join(front_chunks)
    upper_front = front_text.upper()
    upper_raw = "\n".join(raw_pages[:15]).upper()

    forbidden_markers = (
        "COPYRIGHT, 1934",
        "COPYRICHT, 1934",
        "COPYRICUR, 1934",
        "SECOND REVISED EDITION",
        "SIXTH PRINTING",
        "SIXTEENTH PRINTING",
        "<THML",
        "SACREDBIBLE.ORG",
    )
    for marker in forbidden_markers:
        if marker in upper_front or marker in upper_raw:
            raise ValueError(
                f"Provenance check failed: prohibited post-1930 or restricted marker {marker!r} found in front matter."
            )

    required_tokens = ("MCHUGH", "CALLAN", "1923", "HAYES")
    missing = [tok for tok in required_tokens if tok not in upper_front]
    if missing:
        raise ValueError(
            f"Provenance check failed: missing expected 1923 McHugh/Callan front-matter token(s): {missing}"
        )


def parse_hocr_pages(chocr_gz_path: Path) -> List[str]:
    """Load `ocr_page` chunks from gzipped Internet Archive chOCR HTML."""
    with gzip.open(chocr_gz_path, "rt", encoding="utf-8", errors="replace") as handle:
        raw_html = handle.read()
    pages = re.split(r'(?=<div class="ocr_page")', raw_html)[1:]
    if len(pages) < 656:
        raise ValueError(
            f"Unexpected page count in {chocr_gz_path}: expected >= 656 pages, found {len(pages)}"
        )
    return pages


def extract_page_lines(phtml: str) -> List[HocrLine]:
    """Extract sorted, noise-filtered HocrLine entries from a single page's HTML."""
    m_head = re.search(r'title="[^"]*bbox 0 0 (\d+) (\d+)', phtml)
    pw = int(m_head.group(1)) if m_head else 1680
    lines: List[HocrLine] = []

    for lm in re.finditer(
        r'<span class="ocr_line"[^>]*title="([^"]*)"[^>]*>(.*?)(?=<span class="ocr_line"|</p>|</div>)',
        phtml,
        re.DOTALL,
    ):
        title, body = lm.group(1), lm.group(2)
        m_bbox = re.search(r"bbox (\d+) (\d+) (\d+) (\d+)", title)
        m_xs = re.search(r"x_size ([0-9.]+)", title)
        if not m_bbox or not m_xs:
            continue
        x0, y0, x1, y1 = map(int, m_bbox.groups())
        xs = float(m_xs.group(1))

        xhs: List[int] = []
        raw_words: List[str] = []
        cinfo_words: List[List[Tuple[int, int, int, int, float, str]]] = []
        for wb in re.split(r'<span class="ocrx_word" ', body)[1:]:
            cinfos: List[Tuple[int, int, int, int, float, str]] = []
            for cm in re.finditer(
                r'<span class="ocrx_cinfo" title="x_bboxes (\d+) (\d+) (\d+) (\d+); x_conf ([0-9.]+)">([^<]*)</span>',
                wb,
            ):
                ch = htmllib.unescape(cm.group(6))
                cx0, cy0, cx1, cy1 = int(cm.group(1)), int(cm.group(2)), int(cm.group(3)), int(cm.group(4))
                cinfos.append((cx0, cy0, cx1, cy1, float(cm.group(5)), ch))
                if ch in XHEIGHT_CHARS:
                    xhs.append(cy1 - cy0)
            wtxt = "".join(c[5] for c in cinfos)
            if wtxt:
                raw_words.append(wtxt)
                cinfo_words.append(cinfos)
        if not raw_words:
            continue

        # Trim isolated left-gutter vertical border/speck artifacts separated from body margin
        while len(cinfo_words) >= 2:
            w0_x1 = cinfo_words[0][-1][2]
            w1_x0 = cinfo_words[1][0][0]
            w0_txt = raw_words[0]
            if w0_x1 + 35 < w1_x0 and re.fullmatch(r"[_|!iIl‘'.,;:\-]+", w0_txt):
                cinfo_words.pop(0)
                raw_words.pop(0)
                x0 = cinfo_words[0][0][0]
            else:
                break
        # Trim isolated right-edge scanner margin blotches
        while len(cinfo_words) >= 2:
            wn_x0 = cinfo_words[-1][0][0]
            wprev_x1 = cinfo_words[-2][-1][2]
            wn_txt = raw_words[-1]
            if wn_x0 > pw - 135 and wn_x0 - wprev_x1 > 40 and len(re.sub(r"[^A-Za-z]", "", wn_txt)) <= 2:
                cinfo_words.pop()
                raw_words.pop()
                x1 = cinfo_words[-1][-1][2]
            else:
                break

        xh = sorted(xhs)[len(xhs) // 2] if xhs else 0
        txt = " ".join(raw_words).strip()

        # Filter edge scans, right/left binding specks, running top headers, and bottom page numbers
        if xs < 26 or ((x1 < 40 or x0 > pw - 40) and not re.search(r"[A-Za-z]{3,}", txt)):
            continue
        if y0 > 260 and x0 > pw - 140 and (x1 - x0) < 105 and len(re.sub(r"[^A-Za-z]", "", txt)) <= 2:
            continue
        if not re.search(r"[A-Za-z]", txt) and len(txt) <= 3:
            continue
        if y0 < 175:
            continue
        if y0 > 2460 and re.match(r"^[\s|Il1-9\d]{1,6}$", txt) and (x1 - x0 < 180):
            continue
        if y0 > 2530 and xs < 28:
            continue

        lines.append(
            HocrLine(
                x0=x0, y0=y0, x1=x1, y1=y1, xs=xs, xh=xh, pw=pw,
                raw_txt=txt, cinfo_words=cinfo_words,
            )
        )

    lines.sort(key=lambda l: (l.y0 + l.y1) / 2)
    return lines


def split_body_and_footnotes(lines: List[HocrLine]) -> Tuple[List[HocrLine], List[HocrLine]]:
    """Split a page's sorted lines into (body_and_heading_lines, bottom_footnote_lines)."""
    n = len(lines)
    if n == 0:
        return [], []

    long_b = [l for l in lines if 44 <= l.xs <= 56 and (l.x1 - l.x0) > 800]
    left_m = sorted(l.x0 for l in long_b)[max(0, len(long_b) // 10)] if long_b else 100
    right_m = sorted(l.x1 for l in long_b)[-max(1, len(long_b) // 10)] if long_b else 1550
    center_x = (left_m + right_m) / 2

    def is_centered_caps(ln: HocrLine) -> bool:
        return (
            ln.raw_txt.isupper()
            and len(re.sub(r"[^A-Za-z]", "", ln.raw_txt)) >= 4
            and ln.x0 > left_m + 60
            and ln.x1 < right_m - 60
            and not re.match(r"^[IVXLCDM1.,;\-\s]+$", ln.raw_txt)
        )

    for k in range(1, n):
        ln = lines[k]
        if ln.y0 < 350:
            continue
        txt = ln.raw_txt
        lcx = (ln.x0 + ln.x1) / 2
        if is_centered_caps(ln):
            continue
        is_title_subhdr = (
            abs(lcx - center_x) < 140
            and ln.x0 > left_m + 100
            and ln.x1 < right_m - 100
            and not txt.endswith(".")
            and not _FN_CUES_RE.search(txt)
            and ln.xs >= 42
        )
        if is_title_subhdr:
            continue

        prev_y1 = lines[k - 1].y1
        gap = ln.y0 - prev_y1
        has_cue = bool(_FN_CUES_RE.search(txt))
        is_small_k = (0 < ln.xh <= 22 and ln.xs <= 43.5) or (ln.xs <= 42.5)
        next_is_small_fn = (
            k + 1 < n
            and ((0 < lines[k + 1].xh <= 22 and lines[k + 1].xs <= 43.5) or lines[k + 1].xs <= 42.5)
            and bool(_FN_CUES_RE.search(lines[k + 1].raw_txt) or re.match(r"^[a-f1-9*°®™©]", lines[k + 1].raw_txt))
        )
        start_ok = (
            (gap >= 24 and (ln.xs <= 44.5 or has_cue or (next_is_small_fn and (ln.x1 - ln.x0 < 1260))))
            or (gap >= 10 and is_small_k)
            or (ln.y0 > 1700 and is_small_k)
            or (ln.y0 > 2000 and has_cue)
            or (ln.y0 > 2280 and ln.xh > 0 and ln.xh <= 19 and len(re.sub(r"[^A-Za-z]", "", txt)) < 14)
        )
        if not start_ok:
            continue

        tail = lines[k:]
        bad_tail = False
        for j, tl in enumerate(tail):
            if is_centered_caps(tl):
                bad_tail = True
                break
            if j > 0 and (tl.y0 - tail[j - 1].y1) > 65:
                bad_tail = True
                break
            is_rule_or_smudged_fn = (
                tl.y0 > 2200
                and (
                    (tl.xh > 0 and tl.xh <= 19 and len(re.sub(r"[^A-Za-z]", "", tl.raw_txt)) < 14)
                    or (tl.xs >= 60.0 and not tl.raw_txt.isupper())
                    or bool(re.match(r"^\s*[™®©°†‡*]", tl.raw_txt))
                )
            )
            if (
                tl.xs >= 46.0
                and tl.xh >= 23
                and (tl.x1 - tl.x0) > 550
                and not _FN_CUES_RE.search(tl.raw_txt)
                and not is_rule_or_smudged_fn
                and not (j == 0 and next_is_small_fn)
            ):
                bad_tail = True
                break
        if not bad_tail:
            split_idx = k
            while split_idx > 1:
                above = lines[split_idx - 1]
                if above.y0 > 2200 and (
                    (above.xh > 0 and above.xh <= 19 and len(re.sub(r"[^A-Za-z]", "", above.raw_txt)) < 14)
                    or (above.xs >= 60.0 and not above.raw_txt.isupper())
                    or _FN_CUES_RE.search(above.raw_txt)
                    or bool(re.match(r"^\s*[™®©°†‡*]", above.raw_txt))
                ):
                    split_idx -= 1
                else:
                    break
            return lines[:split_idx], lines[split_idx:]

    return lines, []


def clean_body_word_and_count_superscript(
    cinfos: List[Tuple[int, int, int, int, float, str]]
) -> Tuple[str, int]:
    """
    Strip trailing superscript footnote reference marks using character bounding boxes
    and punctuation heuristics, returning `(clean_word, superscript_marker_found)`.
    """
    if not cinfos:
        return "", 0
    alpha_y1 = [c[3] for c in cinfos if c[5].isalpha() and (c[3] - c[1]) >= 18]
    sup_hit = 0
    if alpha_y1:
        med_y1 = sorted(alpha_y1)[len(alpha_y1) // 2]
        kept = list(cinfos)
        while kept:
            ch = kept[-1][5]
            y0, y1 = kept[-1][1], kept[-1][3]
            h = y1 - y0
            is_non_alpha_sup = ch in (
                "0", "1", "2", "3", "4", "5", "6", "7", "8", "9",
                "®", "™", "©", "°", "†", "‡", "*", "»", ">", "%", "~", "^", "_", "§", "|", "+", "#",
            ) and (
                ch in ("®", "™", "©", "°", "†", "‡", "*", "»")
                or (y1 <= med_y1 - 9 and h <= 27)
            )
            is_alpha_after_punct = (
                ch in "abcdef"
                and len(kept) >= 3
                and kept[-2][5] in ".,;:?!"
                and y1 <= med_y1 - 9
                and h <= 27
            )
            if is_non_alpha_sup or is_alpha_after_punct:
                kept.pop()
                sup_hit = 1
            else:
                break
        wtxt = "".join(c[5] for c in kept)
    else:
        wtxt = "".join(c[5] for c in cinfos)
        if re.fullmatch(r"(?:[*®™©°†‡»>+#]+|[*®™©°†‡»>+][0-9]+|[0-9]+[*®™©°†‡»>+]+)", wtxt):
            return "", 1

    # Strip trailing digits/symbols glued right onto punctuation or word end (e.g. "end2", "Christ,2")
    m_punct = re.match(r"^(.*[.,;:?!’”\"')])([0-9*®™©°†‡»>?%_]+)$", wtxt)
    if m_punct:
        wtxt = m_punct.group(1)
        sup_hit = 1
    m_in_quote = re.match(r"^(.*[.?!,;:])([*®™©°†‡»>+#%]+)([’”\"'])$", wtxt)
    if m_in_quote:
        wtxt = m_in_quote.group(1) + m_in_quote.group(3)
        sup_hit = 1
    m_word_dig = re.match(r"^([A-Za-z]+)([0-9*®™©°†‡»>]+)$", wtxt)
    if m_word_dig and m_word_dig.group(1) not in {"1", "2", "3", "4"}:
        wtxt = m_word_dig.group(1)
        sup_hit = 1
    # Fix OCR superscript '1' misread as '!' after proper nouns like "Christ! the Lord"
    if wtxt.endswith("!") and len(wtxt) > 3:
        pass  # handled contextually when followed by lowercase word
    return wtxt, sup_hit


def clean_body_line(ln: HocrLine) -> Tuple[str, int]:
    """Reconstruct clean body text for a single HocrLine and count superscript footnote marks."""
    words: List[str] = []
    sups = 0
    for cw in ln.cinfo_words:
        w, hit = clean_body_word_and_count_superscript(cw)
        sups += hit
        if w:
            words.append(w)
    # Fix "Christ! the Lord" / "end? As" where tall superscript '1' or '2' became '!' or '?' mid-sentence
    fixed_words: List[str] = []
    for idx, w in enumerate(words):
        if idx + 1 < len(words):
            nxt = words[idx + 1]
            if w.endswith("!") and nxt and nxt[0].islower():
                w = w[:-1]
                sups += 1
            elif re.search(r"[.,;:][!?]$", w):
                w = w[:-1]
                sups += 1
        fixed_words.append(w)
    line_str = " ".join(fixed_words)
    # Strip trailing detached footnote noise markers after punctuation/closing quote
    line_str = re.sub(r'([.?!,:;][’”"\']?)\s+[*®™©°†‡»>+#%0-9]{1,3}$', r"\1", line_str)
    # Strip stray leading OCR apostrophe/dash artifacts before sentence start
    line_str = re.sub(r"^(?:['‘’]\s+|-\s*)(?=[A-Za-z])", "", line_str)
    # Normalize trailing border pipe/underscore
    line_str = re.sub(r"\s*[|_]+\s*$", "", line_str)
    line_str = re.sub(r"^\s*[|_]+\s*", "", line_str)
    return line_str.strip(), sups


def join_wrapped_lines(lines: Sequence[str]) -> str:
    """Join wrapped body lines cleanly, resolving line-break hyphenations."""
    if not lines:
        return ""
    buf = lines[0]
    for nxt in lines[1:]:
        nxt = nxt.strip()
        if not nxt:
            continue
        if buf.endswith("-") and not buf.endswith("--"):
            nxt = re.sub(r"^-\s+", "", nxt)
            prev_last_word = buf.rsplit(" ", 1)[-1].lower()
            next_first_word = nxt.split(" ", 1)[0].rstrip(".,;:?!'\"").lower()
            candidate_compound = f"{prev_last_word}{next_first_word}"
            if (
                candidate_compound in HYPHEN_COMPOUND_WORDS
                or prev_last_word[:-1] in HYPHEN_COMPOUND_PREFIXES
                and candidate_compound in HYPHEN_COMPOUND_WORDS
            ):
                buf = f"{buf}{nxt}"
            else:
                buf = f"{buf[:-1]}{nxt}"
        else:
            buf = f"{buf} {nxt}"
    return buf


def repair_body_prose(text: str) -> str:
    """Apply quote/dash normalization and documented 1923 OCR word corrections."""
    s = normalize_quotes_and_dashes(text)
    for pattern, repl in BODY_WORD_OCR_FIXES:
        s = pattern.sub(repl, s)
    # Fix stray space before punctuation like "sin ;" -> "sin;"
    s = re.sub(r"\s+([;:,?!])", r"\1", s)
    s = re.sub(r"^'([^'\"]+\")", r'"\1', s)
    s = re.sub(r"^'(?=[A-Z][a-z]+(?:,|\s+[a-z]))", "", s)
    # Normalize spaces
    s = re.sub(r"\s+", " ", s).strip()
    return s


def repair_footnote_line(raw_line: str, leaf_idx: int) -> str:
    """Clean OCR glitches in a raw footnote line while preserving authentic 1923 content."""
    s = raw_line.strip()
    for pat, repl in LEAF_FOOTNOTE_REPAIRS.get(leaf_idx, ()):
        s = re.sub(pat, repl, s)
    s = normalize_quotes_and_dashes(s)

    # Fix Summa Theol. / Catholic Encycl. / Canon Law OCR distortions
    s = re.sub(r"\bSamina\b", "Summa", s)
    s = re.sub(r"\bSumma\s+Theol\.\s+ta\.", "Summa Theol. 1a.", s)
    s = re.sub(r"\bSumma\s+Theol\.\s+ga\.", "Summa Theol. 3a.", s)
    s = re.sub(r"\bSumma\s+Theol\.\s+fa\.", "Summa Theol. 1a.", s)
    s = re.sub(r"\b2a\.\s*(?:2x|22|2e|ax|ae)\.", "2a. 2ae.", s)
    s = re.sub(r"\b1a\.\s*(?:2x|22|2e|ax|ae)\.", "1a. 2ae.", s)
    s = re.sub(r"\bIa\.\s*2x\.", "1a. 2ae.", s)
    s = re.sub(r"^(?:[a-f1-9*?\"'@.]|[a-f1-9]Q|[0-9]{1,2}Q)?\s*On\s+", "On ", s)
    s = re.sub(r"^(?:[a-f1-9*?\"'@.])?Qn\s+", "On ", s)
    s = re.sub(r"^([a-f])\s*(?:On |See |The |For |This |That )", lambda m: m.group(0)[1:], s)

    # Clean Scripture book abbreviations and OCR digits in footnotes
    s = re.sub(r"(?<![A-Za-z])(?:[yriI7]|tr|te|ty|ft)\s+(Cor|Pet|Tim|Thess|John|Kings|Mach|Paralip)\b", r"1 \1", s)
    s = re.sub(r"\bLey\.", "Lev.", s)
    s = re.sub(r"\bProy\.", "Prov.", s)
    s = re.sub(r"\bApoe\.", "Apoc.", s)
    s = re.sub(r"\b(?:Tuke|Lake)\b", "Luke", s)
    s = re.sub(r"\bMait\.", "Matt.", s)
    s = re.sub(r"\bGol\.", "Col.", s)
    s = re.sub(r"\bJoun\b", "John", s)
    s = re.sub(r"\b(?:Gor|Core)\b", "Cor.", s)
    s = re.sub(r"\bIs[.,]\s+([ivxlcdmIVXLCDM]+)", r"Isa. \1", s)
    s = re.sub(r"\b([A-Z][a-z]+):\s+([ivxlcdmIVXLCDM0-9]+)", r"\1. \2", s)
    s = re.sub(r"\bEcclus\.", "Eccli.", s)
    s = re.sub(
        r"\b(?:Eccl|Eccles)\.\s*(xiii|xiv|xv|xvi|xvii|xviii|xix|xx|xxi|xxii|xxiii|xxiv|xxv|"
        r"xxvi|xxvii|xxviii|xxix|xxx|xxxi|xxxii|xxxiii|xxxiv|xxxv|xxxvi|xxxvii|xxxviii|xxxix|"
        r"xl|xli|xlii|xliii|xliv|xlv|xlvi|xlvii|xlviii|xlix|l|li)\b",
        r"Eccli. \1",
        s,
        flags=re.IGNORECASE,
    )
    s = re.sub(r"\b(?:Eccl|Eccles)\.\s*vii\.\s*40\b", "Eccli. vii. 40", s, flags=re.IGNORECASE)

    # Fix uppercase I -> lowercase l in Roman numerals (Iviii -> lviii, Ixxiii -> lxxiii, etc.)
    s = re.sub(r"\bI([vx]+i*)\b", lambda m: "l" + m.group(1), s)
    s = re.sub(r"\bili\b", "iii", s)
    s = re.sub(r"\bvil\b", "vii", s)
    s = re.sub(r"\bxit\b", "xii", s)
    s = re.sub(r"\bcil\b", "cii", s)
    s = re.sub(r"\bIo\b", "10", s)
    s = re.sub(r"\bI01\b", "101", s)
    s = re.sub(r"\bXi1\.", "xii.", s)

    # Strip stray OCR footnote bullet symbols and leading/trailing border noise
    s = re.sub(r'^[*°®™©†‡=_.,;:\s"\']+', "", s)
    s = re.sub(r"\s+\|\s*[A-Za-z]{1,4};?\s*$", "", s)
    s = re.sub(r"\s+-Collationes\b", " Collationes", s)
    s = re.sub(r"^'(?=On |See )", "", s)
    s = re.sub(r"^(?:[a-f1-9*?\"'@.]|[a-f1-9]Q|[0-9]{1,2}Q)?\s*On\s+", "On ", s)
    s = re.sub(r"\s+", " ", s).strip()
    if re.fullmatch(r"[\W\d]{0,4}[A-Za-z]{1,2}[\W\d]{0,3}", s):
        return ""
    return s


def split_and_clean_page_footnotes(fn_lines: List[HocrLine], leaf_idx: int) -> List[str]:
    """
    Merge wrapped translator footnotes, split side-by-side Scripture/patristic footnotes,
    and return a clean list of distinct footnote strings for one page.
    """
    if not fn_lines:
        return []

    long_fn = [l for l in fn_lines if (l.x1 - l.x0) > 700]
    fn_left_m = min(l.x0 for l in long_fn) if long_fn else min(l.x0 for l in fn_lines)

    # Separate lines into logical blocks: translator note lines ("On ...", "The word ...", "b ...")
    # vs Scripture/patristic lines.
    raw_items: List[str] = []
    cur_note_lines: List[str] = []

    def flush_note() -> None:
        if cur_note_lines:
            joined = join_wrapped_lines(cur_note_lines)
            joined = re.sub(r"\s+", " ", joined).strip()
            if joined and re.search(r"[A-Za-z]{2,}", joined):
                raw_items.append(joined)
            cur_note_lines.clear()

    in_translator_note = False
    for ln in fn_lines:
        cleaned = repair_footnote_line(ln.raw_txt, leaf_idx)
        if not cleaned or not re.search(r"[A-Za-z0-9]{2,}", cleaned):
            continue
        raw_s = ln.raw_txt.strip()
        starts_translator = bool(
            re.match(
                r"^(?:[a-f@>24.]?\s*[a-f]?Q?(?:On |See |The |For |A |This |These |That |Such |Examples |Quoted |Christ |Council |In some |In the ))",
                raw_s,
            )
            or re.match(r"^[a-f][A-Z\"“]", raw_s)
            or (
                ln.x0 > fn_left_m + 22
                and re.match(r"^(?:On |See |The |For |A |This |These |That |Such |Examples |Quoted )", cleaned)
            )
        )
        if starts_translator:
            flush_note()
            in_translator_note = True
            # Strip leading single lowercase marker letter like 'a ' or 'b ' if glued
            cleaned = re.sub(r"^[a-f]\s+(?=[A-Z\"])", "", cleaned)
            cur_note_lines.append(cleaned)
        elif in_translator_note:
            cur_note_lines.append(cleaned)
        else:
            # Scripture / Patristic citation line(s)
            # Split side-by-side entries on markers like "1 ", "2 ", "* ", "° ", "® " inside raw line
            # First normalize internal side-by-side footnote markers
            seg_txt = re.sub(
                r"\s+([*°®™©†‡]|(?:\d{1,2}|[a-f])\s+(?=(?:[1-4]\s+)?[A-Z][a-z]{1,8}\.|Ibid|De |In |Hom|Serm|Ep|Sess|Conc|Canon))",
                "\n",
                ln.raw_txt.strip(),
            )
            for part in seg_txt.splitlines():
                p_clean = repair_footnote_line(part, leaf_idx)
                if p_clean and re.search(r"[A-Za-z]{2,}", p_clean):
                    # Check if previous raw item ended mid-citation with ';' or ',' or '-'
                    if raw_items and raw_items[-1].endswith((";", ",", "-")):
                        if raw_items[-1].endswith("-"):
                            raw_items[-1] = f"{raw_items[-1][:-1]}{p_clean}"
                        else:
                            raw_items[-1] = f"{raw_items[-1]} {p_clean}"
                    else:
                        raw_items.append(p_clean)
    flush_note()

    # Final safety pass: ensure zero raw HTML or USFM markers
    clean_items: List[str] = []
    for item in raw_items:
        item = _HTML_TAG_RE.sub("", item)
        item = _USFM_MARKER_RE.sub("", item)
        item = re.sub(r"\s+", " ", item).strip()
        if item and re.search(r"[A-Za-z]{2,}", item):
            clean_items.append(item)
    return clean_items


def attach_page_footnotes(
    page_paras: List[ParsedParagraph],
    page_footnotes: List[str],
    leaf_idx: int,
) -> None:
    """Attach footnotes extracted from `leaf_idx` onto the paragraphs appearing on `leaf_idx`."""
    if not page_footnotes or not page_paras:
        return

    # Deduplicate preserving order in case a paragraph wraps across page
    unique_paras: List[ParsedParagraph] = []
    seen_ids: set[Tuple[int, int, int]] = set()
    for p in page_paras:
        key = (p.part, p.chapter, p.paragraph)
        if key not in seen_ids:
            seen_ids.add(key)
            unique_paras.append(p)

    if len(unique_paras) == 1:
        unique_paras[0].footnotes.extend(page_footnotes)
        return

    # Distribute proportionally using superscript marker counts observed on each paragraph on this page
    counts = [p.superscript_counts.get(leaf_idx, 0) for p in unique_paras]
    total_sups = sum(counts)
    if total_sups == 0:
        # Attach to first paragraph if it's chapter opening, else distribute evenly/last
        unique_paras[0].footnotes.extend(page_footnotes)
        return

    fn_idx = 0
    for p_idx, p in enumerate(unique_paras):
        if fn_idx >= len(page_footnotes):
            break
        if p_idx == len(unique_paras) - 1:
            p.footnotes.extend(page_footnotes[fn_idx:])
            break
        share = max(0, round(len(page_footnotes) * (counts[p_idx] / total_sups)))
        if counts[p_idx] > 0 and share == 0 and len(page_footnotes) - fn_idx > 1:
            share = 1
        if share > 0:
            p.footnotes.extend(page_footnotes[fn_idx : fn_idx + share])
            fn_idx += share


def _is_chapter_banner_line(
    ln: HocrLine,
    spec: ChapterSpec,
    left_m: int,
    right_m: int,
    center_x: float,
    passed_banner: bool,
) -> bool:
    """Return True if `ln` on `spec.start_leaf` is part of the chapter title/epigraph banner."""
    if passed_banner:
        return False
    txt = ln.raw_txt.strip()
    lcx = (ln.x0 + ln.x1) / 2
    is_centered = abs(lcx - center_x) < 160 and ln.x0 > left_m + 55 and ln.x1 < right_m - 55

    # Front title block on page 1 (Introductory)
    if spec.part == 0 and spec.chapter == 1 and ln.y0 < 1180:
        return True
    # Part banners (PART I / THE CREED, PART II / THE SACRAMENTS, etc.)
    if re.match(r"^(?:PART\s+[IV]+|THE\s+(?:CREED|SACRAMENTS|DECALOGUE|LORD.S\s+PRAYER)|PRAYER)$", txt, re.I):
        if ln.y0 < 850 and (ln.xs >= 47 or is_centered):
            return True
    # Chapter banner lines at top of opening leaf
    if ln.y0 < 1260:
        if ln.xs >= 50 or is_centered:
            # Keep actual section subheadings like "Faith", "Necessity of Religious Instruction",
            # and all-caps "IMPORTANCE OF..." (xs ~ 34-37)
            if ln.xs <= 38.5 and txt.isupper() and not re.match(r"^ARTICLE\s+[IVX]+$", txt):
                return False
            if spec.part == 1 and spec.chapter == 1 and txt == "Faith":
                return False
            if spec.part == 0 and "Necessity of Religious Instruction" in txt:
                return False
            if ln.y0 < 1050:
                return True
        # Part I Article epigraph banner lines (often wide/wrapped uppercase Creed phrases)
        if spec.part == 1 and spec.chapter >= 2 and ln.y0 < 780:
            upper_cnt = sum(1 for c in txt if c.isupper())
            lower_cnt = sum(1 for c in txt if c.islower())
            if upper_cnt > lower_cnt or (txt.endswith(("”", '"')) and len(txt) < 60):
                return True
        # Multi-line full-width Decalogue epigraph quote on 1st, 3rd, 9th-10th Commandments
        if spec.part == 3 and spec.chapter in {2, 4, 10} and spec.chapter_quote and ln.y0 < 1260:
            return True
    return False


def parse_chapter(pages: Sequence[str], spec: ChapterSpec) -> List[ParsedParagraph]:
    """Extract all ordered paragraphs and page footnotes for a single `ChapterSpec`."""
    paragraphs: List[ParsedParagraph] = []
    cur_section: Optional[str] = None
    cur_subsection: Optional[str] = None

    cur_lines: List[str] = []
    cur_page_indices: List[int] = []
    cur_sup_counts: Dict[int, int] = {}

    def make_titles() -> Tuple[Optional[str], str]:
        if cur_section and cur_subsection:
            sec = f"{cur_section}: {cur_subsection}"
            bc = f"{spec.part_title} > {spec.chapter_title} > {cur_section} > {cur_subsection}"
        elif cur_section:
            sec = cur_section
            bc = f"{spec.part_title} > {spec.chapter_title} > {cur_section}"
        elif cur_subsection:
            sec = cur_subsection
            bc = f"{spec.part_title} > {spec.chapter_title} > {cur_subsection}"
        else:
            sec = None
            bc = f"{spec.part_title} > {spec.chapter_title}"
        return sec, bc

    def flush_paragraph(page_para_map: Dict[int, List[ParsedParagraph]]) -> None:
        if not cur_lines:
            return
        raw_joined = join_wrapped_lines(cur_lines)
        clean_prose = repair_body_prose(raw_joined)
        if not clean_prose:
            cur_lines.clear()
            cur_page_indices.clear()
            cur_sup_counts.clear()
            return
        sec_title, breadcrumb = make_titles()
        p_num = len(paragraphs) + 1
        p_obj = ParsedParagraph(
            part=spec.part,
            chapter=spec.chapter,
            paragraph=p_num,
            part_title=spec.part_title,
            chapter_title=spec.chapter_title,
            section_title=sec_title,
            breadcrumb=breadcrumb,
            text=clean_prose,
            page_indices=list(cur_page_indices),
            superscript_counts=dict(cur_sup_counts),
        )
        paragraphs.append(p_obj)
        for pidx in cur_page_indices:
            page_para_map.setdefault(pidx, []).append(p_obj)
        cur_lines.clear()
        cur_page_indices.clear()
        cur_sup_counts.clear()

    page_para_map: Dict[int, List[ParsedParagraph]] = {}
    page_fn_map: Dict[int, List[str]] = {}

    for leaf_idx in range(spec.start_leaf, spec.end_leaf):
        raw_lines = extract_page_lines(pages[leaf_idx])
        body_lines, fn_lines = split_body_and_footnotes(raw_lines)
        if fn_lines:
            page_fn_map[leaf_idx] = split_and_clean_page_footnotes(fn_lines, leaf_idx)

        long_b = [l for l in body_lines if 44 <= l.xs <= 56 and (l.x1 - l.x0) > 800]
        if long_b:
            cand_x0 = sorted(l.x0 for l in long_b)
            med_x0 = cand_x0[len(cand_x0) // 2]
            flush_x0 = [x for x in cand_x0 if x >= med_x0 - 20]
            left_m = flush_x0[0] if flush_x0 else med_x0
            cand_x1 = sorted(l.x1 for l in long_b)
            med_x1 = cand_x1[len(cand_x1) // 2]
            flush_x1 = [x for x in cand_x1 if x <= med_x1 + 20]
            right_m = flush_x1[-1] if flush_x1 else med_x1
        else:
            left_m, right_m = 100, 1550
        center_x = (left_m + right_m) / 2

        passed_banner = leaf_idx != spec.start_leaf
        pending_heading_lines: List[Tuple[str, bool]] = []

        def commit_pending_heading() -> None:
            nonlocal cur_section, cur_subsection
            if not pending_heading_lines:
                return
            combined = " ".join(t for t, _ in pending_heading_lines)
            is_allcaps_grp = all(is_caps for _, is_caps in pending_heading_lines)
            formatted = format_heading_title(combined)
            if is_allcaps_grp:
                cur_subsection = formatted
            else:
                cur_section = formatted
                cur_subsection = None
            pending_heading_lines.clear()

        for ln in body_lines:
            if _is_chapter_banner_line(ln, spec, left_m, right_m, center_x, passed_banner):
                continue
            passed_banner = True

            txt = ln.raw_txt
            lcx = (ln.x0 + ln.x1) / 2
            is_centered = (
                abs(lcx - center_x) < 145
                and ln.x0 > left_m + 75
                and ln.x1 < right_m - 75
            )
            is_allcaps_heading = txt.isupper() and (ln.xs <= 43 or is_centered) and len(
                re.sub(r"[^A-Za-z]", "", txt)
            ) >= 3
            if not is_allcaps_heading and pending_heading_lines and pending_heading_lines[-1][1] and ln.xs <= 43:
                m_caps_tail = re.match(r"^(?:[a-z'‘’]{1,6}\s+){1,3}([A-Z][A-Z0-9\s,'’\-:]{3,})$", txt.strip())
                if m_caps_tail:
                    txt = m_caps_tail.group(1).strip()
                    is_allcaps_heading = True
            is_title_heading = is_centered and (
                ln.xs <= 43 or not txt.endswith((".", ",", ";", "!", "?"))
            )
            # Avoid misclassifying short centered last lines ending in period as headings
            if is_title_heading and not is_allcaps_heading and txt.endswith(".") and len(txt) > 35:
                is_title_heading = False

            if is_allcaps_heading or is_title_heading:
                flush_paragraph(page_para_map)
                pending_heading_lines.append((txt, is_allcaps_heading))
                continue

            commit_pending_heading()
            is_indented = ln.x0 > left_m + 28
            clean_line, sup_cnt = clean_body_line(ln)
            if not clean_line:
                continue

            if is_indented and cur_lines:
                prev_tail = cur_lines[-1].rstrip()
                starts_lower = bool(clean_line[0].islower())
                is_hanging_blockquote = ln.x0 > left_m + 78 and (
                    not prev_tail.endswith((".", "?", "!", '"', "”", "’", ":")) or starts_lower
                )
                mid_sentence = prev_tail.endswith(("-", ",", ";")) or starts_lower
                if not is_hanging_blockquote and not mid_sentence:
                    flush_paragraph(page_para_map)

            if leaf_idx not in cur_page_indices:
                cur_page_indices.append(leaf_idx)
            cur_sup_counts[leaf_idx] = cur_sup_counts.get(leaf_idx, 0) + sup_cnt
            cur_lines.append(clean_line)

        commit_pending_heading()

    flush_paragraph(page_para_map)

    for leaf_idx, fns in page_fn_map.items():
        attach_page_footnotes(page_para_map.get(leaf_idx, []), fns, leaf_idx)

    return paragraphs


def extract_node_citations(
    parser: CitationParser,
    texts: Sequence[str],
    valid_dr_nodes: Optional[set[str]] = None,
) -> List[Dict[str, Any]]:
    """Extract and deduplicate Vulgate Scripture citations across text and footnotes."""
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


def update_catalog(
    repo_root: Path,
    division_count: int,
    chapter_count: int,
    node_count: int,
) -> None:
    """Register or update `catechism-of-trent` in corpus/catalog.json deterministically."""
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

    entry = {
        "work": WORK_SLUG,
        "work_title": WORK_TITLE,
        "text_status": TEXT_STATUS,
        "language": "en",
        "citation_scheme": "vulgate",
        "division_count": division_count,
        "chapter_count": chapter_count,
        "node_count": node_count,
        "manifest": f"works/{WORK_SLUG}/manifest.json",
    }

    existing_works: List[Dict[str, Any]] = [
        w for w in catalog.get("works", []) if isinstance(w, dict) and w.get("work") != WORK_SLUG
    ]
    existing_works.append(entry)
    catalog["works"] = existing_works
    write_deterministic_json(catalog_path, catalog)


def build_catechism_of_trent_corpus(
    repo_root: Path,
    chocr_gz_path: Path,
    catalog: VersificationCatalog,
) -> Dict[str, int]:
    """Parse all 5 divisions (42 chapters) and emit canonical JSON files + manifest."""
    raw_pages = parse_hocr_pages(chocr_gz_path)
    verify_pre1931_source_header(raw_pages)

    citation_parser = CitationParser(catalog=catalog)
    valid_dr_nodes = load_douay_rheims_node_ids(repo_root)

    work_dir = repo_root / "corpus" / "works" / WORK_SLUG
    work_dir.mkdir(parents=True, exist_ok=True)
    for stale in work_dir.glob("*.json"):
        stale.unlink()

    by_part: Dict[int, List[ChapterSpec]] = {}
    for spec in CHAPTER_SPECS:
        by_part.setdefault(spec.part, []).append(spec)

    files_list: List[str] = []
    total_chapters = 0
    total_nodes = 0
    total_footnotes = 0
    total_citations = 0

    for part_num in sorted(DIVISION_FILES.keys()):
        fname, part_title = DIVISION_FILES[part_num]
        files_list.append(fname)
        specs = by_part[part_num]

        division_chapters_meta: List[Dict[str, Any]] = []
        nodes: List[Dict[str, Any]] = []

        for spec in specs:
            total_chapters += 1
            ch_meta: Dict[str, Any] = {
                "chapter": spec.chapter,
                "chapter_title": spec.chapter_title,
            }
            if spec.chapter_quote:
                ch_meta["chapter_quote"] = spec.chapter_quote
            division_chapters_meta.append(ch_meta)

            paras = parse_chapter(raw_pages, spec)
            for p_obj in paras:
                cits = extract_node_citations(
                    citation_parser,
                    [p_obj.text, *p_obj.footnotes],
                    valid_dr_nodes=valid_dr_nodes,
                )
                node_dict: Dict[str, Any] = {
                    "id": f"{WORK_SLUG}:{p_obj.part}.{p_obj.chapter}.{p_obj.paragraph}",
                    "part": p_obj.part,
                    "chapter": p_obj.chapter,
                    "paragraph": p_obj.paragraph,
                    "part_title": p_obj.part_title,
                    "chapter_title": p_obj.chapter_title,
                }
                if p_obj.section_title:
                    node_dict["section_title"] = p_obj.section_title
                node_dict["breadcrumb"] = p_obj.breadcrumb
                node_dict["text"] = p_obj.text
                if p_obj.footnotes:
                    node_dict["footnotes"] = p_obj.footnotes
                    total_footnotes += len(p_obj.footnotes)
                if cits:
                    node_dict["citations"] = cits
                    total_citations += len(cits)
                nodes.append(node_dict)
                total_nodes += 1

        division_payload: Dict[str, Any] = {
            "schema_version": SCHEMA_VERSION,
            "work": WORK_SLUG,
            "work_title": WORK_TITLE,
            "text_status": TEXT_STATUS,
            "part": part_num,
            "part_title": part_title,
            "chapter_index": division_chapters_meta,
            "node_count": len(nodes),
            "nodes": nodes,
        }
        write_deterministic_json(work_dir / fname, division_payload)

    manifest_payload: Dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "work": WORK_SLUG,
        "work_title": WORK_TITLE,
        "text_status": TEXT_STATUS,
        "language": "en",
        "edition": (
            "Catechism of the Council of Trent for Parish Priests, Issued by Order of "
            "Pope Pius V, translated into English with notes by John A. McHugh, O.P., "
            "and Charles J. Callan, O.P. (Joseph F. Wagner, Inc., New York; B. Herder, "
            "London, 1923)"
        ),
        "imprimatur": (
            "Patrick Cardinal Hayes, Archbishop of New York (January 3, 1923); "
            "Nihil Obstat: Arthur J. Scanlan, S.T.D.; V. F. O'Daniel, O.P., S.T.M.; "
            "T. M. Schwertner, O.P., S.T.Lr.; Imprimi Potest: J. R. Meagher, O.P., S.T.Lr."
        ),
        "citation_scheme": "vulgate",
        "primary_sources": [
            IA_DETAILS_URL,
            IA_CHOCR_URL,
            IA_PAGE_NUMBERS_URL,
        ],
        "division_count": len(files_list),
        "chapter_count": total_chapters,
        "node_count": total_nodes,
        "footnote_count": total_footnotes,
        "citation_count": total_citations,
        "files": files_list,
    }
    write_deterministic_json(work_dir / "manifest.json", manifest_payload)
    update_catalog(
        repo_root=repo_root,
        division_count=len(files_list),
        chapter_count=total_chapters,
        node_count=total_nodes,
    )

    return {
        "divisions": len(files_list),
        "chapters": total_chapters,
        "nodes": total_nodes,
        "footnotes": total_footnotes,
        "citations": total_citations,
    }


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    default_root = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(
        description=(
            "Deterministically ingest the 1923 McHugh and Callan Catechism of the "
            "Council of Trent with translator footnotes and Douay-Rheims citations."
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
    return parser.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    args = parse_args(argv)
    repo_root = args.repo_root.resolve()
    source_dir = (args.source_dir or (repo_root / ".cache")).resolve()

    catalog = VersificationCatalog(repo_root / "corpus" / "versification")
    chocr_gz_path = resolve_or_download_source(
        IA_CHOCR_URL,
        source_dir,
        "catechismofcounc0000jose_chocr.html.gz",
        skip_download=args.skip_download,
        aliases=("jose_1923_chocr.html.gz",),
    )

    stats = build_catechism_of_trent_corpus(
        repo_root=repo_root,
        chocr_gz_path=chocr_gz_path,
        catalog=catalog,
    )
    print(
        f"Ingested {WORK_SLUG}: {stats['divisions']} division files, "
        f"{stats['chapters']} chapters, {stats['nodes']} paragraph nodes, "
        f"{stats['footnotes']} footnotes, {stats['citations']} citations."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
