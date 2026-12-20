# Canonical Sources, Imprimatur & Copyright Provenance Ledger

This document serves as the authoritative provenance and copyright verification ledger for every work and cross-reference dataset in **Canon Contextus**, governed by [`.agents/rules/references_and_copyright.md`](../.agents/rules/references_and_copyright.md) and validated automatically by [`pipeline/verify_corpus.py`](../pipeline/verify_corpus.py).

---

## 1. Provenance & Public-Domain Standards

1. **Pre-1931 U.S. Public-Domain Threshold:** Every English translation whose prose is stored in `corpus/` (`"text_status": "public_domain"`) must trace directly to a verified edition published prior to January 1, 1931 (or carry an explicit, unrestricted public-domain dedication from its translator/author).
2. **Unrestricted Digital Sources Only:** Raw text must be ingested only from zero-restriction public-domain repositories (`eBible.org`, Wikisource, Project Gutenberg, or verified pre-1931 scans on Internet Archive and HathiTrust). Proprietary or non-commercial XML markup collections (such as CCEL ThML files) and modern copyrighted Vatican/USCCB prose are strictly excluded from `corpus/`.
3. **URL Integrity:** All links in this ledger must use `https://` and percent-encode any parentheses (`%28` and `%29`).

---

## 2. Registered Corpus Works

