#!/usr/bin/env python3
"""
Compact errata for the Proper of the Saints (`division: "sancti"`) of the pre-1931
Westminster Roman Missal (`romanmissaladapt00unknuoft`).

Bulk OCR restoration is programmatic (`missal_aligner`: Douay-Rheims verses, in-repo
Roman Missal reference passages, lexicon plus bigram repair). This module only holds the
concise edition-specific fixes that a program cannot infer (garbled printed labels, merged
printed paragraphs, drop-cap letters, rubric lines that cite page numbers, and a few
non-Scriptural prayers). Every entry was checked against the OCR tokens of the scan.

Left-hand keys quote the OCR verbatim, including any dash glyphs the scan produced; the
replacements never contain them. Errata text format, one `bad => good` pair per line:

* `[sancti.<mass_id>]` sections apply to the merged OCR paragraphs of that Mass before the
  paragraphs are split into parts. `...` between two anchors (written as the single
  character U+2026) matches any text lazily, so a garbled span can be replaced by its
  verified reading with two short anchors. A pilcrow (U+00B6) in `good` forces a printed
  paragraph break.
* `[*]` entries apply to every English text, `[*la]` entries to every Latin text.
  Single-word keys match on word boundaries.
"""

from __future__ import annotations

import re
from typing import Dict, List, Tuple

import missal_tempora_repairs

# Words the lexicon corrector must never touch (printed rubric abbreviations and names).
PROTECTED_WORDS = frozenset(
    {
        "andrew", "bibiana", "chrysologus", "sabbas", "damasus", "eusebius", "nicholas", "ambrose",
        "thomas", "lucy", "melchiades", "saturninus", "barbara", "xavier", "didymus", "ravenna",
        "vercelli", "myra", "milan", "dorchester", "birinus", "advent", "ghost",
    }
)

_ELLIPSIS = "\u2026"
_Rule = Tuple[re.Pattern[str], str]


def _compile(bad: str, good: str) -> _Rule:
    if _ELLIPSIS in bad:
        left, right = bad.split(_ELLIPSIS, 1)
        pat = re.escape(left) + r".*?" + re.escape(right)
    elif re.fullmatch(r"[A-Za-z']+", bad):
        pat = r"\b" + re.escape(bad) + r"\b"
    else:
        pat = re.escape(bad)
    return re.compile(pat, re.DOTALL), good.replace("\\", "\\\\")


def _parse(block: str) -> Dict[str, List[_Rule]]:
    sections: Dict[str, List[_Rule]] = {}
    key = ""
    for raw in block.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            key = line[1:-1]
            sections.setdefault(key, [])
            continue
        if line.endswith(" =>"):
            line += " "
        bad, sep, good = line.partition(" => ")
        if not sep:
            raise ValueError(f"Malformed sancti erratum: {raw!r}")
        sections[key].append(_compile(bad.rstrip(), good))
    return sections


def _apply(rules: List[_Rule], text: str) -> str:
    for pat, good in rules:
        text = pat.sub(good, text)
    return text


def apply_line_errata(mass_id: str, text: str) -> str:
    """Per-Mass errata applied to merged OCR paragraphs (and chant rows) before part splitting."""
    return _apply(_SECTIONS.get(mass_id, []), text)


def apply_phrase_errata(text: str, latin: bool = False) -> str:
    return _apply(_SECTIONS.get("*la" if latin else "*", []), text)


def full_text_override(key: str) -> str:
    """Verified transcription replacing the whole node text (sections named `<local_id>` or `<local_id>#la`)."""
    for pat, good in _SECTIONS.get(key, []):
        if pat.pattern == r"\bALL\b":
            return good
    return ""


def apply_node_errata(local_id: str, text: str) -> str:
    return re.sub(r"\s{2,}", " ", _apply(_SECTIONS.get(local_id, []), text)).strip()


def normalize_cue(text: str) -> str:
    """Normalize a printed Scripture cue (`Gospel, John 1.`) for the Vulgate citation parser."""
    return missal_tempora_repairs.normalize_scripture_cue_for_parser(text)


# ----------------------------------------------------------------------------
# Errata data (slice 1: Nov 29 to Dec 21)
# ----------------------------------------------------------------------------

