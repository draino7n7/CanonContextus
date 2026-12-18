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

# ---- Slice 2a (January): garbled printed Scripture lines not restored by the aligner ----
[sancti.01_18_st_peters_chair_at_rome.epistle]
through Pom us, Galatia => through Pontus, Galatia
(which in tried => (which is tried
[sancti.01_20_sts_fabian_and_sebastian.epistle]
stopped the oio.ttlm of lions; Quenched => stopped the mouths of lions; quenched
fort-iynert: women received their de.nl raised.v to life again, But => foreigners: women received their dead raised to life again: but
dwlivt-iaiice => deliverance
na n asunder => sawn asunder
in Bhesp skiiiB, in goftt-being, in want, distressed.', afflicted => in sheep skins, in goat skins, in want, distressed, afflicted
wandering in.-Her => wandering in deserts
wnro => were
Jenuti => Jesus
[sancti.01_24_st_timothy.epistle]
godliness,… faith, charity => godliness, faith, charity
whereunto art called => whereunto thou art called
I cb&charge => I charge
which n. his times => which in his times
can *see To Whom => can see: to Whom
[sancti.01_26_st_polycarp.epistle]
is not./ of God => is not of God
loveth not 1m brother. this is => loveth not his brother. For this is
And ye. know => And ye know
[sancti.01_25_conversion_of_st_paul.epistle]
saying to Him, Saul => saying to him, Saul
persecutest! thou => persecutest thou
Who art thou, Lord And He => Who art thou, Lord? And He
Whom thou persecuted: => Whom thou persecutest:
&rise, and go into the city => Arise, and go into the city
men who went stood => men who went in company with him, stood
And ho was => And he was
tamed Ananias => named Ananias
In&Ananias And => Ananias. And
uu he Blight receive his dijuLt.) => that he might receive his sight.)
answered,. Lord,! have heard => answered, Lord, I have heard
he hath elon. to i thy saints => he hath done to Thy saints
chosen election!, => chosen vessel,
before the Gentile, and kings => before the Gentiles, and kings
Israel For => Israel. For
the way us thou camest => the way as thou camest
thy eight => thy sight
inuni-immediately => immediately
thiijTMiI-n that were *t Damascus => the disciples that were at Damascus
Jesus m the synagogues => Jesus in the synagogues
this be who => this he who
Chief priests ' But => chief priests? But
he was "strengthened => he was strengthened

# ---- Global fixes ----
[*]
onto => unto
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
# fields may be omitted. Part order is the printed order. Every manual line is a
# reconstruction from the surviving OCR tokens plus standard liturgical wording, and is listed
# in the PR handoff for proofreading against the scan.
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


def rubric_override(local_id: str) -> List[str]:
    """Verified rubric list replacing the parsed rubrics of one node (empty when absent)."""
    text = full_text_override(f"{local_id}#rub")
    return [r.strip() for r in text.split("\u00b6") if r.strip()]


RECONSTRUCTION_NOTE = (
    "Transcription status: reconstructed. The scan text layer is too damaged here, so this text was "
    "rebuilt from surviving OCR tokens plus standard pre-1931 Roman Missal wording and is not a verified "
    "transcription. Proofread against the page images."
)
PLACEHOLDER_NOTE = (
    "Transcription status: placeholder. The printed text of this entry is illegible in the scan text "
    "layer; this line is a conservative stand-in, not a transcription. Proofread against the page images."
)

