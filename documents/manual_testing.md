# Manual Testing & Verification Guide

This document lists manual verification checklists for **Canon Contextus** across both the JSON corpus pipeline and the static web reader. It is maintained by the **PR Reviewer & Documentation Agent** as features land on `main`.

---

## Suite 1: Repository & Corpus Verification Pipeline

### MT-PIPE-01: Clean Corpus & Provenance Check
1. Open a PowerShell terminal at the repository root (`C:\Projects\CanonContextus`).
2. Run:
   ```powershell
   python pipeline/verify_corpus.py
   ```
3. **Expected Result:** Script exits with code `0` and prints `ALL CORPUS VERIFICATION CHECKS PASSED (4 registered work(s)).`, validating `corpus/catalog.json`, `corpus/works/douay-rheims/` (73 books, clean UTF-8 prose, Challoner footnotes, and citation targets), `corpus/works/baltimore-catechism/` (38 section files, 1,423 canonical nodes, clean UTF-8 prose/notes, and resolved `douay-rheims` citations), `corpus/works/catechism-of-trent/` (5 division files, 42 chapters, 2,143 canonical nodes, 1,751 footnotes, and 1,584 resolved `douay-rheims` citations), `corpus/works/catechism-ccc/` (5 division files, 2,865 factual nodes with zero prose fields, official `vatican.va` deep links, and 7,435 resolved Scripture/CCC citations), `corpus/versification/books.json` (73 books: 46 OT + 27 NT), `corpus/versification/vulgate_modern_map.json` (150 Psalms + `book_rules`), the 6 standalone `corpus/links/scripture_cross_references_*.json` files (376,242 verified edges under 50 MB each), and `documents/references.md`.

### MT-PIPE-02: Python Unit Test Discovery
1. From the repository root, run:
   ```powershell
   python -m unittest discover -s pipeline -p "test_*.py" -v
   ```
2. **Expected Result:** All 66 test cases across `test_verify_corpus.py`, `test_versification.py`, `test_citations.py`, `test_douay_rheims.py`, `test_baltimore_catechism.py`, `test_catechism_of_trent.py`, `test_catechism_ccc.py`, and `test_build_index.py` report `ok` with `0` failures and exit code `0`, confirming that cryptic short work codes are rejected, `external_copyrighted` nodes cannot store prose keys (`text`, `body`, `footnotes`, `notes`, `question`, `answer`, `prose`, `quote`, `content`) or duplicate IDs, public-domain node works validate canonical IDs and citations, `documents/references.md` enforces `https://` URL hygiene, malformed versification/link schemas and broken targets/raw markup are rejected, all 73-book lookups and Vulgate/Modern conversions round-trip accurately (including `Exod 40` and `Zech 1-2`), the citation parser handles Roman numerals, carry-overs, sub-verses, Arabic comma lists, `ff.`/`f.` markers, English chapter-boundary fallbacks, prose false-positive avoidance (including `"Sir, I..."` dialogue), CLI entry points work as specified, all 4 works (`douay-rheims` plus TSK cross-references, `baltimore-catechism`, `catechism-of-trent`, and `catechism-ccc`) pass full integrity checks, and the static index compiler (`pipeline/build_index.py`) produces deterministic, copyright-compliant chunks, routes, versification bundles, search records, Pagefind HTML, and bidirectional backlinks across all 4 works.

### MT-PIPE-03: Versification CLI Resolution & Dual-Label Checks
1. From the repository root, run the following CLI commands:
   ```powershell
   python pipeline/versification.py "Ps 23:1" --from-scheme modern --to-scheme vulgate
   python pipeline/versification.py "John 6:53" --from-scheme modern --to-scheme vulgate
   python pipeline/versification.py "1 Kings 16:1" --from-scheme vulgate --to-scheme modern
   python pipeline/versification.py "Mal 3:19" --from-scheme modern --to-scheme vulgate
   ```
2. **Expected Result:** Each command exits with code `0` and prints valid JSON with:
   - `"Ps 23:1"` (`modern` -> `vulgate`): `"canonical_node_id": "douay-rheims:Ps.22.1"` and `"dual_label": "Psalm 22:1 (Modern Ps 23:1)"`.
   - `"John 6:53"` (`modern` -> `vulgate`): `"canonical_node_id": "douay-rheims:John.6.54"` and `"dual_label": "John 6:54 (Modern Jn 6:53)"`.
   - `"1 Kings 16:1"` (`vulgate` -> `modern`): `"canonical_node_id": "douay-rheims:1Sam.16.1"` and `"dual_label": "1 Kings 16:1 (Modern 1 Sm 16:1)"`.
   - `"Mal 3:19"` (`modern` -> `vulgate`): `"canonical_node_id": "douay-rheims:Mal.4.1"` and `"dual_label": "Malachias 4:1 (Modern Mal 3:19)"`.