ERRATA_TEXT = """
# ---- Nov 29, Vigil of St. Andrew ----
[sancti.11_29_vigil_of_st_andrew]
What seek ye f Who => What seek ye? Who
Nazareth t Philip => Nazareth? Philip
there in uo gufle => there is no guile
to 700, ye => to you, ye
I HHW thee => I saw thee
believes*. greater => believest: greater
of his disciplea And => of his disciples. And
saith to bun, => saith to him,
to him. Amen, amen I say => to him, Amen, amen I say
TV. 2, p. xv; VIII. p. iviL => VI., 2, p. xv; VIII., p. xvii.
FT1HE Lord => THE Lord
saw 1 two => saw two
Pt. The => Ps. The
T1TE beseech => WE beseech
blessed VV Apostle => blessed Apostle
otu offences => our offences
(In Advent, Commemoration Ihtrtof.) => (In Advent, Commemoration thereof.)
OMMIH. o/8t.[…Viffilt. => ¶Commemoration of St. Saturninus. O GOD, Who grantest us to be gladdened by the heavenly birthday of blessed Saturninus Thy Martyr, vouchsafe that we may be helped by his merits.¶See page 5, as to additional Prayers on Vigils.
Lttxm, The blessing of the Lord &c., page 29S. => Lesson, The blessing of the Lord &c., page 293.
Nimia honorati dec., without a Srtf verve. => Nimis honorati &c., without a 3rd verse.
Gloria at honor* &c., page -294. => Gloria et honore &c., page 294.
Stcr't rK offer, O Lord,…tk. => ¶Secret. WE offer, O Lord, a Gift to be made holy unto Thee, and thereby keeping the festival of the blessed Apostle Andrew, we likewise implore that our minds may be purified. Through &c.¶For Commemoration of St. Saturninus, the
Secret, Sanctify, page SOS, omiUiny U* word* and PoutifT. => Secret, Sanctify, page 302, omitting the words and Pontiff.
Conn*. Saith Andrew…Jeeua. => Comm. Saith Andrew to Simon his brother, We have found the Messias, who is called Christ; and he brought him to Jesus.
P. Cam, II A VINO…acceptable unto Thee. => P. Com. HAVING received Thy Sacrament, we suppliantly beseech Thee, O Lord, that, by the intercession of Andrew Thine Apostle, what we do in remembrance of his revered martyrdom, may profit us as a remedy. Through &c.¶Commemoration of St. Saturninus. MAY the reception of Thy Sacrament sanctify us, we beseech Thee, O Lord: and by the intercession of Thy Saints, render us acceptable unto Thee.
Wktrt JfoM…v*U => Where Mass is of St. Saturninus it is Laetabitur, page 304, with Prayers as above.

# ---- Nov 30, St. Andrew ----
[sancti.11_30_st_andrew]
cafl oa Hba => call on Him
For Uinre i nu distinctiun => For there is no distinction
for the Same is Lord over all. rich => for the same is Lord over all, rich
thaD 'jftll upor Lh Name => shall call upon the Name
without A preacher => without a preacher
followed H" => followed Him.
Scrip turn saith => Scripture saith
For There i no distinction => For there is no distinction
the Same is Lord => the same is Lord
'call upon The Name => call upon the Name
How. then. shall => How, then, shall
call oa Him => call on Him
believed I Or how => believed? Or how
good thine** I But => good things! But
YPB, verily => Yea, verily
gttw two => saw two
we belie vo onto…jastioe, => we believe unto justice,
bsw fieveth => believeth
P. Com, TTTE have received => P. Com. WE have received
saith. Whosoever => saith, Whosoever
Hob. 30.— §t. Jtnfcrfto the JtpoatU. =>
& Not* VII. Cl. 4, p. xvt. => See Note VII., Cl. 4, p. xvi.
/ireft, lllhl autwn, page 194. ' => Introit, Mihi autem, page 295.
1TE suj.pluintly entreat…for as. Through &c. => Collect. WE suppliantly entreat Thy Majesty, O Lord, that, even as the blessed Apostle Andrew was unto Thy Church a Preacher and Ruler, so now with Thee he may be a perpetual intercessor for us. Through &c.
M Adrtnt, Cvm-moritiim tWrto/. => (In Advent, Commemoration thereof.)
Au, DUETHREN. => Epistle, Rom. 10. BRETHREN,
Constitues &c., pag 295, trilh special 3rd. => Constitues &c., page 295, with special 3rd verse.
Offert., Xo. 1, page 237, Mihi autem fee. => Offert., No. 1, page 297, Mihi autem &c.
Secret. "MAY the holy prayer…Preface, No. 11, page 18. => Secret. MAY the holy prayer of the blessed Apostle Andrew, we beseech Thee, O Lord, render our Sacrifice pleasing unto Thee: that as it is solemnly offered in honour of him, it may be made acceptable by his merits. Through &c.¶Commemoration of Advent.¶Preface, No. 11, page 18.
and. we beseech Thee, that as onto Thy Saints…(Oottun. of Advent.} => 

# ---- Dec 2, St. Bibiana ----
[sancti.12_02_st_bibiana]
Dec. 2. — ST. BIBIANA…Ov. => Mass, Me exspectaverunt, page 341, all but the Collect.
°°atel…rewards => Collect. O GOD, the giver of all good things, Who in Thy servant Bibiana didst, to the flower of virginity, join the palm of martyrdom: do Thou by her intercession join our minds unto Thee by charity, that through the removal of dangers we may obtain the everlasting rewards. Through &c. (Commemoration of Advent.)

# ---- Dec 3, St. Francis Xavier ----
[sancti.12_03_st_francis_xavier]
Jenan said to Ilia disciples => Jesus said to His disciples
they Shalt Hpt-ak with => they shall speak with
they tuttl! lay => they shall lay
GOD, Who by the preaching…Comm. of Advou. => Collect. O GOD, Who by the preaching and miracles of blessed Francis, wast pleased to add unto Thy Church the nations of the Indies: mercifully grant, that we who venerate his glorious merits, may also follow the example of his virtues. Through &c. Commemoration of Advent.
Rpiittt, Brethren, with the heart 4ec.t pngo 379. => Epistle, Brethren, with the heart &c., page 379.
i, JtuttM at p*lnn Ac, pnye SSI => Gradual, Justus ut palma &c., page 332.
Jfsrt 1*. =>
Offert., Vanti* mea *c., p&g* 3SS. => Offert., Veritas mea &c., page 333.
tttr*. GRANT us…Throah &c. => Secret. GRANT us, we beseech Thee, Almighty God, that the Offering of our humility may both be pleasing unto Thee in honour of Thy Saints, and also purify us both in body and in mind. Through &c. Commemoration of Advent.¶Comm., Beatus servus &c., page 333.
f- * WE beset-ch Thm…Jrc. => P. Com. WE beseech Thee, Almighty God, that we, who have received a heavenly food, may, blessed Francis Thy Confessor interceding, thereby be protected from all adversity. Through &c. Commemoration of Advent.

# ---- Dec 4, St. Peter Chrysologus ----
[sancti.12_04_st_peter_chrysologus]
Man. In medio Sce. page 327, modified *tfollot: => Mass, In medio &c., page 327, modified as follows:
Collect. f GOD => Collect. O GOD
Pein J Chrysologus => Peter Chrysologus
Commemoration of Advent. Alto of 8t Barbara, Virgin antf Martyr, from the Matt, Loquebar, page 889. => ¶Commemoration of Advent. Also of St. Barbara, Virgin and Martyr, from the Mass, Loquebar, page 339.
Spittle, No. 3, page 828. — Gradual,…page 831. => Epistle, No. 3, page 328.¶Gradual, Ecce sacerdos &c., page 329, No. 2, with special verse at dagger.¶Offert., Justus, and Comm., Domine quinque, page 331.
In ckurehetifhere…p. 58*. => In churches where the Mass is of St. Barbara, it is Loquebar, p. 339.

# ---- Dec 5, Feria with Commemoration of St. Sabbas ----
[sancti.12_05_commem_st_sabbas]
OF THE WEEK-DAY…Sabbau,** above. => Of the week-day, with Commem. of St. Sabbas, Abbot, from the Mass, Os justi, p. 337; 3rd Prayer, No. 1, p. 5. In England, St. Birinus, Bp. of Dorchester, Oxfordshire.¶Mass, Statuit, p. 323, with Commem. of Advent, and of St. Sabbas, as above.

# ---- Dec 6, St. Nicholas ----
[sancti.12_06_st_nicholas]
wo seek => we seek
let an offer => let us offer
by each sacrifices => by such sacrifices
God favour => God's favour
Let as go forth => Let us go forth
to pome By Him => to come. By Him
w have wt here => we have not here
Introit, Statuit, page 823. => Introit, Statuit, page 323.
WUet. O GOD, Who didst adon: the blessed Pontiff J Nicholas => Collect. O GOD, Who didst adorn the blessed Pontiff Nicholas
Through. Comm. tf Advent. => Through &c. Commemoration of Advent.
BRETHREN: Remember => Epistle, Heb. 13. BRETHREN: Remember
l, Mmtt. 25, pa*re 824 — 0/ert. Verltas mea, page 300. => ¶Gospel, Matt. 25, page 324.¶Offert., Veritas mea, page 300.
SANCTIFY, we beseech => Secret. SANCTIFY, we beseech
thes U Gifts => these Gifts
offer ou the => offer on the
Oommtm. of Advent. => Commemoration of Advent.
Oomm. Kernel Jurxn, page 300. => Comm., Semel juravi, page 300.
AT the Sacrifice which we hnve received…tkc. => P. Com. MAY the Sacrifice which we have received on the festival of Thy holy Pontiff Nicholas, preserve us with an everlasting protection. Through &c. Commemoration of Advent.

# ---- Dec 7, St. Ambrose ----
[sancti.12_07_st_ambrose]
of the Immacvtate Conception of B. V. Mary. =>
Matt, crept Secret w/i P. Com., In medlo, paire 827 i => Mass, except Secret and P. Com., In medio, page 327 (Epistle, No. 3; Gradual, No. 2; and Offertory, Veritas mea).
Ko. Z.-Grui*of, No. t.—Offert., VenUn mea). => 
of Advent alto of Uu VtV*l, ut ntzt pay* => Commemoration of Advent: also of the Vigil, see next page.
i ALMIGHTY and everlasting God. do Thou, through A the inU'rcntion of bleHgnd Ambrose Thy Con fessor and Pontiff, r-nslr the Gifts offered unto Thy Majesty profitable unto our eternal gnlvation. => Secret. ALMIGHTY and everlasting God, do Thou, through the intercession of blessed Ambrose Thy Confessor and Pontiff, render the Gifts offered unto Thy Majesty profitable unto our eternal salvation.
Uomm. Hemel jurerl, paa 500. => Comm., Semel juravi, page 300.
P. Com. / GRANT, we beseech The, Almighty God. that we, V J who have r=csived the 8ncrament of our salva tion, may everywhere be helped by the prayers of blessed Ainbroee Thy Confeimor and Pontiff, in honour of whom w havf made thew OfferingB onto Thy Majnnty. Through &c. l. *** V*nt. Matt 1 Tb Book At. psre " => P. Com. GRANT, we beseech Thee, Almighty God, that we, who have received the Sacrament of our salvation, may everywhere be helped by the prayers of blessed Ambrose Thy Confessor and Pontiff, in honour of whom we have made these Offerings unto Thy Majesty. Through &c.¶Last Gospel, of the Vigil, viz., Matt. 1. The Book &c., page 469.

# ---- Dec 7, Vigil of the Immaculate Conception ----
[sancti.12_07_vigil_of_immaculate_conception]
fruu our iniquities => from our iniquities
For the Vigil oftke Immaculate Conception. =>
Collect. f GOD => Collect. O GOD
conception U preserve => conception preserve
festival Through => festival. Through
* MAY the prayer of the Immaculate Mother of God 111 commend => Secret. MAY the prayer of the Immaculate Mother of God commend
/. Com. pBANT => P. Com. GRANT
frailty; J that => frailty; that
Through the s&ine &c. => Through the same &c.

# ---- Dec 8, Immaculate Conception ----
[sancti.12_08_immaculate_conception]
with Him. forming => with Him, forming
heareth me. and => heareth me, and
fountains of water sprang => fountains of waters sprang
depths v, ere not => depths were not
at all tunes => at all times
delight if to be => delight is to be
when It- established => when He established
of old. before => of old, before
wut.-rh sprang => water sprang
estab lishcd => established
com pasBttl => compassed
ar-1 set => and set
Bless*! are => Blessed are
druw.salva tion => draw salvation
Now, therefore, 0 y children => Now, therefore, O ye children
ante & Virgin => to a Virgin
anti & Virgin => to a Virgin
DZCIMBKK 8. =>
Immaculate (Eotuepttan =>
of $. =>
f;oltt. f GOD, Wlio by the Virgin's Immaculate Coneep- J tion => O GOD, Who by the Virgin's Immaculate Conception
wonldsst also => wouldest also
unto Th with => unto Thee with
Through the same fe. Comm. ofA*K*t. => Through the same &c. Commemoration of Advent.
Luwn, fTIHE Lord possessed me from the beginning of His Pn*. 8. 1 ways, => Lesson, Prov. 8. THE Lord possessed me from the beginning of His ways,
In Vot9Jtmii…only, tkfm, => In Votive Masses the Gradual is said as above: but after Septuagesima it is said up to the asterisk only, then,
/ /'tstr ii. imt'dri => ¶In Easter-time instead of the Gradual is said:
Ailfiluia, alleluia, lu gloi -i => Alleluia, alleluia. Tu gloria
LAT that time, The Anjjei Gabriel WHH sent from * A God => AT that time, The Angel Gabriel was sent from God
T ECEIVB => RECEIVE
which we It offer => which we offer
biassed Virgin => blessed Virgin
stai of sin => stain of sin
Comvum. of Advent. — Preface, No. 10, page 17; *tertwg Immaculate Conception where proper. => ¶Commemoration of Advent.¶Preface, No. 10, page 17; inserting Immaculate Conception where proper.
P. OHM. "MAY => P. Com. MAY
0 ill Lord => O Lord
Through dec. Comtmet*. ofAdva*t. => Through &c. Commemoration of Advent.

[sancti.12_08_immaculate_conception.introit#la]
ALL => GAUDENS gaudebo in Domino, et exultabit anima mea in Deo meo: quia induit me vestimentis salutis, et indumento justitiae circumdedit me, quasi sponsam ornatam monilibus suis. Ps. Exaltabo te, Domine, quoniam suscepisti me: nec delectasti inimicos meos super me.
[sancti.12_08_immaculate_conception.introit]
ALL => REJOICING, I will rejoice in the Lord, and my soul shall exult in my God: for He hath clothed me with the raiment of salvation, and covered me with the vesture of justice, as a bride adorned with her jewels. Ps. I will extol Thee, O Lord, because Thou hast upheld me: and hast not made mine enemies to rejoice over me.
[sancti.12_08_immaculate_conception.gradual#la]
ALL => Benedicta es tu, Virgo Maria, a Domino Deo excelso, prae omnibus mulieribus super terram. Tu gloria Jerusalem, tu laetitia Israel, tu honorificentia populi nostri. Alleluia, alleluia. Tota pulchra es, Maria: et macula originalis non est in te. Alleluia.
[sancti.12_08_immaculate_conception.gradual]
ALL => Blessed art thou, O Virgin Mary, by the Lord the most high God above all women upon the earth. Thou art the glory of Jerusalem, thou the joy of Israel, thou the honour of our people. Alleluia, alleluia. All fair art thou, O Mary: and the first stain is not in thee. Alleluia.
[sancti.12_08_immaculate_conception.gradual#rub]
ALL => 
[sancti.12_08_immaculate_conception.lesson]
fountains of water sprang => fountains of waters sprang
heareth me. and => heareth me, and
[sancti.12_08_immaculate_conception.gradual_02#la]
ALL => Fundamenta ejus in montibus sanctis: diligit Dominus portas Sion super omnia tabernacula Jacob. Gloriosa dicta sunt de te, Civitas Dei. Homo natus est in ea, et ipse fundavit eam Altissimus.
[sancti.12_08_immaculate_conception.gradual_02]
ALL => Her foundations are in the holy mountains: the Lord loveth the gates of Sion above all the tabernacles of Jacob. Glorious things are said of thee, O City of God. A man is born in her, and the Most High Himself hath founded her.
[sancti.12_08_immaculate_conception.gradual_02#rub]
ALL => In Votive Masses the Gradual is said as above: but after Septuagesima it is said up to the asterisk only, then:
[sancti.12_08_immaculate_conception.alleluia#la]
ALL => Alleluia, alleluia. Tu gloria Jerusalem, tu laetitia Israel, tu honorificentia populi nostri. Alleluia. Tota pulchra es, Maria, et macula originalis non est in te. Alleluia.
[sancti.12_08_immaculate_conception.alleluia]
ALL => Alleluia, alleluia. Thou art the glory of Jerusalem, thou the joy of Israel, thou the honour of our people. Allel. All fair art thou, O Mary, and the first stain is not in thee. Alleluia.
[sancti.12_08_immaculate_conception.alleluia#rub]
ALL => In Easter-time instead of the Gradual is said:
[sancti.12_08_immaculate_conception.offertory#la]
ALL => Ave, Maria, gratia plena: Dominus tecum: benedicta tu in mulieribus. Alleluia.
[sancti.12_08_immaculate_conception.offertory]
ALL => Hail, Mary, full of grace: the Lord is with thee; blessed art thou among women. Alleluia.
[sancti.12_08_immaculate_conception.communion#la]
ALL => Gloriosa dicta sunt de te, Maria: quia fecit tibi magna qui potens est.
[sancti.12_08_immaculate_conception.communion]
ALL => Glorious things are said of thee, O Mary: for He that is mighty, hath done great things to thee.

# ---- Dec 9 to 20, Octave days and short entries ----
[sancti.12_09_octave_immaculate_conception_day2]
Dec. 9.…page 6. => Of the Octave of the Immaculate Conception. Mass as on the Feast, page 384; 2nd Prayer of Advent, and 3rd of the Holy Ghost, page 6.
[sancti.12_10_octave_immaculate_conception_day3]
Dec. 10.…page 208. => Of the Octave. Mass, page 384; Commemoration of Advent and of St. Melchiades, Pope and Martyr, from the Mass, Statuit, page 298.
[sancti.12_11_st_damasus]
Dec. 11.— ST. DAM ASUS, POPI. =>
MOM, Sacerdotes, page 3 5, excrptiny at follow*: => Mass, Sacerdotes, page 325, excepting as follows:
GWtoet. T1 EAR our prayers, O Lord, and blessed Dtiraasua Th; n Confessor and Pontifl interceding, mercifully gran* us pardon and peace. Through Sec.— Comm. of Oct. and Advent. => Collect. HEAR our prayers, O Lord, and blessed Damasus Thy Confessor and Pontiff interceding, mercifully grant us pardon and peace. Through &c. Commemoration of the Octave and of Advent.
Spittle, Heb. 7, page 326.- Gradual, Ecce sacerdos, page 324. => Epistle, Heb. 7, page 326.¶Gradual, Ecce sacerdos, page 324.
Ootpel, Matt. 24, page 327.— Offert., luveni David, page 886. => Gospel, Matt. 24, page 327.¶Offert., Inveni David, page 325.
Secret, May the offering i-c. page S45. => Secret, May the offering &c., page 345.
Communio. Domine qulnque te, page 381. => Comm., Domine quinque &c., page 331.
f. Cm*. GRANT unto…Through dw. => P. Com. GRANT unto Thy faithful people, we beseech Thee, O Lord, ever to rejoice in the veneration of Thy Saints, and to be protected by their continual supplications. Through &c.
[sancti.12_12_octave_immaculate_conception_day5]
Dae. It.— Or TB OPT A TE. - Jf M Ute. t. => Of the Octave. Mass as on Dec. 9.
[sancti.12_13_st_lucy]
Dec. 13.— ST. LUCY, VIRGIN AND MARTYR. =>
JfoM, iMlexmti…amd Atk**t. => Mass, Dilexisti (in Collect, add 'Martyr'), page 344, except as below. Commem. of the Octave and of Advent.
6r*awai, Dflexiatl…Ml. => Gradual, Dilexisti, page 339, altering the verse at the dagger to Diffusa &c.¶Gospel, Matt. 13, page 342.¶Offert., Offerentur, and Comm., Principes, page 341.
[sancti.12_14_octave_immaculate_conception_day7]
Dec. 14.…with a => Of the Octave, as on Dec. 9. But if Ember-Wednesday fall on this day, the Mass is of the Ember-day, with a
of tkt'Octait…zvli => Commemoration of the Octave and 3rd Prayer of the Holy Ghost. See also paragraph 8, 'Notes and Directions,' page xvii.
[sancti.12_15_octave_day_immaculate_conception]
Dec. 15.…wst*t. => Octave of the Immaculate Conception of the B. V. M. Mass as on the Feast, page 384, with Commemoration of Advent.
Wkm tm**r-…XTU => When Ember-Wednesday falls on this day, see paragraph 8, 'Notes and Directions,' page xvii.
[sancti.12_16_st_eusebius]
Dec.!.…Advtnt => Mass, Sacerdotes, page 301, with Commemoration of Advent.
[sancti.12_18_expectation_bvm]
THE EXPKCTATION OF TUB B. V. MARY. =>
Dc. 18.— IFAfl-t ipecially autkorittd. => Where specially authorized.
Mint, ItoraUs…Advtnt. => Mass, Rorate, page 286; with the alterations in the Introit and Gradual there notified. Commemoration of Advent.
[sancti.12_20_vigil_of_st_thomas]
Uau, Kgo autsm…xvii. => Mass, Ego autem, page 293, with Commemoration of Advent. If, however, the Vigil falls on an Ember-day, the Vigil is only commemorated. See Note V., Cl. 4, p. xiii; VI., 2, 3, p. xv; VIII., p. xvii.

# ---- Dec 21, St. Thomas ----
[sancti.12_21_st_thomas]
in th Lord => in the Lord
glee. 2i.— §t. Qhom** the =>
-:'. //., 4, 1- XVI. => See Note VII., 4, p. xvi.
Auroii, rodt- 4. /TMI tkt Utu, Mibl autem, pase tM. => Introit, Gradual &c., from the Mass, Mihi autem, page 295.
Cisfi GRANT n,…MML of AJ => Collect. GRANT us, we beseech Thee, O Lord, to glory in the solemnity of Thy blessed Apostle Thomas, that we may ever both be helped by his patronage, and also imitate his faith with due devotion. Through &c. Commemoration of Advent.
IkRETUIiBN: Te are DOW no more gneU and * 1 tranxeni, bat => Epistle, Eph. 2. BRETHREN: Ye are now no more guests and strangers, but
fellow ritizeim with the tiaiuU %jU ueuiovn of the houvehold of God. being Imilt upon ti. => fellow-citizens with the Saints, and members of the household of God, being built upon the
Gradual, Nixni* honoratt…page 297. => Gradual, Nimis honorati, No. 2, p. 296, with the special 3rd verse.¶Gospel, John 20. At that time, Thomas, one of the Twelve, who is called Didymus &c., as in the 14th line of the Gospel at page 188, and as far as the mark asterisk.¶Offert., In omnem, No. 2, page 297.
fere*. WE render…page 18. => Secret. WE render unto Thee, O Lord, the duty of our service, suppliantly beseeching, that Thou wouldest protect Thy Gifts in us by the prayers of the blessed Apostle Thomas: on the feast of whose honoured martyrdom we offer unto Thee this Sacrifice of praise. Through &c.¶Commemoration of Advent.¶Preface, No. 11, page 18.
P. Com. TE with us => P. Com. BE with us
Thomas 13 the Apostle => Thomas the Apostle
Com.mem. of Advent. => Commemoration of Advent.
Dec. 24 to 31.— Seepage 4e7. => Dec. 24 to 31. See pages 48 to 67.
JH. 1 to 10.— -Seepage* 8 to 7± => Jan. 1 to 10. See pages 68 to 72.
[sancti.12_21_st_thomas.mass_reference]
ALL => See Note VII., 4, p. xvi.
[sancti.12_21_st_thomas.introit]
ALL => Introit, Gradual &c., from the Mass, Mihi autem, page 295.
[sancti.12_21_st_thomas.communion#la]
ALL => Mitte manum tuam et cognosce loca clavorum, et noli esse incredulus sed fidelis.
[sancti.12_21_st_thomas.communion]
ALL => Put in thy hand, and know the place of the nails, and be not faithless but believing.

[sancti.11_30_st_andrew]
we belie vo onto…jastioe, => we believe unto justice,
bsw fieveth => believeth
P. Com, TTTE have received => P. Com. WE have received
Vf rejoicing in the => ¶rejoicing in the
[sancti.11_30_st_andrew.postcommunion]
ALL => WE have received the Divine Mysteries, O Lord, rejoicing in the festival of blessed Andrew: and, we beseech Thee, that as unto Thy Saints Thou makest them a source of glory, so unto us Thou wouldest make them a source of pardon. Through &c.
[sancti.11_30_st_andrew.postcommunion#rub]
ALL => Commemoration of Advent.
[sancti.11_30_st_andrew.communion#la]
ALL => Venite post me, faciam vos fieri piscatores hominum; at illi continuo, relictis retibus, secuti sunt Dominum.
[sancti.11_30_st_andrew.communion]
ALL => Come ye after me, I will make you fishers of men: and they straightway leaving their nets, followed the Lord.
[sancti.12_03_st_francis_xavier.introit#la]
ALL => Loquebar de testimoniis tuis in conspectu regum, et non confundebar: et meditabar in mandatis tuis, quae dilexi nimis. Ps. Laudate Dominum, omnes gentes: laudate eum omnes populi: quoniam confirmata est super nos misericordia ejus, et veritas Domini manet in aeternum.
[sancti.12_03_st_francis_xavier.introit]
ALL => I spoke of Thy testimonies before kings, and was not put to shame: and I meditated on Thy commandments, which I loved exceedingly. Ps. Praise the Lord, all ye nations: praise Him, all ye people: because His mercy is confirmed upon us, and the truth of the Lord endureth for ever.
[sancti.12_06_st_nicholas.gradual#la]
ALL => Inveni David servum meum, oleo sancto meo unxi eum: manus enim mea auxiliabitur ei, et brachium meum confortabit eum. Nihil proficiet inimicus in eo, et filius iniquitatis non nocebit ei. Alleluia, alleluia. Justus ut palma florebit: sicut cedrus Libani multiplicabitur. Alleluia.
[sancti.12_06_st_nicholas.gradual]
ALL => I have found David my servant, with my holy oil have I anointed him: for my hand shall help him, and mine arm shall strengthen him. The enemy shall not prevail against him, nor the son of iniquity hurt him. Alleluia, alleluia. The just man shall flourish like a palm-tree: as a cedar of Libanus shall he be multiplied. Alleluia.

# ---- Global fixes ----
[*]
onto => unto
# ---- Slice 2b (February) Westminster wording diffs on `dr:` Scripture readings ----
[sancti.02_01_st_ignatius_of_antioch.epistle]
Who then shall => BRETHREN, Who shall
(As it is written: For thy sake => (As it is written, For Thy sake
all the day long. We => all the day long: we
overcome, because of him => overcome because of Him
nor might, Nor height, nor depth, nor any other creature, shall => nor might, nor height, nor depth, nor any other creature shall

[sancti.02_02_purification_bvm.lesson]
Behold I send my angel => THUS saith the Lord God, Behold I send mine Angel
whom you seek, and the angel of the testament, whom you desire, shall come to his temple. => whom ye seek, and the Angel of the Testament, whom ye desire, shall come to His Temple.
Behold he cometh, saith the Lord of hosts. And => Behold, He cometh, saith the Lord of Hosts; and
day of his coming? => day of His coming?
see him? for he is => see Him? For He is
fuller’s herb: And he shall => fullers' herb; and He shall
and he shall purify the sons of Levi, => and shall purify the sons of Levi,
and shall refine them as gold, and as silver, => and refine them as gold and as silver,
in the ancient years. => in the ancient years; saith the Lord Almighty.

[sancti.02_02_purification_bvm.gospel]
And after the days of her purification, according to the law of Moses, were accomplished, they carried him to Jerusalem, to present him to the Lord: As => AT that time: After the days of Mary's purification, according to the law of Moses, were accomplished, they carried Jesus to Jerusalem, to present Him to the Lord; as
in the law of the Lord: Every male opening the womb shall be called holy to the Lord: And => in the Law of the Lord, Every male opening the womb shall be called holy to the Lord; and
in the law of the Lord, a pair of turtledoves, or two young pigeons: And behold there was => in the Law of the Lord, A pair of turtle doves, or two young pigeons. And behold, there was
consolation of Israel; and the Holy Ghost => consolation of Israel, and the Holy Ghost
seen the Christ of the Lord. => seen the Lord's Christ.
when his parents brought in the child Jesus, to do for him according to the custom of the law, He also took him => when His parents brought in the child Jesus, to do for Him according to the custom of the Law, he also took Him
and said: Now thou dost dismiss thy servant, O Lord, according to thy word in peace; Because my eyes have seen thy salvation, Which thou hast prepared before the face of all peoples: A light to the revelation of the Gentiles, and the glory of thy people Israel. => and said, Now lettest Thou Thy servant depart, O Lord, in peace, according to Thy word; because mine eyes have seen Thy salvation, which Thou hast prepared before the face of all peoples; a light to enlighten the Gentiles, and the glory of Thy people Israel.

[sancti.02_05_st_agatha.epistle]
For see your vocation, brethren, that there => BRETHREN: See your vocation, how there
But the foolish => but the foolish
that he may confound => that He may confound
the strong. And the base things of the world, and the things that are contemptible, hath God chosen, and things that are not, that he might bring to nought things that are: That no flesh should glory in his sight. => the strong: and the base things of the world, and those that are contemptible hath God chosen, and things that are not, that He might bring to nought the things that are: that no flesh should glory in His sight.
But of him are you in Christ Jesus, who of God => But of Him are ye in Christ Jesus, Who from God
and redemption: That, as it is written: => and redemption: that, as it is written,

[sancti.02_05_st_agatha.gospel]
And there came to him the Pharisees tempting him, and saying: => AT that time: The Pharisees came to Jesus, tempting Him, and saying,
Who answering, said to them: => Who answering said to them,
said to them: => said to them,
that he who made man from the beginning, Made them male and female? And he said: => that He who made man from the beginning, made them male and female? And that He said,
let no man put asunder. => let not man put asunder.
They say to him: => They say to Him,
He saith to them: => He saith to them,
your wives: but from => your wives; but from
say unto him: => say unto Him,
Who said to them: => Who said to them,
mother’s womb => mother's womb
for the kingdom of heaven. => for the Kingdom of Heaven.

[sancti.02_12_seven_holy_founders.gospel]
Then Peter answering, said to him: => AT that time Peter said to Jesus,
and have followed thee: what therefore shall we have? => and have followed Thee: what, therefore, shall we have?
And Jesus said to them: Amen, I say to you, that you, who have followed me, => And Jesus said unto them, Amen I say unto you, That ye who have followed me,
Son of man shall sit on the seat of his majesty, you also shall sit on twelve seats => Son of Man shall sit on the throne of His Majesty, ye also shall sit on twelve thrones,
or lands for my name’s sake, => or lands, for my Name's sake,
for my name’s sake, => for my Name's sake,
and shall possess life everlasting. => and possess everlasting life.

[sancti.02_24_st_matthias.lesson]
In those days Peter rising up in the midst of the brethren, said: (now the number of persons together was about an hundred and twenty:) Men, brethren, the scripture must needs be fulfilled, which the Holy Ghost spoke before by the mouth of David concerning Judas, => IN those days: Peter rising in the midst of the brethren, said (now the number of persons together was about an hundred and twenty), Men and Brethren, the Scripture must needs be fulfilled which the Holy Ghost, by the mouth of David, spoke before concerning Judas,
Who was numbered with us, => who was numbered with us,
And he indeed hath possessed a field of the reward of iniquity, and being hanged, burst asunder in the midst: and all his bowels gushed out. And it became known to all the inhabitants of Jerusalem: so that the same field was called in their tongue, Haceldama, that is to say, The field of blood. => And he indeed possessed a field of the reward of iniquity: and, being hanged, burst asunder in the midst, and all his bowels gushed out. And it was known to all the inhabitants of Jerusalem, so that the same field was called in their tongue, Haceldama, that is to say, the Field of Blood.
book of Psalms: Let their habitation become desolate, and let there be none to dwell therein. And his bishopric let another take. => Book of Psalms, Let their habitation become desolate, and let there be none to dwell therein: and his bishopric, let another take.
Wherefore of these men who have companied => Wherefore, of these men that have companied
Beginning from the baptism of John, until the day wherein he was taken up from us, one of these must be made a witness with us of his resurrection. => beginning from the baptism of John, until the day wherein He was taken up from us, must one of these be made a witness with us of His Resurrection.
they said: Thou, Lord, who knowest the hearts of all men, shew whether of these two thou hast chosen, To take the place of this ministry and apostleship, from which Judas hath by transgression fallen, => they said, Thou, Lord, that knowest the hearts of all men, show whether of these two Thou hast chosen to take the place of this ministry and apostleship, from which Judas by transgression fell,
And they gave them lots, and => And they gave them lots: and
eleven apostles. => eleven Apostles.


# ---- Slice 3a (March): Westminster-vs-DR diff errata for `dr:` readings ----
[sancti.03_18_st_gabriel.lesson]
As I was yet speaking in prayer, behold => IN those days: Behold
swiftly touched me => swiftly, touched me
and said: O Daniel, => and said, O Daniel,
came forth: and I am come => came forth; and I am come
to shew it to thee => to shew it unto thee
therefore do thou mark => do thou therefore mark
and sin may have an end, and iniquity may be abolished; and everlasting justice may be brought; and vision and prophecy may be fulfilled; and the saint of saints may be anointed. => and sin have an end, and iniquity be abolished, and everlasting justice may be brought, and vision and prophecy be fulfilled, and the Saint of Saints be anointed.
Christ the prince, there shall be seven weeks, and sixty-two weeks: => Christ the Prince, there shall be seven weeks, and threescore and two weeks:
And after sixty-two weeks Christ shall be slain: and the people that shall deny him shall not be his. => And after threescore and two weeks shall Christ be slain: and the people that shall deny Him shall not be His.
destroy the city and the sanctuary: => destroy the City and the Sanctuary:
end of the war the appointed desolation. => end of the war, the appointed desolation.

[sancti.03_27_st_john_damascene.gospel]
And it came to pass => AT that time: It came to pass
on another sabbath, that he entered into the synagogue, => on another Sabbath, that He entered into the Synagogue,
And there was a man, => And a man was there,
the scribes and Pharisees watched if he would heal on the sabbath; => the Scribes and Pharisees watched if He would heal on the Sabbath:
against him. But he knew => against Him. But He knew
withered hand: Arise, => withered hand, Arise,
said to them: I ask => said to them, I ask
on the sabbath days => on the Sabbath-days
to destroy? And => to destroy. And
he said to the man: Stretch => He said to the man, Stretch
and they talked one with another, => and talked one with another,

[sancti.03_28_st_john_of_capistran.gospel]
Then calling together the twelve apostles, he gave => AT that time: Calling together the twelve Apostles, Jesus gave
And he sent them => And He sent them
kingdom of God, => Kingdom of God
And he said to them: Take => And He said to them, Take
journey; neither => journey, neither
And whatsoever house you shall enter into, abide there, => And into whatsoever house ye shall enter, there abide,
dust of your feet, for a testimony => dust of your feet for a testimony
And going out, they => And going out they
preaching the gospel, and healing every where. => preaching the Gospel and healing everywhere.

# ---- Slice 3b (April): Westminster-vs-DR diff errata for `dr:` readings ----
[sancti.04_28_st_paul_of_the_cross.epistle]
For Christ sent me => BRETHREN: Christ sent me
preach the gospel: => preach the Gospel:
cross of Christ => Cross of Christ
word of the cross, to them => word of the Cross, unto them
but to them that are saved, that is, to us, => but unto them that are saved, that is, unto us,
it is written: I will => it is written, I will
wisdom: But we preach => wisdom: but we preach
Christ crucified, unto the Jews => Christ crucified: unto the Jews
stumblingblock, and unto the Gentiles foolishness: But unto => stumbling-block, and unto the Gentiles, foolishness: but unto
foolishness of God is wiser than men; and the weakness of God is stronger than men. => foolishness of God, is wiser than men: and the weakness of God, is stronger than men. (The next sentence is only added on the Feast of St. Justin, April 14.)
But of him are you in Christ Jesus, who of God => But of Him are ye in Christ Jesus, Who of God
redemption: => redemption.
# ---- Slice 4a (May): Westminster-vs-DR diff errata for `dr:` readings ----
[sancti.05_01_sts_philip_and_james.gospel]
Let not your heart be troubled. You => AT that time, Jesus said to His disciples: Let not your heart be troubled: ye
house there are many mansions. If not, I would have told you: because I go => house are many mansions. If not, I would have told you, that I go
if I shall go, and prepare a place for you, I will come again, and will take you to myself; that where I am, you also may be. => if I go and prepare a place for you, I will come again, and will take you to myself, that where I am, there ye also may be.
go you know, and the way you know. => go, ye know, and the way ye know.
saith to him: Lord, we know not whither thou goest; => saith to Him, Lord, we know not whither Thou goest;
saith to him: I am the way, and the truth, and the life. No man cometh to the Father, => saith to him, I am the way, and the truth, and the life. No man cometh unto the Father,
If you had known me, you would without doubt have known my Father also: and from henceforth you shall know him, and you have seen him. => If ye had known me, ye would without doubt have known my Father also: and from henceforth ye shall know Him; and ye have seen Him.
saith to him: Lord, shew us the Father, => saith to Him, Lord, show us the Father,
saith to him: Have I been so long a time with you; and have you not known me? Philip, he that seeth me seeth the Father also. How sayest thou, Shew us the Father? => saith to him, So long a time have I been with you, and have ye not known me? Philip, he that seeth me, seeth the Father also. How sayest thou, Show us the Father?
Do you not believe, that I am in the Father, and the Father in me? => Believe ye not that I am in the Father, and the Father is in me?
Father who abideth in me, he doth the works. => Father, Who abideth in me, He doeth the works.
Believe you not => Believe ye not
Otherwise believe for the very works’ sake. Amen, amen I say to you, he that believeth in me, the works that I do, he also shall do; and greater than these shall he do. Because I go to the Father: and whatsoever you shall ask the Father in my name, that will I do: that the Father may be glorified in the Son. => Otherwise, believe for the very works' sake. Amen, amen, I say to you, he that believeth in me, the works that I do, he also shall do: and greater than these shall he do: because I go to the Father. And whatsoever ye shall ask the Father in my Name, that will I do.

[sancti.05_02_st_athanasius.epistle]
For we preach not ourselves, => BRETHREN: We preach not ourselves,
Christ our Lord; => Christ our Lord:
God, who commanded => God, Who commanded
darkness, hath shined => darkness, hath shined
are not distressed; we are straitened, but are not destitute; We => are not distressed: we are straitened, but not destitute: we
are not forsaken; we are cast down, but we perish not: Always => are not forsaken: we are cast down, but we perish not: always
Jesus’ sake; => Jesus' sake:
it is written: I believed, for which cause I have spoken; we also believe, for which cause we speak also: Knowing that he => it is written, I believed, wherefore also I have spoken: we also believe, for which cause we also speak. Knowing that He

[sancti.05_02_st_athanasius.gospel]
And when they shall persecute => AT that time, Jesus said to His disciples: When they shall persecute
another. Amen I say to you, you shall not => another. Amen I say to you, ye shall not
Son of man come. => Son of Man come.
goodman of the house Beelzebub, how much more them of his household? => master of the house Beelzebub, how much more shall they call them of his household?
not. For nothing => not. For nothing
That which I tell you in the dark, speak => What I tell you in darkness, speak
and that which you hear in the ear, preach ye upon the housetops. And fear ye not them that kill the body, and are not able to kill the soul: but rather fear him => and what ye hear in the ear, preach ye upon the house-tops. And fear not them that kill the body, but are not able to kill the soul: but rather fear Him

[sancti.05_03_finding_of_holy_cross.gospel]
And there was a man => AT that time: There was a man
came to Jesus by night, and said to him: Rabbi, => came unto Jesus by night, and said to Him, Rabbi,
thou dost, unless => thou doest, unless
from God; for => from God: for
answered, and said to him: Amen, amen I say to thee, => answered and said to him, Amen, amen, I say unto thee,
kingdom of God. => Kingdom of God.
saith to him: How => saith to Him, How
can he enter => Can he enter
mother’s womb => mother's womb
Jesus answered: Amen, amen I say to thee, => Jesus answered, Amen, amen, I say unto thee,
flesh; and => flesh: and
Wonder not, that I said to thee, you must => Marvel not, that I said to thee, Ye must
will; and thou hearest his voice, but thou knowest not whence he cometh, and whither he goeth: => will: and thou hearest his voice, but knowest not whence he cometh or whither he goeth:
answered, and said to him: How => answered, and said to Him, How
answered, and said to him: Art => answered and said to him, Art
Amen, amen I say to thee, => Amen, amen, I say unto thee,
and you receive not => and ye receive not
and you believe not; how will you believe, if I shall speak to you heavenly things? => and ye believe not, how will ye believe, if I speak to you heavenly things?
he that descended from heaven, the Son of man who => He that came down from heaven, the Son of Man, Who
desert, so must the Son of man be lifted up: That whosoever believeth in him, may not perish; but may have => desert, even so must the Son of Man be lifted up, that whosoever believeth in Him may not perish, but have

[sancti.05_28_st_augustine_of_canterbury.epistle]
But having suffered many things before, and been shamefully treated (as you know) at Philippi, we had confidence => BRETHREN: We had confidence
gospel of God => Gospel of God
carefulness. For => carefulness. For
deceit: But as => deceit: but as
committed to us: even => committed to us, even
that the gospel => that the Gospel
God, who proveth => God, Who proveth
flattery, as you know; => flattery, as ye know;
witness: Nor sought => witness; nor sought
others. Whereas => others; whereas
apostles of Christ: but => Apostles of Christ: but
children: So desirous of you, => children. So being desirous of you,
because you were become => because ye were become
For you remember, => For ye remember,
# ---- Slice 4b (June): Westminster-vs-DR diff errata for `dr:` readings ----
[sancti.06_04_st_francis_caracciolo.lesson]
But the just man => THE just man
nor counted by the number of years: but the understanding of a man is grey hairs. And a spotless life is old age. He pleased God and was beloved, and living among sinners he was translated. => nor that counted by the number of years; but the understanding of a man is grey hairs, and a spotless life is old age. He pleased God, and was beloved: and living among sinners, was translated.
time: For his soul pleased God: therefore he hastened to bring him out of the midst of iniquities: but the people see this, and understand not, nor lay up such things in their hearts: That the grace of God, and his mercy is with his saints, and that he hath respect to his chosen. => time: for his soul pleased God: therefore hastened He to bring him out of the midst of iniquities. (What follows is added only on the Feast of St. Stanislas Kostka, or when specially directed.) But the people see this, and understand not, nor lay up such things in their hearts, that the grace of God, and His mercy is with His saints, and that He hath respect to His Elect.
[sancti.06_05_st_boniface_of_mainz.lesson]
Let us now praise men of renown, and our fathers in their generation. The Lord hath wrought great glory through his magnificence => LET us praise the men of renown, and our fathers in their generation. The Lord hath wrought great glory through His magnificence
prophets, And ruling => prophets, and ruling
scriptures. Rich men in virtue, studying beautifulness: => Scriptures. Men rich in virtue, lovers of beautifulness:
And there are some, of whom there is no memorial: who are perished, as if they had never been: and are become as if they had never been born, and their children with them. But these were men of mercy, whose godly deeds have not failed: Good things continue with their seed, Their posterity => and there are some, of whom there is no memorial: who are perished, as if they had never been: and are born, as if they had never been born, and their children with them. But these are men of mercy, whose godly deeds have not failed: good things continue with their seed: their posterity
covenants. And their children => covenants; and their children
Let the people shew forth their wisdom, and the church declare => Their wisdom let the people tell forth, and the Church declare
[sancti.06_11_st_barnabas.lesson]
And the hand of the Lord was with them: and a great number believing, were converted to the Lord. And the tidings came to the ears of the church that was at Jerusalem, touching these things: and they sent Barnabas as far as Antioch. Who, when he was come, and had seen the grace of God, rejoiced: and he exhorted them all with purpose of heart to continue => IN those days: A great number of believers at Antioch were converted to the Lord. And the tidings came to the ears of the Church that was in Jerusalem touching these things: and they sent Barnabas as far as Antioch. Who, when he was come, and had seen the grace of God, rejoiced; and he exhorted them all, that with purpose of heart they would continue
in the Lord. For he was a good man, => in the Lord: for he was a good man,
Holy Ghost and of faith. And a great multitude was added to the Lord. And Barnabas went to Tarsus to seek Saul: whom, when he had found, he brought to Antioch. And they conversed there in the church a whole year; and they taught a great multitude, so => Holy Ghost, and of faith. And a great multitude was added to the Lord. And Barnabas went to Tarsus, to seek Saul; whom, when he had found, he brought to Antioch. And they conversed there in the Church a whole year; and they taught a great multitude; so
church which was at Antioch, prophets and doctors, among whom was Barnabas, and Simon who was called Niger, and Lucius of Cyrene, and Manahen, who was the foster brother of Herod the tetrarch, and Saul. And as they were ministering to the Lord, and fasting, the Holy Ghost said to them: Separate me Saul and Barnabas, for the work => Church which was at Antioch prophets and doctors, among whom was Barnabas, and Simon who was called Niger, and Lucius of Cyrene, and Manahen who was the foster-brother of Herod the Tetrarch, and Saul. And as they were ministering to the Lord and fasting, the Holy Ghost said unto them, Separate me Saul and Barnabas for the work
imposing their hands => laying their hands
[sancti.06_11_st_barnabas.gospel]
Behold I send you as sheep in the midst of wolves. Be ye therefore wise as serpents and simple as doves. But beware of men. For they will deliver you up in councils, and they will scourge you in their synagogues. And you shall be brought before governors, and before kings for my sake, for a testimony to them and to the Gentiles: => AT that time, Jesus said to His disciples, Behold, I send you forth as sheep in the midst of wolves. Be ye therefore wise as serpents, and simple as doves. But beware of men. For they will deliver you up in councils, and they will scourge you in their synagogues. And ye shall be brought before governors, and before kings, for my sake, for a testimony unto them and the Gentiles.
what to speak: for it shall be given you in that hour what to speak. For it is not you that speak, but the Spirit of your Father that speaketh in you. The brother also shall deliver up the brother to death, and the father the son: and the children => what ye shall speak, for it shall be given you in that hour what ye shall speak. For it is not ye that speak, but the Spirit of your Father that speaketh in you. And the brother shall deliver up the brother to death, and the father the son; and the children
death. And you shall be hated by all men for my name’s sake: => death; and ye shall be hated by all men for my Name's sake;
[sancti.06_20_st_silverius.epistle]
But you, my dearly beloved, be mindful of the words which have been spoken before by the apostles of our Lord Jesus Christ, Who told you, that in the last time there should come mockers, walking according to their own desires in ungodlinesses. These are they, who separate themselves, sensual men, having not the Spirit. But you, my beloved, => DEARLY beloved: Be mindful of the words which have been spoken before by the Apostles of our Lord Jesus Christ, who told you, that in the last time there should come mockers, walking according to their own desires in ungodliness. These are they who separate themselves, sensual men, having not the Spirit. But ye, beloved,
Keep yourselves in the love of God, waiting for the mercy => keep yourselves in the love of God, looking for the mercy
[sancti.06_21_st_aloysius_gonzaga.gospel]
And Jesus answering, said to them: You err, not knowing the Scriptures, nor the power of God. For in the resurrection they shall neither marry nor be married; but shall be as the angels of God in heaven. And concerning the resurrection of the dead, have you not read that which was spoken by God, saying to you: I am => AT that time, Jesus answering, said to the Sadducees: Ye err, not knowing the Scriptures, nor the power of God. For in the Resurrection they shall neither marry, nor be married; but shall be as the Angels of God in heaven. And concerning the resurrection of the dead, have ye not read that which was spoken by God, saying to you, I am
were in admiration at his doctrine. But the Pharisees hearing that he had silenced the Sadducees, came together: And one of them, a doctor of the law, asking him, tempting him: Master, which is the greatest commandment in the law? Jesus said to him: Thou => marvelled at His doctrine. But the Pharisees, hearing that He had silenced the Sadducees, came together; and one of them, a doctor of the Law, asked Him, tempting Him, Master, which is the great commandment in the Law? Jesus said to him, Thou
like to this: Thou shalt love thy neighbor as thyself. On these two commandments dependeth the whole law and the prophets. => like unto this, Thou shalt love thy neighbour as thyself. On these two commandments dependeth the whole Law and the Prophets.
[sancti.06_23_vigil_of_st_john_the_baptist.lesson]
And the word of the Lord came to me, saying: => IN those days: The word of the Lord came to me, saying,
And I said: Ah, ah, ah, Lord God: behold, I cannot speak, for I am a child. And the Lord said to me: Say not: I am a child: for thou shalt go to all that I shall send thee: and whatsoever I shall command thee, thou shalt speak. Be not afraid at their presence: for I am with thee to deliver thee, saith the Lord. And the Lord put forth his hand => And I said, Ah, ah, ah, Lord God: behold, I cannot speak, for I am a child. And the Lord said unto me, Say not, I am a child: for thou shalt go to all that I shall send thee: and whatsoever I command thee, thou shalt speak. Be not afraid at their presence: for I am with thee to deliver thee, saith the Lord. And the Lord put forth His hand
to me: Behold I have given my words in thy mouth: Lo, I have set thee this day over the nations, and over the kingdoms, to root up, and pull down, and to waste, and to destroy, and to build, and to plant. => unto me, Behold I have put my words in thy mouth: Lo, I have set thee this day over the nations, and over kingdoms, to root up, and to pull down, and to waste, and to destroy, and to build, and to plant, saith the Lord Almighty.
[sancti.06_23_vigil_of_st_john_the_baptist.gospel]
There was in the days of Herod, the king of Judea, a certain priest named Zachary, of the course of Abia; and his wife was of the daughters of Aaron, and her name Elizabeth. => THERE was, in the days of Herod, the King of Judea, a certain Priest named Zacharias, of the course of Abia, and his wife was of the daughters of Aaron, and her name was Elizabeth.
According to the custom of the priestly office, it was his lot to offer incense, going into the temple of the Lord. And all the multitude of the people was praying without, at the hour of incense. And there appeared to him an angel of the Lord, standing on the right side of the alter of incense. And Zachary seeing him, was troubled, => according to the custom of the priestly office, it was his lot to offer incense, going into the temple of the Lord; and all the multitude of the people were praying without at the hour of incense. And there appeared to him an Angel of the Lord, standing on the right side of the Altar of incense. And Zacharias seeing him was troubled,
angel said to him: Fear not, Zachary, for thy prayer is heard; and thy wife Elizabeth shall bear thee a son, and thou shalt call his name John: And thou shalt have joy and gladness, and many shall rejoice in his nativity. For he shall be great before the Lord; and shall drink no wine nor strong drink: => Angel said unto him, Fear not, Zacharias, for thy prayer is heard; and thy wife Elizabeth shall bear thee a son, and thou shalt call his name John; and thou shalt have joy and gladness, and many shall rejoice in his nativity. For he shall be great before the Lord: and shall drink no wine nor strong drink;
go before him => go before Him
[sancti.06_24_nativity_of_st_john_the_baptist.lesson]
Give ear, ye islands, and hearken, ye people from afar. The Lord hath called me from the womb, from the bowels of my mother he hath been mindful of my name. And he hath made my mouth like a sharp sword: in the shadow of his hand he hath protected me, and hath made me as a chosen arrow: in his quiver he hath hidden me. => LISTEN, O ye isles, and hearken, O ye people from afar: The Lord hath called me from the womb, from my mother's womb hath He been mindful of my name. And He hath made my mouth like a sharp sword, in the shadow of His hand hath He protected me; and He hath made me as a chosen shaft, in His quiver hath He hid me.
And he said to me: Thou art my servant Israel, => And He said unto me, Thou art my servant, O Israel,
formed me from the womb to be his servant, that I may bring back Jacob unto him, and Israel will not be gathered together: and I am glorified in the eyes of the Lord, and my God is made my strength. And he said: It is a small thing that thou shouldst be my servant to raise up the tribes of Jacob, and to convert the dregs of Israel. Behold, I have given thee to be the light of the Gentiles, that thou mayst be my salvation even to the farthest part of the earth. => formed me from the womb to be His servant, Behold, I have given thee for a light to the Gentiles, that thou mayest be my salvation even unto the farthest ends of the earth.
Thus saith the Lord the redeemer of Israel, his Holy One, to the soul that is despised, to the nation that is abhorred, to the servant of rulers: Kings shall see, and princes shall rise up, and adore for the Lord’s sake, because he is faithful, and for the Holy One of Israel, who hath chosen thee. => Kings shall see, and Princes shall rise up, and adore because of the Lord, and the Holy One of Israel, Who hath chosen thee.
[sancti.06_24_nativity_of_st_john_the_baptist.gospel]
Now Elizabeth’s full time of being delivered was come, and she brought forth a son. And her neighbours and kinsfolks heard that the Lord had shewed his => ELIZABETH'S full time of being delivered was come, and she brought forth a son. And her neighbours and kinsfolk heard that the Lord had showed His
name Zachary. And his mother answering, said: Not so; but he shall be called John. And they said to her: There is none of thy kindred that is called by this name. And they made signs to his father, how he would have him called. And demanding a writing table, he wrote, saying: John is his name. And they all wondered. => name, Zacharias. And his mother answering, said, Not so, but he shall be called John. And they said to her, There is none of thy kindred that is called by that name. And they made signs to his father, how he would have him called. And demanding a writing-table, he wrote, saying, John is his name. And they all marvelled.
tongue loosed, and he spoke, blessing God. And fear came upon all their neighbours; and all these things were noised abroad over all the hill country of Judea. And all they that had heard them laid them up in their heart, saying: What an one, think ye, shall this child be? For the hand of the Lord was with him. And Zachary his father => tongue loosed: and he spoke, blessing God. And fear came upon all their neighbours; and all these things were noised abroad over all the hill-country of Judea; and all they that had heard them, laid them up in their hearts, saying, What an one, think ye, shall this child be? For the hand of the Lord was with him. And Zacharias his father
prophesied, saying: Blessed be the Lord God of Israel; because he hath visited and wrought the redemption of his people: => prophesied, saying, Blessed be the Lord God of Israel, because He hath visited and wrought the redemption of His people.
[sancti.06_28_vigil_of_sts_peter_and_paul.lesson]
Now Peter and John went up into the temple at the ninth hour of prayer. And a certain man who was lame from his mother’s womb, was carried: whom they laid every day at the gate of the temple, which is called Beautiful, that he might ask alms of them that went into the temple. He, when he had seen Peter and John about to go into the temple, => IN those days: Peter and John went up into the Temple at the ninth hour of prayer. And a certain man who was lame from his mother’s womb, was carried; whom they laid every day at the gate of the Temple, which is called Beautiful, that he might ask alms of them that went into the Temple. He, when he had seen Peter and John about to go into the Temple,
said: Look upon us. But he looked earnestly upon them, hoping that he should receive something of them. But Peter said: Silver and gold I have none; but what I have, I give thee: In the name of Jesus Christ of Nazareth, arise, and walk. And taking him by the right hand, he lifted him up, and forthwith => said, Look upon us. But he looked earnestly upon them, hoping that he should receive something of them. But Peter said, Silver and gold have I none: but what I have, I give thee: In the Name of Jesus Christ of Nazareth, arise, and walk. And taking him by the right hand, he lifted him up; and forthwith
And he leaping up, stood, and walked, and went in with them into the temple, => And leaping up he stood, and walked and went in with them into the Temple,
gate of the temple: => Gate of the Temple:
[sancti.06_28_vigil_of_sts_peter_and_paul.gospel]
When therefore they had dined, Jesus saith to Simon Peter: Simon son of John, => AT that time: Jesus said to Simon Peter, Simon, son of John,
He saith to him: Yea, Lord, thou knowest that I love thee. He saith to him: Feed my lambs. He saith to him again: Simon, son of John, lovest thou me? He saith to him: Yea, Lord, thou knowest that I love thee. He saith to him: Feed my lambs. He said to him the third time: Simon, son of John, lovest thou me? Peter was grieved, because he had said to him the third time: Lovest thou me? And he said to him: Lord, thou knowest all things: thou knowest that I love thee. He said to him: Feed my sheep. Amen, amen I say to thee, when thou wast younger, thou didst gird thyself, and didst walk where thou wouldst. But when thou shalt be old, thou shalt stretch forth thy hands, and another shall gird thee, and lead thee whither thou wouldst not. And this he said, signifying by what death he should glorify God. And when he had said this, he saith to him: Follow me. => He saith to Him, Yea, Lord, Thou knowest that I love Thee. He saith to him, Feed my lambs. He saith to him again, Simon, son of John, lovest thou me? He saith to Him, Yea, Lord, Thou knowest that I love Thee. He saith to him, Feed my lambs. He said to him the third time, Simon, son of John, lovest thou me? Peter was grieved, because He said to him the third time, Lovest thou me? And he said to Him, Lord, Thou knowest all things: Thou knowest that I love Thee. He said to him, Feed my sheep. Amen, amen, I say to thee: When thou wast younger, thou girdedst thyself, and walkedst whither thou wouldest. But when thou shalt be old, thou shalt stretch forth thy hands, and another shall gird thee, and lead thee whither thou wouldest not. And this He said, signifying by what death he should glorify God.
[sancti.06_29_sts_peter_and_paul.lesson]
And at the same time, Herod the king stretched forth his hands, to afflict some of the church. => IN those days: Herod the King stretched forth his hands to afflict some of the Church.
of the Azymes. And when he had apprehended him, he cast him into prison, delivering him to four files of soldiers to be kept, intending, after the pasch, to bring him forth to the people. Peter therefore was kept in prison. But prayer was made without ceasing by the church unto God for him. => of unleavened bread. And when he had apprehended him, he cast him into prison, delivering him to four files of soldiers to be kept, intending after the pasch to bring him forth to the people. Peter therefore was kept in prison. But prayer without ceasing was made for him by the Church unto God.
bound with two chains: and the keepers before the door kept the prison. And behold an angel of the Lord stood by him: and a light shined in the room: and he striking Peter on the side, raised him up, saying: Arise quickly. And the chains fell off from his hands. And the angel said to him: Gird => bound with two chains; and the keepers before the door kept the prison. And, behold, an Angel of the Lord stood by him, and a light shined in the room; and he, striking Peter on the side, raised him up, saying, Arise quickly. And the chains fell off from his hands. And the angel said to him, Gird
said to him: Cast thy garment about thee, and follow me. And going out, he followed him, and he knew not that it was true which was done by the angel: but thought he saw a vision. => said to him, Cast thy garment about thee, and follow me. And going out, he followed him: and knew not that it was true which was done by the Angel, but thought he saw a vision.
through one street: and immediately the angel departed from him. And Peter coming to himself, said: Now I know in very deed, that the Lord hath sent his angel, => through one street, and immediately the Angel departed from him. And Peter coming to himself, said, Now know I in very deed that the Lord hath sent His Angel,
[sancti.06_29_sts_peter_and_paul.gospel]
And Jesus came into the quarters of Cesarea Philippi: and he asked his disciples, saying: Whom do men say that the Son of man is? But they said: Some John the Baptist, and other some Elias, and others Jeremias, or one of the prophets. Jesus saith to them: But whom do you say that I am? Simon Peter answered and said: => AT that time, Jesus came into the quarters of Cesarea Philippi: and He asked His disciples, saying, Whom do men say that the Son of Man is? But they said, Some, John the Baptist, and other some, Elias, and others, Jeremias, or one of the Prophets. Jesus saith to them, But whom do ye say that I am? Simon Peter answered, and said,
living God. And Jesus answering, said to him: Blessed art thou, Simon Bar-Jona: because flesh and blood hath not revealed it to thee, but my Father who is in heaven. And I say to thee: That thou art Peter; and upon this rock I will build my church, => Living God. And Jesus answering, said to him, Blessed art thou, Simon Bar Jona, because flesh and blood hath not revealed it to thee, but my Father Who is in heaven. And I say unto thee, That thou art Peter, and upon this Rock I will build my Church,
to thee the keys of the kingdom of heaven. And whatsoever thou shalt bind upon earth, it shall be bound also in heaven: and whatsoever thou shalt loose upon earth, it shall be loosed also in heaven. => unto thee the keys of the Kingdom of Heaven; and whatsoever thou shalt bind upon earth, it shall be bound also in heaven; and whatsoever thou shalt loose on earth, it shall be loosed also in heaven.
[sancti.06_30_commem_of_st_paul.epistle]
For I give you to understand, brethren, that the gospel which was preached by me is not according to man. For neither did I receive it of man, nor did I learn it; but by the revelation of Jesus Christ. For you have heard of my conversation in time past in the Jews’ religion: how that, beyond measure, I persecuted the church => BRETHREN: I give you to understand that the Gospel which was preached by me is not according to man. For neither did I receive it of man, nor did I learn it: but by the revelation of Jesus Christ. For ye have heard of my conversation in time past in the Jews’ religion: how that beyond measure I persecuted the Church
Jews’ religion above many of my equals in my own nation, => Jews religion above many of my equals in mine own nation,
him, who separated me from my mother’s womb, and called me by his grace, To reveal his Son in me, that I might preach him among the Gentiles, immediately I condescended not to flesh and blood. Neither went I to Jerusalem, to the apostles who were before me: but I went into Arabia, and again I returned to Damascus. Then, after three years, I went to Jerusalem, to see Peter, and I tarried with him fifteen days. But other of the apostles I saw none, saving James the brother of the Lord. => Him, Who separated me from my mother's womb, and called me by His grace, to reveal His Son in me, that I might preach Him among the Gentiles: immediately I condescended not to flesh and blood: neither went I to Jerusalem to the Apostles who were before me: but I went into Arabia, and again I returned to Damascus. Then after three years I went to Jerusalem to see Peter, and I tarried with him fifteen days: but other of the Apostles saw I none; saving James, the Lord's brother.
"""