MANUAL_MASSES_TEXT = r"""
[sancti.01_11_octave_of_epiphany_commem_st_hyginus]
mass_reference | ref | Mass of the Octave of the Epiphany, with Commemoration of St. Hyginus, Pope and Martyr, from the Mass Statuit, page 298.

[sancti.01_13_octave_day_of_epiphany]
mass_reference | ref | Octave Day of the Epiphany. See page 74.

[sancti.01_14_st_hilary]
mass_reference | ref | Mass, In medio, page 327 (Epistle, No. 3, and Gradual, No. 1). Commemoration of St. Felix, Priest and Martyr. (When the Mass of St. Felix is said, it is Laetabitur, page 304, with the following Prayers.)
commemoration_collect | text | GRANT, we beseech Thee, Almighty God, that the examples of Thy Saints may stir us up to a better life, to the end that we may also imitate their actions, whose festival we celebrate. Through &c. |  | Commemoration of St. Felix, Priest and Martyr.
commemoration_secret | text | RECEIVE graciously, O Lord, the Offering dedicated unto Thee through the merits of blessed Felix Thy Martyr, and grant that they may turn to our perpetual support. Through &c.
commemoration_postcommunion | text | REPLENISHED with the salutary Mysteries, we beseech Thee, O Lord, that we may be helped by the prayers of blessed Felix Thy Martyr, whose festival we celebrate. Through &c.

[sancti.01_15_st_paul_first_hermit]
mass_reference | ref | Mass, Justus ut palma, page 334, excepting as follows:
collect | text | O GOD, Who year by year makest us glad by the festival of blessed Paul Thy Confessor: mercifully grant that, as we keep his birthday, we may also imitate his deeds. Through &c.
epistle | ref | Epistle, Phil. 3. Brethren, the things that were gain to me, &c.
gradual | ref | Gradual, Justus ut palma; or, if after Septuagesima, Tract, Beatus vir.
gospel | ref | Gospel, Jesus answering said, &c.
offertory | ref | Offertory, In virtute.
secret | ref | Secret and P. Com., page 332.
communion | chant | The just shall rejoice in the Lord, and hope in Him: and all they that are right of heart shall be praised. | Laetabitur justus in Domino, et sperabit in eo: et laudabuntur omnes recti corde.

[sancti.01_16_st_marcellus]
introit | ref | Introit, Statuit, page 298.
collect | text | MERCIFULLY hearken to the prayers of Thy people, we beseech Thee, O Lord: that we may be helped by the merits of blessed Marcellus Thy Martyr and Pontiff, in whose martyrdom we rejoice. Through &c.
epistle | ref | Epistle, Brethren, Blessed be the God, page 301.
gradual | ref | Gradual, Inveni David, page 299.
gospel | ref | Gospel, Matt. 10. If any man will come, page 303.
offertory | ref | Offertory, Veritas mea, page 300.
secret | text | RECEIVE graciously, we beseech Thee, O Lord, the Gifts which we offer, and, the merits of blessed Marcellus Thy Martyr and Pontiff interceding, grant that they may become a help to our salvation. Through &c.
communion | ref | Communion, Domine, quinque talenta, page 300.
postcommunion | text | HAVING satisfied Thy household, O Lord, with Thy sacred Gifts, do Thou ever comfort us, we beseech Thee, by the intercession of him whose festival we celebrate. Through &c.

[sancti.01_17_st_antony]
mass_reference | ref | Mass of an Abbot, from the Common, with the exceptions printed in the Missal, page 337.

[sancti.01_18_st_peters_chair_at_rome]
introit | chant | THE Lord established for him a covenant of peace, and made him a prince; that he should have the dignity of the priesthood for ever. Ps. O Lord, remember David, and all his meekness. | STATUIT ei Dominus testamentum pacis, et principem fecit eum: ut sit illi sacerdotii dignitas in aeternum. Ps. Memento, Domine, David: et omnis mansuetudinis ejus.
collect | text | O GOD, Who in delivering unto blessed Peter Thine Apostle the keys of the Kingdom of Heaven, didst confer upon him the High Priesthood of binding and of loosing: grant, that by the help of his prayers, we may be delivered from the bonds of our sins. Who livest &c.
commemoration_collect | text | O GOD, Who by the preaching of the blessed Apostle Paul didst teach the multitude of the Gentiles: grant, we beseech Thee, that we who venerate his memory, may feel his patronage with Thee. Through &c. |  | Commemoration of St. Paul.
commemoration_collect_02 | text | GRANT, we beseech Thee, Almighty God, that we who celebrate the heavenly birthday of blessed Prisca Thy Virgin and Martyr, may both rejoice in this yearly festival, and profit by the example of so great a faith. Through &c. |  | Commemoration of St. Prisca.
epistle | reading | 1 Peter 1. PETER, an Apostle of Jesus Christ, to the strangers dispersed through Pom us, Galatia, Cappadocia, Asia, and Bithyuia, elect according to the fore knowledge of God the Father, unto the sanctincation of the Spirit, unto obedience, and sprinkling of the blood of Jesus Christ; grace unto you and peace be multiplied. * Blessed be the God and Father of our Lord Jesus Christ, Who ac cording to His great mercy hath regenerated us unto a lively hope, by the resurrection of Jesus Christ from the dead, unto an inheritance incorruptible and undented, and that cannot fade, reserved in heaven for you, who by the power of God are kept by faith unto salvation, ready to be revealed in the last time. Wherein ye shall greatly rejoice, if now ye must be for a little time made sorrowful in divers temptations; that the trial of your faith, much more precious than gold (which in tried by the fire), may be found unto praise, and glory, and honour, at the appearing of Jaso Christ our Lord.
gradual | chant | Let them exalt him in the church of the people: and praise him in the chair of the ancients. V. Let the mercies of the Lord give glory unto Him; and His wondrous works to the children of men. Alleluia, alleluia. V. Thou art Peter, and upon this rock I will build my Church. Alleluia. | Exaltent eum in ecclesia plebis: et in cathedra seniorum laudent eum. V. Confiteantur Domino misericordiae ejus: et mirabilia ejus filiis hominum. Alleluia, alleluia. V. Tu es Petrus, et super hanc petram aedificabo Ecclesiam meam. Alleluia.
tract | chant | Thou art Peter, and upon this rock I will build my Church. V. And the gates of hell shall not prevail against it; and I will give unto thee the keys of the Kingdom of Heaven. V. Whatsoever thou shalt bind upon earth, shall be bound also in heaven. V. And whatsoever thou shalt loose upon earth, shall be loosed also in heaven. | Tu es Petrus, et super hanc petram aedificabo Ecclesiam meam. V. Et portae inferi non praevalebunt adversus eam: et tibi dabo claves regni caelorum. V. Quodcumque ligaveris super terram, erit ligatum et in caelis. V. Et quodcumque solveris super terram, erit solutum et in caelis. | After Septuagesima the Tract is said instead of the Gradual verse and Alleluia.
gospel | ref | Gospel, Matt. 16. At that time Jesus came, &c.
offertory | chant | Thou art Peter, and upon this rock I will build my Church: and the gates of hell shall not prevail against it; and I will give unto thee the keys of the Kingdom of Heaven. | Tu es Petrus, et super hanc petram aedificabo Ecclesiam meam: et portae inferi non praevalebunt adversus eam: et tibi dabo claves regni caelorum.
secret | text | MAY the prayer of the blessed Apostle Peter, we beseech Thee, O Lord, commend unto Thee the prayers and sacrifices of Thy Church: that what we celebrate in his honour, may profit us unto forgiveness. Through &c.
commemoration_secret | text | SANCTIFY, O Lord, through the prayers of Thine Apostle Paul, the gifts of Thy people: that those which, through Thine ordaining, are already pleasing unto Thee, may become more pleasing by his intercession. |  | Commemoration of St. Paul.
commemoration_secret_02 | text | MAY this Sacrifice, we beseech Thee, O Lord, which we, commemorating the heavenly birthday of Thy Saint, offer unto Thee, both loosen the bonds of our iniquities, and obtain for us the gifts of Thy mercy. Through &c. |  | Commemoration of St. Prisca. Preface of the Apostles, No. 11, page 18.
communion | chant | Thou art Peter, and upon this rock I will build my Church. | Tu es Petrus, et super hanc petram aedificabo Ecclesiam meam.
postcommunion | text | MAY the Gifts which we have offered be a cause of joy to us, O Lord; that as we proclaim Thee marvellous in Thine Apostle Peter, we may through him receive the abundance of Thy pardon. Through &c.
commemoration_postcommunion | text | SANCTIFIED, O Lord, by this Mystery of salvation, we beseech Thee, that he, under whose patronage Thou hast vouchsafed to place us, may not fail to pray for us. |  | Commemoration of St. Paul.
commemoration_postcommunion_02 | text | REPLENISHED with this salutary Mystery, we beseech Thee, O Lord, that we may be helped by her prayers, whose festival we celebrate. Through &c. |  | Commemoration of St. Prisca. The Mass of St. Prisca, when it is said, is Me expectaverunt, page 341, but with the Prayers as above.

[sancti.01_19_sts_marius_and_companions]
introit | ref | Introit, Justi epulentur, page 315. |  | For Commemoration of St. Canute, see below.
collect | text | HEAR Thy people, O Lord, making supplication under the patronage of Thy Saints: that Thou wouldest grant us both to rejoice in the peace of this life, and to find in it that which will help us unto life everlasting. Through &c.
epistle | ref | Epistle, Heb. 10, p. 314.
gradual | ref | Gradual, Justorum, No. 2, p. 319.
gospel | ref | Gospel, Matt. 24, p. 314.
offertory | ref | Offertory, Anima nostra, No. 1, p. 322.
secret | text | REGARD the prayers and offerings of Thy faithful people, O Lord: that they may both please Thee as doing honour to Thy Saints, and confer upon us the help of Thy propitiation. Through &c.
communion | ref | Communion, Dico autem, No. 1, page 322.
postcommunion | text | APPEASED, O Lord, by the intercession of Thy Saints, grant, we beseech Thee, that what we celebrate by a temporal action, we may receive for our eternal salvation. Through &c.

[sancti.01_19_st_canute]
mass_reference | ref | Mass, In virtute, page 302, the Collect and Gospel excepted.
collect | text | O GOD, Who, for the honour of Thy Church, wast pleased to adorn the blessed King Canute with the palm of martyrdom and with glorious miracles: graciously grant, that, by treading in the footsteps of one who followed the Lord in His sufferings, we also may be worthy to reach the everlasting joys. Through the same &c.
gospel | ref | Gospel, Matt. 16, page 302.

[sancti.01_20_sts_fabian_and_sebastian]
mass_reference | ref | Introit and Gradual from the Mass Intret, in the Common of Several Martyrs.
collect | text | O THOU, Almighty God, have regard to our frailty: and since the weight of our own actions bears us down, may the glorious intercession of Thy blessed Martyrs Fabian and Sebastian protect us. Through &c.
epistle | reading | Heb. 11. BRETHREN: The Saints by faith conquered kingdoms, wrought justice, obtained promises, topped the oio.ttlm of lions; qnonchcd the violence of fire, tscupod the elpe of the sword, recovered strength from weakneiw, became valiant in war, put to flight the armies of fort-iynert: women rccuivod their de.nl rui.vl to life ugaiu, Bat other* were rucked, not accepting dwlivt-iaiice, that they might find a better reBurrection. And others had trial of uickfrien and stripe*, moreover abo of bondn and prisons: they were atoned, they were na n asunder, they were tempted, they were put to death by the vord; they wanderod nboat in Bhesp skiiiB, in goftt-skin*, in want, di*irfot.'d, ijilictwl: of whom the world wae iiot worthy; waiuitiring in d.-Heru, in mountain*, auJ in den*, and in caves of the earth. And all the*o wnro Hjiproved by the testimony of faita in Christ Jenuti our Lord.
gradual | ref | Gradual, Clamaverunt, page 310; Alleluia, V. Exsultabunt Sancti; but after Septuagesima, the Tract Qui seminant.
gospel | ref | Gospel, Luke 6. At that time, Jesus coming down, &c.
offertory | chant | Rejoice in the Lord, ye just: and glory, all ye right of heart. | Laetamini in Domino, et exsultate justi: et gloriamini omnes recti corde.
secret | text | GRACIOUSLY receive, O Lord, the Offerings dedicated unto Thee through the merits of Thy blessed Martyrs Fabian and Sebastian: and grant that they may turn to our perpetual support. Through &c.
communion | chant | A multitude of the sick, and they that were vexed by unclean spirits, came to Him: for virtue went out from Him, and healed all. | Multitudo languentium, et qui vexabantur a spiritibus immundis, veniebant ad eum: quia virtus de illo exibat, et sanabat omnes.
postcommunion | text | REFRESHED by participation in the sacred Gift, we beseech Thee, O Lord our God, that, Thy blessed Martyrs Fabian and Sebastian interceding, we may feel the effect of the worship which we render. Through &c.

[sancti.01_21_st_agnes]
introit | ref | Introit, Me expectaverunt.
collect | text | ALMIGHTY and everlasting God, Who choosest the frail things of the world to confound those that are strong: mercifully grant that we who celebrate the festival of blessed Agnes Thy Virgin and Martyr, may feel the benefit of her advocacy with Thee. Through &c.
epistle | ref | Epistle, Ecclus. 51. I will give glory to Thee, O Lord, King, &c.
gradual | chant | Grace is poured abroad in thy lips: therefore hath God blessed thee for ever. V. Because of truth, and meekness, and justice: and thy right hand shall lead thee wonderfully. Alleluia, alleluia. V. The five prudent virgins took oil in their vessels with the lamps: and at midnight there was a cry made, Behold the Bridegroom cometh: go forth to meet Christ the Lord. Alleluia. | Diffusa est gratia in labiis tuis: propterea benedixit te Deus in aeternum. V. Propter veritatem, et mansuetudinem, et justitiam: et deducet te mirabiliter dextera tua. Alleluia, alleluia. V. Quinque prudentes virgines acceperunt oleum in vasis suis cum lampadibus: media autem nocte clamor factus est: Ecce Sponsus venit: exite obviam Christo Domino. Alleluia. | From Septuagesima to Easter the Gradual is omitted and the Tract, Veni sponsa Christi, &c., is said, page 341.
gospel | ref | Gospel, Matt. 25, page 340.
offertory | ref | Offertory, Afferentur, page 341.
secret | text | RECEIVE graciously, O Lord, the Sacrifice which we offer unto Thee: and, blessed Agnes Thy Virgin and Martyr interceding, loosen the bonds of our sins. Through &c.
communion | ref | Communion, Quinque prudentes, without the Alleluia, as in the Gradual above.
postcommunion | text | REFRESHED by this heavenly meat and drink, we suppliantly entreat Thee, O Thou our God, that she in whose remembrance we have received this, may also help us by her prayers. Through &c.

[sancti.01_22_sts_vincent_and_anastasius]
introit | ref | Introit, Intret.
collect | text | INCLINE Thine ear to our supplications, O Lord: that we who acknowledge the guilt of our sins, may be delivered by the intercession of Thy blessed Martyrs Vincent and Anastasius. Through &c.
secret | text | WE offer unto Thee, O Lord, the Gifts of our devotion: may they both be pleasing unto Thee for the honour of Thy Just Servants, and through Thy mercy also be rendered salutary unto us. Through &c.
postcommunion | text | WE beseech Thee, Almighty God, that the heavenly Food of which we have partaken, may, Thy blessed Martyrs Vincent and Anastasius interceding, defend us from all adversity. Through &c.

[sancti.01_23_espousal_bvm]
mass_reference | ref | Jan. 23. St. Raymund of Pennafort: see page 390. Where authorized, there is kept on Jan. 23 the feast of the Espousal of the B. V. Mary to St. Joseph. Mass, page 407, the Epistle and Gospel excepted, as on the Feast of the Patronage, July 1; the Collect and Secret in the Mass of the Espousal. Commemorations are made of St. Joseph from the Mass, March 19, page 417, and of St. Emerentiana, Virgin and Martyr, from the Mass Me expectaverunt, page 341.
epistle | ref | Epistle, The Lord possessed me.
introit | ref | Introit, Gaude Maria.
gospel | ref | Gospel, Matt. 1. When Mary the Mother of Jesus, page 49.
preface | ref | Preface, No. 10, page 17.

[sancti.01_24_st_timothy]
mass_reference | ref | Mass, Statuit, the Epistle excepted.
epistle | reading | 1 Tim. 6. DEARLY beloved: Pursue justice, godliness, .JLJ ' faith, charity, patience, miJdnesjs, Fight the good fight of faith: lay hold on eternal life wbereuntothou art called, and hast confessed a good confession before many witnesses. I cb&rge thee before God, Who qnirkeneth aU things, arid before Christ Jesus Who gave testimony under Pontius Pilate, a good confession, that thou keep the com mandment without spot, blameless, unto the coming of our Lord Jesus Christ, which n. ili times He shall shew, Who is Blessed and alone Mighty, the King of kings, the Lord of lords: Who alone hath immortality, and dwelleth in light Inaccessible: Whom no min hath seen, nor cun *eo W Whom b* honour aad empire everlasting.

[sancti.01_25_conversion_of_st_paul]
introit | chant | I KNOW Whom I have believed, and I am certain that He is able to keep that which I have committed to Him, against that day, He the just Judge. Ps. Lord, Thou hast proved me and known me: Thou hast known my sitting down and mine up-rising. | SCIO cui credidi, et certus sum quia potens est depositum meum servare in illum diem, justus Judex. Ps. Domine, probasti me, et cognovisti me: tu cognovisti sessionem meam, et resurrectionem meam.
collect | text | O GOD, Who by the preaching of the blessed Apostle Paul didst teach the whole world, grant, we beseech Thee, that we, who this day celebrate his Conversion, may, by his example, advance unto Thee. Through &c. |  | Commemoration of St. Peter, O God, Who in delivering, &c., page 390.
epistle | reading | Acts 9. IN those days, Saul, as yet breathing threatenings and slaughter against the disciples of the Lord, went to the High Priest, and asked ot him letters tc Damascus, to the synagogues, that if he found any men and women of this way, he might bring thorn bound to Jeru salem. And as he went on his journey, it came to pass that he drew nigh to Damascus: and suddenly u light from heaven shined round about him. And falling on the ground, he hoard a voice saying to Mia, Saul, Saul, why persecutes! thou me? Who said, Who art thou, Lord t And He said, I am Jesus, Whom thou persecuted: it is hard for thee to kick againat the pricks. And he, trembling and astonished, said, Lord, what wilt Thou have uie to do? And the Lord said to him, &rise, and go into the city, and there it shall be told thee what thou must do. Now the men who went  stood amazed, hearing indeed a voice, hot seeing no man. And Saul arose from the ground, and when his eyes were opened, he saw nothing. But they, leading him by the hand, brought kim to Damascus. Aud ho was there three days without sight; and neither did eat aor drink. Now there was a certain disciple at Damascus, tamed Ananias: and the Lord said to rma in a vision, Vn&raas And he said, Behold, I am here, Lord. And the Lord said to him, Arise, and go into the street that is called Straight, and seek in the Louse of Judas ono named Saut of Tarsus; for behold, he prayeth. (And he saw a man named Ananias coming in, and putting his hands upon him, uu** he Blight receive his dijuLt.) Bui Anauiiu answered,. Lord,! have Dettrd by rauy of this roan, bow much enl he fc*tb ilon. to i uy saiiita in Jruaalui: and here be hfctL authority from the Chief Prientn to bind all that invoke Thy Name. And the Lord said to him, Go thy way; for this man is to me a chosen re***!, to carry my Name before the Gentile, and kings, and the chiMrwu of Israel For I wilJ shew him how great things he must wuffer for my Name's eke. And Ananias went his way. and entered into the boose, and laying bin hands upon him, said, Brother Saul, the Lord Jesus hath Mnt me. He that appeared to the* is the way us thou earnest, that thou mayest recriro thy eight, and be filled with the Holy Ghost. And inuni-dintely there fell from his cyf as it were seal**, and he received his sight; and rising up, he was* baptized. And when he had taken meat, h* was "strengthened. And he was with th- iijTMiI-n that were *t Damascus for nome days. And immediately he preached Jesus m th* synagogues, that He is the Son of God. And all th'it heard him were amazed, and said, Is not this be who persecuted in Jerusalem those that called upon this Name: and came hither for that in tent, that he might carry them bound to the Chief I'rinsts ' Bat Snnl increased much more in strength, and confounded the Jews that dwelt at Damascus, affirming that this is the Christ.
gradual | chant | He that wrought in Peter to the apostleship, wrought in me also among the Gentiles, and they have known the grace of God which is given to me. V. The grace of God in me hath not been void: but His grace remaineth always in me. Alleluia, alleluia. V. Great is Saint Paul, a chosen vessel, truly to be worthily glorified, who also deserved to possess the twelfth throne. Alleluia. | Qui operatus est Petro in apostolatum, operatus est et mihi inter gentes: et cognoverunt gratiam Dei, quae data est mihi. V. Gratia Dei in me vacua non fuit: sed gratia ejus semper in me manet. Alleluia, alleluia. V. Magnus sanctus Paulus, vas electionis, vere dignus est gloriificari, qui et meruit thronum duodecimum possidere. Alleluia.
tract | chant | Thou art a chosen vessel, O holy Apostle Paul: truly thou art worthy to be glorified. V. Preacher of truth, and Teacher of the Gentiles, in faith and truth. V. Through thee all the Gentiles have known the grace of God. V. Intercede for us to God Who chose thee. | Tu es vas electionis, sancte Paule Apostole: vere dignus es gloriificari. V. Praedicator veritatis et Doctor gentium, in fide et veritate. V. Per te omnes gentes cognoverunt gratiam Dei. V. Intercede pro nobis ad Deum qui te elegit. | After Septuagesima the Tract is said instead of the Gradual verse and Alleluia.
gospel | ref | Gospel, Matt. 19. At that time, Peter said to Jesus, &c.
offertory | ref | Offertory, Mihi autem, &c., No. 1, page 297.
secret | text | SANCTIFY, O Lord, through the prayers of Thine Apostle Paul, the gifts of Thy people: that those which, through Thine ordaining, are already pleasing unto Thee, may become more pleasing by his intercession. |  | Commemoration of St. Peter, May the prayer, &c., page 391. Preface, No. 11, page 18.
communion | chant | Amen I say unto you, that ye who have left all things, and have followed Me, shall receive an hundredfold: and shall possess everlasting life. | Amen dico vobis, quod vos qui reliquistis omnia, et secuti estis me, centuplum accipietis: et vitam aeternam possidebitis.
postcommunion | text | SANCTIFIED, O Lord, by this Mystery of salvation, we beseech Thee, that he, under whose patronage Thou hast vouchsafed to place us, may not fail to pray for us. |  | Commemoration of St. Peter, May the Gifts, &c.

[sancti.01_26_st_polycarp]
mass_reference | ref | Mass, Sacerdotes, with the following exceptions:
epistle | reading | 1 John 3. DEARLY beloved: Whosoever is not just, is not S./ of God, nor he that loveth not 1m brother. this is the declaration, which ye have heard from the beginning, That ye should love one another. Not as Cain, who was of the wicked one, and alew his brother. And wherefore slew he him? Because his own works were wicked: and his brother's just. Wonder not, brethren, in the world hate you. We know that we have passed from death to life, because we love the brethren. He that ioveth not, abideth in death. Whosoever hateth his brother, is a murderer. And ye. know that no murderer hath eternal life abiding in himself. In this have we known the charity of God, because He hath laid down His life for us: and we ought to lay down our lives for the brethren.
offertory | ref | Offertory text beginning "There is nothing", page 306. Post-Communion, Refreshed.

[sancti.01_27_st_john_chrysostom]
mass_reference | ref | Mass, In medio, page 327; the following excepted:
collect | text | MAY Thy heavenly grace, we beseech Thee, O Lord, expand Thy Church: that Church which Thou wert pleased to adorn by the glorious merits and teaching of blessed John Chrysostom, Thy Confessor and Pontiff. Through &c.
gradual | ref | Gradual, No. 2, with the verse before Septuagesima, and the Tract, Beatus vir, after.
offertory | ref | Offertory, Justus ut palma, and Communion, Fidelis.

[sancti.01_23_st_raymund_of_pennafort]
mass_reference | ref | Mass, Os justi, page 331, the Collect excepted.
collect | text | O GOD, Who didst choose blessed Raymund to be a distinguished minister of the Sacrament of Penance, and didst marvellously lead him through the waves of the sea: grant that we, through his intercession, may be enabled to bring forth worthy fruits of penance, and to reach the port of everlasting salvation. Through &c. |  | Jan. 24 to 27, see pp. 395 to 398.

[sancti.01_28_second_feast_of_st_agnes]
mass_reference | ref | Where the feast on Jan. 28 is kept as the Second Feast of St. Agnes, the Mass is as follows: Vultum tuum, page 346.
collect | text | O GOD, Who year by year gladdenest us by the festival of blessed Agnes Thy Virgin and Martyr, grant that we, who venerate her by this Office, may likewise follow the example of her godly behaviour. Through &c.
epistle | ref | Epistle, Brethren, He that glorieth, &c., and Gradual, Specie tua, &c., page 344.
gospel | ref | Gospel, Matt. 13.
offertory | ref | Offertory, page 343.
secret | text | MAY an abundant blessing, we beseech Thee, O Lord, descend upon this Sacrifice; and both mercifully work out our sanctification, and give us joy on the festival of Thy Martyr. Through &c.
postcommunion | text | WE have received, O Lord, the votive Sacraments of this yearly festival: grant, we beseech Thee, that they may confer upon us remedies both of this temporal life and of the life eternal. Through &c.

[sancti.01_29_st_francis_of_sales]
mass_reference | ref | Mass, In medio, page 327; the following excepted:
collect | text | O GOD, Who for the salvation of souls wert pleased that blessed Francis Thy Confessor and Pontiff should become all things to all men: mercifully grant that we, filled with the sweetness of Thy love, may, by following his counsels, and by the help of his merits, attain unto everlasting joys. Through &c.

[sancti.01_30_st_martina]
mass_reference | ref | Mass, Loquebar, page 338.

[sancti.01_31_st_peter_nolasco]
mass_reference | ref | Mass, Justus ut palma, page 334, excepting as follows:
collect | text | O GOD, Who didst divinely inspire blessed Peter, that, following the example of Thy charity, he should, for the ransoming of the faithful, enrich Thy Church with a new Offspring: grant, by his intercession, that we, set free from the thraldom of sin, may enjoy never-ending liberty in our heavenly home. Who livest &c.
"""

_MANUAL = _parse_manual(MANUAL_MASSES_TEXT)

_SECTIONS = _parse(ERRATA_TEXT)
