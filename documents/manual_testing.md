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
3. **Expected Result:** Script exits with code `0` and prints `ALL CORPUS VERIFICATION CHECKS PASSED (1 registered work(s)).`, validating `corpus/catalog.json`, `corpus/works/douay-rheims/` (73 books, clean UTF-8 prose, Challoner footnotes, and citation targets), `corpus/versification/books.json` (73 books: 46 OT + 27 NT), `corpus/versification/vulgate_modern_map.json` (150 Psalms + `book_rules`), the 6 standalone `corpus/links/scripture_cross_references_*.json` files (376,242 verified edges under 50 MB each), and `documents/references.md`.

### MT-PIPE-02: Python Unit Test Discovery
1. From the repository root, run:
   ```powershell
   python -m unittest discover -s pipeline -p "test_*.py" -v
   ```
2. **Expected Result:** All 35 test cases across `test_verify_corpus.py`, `test_versification.py`, `test_citations.py`, and `test_douay_rheims.py` report `ok` with `0` failures and exit code `0`, confirming that cryptic short work codes are rejected, `external_copyrighted` nodes cannot store `"text"`, `documents/references.md` enforces `https://` URL hygiene, malformed versification/link schemas and broken targets/raw markup are rejected, all 73-book lookups and Vulgate/Modern conversions round-trip accurately, the citation parser handles Roman numerals, carry-overs, sub-verses, English chapter-boundary fallbacks, prose false-positive avoidance, and CLI entry points, and the `douay-rheims` corpus plus TSK cross-references pass integrity checks.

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

---

## Suite 2: Web Reader UI (Populated in Phase 3)

*(Manual test cases for horizontal card-deck opening/collapsing, URL hash sharing, dual Vulgate/Modern citation jumping, and Pagefind search will be added here as `web/` issues are resolved and merged.)*
