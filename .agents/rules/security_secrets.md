# Security & Secrets Management

**CRITICAL DIRECTIVES FOR ALL AGENTS:**

1. **NEVER COMMIT SECRETS:** You are strictly forbidden from committing or pushing any of the following to the Git repository:
   - API keys, personal access tokens, OAuth tokens, or unencrypted passwords
   - Private keys, PEM files, certificates, or `.keystore` / `.jks` files
   - `.env` or `.env.*` files containing credentials

2. **USE GITHUB SECRETS FOR CI/CD:** For automated GitHub Actions workflows (`.github/workflows/`), always retrieve any deployment tokens or credentials via GitHub Secrets (`${{ secrets.* }}`) or built-in `GITHUB_TOKEN` OIDC permissions (`pages: write`, `id-token: write`).

3. **VERIFY GITIGNORE:** Always verify that [`.gitignore`](../../.gitignore) excludes `.env*`, `*.pem`, `*.key`, `.worktrees/`, and `.cache/` before generating local files or caches.
