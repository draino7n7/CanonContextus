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
3. **Expected Result:** Script exits with code `0` and prints `ALL CORPUS VERIFICATION CHECKS PASSED (5 registered work(s)).`, validating `corpus/catalog.json`, `corpus/works/douay-rheims/` (73 books, clean UTF-8 prose, Challoner footnotes, and citation targets), `corpus/works/baltimore-catechism/` (38 section files, 1,423 canonical nodes, clean UTF-8 prose/notes, and resolved `douay-rheims` citations), `corpus/works/catechism-of-trent/` (5 division files, 42 chapters, 2,143 canonical nodes, 1,751 footnotes, and 1,584 resolved `douay-rheims` citations), `corpus/works/catechism-ccc/` (5 division files, 2,865 factual nodes with zero prose fields, official `vatican.va` deep links, and 7,435 resolved Scripture/CCC citations), `corpus/works/roman-missal/` (7 division files covering Introductory/Calendar, Ordinary of the Mass, Proper of the Season Advent to Pentecost 24, complete Proper of the Saints Winter-Spring slices 1 to 4 with all 143 Masses and 747 nodes, Common of the Saints, and Votive Masses and Masses for the Dead, 367 `mass_id` sections, 3,054 bilingual/introductory nodes, and 1,438 resolved `douay-rheims` and internal citations), `corpus/versification/books.json` (73 books: 46 OT + 27 NT), `corpus/versification/vulgate_modern_map.json` (150 Psalms + `book_rules`), the 6 standalone `corpus/links/scripture_cross_references_*.json` files (376,242 verified edges under 50 MB each), and `documents/references.md`.

### MT-PIPE-02: Python Unit Test Discovery
1. From the repository root, run:
   ```powershell
   python -m unittest discover -s pipeline -p "test_*.py" -v
   ```
