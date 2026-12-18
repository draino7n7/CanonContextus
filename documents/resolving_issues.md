# Issue Resolution Workflow & Standards

This document establishes the Git worktree workflow, coding conventions, provenance rules, and testing standards for resolving issues in **Canon Contextus**.

---

## 0. Operational Rules (Windows 11 & PowerShell)

1. **PowerShell Syntax:** Never use `&&` or `||` command chaining (requires PowerShell 7+) or Linux-only utilities (`grep`, `ls`, `cat`, `rm -rf`). Use `;` and native PowerShell cmdlets or built-in agent file tools (`read_file`, `write_file`, `edit_file`).
2. **Stateless Shell Sessions:** Each `run_command` call starts fresh at the repository root. Always pass explicit worktree paths (`git -C .worktrees/issue-<N> ...`, `python .worktrees/issue-<N>/pipeline/verify_corpus.py --repo-root .worktrees/issue-<N>`).
3. **UTF-8 Without BOM & Deterministic JSON:** Always create or modify text files via `write_file` / `edit_file` or Python `Path.write_text(..., encoding="utf-8")`. Format committed JSON files with `json.dumps(obj, indent=2, ensure_ascii=False)` + trailing newline.
4. **No Em-Dashes or Parenthetical En-Dashes:** Never use em-dashes or en-dashes in code comments, UI copy, markdown docs, or commit/PR messages.
5. **Canonical Provenance Ledger (`documents/references.md`):** Whenever adding or modifying any work in `corpus/`, consult and update `documents/references.md` per `.agents/rules/references_and_copyright.md`.

---

## 1. Role Boundaries

The **Issue Resolver** takes a single open, unblocked GitHub Issue and delivers a verified, unmerged Pull Request.

### Explicit Boundaries
- **Never merge into `main`** or push directly to `main`.
- **Documentation Boundary:** Leave `documents/requirements.md`, `documents/manual_testing.md`, and `README.md` to the **PR Reviewer & Documentation Agent** (using your PR handoff notes), with two exceptions:
  1. Whenever modifying or adding works in `corpus/`, the Issue Resolver **MUST** update `documents/references.md` so `verify_corpus.py` passes on the feature branch.
  2. If the issue itself is a `Docs -` issue explicitly targeting those files, update them directly.
- **Execution Timebox Awareness:** Issues are scoped for `<= 30` minutes of active execution, monitored by the orchestrator across 10-minute liveness timers with a 30-minute checkpoint (at most 2 course corrections) and a 90-minute hard escalation cap. If you discover mid-implementation that an issue is oversized or blocked, notify the orchestrator immediately rather than building massive manual workarounds.

---

## 2. Triage & Worktree Isolation

### 1. Inspect Issue & Dependencies
```powershell
gh issue list --state open --json number,title,labels
gh issue view <issue_number> --json number,title,body,state,labels,assignees
```
*(Never run bare `gh issue view <id>` without `--json`.)* If the issue lists `Depends on #<dep>`, confirm `#<dep>` is `CLOSED` before starting.

### 2. Synchronize `main` & Create Worktree
```powershell
git checkout main
git pull origin main
git worktree add .worktrees/issue-<number> -b feature/issue-<number>-<short-description>
```

