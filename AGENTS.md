# AGENTS.md - AI Agent Operations & Engineering Guide

Welcome to the **Canon Contextus** repository (`canoncontextus.org` / `github.com/draino7n7/CanonContextus`). This file is the primary operational manual for autonomous AI coding agents, subagents, and pair-programming assistants working in this repository.

---

## 1. Project Overview & Tech Stack

- **Purpose:** Open-source Catholic digital library, cross-reference graph, and static multi-document reader dedicated to the public domain under [The Unlicense](LICENSE).
- **Repository Object Format:** Git **SHA-256** (`objectformat = sha256`). Commit hashes are 64 hex characters; never hardcode 40-character SHA-1 length assumptions in scripts or GitHub Actions workflows.
- **Data Layer (`corpus/`):** 100% human-readable UTF-8 JSON (no binary databases or XML as source of truth).
- **Data Pipeline (`pipeline/`):** Python 3.11+ using **only the Python standard library** (zero third-party `pip` dependencies) for deterministic ingestion, Catholic citation parsing, provenance/copyright verification, and static chunk/backlink compilation.
- **Web Reader (`web/`):** Static TypeScript web application (React + Vite) featuring a horizontal scrollable card-deck reader, dual-versification citation jump bar, and client-side Pagefind full-text search, deployed to GitHub Pages at `https://canoncontextus.org`.

---

## 2. Repository Directory Structure

```text
.
├── AGENTS.md                        # Root instructions for all AI agents (this file)
├── README.md                        # Project overview and usage instructions
├── LICENSE                          # Public Domain dedication (The Unlicense)
├── .agents/                         # Antigravity customizations (Rules & Skills)
│   ├── rules/
│   │   ├── security_secrets.md      # Secret and credential protection directives
│   │   └── references_and_copyright.md # Pre-1931 provenance and copyright guardrails
│   └── skills/
│       ├── issue-orchestration/     # Sequential issue_creator -> issue_resolver -> pr_reviewer
│       └── release-management/      # Controlled version tag and GitHub Release workflow
├── .github/
│   ├── ISSUE_TEMPLATE/              # Standardized bug_report.md and feature_request.md
│   ├── pull_request_template.md     # Standardized PR body with reviewer handoff section
│   └── workflows/
│       ├── verify.yml               # Automated PR & main branch Python verification CI
│       └── deploy.yml               # Static index build, Pagefind, & GitHub Pages deploy
├── corpus/
│   ├── catalog.json                 # Master registry of works in the corpus
│   ├── versification/               # 73-book metadata & Vulgate-to-Modern verse mapping
│   ├── works/                       # One folder per work (<work>/manifest.json + JSON files)
│   └── links/                       # Standalone cross-reference edge sets
├── documents/
│   ├── requirements.md              # Source of truth for JSON schemas, compiler, and web UI
│   ├── references.md                # Canonical edition, Imprimatur, and copyright ledger
│   ├── manual_testing.md            # Manual QA test cases maintained by pr_reviewer
│   ├── creating_issues.md           # Issue creation standards and gh CLI patterns
│   ├── resolving_issues.md          # Worktree workflow, coding rules, and testing standards
│   └── reviewing_and_merging_prs.md # PR review, doc sync, and merge protocol
├── pipeline/                        # Zero-dependency Python 3 encoders, verifiers, & tests
│   ├── verify_corpus.py             # Corpus schema, copyright, and provenance verifier
│   └── test_*.py                    # Python unittest suites
└── web/                             # React + Vite + TypeScript static web reader
```

---

## 3. Environment & Shell Constraints (Critical)

1. **Windows 11 & PowerShell:**
   - The primary local environment is Windows 11 running Windows PowerShell 5.1.
   - **Never** use Linux-only commands (`grep`, `ls`, `cat`, `sed`, `awk`, `chmod`, `rm -rf`). Use built-in file tools (`read_file`, `write_file`, `edit_file`) or native PowerShell cmdlets (`Get-ChildItem`, `Select-String`, `Get-Content`, `Remove-Item`).
   - **Never** chain commands with `&&` or `||` (unsupported in Windows PowerShell 5.1). Use `;` and check `$LASTEXITCODE`, or run separate commands.
