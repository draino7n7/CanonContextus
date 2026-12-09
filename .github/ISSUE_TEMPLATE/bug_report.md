---
name: Bug report
about: Report a corpus text defect, citation/versification error, pipeline bug, or UI glitch
title: ''
labels: 'bug'
assignees: ''
---

<!-- Include if blocked by prior work: **Depends on #<issue_number>** -->

### 1. Problem & Context
Describe the defect, unexpected behavior, or inaccurate text/citation.
- **Observed Behavior:**
- **Expected Behavior:**
- **Reproduction Steps / Node ID:**

### 2. Technical Scope & Affected Files
Direct references to files or modules involved:
- `corpus/...`
- `pipeline/...`
- `web/...`

### 3. Acceptance Criteria

#### Fix & Verification
- [ ] Resolve the reported defect without breaking existing schema or versification invariants.
- [ ] Confirm `python pipeline/verify_corpus.py` passes with 0 errors.

#### Automated Tests
- [ ] Add a regression unit test covering this defect in `pipeline/test_*.py` (or `web/` tests).
- [ ] Confirm `python -m unittest discover -s pipeline -p "test_*.py" -v` exits with 0 failures.

#### Documentation Coordination (Mandatory per documents/reviewing_and_merging_prs.md)
- [ ] Synchronize `documents/references.md` if any primary source or text edition metadata changed.
- [ ] Update `documents/requirements.md`, `documents/manual_testing.md`, and `README.md` as applicable.
