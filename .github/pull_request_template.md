## Summary & Context

Resolves #<issue_number>

<!-- Summarize the problem solved, corpus work ingested, or feature implemented, along with design rationale. -->

## Key Changes & Technical Scope

- `<file_path>`: <description of change>
- `<file_path>`: <description of change>

## Automated Testing & Provenance Verification

- [ ] Ran `python pipeline/verify_corpus.py` (`ALL CORPUS VERIFICATION CHECKS PASSED`).
- [ ] Ran `python -m unittest discover -s pipeline -p "test_*.py" -v` (`0` failures).
- [ ] Verified pre-1931 provenance and `https://` links in `documents/references.md` (if `corpus/` was modified).
- [ ] Ran `npm --prefix web test` (`0` failures, if `web/` was modified).
- [ ] Ran `npm --prefix web run build` (`0` errors, if `web/` was modified).
- [ ] **Visual Browser Verification (Required for `web/` UI/CSS changes when browser tool is available):** Inspected `[data-theme="light"]` and `[data-theme="dark"]` across Desktop (`1440x900`) and Mobile (`390x844`) viewports on `/`, `#douay-rheims:John.6.54|catechism-of-trent:2.4.25|baltimore-catechism:L23.Q905|catechism-ccc:1384`, and changed UI elements (or recorded an explicit headless runtime capability fallback disclosure below).

```text
<!-- Paste relevant verification and test runner output, plus visual browser inspection details (themes, viewports, routes, or headless fallback disclosure) -->
```

## Handoff for PR Reviewer & Documentation Agent

- **Requirements (`documents/requirements.md`):** <Specify sections or requirements to update>
- **Manual Testing (`documents/manual_testing.md`):** <Specify manual test cases to add or update>
- **References (`documents/references.md`):** <Confirm provenance updates if corpus changed>
- **README (`README.md`):** <Specify if user-facing overview or corpus list needs updates>