2. **Stateless Working Directory Across Tool Calls:**
   - Each `run_command` call starts in a fresh PowerShell session at the repository root. Directory changes (`cd` / `Set-Location`) do **not** persist across calls.
   - When operating inside a Git worktree (such as `.worktrees/issue-12`), always target paths explicitly (`git -C .worktrees/issue-12 ...`, `python .worktrees/issue-12/pipeline/verify_corpus.py --repo-root .worktrees/issue-12`, and full paths when calling `read_file`, `write_file`, or `edit_file`).
3. **File Encoding (UTF-8 Without BOM) & Writing Style:**
   - Never use PowerShell redirection (`>`, `Out-File`, or PowerShell 5.1 `Set-Content -Encoding UTF8`, which injects a UTF-8 BOM) to write project files. Always use `write_file` / `edit_file`, or Python `Path.write_text(..., encoding="utf-8")`.
   - Serialize JSON deterministically with `json.dumps(obj, indent=2, ensure_ascii=False)` + trailing newline so Git diffs contain only real content changes.
   - **Writing Style:** Never use em-dashes or parenthetical en-dashes in documentation, UI copy, comments, or commit/PR prose. Use normal punctuation (commas, colons, parentheses, or periods).
4. **GitHub CLI (`gh`) Token Scope Caveat:**
   - **Never** run bare `gh issue view <id>` or `gh pr view <id>` commands, as they query Classic Projects metadata and fail with a `read:project` token scope error.
   - Always pass explicit `--json` fields:
     ```powershell
     gh issue view <id> --json number,title,body,state,labels,assignees
     gh pr view <id> --json number,title,body,state,baseRefName,headRefName,commits,files
     ```

---

## 4. Essential Commands

### Run Corpus & Provenance Verification
```powershell
python pipeline/verify_corpus.py
```
*(Inside a worktree: `python .worktrees/issue-<N>/pipeline/verify_corpus.py --repo-root .worktrees/issue-<N>`)*

### Run Python Unit Tests
```powershell
python -m unittest discover -s pipeline -p "test_*.py" -v
```
*(Inside a worktree: `python -m unittest discover -s .worktrees/issue-<N>/pipeline -p "test_*.py" -v`)*

### Web Reader Build, Tests & Visual Verification
```powershell
npm --prefix web test
npm --prefix web run build
```
*(When `web/` UI, CSS/theme tokens, components, or renderers are modified and a live `browser` subagent/tool is available, compile reader data via `build:data` or `build:search`, start `npx --prefix <worktree>/web vite preview --port <PORT> --strictPort`, and visually verify Light `[data-theme="light"]` and Dark `[data-theme="dark"]` themes across Desktop `1440x900` and Mobile `390x844` viewports per [`documents/resolving_issues.md`](documents/resolving_issues.md) and [`documents/reviewing_and_merging_prs.md`](documents/reviewing_and_merging_prs.md), or explicitly disclose headless capability constraints in the PR body.)*

---

## 5. Data, Schema & Copyright Invariants (Do Not Break)

1. **Human-Readable Work Slugs & Titles:**
   - Never use cryptic 3-letter work codes (like `"dra"`). Every work must use a clear lowercase hyphenated slug (`douay-rheims`, `catechism-of-trent`, `baltimore-catechism`, `catechism-ccc`) and carry `"work_title"` at the top of its `manifest.json` and every content JSON file.
2. **Strict Copyright & Provenance Ledger (`documents/references.md`):**
   - Before ingesting or modifying any text in `corpus/`, consult [`documents/references.md`](documents/references.md) and comply with [`.agents/rules/references_and_copyright.md`](.agents/rules/references_and_copyright.md).
   - Only verified pre-1931 English translations (or explicitly dedicated public-domain works) with documented primary sources may store prose `"text"` in `corpus/`.
   - Works with `"text_status": "external_copyrighted"` (such as `catechism-ccc`) must **never** store copyrighted prose or footnotes in Git, only factual structural metadata, citation links, and `https://` deep links.
   - Never bulk-import third-party copyrighted markup (such as CCEL ThML XML files with non-commercial redistribution restrictions).
