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
  - Bishop Richard Challoner's annotations and the Prologues to Ecclesiasticus and Lamentations: [Project Gutenberg eBook #1581](https://www.gutenberg.org/ebooks/1581) and [Plain-Text Edition](https://www.gutenberg.org/cache/epub/1581/pg1581.txt) (Public Domain).

### B. Standalone Cross-Reference Datasets (`corpus/links/`)
- **Link Sets:** `corpus/links/scripture_cross_references_01_pentateuch.json` through `corpus/links/scripture_cross_references_06_epistles_apocalypse.json`
- **Text Status:** `public_domain` (zero prose stored; canonical `douay-rheims:<OSIS>.<Chapter>.<Verse>` edges and range labels only).
- **Source Compilation:** *The Treasury of Scripture Knowledge* (compiled by John Canne, John Brown, Benjamin Blayney, Thomas Scott, et al., c. 1880; 376,242 cross-reference edges across 66 protocanonical books mapped to 1899 Douay-Rheims Vulgate coordinates via `pipeline/versification.py`).
- **Primary Digital Sources:**
  - [CrossWire SWORD Module: Treasury of Scripture Knowledge (`TSK`)](https://www.crosswire.org/sword/modules/ModInfo.jsp?modName=TSK) and [Raw Module Archive](https://www.crosswire.org/ftpmirror/pub/sword/packages/rawzip/TSK.zip) (`DistributionLicense=Public Domain`).
  - [eBible.org King James Version (`eng-kjv2006`)](https://ebible.org/find/details.php?id=eng-kjv2006) and [KJV USFM Archive](https://ebible.org/Scriptures/eng-kjv2006_usfm.zip) (Public Domain slot alignment reference for mapping TSK coordinates into Vulgate numbering).

---

## 3. Planned Wave 1 Works (Target Source Dossiers)

*(All remaining Wave 1 works queued for ingestion below. `douay-rheims` has been promoted to Section 2 above.)*

### A. Catechism of the Council of Trent (1923 Translation)
- **Target Work Slug:** `catechism-of-trent`
- **Target Work Title:** `Catechism of the Council of Trent (1923)`
- **Text Status:** `public_domain`
- **Print Edition & Translators:** *Catechism of the Council of Trent for Parish Priests*, translated into English with notes by John A. McHugh, O.P., and Charles J. Callan, O.P., published by Joseph F. Wagner, Inc., New York, 1923.
- **Ecclesiastical Approval (*Imprimatur*):** Patrick Cardinal Hayes, Archbishop of New York, 1923 (*Nihil Obstat*: Arthur J. Scanlan, S.T.D.).
- **Primary Archival Verification:** Pre-1931 print scans verified via [Internet Archive](https://archive.org/details/catechismofcounc00cath) and [Wikisource](https://en.wikisource.org/wiki/Main_Page).

### B. Baltimore Catechism No. 3 (1885 Edition)
- **Target Work Slug:** `baltimore-catechism`
- **Target Work Title:** `Baltimore Catechism No. 3 (1885)`
- **Text Status:** `public_domain`
- **Print Edition:** *A Catechism of Christian Doctrine, Prepared and Enjoined by Order of the Third Plenary Council of Baltimore* (1885; supplemented No. 3 study edition by Fr. Thomas L. Kinkead, Benziger Brothers, 1891).
- **Ecclesiastical Approval (*Imprimatur*):** James Cardinal Gibbons, Archbishop of Baltimore (April 6, 1885), and Archbishop Michael Augustine Corrigan, New York.
- **Primary Archival Verification:** Pre-1931 editions verified via [Project Gutenberg](https://www.gutenberg.org/) and [Internet Archive](https://archive.org/).

### C. Catechism of the Catholic Church (1992 Factual Citation Index)
- **Target Work Slug:** `catechism-ccc`
- **Target Work Title:** `Catechism of the Catholic Church (1992 Citation Index)`
- **Text Status:** `external_copyrighted` (zero prose stored in repository; factual paragraph numbers `1` to `2865`, structural headings, citation graph, and official deep links only).
- **Official External Destination:** [Holy See Archive: Catechism of the Catholic Church](https://www.vatican.va/archive/ENG0015/_INDEX.HTM).