### MT-PIPE-04: Citation Parser CLI & Extraction Checks
1. From the repository root, run the following CLI commands:
   ```powershell
   python -m pipeline.citations "John vi. 54; 1 Cor. xi. 23-29" --scheme vulgate
   python pipeline/citations/parser.py "Cf. Ps 23:1-6; Mal 4:5." --scheme modern --mode extract --dual-label
   python pipeline/citations/parser.py "Not a citation" --scheme vulgate
   ```
2. **Expected Result:**
   - First command exits with code `0` and prints a 2-element JSON array: `"John vi. 54"` resolved to `"target": "douay-rheims:John.6.54"`, and `"1 Cor. xi. 23-29"` resolved to `"target": "douay-rheims:1Cor.11.23"` with 7 expanded canonical IDs in `"targets"`.
   - Second command exits with code `0` and prints a 2-element JSON array: `"Ps 23:1-6"` with `"target": "douay-rheims:Ps.22.1"` and `"dual_label": "Psalm 22:1-6 (Modern Ps 23:1-6)"`, and `"Mal 4:5"` with `"target": "douay-rheims:Mal.4.5"`, `"exact": false`, `"note": "English modern chapter boundary resolved via Vulgate coordinates"`, and `"dual_label": "Malachias 4:5 (Modern Mal 3:23)"`.
   - Third command exits with a non-zero exit code (`1`) and writes an error message to stderr.

### MT-PIPE-05: Douay-Rheims Corpus, Challoner Footnotes & Cross-Reference Integrity
1. Inspect `corpus/works/douay-rheims/manifest.json` and spot-check `OT-21_Psalms.json` (chapter `"22"`, verse `"1"`), `OT-26_Sirach.json` (prologue `"P"`), `OT-29_Lamentations.json` (prologue `"P"`), and `NT-04_John.json` (chapter `"6"`, verse `"54"`).
2. Inspect the 6 standalone division files under `corpus/links/scripture_cross_references_*.json` (`01_pentateuch` through `06_epistles_apocalypse`) and check their file sizes.
3. *(Optional, if local `.cache/` archives are present or network download is intended)* Run:
   ```powershell
   python pipeline/ingest_douay_rheims.py --skip-download
   ```
   Then run `git status --short` to confirm deterministic serialization produces zero diff on `corpus/`.
4. **Expected Result:**
   - `manifest.json` lists `book_count: 73`, `verse_count: 35813`, `footnote_count: 1943`, and `citation_count: 508`.
   - `OT-21_Psalms.json` chapter `"22"` verse `"1"` uses Vulgate numbering (`"The Lord ruleth me: and I shall want nothing."`), `OT-26_Sirach.json` and `OT-29_Lamentations.json` include `"P"` prologue entries, and `NT-04_John.json` chapter `"6"` verse `"54"` includes Bishop Challoner's footnote and parsed `"citations"` pointing to `douay-rheims:John.6.52`, `douay-rheims:John.6.58`, and `douay-rheims:John.6.59`.
   - Each `corpus/links/scripture_cross_references_*.json` file is well below 50 MB (6.83 MB to 11.22 MB), includes `provenance_url` (`https://www.crosswire.org/sword/modules/ModInfo.jsp?modName=TSK`) and `edge_count`, and totals 376,242 verified edges.
   - Re-running `ingest_douay_rheims.py` with cached sources writes identical deterministic UTF-8 JSON with no unintended diffs.

### MT-PIPE-06: Baltimore Catechism No. 3 Corpus, Pre-1931 Restoration & Citations
1. Inspect `corpus/works/baltimore-catechism/manifest.json` and spot-check:
   - `00_Prayers.json` (`baltimore-catechism:P.1` through `P.11`, `L0.Intro`, and `L0.Q1` through `L0.Q125`).
   - `23_On-the-Ends-for-which-the-Holy-Eucharist-was-Instituted.json` (`baltimore-catechism:L23.Q905`) and `35_On-the-First-and-Second-Commandments-of-the-Church.json` (`baltimore-catechism:L35.Q1338`) for pre-1931 Benziger Brothers Eucharistic fast and Lenten discipline wording.
   - `37_On-the-Last-Judgment-and-the-Resurrection-Hell-Purgatory-and-Heaven.json` (`baltimore-catechism:L37.Q1397`) for Scripture citation resolution.
