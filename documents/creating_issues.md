# GitHub Issue Creation Standard & Guidelines

This document defines the structure, naming conventions, and `gh` CLI workflow for creating GitHub issues in **Canon Contextus** (`github.com/draino7n7/CanonContextus`).

---

## 1. Principles & Quality Bar

1. **Self-Contained & Actionable:** Include exact architectural decisions, target work slugs, schema details, and acceptance criteria so an autonomous agent or contributor never has to guess design intent.
2. **Clear Component Boundaries:** Group acceptance criteria logically by affected areas (`corpus/`, `pipeline/`, `web/`, automated tests, provenance ledger, and documentation).
3. **Explicit Dependencies:** Note any prerequisite issues at the very top (`**Depends on #<issue_number>**`).
4. **No Duplicates:** Always run `gh issue list --state all --limit 100 --json number,title,state` before filing a new issue so older closed issues are never truncated past GitHub CLI's default 30-item limit.
5. **Writing Style:** Never use em-dashes or parenthetical en-dashes in issue titles or bodies.
6. **One Issue Per Subagent Invocation:** Each `issue_creator` subagent invocation must create **exactly one** GitHub issue so the subagent only needs to focus on a single self-contained specification.
7. **Pre-Creation Specification & User Alignment (Gate 0):** Never invoke `issue_creator` immediately on a raw user prompt. First inspect relevant files, validate `<= 30`-minute issue sizing (Item 8 below), draft a robust expanded version of the proposed issue (title, problem & context, affected files, acceptance criteria, and any clarifying questions), and get explicit user agreement before creating the GitHub issue.
8. **`<= 30`-Minute Issue Sizing Standard (Gate 0):** Scope every proposed issue so an `issue_resolver` can complete implementation, verification, and PR creation within **<= 30 minutes**:
   - **Noisy-OCR / Scan Ingestion Slices:** Separate parser/engine setup from bulk content slices, and cap each ingestion content slice at **`<= 60` Masses or `<= 350` uncleaned nodes per issue**.
   - **`web/` UI Issues:** Cap `web/` UI issues requiring 4-viewport visual browser QA (`[data-theme="light"]` and `[data-theme="dark"]` across `1440x900` and `390x844`) at **`1` to `2` primary components per issue**.
   - **Decomposition:** When a user request exceeds these caps, split it at Gate 0 into sequential, dependency-ordered issues (`**Depends on #<issue_number>**`) before invoking `issue_creator`.

---

## 2. Standard Issue Structure

All issues use the templates in `.github/ISSUE_TEMPLATE/` (`bug_report.md` and `feature_request.md`) and follow this layout:

```markdown
**Depends on #<issue_number>** (Include only if blocked by an open issue)

### 1. Problem & Context
Concise explanation of the bug, corpus ingestion target, or feature request.
- For corpus ingestions: identify the exact work slug (e.g., `douay-rheims`), `"work_title"`, pre-1931 print edition, *Imprimatur*, and unrestricted upstream source URL.
- For bugs: include reproduction steps, observed behavior, and expected behavior.

### 2. Technical Scope & Affected Files
Direct references to files or directories to create or modify:
- `corpus/works/<work-slug>/manifest.json`
- `pipeline/ingest/<script_name>.py`
- `pipeline/test_<module>.py`
- `web/src/<component>.tsx`

### 3. Acceptance Criteria

#### [Component / Feature Area]
- [ ] Explicit requirement 1
- [ ] Explicit requirement 2

#### Provenance & Copyright Compliance (Mandatory if touching `corpus/`)
- [ ] Use self-explanatory work slug (`>= 5` chars) and include `"work_title"` in manifest and data files.
- [ ] Record verified pre-1931 primary source, translator, and *Imprimatur* (with `https://` links) in `documents/references.md`.
- [ ] Ensure `python pipeline/verify_corpus.py` passes with 0 errors.

#### Automated Tests (`pipeline/` and/or `web/`)
- [ ] Add or update unit tests covering the new logic or ingested work invariants.
- [ ] Confirm `python -m unittest discover -s pipeline -p "test_*.py" -v` (and `npm --prefix web test` if touching `web/`) passes with 0 failures.

#### Documentation Coordination (Mandatory)
- [ ] Update `documents/requirements.md` to reflect new or modified specifications.
- [ ] Update `documents/manual_testing.md` with new or updated manual verification steps.
- [ ] Update `README.md` if corpus coverage, CLI commands, or user-facing UI changed.
```

---

## 3. Title & Labeling Conventions

### Title Prefixes
- `Corpus - <Action/Description>` (e.g., `Corpus - Ingest 1899 Douay-Rheims Bible and Challoner Notes`)
- `Pipeline - <Action/Description>` (e.g., `Pipeline - Build Vulgate-to-Modern Versification Resolver`)
- `Web - <Action/Description>` (e.g., `Web - Implement Horizontal Scrollable Card-Deck Reader`)
- `Docs - <Action/Description>` (e.g., `Docs - Add Wave 2 Patristic Source Dossiers`)

### Labels
Apply at least one standard GitHub label: `enhancement`, `bug`, `documentation`, or `good first issue`.

---

## 4. Creating Issues via GitHub CLI on Windows PowerShell

> [!WARNING]
> **NEVER run a bare `gh issue view <id>` command.** It queries Classic Projects metadata and triggers a `read:project` token scope error. Always pass `--json`:
> `gh issue view <id> --json number,title,body,state,labels`

When creating or editing an issue on Windows PowerShell, always write the body to a temporary UTF-8 `.md` file using `write_file` and pass `--body-file` to avoid PowerShell quoting and newline corruption:

```powershell
gh issue list --state all --limit 100 --json number,title,state
gh issue create --title "Pipeline - Add Catholic Scripture Citation Parser" --body-file issue_body.md --label "enhancement"
Remove-Item -Force issue_body.md
```

Each `issue_creator` subagent invocation must create **only one issue** (never batch multiple issues into a single subagent run or multi-issue script). When multiple issues need to be logged, the orchestrator spawns a dedicated `issue_creator` subagent sequentially for each individual issue, passing any newly created upstream issue numbers for `Depends on #<issue_number>` links.