# ----------------------------------------------------------------------------
# Generic per-node and per-Mass overrides (reused by every Sanctoral slice)
# ----------------------------------------------------------------------------
#
# Where the hOCR layer is too damaged to split into parts programmatically, a Mass can be
# declared in MANUAL_MASSES_TEXT. One part per line, fields separated by " | ":
#
#     <part key> | <kind> | <English text> | <Latin text> | <rubric> ¶ <rubric>
#
# `kind` is `ref` (printed cross-reference stub), `text` (prayer), `chant` (English with
# optional Latin) or `reading` (Scripture reading, restored against Douay-Rheims). Trailing
# fields may be omitted. Part order is the printed order. Slice 2a entries (Jan 11 to 31) were verified verbatim against the Westminster IIIF page
# images (L0485 to L0497).
# Node level overrides use sections named `<local_id>` (English), `<local_id>#la` (Latin)
# and `<local_id>#rub` (rubrics, separated by a pilcrow) with a single `ALL => text` entry.

ManualPart = Tuple[str, str, str, str, Tuple[str, ...]]


def _parse_manual(block: str) -> Dict[str, List[ManualPart]]:
    out: Dict[str, List[ManualPart]] = {}
    key = ""
    for raw in block.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            key = line[1:-1]
            out.setdefault(key, [])
            continue
        fields = [f.strip() for f in line.split(" | ")]
        fields += [""] * (5 - len(fields))
        pkey, kind, en, la, rub = fields[:5]
        if kind not in {"ref", "text", "chant", "reading"}:
            raise ValueError(f"Malformed manual part: {raw!r}")
        rubrics = tuple(r.strip() for r in rub.split("\u00b6") if r.strip())
        out[key].append((pkey, kind, en, la, rubrics))
    return out


def manual_parts(mass_id: str) -> List[ManualPart]:
    """Hand-reconstructed part list for one Mass, or an empty list when the parser decides."""
    return list(_MANUAL.get(mass_id, []))


def has_rubric_override(local_id: str) -> bool:
    """Return True when a node defines an explicit `<local_id>#rub` override (including empty)."""
    return f"{local_id}#rub" in _SECTIONS


def rubric_override(local_id: str) -> List[str]:
    """Verified rubric list replacing the parsed rubrics of one node (empty when absent)."""
    text = full_text_override(f"{local_id}#rub")
    return [r.strip() for r in text.split("\u00b6") if r.strip()]