### A. Douay-Rheims Catholic Bible (1899 American Edition)
- **Work Slug:** `douay-rheims`
- **Work Title:** `Douay-Rheims Catholic Bible (1899)`
- **Text Status:** `public_domain`
- **Print Edition & Translator:** *The Holy Bible, Translated from the Latin Vulgate* (Rheims NT 1582; Douay OT 1609), revised by Bishop Richard Challoner (1749 to 1752), published by John Murphy Company, Baltimore, 1899.
- **Ecclesiastical Approval (*Imprimatur*):** James Cardinal Gibbons, Archbishop of Baltimore, September 1, 1899.
- **Primary Digital Sources:**
  - Canonical 1899 verse prose (73 books, Vulgate versification): [eBible.org Douay-Rheims American 1899 (`engDRA`)](https://ebible.org/find/details.php?id=engDRA) and [USFM Archive](https://ebible.org/Scriptures/engDRA_usfm.zip) (Public Domain).
  - Bishop Richard Challoner's annotations, Psalm 118 (`ALEPH` through `THAU`) acrostic headings, and the Prologues to Ecclesiasticus and Lamentations: [Project Gutenberg eBook #1581](https://www.gutenberg.org/ebooks/1581) and [Plain-Text Edition](https://www.gutenberg.org/cache/epub/1581/pg1581.txt) (Public Domain).
  - Prose paragraph (`\p`) and poetic stanza (`\b`) structural break alignment (zero text imported; mapped via `pipeline/versification.py`): [eBible.org King James Version (`eng-kjv2006`)](https://ebible.org/find/details.php?id=eng-kjv2006) and [KJV USFM Archive](https://ebible.org/Scriptures/eng-kjv2006_usfm.zip) (Public Domain).

### B. Baltimore Catechism No. 3 (1885 Edition)
- **Work Slug:** `baltimore-catechism`
- **Work Title:** `Baltimore Catechism No. 3 (1885)`
- **Text Status:** `public_domain`
- **Print Edition:** *A Catechism of Christian Doctrine, Prepared and Enjoined by Order of the Third Plenary Council of Baltimore* (1885), No. 3 supplemented by Rev. Thomas L. Kinkead (Benziger Brothers, 1891/1921), paired with Kinkead's *An Explanation of the Baltimore Catechism of Christian Doctrine* (Benziger Brothers, 1891).
- **Ecclesiastical Approval (*Imprimatur*):** James Cardinal Gibbons, Archbishop of Baltimore (April 6, 1885); John Cardinal McCloskey, Archbishop of New York (April 6, 1885); Michael Augustine Corrigan, Archbishop of New York (September 5, 1891 and February 21, 1901); Patrick J. Hayes, Archbishop of New York (June 29, 1921).
- **Primary Digital Sources:**
  - Baltimore Catechism No. 3 Q&A text (11 preliminary prayers and 1,400 questions across 37 lessons, including all 421 Third Plenary Council questions): [Project Gutenberg eBook #14553](https://www.gutenberg.org/ebooks/14553) and [Plain-Text Edition](https://www.gutenberg.org/cache/epub/14553/pg14553.txt) (Public Domain).
  - Fr. Thomas L. Kinkead's 1891 study explanations and Scripture references: [Project Gutenberg eBook #14554](https://www.gutenberg.org/ebooks/14554) and [Plain-Text Edition](https://www.gutenberg.org/cache/epub/14554/pg14554.txt) (Public Domain).
  - Pre-1931 Benziger Brothers print verification scans used to strip post-1930 reprint notes and restore authentic pre-1931 Eucharistic fast (`Q. 901`, `Q. 905`, `Q. 906`, `Q. 907`, Council `Q. 254`) and Lenten discipline (`Q. 1338`, `Q. 1339`, `Q. 1341`, `Q. 1344`, Council `Q. 393`) wording: [Internet Archive: Baltimore Catechism No. 3 (Kinkead, 1921)](https://archive.org/details/baltimore-catechism-no.-3-kinkead-1921) and [Internet Archive: An Explanation of the Baltimore Catechism (Kinkead, 1891)](https://archive.org/details/explanationofbal00kinkiala).

### C. Catechism of the Council of Trent (1923 Translation)
- **Work Slug:** `catechism-of-trent`
- **Work Title:** `Catechism of the Council of Trent (1923)`
- **Files:** `corpus/works/catechism-of-trent/manifest.json`, `00_Introductory.json` through `04_Part-4_Prayer.json`
- **Text Status:** `public_domain` (1923 First Edition pre-1931 U.S. copyright domain, unrestricted scan).
- **Print Edition & Translators:** *Catechism of the Council of Trent for Parish Priests*, issued by Order of Pope Pius V, translated into English with notes by John A. McHugh, O.P., and Charles J. Callan, O.P., published by Joseph F. Wagner, Inc., New York (B. Herder, London), copyright 1923. Notice: later 1934 Second Revised Editions (`Copyright, 1934`) and 1999 third-party web transcriptions were explicitly excluded in favor of this 1923 First Edition.
- **Ecclesiastical Approval (*Imprimatur*):** Patrick Cardinal Hayes, Archbishop of New York, January 3, 1923 (*Nihil Obstat*: Arthur J. Scanlan, S.T.D.; *Imprimi Potest*: F. Raymond Meagher, O.P., S.T.Lr., LL.D., December 23, 1922).
- **Primary Digital Sources:**
  - [Internet Archive: Catechism of the Council of Trent for Parish Priests, 1923 First Edition](https://archive.org/details/catechismofcounc0000jose) (unrestricted pre-1931 digitized scan of the 1923 Joseph F. Wagner first edition).
  - [Internet Archive hOCR Layer (`catechismofcounc0000jose_chocr.html.gz`)](https://archive.org/download/catechismofcounc0000jose/catechismofcounc0000jose_chocr.html.gz) and [Page Number Metadata (`catechismofcounc0000jose_page_numbers.json`)](https://archive.org/download/catechismofcounc0000jose/catechismofcounc0000jose_page_numbers.json).

### D. Standalone Cross-Reference Datasets (`corpus/links/`)
- **Link Sets:** `corpus/links/scripture_cross_references_01_pentateuch.json` through `corpus/links/scripture_cross_references_06_epistles_apocalypse.json`
- **Text Status:** `public_domain` (zero prose stored; canonical `douay-rheims:<OSIS>.<Chapter>.<Verse>` edges and range labels only).
- **Source Compilation:** *The Treasury of Scripture Knowledge* (compiled by John Canne, John Brown, Benjamin Blayney, Thomas Scott, et al., c. 1880; 376,242 cross-reference edges across 66 protocanonical books mapped to 1899 Douay-Rheims Vulgate coordinates via `pipeline/versification.py`).
- **Primary Digital Sources:**
  - [CrossWire SWORD Module: Treasury of Scripture Knowledge (`TSK`)](https://www.crosswire.org/sword/modules/ModInfo.jsp?modName=TSK) and [Raw Module Archive](https://www.crosswire.org/ftpmirror/pub/sword/packages/rawzip/TSK.zip) (`DistributionLicense=Public Domain`).
  - [eBible.org King James Version (`eng-kjv2006`)](https://ebible.org/find/details.php?id=eng-kjv2006) and [KJV USFM Archive](https://ebible.org/Scriptures/eng-kjv2006_usfm.zip) (Public Domain slot alignment reference for mapping TSK coordinates into Vulgate numbering).

### E. Catechism of the Catholic Church (1992 Factual Citation Index)
- **Work Slug:** `catechism-ccc`
- **Work Title:** `Catechism of the Catholic Church (1992 Citation Index)`
- **Files:** `corpus/works/catechism-ccc/manifest.json`, `prologue.json`, `part-1.json` through `part-4.json`
- **Text Status:** `external_copyrighted` (zero copyrighted prose, quotes, or footnote prose stored in Git; stores only uncopyrightable factual metadata: paragraph IDs `catechism-ccc:1` through `catechism-ccc:2865`, TOC structural hierarchy breadcrumbs, resolved Scripture and internal CCC citation links, and official `https://` deep links).
- **Primary Digital Sources & External Destination:**
  - [Holy See Archive: Catechism of the Catholic Church](https://www.vatican.va/archive/ENG0015/_INDEX.HTM) (`__P1.HTM` through `__PAE.HTM`, official external `vatican.va` reading target for every node and factual structural/citation index extraction).
  - [St. Charles Borromeo Catholic Church: CCC Second Edition Table of Contents & Marginal Cross-Reference Index](https://www.scborromeo.org/ccc/ccc_toc2.htm) (posted with permission of *Amministrazione del Patrimonio della Sede Apostolica*, case no. 130389; consulted strictly in external cache to extract uncopyrightable numeric `catechism-ccc:<N>` marginal cross-reference edges from `cr/<N>.htm` with zero HTML or prose committed to Git).

### F. Roman Missal Adapted to the Use of the Laity (1913/1920 Westminster Edition)
- **Work Slug:** `roman-missal`
- **Work Title:** `The Roman Missal (1913/1920 Westminster Edition)`
- **Files:** `corpus/works/roman-missal/manifest.json`, `00_Introductory-and-Calendar.json`, `01_Ordinary-of-the-Mass.json`, `02_Proper-of-the-Season-Advent-to-Holy-Saturday.json`, `03_Proper-of-the-Season-Easter-to-Pentecost-24.json`, `04_Proper-of-the-Saints-Winter-Spring.json`, `06_Common-of-the-Saints.json`, `07_Votive-Masses-and-Masses-for-the-Dead.json`
- **Text Status:** `public_domain` (verified pre-1931 print edition, `NOT_IN_COPYRIGHT`, unrestricted open-download scan; parallel Latin liturgical text and pre-1931 English translation).
- **Print Edition & Imprint:** *The Roman Missal Adapted to the Use of the Laity from the Missale Romanum: as corrected under a decree of the Tridentine Council, issued by command of Pope St. Pius V., revised by subsequent Popes, and reformed by authority of Pope Pius X*, Twenty-first Edition, with appendices for English-speaking countries, the Roman, Benedictine, Servite and Jesuit clergy, and a collection of prayers (`lxiv, 840, 102 p.`), issued in Toronto by W. E. Blake & Son, Limited (Catholic Church Supplies, 123 Church St., Toronto, Canada), marked `Printed in England` on the verso of the title leaf (MARC cataloging notes original publication in London by Burns, Oates & Washbourne).
- **Ecclesiastical Approval (*Nihil Obstat* & *Imprimatur*):**
  - *Nihil Obstat*: Dom F. Thomas Bergh, O.S.B. (printed as `F. Thos. Bergh, O.S.B., Censor Deputatus`).
  - *Imprimatur*: Right Rev. Edmund Canon Surmont (printed as `Edm. Canonicus Surmont, Vicarius Generalis`), *Westmonasterii* (Archdiocese of Westminster).
- **Pre-1931 *Divino Afflatu* & Chronological Evidence:**
  - Leaf `ia` (*General Church Calendar: A List of the Principal Changes Made by the Decree of October 28, 1913*) and *Notes and Directions* (`pp. iii-xvii`) embody Pope St. Pius X's *Divino Afflatu* liturgical reform (Apostolic Constitution of November 1, 1911 and *Motu Proprio* of October 23 / Decree of October 28, 1913) alongside the Papal Decree of April 28, 1914 (*Feasts Outside the General Calendar*).
  - Incorporates Pope Benedict XV's Apostolic Constitution of August 10, 1915 (three Requiem Masses on All Souls' Day), 1916 diocesan and regional appendix calendar notes (`September, 1916`, `November, 1916`, `December 18, 1916`), and the April 9, 1919 decrees of *"Our Holy Father Pope Benedict XV"* introducing the Prefaces for St. Joseph (`p. 192A`) and Masses for the Dead, placing this printing cleanly in the pre-1931 window (c. 1919 to 1921, prior to Benedict XV's death in January 1922 and containing no post-1922 feasts such as 1925 Christ the King).
- **Division Notes (`04_Proper-of-the-Saints-Winter-Spring.json`, `division: "sancti"`):** Part I (Winter-Spring) of the *Proper of the Saints* occupies leaves `L475` to `L569` of the same scan (printed pages 378 to 464, including the tipped-in pages 410a, 410b and 420a to 420d) and holds 143 Masses from the Vigil of St. Andrew (November 29) to the Commemoration of St. Paul (June 30). It is delivered in four calendar slices fixed in `pipeline/missal_sancti_spec.py` (slice 1: November 29 to December 31, slice 2: January and February, slice 3: March and April, slice 4: May and June); the file currently carries slice 1 (21 Masses, November 29 to December 21, because December 22 to January 10 are printed in the Proper of the Season), all of slice 2 (22 January Masses from January 11 to January 31 ingested in issue #55, plus 18 February Masses from February 1 to February 24 ingested in issue #59), and slice 3a (15 March Masses from March 4 to March 28 ingested in issue #56; 76 Masses total). All 76 emitted Masses in slices 1, 2a, 2b, and 3a (leaves `L475` to `L525`, [Internet Archive IIIF page images `$476`](https://iiif.archive.org/iiif/romanmissaladapt00unknuoft$476/full/full/0/default.jpg) through [`$526`](https://iiif.archive.org/iiif/romanmissaladapt00unknuoft$526/full/full/0/default.jpg), skipping [`$517`](https://iiif.archive.org/iiif/romanmissaladapt00unknuoft$517/full/full/0/default.jpg) and `$518` which hold the tipped-in page `416A` 1919 Preface of St. Joseph already ingested in `01_Ordinary-of-the-Mass.json` and blank verso `416B`, printed pages 378 to 420d including tipped-in pages 410a, 410b, and 420a to 420d) were verified verbatim against the Westminster scan page images (assisted by local Tesseract 5 OCR cross-checks) in issues #64, #59, and #56, with zero provisional reconstruction or placeholder notes. In this pre-1921 Westminster printing, both St. Gabriel the Archangel (where specially authorized, p. 415) and St. Cyril of Jerusalem (p. 418) stand under March 18, and a faint vertical ink defect on p. 417 (`$519`) obscures the page number `49` on the St. Joseph Gospel reference (cross-checked against `christmas_vigil.gospel` and the Jan. 23 Espousal B.V.M. pointer to page 49); slices 3b (April) and 4 (May to June) remain follow-up work. All prose comes from the single Westminster print edition above. English Scripture readings and Biblical chants were aligned programmatically against the cited chapters and verses of the Douay-Rheims text already registered in Section 2A (with slice 2b and slice 3a readings loaded directly via exact `dr:` verse ranges and concise scan-verified wording adjustments) and confirmed against the page images; recurring prayers and chants trace to this same scan, and compact verified errata plus the part-by-part January, February, and March entries live in `pipeline/missal_sancti_repairs.py`. No text from any other edition or translation is stored.
- **Primary Digital Sources (Verified Pre-1931 Open-Download Archive):**
  - [Internet Archive: The Roman Missal Adapted to the Use of the Laity %28Twenty-first Edition%29](https://archive.org/details/romanmissaladapt00unknuoft) (Emmanuel College, University of Toronto scan; `ark:/13960/t3xs5jq2t`).
  - [Internet Archive chOCR Layer (`romanmissaladapt00unknuoft_chocr.html.gz`)](https://archive.org/download/romanmissaladapt00unknuoft/romanmissaladapt00unknuoft_chocr.html.gz), [hOCR Layer (`romanmissaladapt00unknuoft_hocr.html`)](https://archive.org/download/romanmissaladapt00unknuoft/romanmissaladapt00unknuoft_hocr.html), [DjVu Plain Text (`romanmissaladapt00unknuoft_djvu.txt`)](https://archive.org/download/romanmissaladapt00unknuoft/romanmissaladapt00unknuoft_djvu.txt), [Page Number Metadata (`romanmissaladapt00unknuoft_page_numbers.json`)](https://archive.org/download/romanmissaladapt00unknuoft/romanmissaladapt00unknuoft_page_numbers.json), and [MARC Cataloging Record (`romanmissaladapt00unknuoft_marc.xml`)](https://archive.org/download/romanmissaladapt00unknuoft/romanmissaladapt00unknuoft_marc.xml).
  - **Audit Reference Scan (Zero Prose Imported; Pre-1931 Cross-Check Only):** [Internet Archive: The Roman Missal Adapted to the Use of the Laity %281910 Fifteenth Edition, Washbourne%29](https://archive.org/details/bwb_T5-CWQ-190) and [DjVu Text (`bwb_T5-CWQ-190_djvu.txt`)](https://archive.org/download/bwb_T5-CWQ-190/bwb_T5-CWQ-190_djvu.txt) (consulted strictly in external cache in issue #65 alongside targeted Westminster IIIF page images such as [`$78`](https://iiif.archive.org/iiif/romanmissaladapt00unknuoft$78/full/full/0/default.jpg), [`$113`](https://iiif.archive.org/iiif/romanmissaladapt00unknuoft$113/full/full/0/default.jpg), [`$126`](https://iiif.archive.org/iiif/romanmissaladapt00unknuoft$126/full/full/0/default.jpg), [`$174`](https://iiif.archive.org/iiif/romanmissaladapt00unknuoft$174/full/full/0/default.jpg), [`$354`](https://iiif.archive.org/iiif/romanmissaladapt00unknuoft$354/full/full/0/default.jpg), and [`$429`](https://iiif.archive.org/iiif/romanmissaladapt00unknuoft$429/full/full/0/default.jpg) to flag drop-cap and OCR discrepancies across divisions `00`, `01`, `02`, `03`, `06`, and `07`; all stored prose derives solely from the 1913/1920 Westminster Twenty-first Edition above).

---

## 3. Planned Target Source Dossiers (Upcoming Works)

*(All currently registered works, `douay-rheims`, `baltimore-catechism`, `catechism-of-trent`, `catechism-ccc`, and `roman-missal`, have been verified and promoted to Section 2 above. Subsequent Roman Missal work (the remaining Winter-Spring calendar slices: April slice 3b and May to June slice 4, the Summer-Autumn division, and the Appendix) will extend the `roman-missal` work using this same verified pre-1931 Westminster source dossier.)*
