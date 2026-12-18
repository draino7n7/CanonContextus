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
        "vercelli", "myra", "milan", "dorchester", "eirinus", "advent", "ghost",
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
TV. 2, p. xv; VIII. p. iviL => IV., 2, p. xv; VIII., p. xvii.
FT1HE Lord => THE Lord
saw 1 two => saw two
Pt. The => Ps. The
T1TE beseech => WE beseech
blessed VV Apostle => blessed Apostle
otu offences => our offences
(In Advent, Commemoration Ihtrtof.) => (In Advent, Commemoration thereof.)
OMMIH. o/8t.[…Viffilt. => ¶Commemoration of St. Saturninus. O GOD, Who grantest us to be gladdened by the heavenly birthday of blessed Saturninus Thy Martyr, vouchsafe that we may be helped by his merits.¶See page 5, as to additional Prayers on Vigils.
Lttxm, The blessing of the Lord &c., page 29S. => Lesson, The blessing of the Lord &c., page 295.
Nimia honorati dec., without a Srtf verve. => Nimis honorati &c., without a special verse.
Gloria at honor* &c., page -294. => Gloria et honore &c., page 294.
Stcr't rK offer, O Lord,…tk. => ¶Secret. WE offer, O Lord, a Gift to be made holy unto Thee: and thereby keeping the festival of the blessed Apostle Andrew, we likewise implore that our minds may be purified. Through &c.¶For Commemoration of St. Saturninus, &c.
Secret, Sanctify, page SOS, omiUiny U* word* and PoutifT. => Secret, Sanctify, page 303, omitting the words and Pontiff.
Conn*. Saith Andrew…Jeeua. => Comm. Saith Andrew to Simon his brother, We have found the Messias, who is called Christ: and he brought him to Jesus.
P. Cam, II A VINO…acceptable unto Thee. => P. Com. HAVING received Thy Sacrament, we suppliantly beseech Thee, O Lord, that, by the intercession of Andrew Thine Apostle, what we do in remembrance of his revered martyrdom, may profit us as a remedy. Through &c.¶Commemoration of St. Saturninus. MAY the reception of Thy Sacrament sanctify us, we beseech Thee, O Lord: and by the intercession of Thy Saints, render us acceptable unto Thee.
Wktrt JfoM…v*U => Where Mass is of St. Saturninus, as Laetabitur, page 301.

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
How. then. shall => How then shall
call oa Him => call on Him
believed I Or how => believed? Or how
good thine** I But => good things! But
YPB, verily => Yea, verily
gttw two => saw two
we belie vo onto…jastioe, => we believe unto justice,
bsw fieveth => believeth
P. Com, TTTE have received => P. Com. WE have received
Hob. 30.— §t. Jtnfcrfto the JtpoatU. =>
& Not* VII. Cl. 4, p. xvt. => See Note VII., Cl. 4, p. xvi.
/ireft, lllhl autwn, page 194. ' => Introit, Mihi autem, page 295.
1TE suj.pluintly entreat…for as. Through &c. => Collect. WE suppliantly entreat Thy Majesty, O Lord, that, even as the blessed Apostle Andrew was unto Thy Church a Preacher and Ruler, so now with Thee he may be a perpetual intercessor for us. Through &c.
M Adrtnt, Cvm-moritiim tWrto/. => (In Advent, Commemoration thereof.)
Au, DUETHREN. => Epistle, Rom. 10. BRETHREN,
Constitues &c., pag 295, trilh special 3rd. => Constitues &c., page 295, with special 3rd verse.
Offert., Xo. 1, page 237, Mihi autem fee. => Offert., No. 1, page 297, Mihi autem &c.
Secret. "MAY the holy prayer…Preface, No. 11, page 18. => Secret. MAY the holy prayer of the blessed Apostle Andrew, we beseech Thee, O Lord, render our Sacrifice pleasing unto Thee: that as it is solemnly offered in honour of him, it may be made acceptable by his merits. Through &c.¶Commemoration of Advent.¶Preface, No. 11, page 18.
and. we beseech Thee, that as onto Thy Saints…(Oottun. of Advent.} => ¶we beseech Thee, that as unto Thy Saints Thou makest them a source of glory, so unto us Thou wouldest make them a source of pardon. Through &c. (Commemoration of Advent.)

# ---- Dec 2, St. Bibiana ----
[sancti.12_02_st_bibiana]
Dec. 2. — ST. BIBIANA…Ov. => Mass, Me exspectaverunt, page 341, all but the Collect.
°°atel…rewards => Collect. O GOD, lover of good things, Who in Thy servant Bibiana didst, to the flower of virginity, join the palm of martyrdom: do Thou by her intercession join our minds unto Thee by charity, that through the removal of dangers we may obtain the everlasting rewards.

# ---- Dec 3, St. Francis Xavier ----
[sancti.12_03_st_francis_xavier]
Jenan said to Ilia disciples => Jesus said to His disciples
they Shalt Hpt-ak with => they shall speak with
they tuttl! lay => they shall lay
GOD, Who by the preaching…Comm. of Advou. => Collect. O GOD, Who by the preaching and miracles of blessed Francis wert pleased to add unto Thy Church the nations of the Indies: mercifully grant, that we who venerate his glorious merits, may also follow the example of his virtues. Through &c. Commemoration of Advent.
Rpiittt, Brethren, with the heart 4ec.t pngo 379. => Epistle, Brethren, with the heart &c., page 379.
i, JtuttM at p*lnn Ac, pnye SSI => Gradual, Justus ut palma &c., page 331.
Jfsrt 1*. =>
Offert., Vanti* mea *c., p&g* 3SS. => Offert., Veritas mea &c., page 333.
tttr*. GRANT us…Throah &c. => Secret. GRANT us, we beseech Thee, Almighty God, that the Offering of our humility may both be pleasing unto Thee in honour of Thy Saints, and also purify us both in body and in mind. Through &c.
f- * WE beset-ch Thm…a!veriuty. => P. Com. WE beseech Thee, Almighty God, that we, who have received a heavenly food, may, blessed Francis Thy Confessor interceding, thereby be protected from all adversity.

# ---- Dec 4, St. Peter Chrysologus ----
[sancti.12_04_st_peter_chrysologus]
Man. In medio Sce. page 327, modified *tfollot: => Mass, In medio &c., page 327, modified as follows:
Collect. f GOD => Collect. O GOD
Pein J Chrysologus => Peter Chrysologus
Commemoration of Advent. Alto of 8t Barbara, Virgin antf Martyr, from the Matt, Loquebar, page 889. => ¶Commemoration of Advent. Also of St. Barbara, Virgin and Martyr, from the Mass, Loquebar, page 339.
Spittle, No. 3, page 828. — Gradual,…page 831. => Epistle, No. 3, page 328.¶Gradual, Ecce sacerdos &c., page 329, No. 1, with special verse.¶Offert., Justus, and Comm., Domine quinque, page 331.
In ckurehetifhere…p. 58*. => In churches where the Mass is of St. Barbara, it is Loquebar, p. 339.

# ---- Dec 5, Feria with Commemoration of St. Sabbas ----
[sancti.12_05_commem_st_sabbas]
OF THE WEEK-DAY…Sabbau,** above. => Of the week-day, with Commemoration of St. Sabbas, Abbot, from the Mass, Os justi, p. 337; 3rd Prayer, No. 1, p. 5. In England, St. Eirinus, Bp. of Dorchester, Oxfordshire.¶Mass, Statuit, p. 323, with Commemoration of Advent, and of St. Sabbas, as above.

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
AT the Sacrifice which we hnve received…tkc. => P. Com. MAY the Sacrifice which we have received on the festival of Thy holy Pontiff Nicholas, preserve us with an everlasting protection. Through &c.

# ---- Dec 7, St. Ambrose ----
[sancti.12_07_st_ambrose]
of the Immacvtate Conception of B. V. Mary. =>
Matt, crept Secret w/i P. Com., In medlo, paire 827 i => Mass, except Secret and P. Com., In medio, page 327,
Ko. Z.-Grui*of, No. t.—Offert., VenUn mea). => No. 2; Gradual, No. 1; and Offertory, Veritas mea.
of Advent alto of Uu VtV*l, ut ntzt pay* => Commemoration of Advent, also of the Vigil of the Immaculate Conception of B. V. Mary, as on the next page.
i ALMIGHTY and everlasting God. do Thou, through A the inU'rcntion of bleHgnd Ambrose Thy Con fessor and Pontiff, r-nslr the Gifts offered unto Thy Majesty profitable unto our eternal gnlvation. => Secret. ALMIGHTY and everlasting God, do Thou, through the intercession of blessed Ambrose Thy Confessor and Pontiff, render the Gifts offered unto Thy Majesty profitable unto our eternal salvation.
Uomm. Hemel jurerl, paa 500. => Comm., Semel juravi, page 300.
P. Com. / GRANT, we beseech The, Almighty God. that we, V J who have r=csived the 8ncrament of our salva tion, may everywhere be helped by the prayers of blessed Ainbroee Thy Confeimor and Pontiff, in honour of whom w havf made thew OfferingB onto Thy Majnnty. Through &c. l. *** V*nt. Matt 1 Tb Book At. psre " => P. Com. GRANT, we beseech Thee, Almighty God, that we, who have received the Sacrament of our salvation, may everywhere be helped by the prayers of blessed Ambrose Thy Confessor and Pontiff, in honour of whom we have made these Offerings unto Thy Majesty. Through &c.¶For the Vigil, Gospel, Matt. 1, The Book &c.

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
In Vot9Jtmii…only, tkfm, => In Votive Masses the Gradual and Alleluia are as follows:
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
[sancti.12_08_immaculate_conception.gradual_02#la]
ALL => Fundamenta ejus in montibus sanctis: diligit Dominus portas Sion super omnia tabernacula Jacob. Gloriosa dicta sunt de te, civitas Dei. Homo natus est in ea, et ipse fundavit eam Altissimus. Alleluia, alleluia. Tu gloria Jerusalem, tu laetitia Israel, tu honorificentia populi nostri. Alleluia. Tota pulchra es, Maria, et macula originalis non est in te. Alleluia.
[sancti.12_08_immaculate_conception.gradual_02]
ALL => Her foundations are in the holy mountains: the Lord loveth the gates of Sion above all the tabernacles of Jacob. Glorious things are said of thee, O City of God. A man is born in her, and the Most High Himself hath founded her. Alleluia, alleluia. Thou art the glory of Jerusalem, thou the joy of Israel, thou the honour of our people. Alleluia. All fair art thou, O Mary: and the first stain is not in thee. Alleluia.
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
Ootpel, Matt. 24, page 327.— Offert., luveni David, page 886. => Gospel, Matt. 24, page 327.¶Offert., Inveni David, page 326.
Secret, May the offering i-c. page S45. => Secret, May the offering &c., page 325.
Communio. Domine qulnque te, page 381. => Comm., Domine quinque &c., page 331.
f. Cm*. GRANT unto…Through dw. => P. Com. GRANT unto Thy faithful people, we beseech Thee, O Lord, ever to rejoice in the veneration of Thy Saints, and to be protected by their continual supplications. Through &c.
[sancti.12_12_octave_immaculate_conception_day5]
Dae. It.— Or TB OPT A TE. - Jf M Ute. t. => Of the Octave. Mass as on the Feast.
[sancti.12_13_st_lucy]
Dec. 13.— ST. LUCY, VIRGIN AND MARTYR. =>
JfoM, iMlexmti…amd Atk**t. => Mass, Dilexisti (in Collect, add 'Martyr'), page 344; Commem. of the Octave and of Advent.
6r*awai, Dflexiatl…Ml. => Gradual, Dilexisti, page 339.¶Gospel, Matt. 13, page 345.¶Offert., Offerentur, and Comm., Principes, page 341.
[sancti.12_14_octave_immaculate_conception_day7]
Dec. 14.…with a => Of the Octave. Mass of the day, the Mass of the Ember-day, with a
of tkt'Octait…zvli => Commemoration of the Octave and 3rd Prayer of the Holy Ghost. See 'Notes and Directions,' page xvii.
[sancti.12_15_octave_day_immaculate_conception]
Dec. 15.…wst*t. => Octave of the Immaculate Conception of the B. V. M. Mass as on the Feast, page 384, with Commemoration of Advent.
Wkm tm**r-…XTU => When this is Ember-Wednesday, see paragraph 8, 'Notes and Directions,' page xvii.
[sancti.12_16_st_eusebius]
Dec.!.…Advtnt => Mass, Sacerdotes, page 301, with Commemoration of Advent.
[sancti.12_18_expectation_bvm]
THE EXPKCTATION OF TUB B. V. MARY. =>
Dc. 18.— IFAfl-t ipecially autkorittd. => Where specially authorised.
Mint, ItoraUs…Advtnt. => Mass, Rorate, page 286; with the alterations in the Introit and Gradual there noted. Commemoration of Advent.
[sancti.12_20_vigil_of_st_thomas]
Uau, Kgo autsm…xvii. => Mass, Ego autem, page 293, with Commemoration of Advent. If, however, the Vigil falls on an Ember-day, the Vigil is only commemorated. See Note V., Cl. 4, p. xiii; VI., 2, 8, p. xv; VIII., p. xvii.

# ---- Dec 21, St. Thomas ----
[sancti.12_21_st_thomas]
in th Lord => in the Lord
glee. 2i.— §t. Qhom** the =>
-:'. //., 4, 1- XVI. => See Note II., 4, p. xvi.
Auroii, rodt- 4. /TMI tkt Utu, Mibl autem, pase tM. => Introit, Mihi autem, page 295.
Cisfi GRANT n,…MML of AJ => Collect. GRANT us, we beseech Thee, O Lord, to glory in the solemnity of Thy blessed Apostle Thomas, that we may ever both be helped by his patronage, and imitate his faith with due devotion. Through &c. Commemoration of Advent.
IkRETUIiBN: Te are DOW no more gneU and * 1 tranxeni, bat => Epistle, Eph. 2. BRETHREN: Ye are now no more guests and strangers, but
fellow ritizeim with the tiaiuU %jU ueuiovn of the houvehold of God. being Imilt upon ti. => fellow citizens with the saints, and members of the household of God, being built upon the
Gradual, Nixni* honoratt…page 297. => Gradual, Nimis honorati, No. 2, p. 296, with special 3rd verse.¶Gospel, John 20. At that time, Thomas, one of the Twelve, who is called Didymus, &c., as in the Gospel at page 188.¶Offert., In omnem, No. 2, page 297.
fere*. WE render…page 18. => Secret. WE render unto Thee, O Lord, the duty of our service, suppliantly beseeching, that Thou wouldest protect Thy Gifts in us by the prayers of the blessed Apostle Thomas: on the feast of whose honoured martyrdom we offer unto Thee this Sacrifice of praise. Through &c.¶Commemoration of Advent.¶Preface, No. 11, page 18.
P. Com. TE with us => P. Com. BE with us
Thomas 13 the Apostle => Thomas the Apostle
Com.mem. of Advent. => Commemoration of Advent.
Dec. 24 to 31.— Seepage 4e7. => Dec. 24 to 31. See pages 46 to 67.
JH. 1 to 10.— -Seepage* 8 to 7± => Jan. 1 to 10. See pages 68 to 74.
[sancti.12_21_st_thomas.communion#la]
ALL => Mitte manum tuam et cognosce loca clavorum, et noli esse incredulus sed fidelis. Alleluia.
[sancti.12_21_st_thomas.communion]
ALL => Put in thy hand, and know the place of the nails, and be not faithless but believing. Alleluia.

[sancti.11_30_st_andrew]
we belie vo onto…jastioe, => we believe unto justice,
bsw fieveth => believeth
P. Com, TTTE have received => P. Com. WE have received
Vf rejoicing in the => ¶rejoicing in the
[sancti.11_30_st_andrew.communion#la]
ALL => Venite post me, faciam vos fieri piscatores hominum; et illi continuo, relictis retibus, secuti sunt Dominum.
[sancti.11_30_st_andrew.communion]
ALL => Come ye after me, I will make you fishers of men: and they straightway leaving their nets, followed the Lord.
[sancti.12_03_st_francis_xavier.introit#la]
ALL => Loquebar de testimoniis tuis in conspectu regum, et non confundebar: et meditabar in mandatis tuis, quae dilexi nimis. Ps. Laudate Dominum, omnes gentes: laudate eum omnes populi: quoniam confirmata est super nos misericordia ejus, et veritas Domini manet in aeternum.
[sancti.12_03_st_francis_xavier.introit]
ALL => I spoke of Thy testimonies in the sight of kings, and was not put to shame: and I meditated on Thy commandments, which I loved exceedingly. Ps. Praise the Lord, all ye nations: praise Him, all ye people: because His mercy is confirmed upon us, and the truth of the Lord endureth for ever.
[sancti.12_06_st_nicholas.gradual#la]
ALL => Inveni David servum meum, oleo sancto unxi eum: manus enim mea auxiliabitur ei, et brachium meum confortabit eum. Nihil proficiet inimicus in eo, et filius iniquitatis non nocebit ei. Alleluia, alleluia. Justus ut palma florebit: sicut cedrus Libani multiplicabitur. Alleluia.
[sancti.12_06_st_nicholas.gradual]
ALL => I have found David my servant, with my holy oil have I anointed him: for my hand shall help him, and mine arm shall strengthen him. The enemy shall not prevail against him, nor the son of iniquity hurt him. Alleluia, alleluia. The Just man shall flourish like a palm-tree: as a cedar of Libanus shall he be multiplied. Alleluia.

# ---- Global fixes ----
[*]
onto => unto
"""

_SECTIONS = _parse(ERRATA_TEXT)
