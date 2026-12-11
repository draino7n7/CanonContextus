# Pull Request Review, Documentation & Merge Standards

This document defines the workflow for reviewing, documenting, and merging Pull Requests in **Canon Contextus**.

---

## 1. Role Overview

The **PR Reviewer & Documentation Agent** serves as the quality, copyright/provenance, and documentation gatekeeper for the repository:
1. Inspect the PR diff, linked issue acceptance criteria, and resolver handoff notes.
2. Independently execute all Python verification, unit test, web build suites, and capability-aware live visual browser inspection (for `web/` UI, CSS, theme, or component PRs) inside the feature worktree.
3. Audit strict compliance with `.agents/rules/references_and_copyright.md` and `documents/references.md`.
4. Synchronize `documents/requirements.md`, `documents/manual_testing.md`, and `README.md` on the feature branch.
5. Remove the feature worktree, merge the PR with a standard merge commit (`--merge`), and synchronize local `main`.

---

## 2. PR Inspection & Local Verification Protocol

### 1. Inspect PR Metadata & Diff
> [!WARNING]
> **NEVER run bare `gh pr view <pr_number>`.** Always pass `--json` to avoid Classic Projects `read:project` token scope errors.

```powershell
gh pr view <pr_number> --json number,title,body,state,baseRefName,headRefName,commits,files
gh pr diff <pr_number>
```

### 2. Locate or Create the Worktree
Run `git worktree list`:
- If `.worktrees/issue-<number>` is already checked out on `headRefName`, reuse `<worktree_path> = .worktrees/issue-<number>`.
- Otherwise fetch and create `.worktrees/review-pr-<pr_number>`:
  ```powershell
  git fetch origin
  git worktree add .worktrees/review-pr-<pr_number> <headRefName>
  ```

### 3. Run Independent Verification Checks
```powershell
python <worktree_path>/pipeline/verify_corpus.py --repo-root <worktree_path>
python -m unittest discover -s <worktree_path>/pipeline -p "test_*.py" -v
```
If `<worktree_path>/web/package.json` exists:
```powershell
npm --prefix <worktree_path>/web test
npm --prefix <worktree_path>/web run build
```

### 4. Visual Browser Verification (Web UI PRs)
Applies whenever a PR modifies `web/` UI, CSS/theme tokens, components, or renderers:
1. **Capability Check & Fallback:** When the `browser` subagent (or equivalent live browser inspection capability) is available in the reviewer's runtime environment, independent live visual inspection inside `<worktree_path>` is mandatory prior to merging. If running in a headless/CLI environment that lacks any live visual browser tool, explicitly note that runtime capability constraint in the review summary and verify that the PR body includes either complete visual inspection results or an explicit headless fallback disclosure.
2. **Worktree Preview Server Lifecycle:** Ensure `<worktree_path>/web/node_modules` and compiled static reader data exist (`npm --prefix <worktree_path>/web ci` if needed, plus `npm --prefix <worktree_path>/web run build:data` or `npm --prefix <worktree_path>/web run build:search` if `web/public/data/` is absent), run `npm --prefix <worktree_path>/web run build`, and start an isolated preview server as a background daemon task (`IsDaemon: true`):
   ```powershell
   npm --prefix <worktree_path>/web run preview -- --port <PORT> --strictPort
   ```
3. **Mandatory Themes, Viewports & Routes:** Invoke the `browser` subagent to inspect `http://localhost:<PORT>/` across both **Warm Parchment Light (`[data-theme="light"]`)** and **Dark (`[data-theme="dark"]`)** themes and both **Desktop (`1440x900`)** and **Mobile (`390x844`)** viewports, covering:
   - The Welcome Shelf (`/`).
   - A representative multi-work Card Deck study chain (`/#douay-rheims:John.6.54|catechism-of-trent:2.4.25|baltimore-catechism:L23.Q905|catechism-ccc:1384`).
   - All UI elements, styles, or interactions modified by the PR.
4. **Aesthetic, Contrast & Layout Evaluation:** Confirm pleasing color harmony across surfaces and accents, legible foreground/background contrast on prose, badges, buttons, focus rings, and links, clean typography and alignment, zero mobile horizontal page overflow (`documentElement.scrollWidth <= window.innerWidth`), and zero console or network errors.
5. **Server Teardown & Defect Gate:** Terminate the background preview server task cleanly (`manage_task` with `Action: 'kill'`) after inspection. If visual quality, color harmony, contrast, or layout is defective, do **NOT** merge; request changes immediately:
   ```powershell
   gh pr review <pr_number> --request-changes --body "<Detailed visual quality, color harmony, contrast, or layout findings>"
   ```

### 5. Review Checklist
- [ ] All acceptance criteria in the linked issue are met and dependencies are `CLOSED`.
- [ ] Work slugs are clear and human-readable (`>= 5` chars) and every manifest/content JSON includes `"work_title"`.
- [ ] Zero copyrighted prose exists in `"external_copyrighted"` works, zero restricted third-party XML markup was imported, and `documents/references.md` cites verified pre-1931 primary sources using `https://` links.
- [ ] `pipeline/` scripts use only the Python 3.11+ standard library with type annotations and unit tests.
- [ ] For `web/` UI, CSS/theme, component, or renderer PRs: independent visual browser inspection passed across Light (`[data-theme="light"]`) and Dark (`[data-theme="dark"]`) themes on Desktop (`1440x900`) and Mobile (`390x844`) viewports with pleasing color harmony, high contrast, zero mobile overflow, and zero console/network errors (or headless runtime capability constraints were verified and disclosed).
- [ ] Zero em-dashes or parenthetical en-dashes appear in added documentation, UI strings, or comments.

---

## 3. Documentation Coordination (Mandatory Prior to Merge)

Using the resolver's handoff notes, update inside `<worktree_path>/` as needed:
1. `<worktree_path>/documents/requirements.md`
2. `<worktree_path>/documents/manual_testing.md`
3. `<worktree_path>/README.md`
4. `<worktree_path>/documents/references.md` (confirm accuracy if corpus sources changed)

If any documentation files were modified, commit and push them to the feature branch prior to merging:
```powershell
git -C <worktree_path> add documents/ README.md
git -C <worktree_path> commit -m "docs: update specs and manual testing for issue #<number>"
git -C <worktree_path> push origin <headRefName>
```

---

## 4. Merge & Cleanup Protocol

### If Changes Are Required
Do not merge; submit actionable feedback:
```powershell
gh pr review <pr_number> --request-changes --body "<Detailed description of required fixes>"
```

### If Approved & Ready to Merge
1. **Remove the worktree BEFORE merging** (Git cannot delete a local branch checked out in an active worktree):
   ```powershell
   git worktree remove <worktree_path> --force
   git worktree prune
   ```
2. **Merge via standard merge commit** (**DO NOT** `--squash` or `--rebase`):
   ```powershell
   gh pr merge <pr_number> --merge --delete-branch
   ```
3. **Verify Issue Closure & Sync `main`:**
   ```powershell
   gh issue view <issue_number> --json state
   git checkout main
   git pull origin main
   git branch -d <headRefName> 2>$null
   ```