2. *(Optional, if local `.cache/` archives `pg14553.txt` and `pg14554.txt` are present or network download is intended)* Run:
   ```powershell
   python pipeline/ingest_baltimore_catechism.py --skip-download
   ```
   Then run `git status --short` to confirm deterministic serialization produces zero diff on `corpus/`.
3. **Expected Result:**
   - `manifest.json` lists `section_count: 38`, `lesson_count: 37`, `prayer_count: 11`, `intro_count: 12`, `question_count: 1400`, `council_question_count: 421`, `node_count: 1423`, `note_count: 642`, and `citation_count: 90`.
   - `L23.Q905` reflects pre-1931 midnight Eucharistic fast discipline (`"abstaining from midnight from everything which is taken as food or drink"`) and `L35.Q1338` reflects pre-1931 two-ounce/eight-ounce Lenten fast wording, with zero `{T.N.: ...}` or post-1930 `[In 1966 ...]` artifacts.
   - `L37.Q1397` includes parsed `"citations"` pointing to `"target": "douay-rheims:1Cor.2.9"`.
   - Re-running `ingest_baltimore_catechism.py` with cached sources writes identical deterministic UTF-8 JSON with no unintended diffs.

### MT-PIPE-07: Catechism of the Council of Trent (1923) Corpus, Provenance & Citations
1. Inspect `corpus/works/catechism-of-trent/manifest.json` and spot-check:
   - `00_Introductory.json` (`catechism-of-trent:0.1.1`) for clean introductory prose and `chapter_index` structure.
   - `02_Part-2_The-Sacraments.json` (`catechism-of-trent:2.4.25`) for Sacrament of the Eucharist heading/breadcrumb preservation.
   - `03_Part-3_The-Commandments.json` (`catechism-of-trent:3.2.1`) for First Commandment footnotes and resolved `douay-rheims` citations (`douay-rheims:Exod.20.2` through `douay-rheims:Exod.20.6` and `douay-rheims:Ps.94.7`).
   - `04_Part-4_Prayer.json` (`catechism-of-trent:4.10.1`) for the closing Amen chapter coverage.
2. *(Optional, if local `.cache/` archive `catechismofcounc0000jose_chocr.html.gz` is present or network download is intended)* Run:
   ```powershell
   python pipeline/ingest_catechism_of_trent.py --skip-download
   ```
   Then run `git status --short` to confirm deterministic serialization produces zero diff on `corpus/`.
3. **Expected Result:**
   - `manifest.json` lists `division_count: 5`, `chapter_count: 42`, `node_count: 2143`, `footnote_count: 1751`, `citation_count: 1584`, and `primary_sources` pointing to the 1923 First Edition `catechismofcounc0000jose` scan.
   - All spot-checked nodes carry `"id"`, `"breadcrumb"`, clean UTF-8 `"text"` without HTML/USFM artifacts, and valid `"citations"` resolved to `douay-rheims:<OSIS>.<Chapter>.<Verse>`.
   - Re-running `ingest_catechism_of_trent.py` with cached sources writes identical deterministic UTF-8 JSON with no unintended diffs.

### MT-PIPE-08: 1992 Catechism (CCC) Factual Structure, Copyright Guardrail & Citation Index
1. Inspect `corpus/works/catechism-ccc/manifest.json` and spot-check:
   - `prologue.json` (`catechism-ccc:1`) for factual TOC breadcrumb, `"external_url"`, and resolved Scripture citations (`douay-rheims:John.17.3`, `douay-rheims:1Tim.2.3`, `douay-rheims:Acts.4.12`).
   - `part-2.json` (`catechism-ccc:1384`) for `douay-rheims:John.6.54`, `catechism-ccc:2835`, and `"external_url": "https://www.vatican.va/archive/ENG0015/__P42.HTM"`.
   - `part-4.json` (`catechism-ccc:2865`) for complete sequential paragraph coverage through paragraph `2865` (`https://www.vatican.va/archive/ENG0015/__PAE.HTM`).
2. Confirm zero copyrighted prose or cached HTML files exist in Git:
   ```powershell
   git ls-files "*.htm" "*.html" "*.htm.gz" "*.html.gz"
   ```
3. *(Optional, if local `.cache/catechism-ccc/` HTML cache is present or network download is intended)* Run:
   ```powershell
   python pipeline/ingest_catechism_ccc.py --source-dir .cache/catechism-ccc --skip-download
   ```
   Then run `git status --short` to confirm deterministic serialization produces zero diff on `corpus/`.
