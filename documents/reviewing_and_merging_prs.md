# Pull Request Review, Documentation & Merge Standards

This document defines the workflow for reviewing, documenting, and merging Pull Requests in **Canon Contextus**.

---

## 1. Role Overview

The **PR Reviewer & Documentation Agent** serves as the quality, copyright/provenance, and documentation gatekeeper for the repository:
1. Inspect the PR diff, linked issue acceptance criteria, and resolver handoff notes.
2. Independently execute all Python verification, unit test, and web build suites inside the feature worktree.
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

### 4. Review Checklist
- [ ] All acceptance criteria in the linked issue are met and dependencies are `CLOSED`.
- [ ] Work slugs are clear and human-readable (`>= 5` chars) and every manifest/content JSON includes `"work_title"`.
- [ ] Zero copyrighted prose exists in `"external_copyrighted"` works, zero restricted third-party XML markup was imported, and `documents/references.md` cites verified pre-1931 primary sources using `https://` links.
- [ ] `pipeline/` scripts use only the Python 3.11+ standard library with type annotations and unit tests.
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