2. **Expected Result:** All `160` test cases across `test_verify_corpus.py`, `test_versification.py`, `test_citations.py`, `test_douay_rheims.py`, `test_baltimore_catechism.py`, `test_catechism_of_trent.py`, `test_catechism_ccc.py`, `test_roman_missal.py`, `test_missal_aligner.py`, `test_missal_page_helper.py`, `test_build_index.py`, and `test_verify_dist.py` report `ok` with `0` failures (with `test_sancti_ingest_is_idempotent_against_the_committed_file` skipped cleanly if `.cache/roman-missal` scan cache is not present) and exit code `0`, confirming that cryptic short work codes are rejected, `external_copyrighted` nodes cannot store prose keys (`text`, `body`, `footnotes`, `notes`, `question`, `answer`, `prose`, `quote`, `content`) or duplicate IDs, public-domain node works validate canonical IDs, citations, optional bilingual liturgical fields (`latin_text`, `latin_incipit`, `rubrics`), and node-level `poetry`/`stanza_start` flow flags, `douay-rheims` verse flow flags (`paragraph_start`, `poetry`, `stanza_start`) reject non-boolean/un-omitted `false`/mutually conflicting values, `documents/references.md` enforces `https://` URL hygiene, malformed versification/link schemas and broken targets/raw markup are rejected, all 73-book lookups and Vulgate/Modern conversions round-trip accurately (including `Exod 40` and `Zech 1-2`), the citation parser handles Roman numerals, carry-overs, sub-verses, Arabic comma lists, `ff.`/`f.` markers, English chapter-boundary fallbacks, prose false-positive avoidance (including `"Sir, I..."` dialogue), CLI entry points work as specified, all 5 registered works (`douay-rheims` plus TSK cross-references, `baltimore-catechism`, `catechism-of-trent`, `catechism-ccc`, and `roman-missal` `intro`, `ordo`, `tempora`, `sancti`, `commune`, and `votive`) pass full integrity checks (including zero `"placeholder"` or `"not a verified transcription"` notes across `roman-missal`, IIIF page-verified Dec/Jan/Feb/Mar/Apr/May/Jun Sanctoral regressions including `sancti.02_02_purification_bvm`, `sancti.02_22_st_peters_chair_at_antioch`, `sancti.02_24_st_matthias`, `sancti.03_18_st_gabriel`, `sancti.03_19_st_joseph`, `sancti.03_25_annunciation`, `sancti.03_27_st_john_damascene`, `sancti.03_28_st_john_of_capistran`, `sancti.04_11_st_leo_i`, `sancti.04_14_st_justin`, `sancti.04_17_st_anicetus`, `sancti.04_22_sts_soter_and_caius`, `sancti.04_23_st_george`, `sancti.04_25_st_mark`, `sancti.04_28_st_paul_of_the_cross`, `sancti.04_30_st_catherine_of_sienna`, `sancti.05_01_sts_philip_and_james`, `sancti.05_02_st_athanasius`, `sancti.05_03_finding_of_holy_cross`, `sancti.05_06_st_john_before_latin_gate`, `sancti.05_12_sts_nereus_achilleus_domitilla_pancras`, `sancti.05_24_our_lady_help_of_christians`, `sancti.05_27_st_bede`, `sancti.05_28_st_augustine_of_canterbury`, `sancti.06_04_st_francis_caracciolo`, `sancti.06_05_st_boniface_of_mainz`, `sancti.06_11_st_barnabas`, `sancti.06_14_st_basil_the_great`, `sancti.06_18_sts_marcus_and_marcellianus`, `sancti.06_21_st_aloysius_gonzaga`, `sancti.06_23_vigil_of_st_john_the_baptist`, `sancti.06_24_nativity_of_st_john_the_baptist`, `sancti.06_28_st_leo_ii`, `sancti.06_28_vigil_of_sts_peter_and_paul`, `sancti.06_29_sts_peter_and_paul`, and `sancti.06_30_commem_of_st_paul`, and Issue #65 drop-cap, inline-bleed, and `commune.virgin_not_martyr_2.gospel` page-reference regressions), `pipeline/missal_hocr.py`, `pipeline/missal_tempora_parser.py`, `pipeline/missal_commune_votive_parser.py`, and `pipeline/ingest_roman_missal.py` accurately separate two-column Latin/English zones, preserve high body lines, extract calendar half-columns, de-hyphenate wrapped lines, reject post-1930 or CCEL/ThML headers, enforce zero embedded headers and strict default `run_ocr_audit` (`strict_dropcaps=True`) checks, and pass all Issue #39 Temporal, Issue #41 Common/Votive/Requiem, Issue #59 February Sancti, Issue #56 March Sancti, Issue #60 April Sancti, Issue #57 May Sancti, Issue #61 June Sancti / full 143-Mass Winter-Spring completion, and Issue #65 drop-cap/OCR spot-checks, `pipeline/missal_page_helper.py` accurately maps 0-based `chocr` leaves to 1-based IIIF URLs (`L483 -> $484`, `L486 -> $487`), resolves Sanctoral slices and months, fails gracefully when `tesseract` is missing, and flags missing drop-caps, inline drop-cap bleed, `page 8xx` body rubric typos, reconstruction notes, `repeated-word` / `prefix-duplication` / `period-lowercase` / `comma-missing-space` / `broken-hyphen-space` / `period-capital-missing-space` / `boundary-duplication` / `mid-sentence-80` / `invalid-hyphen` OCR glitches (scoping punctuation/repetition/boundary checks to `sancti` by default unless `include_earlier_ocr_glitches=True`), and Washbourne 1910 OCR substitutions offline using mocks/fixtures, the static index compiler (`pipeline/build_index.py`) produces deterministic, copyright-compliant chunks, routes, versification bundles, search records, Pagefind HTML, and bidirectional backlinks across all 5 works (forwarding `douay-rheims` flow flags and compiling `roman-missal` `mass_id` chunks with parallel `latin_text`), and `pipeline/verify_dist.py` plus `.github/workflows/deploy.yml` and `.github/workflows/verify.yml` enforce `REQ-ARCH-03` hygiene, custom-domain assets, and Git SHA-256 compatibility.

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

### MT-PIPE-05: Douay-Rheims Corpus, Challoner Footnotes, Flow Metadata & Cross-Reference Integrity
1. Inspect `corpus/works/douay-rheims/manifest.json` and spot-check `OT-01_Genesis.json` (ch. `"1"`), `OT-17_Tobit.json` (ch. `"1"`), `OT-20_Job.json` (ch. `"1"`, `"3"`, `"42"`), `OT-21_Psalms.json` (ch. `"22"` v. `"1"`, ch. `"118"`), `OT-24_Song-of-Songs.json` (ch. `"1"`), `OT-26_Sirach.json` (prologue `"P"` and ch. `"1"`), `OT-29_Lamentations.json` (prologue `"P"` and ch. `"3"`), `OT-45_1-Maccabees.json` (ch. `"1"`), and `NT-04_John.json` (ch. `"6"`, v. `"54"`).
2. Inspect the 6 standalone division files under `corpus/links/scripture_cross_references_*.json` (`01_pentateuch` through `06_epistles_apocalypse`) and check their file sizes.
3. *(Optional, if local `.cache/` archives are present or network download is intended)* Run:
   ```powershell
   python pipeline/ingest_douay_rheims.py --skip-download
   ```
   Then run `git status --short` to confirm deterministic serialization produces zero diff on `corpus/`.
4. **Expected Result:**
   - `manifest.json` lists `book_count: 73`, `verse_count: 35813`, `footnote_count: 1943`, and `citation_count: 508`.
   - `OT-21_Psalms.json` chapter `"22"` verse `"1"` uses Vulgate numbering (`"The Lord ruleth me: and I shall want nothing."`) with `"poetry": true` and `"stanza_start": true`; Psalm `118` carries `22` `"stanza_start": true` openings (`1, 9, ..., 169`); `Song.1`, `Sir.1`, and `Lam.3` carry `"poetry": true` and `"stanza_start": true` (including `Lam.3` 3-verse acrostics), while `Sir.P`, `Lam.P`, `Job.1`, `Job.2`, and `Job.42:7` onward carry prose `"paragraph_start": true` without `"poetry"` (transitioning from poetic `Job.3:1..42:6` back to prose at `Job.42:7`).
   - Long prose chapters (`Gen.1`, `John.6`, `Tob.1`, `1Macc.1`) contain multiple deterministic `"paragraph_start": true` breaks strictly at sentence boundaries, and `NT-04_John.json` chapter `"6"` verse `"54"` includes Bishop Challoner's footnote and parsed `"citations"` pointing to `douay-rheims:John.6.52`, `douay-rheims:John.6.58`, and `douay-rheims:John.6.59`. Across all 73 books, `5,218` `paragraph_start`, `6,770` `poetry`, and `940` `stanza_start` flags are present (omitted when `false`) with zero changes to verse text.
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
   - `chunks/douay-rheims/Ps.22.json`, `Ps.118.json`, `Job.42.json`, `Sir.P.json`, `Gen.1.json`, `John.6.json`, `Tob.1.json`, `1Macc.1.json`, and `chunks/douay-rheims/1Sam.16.json`.
   - `links/douay-rheims/John.6.json` (`backlinks["douay-rheims:John.6.54"]`).
   - `chunks/catechism-ccc/1382-1401.json` (containing `catechism-ccc:1384`), `chunks/roman-missal/ordo.canon.json`, and `search_records.json`.
4. **Expected Result:**
   - Compiler exits with code `0` and reports `5 work(s), 2152 chunk(s), 46634 node(s), 396004 outgoing edge(s), 396004 reverse backlink(s)` (up from the Wave 1 baseline of `4 work(s), 1785 chunk(s), 43580 node(s), 390612 outgoing edge(s)`).
   - `git status --short` shows zero modifications to `corpus/` and zero untracked files under `web/public/data/`, while `git check-ignore` confirms `web/public/data/` is ignored by `.gitignore`.
   - `chunks/douay-rheims/Ps.22.json` carries `"dual_label": "Psalm 22 (Modern Ps 23)"` plus `"poetry": true` and `"stanza_start": true` on verse `1`, `Ps.118.json` preserves all 22 acrostic `"stanza_start": true` verses, `Job.42.json` switches from `"poetry": true` (`1..6`) to `"paragraph_start": true` prose at verse `7`, `Sir.P.json`, `Gen.1.json`, `John.6.json`, `Tob.1.json`, and `1Macc.1.json` preserve `"paragraph_start": true` breaks (with `false` flags omitted), and `chunks/douay-rheims/1Sam.16.json` carries `"dual_label": "1 Kings 16 (Modern 1 Samuel 16)"`.
   - `links/douay-rheims/John.6.json` backlinks on `douay-rheims:John.6.54` include `catechism-of-trent:2.4.97` (with a `snippet`), `catechism-ccc:1384` (with `https://www.vatican.va/archive/ENG0015/__P42.HTM` and zero prose fields), and `douay-rheims:Matt.5.18` (from TSK). `chunks/roman-missal/ordo.canon.json` and Temporal/Common/Votive chunks (such as `chunks/roman-missal/corpus_christi.json`, `chunks/roman-missal/commune.doctors.json`, and `chunks/roman-missal/votive.requiem.json`) preserve parallel `latin_text`, English `text`, `rubrics`, and `latin_incipit`.
   - All `368` compiled chunks under `chunks/catechism-ccc/` contain zero prose keys (`text`, `body`, `footnotes`, `notes`, `question`, `answer`, `prose`, `quote`, `content`, `snippet`, `preview`), and `search_records.json` contains `42,433` `public_domain` records (`39,379` Wave 1 + `3,054` `roman-missal` records) with zero `catechism-ccc` entries.

### MT-PIPE-10: Production Dist Artifact & Copyright Hygiene Verifier (`pipeline/verify_dist.py`)
1. Ensure `npm --prefix web run build:search` and `npm --prefix web run build` have been run from the repository root (`C:\Projects\CanonContextus`).
2. Run:
   ```powershell
   python pipeline/verify_dist.py --dist-dir web/dist --pagefind-dir web/.pagefind-src
   ```
3. **Expected Result:**
   - Script exits with code `0` and prints `ALL DIST & COPYRIGHT HYGIENE CHECKS PASSED`.
   - `web/dist/CNAME` (`canoncontextus.org`, UTF-8 without BOM), `web/dist/.nojekyll`, `web/dist/favicon.svg`, `web/dist/index.html` (`<link rel="canonical" href="https://canoncontextus.org/" />` and `og:url`), compiled `web/dist/data/` manifests (`catalog.json`, `toc.json`, `routes.json`, `versification.json`), and `web/dist/pagefind/pagefind.js` plus `pagefind-entry.json` are all verified present and non-corrupted.
   - Zero `.pagefind-src` files appear under `web/dist/`, and zero `catechism-ccc` prose keys or HTML files appear anywhere in `web/dist/` or `web/.pagefind-src/`.

### MT-PIPE-11: Roman Missal (1913/1920 Westminster Edition) Introductory, Calendar, Ordinary, Proper of the Season, Common & Votive Ingestion (`pipeline/missal_hocr.py`, `pipeline/missal_tempora_parser.py`, `pipeline/missal_commune_votive_parser.py`, `pipeline/ingest_roman_missal.py`)
1. Inspect `corpus/works/roman-missal/manifest.json` and spot-check:
   - `00_Introductory-and-Calendar.json` (`roman-missal:intro.front_matter.title_and_imprimatur`, `roman-missal:intro.notes.note_01_celebration_of_mass` through `roman-missal:intro.notes.note_11_votive_masses`, `roman-missal:intro.precedence.clashing_table_and_key`, `roman-missal:intro.movable_feasts.computation_and_archival_note`, and `roman-missal:intro.calendar.01_january` through `12_december` plus `13_regional_and_clergy_appendices`).
   - `01_Ordinary-of-the-Mass.json` (`roman-missal:ordo.asperges.01_asperges_me`, `roman-missal:ordo.preparatory.01_prayers_at_foot_of_altar`, `04_gloria_in_excelsis`, `07_nicene_creed`, `roman-missal:ordo.offertory.06_additional_secrets`, `roman-missal:ordo.prefaces.12_st_joseph`, `13_requiem`, `14_sanctus`, `roman-missal:ordo.canon.01_te_igitur_and_memento_living`, `04_consecration`, `roman-missal:ordo.communion.01_pater_noster_libera_and_pax`, `03_priests_and_laitys_communion`, `roman-missal:ordo.concluding.03_last_gospel`, and `roman-missal:ordo.concluding.05_thanksgiving_after_mass` opening `Ps. 150. O PRAISE the Lord in His holy places:`).
   - `02_Proper-of-the-Season-Advent-to-Holy-Saturday.json` (`roman-missal:advent_1.epistle` -> `douay-rheims:Rom.13.11`, `roman-missal:advent_2.secret` with `by the prayers`, `roman-missal:christmas_vigil.collect` opening `O GOD, who gladdenest us`, `christmas_midnight`, `christmas_dawn`, `christmas_day.gospel` -> `douay-rheims:John.1.1`, `epiphany`, `roman-missal:quinquagesima.collect` opening `DO Thou, we beseech Thee, O Lord, graciously hear our prayers;`, `passion_sunday`, `palm_sunday`, `good_friday.prophecy_01` -> `douay-rheims:Hos.6.1`, `holy_saturday`).
   - `03_Proper-of-the-Season-Easter-to-Pentecost-24.json` (`easter_sunday` including `easter_sunday.collect` opening `O GOD, Who on this day,`, `easter_sunday.secret`, and 4 *Victimae paschali* stanzas, `ascension.preface` -> `roman-missal:ordo.prefaces.08_ascension`, `pentecost` including *Veni Sancte Spiritus* and `pentecost.preface` -> `ordo.canon.02_communicantes` & `ordo.canon.03_hanc_igitur_and_quam_oblationem`, `trinity_sunday`, `corpus_christi` including 13 *Lauda Sion* stanzas, `1Cor.11.23`, and `John.6.56`, `sacred_heart_of_jesus`, `roman-missal:pentecost_18.secret` opening `O GOD, Who, by means of our communion with Thee`, and `pentecost_24` with cleanly separated `intro` and `introit` and accurate internal cross-references).
   - `06_Common-of-the-Saints.json` (`commune.bvm_advent` through `commune.bvm_pentecost_to_advent` for all 5 seasonal Saturday Masses of the BVM, `commune.one_martyr_bishop_1.introit` *Statuit*, `commune.confessor_bishop_2.introit` *Sacerdotes tui*, `commune.doctors.introit` *In medio*, `commune.confessor_not_bishop_1.introit` *Os justi*, `commune.confessor_not_bishop_2.introit` *Justus ut palma*, `commune.abbots.introit`, `commune.virgin_martyr_1.introit` *Loquebar*, `commune.virgin_martyr_2.introit` *Me exspectaverunt*, `commune.virgin_not_martyr_1.introit` *Dilexisti*, `commune.virgin_not_martyr_2.introit` *Vultum tuum* and `.gospel` (`Gospel: Matt. 13, page 342.` -> `roman-missal:commune.virgin_martyr_2.gospel`), `commune.holy_woman_not_martyr.introit` *Cognovi*, and `commune.dedication_of_church.introit` *Terribilis*).
   - `07_Votive-Masses-and-Masses-for-the-Dead.json` (`votive.sacred_heart.intro`, `votive.peace.postcommunion` -> `roman-missal:ordo.concluding.01_ablutions_and_additional_postcommunions`, `votive.order_of_marriage`, `votive.nuptial_mass.introit` *Pro Sponsis*, `votive.occasional_prayers` 1 to 10, `votive.requiem.sequence_01` through `19` *Dies irae* stanzas, `votive.requiem.epistle_1` -> `douay-rheims:1Cor.15.51`, `epistle_2` -> `douay-rheims:1Thess.4.12`, `lesson_3` -> `douay-rheims:2Macc.12.43`, `lesson_4` -> `douay-rheims:Rev.14.13`, `gospel_1` -> `douay-rheims:John.5.25`, `gospel_2` -> `douay-rheims:John.11.21`, `gospel_3` -> `douay-rheims:John.6.37`, `gospel_4` -> `douay-rheims:John.6.51`, `votive.absolution_for_the_dead`, and `votive.all_souls_day`).
2. *(Optional, if local `.cache/` archive `romanmissaladapt00unknuoft_chocr.html.gz` is present or network download is intended)* Run:
   ```powershell
   python pipeline/ingest_roman_missal.py --source-dir .cache --skip-download --audit-ocr
   ```
   Then regenerate with the full default division list (never a `--divisions` subset, which rewrites the manifest and catalog for only those divisions) and run `git status --short` to confirm deterministic serialization produces zero diff on `corpus/`.
3. **Expected Result:**
   - `manifest.json` lists `"work": "roman-missal"`, `"work_title": "The Roman Missal (1913/1920 Westminster Edition)"`, `"text_status": "public_domain"`, `"language": "la-en"`, `"citation_scheme": "vulgate"`, `division_count: 7`, `mass_count: 367`, `node_count: 3054`, `citation_count: 1438`, and `primary_sources` pointing to the pre-1931 `romanmissaladapt00unknuoft` Internet Archive scan.
   - `00_Introductory-and-Calendar.json` contains `31` nodes across `5` `mass_id` chunks (including all 11 Notes & Directions, the Clashing Feast Precedence Table, the archival note on missing physical leaf `pp. xviii-xix`, and all 12 calendar months plus regional/religious appendices).
   - `01_Ordinary-of-the-Mass.json` contains `47` nodes across `7` `mass_id` chunks with parallel `latin_text`, English `text`, `rubrics`, and `latin_incipit`, all 13 numbered prayers in Additional Collects/Secrets/Post-Communions, the 1919 Benedict XV St. Joseph and Requiem Prefaces, and resolved Vulgate Scripture citations (including `Ps.42`, `Isa.6`, `Matt.8`, and `John.1.1-14` for the Last Gospel).
   - `02_Proper-of-the-Season-Advent-to-Holy-Saturday.json` (`944` nodes across `91` `mass_id` chunks) and `03_Proper-of-the-Season-Easter-to-Pentecost-24.json` (`587` nodes across `55` `mass_id` chunks) preserve full liturgical part structure with zero unsplit embedded headers, `poetry: true` / `stanza_start: true` on Sequence stanzas, accurate `douay-rheims` Scripture citations, and accurate internal `roman-missal` cross-references (distinguishing main-book pages from `Supplement` / `S.` pages).
   - `04_Proper-of-the-Saints-Winter-Spring.json` (`division: "sancti"`, complete with `143` `mass_id` chunks and `747` nodes across slice 1 Nov 29 to Dec 21, slice 2 Jan 11 to Feb 24, slice 3 Mar 4 to Apr 30, and slice 4 May 1 to Jun 30, verified verbatim against IIIF page images `L475` to `L569` / `$476` to `$570` skipping `$517`/`$518` tipped-in p. `416A`/`B`): verify zero `"reconstructed"` or `"placeholder"` notes across all nodes and unique `mass_id` values across all 143 Masses, and spot-check `sancti.12_08_immaculate_conception.introit` (*Gaudens gaudebo*), `.lesson` (Prov. 8), `.gospel` (Luke 1), `sancti.11_30_st_andrew.postcommunion` (single merged prayer), `sancti.12_11_st_damasus.offertory` (`Inveni David, page 325.` -> `commune.confessor_bishop_1.offertory`) and `.secret` (`May the offering &c., page 345.` -> `commune.virgin_not_martyr_1.secret`), `sancti.12_21_st_thomas` (`fellow-citizens with the Saints` in Eph. 2, no `Alleluia` in Communion, `Dec. 24 to 31. See pages 48 to 67.` and `Jan. 1 to 10. See pages 68 to 72.` in Post-Communion rubrics), `sancti.01_15_st_paul_first_hermit.collect` (`Collect, O God, Who year by year &c., with the corresponding Secret and P. Com., page 332.`) plus `.commemoration_collect` (`Commemoration of St. Maurus, Abbot.`, `From the Mass, page 337; but Secret, Grant us, page 336.`), `sancti.01_16_st_marcellus.gospel` (`Gospel, Matt. 16. If any man will come, page 302.`) and `.postcommunion` (`with sacred Gifts ... by his intercession whose`), `sancti.01_17_st_antony.mass_reference` (`Mass, Os Justi, page 337; but with Gospel, Luke 12, page 331.` resolving `douay-rheims:Luke.12`, `commune.abbots.introit`, and `commune.confessor_not_bishop_1.gospel`), `sancti.01_18_st_peters_chair_at_rome.gospel` (forward link activated to `roman-missal:sancti.06_29_sts_peter_and_paul.gospel`), `sancti.01_23_espousal_bvm.mass_reference` (forward link activated to `roman-missal:sancti.03_19_st_joseph.collect`), `sancti.02_02_purification_bvm` (Candlemas blessing prayers `blessing_intro` and `blessing_prayer_01`..`05`, distribution antiphons/canticle, procession antiphons/responsory, Mass `.lesson` `Mal. 3:1-4`, `.gospel` `Luke 2:22-32`, `.secret` `do Thou expend upon us`, `.preface` -> `ordo.prefaces.03_nativity`, `.postcommunion` `restored nature, both a present`), `sancti.02_12_seven_holy_founders` (`.lesson` forward link to `sancti.06_05_st_boniface_of_mainz.introit` and `.secret` `we may serve Thee with free minds, and be inflamed with the love of the most Sorrowing Virgin Mother of Thy Son.`), `sancti.02_22_st_peters_chair_at_antioch.mass_reference` (linking to `sancti.01_18_st_peters_chair_at_rome.introit`), `sancti.02_24_st_matthias` (`.lesson` `Acts 1:15-26`, `.preface` -> `ordo.prefaces.11_apostles`, and `.introit` regional Appendix notes `607a` and `616a`), `sancti.03_18_st_gabriel` (`feast_date: "03-18"` alongside `sancti.03_18_st_cyril_of_jerusalem`, `.lesson` `Dan. 9:21-26` with `to shew it unto thee` and `and everlasting justice may be brought,`, and Cyril `.gospel` forward link to `sancti.05_02_st_athanasius.gospel`), `sancti.03_19_st_joseph` (`.introit` *JUSTUS ut palma* and Mar. 20 St. Cuthbert regional note, `.alleluia` `Alleluia, allel. The Lord loved him`, `.gospel` `p. 49` reference link to `christmas_vigil.gospel`, `.offertory` `Veritas mea`, `.communion` `Joseph, fili David`), `sancti.03_25_annunciation` (`.introit` *VULTUM tuum*, `.mass_reference` -> `commune.bvm_advent`, `.gradual` `Propter veritatem et mansuetudinem et justitiam:`, `.alleluia` `Ave Maria` before `Virga Jesse`), `sancti.03_27_st_john_damascene.gospel` (`Luke 6:6-11` with `and talked one with another,`), `sancti.03_28_st_john_of_capistran` (`.lesson` `douay-rheims:Wis.10` cue and `.gospel` `Luke 9:1-6` with `And into whatsoever house ye shall enter, there abide, and depart not from thence.`), `sancti.04_11_st_leo_i` (`Sacerdotes, page 326` -> `commune.confessor_bishop_2.collect`, `Inveni David, p. 325` -> `commune.confessor_bishop_1.offertory`, `Beatus servus, p. 327` -> `commune.confessor_bishop_2.communion`, and `.gospel` forward link activated to `sancti.06_29_sts_peter_and_paul.gospel`), `sancti.04_14_st_justin` (`.epistle` forward link to `sancti.04_28_st_paul_of_the_cross.epistle`), `sancti.04_17_st_anicetus` (`607b` Appendix rubric and `p. 192` -> `easter_3.gospel`), `sancti.04_22_sts_soter_and_caius` (`douay-rheims:Rev.19`), `sancti.04_23_st_george` (`commune.one_martyr_easter.introit`, `commune.one_martyr_not_bishop_2.epistle`, and Octave of St. George rubric on `.postcommunion`), `sancti.04_25_st_mark` (`roman_station: "St. Peter's"`, `rogation_days.intro`, `douay-rheims:Ezek.1`, `douay-rheims:Luke.10`, and `.preface` -> `ordo.prefaces.11_apostles`), `sancti.04_28_st_paul_of_the_cross` (`.epistle` non-contiguous `1Cor. 1:17-25, 30` omitting vv. 26 to 29 while preserving `The next sentence is only added on the Feast of St. Justin, April 14.`), `sancti.04_30_st_catherine_of_sienna` (`Sienna` title and `.mass_reference` -> `sancti.04_23_st_george.mass_reference`), `sancti.05_01_sts_philip_and_james` (`.gospel` `John 14:1-13` with `show us the Father` and `.preface` -> `ordo.prefaces.11_apostles`), `sancti.05_02_st_athanasius` (`.epistle` `2Cor. 4:5-14` and `.gospel` `Matt. 10:23-28`), `sancti.05_03_finding_of_holy_cross` (`.introit` `by Whom we are saved.`, `.epistle` -> `palm_sunday.epistle`, `.gospel` `John 3:1-15` with `Marvel not, that I said to thee, Ye must be born again.`, `.preface` -> `ordo.prefaces.06_holy_cross`, and `.commemoration_postcommunion` Sts. Alexander &c. links), `sancti.05_06_st_john_before_latin_gate` (`.mass_reference` -> `st_john_evangelist.intro` and `.alleluia` `and flower for ever`), `sancti.05_12_sts_nereus_achilleus_domitilla_pancras` (`Achilles` spelling and `.postcommunion` links to `pentecost_20.gospel`, `commune.many_martyrs_supplements.offertory_1`, and `communion_2`), `sancti.05_24_our_lady_help_of_christians` (`.mass_reference` linking all 4 `commune.bvm_pentecost_to_advent` Help of Christians nodes plus `commune.bvm_easter_to_pentecost.alleluia`), `sancti.05_27_st_bede` (`.commemoration_collect` suppressing false `douay-rheims:John.1` match on `St. John I., Pope`), `sancti.05_28_st_augustine_of_canterbury` (`.mass_reference` -> `commune.confessor_bishop_2.introit`, `.epistle` `1Thess. 2:2-9` with `So being desirous of you`, `.secret` `thy`, and `.postcommunion` `It`), `sancti.06_11_st_barnabas` (`.lesson` non-contiguous `Acts 11:21-26; 13:1-3`), `sancti.06_14_st_basil_the_great.mass_reference` (`Comm. Fidelis. p. 321.` resolving to `commune.confessor_bishop_1.communion`), `sancti.06_24_nativity_of_st_john_the_baptist` (`.lesson` non-contiguous `Isa. 49:1-3, 5-7`, `.gospel` `Luke 1:57-68`, and `.offertory` `sicut cedrus quae in Libano est, multiplicabitur.`), `sancti.06_28_st_leo_ii` and `sancti.06_28_vigil_of_sts_peter_and_paul` (two distinct Masses sharing `feast_date: "06-28"` with unique `mass_id` values and English-only Vigil chants), `sancti.06_29_sts_peter_and_paul` (`.lesson` `Acts 12:1-11`, `.gospel` `Matt. 16:13-19`, Octave and St. Peter's Chains `alleluia`/`alleluia_02`), and `sancti.06_30_commem_of_st_paul` (cross-references to Jan. 18, Jan. 25, June 11, and June 24).
   - `06_Common-of-the-Saints.json` (`384` nodes across `34` `mass_id` chunks) and `07_Votive-Masses-and-Masses-for-the-Dead.json` (`314` nodes across `32` `mass_id` chunks) preserve all canonical Common formulars and `latin_incipit` keys, all 5 BVM Saturday Masses, Votive Masses, Occasional Prayers 1 to 10, Order of Marriage and Nuptial Mass, Requiem Mass with 19 bilingual `poetry: true` / `stanza_start: true` *Dies irae* stanzas and cleanly split post-Sequence Gospels/Offertory/Secrets/Communion/Post-Communions, Absolution for the Dead, and All Souls' Day rubrics.
   - `ingest_roman_missal.py --audit-ocr` reports `OCR audit hits: 0`, `verify_pre1931_source_header` rejects simulated post-1930 or CCEL/ThML headers in `test_roman_missal.py`, and re-running against cached sources produces zero diff on `corpus/`.

### MT-PIPE-12: Roman Missal IIIF Page Helper, Tesseract Runner & Strict Drop-Cap Auditor (`pipeline/missal_page_helper.py`, `pipeline/ingest_roman_missal.py`)
1. From the repository root, run the strict corpus division auditor, the optional earlier-division OCR-glitch backlog check, and JSON report check:
   ```powershell
   python pipeline/missal_page_helper.py --audit-divisions --max-hits 0 --fail-on-hits
   python pipeline/missal_page_helper.py --audit-divisions --json
   python pipeline/missal_page_helper.py --audit-divisions --include-earlier-ocr-glitches --json
   ```
2. Verify offline IIIF leaf cache error reporting (assuming `.cache/roman-missal/pages/leaf_0483.jpg` is absent):
   ```powershell
   python pipeline/missal_page_helper.py --leaves 483 --skip-download --no-chocr
   ```
3. *(Optional, if local `.cache/roman-missal` chOCR archive is present)* Verify default strict OCR auditing (with `--strict-dropcaps` retained as a compatible flag):
   ```powershell
   python pipeline/ingest_roman_missal.py --cache-dir .cache/roman-missal --skip-download --audit-ocr
   ```
4. **Expected Result:**
   - `--audit-divisions --max-hits 0 --fail-on-hits` exits with code `0` and prints `Strict structural audit hits: 0` across all 7 divisions (`intro`, `ordo`, `tempora` early/late, `sancti_winter_spring`, `commune`, and `votive`), and `--json` emits valid JSON with `"strict_hit_count": 0` and empty `"strict_hits"` (including `mid-sentence-80` and lexicon-verified `invalid-hyphen` across all 7 divisions plus `repeated-word`, `prefix-duplication`, `period-lowercase`, `comma-missing-space`, `broken-hyphen-space`, `period-capital-missing-space`, and `boundary-duplication` on `sancti` by default; passing `--include-earlier-ocr-glitches` surfaces the opt-in earlier-division backlog for follow-up cleanup).
   - `--leaves 483 --skip-download --no-chocr` exits with code `1` and reports the missing local path plus the 1-based IIIF source URL `https://iiif.archive.org/iiif/romanmissaladapt00unknuoft$484/full/full/0/default.jpg`.
   - Default `ingest_roman_missal.py --skip-download --audit-ocr` enforces `missing-dropcap`, `inline-dropcap-bleed`, `inline-stray-letter`, `body-page-8xx`, `reconstruction-note`, `mid-sentence-80`, `invalid-hyphen`, and Sanctoral `repeated-word` / `prefix-duplication` / `period-lowercase` / `comma-missing-space` / `broken-hyphen-space` / `period-capital-missing-space` / `boundary-duplication` checks by default (`strict_dropcaps=True`) and reports `OCR audit hits: 0` with zero git diff on `corpus/`.

---

## Suite 2: Web Reader UI

> [!NOTE]
> For PRs and manual UI passes touching `web/` UI, CSS/theme tokens, components, or renderers, run the standardized visual inspection matrix from [`documents/resolving_issues.md`](resolving_issues.md) and [`documents/reviewing_and_merging_prs.md`](reviewing_and_merging_prs.md): inspect both **Warm Parchment Light (`[data-theme="light"]`)** and **Dark (`[data-theme="dark"]`)** themes across **Desktop (`1440x900`)** and **Mobile (`390x844`)** viewports on the Welcome Shelf (`/`), a representative multi-work Card Deck (`/#douay-rheims:John.6.54|catechism-of-trent:2.4.25|baltimore-catechism:L23.Q905|catechism-ccc:1384`), and any changed UI elements, confirming pleasing color harmony, high contrast, zero mobile horizontal overflow (`documentElement.scrollWidth <= window.innerWidth`), and zero console or network errors.

### MT-WEB-01: Static Data Compilation, Search Indexing, Unit Tests & Production Build
1. From the repository root (`C:\Projects\CanonContextus`), install web dependencies (if not already installed) and compile the static reader index and Pagefind search bundle:
   ```powershell
   npm --prefix web install
   npm --prefix web run build:search
   ```
2. Run typecheck, the Vitest suite, and TypeScript + Vite production build:
   ```powershell
   npm --prefix web run typecheck
   npm --prefix web test
   npm --prefix web run build
   ```
3. **Expected Result:**
   - `build:search` compiles static JSON bundles under gitignored `web/public/data/` (`5 work(s), 2152 chunk(s), 46634 node(s), 396004 outgoing edge(s), 396004 reverse backlink(s)`) and Pagefind shards under gitignored `web/public/pagefind/` (`1,784` public-domain chunk pages indexed, `0` `catechism-ccc` pages).
   - `npm --prefix web run typecheck` exits with `0` errors.
   - `npm --prefix web test` passes all 17 test files (`hashRouter.test.ts`, `themeTokens.test.ts`, `dataClient.test.ts`, `citationJump.test.ts`, `pagefindClient.test.ts`, `readerMode.test.ts`, `readerSettings.test.ts`, `versificationNote.test.ts`, `LibraryFooter.test.tsx`, `vite.config.test.ts`, `App.test.tsx`, `CardDeck.test.tsx`, `ReadModeShell.test.tsx`, `ReadModeReader.test.tsx`, `WorkRenderers.test.tsx`, `LinkDrawer.test.tsx`, `JumpSearchBar.test.tsx`, 91 tests) with 0 failures.
   - `npm --prefix web run build` (`tsc -b && vite build`) completes with 0 errors and emits static assets under gitignored `web/dist/`.
   - `git status --short` shows zero tracked changes under `web/node_modules/`, `web/public/data/`, `web/public/pagefind/`, `web/.pagefind-src/`, `.pagefind-src/`, or `web/dist/`.

### MT-WEB-02: Viewport-Aware Read/Study Defaults, Empty-Hash Welcome Shelf, Library Bookshelf & Footer Release Indicator
1. Start the local reader against compiled `web/public/data/` (`npm --prefix web run dev` or `npm --prefix web run preview`), clear `localStorage`, and open the served root URL (e.g., `http://localhost:4173/` or `http://localhost:5173/`) with an empty URL hash across both **Warm Parchment Light (`[data-theme="light"]`)** and **Dark (`[data-theme="dark"]`)** themes on **Desktop (`1440x900`)** and **Mobile (`390x844`)** viewports.
2. On Desktop (`1440x900`), inspect the default **Study Mode** Welcome Shelf statistics, Curated Starter Study Chains, Wave 1 Library Works cards, and `.library-footer__version`, then toggle `Read` in `LibraryHeader` to inspect the **Read Mode** Library Bookshelf.
3. On Mobile (`390x844`) with cleared `localStorage`, verify the default **Read Mode** Library Bookshelf, header layout, and `catechism-ccc` card controls, then tap `Switch to Study Mode` (or `Study` in the header) and reload to verify `localStorage` (`canon-contextus-reader-mode`) persistence.
4. **Expected Result:**
   - Desktop (`> 767px`) with empty `localStorage` defaults to `Study` Mode (`document.documentElement.dataset.readerMode === "study"`): header displays `Canon Contextus`, `Read | Study` toggle, `Browse Library`, `Copy Study Link`, and `Dark Theme` / `Parchment Theme`; Welcome Shelf displays `5` Catalog Works, `2,152` Reader Chunks, `46,634` Addressable Nodes, `396,004` Verified Cross-References, `Open Featured Study Chain`, `Curated Starter Study Chains`, and the registered work cards with `Start Reading` / `Browse TOC` and raw chunk/node/citation counts.
   - Mobile (`<= 767px`) with empty `localStorage` defaults to `Read` Mode (`document.documentElement.dataset.readerMode === "read"`): header keeps `Read | Study`, `Browse Library`, and Theme toggle on a compact row without `Copy Study Link` or `N cards` pills; Welcome Shelf renders the simplified **Library Bookshelf** (`Browse Table of Contents` CTA, 1-column mobile / 2x2 desktop work cards with `Start Reading` / `Browse Chapters`, and `External Vatican.va Index` + `Vatican.va Index` + `Switch to Study Mode` + `Browse Index` on `catechism-ccc`) while omitting the 4-metric stats strip, `Open Featured Study Chain`, `Curated Starter Study Chains`, and raw counts.
   - Toggling `Read | Study` updates `document.documentElement.dataset.readerMode` and persists to `localStorage` (`canon-contextus-reader-mode`) across reloads.
   - The `.library-footer__version` pill displays a single-prefixed `v<VERSION>` link pointing to `https://github.com/draino7n7/CanonContextus/releases/tag/v<VERSION>` (`target="_blank"`, `rel="noopener noreferrer"`). When built on a commit ahead of the release tag, it is followed by `(<7-char-sha>)` linked to `https://github.com/draino7n7/CanonContextus/commit/<full-sha>` (64-character SHA-256 on Canon Contextus) with an accessible `aria-label`; when built directly on the tagged release commit (or without Git metadata), only `v<VERSION>` renders cleanly with no commit suffix. Both links stay legible and wrap cleanly with zero horizontal overflow on `390x844` mobile in both Light and Dark themes, and emit zero runtime metadata network requests.
   - Zero console errors and zero failed network requests appear in browser DevTools.

### MT-WEB-03: Library Header TOC Navigation Drawer & Filtering Across Wave 1 Works
1. Click `Browse Library` in the header to open the `Table of Contents` drawer.
2. In the `Douay-Rheims Catholic Bible (1899)` tab, type `Sirach` in the filter input, expand `Ecclesiasticus (Modern: Sirach)`, and click `Prologue`.
3. Re-open `Browse Library`, switch through `Baltimore Catechism No. 3 (1885)`, `Catechism of the Council of Trent (1923)`, and `Catechism of the Catholic Church (1992 Citation Index)`, filter for a section (e.g., `Eucharist`), and click `+ Add` on `The Sacrament of the Eucharist` in Trent.
4. **Expected Result:**
   - Clicking `Prologue` under Ecclesiasticus closes the drawer, navigates to `#douay-rheims:Sir.P.1`, and displays the prologue verse text cleanly.
   - Switching tabs loads `data/toc/<work>.json` on demand without errors, displays the `External Citation Index` notice in the CCC tab, and clicking `+ Add` appends `catechism-of-trent:2.4.25` to the active study chain (`#douay-rheims:Sir.P.1|catechism-of-trent:2.4.25`).
   - Pressing `Escape` or clicking the backdrop closes the drawer cleanly.

### MT-WEB-04: ReadBookFrame Single-Column Reader, Study Card-Deck Chains, Collapsible Spines & Round-Trip Switching (`REQ-UI-01`, `REQ-UI-02`)
1. On desktop (`1440x900`) with cleared `localStorage`, navigate directly to `#douay-rheims:John.6.54|catechism-of-trent:2.4.25|baltimore-catechism:L23.Q905|catechism-ccc:1384`.
2. Scroll the horizontal `CardDeck` to the right so the leftmost card (`douay-rheims:John.6.54`) moves more than 40% off the left edge of the track, then click its collapsed vertical spine in `.deck-spines`. Click card 2 (`Trent 2.4.25`) to focus it, then click `Read` in `LibraryHeader`.
3. In `Read` Mode (`ReadBookFrame`), verify `"Viewing card 2 of 4 from your study chain"` and `"Return to Study Chain"`, confirm `+ Card` (in `JumpSearchBar`) and `+ Add` (in `TocDrawer`) are suppressed, step via top/bottom `Previous` and `Next`, and click `"Return to Study Chain"`.
4. Clear `localStorage`, switch the viewport to mobile (`390x844`), and reload `#douay-rheims:John.6.54|catechism-of-trent:2.4.25|baltimore-catechism:L23.Q905|catechism-ccc:1384`. Verify mobile defaults to `ReadBookFrame`, step `Next` to `John.7.1`, tap `"Return to Study Chain"`, and tap cards in the sticky top chain breadcrumb switcher.
5. **Expected Result:**
   - Desktop `Study` Mode renders 3 to 5 connected cards side by side in `CardDeck` without squeezing prose columns, collapses scrolled-off cards into `.deck-spines`, updates `k + 1` on inline citations, and syncs browser Back/Forward via `hashchange` / `popstate`.
   - Switching `Study -> Read -> Study` renders the focused passage inside the centered `68ch` `ReadBookFrame` while preserving all 4 cards and `activeIndex` in the URL hash; stepping `Previous` / `Next` inside `ReadBookFrame` updates only the active slot (`replaceCardNode(safeActiveIndex, targetNodeId)`), and `"Return to Study Chain"` restores the full `CardDeck`.
   - In `Read` Mode, `LibraryHeader` hides `N cards`, `Welcome Shelf`, and `Copy Study Link`, and both `JumpSearchBar` (`+ Card`) and `TocDrawer` (`+ Add`) suppress multi-card append controls.
   - Mobile (`390x844`) defaults to `ReadBookFrame` (`0px` horizontal overflow: `documentElement.scrollWidth <= window.innerWidth`) and, when switched to `Study` Mode, stacks all open cards cleanly with `0px` horizontal overflow and the sticky top chain breadcrumb switcher.

### MT-WEB-05: Warm Parchment Light / Warm Ink & Burnished Gold Dark Theme Persistence & Copy Study Link
1. On both Desktop (`1440x900`) and Mobile (`390x844`) viewports, open the Welcome Shelf (`/`), `#douay-rheims:John.6.54|catechism-of-trent:2.4.25|baltimore-catechism:L23.Q905|catechism-ccc:1384`, the `Browse Library` TOC Drawer, the Jump/Search dropdown with a query such as `living bread` (`<mark>` highlights), and `LinkDrawer`, then click `Dark Theme` in the header, reload the page, and then click `Parchment Theme`.
2. With a study chain open, click `Copy Study Link` and paste the clipboard value into a text field or new browser tab.
3. **Expected Result:**
   - Switching themes updates `document.documentElement.dataset.theme` (`dark` / `light`), `document.documentElement.style.colorScheme` (`dark` / `light`), and `<meta name="theme-color">` (`#26231f` / `#7B1E26`), and persists across page reloads via `localStorage` (`canon-contextus-theme`).
   - Dark theme uses the Warm Ink & Burnished Gold scholarly palette (`#121110` canvas, `#1d1b18` surface, `#dfd7c5` aged-vellum text, `#d8a657` burnished gold primary accent, `#85b5aa` muted sage-teal secondary accent, `#c97a53` Douay-Rheims russet terracotta, `#7daea3` Baltimore slate-teal, `#d8a657` Trent gold, `#89b482` CCC sage green) with zero pale-pink accents, native dark scrollbars/controls (`color-scheme: dark`), clear visual separation between `#d8a657` verse numbers and `#85b5aa` dual-versification labels, cohesive `.study-node--focused` and `.jump-search__mark` highlights, and `>= 7.0:1` prose / `>= 4.5:1` UI and badge contrast across Desktop and Mobile.
   - `Copy Study Link` displays `Copied Link` confirmation feedback and copies the full canonical URL including the active `#<work>:<local_id>|...` hash.

### MT-WEB-06: Specialized Wave 1 Work Renderers (`REQ-ARCH-03`, `REQ-DATA-06..09`)
1. Open `#douay-rheims:Ps.22.1|douay-rheims:1Sam.16.1|catechism-of-trent:2.4.25|baltimore-catechism:L23.Q905|catechism-ccc:1384`.
2. Inspect each card's specialized renderer output, expandable footnotes/notes, and dual-versification labels; also open `baltimore-catechism:P.1` and `baltimore-catechism:L1.Intro`.
3. **Expected Result:**
   - **`DouayRheimsRenderer`:** Displays dual Vulgate/Modern chapter headers (`Psalm 22 (Modern Ps 23)`, `1 Kings 16 (Modern 1 Samuel 16)`), per-verse `dual_label` / `modern_ref` indicators, `Title / Superscription` tags on Psalm superscriptions, `*italics*` rendered as `<em>` (via `RichText`), expandable Bishop Challoner footnotes (expanded by default on the focused verse), clickable extracted footnote citation chips, `Chapter Cited By (N)` trigger when present, and per-verse `N out | M back` link badges.
   - **`BaltimoreCatechismRenderer`:** Renders Preliminary Prayers (`Prayer 1`), Kinkead lesson introductions (`Lesson Introduction`), numbered Q&As with distinct `Q.` / `A.` typography, non-repeating `section_title` dividers, `Council Q. <n>` badges, expandable `1891 Kinkead Explanation` notes, clickable `citations`, and per-node link badges.
   - **`CatechismOfTrentRenderer`:** Renders part and chapter headings, optional `chapter_quote` blockquotes, non-repeating `section_title` dividers, numbered paragraph prose (`Paragraph <n>`), expandable `McHugh & Callan Footnote (1923)` drawers, clickable `citations`, and per-node link badges.
   - **`CatechismCccRenderer` (`external_copyrighted`):** Strictly enforces `REQ-ARCH-03` with zero copyrighted prose or footnotes, showing the `External Citation Index (REQ-ARCH-03)` notice, structural hierarchy list, `CCC 1384` badge, separated `Scripture Citations:` and `CCC Cross-References:` chips, and `Read CCC 1384 on Vatican.va` (`https://www.vatican.va/archive/ENG0015/__P42.HTM`, `target="_blank"`, `rel="noopener noreferrer"`).

### MT-WEB-07: Lazy-Loaded Interactive Citation & Backlink Explorer (`LinkDrawer`)
1. Open browser DevTools Network tab (filtering for `/data/links/`), then navigate to `#douay-rheims:John.6.54` (or `#douay-rheims:Ps.118.1`).
2. Confirm zero `/data/links/` requests occurred on initial chunk load, then click the `N out | M back` badge on `John 6:54` (or the `Links (N)` card header button, or `Chapter Cited By (N)` on a chapter with chapter-level backlinks such as `Ps.22`).
3. Toggle the work filter pills (`All Works`, `Catechisms & Magisterium`, `Trent (1923)`, `CCC Index`, `Douay-Rheims`) and direction tabs (`Both`, `Cited By`, `Outgoing`), then click a peer item such as `Trent 2.4.97` or `CCC 1384`.
4. **Expected Result:**
   - Initial card rendering fetches only `chunks/` and `routes/` (zero pre-click `/data/links/` fetches).
   - Clicking a link badge or `Links (N)` lazily fetches `data/links/<work>/<chunk_id>.json`, separates **Cited By (Backlinks)** from **Outgoing Citations**, and lists Catechisms and Magisterial works (`Trent (1923)`, `Baltimore Cat.`, `CCC Index`) ahead of TSK Scripture cross-references.
   - `public_domain` peers display `<= 100` character snippets and dual labels, while `catechism-ccc` peers display strictly factual breadcrumbs and a `Vatican.va` external link (`https://`, zero prose).
   - Clicking a peer opens that node in card `k + 1` immediately to the right and updates the URL hash.

### MT-WEB-08: Dual-Versification Scripture & Catechism Citation Jump Bar (`REQ-UI-03`)
1. Open the reader (`npm --prefix web run preview` or `npm --prefix web run dev`) on the Welcome Shelf, then press `/` (and later `Ctrl+K` / `Cmd+K`) to focus the universal `JumpSearchBar` in `LibraryHeader`. Also open `Browse Library`, focus its filter input, and press `/` to verify `/` does not hijack typing inside other inputs.
2. Type `Ps 23:1` in `Auto / Both` scheme mode, then toggle between `Modern` and `Vulgate / Douay-Rheims` pills and switch back to `Auto / Both`. Press `Enter` to open the first candidate.
3. Repeat jump queries for `1 Kings 16:1`, `Jn 6:53`, `John vi. 54`, `Sir P:1`, `Mal 4:5` (under `Modern` mode), `Genesis`, `Psalm 22`, `CCC 1384`, `Trent 2.4.25`, `Baltimore Q. 845` (plus `BC 845` and `L22.Q845`), and `Baltimore P.1`.
4. With an active study chain open, navigate results using `ArrowUp` / `ArrowDown` and press `Shift+Enter` or click `+ Card` on a candidate.
5. **Expected Result:**
   - `/` and `Ctrl+K` / `Cmd+K` focus the header search input cleanly, while `/` inside another input (such as the TOC filter box) types normally; `Escape` closes the dropdown.
   - `Ps 23:1` under `Auto / Both` surfaces both `Psalm 22:1 (Douay-Rheims) [from Modern Ps 23:1]` (`douay-rheims:Ps.22.1`) and `Psalm 23:1 (Douay-Rheims Vulgate)` (`douay-rheims:Ps.23.1`), while `Modern` and `Vulgate / Douay-Rheims` filter to their respective coordinate; `1 Kings 16:1` disambiguates `douay-rheims:1Sam.16.1` and `douay-rheims:1Kgs.16.1`.
   - `Jn 6:53` resolves to `douay-rheims:John.6.54`, `John vi. 54` resolves via Vulgate Roman numerals to `douay-rheims:John.6.54`, `Sir P:1` resolves to `douay-rheims:Sir.P.1`, `Mal 4:5` resolves via the `english_modern_boundary_books` fallback with an explanatory note, and `CCC 1384`, `Trent 2.4.25`, `Baltimore Q. 845`, and `Baltimore P.1` open their exact Catechism nodes.
   - Pressing `Enter` opens the target as a fresh study chain, while `Shift+Enter` or `+ Card` appends the target to the right of the active chain and updates the URL hash immediately.

### MT-WEB-09: Pagefind Full-Text Search, Work Filters, `REQ-ARCH-03` Exclusion & Dev Fallback (`REQ-ARCH-04`, `REQ-ARCH-03`)
1. Ensure `npm --prefix web run build:search` and `npm --prefix web run build` have completed, then serve the production build via `npm --prefix web run preview`.
2. Focus the header `JumpSearchBar` and enter `bread of life` with `All Public-Domain Works` active, then click `Douay-Rheims Bible`, `Baltimore Catechism`, and `Catechism of Trent` filter pills in turn.
3. Click a search result (such as `John 6:35` or `Lesson 22, Q. 845`) to open it, and use `+ Card` to append another hit to the active study chain.
4. *(Dev Fallback Check)* Temporarily test a local `vite dev` session without `web/public/pagefind/` present (or rename `web/public/pagefind/` temporarily before restoring it) and enter `John vi. 54` and `bread of life`.
5. **Expected Result:**
   - Searching `bread of life` loads `/pagefind/pagefind.js` dynamically at runtime (visible in browser DevTools Network tab; zero Pagefind index shards bundled into `dist/assets/*.js`), returning results across `douay-rheims`, `baltimore-catechism`, and `catechism-of-trent` with `<mark>` highlighted excerpts, work badges, and zero `catechism-ccc` prose hits (`REQ-ARCH-03`).
   - Switching work filter pills narrows full-text results immediately to the selected public-domain work; clicking a hit or `+ Card` navigates directly to its `<work>:<local_id>` node in the card deck with zero console or network errors.
   - When `web/public/pagefind/pagefind.js` is missing in local `vite dev`, the dropdown shows a clear non-crashing notice recommending `npm run build:search` while Scripture and Catechism citation jumping (`John vi. 54`, `CCC 1384`) remains 100% operational.

### MT-WEB-10: Production Bundle Preview & Post-Deploy GitHub Pages Verification (`https://canoncontextus.org/`)
1. **Local Production Bundle Check:** After running `npm --prefix web run build:search`, `npm --prefix web run build`, and `python pipeline/verify_dist.py --dist-dir web/dist --pagefind-dir web/.pagefind-src`, start the local preview server:
   ```powershell
   npm --prefix web run preview
   ```
   Test both **Warm Parchment Light (`[data-theme="light"]`)** and **Dark (`[data-theme="dark"]`)** themes across **Desktop (`1440x900`)** and **Mobile (`390x844`)** viewports:
   - Open the Welcome Shelf (`http://localhost:4173/`) and the representative multi-work Card Deck (`http://localhost:4173/#douay-rheims:John.6.54|catechism-of-trent:2.4.25|baltimore-catechism:L23.Q905|catechism-ccc:1384`).
   - Confirm clean typography, pleasing color harmony, high contrast, and zero mobile horizontal overflow (`documentElement.scrollWidth <= window.innerWidth`).
   - Run citation jump queries (`Ps 23:1`, `John vi. 54`, `CCC 1384`) and a live Pagefind full-text query (`bread of life`).
2. **Post-Deploy GitHub Pages Smoke Check:** After merging to `main`, verify `.github/workflows/deploy.yml` succeeds on GitHub Actions (`gh run list --workflow deploy.yml --limit 3`) and inspect `https://canoncontextus.org/` in a browser:
   - Confirm HTTPS serves cleanly without certificate errors, `https://canoncontextus.org/CNAME` resolves to `canoncontextus.org`, and view-source confirms `<link rel="canonical" href="https://canoncontextus.org/" />` and Open Graph tags.
   - Open `https://canoncontextus.org/#douay-rheims:John.6.54|catechism-of-trent:2.4.25|catechism-ccc:1384`, verify all 3 cards render (`CatechismCccRenderer` with zero copyrighted prose and `https://` Vatican.va deep links), test dual jump bar queries (`Ps 23:1`, `CCC 1384`), and run a live Pagefind query (`bread of life`).
3. **Expected Result:**
   - Both local `vite preview` and live `https://canoncontextus.org/` load all chunks, `LinkDrawer` backlink bundles, and Pagefind search shards with zero console errors and zero failed network requests.

### MT-WEB-11: Distraction-Free Read Mode E-Reader Flow, Psalter Poetry, `Aa` Display Options & Versification Footnotes (`REQ-UI-01`, `REQ-UI-05`, `REQ-UI-06`)
1. Clear `localStorage` (`canon-contextus-reader-settings`) and switch to **Read Mode** across both **Warm Parchment Light (`[data-theme="light"]`)** and **Dark (`[data-theme="dark"]`)** themes on **Desktop (`1440x900`)** and **Mobile (`390x844`)** viewports.
2. Open the following passages in Read Mode:
   - Prose Scripture: `#douay-rheims:John.6.1`, `#douay-rheims:John.6.54`, `#douay-rheims:Gen.1.1`, and `#douay-rheims:1Sam.16.1`.
   - Psalter & Poetic Scripture (plus mixed poetry/prose): `#douay-rheims:Song.1.1`, `#douay-rheims:Ps.22.1`, `#douay-rheims:Ps.3.1`, `#douay-rheims:Ps.118.1`, `#douay-rheims:Job.42.1`, and `#douay-rheims:Job.42.7`.
   - Catechisms & External Index: `#catechism-of-trent:1.2.1`, `#catechism-of-trent:2.4.25`, `#baltimore-catechism:L23.Q905`, `#baltimore-catechism:P.1`, and `#catechism-ccc:1384`.
3. On `#douay-rheims:Ps.22.1`, click the **`Aa`** (`Aa Display Options`) button in the book header:
   - Switch text size across `Sm`, `Md`, `Lg`, `XL`.
   - Toggle `Verse & paragraph numbers` ON and back OFF.
   - Toggle `End-of-chapter footnotes` OFF and back ON.
   - Reload the page to confirm persistence under `canon-contextus-reader-settings`, and verify dismissing the popover with `Escape` or an outside click.
4. On `#douay-rheims:Song.1.1`, scroll to the bottom footer and click `Next` (`Ps.22`) and `Chapters`.
5. **Expected Result:**
   - Read Mode omits all `.study-node` boxes, `NodeLinkBadge` (`N out | M back`) pills, inline `CitationChipList` rows, `.dr-chapter-banner` tags, `Council Q.` pills, and mid-chapter footnote drawers across all 4 Wave 1 works.
   - Prose chapters (`John.6.1`, `John.6.54`, `Gen.1.1`) join consecutive verses into continuous `<p>` book paragraphs (`paragraph_start: true`) where every `.read-dr-prose .read-prose__para` paragraph (including the opening paragraph of the chapter) has uniform `1.25em` first-line indentation, `0px` top margin on the leading paragraph, `0.55em` spacing strictly between adjacent paragraphs, `*italics*` preserved, gentle `.read-verse--focused` highlighting and smooth scroll when jumping past verse 1 (`John.6.54`), and zero verse numbers by default (retaining the `1.25em` first-line indent cleanly when `Verse & paragraph numbers` is toggled ON).
   - Poetic chapters (`Song.1`, `Ps.22`, `Ps.118`) render hanging-indent poetic lines (`.read-poetry__line`), stanza spacing on `stanza_start: true`, quiet italicized Psalm superscriptions (`Ps.3.1`), and mixed poetry-to-prose transitions (`Job.42:1-6` hanging-indent poetic lines transitioning to `Job.42:7` prose, where the first post-poetry prose paragraph receives uniform `1.25em` first-line indentation and `0px` top margin both with and without verse numbers and `.read-verse--focused` highlight).
   - Automatic end-of-chapter **Versification Notes** appear on divergent chapters (`Song.1`, `Ps.22`, `John.6`, `1Sam.16`), remain visible even when `End-of-chapter footnotes` is toggled OFF, and are omitted on identical chapters (`Gen.1`). When `End-of-chapter footnotes` is ON, Bishop Challoner, 1923 McHugh and Callan, and 1891 Kinkead notes render cleanly under the endnotes divider.
   - `Aa` Display Options update `.read-book__paper[data-font-size]` and `document.documentElement.dataset.readerFontSize`, show quiet `line-height: 0` superscript numbers (and `Q. <number>` markers in Baltimore Catechism) when enabled, persist in `localStorage` across reloads, and render inside `390x844` mobile without clipping or horizontal overflow (`documentElement.scrollWidth <= window.innerWidth`).
   - `catechism-of-trent` displays clean book chapters, epigraphs, and unindented `.read-trent-prose .read-prose__para` paragraphs with `0.9em` sibling spacing (`1.2.1`), `baltimore-catechism` displays clean prayers, intros, and `Q.` / `A.` pairs, `catechism-ccc` strictly enforces `REQ-ARCH-03` (zero prose, official `https://` `Read on Vatican.va` links, and one-tap `Switch to Study Mode`), and bottom `Previous` / `Next` stepping scrolls back to the top of the reading frame while `Chapters` opens `TocDrawer`.