### 3. Commit Conventions
Use atomic [Conventional Commits](https://www.conventionalcommits.org/): `feat:`, `fix:`, `test:`, `refactor:`, `docs:`, `chore:`. Note that this repository uses **Git SHA-256** (`64`-character commit IDs).

---

## 3. Coding & Data Standards

### Python Pipeline (`pipeline/`)
- **Python 3.11+ Standard Library Only:** Zero third-party `pip` packages.
- **Type Annotations:** Annotate function parameters and return types across scripts and `test_*.py` suites.
- **Deterministic Ingestion & Verification:** Every ingested work must have deterministic output and unit/verification checks asserting book/section counts, zero leftover HTML tags, balanced quotation marks or documented upstream quirks, and readable `"work"` + `"work_title"` headers.
- **Programmatic `douay-rheims` OCR Alignment (Noisy Pre-1931 hOCR Scans):** When ingesting works from noisy pre-1931 hOCR scans, match and restore Scripture readings and Biblical chants programmatically against in-repo `corpus/works/douay-rheims/` verses (for example, via deterministic n-gram/shingle and token alignment) rather than hand-authoring multi-hundred-kilobyte `.py` string-replacement dictionaries. Reserve manual repair entries for concise, non-Biblical edition-specific fixes, and always preserve printed liturgical incipits (such as *"At that time..."*, *"In those days..."*, *"Brethren..."*) and edition-specific wording verified against the primary scan.

### Web Reader (`web/`)
- **Strict TypeScript:** Enable `"strict": true` in `tsconfig.json`; avoid `any`.
- **Static Data Loading:** Fetch small on-demand static JSON chunks rather than bundling multi-megabyte corpus files into the initial JavaScript payload.
- **Visual Browser QA Protocol (Mandatory when `web/` UI, CSS, themes, or components are touched):**
  1. **Capability Check & Graceful Fallback:** If the `browser` subagent (or equivalent live browser inspection capability) is available in the agent's runtime environment, live visual inspection is mandatory before opening the PR. If running in a headless/CLI environment that lacks any live visual browser tool, never silently skip this check; explicitly disclose in the PR body under **Visual Browser Verification** that live browser inspection could not be performed due to runtime capability constraints.
  2. **Local Preview Server Lifecycle:** Ensure dependencies and static reader data exist inside the worktree (`npm --prefix .worktrees/issue-<number>/web ci` if `node_modules` is absent, plus `npm --prefix .worktrees/issue-<number>/web run build:data` or `npm --prefix .worktrees/issue-<number>/web run build:search` if `web/public/data/` is absent), followed by `npm --prefix .worktrees/issue-<number>/web run build`. Start an isolated local preview server on a dedicated localhost port as a background daemon task (`IsDaemon: true`):
     ```powershell
     npm --prefix .worktrees/issue-<number>/web run preview -- --port <PORT> --strictPort
     ```
     Delegate opening and inspecting `http://localhost:<PORT>/` to the `browser` subagent, and terminate the background server task cleanly (`manage_task` with `Action: 'kill'`) as soon as visual checks finish.
  3. **Mandatory Views, Themes & Viewports:** Inspect both **Warm Parchment Light (`[data-theme="light"]`)** and **Dark (`[data-theme="dark"]`)** themes across **Desktop (`1440x900`)** and **Mobile (`390x844`)** viewports, covering:
     - The Welcome Shelf (`/`).
     - A representative multi-work Card Deck study chain (`/#douay-rheims:John.6.54|catechism-of-trent:2.4.25|baltimore-catechism:L23.Q905|catechism-ccc:1384`).
     - Every specific UI element, interactive state, route, or component added or modified by the issue.
  4. **Aesthetic, Contrast & Layout Evaluation:** Confirm pleasing color harmony across surfaces and accents in both themes, legible foreground/background contrast on prose, badges, buttons, focus rings, and links, clean typography and alignment, zero horizontal page overflow on mobile (`documentElement.scrollWidth <= window.innerWidth`), and zero browser console errors or failed network requests.

---

## 4. Automated Testing Gate

Before pushing your branch, all applicable checks must exit with code `0`:

```powershell
python .worktrees/issue-<number>/pipeline/verify_corpus.py --repo-root .worktrees/issue-<number>
python -m unittest discover -s .worktrees/issue-<number>/pipeline -p "test_*.py" -v
```

If `web/package.json` exists and `web/` was touched:
```powershell
npm --prefix .worktrees/issue-<number>/web test
npm --prefix .worktrees/issue-<number>/web run build
```
When `web/` UI, CSS, themes, or components were modified, also complete the capability-aware **Visual Browser QA Protocol** in Section 3 above and record the inspected themes, viewports, and routes (or explicit headless runtime fallback disclosure) in the PR body.

---

## 5. Submitting the Pull Request

1. Push the branch from the worktree:
   ```powershell
   git -C .worktrees/issue-<number> push -u origin feature/issue-<number>-<short-description>
   ```
2. Write the PR body to `pr_body.md` via `write_file` following `.github/pull_request_template.md` (including `Resolves #<number>`, test output, and `## Handoff for PR Reviewer & Documentation Agent`), then run:
   ```powershell
   gh pr create --title "<type>: <concise description> (Resolves #<number>)" --body-file pr_body.md --base main
   Remove-Item -Force pr_body.md -ErrorAction SilentlyContinue
   ```
3. Leave `.worktrees/issue-<number>` intact for the PR Reviewer and report the PR URL.
