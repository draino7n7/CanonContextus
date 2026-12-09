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
3. **Expected Result:** Script exits with code `0` and prints `ALL CORPUS VERIFICATION CHECKS PASSED`.

### MT-PIPE-02: Python Unit Test Discovery
1. From the repository root, run:
   ```powershell
   python -m unittest discover -s pipeline -p "test_*.py" -v
   ```
2. **Expected Result:** All test cases report `ok` with `0` failures and exit code `0`, confirming that cryptic short work codes are rejected, `external_copyrighted` nodes cannot store `"text"`, and `documents/references.md` enforces `https://` URL hygiene.

---

## Suite 2: Web Reader UI (Populated in Phase 3)

*(Manual test cases for horizontal card-deck opening/collapsing, URL hash sharing, dual Vulgate/Modern citation jumping, and Pagefind search will be added here as `web/` issues are resolved and merged.)*