3. **Zero Third-Party Dependencies in `pipeline/`:**
   - All Python scripts in `pipeline/` must use only the Python 3.11+ standard library so the corpus remains self-contained, reproducible, and 100% public domain.

---

## 6. Agent Orchestration, Skills & Authorization Gates

This repository uses structured multi-agent workflows defined under [`.agents/skills/`](.agents/skills/):

- **[`issue-orchestration`](.agents/skills/issue-orchestration/SKILL.md):** Orchestrates `issue_creator`, `issue_resolver`, and `pr_reviewer` subagents sequentially (one subagent at a time, strictly one single issue or PR per subagent invocation, including `issue_creator`).
  - **Gate 0 (Before Issue Creation):** Never invoke `issue_creator` immediately on a raw user prompt. First scope every proposed issue so an `issue_resolver` can complete it within `<= 30` minutes (capping noisy-OCR scan ingestion content slices at `<= 60` Masses or `<= 350` uncleaned nodes per issue and `web/` UI issues requiring 4-viewport visual browser QA at `1` to `2` primary components), present a robust, expanded version of the proposed issue (plus any clarifying questions), and obtain explicit user agreement before starting `issue_creator`.
  - **Gate 1 (After Issue Creation):** Never automatically resolve a newly created issue. Stop and ask the user whether to log another issue or begin resolving open issues.
  - **Gate 2 (Before Issue Resolution):** Never invoke `issue_resolver` without explicit user authorization in the current turn.
  - **Resolver Timebox & Escalation Cap (30 / 90 Minutes):** Track elapsed active execution across 10-minute liveness timers for every `issue_resolver` invocation. At **30 minutes** without an opened PR, inspect the subagent transcript and `.worktrees/issue-<N>` progress: if the issue itself is oversized and needs to be split on GitHub, stop the subagent (keeping `.worktrees/issue-<N>` intact so zero work is lost) and pause to align with the user; if only the technical approach needs adjustment, course-correct and continue (**at most 2 course corrections**, `3 x 30 minutes = 90 minutes` total). If still unresolved at **90 minutes total**, immediately stop the subagent (preserving `.worktrees/issue-<N>`) and pause to include the user in the discussion.
  - **Role Separation:** `issue_resolver` works in an isolated worktree (`.worktrees/issue-<number>`), updates `documents/references.md` when corpus sources change, runs all verification and unit tests (plus live visual browser inspection for `web/` UI/styling changes when browser tooling is available), opens the PR with handoff notes, and stops without modifying `documents/requirements.md`, `documents/manual_testing.md`, or `README.md`, and without merging. `pr_reviewer` verifies tests, provenance compliance, and independent live visual browser inspection (requesting changes via `gh pr review --request-changes` on visual defects), updates `documents/requirements.md`, `documents/manual_testing.md`, and `README.md`, removes the worktree, and merges via `gh pr merge <id> --merge --delete-branch`.
  - **Capability-Aware Visual Browser Verification (`web/` UI & Styling):** Whenever `web/` UI, CSS/theme tokens, components, or renderers change, both `issue_resolver` and `pr_reviewer` must invoke the `browser` subagent (when live browser inspection capability is present in the runtime) to verify Light (`[data-theme="light"]`) and Dark (`[data-theme="dark"]`) themes across Desktop (`1440x900`) and Mobile (`390x844`) viewports on `/`, `#douay-rheims:John.6.54|catechism-of-trent:2.4.25|baltimore-catechism:L23.Q905|catechism-ccc:1384`, and changed components (or explicitly disclose headless runtime capability limits in the PR body / review summary).
- **[`release-management`](.agents/skills/release-management/SKILL.md):** Orchestrates `release_manager` to verify the corpus and web build, draft release notes, tag `v<VERSION>`, monitor CI workflows, and publish the GitHub Release.
  - **Gate 3 (Before Release):** Never run the release pipeline without explicit user instruction.
