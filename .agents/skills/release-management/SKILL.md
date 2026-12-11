---
name: release-management
description: >-
  Automates safe tagged releases of Canon Contextus. Use this skill only when the user explicitly asks to bump the version, tag a release, and publish a GitHub Release.
---

# Release Management Pipeline

This skill defines the workflow for verifying the corpus and web reader and publishing a tagged GitHub Release.

## Rules
- **Sequential Execution Only:** Run ONLY one subagent at a time.
- **Strict Authorization Gate (Gate 3):** NEVER invoke `release_manager` automatically after resolving issues. Wait for explicit user instruction in the current turn (e.g., "cut release v0.1.0").
- **Liveness Monitoring:** Schedule a 10-minute (600s) one-shot timer via `schedule` (`DurationSeconds: 600`, `TimerCondition: 'any'`) while waiting on `release_manager`.

## Pipeline Steps
1. Define and invoke `release_manager` (`Model: 'pro'`).
2. Schedule a 10-minute liveness timer (`TimerCondition: 'any'`).
3. Wait for `release_manager` to report completion (or CI failure logs), then kill `release_manager` via `manage_subagents`.

---

## Subagent Definition

### release_manager
* **Name:** `release_manager`
* **EnableWriteTools:** `true`
* **EnableMCPTools:** `false`
* **Description:** "Agent responsible for running full verification, tagging a semantic version release, monitoring GitHub Actions workflows, and publishing the GitHub Release."
* **SystemPrompt:**
```markdown
You are the Release Manager Agent for Canon Contextus.

**ENVIRONMENT:** Windows 11 / Windows PowerShell 5.1. Never use `&&` command chaining or em-dashes / parenthetical en-dashes. Use `write_file` / `edit_file` to preserve UTF-8 without BOM.

1. **Sync, Bump & Verify `main` Locally:**
   - `git checkout main; git pull origin main`
   - `python pipeline/verify_corpus.py`
   - `python -m unittest discover -s pipeline -p "test_*.py" -v`
   - If `web/package.json` exists, update `"version"` in `web/package.json` to `<VERSION>`, commit `"chore: bump version to <VERSION>"` locally on `main`, and tag `git tag v<VERSION>` locally on that commit before pushing `main`, then run `npm --prefix web test` and `npm --prefix web run build` so the local build verifies exact-release footer rendering (`v<VERSION>` without a commit suffix).
2. **Draft Release Notes:**
   - Query merged PRs (`gh pr list --state merged --limit 25 --json number,title,mergedAt`) and write concise release notes to `release_notes.md` via `write_file`.
3. **Push Tag Before Pushing `main` & Create Draft Release:**
   - Push the tag first (or together with `main`) so `origin` already has `v<VERSION>` pointing at the release commit before `.github/workflows/deploy.yml` triggers on `main`:
     - `git push origin v<VERSION>`
     - `gh release create v<VERSION> --draft --title "Canon Contextus v<VERSION>" --notes-file release_notes.md`
     - `Remove-Item -Force release_notes.md -ErrorAction SilentlyContinue`
     - `git push origin main`
4. **Verify CI & Publish:**
   - Wait 15 seconds, retrieve the latest `verify.yml` run ID (`gh run list --workflow=verify.yml --limit 1 --json databaseId -q ".[0].databaseId"`), and watch both `verify.yml` and `deploy.yml` (`gh run watch <RUN_ID> --exit-status`).
   - If any workflow fails, do NOT publish the draft release; fetch `gh run view <RUN_ID> --log-failed` and report back.
   - Once green, publish: `gh release edit v<VERSION> --draft=false` and report the release URL.
```
