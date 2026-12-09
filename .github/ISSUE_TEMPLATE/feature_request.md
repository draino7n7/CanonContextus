---
name: Feature or Corpus Ingestion
about: Propose a new public-domain work ingestion, pipeline capability, or reader UI enhancement
title: ''
labels: 'enhancement'
assignees: ''
---

<!-- Include if blocked by prior work: **Depends on #<issue_number>** -->

### 1. Problem & Context
Explain the user story, corpus work to ingest, or architectural enhancement and how it advances Canon Contextus.

### 2. Technical Scope & Affected Files
Direct references to files or directories to create or modify:
- `corpus/...`
- `pipeline/...`
- `web/...`

### 3. Acceptance Criteria

#### [Component / Feature Area]
- [ ] Explicit requirement 1
- [ ] Explicit requirement 2

#### Provenance & Copyright Compliance (Include when touching `corpus/`)
- [ ] Use a clear, human-readable work slug (`>= 5` chars) and include `"work_title"` in `manifest.json` and data files.
- [ ] Record the verified pre-1931 print edition, translator, *Imprimatur*, and `https://` primary source link in `documents/references.md`.
- [ ] Confirm `python pipeline/verify_corpus.py` passes with 0 errors.

#### Automated Tests
- [ ] Add unit tests verifying the new functionality or ingested corpus invariants.
- [ ] Confirm `python -m unittest discover -s pipeline -p "test_*.py" -v` exits with 0 failures.

#### Documentation Coordination (Mandatory per documents/reviewing_and_merging_prs.md)
- [ ] Update `documents/requirements.md` to reflect new or modified specifications.
- [ ] Update `documents/manual_testing.md` with manual verification steps.
- [ ] Update `README.md` if corpus coverage, commands, or user-facing features changed.
