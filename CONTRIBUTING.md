# Contributing to Canon Contextus

Thank you for your interest in contributing to **Canon Contextus** ([canoncontextus.org](https://canoncontextus.org) / [github.com/draino7n7/CanonContextus](https://github.com/draino7n7/CanonContextus)), an open-source Catholic digital library and multi-document cross-reference reader dedicated to the public domain.

## 1. Core Architectural & Provenance Rules

Before contributing code or corpus data, please review [`documents/requirements.md`](documents/requirements.md) and [`documents/references.md`](documents/references.md):

1. **Human-Readable UTF-8 JSON (`corpus/`):** All corpus works use clear, self-explanatory lowercase hyphenated slugs (such as `douay-rheims`, `baltimore-catechism`, `catechism-of-trent`, `catechism-ccc`), carry `"work_title"` at the top of every manifest and JSON data file, and serialize deterministically with `indent=2` and `ensure_ascii=False`.
2. **Strict Pre-1931 Copyright & Provenance Verification:**
   - Only verified pre-1931 English translations (or works explicitly dedicated to the public domain without non-commercial markup restrictions) may store body prose in `corpus/`, with their print edition, translator, *Imprimatur*, and primary archival source recorded in [`documents/references.md`](documents/references.md).
   - Modern copyrighted works (`"text_status": "external_copyrighted"`, such as `catechism-ccc`) store only uncopyrightable factual metadata, citation links, and `https://` deep links to official sources, with zero copyrighted prose or footnotes in Git.
3. **Zero-Dependency Python Pipeline (`pipeline/`):** All encoders, citation parsers, static index compilers, and verifiers under `pipeline/` use **Python 3.11+ standard library modules only** (zero third-party `pip` packages).
4. **Static Zero-Server Web Reader (`web/`):** Built with React, Vite, Pagefind, and strict TypeScript (`"strict": true`, zero `any`), fetching pre-compiled static chunks on demand.

## 2. Local Setup & Verification

Requires **Python 3.11+** and **Node.js 22+**:

```powershell
# 1. Verify corpus schemas, provenance ledger, and Python unit tests
python pipeline/verify_corpus.py
python -m unittest discover -s pipeline -p "test_*.py" -v

# 2. Install web dependencies, build static reader chunks & Pagefind index, and run Vitest
npm --prefix web ci
npm --prefix web run build:search
npm --prefix web test
npm --prefix web run build

# 3. Verify production dist bundle and REQ-ARCH-03 copyright hygiene
python pipeline/verify_dist.py --dist-dir web/dist --pagefind-dir web/.pagefind-src

# 4. Preview the full production bundle locally at http://localhost:4173/
npm --prefix web run preview
```

## 3. Submitting Issues & Pull Requests

- Check [GitHub Issues](https://github.com/draino7n7/CanonContextus/issues) before opening a new bug report or corpus ingestion proposal.
- Do not hand-edit generated corpus files without updating the corresponding deterministic ingestion script in `pipeline/` so the corpus remains reproducible.
- Ensure all Python verification/unit tests, Vitest suites, production Vite builds, and `pipeline/verify_dist.py` checks pass with `0` errors before opening a Pull Request.
- By contributing to Canon Contextus, you agree that your contributions are dedicated to the **Public Domain** under [The Unlicense](LICENSE).

## 4. Contact

- **Email:** [contact@canoncontextus.org](mailto:contact@canoncontextus.org)
- **GitHub Issues:** [github.com/draino7n7/CanonContextus/issues](https://github.com/draino7n7/CanonContextus/issues)
- **Security Reports:** See [`SECURITY.md`](SECURITY.md)
