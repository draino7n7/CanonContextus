# Security Policy

## Supported Versions

Active maintenance and security updates are provided for the latest commit on the `main` branch and the most recent tagged GitHub Release deployed to [canoncontextus.org](https://canoncontextus.org).

| Version | Supported |
| :--- | :--- |
| Latest (`main` / latest release) | Yes |
| Older snapshots | No |

## Reporting a Security Vulnerability

If you discover a security vulnerability in the Python data pipeline (`pipeline/`), the static web reader (`web/`), or the GitHub Actions workflows (`.github/workflows/`), please **do not** open a public GitHub issue.

Instead, report it privately through one of the following channels:

1. **GitHub Private Vulnerability Reporting:** Submit an advisory at [github.com/draino7n7/CanonContextus/security/advisories](https://github.com/draino7n7/CanonContextus/security/advisories).
2. **Direct Email:** Send details and reproduction steps to **[contact@canoncontextus.org](mailto:contact@canoncontextus.org)**.

We aim to acknowledge reports within 48 hours and coordinate a verified fix promptly.

## Provenance & Copyright Inquiries

Canon Contextus enforces strict copyright separation (`REQ-ARCH-03`): only verified pre-1931 public-domain texts store body prose in `corpus/`, while modern copyrighted works store only factual structural metadata, citation edges, and official external deep links (documented in [`documents/references.md`](documents/references.md)). If you have any provenance question or notice an archival error, please email **[contact@canoncontextus.org](mailto:contact@canoncontextus.org)** or open an issue on GitHub.
