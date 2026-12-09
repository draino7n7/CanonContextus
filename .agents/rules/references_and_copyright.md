# Canonical Source, Imprimatur & Copyright Provenance Rule (`documents/references.md`)

**CRITICAL DIRECTIVE FOR ALL AGENTS (Issue Creator, Issue Resolver, PR Reviewer):**

1. **CANONICAL PROVENANCE LEDGER:**
   - [`documents/references.md`](../../documents/references.md) is the authoritative primary-source and copyright provenance ledger for every work, translation, and cross-reference dataset in **Canon Contextus**.

2. **STRICT COPYRIGHT BOUNDARY:**
   - **Public-Domain Prose (`"text_status": "public_domain"`):** Only English texts and translations verified to be published **before January 1, 1931** (or explicitly dedicated to the public domain by their author without non-commercial/markup restrictions) may include body prose (`"text"`, `"footnotes"`, `"question"`) in `corpus/`.
   - **No Restricted Markup Redistributed:** Never import or convert files whose digital markup carries non-commercial or republication restrictions (such as CCEL ThML XML files or scraped `vatican.va` modern translations) into this public repository. Source public-domain prose from unrestricted archives (`eBible.org`, Wikisource, Project Gutenberg, or verified pre-1931 Internet Archive / HathiTrust scans).
   - **External Copyrighted Indexes (`"text_status": "external_copyrighted"`):** Modern copyrighted works (such as the 1992 *Catechism of the Catholic Church*) may ONLY store uncopyrightable factual metadata (paragraph IDs, structural breadcrumbs, citation links) and an official `https://` `external_url`. They must NEVER contain copyrighted prose in Git history.

3. **CONSULT & SYNCHRONIZE:**
   - Whenever you create an issue, ingest or modify any file under `corpus/`, or review a PR touching `corpus/`, you MUST verify the exact print edition, translator, publication year, ecclesiastical *Imprimatur* (if applicable), and upstream digital source in `documents/references.md`.
   - Any newly added work in `corpus/catalog.json` MUST have a matching entry (`<work-slug>`) in `documents/references.md`, enforced automatically by `python pipeline/verify_corpus.py`.

4. **HUMAN-READABLE WORK IDENTIFIERS:**
   - Every work slug (`"work"`) must be self-explanatory to a human reader without guessing (for example, `douay-rheims`, `catechism-of-trent`, `baltimore-catechism`, `catechism-ccc`, minimum 5 characters; never cryptic 3-letter codes like `dra`).
   - Every work manifest and content JSON file must include `"work_title"` directly alongside `"work"`.

5. **URL INTEGRITY & ENCODING STANDARDS:**
   - All external hyperlinks in `documents/references.md` and `corpus/` metadata must strictly use `https://` (zero `http://` links).
   - Any Markdown hyperlink `[text](url)` whose URL contains parentheses must percent-encode them (`(` as `%28` and `)` as `%29`) so Markdown parsers do not truncate the URL.