4. **Expected Result:**
   - `manifest.json` lists `"text_status": "external_copyrighted"`, `division_count: 5`, `paragraph_count: 2865`, `node_count: 2865`, `citation_count: 7435`, `scripture_citation_count: 4277`, and `internal_cross_reference_count: 3158`.
   - `catechism-ccc:1384` resolves `Jn 6:53` to `douay-rheims:John.6.54` and cross-references `catechism-ccc:2835` while linking out to `https://www.vatican.va/archive/ENG0015/__P42.HTM`.
   - Zero nodes or division headers contain prose keys (`text`, `body`, `footnotes`, `notes`, `question`, `answer`, `prose`, `quote`, `content`), and `git ls-files` returns zero tracked HTML files.
   - Re-running `ingest_catechism_ccc.py` with cached sources writes identical deterministic UTF-8 JSON with no unintended diffs.

### MT-PIPE-09: Static Reader Chunk & Bidirectional Backlink Compiler (`pipeline/build_index.py`)
1. From the repository root, run:
   ```powershell
   python pipeline/build_index.py --search-records
   ```
   *(Optionally pass `--output-dir <temp_dir>` to inspect output outside the workspace, or `--pagefind-dir <temp_pagefind_dir>` to inspect public-domain HTML exports.)*
2. Verify Git ignore and source immutability:
   ```powershell
   git status --short
   git check-ignore -v web/public/data/catalog.json
   ```
3. Spot-check the compiled files under `web/public/data/`:
   - `catalog.json` (`stats` and `works`).
   - `chunks/douay-rheims/Ps.22.json` and `chunks/douay-rheims/1Sam.16.json`.
   - `links/douay-rheims/John.6.json` (`backlinks["douay-rheims:John.6.54"]`).
   - `chunks/catechism-ccc/1382-1401.json` (containing `catechism-ccc:1384`) and `search_records.json`.
4. **Expected Result:**
   - Compiler exits with code `0` and reports `4 work(s), 1785 chunk(s), 43580 node(s), 390612 outgoing edge(s), 390612 reverse backlink(s)`.
   - `git status --short` shows zero modifications to `corpus/` and zero untracked files under `web/public/data/`, while `git check-ignore` confirms `web/public/data/` is ignored by `.gitignore`.
   - `chunks/douay-rheims/Ps.22.json` carries `"dual_label": "Psalm 22 (Modern Ps 23)"`, and `chunks/douay-rheims/1Sam.16.json` carries `"dual_label": "1 Kings 16 (Modern 1 Samuel 16)"`.
   - `links/douay-rheims/John.6.json` backlinks on `douay-rheims:John.6.54` include `catechism-of-trent:2.4.97` (with a `snippet`), `catechism-ccc:1384` (with `https://www.vatican.va/archive/ENG0015/__P42.HTM` and zero prose fields), and `douay-rheims:Matt.5.18` (from TSK).
   - All `368` compiled chunks under `chunks/catechism-ccc/` contain zero prose keys (`text`, `body`, `footnotes`, `notes`, `question`, `answer`, `prose`, `quote`, `content`, `snippet`, `preview`), and `search_records.json` contains `39,379` `public_domain` records with zero `catechism-ccc` entries.

---

## Suite 2: Web Reader UI

### MT-WEB-01: Static Data Compilation, Typecheck, Unit Tests & Production Build
1. From the repository root (`C:\Projects\CanonContextus`), install web dependencies (if not already installed) and compile the static reader index:
   ```powershell
   npm --prefix web install
   npm --prefix web run build:data
   ```
2. Run the Vitest suite and TypeScript + Vite production build:
   ```powershell
   npm --prefix web test
   npm --prefix web run build
   ```
3. **Expected Result:**
   - `build:data` writes compiled JSON bundles under gitignored `web/public/data/` (`4 work(s), 1785 chunk(s), 43580 node(s), 390612 outgoing edge(s), 390612 reverse backlink(s)`).
   - `npm --prefix web test` passes all 3 test files (`hashRouter.test.ts`, `dataClient.test.ts`, `App.test.tsx`, 20 tests) with 0 failures.
   - `npm --prefix web run build` (`tsc -b && vite build`) completes with 0 errors and emits static assets under gitignored `web/dist/`.
   - `git status --short` shows zero tracked changes under `web/node_modules/`, `web/public/data/`, or `web/dist/`.