MANUAL_MASSES_TEXT = r"""
[sancti.01_11_octave_of_epiphany_commem_st_hyginus]
mass_reference | ref | Mass of the Octave of the Epiphany, with commemoration of St. Hyginus, Pope and Martyr, from the Mass, Statuit, page 298.

[sancti.01_13_octave_day_of_epiphany]
mass_reference | ref | Octave of the Epiphany. See page 74.

[sancti.01_14_st_hilary]
mass_reference | ref | Mass, In medio, page 327 (Epistle, No. 3, and Gradual, No. 1). Commem. of St. Felix, Priest and Martyr. (Where the Mass is of St. Felix, it is Laetabitur, page 304, with the following Prayers.)
commemoration_collect | text | GRANT, we beseech Thee, Almighty God, that the examples of Thy Saints may stir us up to a better life, to the end that we may also imitate their actions, whose festival we celebrate. |  | Commemoration of St. Felix, Priest and Martyr.
commemoration_secret | text | RECEIVE graciously, O Lord, the Offerings dedicated unto Thee through the merits of blessed Felix Thy Martyr, and grant that they may turn to our perpetual support.
commemoration_postcommunion | text | REPLENISHED with these salutary Mysteries, we beseech Thee, O Lord, that we may be helped by the prayers of blessed Felix Thy Martyr, whose festival we celebrate.

[sancti.01_15_st_paul_first_hermit]
introit | ref | Introit, Justus ut palma, page 335.
collect | ref | Collect, O God, Who year by year &c., with the corresponding Secret and P. Com., page 332.
commemoration_collect | ref | From the Mass, page 337; but Secret, Grant us, page 336. |  | Commemoration of St. Maurus, Abbot.
epistle | ref | Epistle, Brethren, the things that were gain, page 334.
gradual | ref | Gradual, Justus ut palma, p. 332, but V. at the dagger either Justus germinabit, or, if after Septuagesima, Tract, Beatus vir.
gospel | ref | Gospel, Jesus answering said, p. 320.
offertory | ref | Offert., In virtute, p. 336.
communion | chant | The just shall rejoice in the Lord, and hope in Him: and all they that are right of heart shall be praised. | Laetabitur justus in Domino, et sperabit in eo: et laudabuntur omnes recti corde.

[sancti.01_16_st_marcellus]
introit | ref | Introit, Gradual &c., from the Mass Statuit, page 298.
collect | text | MERCIFULLY hearken to the prayers of Thy people, we beseech Thee, O Lord: that we may be helped by the merits of blessed Marcellus Thy Martyr and Pontiff, in whose martyrdom we rejoice. Through &c.
epistle | ref | Epistle, Brethren, Blessed be the God, page 301.
gradual | ref | Gradual, Inveni David, page 299.
gospel | ref | Gospel, Matt. 16. If any man will come, page 302.
offertory | ref | Offert., Veritas mea, page 300.
secret | text | RECEIVE graciously, we beseech Thee, O Lord, the Gifts which we offer; and the merits of blessed Marcellus Thy Martyr and Pontiff interceding, grant that they may become a help to our salvation. Through &c.
communion | ref | Comm., Domine, quinque talenta, page 300.
postcommunion | text | HAVING satisfied Thy household, O Lord, with sacred Gifts, do Thou ever comfort us, we beseech Thee, by his intercession whose festival we celebrate. Through &c.

[sancti.01_17_st_antony]
mass_reference | ref | Mass, Os Justi, page 337; but with Gospel, Luke 12, page 331.

[sancti.01_18_st_peters_chair_at_rome]
introit | chant | THE Lord established for him a covenant of peace, and made him a prince; that he should have the dignity of the priesthood for ever. Ps. O Lord, remember David: and all his meekness. | STATUIT ei Dominus testamentum pacis, et principem fecit eum; ut sit illi sacerdotii dignitas in aeternum. Ps. Memento, Domine, David: et omnis mansuetudinis ejus.
collect | text | O GOD, Who in delivering unto blessed Peter Thine Apostle the keys of the Kingdom of Heaven, didst confer upon him the High Priesthood of binding and of loosing: grant, that by the help of his prayers, we may be delivered from the bonds of our sins. O Thou that livest &c.
commemoration_collect | text | O GOD, Who by the preaching of the blessed Apostle Paul didst teach the multitude of the Gentiles: grant, we beseech Thee, that we who venerate his memory, may feel his patronage with Thee. |  | Commemoration of St. Paul.
commemoration_collect_02 | text | GRANT, we beseech Thee, Almighty God, that we who celebrate the heavenly birthday of blessed Prisca Thy Virgin and Martyr, may both rejoice in this yearly festival, and profit by the example of so great a faith. Through &c. |  | Commemoration of St. Prisca.
epistle | reading | 1 Peter 1. PETER, an Apostle of Jesus Christ, to the strangers dispersed through Pontus, Galatia, Cappadocia, Asia, and Bithynia, elect according to the foreknowledge of God the Father, unto the sanctification of the Spirit, unto obedience, and sprinkling of the blood of Jesus Christ; grace unto you and peace be multiplied. Blessed be the God and Father of our Lord Jesus Christ, Who according to His great mercy hath regenerated us unto a lively hope, by the resurrection of Jesus Christ from the dead, unto an inheritance incorruptible and undefiled, and that cannot fade, reserved in heaven for you, who by the power of God are kept by faith unto salvation, ready to be revealed in the last time. Wherein ye shall greatly rejoice, if now ye must be for a little time made sorrowful in divers temptations; that the trial of your faith, much more precious than gold (which is tried by the fire), may be found unto praise, and glory, and honour, at the appearing of Jesus Christ our Lord.
gradual | chant | Let them exalt him in the church of the people: and praise him in the chair of the elders. Let the mercies of the Lord give glory unto Him; and His wondrous works to the children of men. Alleluia, alleluia. Thou art Peter, and upon this rock I will build my Church. Alleluia. | Exaltent eum in ecclesia plebis: et in cathedra seniorum laudent eum. Confiteantur Domino misericordiae ejus: et mirabilia ejus filiis hominum. Alleluia, alleluia. Tu es Petrus, et super hanc petram aedificabo Ecclesiam meam. Alleluia.
tract | chant | Thou art Peter, and upon this rock I will build my Church. And the gates of hell shall not prevail against it; and I will give unto thee the keys of the Kingdom of Heaven. Whatsoever thou shalt bind upon earth, shall be bound also in heaven. And whatsoever thou shalt loose upon earth, shall be loosed also in heaven. | Tu es Petrus, et super hanc petram aedificabo Ecclesiam meam. Et portae inferi non praevalebunt adversus eam: et tibi dabo claves regni caelorum. Quodcumque ligaveris super terram, erit ligatum et in caelis. Et quodcumque solveris super terram, erit solutum et in caelis. | From Septuagesima to Easter the Gradual is said up to the asterisk, then the Tract.
gospel | ref | Gospel, Matt. 16. At that time Jesus came &c., page 462.
offertory | chant | Thou art Peter, and upon this rock I will build my Church, and the gates of hell shall not prevail against it: and I will give unto thee the keys of the Kingdom of Heaven. | Tu es Petrus, et super hanc petram aedificabo Ecclesiam meam, et portae inferi non praevalebunt adversus eam: et tibi dabo claves regni caelorum.
secret | text | MAY the prayer of the blessed Apostle Peter, we beseech Thee, O Lord, commend unto Thee the prayers and sacrifice of Thy Church: that what we celebrate in his honour, may profit us unto forgiveness. Through &c.
commemoration_secret | text | SANCTIFY, O Lord, through the prayers of Thine Apostle Paul, the Gifts of Thy people: that the things which, through Thine ordaining, are already pleasing unto Thee, may become more pleasing by his intercession. |  | Commemoration of St. Paul.
commemoration_secret_02 | text | MAY this Sacrifice, we beseech Thee, O Lord, which we, commemorating the heavenly birthday of Thy Saints, offer unto Thee, both loosen the bonds of our wickedness, and obtain for us the gifts of Thy mercy. Through &c. |  | Commemoration of St. Prisca. Preface of the Apostles, No. 11, page 18.
communion | chant | Thou art Peter, and upon this rock I will build my Church. | Tu es Petrus, et super hanc petram aedificabo Ecclesiam meam.
postcommunion | text | MAY the Gift which we have offered be a cause of joy to us, O Lord; that as we proclaim Thee marvellous in Thine Apostle Peter, we may through him receive the abundance of Thy pardon. Through &c.
commemoration_postcommunion | text | SANCTIFIED, O Lord, by this Mystery of salvation, we beseech Thee, that he, under whose patronage Thou hast vouchsafed to place us, may not fail to pray for us. |  | Commemoration of St. Paul.
commemoration_postcommunion_02 | text | REPLENISHED with this salutary Mystery, we beseech Thee, O Lord, that we may be helped by her prayers, whose festival we celebrate. Through &c. |  | Commemoration of St. Prisca. The Mass of St. Prisca is Me expectaverunt, page 341, but Prayers as above.

[sancti.01_19_sts_marius_and_companions]
introit | ref | Introit, Justi epulentur, page 315. |  | For Commemoration of St. Canute, see below.
collect | text | HEAR Thy people, O Lord, making supplication under the patronage of Thy Saints: that Thou wouldest grant us both to rejoice in the peace of this life, and to find in it that which will help us unto life everlasting.
epistle | ref | Epistle, Heb. 10, p. 314.
gradual | ref | Gradual, Justorum, No. 2, p. 319.
gospel | ref | Gospel, Matt. 24, p. 314.
offertory | ref | Offert., Anima nostra, No. 1, p. 322.
secret | text | REGARD the prayers and offerings of Thy faithful people, O Lord: that they may both please Thee as doing honour to Thy Saints, and confer upon us the help of Thy propitiation.
communion | ref | Communion, Dico autem, No. 1, page 322.
postcommunion | text | APPEASED, O Lord, by the intercession of Thy Saints, grant, we beseech Thee, that what we celebrate by a temporal action, we may receive for our eternal salvation.

[sancti.01_19_st_canute]
mass_reference | ref | Mass, In virtute, page 302, the Collect and Gospel excepted.
collect | text | O GOD, Who, for the honour of Thy Church, wast pleased to adorn the blessed King Canute with the palm of martyrdom and with glorious miracles: graciously grant, that, by treading in the footsteps of one who followed the Lord in His sufferings, we also may be worthy to reach the everlasting joys. Through the same &c.
gospel | ref | Gospel, Matt. 16, page 302.

[sancti.01_20_sts_fabian_and_sebastian]
mass_reference | ref | Introit, Gradual &c., from the Mass, Intret, page 309.
collect | text | DO Thou, Almighty God, have regard to our frailty; and since the weight of our own actions beareth us down, may the glorious intercession of Thy blessed Martyrs Fabian and Sebastian, protect us. Through &c.
epistle | reading | Heb. 11. BRETHREN: The Saints by faith conquered kingdoms, wrought justice, obtained promises, stopped the mouths of lions; quenched the violence of fire, escaped the edge of the sword, recovered strength from weakness, became valiant in war, put to flight the armies of foreigners: women received their dead raised to life again. But others were racked, not accepting deliverance, that they might find a better resurrection. And others had trial of mockeries and stripes, moreover also of bands and prisons: they were stoned, they were sawn asunder, they were tempted, they were put to death by the sword; they wandered about in sheep-skins, in goat-skins, in want, distressed, afflicted: of whom the world was not worthy; wandering in deserts, in mountains, and in dens, and in caves of the earth. And all these were approved by the testimony of faith in Christ Jesus our Lord.
gradual | ref | Gradual, Gloriosus Deus, page 310; if not after Septuagesima, the V. at the dagger is changed to Sancti tui; but after Septuagesima, substitute at the asterisk the Tract, Qui seminant, page 311.
gospel | ref | Gospel, At that time, Jesus coming down &c., page 313.
offertory | chant | Rejoice in the Lord, and exult, ye Just: and glory, all ye right of heart. | Laetamini in Domino, et exultate justi: et gloriamini omnes recti corde.
secret | text | GRACIOUSLY receive, O Lord, the Offerings dedicated unto Thee through the merits of Thy blessed Martyrs Fabian and Sebastian: and grant that they may turn to our perpetual support. Through &c.
communion | chant | A crowd of sick, and they that were vexed by unclean spirits came to Him: for there went virtue out from Him, and healed all. | Multitudo languentium, et qui vexabantur a spiritibus immundis, veniebant ad eum: quia virtus de illo exibat, et sanabat omnes.
postcommunion | text | REFRESHED by participation in the sacred Gift, we beseech Thee, O Lord our God, that Thy blessed Martyrs Fabian and Sebastian interceding, we may experience the effect of the worship which we perform. Through &c.

[sancti.01_21_st_agnes]
introit | ref | Introit, Me expectaverunt, page 341.
collect | text | ALMIGHTY and everlasting God, Who choosest the frail things of the world to confound those that are strong: mercifully grant that we who celebrate the festival of blessed Agnes Thy Virgin and Martyr, may feel the benefit of her advocacy with Thee. Through &c.
lesson | ref | Lesson, I will give glory &c., page 339.
gradual | chant | Grace is poured abroad in thy lips: therefore hath God blessed thee for ever. Because of truth, and meekness, and justice: and thy right hand shall lead thee marvellously. Alleluia, alleluia. The five prudent virgins took oil in their vessels with the lamps: and at midnight there was a cry made, Behold the Bridegroom cometh: go forth to meet Christ the Lord. Alleluia. | Diffusa est gratia in labiis tuis: propterea benedixit te Deus in aeternum. Propter veritatem, et mansuetudinem, et justitiam: et deducet te mirabiliter dextera tua. Alleluia, alleluia. Quinque prudentes virgines acceperunt oleum in vasis suis cum lampadibus: media autem nocte clamor factus est: Ecce Sponsus venit: exite obviam Christo Domino. Alleluia. | From Septuagesima to Easter the following Gradual is said up to the asterisk, and then the Tract, Veni sponsa &c., page 340.
gospel | ref | Gospel, Matt. 25, page 340.
offertory | ref | Offert., Afferentur, page 341.
secret | text | RECEIVE graciously, O Lord, the Sacrifice which we offer unto Thee: and blessed Agnes Thy Virgin and Martyr interceding, loosen the bonds of our sins. Through &c.
communion | ref | Comm., Quinque prudentes, as at the asterisk in the Gradual above, but without the alleluias.
postcommunion | text | REFRESHED by this heavenly meat and drink, we suppliantly entreat Thee, O Thou our God, that she in whose remembrance we have received this Sacrament, may also help us by her prayers. Through &c.

[sancti.01_22_sts_vincent_and_anastasius]
mass_reference | ref | Mass, Intret, page 309, with the following exceptions:
collect | text | GIVE ear to our supplications, O Lord: that we who acknowledge the guilt of our sins, may be delivered by the intercession of Thy blessed Martyrs Vincent and Anastasius. Through &c.
secret | text | WE offer unto Thee, O Lord, the Gifts of our devotion: may they both be pleasing unto Thee for the honour of Thy Just Servants, and through Thy mercy also be rendered salutary unto us. Through &c.
postcommunion | text | WE beseech Thee, Almighty God, that the heavenly Food of which we have partaken, may, Thy blessed Martyrs Vincent and Anastasius interceding, defend us from all adversity. Through &c.

[sancti.01_23_espousal_bvm]
mass_reference | ref | Jan. 23. St. Raymund of Pennafort: see page 399. Where authorized there is kept on Jan. 23 the feast of the Espousal of the B. V. Mary to St. Joseph. Mass (the Epistle and Gospel excepted) as on the Visitation, July 2, p. 467. In the Collect and Secret substitute Espousal for Visitation. Commemorations are made of St. Joseph from the Mass, March 19, page 417; and of St. Emerentiana, Virgin and Martyr, from the Mass, Me expectaverunt, page 341.
epistle | ref | Epistle, The Lord possessed me, page 384.
gradual | ref | The Gradual, if after Septuagesima, is said to the asterisk only, and then the Tract, Gaude Maria, page 289.
gospel | ref | Gospel, When Mary the Mother of Jesus, page 49.
preface | ref | Preface, No. 10, page 17, substituting Espousal for festival.

[sancti.01_24_st_timothy]
mass_reference | ref | Mass, Statuit, page 298, the Epistle excepted.
epistle | reading | 1 Tim. 6. DEARLY beloved: Pursue justice, godliness, faith, charity, patience, mildness. Fight the good fight of faith: lay hold on eternal life whereunto thou art called, and hast confessed a good confession before many witnesses. I charge thee before God, Who quickeneth all things, and before Christ Jesus Who gave testimony under Pontius Pilate, a good confession, that thou keep the commandment without spot, blameless, unto the coming of our Lord Jesus Christ, which in His times He shall shew, Who is Blessed and alone Mighty, the King of kings, the Lord of lords: Who alone hath immortality, and dwelleth in light inaccessible: Whom no man hath seen, nor can see: to Whom be honour and empire everlasting. Amen.

[sancti.01_25_conversion_of_st_paul]
introit | chant | I KNOW Whom I have believed, and I am certain that He is able to keep that which I have committed to Him, against that day, He the just Judge. Ps. Lord, Thou hast proved me and known me: Thou hast known my down-sitting and mine up-rising. | SCIO cui credidi, et certus sum quia potens est depositum meum servare in illum diem, justus Judex. Ps. Domine, probasti me et cognovisti me: tu cognovisti sessionem meam, et resurrectionem meam.
collect | text | O GOD, Who by the preaching of the blessed Apostle Paul didst teach the whole world, grant we beseech Thee, that we, who this day celebrate his Conversion, may, by his example, advance unto Thee. Through &c. |  | Commemoration of St. Peter, O God, Who in delivering &c., page 390.
epistle | reading | Acts 9. IN those days, Saul, as yet breathing threatenings and slaughter against the disciples of the Lord, went to the High Priest, and asked of him letters to Damascus, to the synagogues, that if he found any men and women of this way, he might bring them bound to Jerusalem. And as he went on his journey, it came to pass that he drew nigh to Damascus: and suddenly a light from heaven shined round about him. And falling on the ground, he heard a voice saying to him, Saul, Saul, why persecutest thou me? Who said, Who art thou, Lord? And He said, I am Jesus, Whom thou persecutest: it is hard for thee to kick against the pricks. And he, trembling and astonished, said, Lord, what wilt Thou have me to do? And the Lord said to him, Arise, and go into the city, and there it shall be told thee what thou must do. Now the men who went in company with him, stood amazed, hearing indeed a voice, but seeing no man. And Saul arose from the ground, and when his eyes were opened, he saw nothing. But they, leading him by the hand, brought him to Damascus. And he was there three days without sight; and neither did eat nor drink. Now there was a certain disciple at Damascus, named Ananias: and the Lord said to him in a vision, Ananias. And he said, Behold, I am here, Lord. And the Lord said to him, Arise, and go into the street that is called Straight, and seek in the house of Judas one named Saul of Tarsus; for behold, he prayeth. (And he saw a man named Ananias coming in, and putting his hands upon him, that he might receive his sight.) But Ananias answered, Lord, I have heard by many of this man, how much evil he hath done to Thy saints in Jerusalem: and here he hath authority from the Chief Priests to bind all that invoke Thy Name. And the Lord said to him, Go thy way; for this man is to me a chosen vessel, to carry my Name before the Gentiles, and kings, and the children of Israel. For I will shew him how great things he must suffer for my Name's sake. And Ananias went his way, and entered into the house, and laying his hands upon him, said, Brother Saul, the Lord Jesus hath sent me, He that appeared to thee in the way as thou camest, that thou mayest receive thy sight, and be filled with the Holy Ghost. And immediately there fell from his eyes as it were scales, and he received his sight; and rising up, he was baptized. And when he had taken meat, he was strengthened. And he was with the disciples that were at Damascus for some days. And immediately he preached Jesus in the synagogues, that He is the Son of God. And all that heard him were amazed, and said, Is not this he who persecuted in Jerusalem those that called upon this Name: and came hither for that intent, that he might carry them bound to the Chief Priests? But Saul increased much more in strength, and confounded the Jews that dwelt at Damascus, affirming that this is the Christ.
gradual | chant | He that wrought in Peter to the apostleship, wrought in me also among the Gentiles, and they have known the grace of God which is given to me. The grace of God in me hath not been void: but His grace remaineth always in me. Alleluia, alleluia. Great is Saint Paul, a chosen vessel, truly is he to be worthily glorified, who also deserved to possess the twelfth throne. Alleluia. | Qui operatus est Petro in apostolatum, operatus est et mihi inter Gentes, et cognoverunt gratiam Dei, quae data est mihi. Gratia Dei in me vacua non fuit: sed gratia ejus semper in me manet. Alleluia, alleluia. Magnus sanctus Paulus, vas electionis, vere digne est glorificandus, qui et meruit thronum duodecimum possidere. Alleluia.
tract | chant | Thou art a chosen vessel, O holy Apostle Paul: truly art thou worthily to be glorified. Preacher of truth, and Teacher of the Gentiles, in faith and truth. Through thee have all the Gentiles known the grace of God. Intercede for us to God Who chose thee. | Tu es vas electionis, sancte Paule Apostole: vere digne es glorificandus. Praedicator veritatis et Doctor Gentium, in fide et veritate. Per te omnes Gentes cognoverunt gratiam Dei. Intercede pro nobis ad Deum qui te elegit. | From Septuagesima to Easter the Gradual is said up to the asterisk, then the Tract.
gospel | ref | Gospel, At that time, Peter said to Jesus &c., page 338.
offertory | ref | Offert., Mihi autem &c., No. 1, page 297.
secret | ref | Secret, Sanctify, O Lord, followed by Commem. of St. Peter, May the prayer, both on page 391. Preface, No. 11, page 18.
communion | chant | Amen I say unto you, that ye who have left all things, and have followed me, shall receive an hundredfold: and possess everlasting life. | Amen dico vobis, quod vos qui reliquistis omnia, et secuti estis me, centuplum accipietis: et vitam aeternam possidebitis.
postcommunion | ref | P. Com., Sanctified; followed by Commem. of St. Peter, May the Gift, both on page 392.

[sancti.01_26_st_polycarp]
mass_reference | ref | Mass, Sacerdotes, page 301, with the following exceptions:
epistle | reading | 1 John 3. DEARLY beloved: Whosoever is not just, is not of God, nor he that loveth not his brother. For this is the declaration, which ye have heard from the beginning, That ye should love one another. Not as Cain, who was of the wicked one, and slew his brother. And wherefore slew he him? Because his own works were wicked: and his brother's just. Wonder not, brethren, if the world hate you. We know that we have passed from death to life, because we love the brethren. He that loveth not, abideth in death. Whosoever hateth his brother, is a murderer. And ye know that no murderer hath eternal life abiding in himself. In this have we known the charity of God, because He hath laid down His life for us: and we ought to lay down our lives for the brethren.
gospel | ref | Gospel, There is nothing, p. 305.
postcommunion | ref | P. Com., Refreshed, p. 301.

[sancti.01_27_st_john_chrysostom]
mass_reference | ref | Mass, In medio, page 327; the following excepted:
collect | text | MAY Thy heavenly grace, we beseech Thee, O Lord, expand Thy Church: that Church which Thou wert pleased to adorn by the glorious merits and teaching of blessed John Chrysostom, Thy Confessor and Pontiff. Through &c.
epistle | ref | Epistle, No. 3, page 328.
gradual | ref | Gradual, No. 2, page 329, with special 3rd verse if before Septuagesima, and Tract, Beatus vir, if after.
offertory | ref | Offert., Justus ut palma, and Comm., Fidelis, page 331.

[sancti.01_23_st_raymund_of_pennafort]
mass_reference | ref | Mass, Os justi, page 331, the Collect excepted.
collect | text | O GOD, Who didst choose blessed Raymund to be a distinguished minister of the Sacrament of Penance, and didst marvellously lead him through the waves of the sea: grant that we, through his intercession, may be enabled to bring forth worthy fruits of penance, and to reach the port of everlasting salvation. Through &c. |  | Jan. 24 to 27; see pp. 395 to 398.

[sancti.01_28_second_feast_of_st_agnes]
mass_reference | ref | Where the feast on Jan. 28 is kept as the Second Feast of St. Agnes, it is as follows: Introit, Vultum tuum, page 346.
collect | text | O GOD, Who year by year gladdenest us by the festival of blessed Agnes Thy Virgin and Martyr, grant that we, who venerate her by this Office, may likewise follow the example of her godly behaviour. Through &c.
epistle | ref | Epistle, Brethren, He that glorieth &c., and Gradual, Specie tua &c., page 344.
gospel | ref | Gospel, Matt. 13, page 342.
offertory | ref | Offert., Diffusa, page 343.
secret | text | MAY an abundant blessing, we beseech Thee, O Lord, descend upon this Sacrifice; and both mercifully work out our sanctification, and give us joy on this festival of Thy Martyrs. Through &c.
communion | ref | Comm., Simile est regnum &c., page 347.
postcommunion | text | WE have received, O Lord, the Sacraments offered on this yearly festival: grant, we beseech Thee, that they may confer upon us the remedies both of this and of everlasting life. Through &c.

[sancti.01_29_st_francis_of_sales]
mass_reference | ref | Mass, In medio, page 327; (Epistle, No. 3; Gradual, Offert., and Comm., as given in the first places).
collect | text | O GOD, Who for the salvation of souls wert pleased that blessed Francis Thy Confessor and Pontiff should become all things to all men: grant mercifully, that we, filled by the sweetness of Thy love, may, by following his counsels, and by the help of his merits, attain unto everlasting joys. Through &c.

[sancti.01_30_st_martina]
mass_reference | ref | Mass, Loquebar, page 339.

[sancti.01_31_st_peter_nolasco]
mass_reference | ref | Mass, Justus ut palma, page 335, except:
collect | text | O GOD, Who didst divinely inspire blessed Peter that, following the example of Thy charity, he should, for the ransoming of the faithful, enrich Thy Church with a new Offspring: grant, by his intercession, that we, set free from the thraldom of sin, may enjoy never-ending liberty in our heavenly home. O Thou that livest &c.

[sancti.02_01_st_ignatius_of_antioch]
introit | chant | FAR be it that I should glory save in the Cross of our Lord Jesus Christ: by Whom the world is crucified to me, and I to the world. Ps. O Lord, remember David: and all his meekness. | MIHI autem absit gloriari, nisi in Cruce Domini nostri Jesu Christi: per quem mihi mundus crucifixus est, et ego mundo. Ps. Memento, Domine, David: et omnis mansuetudinis ejus.
collect | ref | Collect, Secret, and P. Com. from the Mass, Statuit, page 298.
epistle | reading | dr:Rom. 8:35-39
gradual | chant | Behold a great Priest, who in his days pleased God. There was not found one like him, who kept the law of the Most High. Alleluia, alleluia. With Christ I am nailed to the Cross: I live, yet now, not I, but Christ liveth in me. Alleluia. | Ecce Sacerdos magnus qui in diebus suis placuit Deo. Non est inventus similis illi, qui conservaret legem Excelsi. Alleluia, allel. Christo confixus sum Cruci: vivo ego, jam non ego, vivit vero in me Christus. Alleluia. | After Septuagesima the following Gradual is said up to the asterisk, and then the Tract, Desiderium animae ejus, page 299.
gospel | ref | Gospel, John 12. Amen, Amen I say to you &c., page 496.
offertory | chant | With glory and honour hast Thou crowned him, O Lord: and hast set him over the works of Thy hands. | Gloria et honore coronasti eum: et constituisti eum super opera manuum tuarum, Domine.
communion | chant | I am the wheat of Christ: O that I may be ground by the teeth of beasts, so that I be found pure bread. | Frumentum Christi sum, dentibus bestiarum molar, ut panis mundus inveniar.

[sancti.02_02_purification_bvm]
blessing_intro | text | P. The Lord be with you: R. And with thy spirit. |  | If this Feast fall either on Septuagesima, Sexagesima or Quinquagesima Sunday, only the Blessing and Distribution of the Candles and the Procession take place, and Mass is said of the Sunday; the Mass of the Feast being transferred to the next day, provided no greater feast occur thereon.¶After Terce, the Priest, vested in a violet cope, blesses the Candles (which are placed by the Altar) as follows:
blessing_prayer_01 | text | Let us pray. O HOLY Lord, Father Almighty, Everlasting God, Who didst create all things out of nothing, and by Thy command hast caused this liquid to come by the labour of bees to the perfection of wax, and who on this day didst fulfil the prayer of the just Simeon: Thee we humbly entreat, that by the invocation of Thy most holy Name, and the intercession of blessed Mary ever Virgin, whose festival we this day devoutly celebrate, and the prayers of all Thy Saints, Thou wouldest vouchsafe to bless and sanctify these Candles for the use of men, and the good of their bodies and souls, whether by land or by water: and that from Thy holy heaven, and from the seat of Thy Majesty, Thou wouldest hear the prayers of these, Thy people, who desire to bear them reverently in their hands, and to praise Thee with their hymns: and that Thou wouldest be propitious to all that call upon Thee, whom Thou hast redeemed with the precious Blood of Thy Son, Who with Thee liveth and reigneth in the unity &c. R. Amen.
blessing_prayer_02 | text | Let us pray. ALMIGHTY and Everlasting God, Who on this day didst present Thine only-begotten Son, in Thy holy temple, to be received in the arms of blessed Simeon: we suppliantly entreat Thy clemency that Thou wouldest vouchsafe to bless and sanctify, and kindle with the light of a heavenly blessing, these Candles, which we Thy servants, receiving, desire to bear lighted in honour of Thy Name, that offering them unto Thee, our Lord and God, we, made worthy and kindled with the holy light of Thy most sweet charity, may deserve to be presented in the holy temple of Thy glory. Through the same our Lord &c.
blessing_prayer_03 | text | Let us pray. O LORD JESUS CHRIST, True Light, that enlightenest every man that cometh into this world pour forth Thy blessing upon these Candles, and sanctify them with the light of Thy grace; and mercifully grant, that even as these lights, kindled with a visible flame, dispel the gloom of night, so also our hearts made bright by an invisible fire (that is, by the splendour of the Holy Ghost) may be freed from the blindness of all vices; that the eyes of our minds being purified, we may be enabled to see such things as are pleasing to Thee and profitable to our salvation: that so, after the dark perils of this life, we may attain to reach light unfading: through Thee, Christ Jesu, Saviour of the world, Who in the perfect Trinity, livest and reignest God, world without end. R. Amen.
blessing_prayer_04 | text | Let us pray. ALMIGHTY and everlasting God, Who through Moses Thy servant didst command that the purest juice of the olive should be prepared for the continual entertainment of the lamps burning in Thy sight, graciously pour out upon these Candles the grace of Thy blessing: that they may so provide an outward light, that inwardly, by Thy gift, the light of Thy Spirit may not be wanting to our minds. Through our Lord &c. in the unity of the same &c. R. Amen.
blessing_prayer_05 | text | Let us pray. O LORD JESUS CHRIST, Thou Who, when this day appearing among men in the substance of our flesh, wast presented in the Temple by Thy parents: and Whom Simeon, that venerable old man, illumined by the light of Thy Spirit, recognised, took into his arms, and blessed: do Thou graciously grant that we, enlightened and taught by the grace of that same Holy Ghost, may truly acknowledge and faithfully love Thee, Who with God the Father, in the unity of the same Holy Ghost, livest and reignest God, world without end. R. Amen.
distribution_antiphon | chant | A light to enlighten the Gentiles: and the glory of Thy people Israel. | Lumen ad revelationem Gentium: et gloriam plebis tuae Israel. | Having ended these prayers, the Celebrant sprinkles the Candles with Holy Water (saying the Asperges) and then incenses them. Afterwards the Candles are distributed; the Celebrant first taking one from the Clergyman who is highest in rank, and then himself giving others, first to the clergy, and then to the laity: all, Prelates excepted, kneeling and kissing both the Candle and the Celebrant's hand. The following Anthems are sung during the distribution:
distribution_canticle | chant | NOW lettest Thou Thy servant depart, O Lord: in peace, according to Thy word. The Anth. A light &c. is here repeated. Because mine eyes have seen: Thy salvation. A light &c. Which Thou hast prepared: before the face of all people. A light &c. Glory be to the Father, and to the Son, and to the Holy Ghost. A light &c. As it was &c. A light &c. | NUNC dimittis servum tuum, Domine: secundum verbum tuum in pace. Quia viderunt oculi mei: salutare tuum. Lumen &c. Quod parasti: ante faciem omnium populorum. Lumen &c. Gloria Patri, et Filio, et Spiritui Sancto. Lumen &c. Sicut erat &c. Lumen &c. | Cant. Luke 2.
distribution_antiphon_02 | chant | Arise, O Lord, and help us: and for Thy Name's sake, deliver us. Ps. O God, we have heard it with our ears: our fathers have declared it unto us. Glory &c. | Exurge, Domine, adjuva nos: et libera nos propter Nomen tuum. Ps. Deus, auribus nostris audivimus: patres nostri annuntiaverunt nobis. Gloria Patri &c. | The Anth. Arise, is then repeated.
procession_prayer | text | HEARKEN unto Thy people, we beseech Thee, O Lord, and vouchsafe that, inwardly, by the light of Thy grace, they may attain unto that which outwardly, by Thy good pleasure, they year by year do venerate. Through Christ our Lord. R. Amen. |  | Then the Priest says, Oremus, Let us pray, (and if after Septuagesima, and not on a Sunday, there is added, Flectamus genua: R. Levate, Let us kneel down: R. Rise up).
procession_antiphon_01 | chant | Do thou, O Sion, deck out thy chamber, and welcome Christ the King: greet Mary who is Heaven's Gate: for she beareth the King of Glory of the new light: she cometh, a virgin bringing in her arms the Son begotten before the day-star: whom Simeon, taking into his arms, proclaimed to the people to be the Lord of life and death, and the Saviour of the world. | Adorna thalamum tuam, Sion, et suscipe Regem Christum: amplectere Mariam quae est coelestis porta: ipsa enim portat Regem gloriae novi luminis: subsistit Virgo, adducens manibus Filium ante luciferum genitum: quem accipiens Simeon in ulnas suas praedicavit populis Dominum eum esse vitae et mortis et Salvatorem mundi. | After which the Procession takes place, the Celebrant first putting incense into the thurible, and the Deacon then saying, Procedamus in pace, Let us proceed in peace; to which the Choir respond, In nomine Christi: Amen, In Christ's Name: Amen.¶The Procession takes place in the usual order, all bearing the lighted Candles: the following Anthems being sung the while.
procession_antiphon_02 | chant | Simeon received an answer from the Holy Ghost that he should not see death before he had seen the Lord's Christ: and when they brought the child into the temple, he took Him into his arms, and blessed God; and said, Now lettest Thou Thy servant depart, O Lord, in peace. When His parents brought in the child Jesus, to do for Him according to the custom of the law, he took Him into his arms. | Responsum accepit Simeon a Spiritu Sancto non visurum se mortem nisi videret Christum Domini: et cum inducerent puerum in templum, accepit eum in ulnas suas, et benedixit Deum: et dixit, Nunc dimittis servum tuum, Domine, in pace. Cum inducerent puerum Jesum parentes ejus, ut facerent secundum consuetudinem legis pro eo: ipse accepit eum in ulnas suas.
procession_responsory | chant | They offered for Him unto the Lord a pair of turtle doves, or two young pigeons: As it is written in the law of the Lord. After the days of the purification of Mary, according to the law of Moses, were fulfilled, they brought Jesus to Jerusalem, to present Him to the Lord: As it is &c. Glory be to the Father, and to the Son, and to the Holy Ghost. As it is &c. | Obtulerunt pro eo Domino par turturum aut duos pullos columbarum: sicut scriptum est in lege Domini. Postquam impleti sunt dies purgationis Mariae secundum legem Moysi, tulerunt Jesum in Jerusalem, ut sisterent eum Domino: Sicut scriptum est in lege Domini. Gloria Patri, et Filio, et Spiritui Sancto. Sicut scriptum est in lege Domini. | And as the Church is re-entered, is sung the Responsory,
introit | chant | WE have received Thy mercy, O God, in the midst of Thy Temple: according to Thy Name, O God, so also is Thy praise, unto the ends of the earth: Thy right hand is full of justice. Ps. Great is the Lord, and exceedingly to be praised: in the city of our God, in His holy mountain. | SUSCEPIMUS, Deus, misericordiam tuam in medio templi tui: secundum nomen tuum, Deus, ita et laus tua in fines terrae: justitia plena est dextera tua. Ps. Magnus Dominus, et laudabilis nimis: in civitate Dei nostri, in monte sancto ejus. | At Mass.¶After the Procession, Mass is said, in white vestments; the Candles being held lighted during the Gospel, and from the Elevation to the Communion (but not if Mass is of the Sunday).
collect | text | ALMIGHTY and everlasting God, we suppliantly beseech Thy Majesty, that as Thine only-begotten Son was this day presented in the Temple in the substance of our flesh, so also Thou wouldest cause us to be presented unto Thee with purified minds. Through the same.
lesson | reading | dr:Mal. 3:1-4
gradual | chant | We have received Thy mercy, O God, in the midst of Thy Temple: according to Thy Name, O God, so also is Thy praise unto the ends of the earth. As we have heard, so also have we seen in the city of our God, in His holy mountain. Alleluia, alleluia. The old man carried the Child: but the Child governed the old man. Alleluia. | Suscepimus, Deus, misericordiam tuam in medio templi tui: secundum nomen tuum, Deus, ita et laus tua in fines terrae. Sicut audivimus, ita et vidimus in civitate Dei nostri, in monte sancto ejus. Alleluia, alleluia. Senex puerum portabat: puer autem senem regebat. Alleluia.
tract | chant | Now lettest Thou Thy servant depart, O Lord, in peace, according to Thy word. For mine eyes have seen Thy salvation. Which Thou hast prepared before the face of all people. A light to enlighten the Gentiles, and the glory of Thy people Israel. | Nunc dimittis servum tuum Domine, secundum verbum tuum in pace. Quia viderunt oculi mei salutare tuum. Quod parasti ante faciem omnium populorum. Lumen ad revelationem Gentium, et gloriam plebis tuae Israel. | After Septuagesima the Gradual is said up to the asterisk only, and then,
gospel | reading | dr:Luke 2:22-32
offertory | chant | Grace is poured abroad in Thy lips; therefore hath God blessed Thee for ever, and for ages of ages. | Diffusa est gratia in labiis tuis: propterea benedixit te Deus in aeternum, et in saeculum saeculi.
secret | text | GRACIOUSLY hear our prayers, O Lord: and in order that the Gifts which we lay before the eyes of Thy Majesty may be made worthy, do Thou expend upon us the help of Thy goodness. Through &c.
preface | ref | Preface of the Nativity, No. 3, page 16.
communion | chant | Simeon received an answer from the Holy Ghost that he should not see death before he had seen the Lord's Anointed. | Responsum accepit Simeon a Spiritu Sancto non visurum se mortem nisi videret Christum Domini.
postcommunion | text | WE beseech Thee, O Lord our God, that through the intercession of blessed Mary ever Virgin, Thou wouldest make the most holy Mysteries which Thou hast bestowed upon us as a protection of our restored nature, both a present and a future remedy. Through &c.

[sancti.02_03_st_blase]
mass_reference | ref | Mass, Sacerdotes, page 301. |  | (In England, St. Laurence of Canterbury: see Appendix, page 607.)

[sancti.02_04_st_andrew_corsini]
mass_reference | ref | Mass, Statuit, page 323, excepting the Collect.
collect | text | O GOD, Who art ever raising up in Thy Church fresh examples of virtue, grant unto Thy people so to follow the footsteps of blessed Andrew Thy Confessor and Pontiff, as also to reap the same rewards. Through &c.

[sancti.02_05_st_agatha]
introit | chant | LET us all rejoice in the Lord, whilst we keep this day in honour of blessed Agatha, the Virgin and Martyr: at whose martyrdom the Angels rejoice, and praise the Son of God. Ps. My heart hath uttered a good word: I speak of my works to the King. | GAUDEAMUS omnes in Domino, diem festum celebrantes sub honore beatae Agathae Virginis et Martyris: de cujus passione gaudent Angeli, et collaudant Filium Dei. Ps. Eructavit cor meum verbum bonum: dico ego opera mea Regi.
collect | text | O GOD, Who among the other marvels of Thy power hast, even on the weaker sex, conferred the victory of martyrdom: mercifully grant that we who celebrate the heavenly birthday of blessed Agatha Thy Virgin and Martyr, may by her example advance unto Thee. Through &c.
epistle | reading | dr:1 Cor. 1:26-31
gradual | chant | God will help her with His countenance: God is in her midst, she shall not be moved. The stream of the river gladdeneth the city of God: the Most High hath sanctified His tabernacle. Allel., allel. I spoke of Thy testimonies before kings, and was not put to shame. Allel. | Adjuvabit eam Deus vultu suo: Deus in medio ejus, non commovebitur. Fluminis impetus laetificat civitatem Dei: sanctificavit tabernaculum suum Altissimus. Alleluia, alleluia. Loquebar de testimoniis tuis in conspectu regum, et non confundebar. Alleluia. | After Septuagesima the Gradual is said to the asterisk only, and then the Tract, Qui seminant, page 311.
gospel | reading | dr:Matt. 19:3-12
offertory | chant | After her shall Virgins be brought unto the King: her neighbours shall be brought unto Thee. | Afferentur Regi Virgines post eam: proximae ejus afferentur tibi.
secret | text | RECEIVE, O Lord, the Gifts which we bring on this solemnity of blessed Agatha Thy Virgin and Martyr, through whose patronage we hope for deliverance. Through &c.
communion | chant | Him invoke I, the Living God, Who deigned to heal my every wound, and to restore my breast unto my body. | Qui me dignatus est ab omni plaga curare, et mamillam meam meo pectori restituere, ipsum invoco Deum vivum.
postcommunion | text | MAY the Mysteries which we have received come to our help, O Lord: and blessed Agatha Thy Virgin and Martyr interceding, confirm us in Thine everlasting protection. Through &c.

[sancti.02_06_st_titus]
mass_reference | ref | Mass, Statuit, page 323, the Collect and Gospel excepted.
collect | text | O GOD, Who with apostolic virtues didst adorn blessed Titus Thy Confessor and Pontiff, grant, through his merits and intercession, that we, living justly and godly in this life, may deserve to reach our heavenly home. Through &c. |  | In Lent, a Commemoration thereof.
commemoration_collect | ref | Commemoration of St. Dorothy, Virgin and Martyr, from the Mass, Me expectaverunt, page 341.
gospel | ref | Gospel, At that time: The Lord appointed &c., page 297.

[sancti.02_07_st_romuald]
mass_reference | ref | Mass, Os justi, page 337.

[sancti.02_08_st_john_of_matha]
mass_reference | ref | Mass, Os justi, page 331, excepting the Collect.
collect | text | O GOD, Who wert pleased, by a heavenly direction through blessed John to establish the Order of the most Holy Trinity for the ransom of captives from the power of the Saracens: grant, we beseech Thee, that through his interceding merits, we may by Thy help, be delivered from the captivity of soul and body. Through &c. |  | In Lent, Commemoration thereof.

[sancti.02_09_st_cyril_of_alexandria]
mass_reference | ref | Mass (the Prayers excepted), In medio, page 327 (Epistle, No. 3; Gradual, Offert., and Comm. as given in the first places).
collect | text | O GOD, Who didst make blessed Cyril Thy Confessor and Pontiff an invincible champion of the most blessed Virgin Mary's divine Motherhood: grant, by his intercession, that we, who believe her to be truly the Mother of God, may be saved through her maternal protection. Through the same &c. |  | In Lent, Commem. thereof.
commemoration_collect | ref | Commem. of St. Apollonia, Virgin and Martyr, from Mass, Loquebar, page 339.
secret | text | DO Thou, Almighty God, graciously look upon our Gifts: and, through the intercession of blessed Cyril, grant that we may attain to receive worthily in our hearts Thine only-begotten Son, Jesus Christ our Lord: Who is co-eternal with Thee in Thy glory, and with Thee liveth &c. |  | Commem., page 341.
postcommunion | text | REFRESHED by these Divine Mysteries, we suppliantly beseech Thee, O Lord, that, helped by the example and merits of the blessed Pontiff Cyril, we may attain to be worthy servants of the most holy Mother of Thine only-begotten Son: Who with Thee liveth &c. |  | Commem., page 341.

[sancti.02_10_st_scholastica]
mass_reference | ref | Mass, Dilexisti, page 344. |  | (In Benedictine Churches, a special Mass: see Appendix.)
collect | text | O GOD, Who to make known the way of innocence, wert pleased that the soul of blessed Scholastica Thy Virgin should enter heaven under the appearance of a dove: grant, through her merits and prayers, that we may live with such innocence, as to be worthy to reach the everlasting joys. Through. |  | In Lent, Comm. thereof.

[sancti.02_11_apparition_bvm_lourdes]
mass_reference | ref | Apparition of the B.V. Mary at Lourdes. Page 570c.

[sancti.02_12_seven_holy_founders]
introit | chant | THE Just, O Lord, have praised Thy holy Name, and have magnified with one accord Thy victorious hand: for wisdom hath opened the mouth of the dumb, and made the tongues of infants eloquent. Ps. O Lord our Lord: how admirable is Thy Name in all the earth. | JUSTI decantaverunt, Domine, nomen sanctum tuum, et victricem manum tuam laudaverunt pariter: quoniam sapientia aperuit os mutum, et linguas infantium fecit disertas. Ps. Domine Dominus noster: quam admirabile est nomen tuum in universa terra. | (In England, St. Benedict Biscop, page 608.)
collect | text | O LORD JESUS CHRIST, Who to continue the remembrance of the sufferings of Thy most holy Mother, didst, through these Seven holy Fathers, enrich Thy Church with a new household of her Servants; grant graciously that we may so join in their tears, as likewise to share in their joys. O Thou that livest &c.
lesson | ref | Lesson, Ecclus. 44, page 445, Let us praise &c.
gradual | chant | Mine elect shall not labour in vain, nor bring forth in trouble: for they are the seed of the blessed of the Lord, and their offspring with them. Their bodies are buried in peace: and their name liveth unto generation and generation. Alleluia, alleluia. Their wisdom let the people tell forth: and the Church declare their praise. Alleluia. | Electi mei non laborabunt frustra, neque germinabunt in conturbatione: quia semen benedictorum Domini est, et nepotes eorum cum eis. Corpora ipsorum in pace sepulta sunt: et nomen eorum vivit in generationem et generationem. Alleluia, alleluia. Sapientiam ipsorum narrent populi: et laudem eorum nuntiet Ecclesia. Alleluia. | 1. From Trinity to Septuagesima.
tract | chant | They that sow in tears shall reap with joy. Going, they went and wept, casting their seeds. But coming, they shall come with great joy: bearing their sheaves. | Qui seminant in lacrimis in exultatione metent. Euntes ibant et flebant, mittentes semina sua. Venientes autem venient cum exultatione: portantes manipulos suos. | 2. From Septuagesima to Palm Sunday, the preceding Gradual is said up to the asterisk, then the following Tract.
alleluia | chant | The Lord will not forsake His Saints: they shall be preserved for ever. Alleluia. | Non derelinquet Dominus Sanctos suos: in aeternum conservabuntur. Alleluia. | 3. During Easter-time the Gradual No. 1 is said from the asterisk, and then,
gospel | reading | dr:Matt. 19:27-29
offertory | chant | I will bring them on to my holy mount, and make them joyful in my house of prayer: their burnt offerings and their sacrifices shall please me upon mine altar. | Adducam eos in montem sanctum meum, et laetificabo eos in domo orationis meae: holocausta eorum et victimae eorum placebunt mihi super altare meum.
secret | text | ACCEPT, we beseech Thee, O Lord, the Sacrifice which we offer unto Thee; and grant that, by the intercession of Thy Saints, we may serve Thee with free minds, and be inflamed with the love of the most Sorrowing Virgin Mother of Thy Son. Through the same our Lord &c.
communion | chant | I have chosen you from out of the world that ye may go and bring forth fruit: and that your fruit may endure. | Ego vos elegi de mundo ut eatis et fructum afferatis: et fructus vester maneat.
postcommunion | text | REFRESHED by this Heavenly Mystery, we beseech Thee, O Lord, that imitating the example set to us by those whose festival we celebrate, we may faithfully stand by the Cross of Jesus with Mary His Mother, and attain to reap the fruit of His Redemption. Through the same &c.

[sancti.02_14_st_valentine]
mass_reference | ref | Mass, In virtute, p. 302. |  | In Lent, this feast is only commemorated.
collect | text | GRANT, we beseech Thee, Almighty God, that we who celebrate the heavenly birthday of blessed Valentine Thy Martyr, may by his intercession be delivered from all impending evils. Through &c.
secret | text | BE Thou appeased, we beseech Thee, O Lord, by the Gifts which we offer: and blessed Valentine Thy Martyr interceding, preserve us from all dangers. Through &c.
postcommunion | text | MAY this heavenly Mystery be unto us, O Lord, a restorative to mind and body: that, by the intercession of blessed Valentine Thy Martyr, we may feel the effect of the worship which we have performed. Through.

[sancti.02_15_sts_faustinus_and_jovita]
mass_reference | ref | Mass, Salus, p. 313. |  | In Lent this feast is only commemorated.

[sancti.02_18_st_simeon]
mass_reference | ref | Mass, Statuit, p. 298. |  | In Lent, this feast is only commemorated.

[sancti.02_22_st_peters_chair_at_antioch]
mass_reference | ref | Mass as on Jan. 18th, page 390, but without the Commem. of St. Prisca. |  | In Lent, Commem. thereof.

[sancti.02_23_st_peter_damian]
mass_reference | ref | Mass, In medio, p. 327 (3rd Epistle, 1st Grad., Offert., and Comm.).
collect | text | GRANT us, we beseech Thee, Almighty God, to follow the teaching and example of blessed Peter Thy Confessor and Pontiff: that by a contempt of earthly things we may attain unto the joys that are eternal. Through. |  | In Lent, Commem. thereof. Also, when proper, of the Vigil: see below.¶The last Gospel, in Lent, is of the Lenten week day; out of Lent, either of the Vigil, or as usual.¶The Vigil of St. Matthias the Apostle, in Leap Years, is on the 24th Feb. but in other years on the 23rd. See Notes V. 4, p. xiii; VI. 2, p. xv; VIII. p. xvii. In Lent the Vigil is only commemorated. Mass, Ego autem, page 293.

[sancti.02_24_st_matthias]
introit | ref | Introit, Mihi autem, page 295. |  | See Note VII. Cl. 4, p. xvi.
collect | text | O GOD, Who didst associate blessed Matthias to the company of Thine Apostles, grant, we beseech Thee, that, through his intercession, we may ever feel ourselves encompassed by Thy tender mercy. Through &c. |  | In Lent, Commemoration thereof.
lesson | reading | dr:Acts 1:15-26
gradual | ref | Gradual, No. 2, page 296, Nimis honorati, with the Tract for St. Matthias's Day.
gospel | ref | Gospel, At that time Jesus answering said, page 320.
offertory | ref | Offert., No. 3, page 297, Constitues eos.
secret | text | MAY the prayer of blessed Matthias Thine Apostle, O Lord, accompany the Sacrifice which we offer for consecration unto Thy Name: and grant that through that prayer we may be both cleansed and defended. Through &c. |  | (Comm. of Lent.)
preface | ref | Preface, No. 11, page 18.
communion | ref | Comm., Vos qui secuti, page 298.
postcommunion | text | GRANT, we beseech Thee, Almighty God, that by means of this holy Sacrament which we have received, we may, through the intercession of blessed Matthias Thine Apostle, obtain both pardon and peace. Through &c. |  | (Comm. of Lent.)

# ---- Slice 3a: March ----
[sancti.03_04_st_casimir]
mass_reference | ref | Mass, Os justi, page 331.
collect | text | O GOD, Who didst so strengthen blessed Casimir that, amid the surrounding pleasures of a royal court, and the enticements of the world, he remained steadfast in virtue: we beseech Thee, that through his intercession, Thy faithful people may despise earthly things, and ever aspire after those of heaven. Through &c. |  | In Lent, Commemoration thereof.
commemoration_collect | ref | Commem. of St. Lucius, Pope and Martyr, from Mass, Sacerdotes, page 301. |  | Out of Lent, 3rd Collect &c., page 5.

[sancti.03_06_sts_perpetua_and_felicitas]
mass_reference | ref | Mass of the Common, p. 347. |  | With Sts. Satyrus, Saturninus, Revocatus, and Secundulus, Martyrs.

[sancti.03_07_st_thomas_aquinas]
mass_reference | ref | Mass, In medio, page 327 (2nd Lesson, I desired; 1st Gradual, Offert., and Comm.).
collect | text | O GOD, Who dost shed great lustre upon Thy Church by the admirable learning of blessed Thomas Thy Confessor, and enrichest her through his holy labours: grant, we beseech Thee, that we may in mind understand the things which he taught, and in action imitate those which he accomplished. Through &c. |  | In Lent, Commemoration thereof.

[sancti.03_08_st_john_of_god]
mass_reference | ref | Mass, Os justi, page 331, the Collect and Gospel excepted. |  | (In England, St. Felix: see Appendix.)
collect | text | O GOD, Who didst enable blessed John, kindled as he was with the fire of Thy love, to pass unhurt through the midst of flames, and, by means of him didst enrich Thy Church with a new Offspring: grant, by the help of his merits, that our vices may be healed by the fire of Thy charity, and that we may obtain the everlasting remedies. Through &c. |  | In Lent, Commemoration thereof.
gospel | ref | Gospel, The Pharisees came to Jesus, page 261.

[sancti.03_09_st_frances_of_rome]
mass_reference | ref | Mass, Cognovi, page 348.
collect | text | O GOD, Who among other gifts of Thy grace, didst favour Thy servant blessed Frances with the intimate company of an Angel: grant, we beseech Thee, that through the help of her intercession, we may become worthy to attain unto the fellowship of the Angels. Through &c. |  | In Lent, Commemoration thereof.

[sancti.03_10_forty_martyrs]
introit | ref | Introit, No. 5, page 316, Clamaverunt.
collect | text | GRANT, we beseech Thee, Almighty God, that we, who know these glorious Martyrs to have been valiant in the confession of Thy faith, may now feel them compassionate in interceding for us with Thee. Through &c. |  | (Commem. of Lent.)
epistle | ref | Epistle, No. 1, page 316, Brethren, The Saints by faith.
gradual | ref | Gradual, No. 1, page 319, Ecce quam, and Tract, Qui seminant.
gospel | ref | Gospel, Luke 6, page 313.
offertory | ref | Offert., No. 2, page 322, Laetamini.
secret | text | LOOK down, we beseech Thee, O Lord, and be appeased by this Sacrifice: that, Thy holy Martyrs interceding, it may profit us both unto devotion and salvation. Through &c. |  | (Comm. of Lent.)
communion | ref | Comm., No. 3, page 322, Quicumque.
postcommunion | text | GRANT, we beseech Thee, Almighty God, that we may obtain the effect of that salvation, of which, in these Mysteries, we have received the pledge. Through &c. |  | (Comm. of Lent.)

[sancti.03_12_st_gregory_i]
introit | ref | Introit, Sacerdotes Dei, page 301.
collect | text | O GOD, Who upon the soul of Thy servant Gregory didst confer the rewards of everlasting blessedness, graciously grant that we, who are pressed down by the weight of our sins, may obtain relief through his prayers with Thee. Through &c. |  | (Commem. of Lent.)
epistle | ref | Epistle, Dearly beloved, I charge thee, No. 3, page 328.
gradual | chant | The Lord hath sworn, and will not repent: Thou art a Priest for ever, after the order of Melchisedech. The Lord said unto my Lord: Sit Thou at my right hand. | Juravit Dominus, et non poenitebit eum: Tu es Sacerdos in aeternum, secundum ordinem Melchisedech. Dixit Dominus Domino meo: Sede a dextris meis.
tract | ref | Then the Tract, Beatus vir, No. 3, page 330.
gospel | ref | Gospel, Matt. 5, Ye are the salt, p. 330.
offertory | ref | Offert., Veritas mea, p. 331.
secret | text | GRANT, we beseech Thee, O Lord, that by the intercession of blessed Gregory, we may derive benefit from this Oblation: through the immolation of which it pleased Thee to remit the sins of the whole world. Through &c. |  | (Commem. of Lent.)
communion | ref | Comm., Fidelis servus, page 331.
postcommunion | text | O GOD, Who for his merits didst raise the blessed Pontiff Gregory to the fellowship of Thy Saints: grant graciously that we who celebrate this festival in remembrance of him, may likewise imitate the examples set us in his life. Through &c. |  | (Commem. of Lent.)

[sancti.03_17_st_patrick]
mass_reference | ref | Mass, Statuit, page 323, the Collect excepted.
collect | text | O GOD, Who for the preaching of Thy glory among the Gentiles, wert pleased to send forth blessed Patrick Thy Confessor and Pontiff: do Thou through his merits and intercession grant, that what Thou commandest us to do, the same we may by Thy mercy accomplish. Through &c. |  | (Commem. of Lent.)

[sancti.03_18_st_gabriel]
introit | ref | Introit, Benedicite, page 523. |  | March 18. St. Cyril of Jerusalem: see March 18, p. 418.¶Where specially authorized.
collect | text | O GOD, Who, to announce the mystery of Thine Incarnation, didst from among other Angels choose the Archangel Gabriel: grant graciously, that we who on earth celebrate his festival, may feel the benefit of his patronage in heaven. O Thou that livest &c. |  | In Lent, Commemoration thereof.
lesson | reading | dr:Dan. 9:21-26
gradual | chant | Bless the Lord, all ye His Angels: ye that are mighty in strength to do His word. Bless the Lord, O my soul: and all that is within me, bless His holy Name. | Benedicite Dominum omnes Angeli ejus: potentes virtute, qui facitis verbum ejus. Benedic anima mea Dominum: et omnia interiora mea nomen sanctum ejus. | 1. In Lent.
tract | chant | Hail, Mary, full of grace: the Lord is with thee. Blessed art thou among women: and blessed is the fruit of thy womb. Behold, thou shalt conceive, and bring forth a son, and call his name Emmanuel. The Holy Ghost shall come upon thee: and the power of the Most High overshadow thee. And therefore also the Holy One that shall be born of thee, shall be called the Son of God. | Ave, Maria, gratia plena: Dominus tecum. Benedicta tu in mulieribus: et benedictus fructus ventris tui. Ecce concipies et paries filium: et vocabis nomen ejus Emmanuel. Spiritus sanctus superveniet in te: et virtus Altissimi obumbrabit tibi. Ideoque et quod nascetur ex te sanctum, vocabitur Filius Dei.
alleluia | chant | Alleluia, alleluia. Who maketh His Angels spirits: and His ministers a flame of fire. Alleluia. Hail, Mary, full of grace, the Lord is with thee: blessed art thou among women. Alleluia. | Alleluia, alleluia. Qui facit Angelos suos spiritus: et ministros suos flammam ignis. Alleluia. Ave, Maria, gratia plena, Dominus tecum: benedicta tu in mulieribus. Alleluia. | 2. If the feast be transferred to Easter-time, the following is said instead of the Gradual and Tract.
gospel | ref | Gospel, At that time, The Angel Gabriel, page 287.
offertory | ref | Offert., Stetit Angelus, page 525. |  | (Alleluia, only in Easter.)
secret | text | MAY the Offering of our service, and the prayer of blessed Gabriel the Archangel, be accepted in Thy sight, O Lord: that he who is venerated by us on earth, may be an advocate for us with Thee in heaven. Through &c. |  | (Commem. in Lent.)
communion | ref | Comm., Benedicite, page 525. |  | (Alleluia, only in Easter.)
postcommunion | text | HAVING partaken of the Mysteries of Thy Body and Blood, we entreat Thy clemency, O Lord our God, that we to whom Thine Incarnation was made known through Gabriel's message, may, through his help, likewise obtain the benefits of that Incarnation. O Thou that livest &c. |  | (Commem. of Lent.)

[sancti.03_19_st_joseph]
introit | chant | THE Just man shall flourish like a palm-tree; as a cedar of Libanus shall he be multiplied: planted in the house of the Lord, in the courts of the house of our God. [Allel., allel.] Ps. It is good to give praise to the Lord: and to make melody unto Thy Name, O Most High. | JUSTUS ut palma florebit sicut cedrus Libani multiplicabitur: plantatus in domo Domini, in atriis domus Dei nostri. [Alleluia, alleluia.] Ps. Bonum est confiteri Domino: et psallere nomini tuo, Altissime. | See Note VII., Cl. 4, p. xvi.
collect | text | WE beseech Thee, O Lord, to help us through the merits of the Spouse of Thy most holy Mother and what our own efforts cannot obtain, do Thou grant us through his intercession: O Thou that livest &c. |  | In Lent, Commem. thereof.
lesson | ref | Lesson, Beloved of God, page 337, with the Gradual, Domine praevenisti, and the Tract, Beatus vir.
alleluia | chant | Alleluia, allel. The Lord loved him and adorned him: with a robe of glory hath He invested him. Allel. The just man shall bud forth like a lily: and flourish for ever before the Lord. Alleluia. | Allel., allel. Amavit eum Dominus et ornavit eum: stolam gloriae induit eum. Alleluia. Justus germinabit sicut lilium: et florebit in aeternum ante Dominum. Alleluia. | But in Easter-time, instead of the above Gradual, is said,
gospel | ref | Gospel, When Mary the Mother of Jesus, page 49. |  | In Votive Masses said between Trinity Sunday and Septuagesima, the Gradual, Domine praevenisti, page 337, is said to the asterisk, and then the preceding verse, Allel., allel. Amavit &c. to the asterisk.
offertory | chant | My truth and my mercy are with him: and in my Name shall his horn be exalted. | Veritas mea et misericordia mea cum ipso: et in nomine meo exaltabitur cornu ejus.
secret | text | WE render unto Thee, O Lord, the duty of our service, and suppliantly entreat Thee to guard Thy Gifts within us, through the intercession of blessed Joseph, the Spouse of the Mother of Thy Son our Lord Jesus Christ: on whose venerated feast we offer unto Thee this Sacrifice of Praise. Through the same &c. |  | In Lent, Commem. thereof.
communion | chant | Joseph, Son of David, fear not to take unto thee Mary thy wife: for that which is born in her, is of the Holy Ghost. | Joseph, fili David, noli timere accipere Mariam conjugem tuam: quod enim in ea natum est, de Spiritu Sancto est.
postcommunion | text | HEAR us, we beseech Thee, O merciful God: and by the intercession of blessed Joseph Thy Confessor, graciously protect the Gifts with which Thou hast surrounded us. Through &c. |  | In Lent, Commem. thereof.

[sancti.03_21_st_benedict]
mass_reference | ref | Mass, Os justi, page 337. |  | (In Benedictine Churches, a special Mass: see Appendix.)

[sancti.03_18_st_cyril_of_jerusalem]
mass_reference | ref | Mass, In medio, page 327, the Prayers and Gospel excepted.
collect | text | GRANT us, we beseech Thee, Almighty God, by the intercession of the blessed Pontiff Cyril, so to know Thee, the one true God, and Jesus Christ Whom Thou hast sent, as to be found worthy to be numbered for evermore among the sheep who hear His voice. Through the same &c. |  | (In Lent, Commem. thereof.)
lesson | ref | Lesson, The Just shall give, No. 1, page 328, with the Gradual, No. 1, Os justi, page 329: or, in Easter-time, No. 4, page 330.
gospel | ref | Gospel, Matt. 10, When they shall persecute you, as on May 2, page 431.
offertory | ref | Offert., Justus ut palma, page 331.
secret | text | LOOK down upon the spotless Victim which we offer unto Thee, O Lord: and by the merits of blessed Cyril Thy Confessor and Pontiff, grant that we may apply ourselves to receive it with clean hearts. Through &c. |  | (Commem. of Lent.)
communion | ref | Comm., Fidelis, page 331.
postcommunion | text | THROUGH the prayers of the blessed Pontiff Cyril, may the Sacrament of Thy Body and Blood which we have received, sanctify our minds and hearts, O Lord Jesu Christ: that we may be worthy to become fellow sharers of Thy Divine nature, O Thou that livest &c. |  | (Commem. of Lent.)

[sancti.03_25_annunciation]
introit | chant | THY countenance shall all the rich among the people entreat: after her shall virgins be brought to the King: her neighbours shall be brought unto thee in joy and gladness. [Allel., allel.] Ps. My heart hath uttered a good word: I speak of my works to the King. | VULTUM tuum deprecabuntur omnes divites plebis: adducentur Regi virgines post eam: proximae ejus adducentur tibi in laetitia et exultatione. [Alleluia, alleluia.] Ps. Eructavit cor meum verbum bonum: dico ego opera mea Regi. | See Note VII., Cl. 4, p. xvi.
mass_reference | ref | The rest of the Mass, the Gradual excepted, is taken from the Mass Rorate, page 286. |  | In Lent, Commem. thereof.
gradual | chant | Grace is poured abroad in thy lips: therefore hath God blessed thee for ever. Because of truth, and meekness, and justice: and thy right hand shall lead thee marvellously. | Diffusa est gratia in labiis tuis: propterea benedixit te Deus in aeternum. Propter veritatem et mansuetudinem et justitiam: et deducet te mirabiliter dextera tua. | 1. In Lent.
tract | chant | Hearken, O daughter, and see, and incline thine ear; for the King hath greatly desired thy beauty. Thy countenance shall all the rich among the people entreat: the daughters of kings are in thine honour. After her shall virgins be brought to the King: her neighbours shall be brought to thee. They shall be brought with joy and gladness: they shall be brought into the temple of the King. | Audi, filia, et vide, et inclina aurem tuam: quia concupivit Rex speciem tuam. Vultum tuum deprecabuntur omnes divites plebis: filiae regum in honore tuo. Adducentur Regi virgines post eam: proximae ejus afferentur tibi. Adducentur in laetitia et exultatione: adducentur in templum Regis.
alleluia | chant | Allel., allel. Hail Mary, full of grace, the Lord is with thee: blessed art thou among women. Allel. The rod of Jesse hath blossomed: the Virgin hath brought forth Him Who is God and Man: God hath restored peace, reconciling in Himself the lowest with the highest. Alleluia. | Alleluia, alleluia. Ave Maria, gratia plena, Dominus tecum: benedicta tu in mulieribus. Allel. Virga Jesse floruit: Virgo Deum et Hominem genuit: pacem Deus reddidit, in se reconcilians ima summis. Alleluia. | 2. In Easter-time.

[sancti.03_27_st_john_damascene]
introit | chant | THOU hast holden me by my right hand, and hast guided me by Thy will: and with glory hast Thou received me. Ps. How good is God unto Israel: unto them that are of a right heart! | TENUISTI manum dexteram meam, et in voluntate tua deduxisti me: et cum gloria suscepisti me. Ps. Quam bonus Israel Deus: his qui recto sunt corde!
collect | text | ALMIGHTY and everlasting God: Who, that the rightfulness of the veneration of Holy Images might be maintained, didst imbue blessed John with a heavenly doctrine and a wondrous strength of spirit: do Thou grant, that, by his intercession, we, following his example, may imitate the virtues of the Saints whose Images we venerate, and so feel their patronage. Through &c. |  | In Lent, commemoration thereof.
lesson | ref | Lesson, Wisd. 10, page 303, but at the end, after the words and showed them to be liars that had maligned him, add and gave him everlasting glory. She delivered the just people, and the blameless seed from the nations that oppressed them. She entered into the soul of the servant of God, and stood against dreadful kings in wonders and signs. And she rendered to the just the wages of their labours.
gradual | chant | God Who hath girt me with strength: and made my way blameless. Who teacheth my hands to fight: and Thou hast made mine arms like a brazen bow. | Deus qui praecinxit me virtute: et posuit immaculatam viam meam. Qui docet manus meas ad praelium: et posuisti ut arcum aereum brachia mea. | Gradual &c., No. 1, is said from Septuagesima to Easter; No. 2, during Easter-time; No. 3, from Trinity to Septuagesima.¶1. Septuagesima.
tract | chant | I will pursue mine enemies, and overtake them. I will break them, and they shall not be able to stand: they shall fall under my feet. Therefore will I give glory unto Thee among the nations, O Lord: and sing a melody unto Thy Name. | Persequar inimicos meos, et comprehendam illos. Confringam illos, nec poterunt stare: cadent subtus pedes meos. Propterea confitebor in nationibus, Domine: et nomini tuo psalmum dicam.
alleluia | chant | Alleluia, alleluia. The Lord hath saved thine hand unto thee: because thou fightest the battles of the Lord. Alleluia. Blessed be the Lord my God Who teacheth mine hands to fight: and my fingers to war. Alleluia. | Alleluia, alleluia. Dominus salvavit manum tuam tibi: quia praelia Domini tu praeliaris. Alleluia. Benedictus Dominus Deus meus qui docet manus meas ad praelium: et digitos meos ad bellum. Alleluia. | 2. Easter.
gradual_02 | chant | Alleluia, alleluia. Thou hast given me the protection of Thy salvation: and Thy right hand hath upheld me. Alleluia. | Alleluia, alleluia. Dedisti mihi protectionem salutis tuae: et dextera tua suscepit me. Alleluia. | 3. Trinity. God Who, as at No. 1, but for the Tract substitute:
gospel | reading | dr:Luke 6:6-11
offertory | chant | A tree hath hope: if it be cut, it groweth up again, and the boughs thereof sprout. | Lignum habet spem: si praecisum fuerit, rursum virescit, et rami ejus pullulant.
secret | text | IN order, O Lord, that the Gifts which we offer may be worthy of Thy regard, we ask for the pious suffrage of Saint John, as also for that of the Saints whose Images we, through his zeal, now honour exposed in our churches. Through &c.
communion | chant | The arms of the wicked shall be broken in pieces: but the Lord strengtheneth the just. | Brachia peccatorum conterentur, confirmat autem justos Dominus.
postcommunion | text | MAY the Gift of which we have partaken, O Lord, protect us as with heavenly arms; and to the intercession of blessed John may there be added the united suffrages of the Saints, for the veneration of whose Images in the Church he so successfully contended. Through &c.

[sancti.03_28_st_john_of_capistran]
introit | chant | FOR me, I will rejoice in the Lord, and exult in God my Jesus: the Lord God is my strength. Ps. O rejoice unto God our helper: sing aloud unto the God of Israel. | EGO autem in Domino gaudebo, et exsultabo in Deo Jesu meo: Deus Dominus fortitudo mea. Ps. Exsultate Deo adjutori nostro: jubilate Deo Jacob.
collect | text | O GOD, Who wert pleased that by means of blessed John Thy faithful people should, through the power of the most holy Name of Jesus, triumph over the enemies of the Cross: grant, we beseech, that, by his intercession, we may defeat the snares of our spiritual foes, and deserve to receive the Crown of Justice from Thee. Through the same our Lord &c. |  | In Lent, commemoration thereof.
lesson | ref | Lesson, Wisdom 10. The Lord led the just man, page 303, but only to the words, and in bonds forsook him not, inclusively.
gradual | chant | O ye that fear the Lord, praise Him: all ye the seed of Jacob, glorify Him. Let all the seed of Israel fear Him: because He hath not slighted nor disregarded the prayer of the poor. | Qui timetis Dominum, laudate eum: universum semen Jacob glorificate eum. Timeat eum omne semen Israel: quoniam non sprevit neque despexit deprecationem pauperis. | Gradual. No. 1 is said from Septuagesima to Easter; No. 2, during Easter-time; No. 3 from Trinity to Septuagesima.¶1. Septuagesima.
tract | chant | The Lord is my strength, and my praise, and He is become my salvation: He is my God, and I will glorify Him. The Lord is like unto a man of war: the Almighty is His name. The Lord crusheth out wars: the Lord is His name. | Fortitudo mea, et laus mea Dominus, et factus est mihi in salutem: iste Deus meus, et glorificabo eum. Dominus quasi vir pugnator: Omnipotens nomen ejus. Dominus conterens bella: Dominus nomen est illi.
alleluia | chant | Alleluia, alleluia. As for me, I will sing of Thy strength: and in the morning extol Thy mercy. Alleluia. For Thou art become my support: and my refuge in the day of my trouble. Alleluia. | Alleluia, alleluia. Ego autem cantabo fortitudinem tuam: et exsultabo mane misericordiam tuam. Alleluia. Quia factus es susceptor meus: et refugium meum in die tribulationis meae. Alleluia. | 2. Easter.
gradual_02 | chant | Alleluia, alleluia. As for me, I will sing of Thy strength: and in the morning extol Thy mercy. Alleluia. | Alleluia, alleluia. Ego autem cantabo fortitudinem tuam: et exsultabo mane misericordiam tuam. Alleluia. | 3. Trinity. O ye that fear, as at No. 1, but for the Tract substitute:
gospel | reading | dr:Luke 9:1-6
offertory | chant | He called upon the Most High, mighty to fight against the enemies on all sides, and the great and holy God heard him. | Invocavit Altissimum potentem in oppugnando inimicos undique, et audivit illum magnus et sanctus Deus.
secret | text | LOOK down, O Lord, graciously on the Sacrifice which we offer: that, by the intercession of blessed John Thy Confessor, it may establish us in Thy secure protection, so that we may safely defeat the snares of our enemies. Through &c.
communion | chant | They sang Thy Holy Name, O Lord, and praised Thy victorious hand. | Decantaverunt, Domine, nomen sanctum tuum, et victricem manum tuam laudaverunt.
postcommunion | text | FILLED with this heavenly Food, and refreshed by this spiritual Cup, we beseech Thee, Almighty God; that, blessed John Thy Confessor interceding, Thou wouldest both defend us from the malignant foe, and keep Thy Church in perpetual peace. Through &c.

# ---- Slice 3b: April ----
[sancti.04_02_st_francis_of_paula]
mass_reference | ref | Mass, Justus ut palma, page 335, the following excepted.
collect | text | O GOD, the lifter-up of the humble, Who didst exalt blessed Francis Thy Confessor to the glory of Thy Saints, grant, that through his merits, and by imitation of him, we may happily obtain the rewards promised unto the humble. Through &c. |  | In Lent, Commem. thereof.
epistle | ref | Epistle, Brethren, The things that were gain, page 334.
secret | text | THROUGH the merits of blessed Francis, may these, the Gifts of a devout people, which we place upon Thine Altar, be rendered pleasing unto Thee O Lord: and, by Thy mercy, salutary unto ourselves. Through &c. |  | (Comm. of Lent.)
postcommunion | text | WE pray, O Lord, that the heavenly Sacraments of which we have partaken, may, by the intercession of blessed Francis Thy Confessor, confer upon us help both for this present, and for everlasting life. Through &c. |  | (Comm. of Lent.)

[sancti.04_04_st_isidore]
mass_reference | ref | Mass, In medio, page 327. (3rd Epistle, 1st Gradual, Offert., and Comm.) |  | In Lent, Commem. thereof.

[sancti.04_05_st_vincent_ferrer]
mass_reference | ref | Mass, Os justi, page 331, except the Collect.
collect | text | O GOD, Who wert pleased to shed lustre on Thy Church by the merits and preaching of blessed Vincent Thy Confessor, grant that we Thy servants may both derive instruction from his example, and by his patronage be delivered from all adversity. Through &c. |  | In Lent, Commem. thereof.

[sancti.04_11_st_leo_i]
introit | ref | Introit, In medio, page 327.
collect | ref | Collect, Secret, Comm., and P. Com. from the Mass, Sacerdotes, page 326. |  | In Lent, Commem. thereof.
lesson | ref | Lesson, No. 1, page 328, The just shall give; with the Gradual, Os justi, No. 1, page 329, or, in Easter-time, No. 4, page 330.
gospel | ref | Gospel, Matt. 16, as on June 29th, page 462.
offertory | ref | Offert., Inveni David, p. 325.
communion | ref | Comm., Beatus servus, p. 327.

[sancti.04_13_st_hermenegild]
mass_reference | ref | In Easter-time: Mass, Protexisti, page 306, except the Collect, as below, and the Gospel, Luke 14, page 299. The Secret and P. Com. are No. 1, 'Mart. only,' pages 307 and 308. Out of Easter: Mass, In virtute, page 302, but Collect, as below; and Gospel, Luke 14, page 299.
collect | text | O GOD, Who didst teach blessed Hermenegild Thy Martyr to discard an earthly for a heavenly kingdom, grant, we beseech Thee, that, following his example, we also may despise the things that pass by, and seek after those which are eternal. Through &c. |  | In Lent, Commem. thereof.

[sancti.04_14_st_justin]
introit | chant | THE wicked have told me fables, yet not as Thy law: but I spoke of Thy testimonies in the sight of kings and was not put to shame. [Alleluia, allel.] Ps. Blessed are the undefiled in the way: that walk in the law of the Lord. | NARRAVERUNT mihi iniqui fabulationes, sed non ut lex tua: ego autem loquebar de testimoniis tuis in conspectu regum, et non confundebar. [Alleluia, alleluia.] Ps. Beati immaculati in via: qui ambulant in lege Domini. | Commem. of Sts. Tiburtius, Valerian, and Maximus, Martyrs.
collect | text | O GOD, Who through the foolishness of the Cross didst marvellously teach blessed Justin the Martyr the surpassing knowledge of Jesus Christ: do Thou, through his intercession, grant, that, rejecting the errors that surround us, we may attain unto the firmness of Thy faith. Through the same &c. |  | In Lent, Commem. thereof.
commemoration_collect | text | GRANT, we beseech Thee, Almighty God, that we, who celebrate the festival of Thy holy Martyrs Tiburtius, Valerian, and Maximus, may also imitate their virtues. Through &c. |  | Of Sts. Tiburtius &c.
epistle | ref | Epistle, Brethren, The word of the Cross, as at the asterisk in the third line of the Epistle for April 28, page 426.
alleluia | chant | Alleluia, alleluia. The wisdom of this world is foolishness with God: for it is written, The Lord knoweth the thoughts of the wise, that they are vain. Alleluia. Yea, doubtless, and I count all things but loss, for the surpassing knowledge of Christ Jesus my Lord. Allel. | Alleluia, alleluia. Sapientia hujus mundi stultitia est apud Deum: scriptum est enim, Dominus novit cogitationes sapientium, quoniam vanae sunt. Alleluia. Verumtamen existimo omnia detrimentum esse propter eminentem scientiam Jesu Christi Domini mei. Allel. | In Easter.
gradual | chant | I will destroy the wisdom of the wise, and reject the understanding of the prudent. | Perdam sapientiam sapientium, et prudentiam prudentium reprobabo. | If the feast be celebrated between Septuagesima and Easter, the Gradual is as follows: the preceding verse, Sapientia, up to the asterisk, then the verse:
tract | chant | I judged not myself to know anything among you, save Jesus Christ, and Him crucified. We speak the wisdom of God in a mystery, a hidden wisdom which God ordained before the world unto our glory. Which none of the princes of this world knew: for had they known it, they had never crucified the Lord of glory. | Non judicavi me scire aliquid inter vos nisi Jesum Christum, et hunc crucifixum. Loquimur Dei sapientiam in mysterio, quae abscondita est, quam praedestinavit Deus ante saecula in gloriam nostram. Quam nemo principum hujus saeculi, cognovit: si enim cognovissent, numquam Dominum gloriae crucifixissent.
gospel | ref | Gospel, Luke 12. At that time: Jesus said to His disciples, There is nothing covered &c., as from the asterisk in the 3rd line of Gospel, No. 4, page 321.
offertory | chant | For I judged not myself to know anything among you, save Jesus Christ, and Him crucified. [Alleluia.] | Non enim judicavi me scire aliquid inter vos, nisi Jesum Christum, et hunc crucifixum. [Alleluia.]
secret | text | DO Thou, O Lord God, graciously receive our Gifts: the admirable Mystery of which the holy Martyr Justin did strenuously defend against the calumnies of the wicked. Through &c. |  | (Commem. of Lent.)
commemoration_secret | text | WE beseech Thee, O Lord, that this Sacrifice which we offer while commemorating the heavenly birthday of these Thy holy Martyrs, may both free us from the bonds of our depraved nature, and obtain for us the gifts of Thy mercy. Through &c. |  | Of Sts. Tiburtius &c.
communion | chant | There is laid up for me a crown of justice, which the Lord, the just judge, will render to me in that day. [All.] | Reposita est mihi corona justitiae, quam reddet mihi Dominus in illa die, justus judex. [Alleluia.]
postcommunion | text | REFRESHED with this celestial Food, we suppliantly beseech Thee, O Lord, that according to the counsels of blessed Justin Thy Martyr, we may ever abide in thanksgiving for the Gifts which we have received. Through &c. |  | (Commem. of Lent.)
commemoration_postcommunion | text | FILLED with the sacred Gift, we suppliantly beseech Thee, O Lord, that what we celebrate in fulfilment of our bounden duty, we may feel to be unto us an increase of Thy salvation. Through &c. |  | Of Sts. Tiburtius &c. ¶ Where the feast of Sts. Tiburtius &c. is kept solemnly, the Mass, in Easter-time, is Sancti tui, page 308, with the Lesson and Gospel from Mass, Protexisti, page 306, the Prayers being as above.

[sancti.04_17_st_anicetus]
mass_reference | ref | In Lent, Commem. only. Out of Easter, Mass Sacerdotes Dei, p. 301. In Easter, Mass, Protexisti, p. 306; Prayers, No. 2, for a Martyr-Bishop; Gospel, At that time Jesus said to His disciples, Amen, amen, I say to you, that you shall weep, from the 7th line of page 192. |  | (In England, St. Stephen Harding: see Appendix, page 607b.)

[sancti.04_21_st_anselm]
mass_reference | ref | Mass, In medio, page 327 (Epistle, No. 3, Dearly beloved, I charge thee; Gradual, No. 4; 1st Offert. and Comm.).
[sancti.04_22_sts_soter_and_caius]
mass_reference | ref | In Easter: Mass, Sancti tui, page 308; but Lesson, No. 7, Apoc. 19, page 318. Prayers from the Mass, Intret, page 309. Out of Easter: Mass, Intret, page 309.

[sancti.04_23_st_george]
mass_reference | ref | Mass, Protexisti, page 306, except as follows:
collect | text | O GOD, Who dost gladden us by the merits and intercession of blessed George Thy Martyr, mercifully grant, that we who beg Thy benefits through him, may obtain them by the gift of Thy grace. Through.
epistle | ref | Epistle, Dearly beloved, Be mindful, page 305.
secret | text | SANCTIFY, O Lord, the Gifts which we offer: and, blessed George Thy Martyr interceding, cleanse us by means of them from the stains of our sins. Through &c.
postcommunion | text | WE suppliantly beseech Thee, Almighty God, that they whom Thou refreshest with Thy Sacraments, may, blessed George Thy Martyr interceding, also worthily serve Thee by a manner of life pleasing unto Thee. Through &c. |  | In England, a Commemoration of the Octave of St. George is made daily from the 24th to the 29th of April, the 25th excepted.

[sancti.04_24_st_fidelis_of_sigmaringen]
mass_reference | ref | In Easter: Mass, Protexisti, page 306, the Collect excepted.
collect | text | O GOD, Who, with the palm of martyrdom and with glorious miracles, wert pleased to adorn blessed Fidelis, kindled as he was with a seraphic ardour of spirit for the propagation of the true faith: we beseech Thee, that through his merits and prayers, Thou wouldest so confirm us by Thy grace in faith and charity, that in Thy service we may deserve to be found faithful even unto death. Through &c. |  | Secret, and P. Com., No. 1, for a Martyr only. ¶ Out of Easter: Mass, In virtute, page 302; but Collect as above, and Gospel, Luke 14, page 299. ¶ In England, St. Mellitus. See the Appendix for England.

[sancti.04_25_st_mark]
mass_reference | ref | As to the Litany and Procession, see page 198. At the Procession the Mass of the Rogations is said, page 198, without a Commemoration of St. Mark, unless only one Mass be said. For the Feast, the Mass in Easter is Protexisti, page 306; excepting the Prayers, Epistle and Gospel as below. Out of Easter, the Mass, Mihi autem, page 295 (Gradual, No. 3, Offert., No. 1); but the Prayers, Epistle and Gospel as below. |  | The Station in Rome is at St. Peter's.
collect | text | O GOD, Who didst uplift blessed Mark Thine Evangelist unto the grace of preaching the Gospel: grant, we beseech Thee, that we may ever both profit by his teaching, and be defended by his prayers. Through &c.
lesson | ref | Lesson, Ezech. 1, As for the likeness, page 295.
gospel | ref | Gospel, Luke 10, The Lord appointed, page 297.
secret | text | WE, who offer our Gifts unto Thee on this festival of blessed Mark Thine Evangelist, beseech Thee, O Lord, that he, whom the preaching of the Gospel made glorious, may by his intercession render us, both in word and in deed, acceptable unto Thee. Through &c.
preface | ref | Preface, No. 11, page 18.
postcommunion | text | MAY Thy holy Mysteries, we beseech Thee, O Lord, afford us a continual protection: such as, through the prayers of blessed Mark Thine Evangelist, may ever defend us from all adversity. Through &c.

[sancti.04_26_sts_cletus_and_marcellinus]
mass_reference | ref | In Easter: Mass, Sancti tui, page 308, but Collect as below. Secret and P. Com., No. 1. Out of Easter: Mass, Intret, p. 309.
collect | text | MAY the precious confession of Thy blessed Martyrs and Pontiffs Cletus and Marcellinus be an encouragement to us, O Lord: and their pious intercession a continual defence. Through &c.

[sancti.04_28_st_paul_of_the_cross]
introit | chant | WITH Christ am I nailed unto the Cross: yet I live, now not I, but Christ liveth in me: in the faith live I of the Son of God Who loved me, and delivered Himself for me. [Allel., all.] Ps. Blessed is the man that understandeth concerning the needy and the poor: the Lord will deliver him in the evil day. | CHRISTO confixus sum Cruci: vivo autem jam non ego: vivit vero in me Christus: in fide vivo Filii Dei qui dilexit me, et tradidit semetipsum pro me. [Alleluia, alleluia.] Ps. Beatus qui intelligit super egenum et pauperem: in die mala liberabit eum Dominus.
collect | text | O LORD JESUS CHRIST, Who didst bestow upon blessed Paul an especial love for the preaching of the Mystery of Thy Cross, and wert pleased that through him a new household should flourish forth in Thy Church: grant, through his intercession, that by ever recalling to our minds Thy Passion on earth, we may deserve to reap the fruit thereof in heaven, O Thou that livest &c.
commemoration_collect | ref | Commem. of St. Vitalis, Martyr: Collect, Grant, page 303.
epistle | reading | dr:1Cor. 1:17-25, 30
alleluia | chant | Alleluia, allel. Christ died for all, that they also that live, may now not live to themselves, but unto Him Who for them died, and rose again. Alleluia. If sons, then heirs also: heirs indeed of God, and joint-heirs with Christ: yet so if we suffer with Him, that we may also be glorified with Him. Alleluia. | Alleluia, alleluia. Pro omnibus mortuus est Christus, ut et qui vivunt, jam non sibi vivant, sed ei qui pro ipsis mortuus est et resurrexit. Allel. Si filii, et heredes: heredes quidem Dei, coheredes autem Christi: si tamen compatimur, ut et conglorificemur. Alleluia. | 1. In Easter-time.
gradual | chant | But God forbid that I should glory, save in the Cross of our Lord Jesus Christ, by Whom the world is crucified unto me, and I to the world. I judged not myself to know anything among you, save Jesus Christ, and Him crucified. Alleluia, alleluia. Christ suffered for us, leaving you an example that ye should follow His steps. Alleluia. | Mihi autem absit gloriari, nisi in Cruce Domini nostri Jesu Christi: per quem mihi mundus crucifixus est, et ego mundo. Non judicavi me scire aliquid inter vos, nisi Jesum Christum, et hunc crucifixum. Allel., all. Christus passus est pro nobis, vobis relinquens exemplum, ut sequamini vestigia ejus. Allel. | 2. If the feast is transferred to after Trinity Sunday.
gospel | ref | Gospel, Luke 10, The Lord appointed, page 297.
offertory | chant | Walk ye in love, as Christ also loved us, and delivered Himself for us an oblation and a sacrifice to God, for an odour of sweetness. [Alleluia.] | Ambulate in dilectione, sicut et Christus dilexit nos, et tradidit semetipsum pro nobis oblationem et hostiam Deo, in odorem suavitatis. [Allel.]
secret | text | MAY these Mysteries of Thy Passion and Death confer upon us, O Lord, a heavenly fervour: a fervour like unto that wherewith blessed Paul, when offering these Mysteries, tendered his body as a sacrifice, living, holy, and pleasing unto Thee: Who livest and reignest &c.
commemoration_secret | ref | Commem., Receive, page 304.
communion | chant | If ye partake of the sufferings of Christ, rejoice: that when His glory is revealed, ye may also be glad with exceeding joy. [Alleluia.] | Communicantes Christi passionibus, gaudete: ut in revelatione gloriae ejus gaudeatis exultantes. [Alleluia.]
postcommunion | text | WE have received, O Lord, the Divine Sacrament, that perpetual memorial of Thy boundless love: grant, we beseech Thee, that, by the merits of blessed Paul, and by imitation of him, we may draw from Thy fountains the water that springeth up unto everlasting life, and by our manner of life keep impressed in our hearts the most holy Passion of Thee: Who livest &c.
commemoration_postcommunion | ref | P. Com., Grant, p. 304. |  | Where the Mass is of St. Vitalis, it is Protexisti, page 306: with the Prayers, No. 1, for a Martyr only.

[sancti.04_29_st_peter_martyr]
mass_reference | ref | In Easter: Mass, Protexisti, page 306, the Prayers and Epistle excepted. Out of Easter: Mass, Laetabitur, page 304, but Prayers as follows and Gospel, Matt. 16, page 302.
collect | text | GRANT us, we beseech Thee, Almighty God, to honour with due devotion the faith of blessed Peter Thy Martyr: he, who, in the spreading of that faith, deserved to obtain the palm of martyrdom. Through &c.
epistle | ref | Epistle, Dearly beloved, be mindful &c., page 305.
secret | text | DO Thou, O Lord, through the intercession of blessed Peter Thy Martyr, mercifully hearken unto the prayers which we offer unto Thee: and keep under Thy protection those who sally forth in defence of the faith. Through &c.
postcommunion | text | MAY the Sacraments which we have received keep Thy faithful people, O Lord: and blessed Peter Thy Martyr interceding, protect them from every hostile attack. Through &c.

[sancti.04_30_st_catherine_of_sienna]
mass_reference | ref | Mass, Dilexisti, page 344, the Prayers excepted. |  | (In Dominican Churches, a special Mass, page 586.) ¶ (In England, Octave of St. George: Mass as on 23rd April, p. 424.)
collect | text | GRANT, we beseech Thee, Almighty God, that we who celebrate the heavenly birthday of blessed Catherine Thy Virgin, may both rejoice on this solemn anniversary, and also profit by the example of so great a virtue. Through &c.
secret | text | UNTO Thee, O Lord, may the prayers ascend which we offer on the solemnity of blessed Catherine: as also this salutary Offering, redolent with a virginal fragrance. Through &c.
postcommunion | text | MAY the heavenly Table of which we have partaken, O Lord, confer upon us everlasting life: that Table which supported even the earthly life of blessed Catherine Thy Virgin. Through &c.

# ---- Slice 4a: May ----
[sancti.05_01_sts_philip_and_james]
introit | chant | UNTO Thee, O Lord, in the time of their trouble they cried: and Thou from heaven didst hearken unto them. [Alleluia, alleluia.] Ps. Rejoice, ye just, in the Lord: praise becometh the upright. | CLAMAVERUNT ad te, Domine, in tempore afflictionis suae: et tu de coelo exaudisti eos. [Alleluia, allel.] Ps. Exultate, justi, in Domino: rectos decet collaudatio. | The alleluias in brackets are said in Easter-time only.
collect | text | O GOD, Who year by year dost gladden us with the solemnity of Thine Apostles Philip and James: grant, we beseech Thee, that we who rejoice in their merits, may seek instruction from their example. Through &c.
lesson | ref | Lesson, The Just shall stand, page 306.
alleluia | chant | Alleluia, alleluia. The heavens shall praise Thy wondrous works, O Lord: even Thy truth in the Church of the Saints. Allel. So long a time have I been with you, and have ye not known me? Philip, he that seeth me, seeth my Father also. Alleluia. | Alleluia, alleluia. Confitebuntur coeli mirabilia tua, Domine: etenim veritatem tuam in Ecclesia Sanctorum. Alleluia. Tanto tempore vobiscum sum, et non cognovistis me? Philippe, qui videt me, videt et Patrem meum. All. | Should this feast be celebrated out of Easter-time, the Gradual, Constitues, page 295, is substituted for that part of the following verse which precedes the asterisk.
gospel | reading | dr:John 14:1-13
offertory | chant | The heavens shall praise Thy wondrous works, O Lord: and Thy truth in the Church of the Saints: (Allel., allel.) | Confitebuntur coeli mirabilia tua, Domine: et veritatem tuam in Ecclesia Sanctorum: (Allel., allel.)
secret | text | GRACIOUSLY receive, O Lord, the Offerings which we bring on the solemnity of Thine Apostles Philip and James, and turn aside all the evils which we deserve. Through &c.
preface | ref | Preface, No. 11, page 18.
communion | chant | So long a time have I been with you, and have ye not known me? Philip, he that seeth me, seeth my Father also (alleluia): believest thou not that I am in the Father, and the Father in me? (Alleluia, alleluia.) | Tanto tempore vobiscum sum, et non cognovistis me? Philippe, qui videt me, videt et Patrem meum (alleluia): non credis quia ego in Patre, et Pater in me est. (Alleluia, alleluia.)
postcommunion | text | REPLENISHED with these salutary Mysteries, we beseech Thee, O Lord, that we may be aided by the prayers of those whose festival we celebrate. Through &c.

[sancti.05_02_st_athanasius]
introit | ref | Introit, In medio, page 327.
collect | ref | Collect, Graciously hearken, page 326 (Secret and P. Com. from the same Mass).
epistle | reading | dr:2Cor. 4:5-14
alleluia | chant | Alleluia, alleluia. Thou art a Priest for ever, after the order of Melchisedech. Alleluia. Blessed is the man that endureth temptation: for when he hath been proved, he shall receive the crown of life. Alleluia. | Allel., allel. Tu es Sacerdos in aeternum secundum ordinem Melchisedech. Alleluia. Beatus vir qui suffert tentationem: quoniam cum probatus fuerit, accipiet coronam vitae. Alleluia. | In Easter-time.
gradual | ref | Out of Easter, the Gradual, No. 2, Ecce sacerdos, page 329, is said: substituting at the dagger the above V., Beatus vir, for the V., Juravit.
gospel | reading | dr:Matt. 10:23-28
offertory | chant | I have found David my servant, with my holy oil have I anointed him: for my hand shall help him, and mine arm shall strengthen him. (Alleluia.) | Inveni David servum meum, oleo sancto meo unxi eum: manus enim mea auxiliabitur ei, et brachium meum confortabit eum. (All.)
secret | ref | Secret, May the yearly festival, page 327.
communion | chant | What I tell you in darkness, speak ye in the light, saith the Lord: and what ye hear in the ear, preach ye on the housetops. (Alleluia.) | Quod dico vobis in tenebris, dicite in lumine, dicit Dominus: et quod in aure auditis, praedicate super tecta. (Alleluia.)
postcommunion | ref | P. Com., O God, the Rewarder, page 327.

[sancti.05_03_finding_of_holy_cross]
introit | chant | BUT we ought to glory in the Cross of our Lord Jesus Christ, in Whom is our salvation, life and resurrection: by Whom we are saved. [Alleluia, alleluia.] Ps. God be merciful to us, and bless us: may He cause the light of His countenance to shine upon us, and have mercy on us. | NOS autem gloriari oportet in Cruce Domini nostri Jesu Christi, in quo est salus, vita et resurrectio nostra: per quem salvati et liberati sumus. [Alleluia, alleluia.] Ps. Deus misereatur nostri, et benedicat nobis: illuminet vultum suum super nos, et misereatur nostri.
collect | text | O GOD, Who in the memorable Finding of the Cross of our Redemption didst renew the wonders of Thy Passion: grant, that by means of the ransom paid on that Tree of Life, we may obtain help for life everlasting, O Thou that livest &c.
commemoration_collect | text | GRANT, we beseech Thee, Almighty God, that we who celebrate the heavenly birthday of Thy Saints Alexander, Eventius, Theodulus, and Juvenal, may by their intercession, be preserved from all impending evils. Through &c. |  | In private Masses the following Comm. is made of Sts. Alexander, Eventius, and Theodulus, Martyrs, and of St. Juvenal, Bishop and Confessor.
epistle | ref | Epistle, Brethren, let this mind, page 135.
alleluia | chant | Alleluia, alleluia. Tell ye among the Gentiles, the Lord hath reigned from the Tree. Alleluia. O Sweet Wood, that bearest such sweet nails, so sweet a burden: thou that wert alone worthy to bear the Lord and King of heaven. Alleluia. | Allel., allel. Dicite in gentibus, quia Dominus regnavit a Ligno. Alleluia. Dulce Lignum, dulces clavos, dulcia ferens pondera: quae sola fuisti digna sustinere Regem coelorum et Dominum. All. | In Easter-time.
gradual | ref | Out of Easter: Gradual as on the 14th of September, page 512.
gospel | reading | dr:John 3:1-15
offertory | chant | The right hand of the Lord hath wrought strength, the right hand of the Lord hath exalted me: I shall not die, but live, and declare the works of the Lord: (alleluia). | Dextera Domini fecit virtutem, dextera Domini exaltavit me: non moriar sed vivam, et narrabo opera Domini: (alleluia).
secret | text | LOOK down, O Lord, and be appeased by the Sacrifice which we offer unto Thee: that it may deliver us from all the evils of war, and, by the standard of Thy Son's holy Cross, establish us in the security of Thy protection, that we may overcome the snares of the powers that oppose us. Through the same &c.
commemoration_secret | text | MAY a plenteous blessing descend upon these Offerings, we beseech Thee, O Lord: and both mercifully work out our sanctification, and gladden us in the solemnity of these Thy Saints. Through &c. |  | Of Sts. Alexander &c.
preface | ref | Preface of the Cross, No. 6, page 16.
communion | chant | By the sign of the Cross, deliver us from our enemies, O Thou our God: (allel.) | Per signum Crucis de inimicis nostris libera nos, Deus noster: (allel.)
postcommunion | text | FILLED with this heavenly Food, and refreshed by this spiritual Cup, we beseech Thee, Almighty God, to defend from the malignant foe, those whom Thou hast bid to triumph by the Wood of the holy Cross, that weapon of justice for the salvation of the world. Through the same our Lord &c.
commemoration_postcommunion | text | REFRESHED by participation in this sacred Gift, we beseech Thee, O Lord our God, that by the intercession of Thy Saints Alexander, Eventius, Theodulus and Juvenal, we may experience the effect of the worship which we perform. Through &c. |  | Of Sts. Alexander &c. ¶ The Mass of Sts. Alexander &c., is, in Easter, Sancti tui, p. 308: out of Easter, Sapientiam, page 312: the Prayers as above.

[sancti.05_04_st_monica]
mass_reference | ref | Mass, Cognovi, p. 348. |  | (In Eng., Bd. John Fisher, etc.; p. 613.)
collect | text | O GOD, the Comforter of the afflicted, and the salvation of them that hope in Thee: Thou Who didst mercifully receive the pious tears of blessed Monica for the conversion of her son Augustin: grant, that by their joint intercession, we may bewail our sins, and obtain Thine indulgent grace. Through &c.
epistle | ref | Epistle, 1 Tim. 5, page 350.
gospel | ref | Gospel, Luke 7, page 257.

[sancti.05_05_st_pius_v]
mass_reference | ref | Mass, Statuit, page 323, the Collect excepted.
collect | text | O GOD, Who for the overthrow of the enemies of Thy Church, and for the restoration of Divine Worship, wert pleased to choose as Thine instrument the Chief Pontiff blessed Pius: grant us the help of his protection : and so let us cleave unto Thy service, that overcoming all the plots of our enemies, we may rejoice in perpetual peace. Through &c.

[sancti.05_06_st_john_before_latin_gate]
mass_reference | ref | In Easter-time, Mass, Protexisti, page 306, excepting what follows below. Out of Easter: Mass as on Dec. 27, page 59: but the Prayers and Gospel as follows.
collect | text | O GOD, Who seest that on every side our many ills do sorely grieve us: grant, we beseech Thee, that of blessed John Thine Apostle and Evangelist the glorious intercession may protect us. Through &c.
alleluia | chant | Alleluia, allel. The Just man shall flourish like a palm tree: as a cedar of Libanus shall he be multiplied. Alleluia. The Just man shall bud forth like a lily: and flower for ever before the Lord. Alleluia. | Alleluia, allel. Justus ut palma florebit; sicut cedrus Libani multiplicabitur. Alleluia. Justus germinabit sicut lilium: et florebit in aeternum ante Dominum. Alleluia.
gospel | ref | Gospel, Matt. 20, as on July 25th, page 483.
secret | text | ACCEPT our Gifts and Offerings, we beseech Thee, O Lord: and do Thou both cleanse us by means of these heavenly Mysteries, and of Thy mercy hear us. Through &c.
preface | ref | Preface, No. 11, page 18.
postcommunion | text | WE beseech Thee, O Lord, that the Heavenly Bread, with which we have been refreshed may sustain us unto life everlasting. Through &c.

[sancti.05_07_st_stanislas]
mass_reference | ref | In Easter, the Mass, Protexisti, page 306; Collect as below. Out of Easter: Mass, Sacerdotes, page 301; but Collect as follows, and Gospel, Luke 14, page 299.
collect | text | O GOD, for Whose honour the glorious Pontiff Stanislas fell beneath the swords of the wicked : grant, we beseech Thee, that all who implore his help, may obtain a salutary effect to their petitions. Through &c. |  | Secret and P. Com., as at No. 2 for 'Martyr-Bishops.'

[sancti.05_08_apparition_of_st_michael]
mass_reference | ref | Mass as on Michaelmas-day, page 523, but with the changes proper to the Paschal Season.

[sancti.05_09_st_gregory_nazianzen]
mass_reference | ref | Mass, In medio, page 327 (Lesson, No. 1, The just shall give; Gradual, for Easter-time, No. 4; and the first Offert. and Comm.).

[sancti.05_10_st_antoninus]
mass_reference | ref | Mass, Statuit, page 323.
collect | text | HELP us, O Lord, through the merits of blessed Antoninus Thy Confessor and Pontiff: that even as we proclaim Thee marvellous in him, so we may give glory unto Thee for Thy mercy unto ourselves. Through &c.
commemoration_collect | text | GRANT, we beseech Thee, Almighty God, that we, who celebrate the festival of Thy blessed Martyrs Gordian and Epimachus, may have the help of their intercession with Thee. Through &c. |  | Commemoration of Sts. Gordian and Epimachus, Martyrs.
commemoration_secret | text | ACCEPT graciously, O Lord, the Offerings dedicated unto Thee through the merits of Thy blessed Martyrs Gordian and Epimachus: and grant that they may conduce to our perpetual support. Through &c.
commemoration_postcommunion | text | WE, who have partaken of this heavenly Food, beseech Thee, Almighty God, that, by the intercession of Thy holy Martyrs Gordian and Epimachus, we may thereby be protected against all adversities. Through &c. |  | Where the Mass is of Sts. Gordian and Epimachus, it is Sancti tui, page 308, with the preceding Prayers, and the Lesson, Apoc. 19 No. 7, page 318.

[sancti.05_12_sts_nereus_achilleus_domitilla_pancras]
introit | chant | BEHOLD, the eyes of the Lord are on them that fear Him, that hope in His mercy, alleluia: that He may deliver their souls from death, because He is our helper and protector: alleluia, alleluia. Ps. Exult, ye just, in the Lord: praise becometh the upright. | ECCE oculi Domini super timentes eum, sperantes in misericordia ejus, alleluia: ut eripiat a morte animas eorum, quoniam adjutor et protector noster est: alleluia, alleluia. Ps. Exultate, justi, in Domino: rectos decet collaudatio.
collect | text | MAY Thy holy Martyrs Nereus, Achilles, Domitilla, and Pancras, whose solemnity we keep, ever protect us, we beseech Thee, O Lord, and render us worthy of Thy service. Through &c.
lesson | ref | Lesson, The just shall stand &c., page 306.
alleluia | chant | Alleluia, alleluia. This is the true brotherhood that vanquished the world's crimes: that followed Christ, and gained heaven's glorious realms. Allel. Thee the Martyrs' white-robed army praiseth, O Lord. Allel. | Alleluia, alleluia. Haec est vera fraternitas quae vicit mundi crimina: Christum secuta est, inclyta tenens regna coelestia. Alleluia. Te Martyrum candidatus laudat exercitus, Domine. Alleluia.
gospel | ref | Gospel, John 4, page 276.
offertory | ref | Offert., Confitebuntur coeli, page 307.
secret | text | LET the confession of Thy holy Martyrs Nereus, Achilles, Domitilla and Pancras be pleasing unto Thee, O Lord: and both commend our Gifts, and ever implore for us Thy mercy. Through &c.
communion | ref | Comm., Gaudete, page 309.
postcommunion | text | WE beseech Thee, O Lord, that by the prayers of Thy blessed Martyrs Nereus, Achilles, Domitilla, and Pancras, the holy Sacraments which we have received may profit us to the increase of Thy merciful indulgence. Through &c. |  | Out of Easter-time the Mass is as follows: Introit, Salus, p. 313. Prayers as above. Epistle, No. 6, p. 318. Gradual, Gloriosus, p. 310, changing the V. at the dagger to Haec est vera. Gospel, John 4, p. 276. Offert., No. 1, and Comm. No. 2, p. 322.

[sancti.05_14_st_boniface_martyr]
mass_reference | ref | Mass, Protexisti, page 306.
collect | text | GRANT, we beseech Thee, Almighty God, that we who celebrate the festival of blessed Boniface, Thy Martyr, may be helped by his intercession with Thee. Through &c. |  | Secret and P. Com., No. 1, for a Martyr only.

[sancti.05_15_st_john_baptist_de_la_salle]
mass_reference | ref | St. John Bapt. de la Salle; page 552A.

[sancti.05_16_st_ubald]
mass_reference | ref | Mass, Statuit, page 323.
collect | text | DO Thou, we beseech Thee, O Lord, graciously impart unto us Thy help: and by the intercession of blessed Ubald Thy Confessor and Pontiff, stretch out over us, against all the malice of the devil, the right hand of Thy propitiation. Through &c.

[sancti.05_17_st_paschal_baylon]
mass_reference | ref | Mass, Os justi, page 331.
collect | text | O GOD, Who didst adorn blessed Paschal Thy Confessor with a wondrous love of the Mysteries of Thy Body and Blood: mercifully grant, that, from this divine Banquet, we also may deserve to derive the same spiritual richness which he obtained, O Thou that livest &c.

[sancti.05_18_st_venantius]
mass_reference | ref | In Easter: Mass, Protexisti, page 306, the following Prayers excepted. Out of Easter: Mass, In virtute, page 302, the following Prayers, and the Gospel, Luke 14, page 299, excepted.
collect | text | O GOD, Who hast consecrated this day by the triumph of blessed Venantius Thy Martyr, graciously hear the prayers of Thy people: and grant, that we who venerate his merits, may imitate the constancy of his faith. Through &c.
secret | text | MAY the merits of blessed Venantius render this Oblation acceptable unto Thee, Almighty God, that, supported by his help, we may become fellow-sharers of his glory. Through &c.
postcommunion | text | HAVING partaken of the Sacraments of everlasting life, we humbly beseech Thee, O Lord, that by the intercession for us of blessed Venantius Thy Martyr we may by means of these Sacraments obtain both pardon and grace. Through &c.

[sancti.05_19_st_peter_celestine]
mass_reference | ref | Mass, Statuit, page 323, the Collect and Gospel excepted. |  | (In England, St. Dunstan: see Appendix.)
collect | text | O GOD, Who having uplifted blessed Peter Celestine to the height of the Supreme Pontificate, didst also teach him to renounce it for a lowly life: grant graciously, that we, following his example, may learn to despise all worldly things, and become worthy to arrive happily at the rewards promised unto the humble. Through.
commemoration_collect | ref | Commemoration of St. Pudentiana, Virgin, from the Mass Dilexisti, page 344.
gospel | ref | Gospel, Matt. 19, page 338.

[sancti.05_20_st_bernardine_of_sienna]
mass_reference | ref | Mass, Os justi, page 331, the Collect and Gospel excepted.
collect | text | O LORD JESUS, Who unto blessed Bernardine Thy Confessor didst grant an eminent love of Thy holy Name: do Thou, we beseech Thee, by his merits and intercession, graciously pour down upon us the spirit of the love of Thee, Who livest and reignest &c.
gospel | ref | Gospel, Matt. 19, page 338.

[sancti.05_24_our_lady_help_of_christians]
mass_reference | ref | Mass, Salve, No. V. (from Pentecost to Advent), page 290, but with the special Collect, Secret, and P. Com. there provided. In Easter-time the usual alleluias are added in the Introit, Offert., and Comm.; and instead of the Gradual, Benedicta, there is said the verse, Alleluia, alleluia, Virga Jesse &c., page 290. |  | Where authorized.

[sancti.05_25_st_gregory_vii]
mass_reference | ref | Mass, Statuit, page 323, the Collect and Gospel excepted. |  | (In England, St. Aldhelm: see Appendix.)
collect | text | O GOD, the might of them that trust in Thee, Who didst strengthen blessed Gregory Thy Confessor and Pontiff with a valiant constancy for the defence of the liberty of the Church : grant us, through his example and prayers, to overcome valiantly all that is opposed to us. Through &c.
gospel | ref | Gospel, Matt. 24, page 327.
commemoration_collect | text | GRANT, we beseech Thee, Almighty God, that we who celebrate the festival of blessed Urban Thy Martyr and Pontiff, may have the help of his intercession with Thee. Through &c. |  | Commemoration of St. Urban I., Pope and Martyr.
commemoration_secret | text | MAY this Offering, we beseech Thee, O Lord, cleanse away our offences : and sanctify both the minds and bodies of Thy servants about to celebrate this Sacrifice. Through.
commemoration_postcommunion | text | REFRESHED by participation in this sacred Gift, we beseech Thee, O Lord our God, that blessed Urban Thy Martyr and Pontiff interceding, we may experience the effect of the worship which we perform. Through &c.

[sancti.05_26_st_philip_neri]
introit | chant | THE charity of God is poured abroad in our hearts by His indwelling Spirit within us. [Alleluia, alleluia.] Ps. Bless the Lord, O my soul: and all that is within me, bless His holy Name. | CARITAS Dei diffusa est in cordibus nostris per inhabitantem Spiritum ejus in nobis. [All., all.] Ps. Benedic, anima mea, Domino: et omnia quae intra me sunt, nomini sancto ejus. | (In England, St. Augustin: see Appendix, page 611.)
collect | text | O GOD, Who didst exalt blessed Philip Thy Confessor to the glory of Thy Saints: grant graciously, that we, who joyfully celebrate his festival, may profit by the example of his virtues. Through &c.
commemoration_collect | ref | Commemoration of St. Eleutherius, Pope and Martyr, from the Mass, Statuit, page 298.
lesson | ref | Lesson, No. 2, page 328, I desired, and there was given to me &c.
gradual | chant | Come, children, hearken unto me: the fear of the Lord I will teach you. Come ye near to Him and be enlightened: and your faces shall not be confounded. Alleluia, allel. From above hath He sent fire into my bones, and instructed me. Alleluia. | Venite, filii, audite me: timorem Domini docebo vos. Accedite ad eum, et illuminamini, et facies vestrae non confundentur. Alleluia, alleluia. De excelso misit ignem in ossibus meis, et erudivit me. Alleluia. | 1. Grad., out of Easter.
alleluia | chant | My heart hath grown hot within me: and in my musing shall a fire flame out. Alleluia. | Concaluit cor meum intra me: et in meditatione mea exardescet ignis. Alleluia. | 2. In Easter-time the Gradual is said from the asterisk only, and then,
gospel | ref | Gospel, Luke 12, Let your loins, page 333.
offertory | chant | I have run the way of Thy commandments: when Thou didst enlarge my heart. (All.) | Viam mandatorum tuorum cucurri: cum dilatasti cor meum. (Alleluia.)
secret | text | LOOK down, we beseech Thee, O Lord, and be appeased by this Sacrifice : and grant that the Holy Ghost may inflame us with that fire wherewith He so marvellously pierced the heart of blessed Philip. Through our Lord ... in the unity of the same H. G. &c.
commemoration_secret | ref | Comm., p. 300.
communion | chant | My heart and my flesh have exulted towards the living God. (Alleluia.) | Cor meum et caro mea exultaverunt in Deum vivum. (Alleluia.)
postcommunion | text | WE, who have been fed on the delights of heaven, beseech Thee, O Lord, that by the merits of blessed Philip Thy Confessor, and by imitation of him, we may ever desire those things on which we truly live. Through &c.
commemoration_postcommunion | ref | Commem., page 301.

[sancti.05_27_st_bede]
mass_reference | ref | Mass, In medio, page 327, the Collect excepted.
collect | text | O GOD, Who dost enlighten Thy Church by the learning of blessed Bede Thy Confessor and Doctor: mercifully grant, that we Thy servants may ever gain instruction from his wisdom, and be helped by his merits. Through &c.
commemoration_collect | ref | Commemoration of St. John I., Pope and Martyr, from the Mass, Sacerdotes Dei, page 301. In Easter-time the Mass of St. John is Protexisti, p. 306, with the Prayers as at No. 2 for a Mart.-Bishop.

[sancti.05_28_st_augustine_of_canterbury]
mass_reference | ref | Introit, Grad., Offert., and Comm. from the Mass, Sacerdotes, p. 325. |  | (In England, Bd. Margaret Pole.)
collect | text | O GOD, Who, by the preaching and miracles of blessed Augustine Thy Confessor and Pontiff, wast pleased to spread the light of the true faith upon the people of England: grant, by his intercession, that the hearts of those who have wandered away may return to the unity of Thy Truth, and that we may all be of one mind in Thy will. Through &c.
epistle | reading | dr:1Thess. 2:2-9
gospel | ref | Gospel, Luke 10, The Lord appointed, page 297.
secret | text | WE offer this Sacrifice unto Thee, O Lord, on the festival of blessed Augustine thy Confessor and Pontiff, humbly beseeching that the lost sheep may be brought back to the one fold, and be fed from this salutary Food. Through &c.
postcommunion | text | REFRESHED by this salutary Victim, we suppliantly beseech Thee, O Lord, that through the interceding prayers of blessed Augustine, It may in every place be duly offered up unto Thy Name. Through &c.

[sancti.05_29_st_mary_magdalen_of_pazzi]
mass_reference | ref | Mass, Dilexisti, page 344.
collect | text | O GOD, the lover of Virginity, Who with heavenly gifts didst adorn blessed Mary Magdalen, that Virgin burning with Thy love: grant that we may imitate the purity and charity of her whose festival we joyfully celebrate. Through &c.

[sancti.05_30_st_felix_i]
mass_reference | ref | Mass, in Easter-time, Protexisti, p. 306, prayers, No. 1. Out of Easter, Statuit, p. 298. |  | (In England, St. Eleutherius, Pope and Martyr. In Easter, Mass, Protexisti, p. 306, prayers, No. 1; out of Easter, Statuit, p. 298.)

[sancti.05_31_st_angela_merici]
mass_reference | ref | Mass, Dilexisti, page 344.
collect | text | O GOD, Who wert pleased that by means of blessed Angela a new company of holy Virgins should flower forth in Thy Church: grant us, by her intercession, an angelic manner of life: that, renouncing all things earthly, we may worthily attain unto the joys of everlasting life. Through &c.
commemoration_collect | ref | Commem. of St. Petronilla, Virg.; Mass, Vultum, p. 346.
secret | text | MAY the Sacrifice which we offer unto Thee, O Lord, in honour of the memory of blessed Angela, both implore for us the pardon of our offences, and conciliate unto us the gifts of Thy grace. Through &c.
postcommunion | text | REFRESHED by this heavenly Food, we suppliantly entreat Thee, O Lord, that, through the prayers of blessed Angela, and by imitation of her, we, cleansed from every stain, may please Thee both in mind and in body. Through &c.
# ---- Slice 4b (June): verified against Westminster IIIF page images (L0548 to L0569) ----

[sancti.06_02_sts_marcellinus_peter_erasmus]
introit | ref | Introit, Clamaverunt, No. 5, page 316.
collect | text | O GOD, Who year by year gladdenest us by the festival of Thy blessed Martyrs Marcellinus, Peter and Erasmus: grant, we beseech Thee, that we who rejoice at their merits, may be stirred up by their examples. Through &c.
epistle | ref | Epistle, Brethren, I reckon, page 235.
gradual | ref | Gradual, Clamaverunt, page 314, altering the V. at † to Ego vos.
gospel | ref | Gospel, Luke 21, page 311.
offertory | ref | Offert., No 2, page 322, Laetamini.
secret | text | WE beseech Thee, O Lord, that the Sacrifice which we, recalling to mind the heavenly birthday of Thy holy Martyrs, offer unto Thee, may both set us free from the bonds of our vices, and obtain for us the gifts of Thy mercy. Through &c.
communion | ref | Comm., No. 5, page 323, Justorum.
postcommunion | text | SATISFIED by this sacred Gift, we suppliantly entreat Thee, O Lord, that the Mysteries which we, in fulfilment of our bounden duty, do celebrate, we may feel to be an increase to our salvation. Through &c.

[sancti.06_04_st_francis_caracciolo]
introit | chant | MY heart is become like wax melting within me because the zeal of Thy house hath eaten me up. [Alleluia, alleluia.] Ps. How good is God unto Israel: unto them that are of a right heart! | FACTUM est cor meum tamquam cera liquescens in medio ventris mei: quoniam zelus domus tuae comedit me. [All., all.] Ps. Quam bonus Israel Deus: his qui recto sunt corde! | Founder of the Regular Minor Clerks (Priests).
collect | text | O GOD, Who didst adorn blessed Francis, the Founder of a new Order, with great zeal in prayer and a great love of penance: grant that we Thy servants may make such advances in the imitation of him, that by ever praying, and bringing our bodies into subjection, we also may become worthy to attain unto the glory of heaven. Through &c.
lesson | reading | dr:Wis. 4:7-16
gradual | chant | Like as the hart desireth the fountains of water: so longeth my soul after Thee, O God. My soul is athirst for the strong, the living God. Allel., allel. My flesh and my heart have fainted away: Thou, O God, art the God of my heart, and my portion for ever. Alleluia. | Quemadmodum desiderat cervus ad fontes aquarum: ita desiderat anima mea ad te, Deus. Sitivit anima mea ad Deum fortem vivum. Alleluia, allel. Defecit caro mea et cor meum: Deus cordis mei, et pars mea, Deus, in aeternum. Alleluia.
alleluia | chant | Alleluia, allel. Blessed is he whom Thou hast chosen, and taken up: he shall dwell in Thy courts. Allel. He hath dispersed, he hath given to the poor: his justice abideth for ever and ever. Alleluia. | Alleluia, allel. Beatus quem elegisti et assumpsisti: inhabitabit in atriis tuis. Alleluia. Dispersit dedit pauperibus: justitia ejus manet in saeculum saeculi. Alleluia. | In Easter-time, in place of the Gradual, is said,
gospel | ref | Gospel, Luke 12, Let your loins &c., page 333.
offertory | chant | The just man shall flourish like a palm-tree: as a cedar of Libanus shall he be multiplied. | Justus ut palma florebit: sicut cedrus Libani multiplicabitur.
secret | text | GRANT, O most merciful Jesu, that we, who commemorate the rare merits of blessed Francis, may be kindled with that same fire of charity which burnt in him, and so attain to serve worthily about this the sacred Table of Thee, Who livest and reignest &c.
communion | chant | How great is the abundance of Thy sweetness, O Lord, which Thou hast hidden for them that fear Thee! | Quam magna multitudo dulcedinis tuae, Domine, quam abscondisti timentibus te!
postcommunion | text | MAY the remembrance, we beseech Thee, O Lord, of the most holy Sacrifice which we have this day offered unto Thy Majesty on the festival of blessed Francis, ever remain grateful in our minds, and the fruit thereof enduring. Through &c.

[sancti.06_05_st_boniface_of_mainz]
introit | chant | I WILL exult in Jerusalem, and rejoice in my people, and the voice of weeping shall not any more be heard in her, nor the voice of crying. Mine elect shall not labour in vain, nor bring forth in trouble: for they are the seed of the blessed of the Lord, and their posterity with them. [Allel., allel.] Ps. O God, we have heard it with our ears: our fathers have told us the work which Thou wroughtest in their days. | EXULTABO in Jerusalem, et gaudebo in populo meo, et non audietur in eo ultra vox fletus et vox clamoris. Electi mei non laborabunt frustra, neque generabunt in conturbatione: quia semen benedictorum Domini est, et nepotes eorum cum eis. [All., all.] Ps. Deus, auribus nostris audivimus: patres nostri narraverunt opus quod operatus es in diebus eorum. | Bishop of Mainz: Apostle of Germany.
collect | text | O GOD, Who, by the zeal of blessed Boniface, Thy Martyr and Pontiff, wert pleased to call a multitude of people to the acknowledgment of Thy Name: grant graciously, that we who celebrate his festival, may also feel his patronage. Through &c.
lesson | reading | dr:Sir. 44:1-15
gradual | chant | If ye partake of the sufferings of Christ, rejoice, that when His glory is revealed, ye may also be glad with exceeding joy. If ye be reproached for the Name of Christ, blessed shall ye be: for that which is of the honour, glory, and power of God, and that which is of His Spirit shall rest upon you. Allel., all. I will bring upon him as it were a river of peace: and an overflowing torrent of glory. Alleluia. | Communicantes Christi passionibus gaudete, ut in revelatione gloriae ejus, gaudeatis exultantes. Si exprobramini in nomine Christi, beati eritis: quoniam quod est honoris, gloriae, et virtutis Dei, et qui est ejus Spiritus, super vos requiescet. Alleluia, alleluia. Declinabo super eum quasi fluvium pacis: et quasi torrentem inundantem gloriam. Alleluia. | 1. Out of Easter.
alleluia | chant | Alleluia, allel. Rejoice with Jerusalem, and be glad with her, all ye that love the Lord. Alleluia. Ye shall see, and your heart shall rejoice: and the hand of the Lord shall be known unto His servants. Alleluia. | Alleluia, alleluia. Laetamini cum Jerusalem, et exultate in ea, omnes qui diligitis Dominum. Alleluia. Videbitis, et gaudebit cor vestrum: cognoscetur manus Domini servis ejus. Alleluia. | 2. In Easter-time, there is said in place of the Gradual:
gospel | ref | Gospel, Matt. 5, as on All Saints'-Day, page 543.
offertory | chant | I will bless the Lord, Who giveth me understanding: I have set God always before me, for He is at my right hand, that I be not moved. (Alleluia.) | Benedicam Dominum qui tribuit mihi intellectum: providebam Deum in conspectu meo semper, quoniam a dextris est mihi ne commovear. (Alleluia.)
secret | text | MAY a plentiful blessing descend upon these Offerings, we beseech Thee, O Lord; and may that blessing both mercifully work out our sanctification, and also give us joy on the festival of blessed Boniface, Thy Martyr and Pontiff. Through &c.
communion | chant | To him that shall overcome will I grant to sit with me, in my throne: as I also have overcome, and am set down with my Father in His throne. (Allel.) | Qui vicerit, dabo ei sedere mecum in throno meo: sicut et ego vici, et sedi cum Patre meo in throno ejus. (Alleluia.)
postcommunion | text | SANCTIFIED by this Mystery of our salvation, we beseech Thee, O Lord, that since it hath pleased Thee to place us under the patronage of blessed Boniface Thy Martyr and Pontiff, his loving prayer may not fail us. Through &c.

[sancti.06_06_st_norbert]
mass_reference | ref | Mass, Statuit, page 323, the Collect excepted. |  | Founder of the Premonstratensians.
collect | text | O GOD, Who didst render blessed Norbert Thy Confessor and Pontiff an eminent preacher of Thy Word, and by means of him didst enrich Thy Church with a new Offspring: grant, we beseech Thee, that, through the help of his merits, what he both by word and deed did teach, we, by Thy help, may be able to put into practice. Through &c. |  | June 8. (In England, St. William of York: see Appendix.)

[sancti.06_09_sts_primus_and_felician]
introit | ref | Introit, Sapientiam, page 312.
collect | text | MAKE us, we beseech Thee, O Lord, ever to honour the feast of thy holy Martyrs Primus and Felician: and grant that through their prayers, we may feel the gifts of Thy protection. Through &c.
lesson | ref | Lesson, Wisd. 5, page 312.
gradual | ref | Gradual, No. 3, Confitebuntur, page 320.
gospel | ref | Gospel, Matt. 11, page 321.
offertory | ref | Offert., No. 3, Mirabilis, page 322.
secret | text | WE beseech Thee, O Lord, that the Sacrifice, which, on the celebration of a martyrdom precious in Thy sight, we are about to consecrate unto Thee, may propitiate Thee: and both purify us from our sins, and render acceptable unto Thee the vows of Thy servants. Through &c.
communion | ref | Comm., No. 4, Ego vos, page 322.
postcommunion | text | WE beseech Thee, Almighty God, that the festival of Thy holy Martyrs Primus and Felician, which we have celebrated with these heavenly Mysteries, may obtain for us the indulgence of Thy propitiation. Through &c.

[sancti.06_10_st_margaret_of_scotland]
mass_reference | ref | Mass, Cognovi, page 348, the Collect excepted.
collect | text | O GOD, Who didst render the blessed Queen Margaret truly admirable by reason of her eminent charity towards the poor: grant, that by her intercession and example, Thy charity may ever increase in our hearts. Through &c.

[sancti.06_11_st_barnabas]
mass_reference | ref | In Easter-time the Mass is as on the feast of St. Mark, p. 425, excepting the Prayers, Epistle, and Gospel, which are as given below. Out of Easter: Introit, Mihi autem, page 295.
collect | text | O GOD, Who dost gladden us by the merits and intercession of blessed Barnabas Thine Apostle, grant graciously, that we who beg Thy benefits through him, may obtain them by the gift of Thy grace. Through &c.
lesson | reading | dr:Acts. 11:21-26; Acts. 13:1-3
gradual | ref | Gradual, No. 3, In omnem terram, page 296.
gospel | reading | dr:Matt. 10:16-22
offertory | ref | Offert. No. 3, Constitues, page 297.
secret | text | SANCTIFY, O Lord, the Gifts which we offer: and blessed Barnabas Thine Apostle interceding, cleanse us through them from the stains of our sin. Through &c.
preface | ref | Preface No. 11, page 18.
communion | ref | Comm., Vos qui secuti, page 298.
postcommunion | text | WE suppliantly beseech Thee, Almighty God, to grant that they whom Thou dost refresh with Thy Sacraments, may, by the intercession of blessed Barnabas Thine Apostle, serve Thee worthily by a manner of life pleasing unto Thee. Through &c.

[sancti.06_12_st_john_of_san_fagondez]
mass_reference | ref | Mass, Os justi, page 331, the following Collect excepted.
collect | text | O GOD, the author of peace, and the lover of charity, Who didst wonderfully adorn blessed John Thy Confessor with the grace of reconciling opponents: do Thou, by his merits and prayers, grant that we, being confirmed in Thy love, may not by any temptations be separated from Thee. Through &c.
commemoration_collect | text | MAY the prayerful solemnity of the heavenly birthday of Thy holy Martyrs Basilides, Cyrinus, Nabor, and Nazarius shine brightly for us, we beseech Thee, O Lord: and may the grace which brought them unto everlasting glory, be increased in us by the fruit of our devotion. Through &c. |  | Commemoration of Sts. Basilides, Cyrinus, Nabor, and Nazarius, Martyrs.
commemoration_secret | text | WE solemnly offer unto Thee, O Lord, this Sacrifice in honour of the blood shed by Thy holy Martyrs Basilides, Cyrinus, Nabor, and Nazarius: we who fulfil the wondrous work of Thee, through Whom so great a victory was gained. Through &c.
commemoration_postcommunion | text | GRANT, we beseech Thee, O Lord, that celebrating for ever the festival of Thy blessed Martyrs Basilides, Cyrinus, Nabor, and Nazarius, we may always feel their patronage. Through &c. |  | The Mass of Sts. Basilides &c., is: Introit, Intret, p. 309. Prayers, as above. Epistle, Heb. 10, p. 314. Gradual, No. 5, p. 320. Gospel, Matt. 24, p. 314. Offert., No. 4, p. 322. Comm. No. 6, p. 323.

[sancti.06_13_st_antony_of_padua]
mass_reference | ref | Mass, Os justi, page 331, excepting what follows. |  | (In Franciscan Churches, a special Mass, page 588c.)
collect | text | LET the prayerful solemnity of blessed Antony Thy Confessor gladden Thy Church, O God: that she may ever be defended by spiritual help, and deserve to enjoy everlasting gladness. Through &c.
epistle | ref | Epistle, Brethren, We are made a spectacle, page 335.
gradual | ref | Gradual, Justus ut palma, p. 332, changing the V. at † to Amavit.
secret | text | MAY this Offering be made salutary unto Thy people, O Lord: for whom Thou wert pleased to offer Thyself a living Sacrifice unto Thy Father : Thou Who with the same God the Father and Holy Ghost, livest &c.
postcommunion | text | FILLED with these divine Gifts, we beseech Thee, O Lord, that by the merits and intercession of blessed Antony Thy Confessor, we may feel the effect of this salutary Sacrifice. Through &c.

[sancti.06_14_st_basil_the_great]
mass_reference | ref | Introit, In medio, page 327. Collect, Graciously hearken, page 326, with the Secret and P. Com. from the same Mass. Epistle, No. 3, 2 Tim. 4, p. 328. Gradual, Os justi, p. 329, altering V. at † to Inveni. Gospel, Luke 14, p. 299, with addition proper to this feast. Offert., Veritas, p. 300. Comm. Fidelis. p. 321.

[sancti.06_15_sts_vitus_modestus_crescentia]
introit | ref | Introit, No. 2, page 316, Multae tribulationes.
collect | text | DO Thou, we beseech Thee, O Lord, through the intercession of Thy holy Martyrs Vitus, Modestus, and Crescentia, grant that Thy Church may not be proudly minded, but advance in that lowliness which is pleasing unto Thee: that disregarding all that is evil, she may with a generous charity put into practice all that is right. Through &c.
epistle | ref | Epistle, Wisd. 3, page 310.
gradual | ref | Gradual, No. 4, page 320, Exultabunt.
gospel | ref | Gospel, Luke 10, No. 3, p. 321.
offertory | ref | Offert., No. 3, p. 322, Mirabilis.
secret | text | EVEN as the Gifts which we offer in honour of Thy Saints, attest the glory of Thy divine power: so also may they, O Lord, bring down upon us the effect of Thy salvation. Through &c.
communion | ref | Comm., No. 5, p. 323, Justorum.
postcommunion | text | FILLED with Thy solemn blessing, we beseech Thee, O Lord, that by the intercession of Thy holy Martyrs Vitus, Modestus, and Crescentia, the healing virtue of this Sacrament may benefit both our minds and bodies. Through &c. |  | June 17. In England, St. Botolph: see Appendix, page 623c.

[sancti.06_18_sts_marcus_and_marcellianus]
introit | ref | Introit, Salus, page 313.
collect | text | GRANT, we beseech Thee, Almighty God, that we who celebrate the heavenly birthday of Thy holy Martyrs Marcus and Marcellianus, may, by their intercession, be delivered from all impending evils. Through &c.
epistle | ref | Epistle, Rom. 5, No. 3, page 317.
gradual | chant | This is the true brotherhood which no assault could break: which shed its blood to follow the Lord. Alleluia. | Haec est vera fraternitas quae nunquam potuit violari certamine: qui effuso sanguine secuti sunt Dominum. Alleluia. | Gradual, No. 2, page 319, Justorum, but the V. at † is,
gospel | ref | Gospel, Luke 11, No. 2, page 321.
offertory | ref | Offert., No. 1, page 322, Anima nostra.
secret | text | SANCTIFY, O Lord, the Gifts dedicated unto Thee, and through the intercession of Thy holy Martyrs Marcus and Marcellianus, be Thou appeased by these gifts, and regard us favourably. Through.
communion | ref | Comm., No. 2, p. 322.
postcommunion | text | FILLED with the Gift of Thy salvation, we suppliantly entreat Thee, O Lord, that whilst delighting in the taste of this Sacrament, we may, by the intercession of Thy holy Martyrs Marcus and Marcellianus, be renewed by Its effect. Through &c.

[sancti.06_19_st_juliana_of_falconieri]
mass_reference | ref | Mass, Dilexisti, p. 344, excepting the Collect. |  | (A Special Mass, p. 720.)
collect | text | O GOD, Who, when blessed Juliana Thy Virgin was labouring in her last illness, wert pleased in a wonderful manner to refresh her with the precious Body of Thy Son : grant, we beseech Thee, that by her interceding merits, we also, when in our agony of death, may be refreshed and strengthened by that same Body, and be brought to our heavenly home. Through the same &c.
commemoration_collect | ref | Commem. of Sts. Gervasius and Protasius, Martyrs. Collect, Secret, and P. Com. from the Mass, Salus, page 313. When the Mass is of Sts. Gervasius and Protasius, it is: Introit, No. 3, p. 316, Loquetur. Collect, Secret and P. Com. from the Mass, Salus, p. 314. Epistle, No. 6, p. 318. Gradual, Gloriosus, p. 310, changing the V. at † to Haec est vera. Gospel, Luke 6, p. 313. Offert., No. 2, p. 322, Laetamini. Comm., No. 6, p. 323, Posuerunt.

[sancti.06_20_st_silverius]
mass_reference | ref | Mass, Statuit, page 298, the following Epistle excepted.
epistle | reading | dr:Jude. 1:17-21

[sancti.06_21_st_aloysius_gonzaga]
introit | chant | THOU hast made him a little less than the Angels: Thou hast crowned him with glory and honour. Ps. Praise the Lord, all ye His Angels: praise Him, all ye His Hosts. | MINUISTI eum paulo minus ab Angelis: gloria et honore coronasti eum. Ps. Laudate Dominum, omnes Angeli ejus: laudate eum, omnes virtutes ejus.
collect | text | O GOD, the Bestower of heavenly Gifts, Who, in that angelic youth Aloysius, didst join a wonderful innocency of life to a no less wonderful spirit of penitence: do Thou, through his merits and prayers, grant, that we who have not followed him in his innocence, may at least imitate his penitence. Through &c.
lesson | ref | Lesson, Blessed is the man &c., page 332.
gradual | chant | O Lord, my hope from my youth, by Thee have I been confirmed from the womb: from my mother's womb Thou art my protector. But Thou hast upheld me by reason of mine innocence, and established me in Thy sight for ever. Allel., all. Blessed is he whom Thou hast chosen and taken up : he shall dwell in Thy courts. Alleluia. | Domine, spes mea a juventute mea, in te confirmatus sum ex utero: de ventre matris meae tu es protector meus. Me autem propter innocentiam suscepisti: et confirmasti me in conspectu tuo in aeternum. Alleluia, alleluia. Beatus quem elegisti et assumpsisti : inhabitabit in atriis tuis. Alleluia.
gospel | reading | dr:Matt. 22:29-40
offertory | chant | Who shall ascend unto the mountain of the Lord, or who shall stand in His holy place? The innocent in hands, and clean of heart. | Quis ascendet in montem Domini, aut quis stabit in loco sancto ejus? Innocens manibus, et mundo corde.
secret | text | GRANT, O Lord, that when sitting down to the heavenly Banquet, we may have on the wedding-garment: that garment which the devout preparation and unceasing tears of blessed Aloysius adorned with priceless gems. Through &c.
communion | chant | The Bread of Heaven did He give them: the Bread of Angels did man eat. | Panem Coeli dedit eis: panem Angelorum manducavit homo.
postcommunion | text | DO Thou, O Lord, grant that we who have been fed with the Bread of Angels, may also in our manner of life live like the Angels: and, following the example of him whom we this day honour, ever endure in thanksgiving. Through &c.

[sancti.06_22_st_paulinus]
introit | ref | Introit, Sacerdotes, p. 325. (The Gradual, Offertory, and Communion, are from the Mass Statuit, p. 323.) |  | (In England, St. Alban; see Appendix for England.)
collect | text | O GOD, Who unto them that relinquish, for Thy sake, all things in this world, hast promised a hundredfold in the next and life everlasting: do Thou graciously grant, that, steadfastly following in the footsteps of the holy Pontiff Paulinus, we may have the strength to despise earthly things and to desire those only of heaven. O Thou that livest &c. |  | For the Epistle, 2 Cor. 8, and the remaining portions of the Mass, see p. 552B.

[sancti.06_23_vigil_of_st_john_the_baptist]
introit | chant | FEAR not, Zacharias: thy prayer hath been heard, and Elizabeth thy wife shall bear thee a son, and thou shalt call his name John: and he shall be great before the Lord, and be filled with the Holy Ghost even in his mother's womb: and many shall rejoice in his birth. Ps. In Thy strength, O Lord, shall the king joy : and in Thy salvation he shall rejoice exceedingly.
collect | text | GRANT, we beseech Thee, Almighty God, that Thy household may walk in the way of salvation: and by following the exhortations of blessed John the Precursor, may surely attain unto Him Whom he foretold, even our Lord Jesus Christ Thy Son, Who with Thee &c. |  | Other Collects, as on Vigils, page 5.
lesson | reading | dr:Jer. 1:4-10
gradual | chant | There was a man sent from God, whose name was John. This man came for a witness, to bear witness of the light: to prepare a perfect people unto the Lord.
gospel | reading | dr:Luke. 1:5-17
offertory | chant | With glory and honour hast Thou crowned him, and set him over the works of Thy hands, O Lord.
secret | text | SANCTIFY, O Lord, the Gifts offered unto Thee; and, blessed John the Baptist interceding, cleanse us by means of them from the stains of our sins. Through &c.
communion | chant | Great is his glory in Thy salvation: glory and great beauty shalt Thou lay upon him, O Lord.
postcommunion | text | MAY the excellent prayer of blessed John the Baptist accompany us before Thee, O Lord: and may he beg of Him, Whose coming he foretold, to be appeased towards us: even our Lord Jesus Christ Thy Son, Who &c.

[sancti.06_24_nativity_of_st_john_the_baptist]
introit | chant | FROM my mother's womb hath the Lord called me by my name: and He hath made my mouth like a sharp sword: in the shadow of His hand hath He protected me, and made me as a chosen shaft. Ps. It is good to give praise to the Lord: and to make melody unto Thy Name, O Most High. | DE ventre matris meae vocavit me Dominus nomine meo: et posuit os meum ut gladium acutum: sub tegumento manus suae protexit me, et posuit me quasi sagittam electam. Ps. Bonum est confiteri Domino: et psallere nomini tuo, Altissime.
collect | text | O GOD, Who hast made this, the birthday of blessed John, a day well worthy of our honour: grant unto Thy people the grace of spiritual joys, and direct the minds of all the faithful into the way of everlasting salvation. Through &c.
lesson | reading | dr:Isa. 49:1-3, 5-7
gradual | chant | Before I formed thee in the womb, I knew thee: and before thou camest forth therefrom, I sanctified thee. The Lord put forth His hand, and touched my mouth: and said to me. Alleluia, allel. Thou, Child, shalt be called the Prophet of the Most High; thou shalt go before the Lord to prepare His ways. Alleluia. | Priusquam te formarem in utero, novi te; et antequam exires de ventre, sanctificavi te. Misit Dominus manum suam, et tetigit os meum, et dixit mihi. Alleluia, allel. Tu, puer, Propheta Altissimi vocaberis: praeibis ante Dominum parare vias ejus. Alleluia.
gospel | reading | dr:Luke. 1:57-68
offertory | chant | The just man shall flourish like a palm-tree: as a cedar of Libanus shall he be multiplied. | Justus ut palma florebit: sicut cedrus quae in Libano est, multiplicabitur.
secret | text | WE place our Offerings on Thine Altar, O Lord, that we may with due honour celebrate the Birthday of him who both proclaimed the coming, and also pointed out the presence of the world's Redeemer, our Lord Jesus Christ Thy Son: Who with Thee liveth &c.
communion | chant | Thou, Child, shalt be called the Prophet of the Most High: for thou shalt go before the face of the Lord to prepare His ways. | Tu, puer, Propheta Altissimi vocaberis : praeibis enim ante faciem Domini parare vias ejus.
postcommunion | text | LET Thy Church, O God, rejoice at the Birth of blessed John the Baptist: he through whom she came to the knowledge of the Author of her new birth our Lord Jesus Christ Thy Son : Who with Thee &c. |  | June 25, 26. Commemoration of the Octave of St. John the Baptist's Nativity, p. 456.

[sancti.06_25_st_william]
mass_reference | ref | Mass, Os justi, page 337, the Collect excepted.
collect | text | O GOD, Who to show us how, in our weakness, we should tread the path of salvation, hast in Thy Saints given us both an example and a help: grant that we may so venerate the merits of the blessed Abbot William, as both to receive his help, and to follow in his footsteps. Through &c.

[sancti.06_26_sts_john_and_paul]
introit | ref | Introit, No. 2, page 316, Multae tribulationes.
collect | text | GRANT, we beseech Thee, Almighty God, that we may feel the twofold gladness which on this festival doth come from the glory gained by blessed John and Paul: whom a common faith and a common martyrdom made to be brothers indeed. Through &c.
lesson | ref | Lesson, No. 8, page 319, These are men of mercy, with the Gradual, Ecce quam bonum.
gospel | ref | Gospel, Luke 12, No. 4, p. 321.
offertory | ref | Offert., No. 5, p. 322, Gloriabuntur.
secret | text | RECEIVE graciously, O Lord, the Offerings dedicated unto Thee through the merits of Thy holy Martyrs John and Paul: and grant that they may turn to our perpetual support. Through &c.
communion | ref | Commun., No. 8, page 323, Et si coram.
postcommunion | text | WE have received the heavenly Sacraments, O Lord, in celebration of the festival of Thy holy Martyrs John and Paul: grant, we beseech Thee, that what we perform in this passing life, we may obtain in everlasting happiness. Through &c.

[sancti.06_27_octave_of_st_john_the_baptist]
mass_reference | ref | Of the Octave of St. John the Baptist. Mass as on June 24, p. 456; with the additional Collects for the Season, p. 5.

[sancti.06_28_st_leo_ii]
mass_reference | ref | Mass of St. Leo, Sacerdotes tui, page 325, excepting the Collect, Secret, and P. Com. |  | If the 28th be a Sunday, Mass is of the Sunday, with Commemorations of St. Leo, as below; and of St. John's Octave, p. 456; the Vigil is anticipated on the 27th.
collect | text | O GOD, Who didst render the blessed Pontiff Leo worthy to be numbered among Thy Saints, grant graciously, that we who keep this festival in remembrance of him, may also imitate the examples set us in his life. Through &c. |  | Commem. of Octave, p. 456, and Vigil, p. 460.
gospel | ref | Gospel, Matt. 25, A man going &c., page 324.
secret | text | GRANT, we beseech Thee, O Lord, that by the intercession of blessed Leo, this Offering may benefit us: by the immolation of Which it pleased Thee to wipe out the sins of the whole world. Through &c. |  | Commem. of Octave and Vigil.
postcommunion | text | O GOD, Who unto the soul of Thy servant Leo didst grant the rewards of everlasting blessedness, grant graciously, that we who are pressed down by the weight of our sins, may obtain relief through his prayers with Thee. Through &c. |  | Comm. of Octave and Vigil. ¶ The Gospel of the Vigil is said at the end of Mass.

[sancti.06_28_vigil_of_sts_peter_and_paul]
introit | chant | THE Lord saith unto Peter, When thou wast younger, thou didst gird thyself and walk whither thou wouldest: but when thou shalt be old, thou shalt stretch forth thy hands, and another shall gird thee, and lead thee whither thou wouldest not ; but this He said signifying by what death he should glorify God. Ps. The heavens shew forth the glory of God: and the firmament declareth the work of His hands. |  | Gloria in excelsis is not said.
collect | text | VOUCHSAFE, we beseech Thee, Almighty God, to preserve from all disturbances us whom Thou hast firmly established on the rock of the Apostolic Confession. Through &c. |  | 2nd Collect, Secret, and P. Com. of Octave, page 456; 3rd of B.V.M., No. 3, page 6.
lesson | reading | dr:Acts. 3:1-10
gradual | ref | Gradual, No. 3, page 296, In omnem &c., but only as far as and exclusive of the Alleluias.
gospel | reading | dr:John. 21:15-19
offertory | ref | Offert., No. 1, page 297, Unto me indeed &c.
secret | text | SANCTIFY Thy people's Gift, we beseech Thee, O Lord, by the intercession of Thine Apostles, and cleanse us from the stains of our sins. Through &c.
communion | chant | Simon, son of John, lovest thou me more than these? Lord, Thou knowest all things: Thou knowest, Lord, that I love Thee.
postcommunion | text | DO Thou, O Lord, through the intercession of the Apostles, keep from every adversity, those whom Thou hast fed with this heavenly Food. Through &c.

[sancti.06_29_sts_peter_and_paul]
introit | chant | NOW know I in very deed that the Lord hath sent His Angel: and hath delivered me out of the hand of Herod, and from all the expectation of the people of the Jews. Ps. Lord, Thou hast proved me, and known me: Thou hast known my downsitting and mine uprising. | NUNC scio vere quia misit Dominus Angelum suum: et eripuit me de manu Herodis, et de omni expectatione plebis Judaeorum. Ps. Domine probasti me, et cognovisti me: tu cognovisti sessionem meam, et resurrectionem meam.
collect | text | O GOD, Who hast consecrated this day by the martyrdom of Thine Apostles Peter and Paul: grant unto Thy Church in all things to follow the precepts of those through whom she received the beginnings of her Faith. Through &c.
lesson | reading | dr:Acts. 12:1-11
gradual | chant | Thou shalt make them princes over the whole earth: they shall be mindful of Thy Name, O Lord. Instead of thy fathers, are born unto thee sons: therefore shall the people praise thee. Alleluia, alleluia. Thou art Peter ; and upon this rock I will build my Church. Alleluia. | Constitues eos principes super omnem terram: memores erunt nominis tui, Domine. Pro patribus tuis nati sunt tibi filii: propterea populi confitebuntur tibi. Alleluia, alleluia. Tu es Petrus; et super hanc petram aedificabo Ecclesiam meam. Alleluia.
alleluia | chant | I have prayed for thee, Peter, that thy faith fail not: and thou, when converted, confirm thy brethren. Alleluia. | Rogavi pro te, Petre, ut non deficiat fides tua: et tu aliquando conversus, confirma fratres tuos. Alleluia. | During the Octave the Gradual Constitues is said to the asterisk, and then,
alleluia_02 | chant | Do thou at God's command, O Peter, break our earthly chains: who dost the heavenly realms unclose unto the blest. | Solve jubente Deo terrarum, Petre, catenas: qui facis ut pateant coelestia regna beatis. | On Aug. 1st, St. Peter's Chains, the Gradual Constitues is said to the asterisk, and then,
gospel | reading | dr:Matt. 16:13-19
offertory | chant | Thou shalt make them princes over the whole earth : they shall be mindful of Thy Name, O Lord, throughout all generations. | Constitues eos principes super omnem terram: memores erunt nominis tui, Domine, in omni progenie et generatione.
secret | text | MAY the Apostles’ prayer, O Lord, accompany the Offerings about to be dedicated unto Thy Name; and do Thou grant that we may thereby be purified and defended. Through &c.
communion | chant | Thou art Peter: and upon this rock I will build my Church. | Tu es Petrus: et super hanc petram aedificabo Ecclesiam meam.
postcommunion | text | DO Thou, O Lord, through the Apostles’ intercession, keep from all adversity, those whom Thou hast fed with this heavenly Food. Through &c.

[sancti.06_30_commem_of_st_paul]
introit | ref | Introit, Scio cui, as on January 25th, page 396.
collect | text | O GOD, Who by the preaching of the blessed Apostle Paul didst teach a multitude of the Gentiles: grant, we beseech Thee, that we, who honour his heavenly birthday, may feel his patronage of us with Thee. Through &c. |  | Commem. of St. Peter, O God, Who in delivering, page 390 ; and of St. John the Baptist, page 456.
epistle | reading | dr:Gal. 1:11-20
gradual | chant | He that wrought in Peter to the apostleship, wrought in me also among the Gentiles, and they have known the grace of God which is given to me. The grace of God in me hath not been void : but His grace remaineth always in me. Allel., allel. Holy Apostle Paul, preacher of truth, and teacher of the Gentiles, intercede for us. Alleluia. | Qui operatus est Petro in apostolatum, operatus est et mihi inter Gentes, et cognoverunt gratiam Dei, quae data est mihi. Gratia Dei in me vacua non fuit: sed gratia ejus semper in me manet. Alleluia, alleluia. Sancte Paule Apostole, praedicator veritatis et doctor Gentium, intercede pro nobis. Alleluia.
gospel | ref | Gospel, Matt. 10, as on St. Barnabas's day, June 11, page 449.
offertory | chant | Unto me, indeed, are Thy friends exceedingly honourable, O God: their principality is exceedingly strengthened. | Mihi autem nimis honorati sunt amici tui, Deus: nimis confortatus est principatus eorum.
secret | text | SANCTIFY, O Lord, through the prayers of Thine Apostle Paul, the Gifts of Thy people: that the things which, through Thine ordaining, are already pleasing unto Thee, may become more pleasing by his intercession. Through &c. |  | Commem. of St. Peter, May the prayer, page 391; and of St. John the Baptist, We place, page 458.
preface | ref | Preface, No. 11, page 18.
communion | chant | Amen I say unto you, that ye who have left all and have followed me, shall receive an hundredfold, and possess everlasting life. | Amen dico vobis, quod vos qui reliquistis omnia et secuti estis me, centuplum accipietis, et vitam aeternam possidebitis.
postcommunion | text | WE who have partaken of Thy Sacraments, O Lord, beg that through the intercession of blessed Paul Thine Apostle, the celebration we have made in his honour, may benefit us as a remedy. Through &c. |  | Commem. of St. Peter, p. 392, and of St. John the Baptist, p. 458.
"""

_MANUAL = _parse_manual(MANUAL_MASSES_TEXT)

_SECTIONS = _parse(ERRATA_TEXT)
