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
3. **Expected Result:** Script exits with code `0` and prints `ALL CORPUS VERIFICATION CHECKS PASSED`, validating `corpus/catalog.json`, `corpus/versification/books.json` (73 books: 46 OT + 27 NT), `corpus/versification/vulgate_modern_map.json` (150 Psalms + `book_rules`), any standalone `corpus/links/*.json` files, and `documents/references.md`.

### MT-PIPE-02: Python Unit Test Discovery
1. From the repository root, run:
   ```powershell
   python -m unittest discover -s pipeline -p "test_*.py" -v
   ```
2. **Expected Result:** All 18 test cases across `test_verify_corpus.py` and `test_versification.py` report `ok` with `0` failures and exit code `0`, confirming that cryptic short work codes are rejected, `external_copyrighted` nodes cannot store `"text"`, `documents/references.md` enforces `https://` URL hygiene, malformed versification/link schemas are rejected, and all 73-book lookups and Vulgate/Modern conversions round-trip accurately.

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

---

## Suite 2: Web Reader UI (Populated in Phase 3)

*(Manual test cases for horizontal card-deck opening/collapsing, URL hash sharing, dual Vulgate/Modern citation jumping, and Pagefind search will be added here as `web/` issues are resolved and merged.)*