### MT-WEB-02: Empty-Hash Welcome Shelf, Corpus Statistics & Starter Study Chains
1. Start the local reader against compiled `web/public/data/` (`npm --prefix web run dev` or `npm --prefix web run preview`) and open the served root URL (e.g., `http://localhost:4173/` or `http://localhost:5173/`) with an empty URL hash.
2. Inspect the Welcome Shelf statistics, Curated Starter Study Chains, and Wave 1 Library Works cards.
3. **Expected Result:**
   - Header displays `Canon Contextus`, `Browse Library`, `Copy Study Link`, and `Dark Theme` toggle.
   - Live corpus statistics display `4` Catalog Works, `1,785` Reader Chunks, `43,580` Addressable Nodes, and `390,612` Verified Cross-References.
   - All 4 Wave 1 works (`Douay-Rheims Catholic Bible (1899)`, `Baltimore Catechism No. 3 (1885)`, `Catechism of the Council of Trent (1923)`, and `Catechism of the Catholic Church (1992 Citation Index)`) appear with `Public Domain` or `External Citation Index` badges, `Start Reading` / `Browse TOC` buttons, and an external `Vatican.va Index` link (`https://www.vatican.va/archive/ENG0015/_INDEX.HTM`) on `catechism-ccc`.
   - Zero console errors and zero failed network requests appear in browser DevTools.

### MT-WEB-03: Library Header TOC Navigation Drawer & Filtering Across Wave 1 Works
1. Click `Browse Library` in the header to open the `Table of Contents` drawer.
2. In the `Douay-Rheims Catholic Bible (1899)` tab, type `Sirach` in the filter input, expand `Ecclesiasticus (Modern: Sirach)`, and click `Prologue`.
3. Re-open `Browse Library`, switch through `Baltimore Catechism No. 3 (1885)`, `Catechism of the Council of Trent (1923)`, and `Catechism of the Catholic Church (1992 Citation Index)`, filter for a section (e.g., `Eucharist`), and click `+ Add` on `The Sacrament of the Eucharist` in Trent.
4. **Expected Result:**
   - Clicking `Prologue` under Ecclesiasticus closes the drawer, navigates to `#douay-rheims:Sir.P.1`, and displays the prologue verse text cleanly.
   - Switching tabs loads `data/toc/<work>.json` on demand without errors, displays the `External Citation Index` notice in the CCC tab, and clicking `+ Add` appends `catechism-of-trent:2.4.25` to the active study chain (`#douay-rheims:Sir.P.1|catechism-of-trent:2.4.25`).
   - Pressing `Escape` or clicking the backdrop closes the drawer cleanly.

### MT-WEB-04: URL Hash Study-Chain Deep Linking, Chunk Stepping & `REQ-ARCH-03` External Notice
1. Navigate directly to `#douay-rheims:John.6.54|catechism-of-trent:2.4.25|catechism-ccc:1384`.
2. Inspect all 3 rendered cards, then click `Prev` on the `douay-rheims` card, click an inline Scripture citation chip on a card, and use the browser Back button.
3. **Expected Result:**
   - Three cards render side by side on desktop (and stack cleanly without horizontal page overflow on mobile `390x844`):
     - `Douay-Rheims Catholic Bible (1899)` focused on `douay-rheims:John.6.54` with dual label `John 6:54 (Modern Jn 6:53)`.
     - `Catechism of the Council of Trent (1923)` focused on `catechism-of-trent:2.4.25`.
     - `Catechism of the Catholic Church (1992 Citation Index)` focused on `catechism-ccc:1384` displaying the `External Citation Index (REQ-ARCH-03)` notice, breadcrumb, citation chips, and `Read CCC 1384 on Vatican.va` (`https://www.vatican.va/archive/ENG0015/__P42.HTM`), with zero copyrighted prose.
   - Clicking `Prev` steps to `John.5` and updates the URL hash; clicking an inline citation chip opens the cited target in the next card slot; browser Back restores the prior study-chain hash via `hashchange` / `popstate`.

### MT-WEB-05: Warm Parchment Light / Dark Theme Persistence & Copy Study Link
1. Click `Dark Theme` in the header, reload the page, and then click `Parchment Theme`.
2. With a study chain open, click `Copy Study Link` and paste the clipboard value into a text field or new browser tab.
3. **Expected Result:**
   - Switching themes updates `document.documentElement.dataset.theme` (`dark` / `light`) with high-contrast legible typography and persists across page reloads via `localStorage` (`canon-contextus-theme`).
   - `Copy Study Link` displays `Copied Link` confirmation feedback and copies the full canonical URL including the active `#<work>:<local_id>|...` hash.
