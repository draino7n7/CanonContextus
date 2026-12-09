# Canonical Sources, Imprimatur & Copyright Provenance Ledger

This document serves as the authoritative provenance and copyright verification ledger for every work and cross-reference dataset in **Canon Contextus**, governed by [`.agents/rules/references_and_copyright.md`](../.agents/rules/references_and_copyright.md) and validated automatically by [`pipeline/verify_corpus.py`](../pipeline/verify_corpus.py).

---

## 1. Provenance & Public-Domain Standards

1. **Pre-1931 U.S. Public-Domain Threshold:** Every English translation whose prose is stored in `corpus/` (`"text_status": "public_domain"`) must trace directly to a verified edition published prior to January 1, 1931 (or carry an explicit, unrestricted public-domain dedication from its translator/author).
2. **Unrestricted Digital Sources Only:** Raw text must be ingested only from zero-restriction public-domain repositories (`eBible.org`, Wikisource, Project Gutenberg, or verified pre-1931 scans on Internet Archive and HathiTrust). Proprietary or non-commercial XML markup collections (such as CCEL ThML files) and modern copyrighted Vatican/USCCB prose are strictly excluded from `corpus/`.
3. **URL Integrity:** All links in this ledger must use `https://` and percent-encode any parentheses (`%28` and `%29`).

---

## 2. Registered Corpus Works

*(Currently `0` ingested works at Phase 0 bootstrap. As each work is added to `corpus/catalog.json`, the Issue Resolver MUST move its verified dossier into this section with its exact `work` slug in backticks.)*

---

## 3. Planned Wave 1 Works (Target Source Dossiers)

### A. Douay-Rheims Catholic Bible (1899 American Edition)
- **Target Work Slug:** `douay-rheims`
- **Target Work Title:** `Douay-Rheims Catholic Bible (1899)`
- **Text Status:** `public_domain`
- **Print Edition & Translator:** *The Holy Bible, Translated from the Latin Vulgate* (Rheims NT 1582; Douay OT 1609), revised by Bishop Richard Challoner (1749 to 1752), published by John Murphy Company, Baltimore, 1899.
- **Ecclesiastical Approval (*Imprimatur*):** James Cardinal Gibbons, Archbishop of Baltimore, September 1, 1899.
- **Primary Digital Source:** [eBible.org Douay-Rheims American 1899](https://ebible.org/find/details.php?id=engDRA) (Public Domain USFM source).

### B. Catechism of the Council of Trent (1923 Translation)
- **Target Work Slug:** `catechism-of-trent`
- **Target Work Title:** `Catechism of the Council of Trent (1923)`
- **Text Status:** `public_domain`
- **Print Edition & Translators:** *Catechism of the Council of Trent for Parish Priests*, translated into English with notes by John A. McHugh, O.P., and Charles J. Callan, O.P., published by Joseph F. Wagner, Inc., New York, 1923.
- **Ecclesiastical Approval (*Imprimatur*):** Patrick Cardinal Hayes, Archbishop of New York, 1923 (*Nihil Obstat*: Arthur J. Scanlan, S.T.D.).
- **Primary Archival Verification:** Pre-1931 print scans verified via [Internet Archive](https://archive.org/details/catechismofcounc00cath) and [Wikisource](https://en.wikisource.org/wiki/Main_Page).

### C. Baltimore Catechism No. 3 (1885 Edition)
- **Target Work Slug:** `baltimore-catechism`
- **Target Work Title:** `Baltimore Catechism No. 3 (1885)`
- **Text Status:** `public_domain`
- **Print Edition:** *A Catechism of Christian Doctrine, Prepared and Enjoined by Order of the Third Plenary Council of Baltimore* (1885; supplemented No. 3 study edition by Fr. Thomas L. Kinkead, Benziger Brothers, 1891).
- **Ecclesiastical Approval (*Imprimatur*):** James Cardinal Gibbons, Archbishop of Baltimore (April 6, 1885), and Archbishop Michael Augustine Corrigan, New York.
- **Primary Archival Verification:** Pre-1931 editions verified via [Project Gutenberg](https://www.gutenberg.org/) and [Internet Archive](https://archive.org/).

### D. Catechism of the Catholic Church (1992 Factual Citation Index)
- **Target Work Slug:** `catechism-ccc`
- **Target Work Title:** `Catechism of the Catholic Church (1992 Citation Index)`
- **Text Status:** `external_copyrighted` (zero prose stored in repository; factual paragraph numbers `1` to `2865`, structural headings, citation graph, and official deep links only).
- **Official External Destination:** [Holy See Archive: Catechism of the Catholic Church](https://www.vatican.va/archive/ENG0015/_INDEX.HTM).
