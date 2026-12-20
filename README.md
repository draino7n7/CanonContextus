# Canon Contextus

[![Verify Canon Contextus Corpus & Web Reader](https://github.com/draino7n7/CanonContextus/actions/workflows/verify.yml/badge.svg)](https://github.com/draino7n7/CanonContextus/actions/workflows/verify.yml)
[![Deploy Canon Contextus to GitHub Pages](https://github.com/draino7n7/CanonContextus/actions/workflows/deploy.yml/badge.svg)](https://github.com/draino7n7/CanonContextus/actions/workflows/deploy.yml)
[![License: Public Domain](https://img.shields.io/badge/License-Public_Domain-brightgreen.svg)](LICENSE)

An open-source Catholic digital library and cross-reference reader linking Sacred Scripture, Catechisms, Councils, and the Church Fathers for parish Bible studies and theological research at **[canoncontextus.org](https://canoncontextus.org)**.

## Project Highlights

- **100% Plain-Text JSON Source of Truth:** All verified public-domain Catholic texts, footnotes, versification maps, and cross-reference datasets live in human-readable UTF-8 JSON under [`corpus/`](corpus/). Wave 1 includes all 4 planned foundational works: the complete **1899 Douay-Rheims Catholic Bible** (`douay-rheims`: 73 books, 35,813 verses and prologues with deterministic prose paragraph and psalter/poetry flow metadata, 1,943 Bishop Challoner footnotes, and 508 extracted footnote citations), the **1885 Baltimore Catechism No. 3** (`baltimore-catechism`: 38 section files covering 11 preliminary prayers, 37 lessons, 1,400 Q&As including 421 Third Plenary Council questions, 642 Kinkead 1891 explanation paragraphs, and 90 resolved `douay-rheims` Scripture citations), the **1923 Catechism of the Council of Trent** (`catechism-of-trent`: 5 division files covering Introductory and Parts I to IV across 42 chapters, 2,143 paragraph nodes, 1,751 translator/patristic footnotes, and 1,584 resolved `douay-rheims` Scripture citations), and the **1992 Catechism of the Catholic Church Citation Index** (`catechism-ccc`: zero-prose `external_copyrighted` factual index covering all 2,865 paragraphs across 5 division files, official `vatican.va` deep links, 4,277 resolved `douay-rheims` Scripture citations, and 3,158 internal `catechism-ccc` cross-references), plus 376,242 public-domain *Treasury of Scripture Knowledge* (`TSK`) cross-reference edges across 6 canonical division files under `corpus/links/`. Wave 2 liturgical ingestion completes **The Roman Missal (1913/1920 Westminster Edition)** (`roman-missal`: Introductory Notes, General Calendar, Ordinary and Canon of the Mass, the complete Proper of the Season from Advent through the 24th Sunday after Pentecost, the complete Proper of the Saints Winter-Spring across slices 1 to 4 with all 143 Masses and 747 nodes from November 29 to December 21 and January 11 to June 30 verified verbatim against Internet Archive IIIF page images `L475` to `L569`, the complete Proper of the Saints Summer-Autumn across slices 5 to 9 with all 133 Masses and 690 nodes from July 1 (*Most Precious Blood*) through November 26 (*St. Silvester, Abbot*, plus Nov. 27 to 28 pointers), including the Visitation, Transfiguration, Assumption, Seven Sorrows of the B.V.M. (with the full 10-stanza bilingual *Stabat Mater dolorosa* Sequence), Most Holy Rosary, Most Holy Redeemer, All Saints, Dedication of St. Saviour, and St. Cecilia, verified verbatim against IIIF page images `L0570` to `L0661` plus `bwb_T5-CWQ-190` `$634`/`$635` for the single omitted `pp. 552` to `552A` spread, the Common of the Saints, and Votive Masses and Masses for the Dead across all 8 division files `00_` through `07_`, 500 `mass_id` sections, 3,744 nodes, and 1,996 resolved `douay-rheims` Scripture citations and internal cross-references, passing default strict OCR and structural audits with `0` hits across all 8 divisions).
- **Clear, Self-Explanatory Identifiers:** Works use readable names (`douay-rheims`, `catechism-of-trent`, `baltimore-catechism`, `catechism-ccc`, `roman-missal`) and carry explicit `"work_title"` labels in every JSON file.
- **Vulgate & Modern Versification Bridge:** Preserves authentic 1899 Douay-Rheims (*Imprimatur*) text and Vulgate numbering while automatically bridging modern citations (such as mapping modern `Psalm 23:1` and `John 6:53` to Douay-Rheims `Psalm 22:1` and `John 6:54`).
- **Strict Copyright & Provenance Verification:** Every text in `corpus/` has its pre-1931 edition, translator, *Imprimatur*, and primary archival scan verified in [`documents/references.md`](documents/references.md). Modern copyrighted works (such as the 1992 *Catechism of the Catholic Church*) store only factual structural metadata, citation edges, and official `vatican.va` deep links.
- **Dual-Mode Web Reader (`web/`):** Static TypeScript reader offering both a mobile-first **Read Mode** (simplified Library Bookshelf and centered single-column `ReadBookFrame` with continuous e-reader prose paragraphs, Psalter/poetry typesetting, persisted `Aa` Display Options, and automatic end-of-chapter Versification Notes, defaulting automatically on viewports `<= 767px`) and a desktop-first **Study Mode** (horizontal card-deck workspace for tracing chains of 3 to 5 connected Catholic documents side by side, defaulting on viewports `> 767px`) with lossless chain round-trip toggling, pre-compiled static chunks, automatic reverse backlinks, and Pagefind client-side full-text search.

---

## Repository Structure

```text
CanonContextus/
├── AGENTS.md                        # Operational guide for AI agents and contributors
├── CONTRIBUTING.md                  # Contribution workflow, provenance rules, and local setup
├── README.md                        # Project overview and usage instructions
├── SECURITY.md                      # Security vulnerability and provenance contact policy
├── LICENSE                          # Public Domain dedication (The Unlicense)
├── .agents/                         # Antigravity workspace rules and orchestration skills
│   ├── rules/                       # Security and provenance/copyright guardrails
│   └── skills/                      # Issue orchestration and release management pipelines
├── .github/                         # Issue/PR templates and GitHub Actions workflows
├── corpus/                          # Human-readable UTF-8 JSON texts, links, & versification
│   ├── catalog.json                 # Master registry of works in the library
│   ├── versification/               # 73-book canon index and Vulgate/Modern verse mapping
│   ├── works/                       # Folder per work (manifest.json + logical JSON chunks)
│   │   ├── baltimore-catechism/     # 1885 Baltimore Catechism No. 3 (38 section JSONs + Kinkead notes)
│   │   ├── catechism-ccc/           # 1992 Catechism (CCC) zero-prose factual index (5 division JSONs)
│   │   ├── catechism-of-trent/      # 1923 Catechism of the Council of Trent (5 division JSONs)
│   │   ├── douay-rheims/            # 1899 Douay-Rheims (73 book JSONs + Challoner notes)
│   │   └── roman-missal/            # 1913/1920 Westminster Roman Missal (complete 8 divisions: Intro, Ordo, Temporal, Saints, Common, Votive & Dead)
│   └── links/                       # Standalone cross-reference datasets (6 TSK divisions)
├── documents/                       # Authoritative specifications and workflow guides
│   ├── requirements.md              # Data schema, compiler, and reader UI specifications
│   ├── references.md                # Canonical primary source and Imprimatur ledger
│   ├── manual_testing.md            # Manual verification test suites
│   ├── creating_issues.md           # Issue creation standards and gh CLI patterns
│   ├── resolving_issues.md          # Git worktree workflow and testing standards
│   └── reviewing_and_merging_prs.md # PR review, doc sync, and merge protocol
├── pipeline/                        # Zero-dependency Python 3 encoders, parsers, & compilers
│   ├── citations/                   # Vulgate & Modern Catholic Scripture citation parser package
│   ├── build_index.py               # Deterministic static chunk, route, & backlink compiler
│   ├── ingest_baltimore_catechism.py # Deterministic 1885 Baltimore Catechism No. 3 encoder
│   ├── ingest_catechism_ccc.py      # Deterministic 1992 CCC zero-prose citation index builder
│   ├── ingest_catechism_of_trent.py # Deterministic 1923 Catechism of the Council of Trent encoder
│   ├── ingest_douay_rheims.py       # Deterministic 1899 Douay-Rheims & TSK encoder
│   ├── ingest_roman_missal.py       # Deterministic 1913/1920 Westminster Roman Missal encoder
│   ├── missal_aligner.py            # Reusable OCR-confusion-aware aligner against Douay-Rheims verses and ingested Missal passages
│   ├── missal_commune_votive_parser.py # Common, Votive, Nuptial, & Requiem parser and Dies irae splitter
│   ├── missal_commune_votive_repairs.py # Curated Common, Votive, & Requiem OCR phrase repairs
│   ├── missal_commune_votive_spec.py # Common, Votive, & Requiem leaf/y-slice boundaries and Mass specs
│   ├── missal_hocr.py               # Reusable two-column Latin/English hOCR geometric parser
│   ├── missal_lexicon.py            # Deterministic Latin/English liturgical lexicon for OCR audit
│   ├── missal_node_repairs.py       # Curated per-node Roman Missal OCR and rubric repair overrides
│   ├── missal_page_helper.py        # Roman Missal IIIF page-image fetcher, Tesseract 5 runner, & strict OCR auditor
│   ├── missal_repairs.py            # Verified ABBYY OCR repair maps and calendar/precedence tables
│   ├── missal_sancti_parser.py      # Proper of the Saints parser (hOCR geometry, fuzzy part labels, liturgical-order inference)
│   ├── missal_sancti_repairs.py     # Compact Winter-Spring Proper of the Saints errata (garbled labels, rubrics, chants)
│   ├── missal_sancti_spec.py        # 143-Mass Winter-Spring Sanctoral spec with calendar slices 1 to 4
│   ├── missal_sancti_summer_repairs.py # Companion Summer Proper of the Saints errata and verified July-November Masses
│   ├── missal_sancti_summer_spec.py # 133-Mass July-November Sanctoral spec with calendar slices 5 to 9
│   ├── missal_tempora_parser.py     # Proper of the Season parser, Sequence & citation extractor
│   ├── missal_tempora_repairs.py    # Leaf-level Proper of the Season OCR and phrase repairs
│   ├── missal_tempora_spec.py       # Proper of the Season leaf/y-slice boundaries and Mass specs
│   ├── versification.py             # 73-book catalog & Vulgate-to-Modern citation resolver
│   ├── verify_corpus.py             # Automated schema, copyright, and provenance verifier
│   ├── verify_dist.py               # Production web/dist artifact and REQ-ARCH-03 hygiene verifier
│   └── test_*.py                    # Python unittest suites (166 unit & integration tests)
└── web/                             # React + Vite + TypeScript horizontal card-deck reader & renderers
```

---

## Running Verification & Tests

Requires **Python 3.11+** (uses only the Python standard library; zero third-party `pip` packages required for the data pipeline).

### Run Corpus & Provenance Verification
```powershell
python pipeline/verify_corpus.py
```

### Run Python Unit Tests
```powershell
python -m unittest discover -s pipeline -p "test_*.py" -v
```

### Build Static Reader Index & Search Exports
Compiles all 5 registered works, 73-book dual-versification metadata, O(1) routing maps, `2,285` granular reader chunks, `47,324` addressable nodes, and `396,872` deduplicated outgoing citations and reverse backlinks into gitignored `web/public/data/` without modifying `corpus/`:
```powershell
python pipeline/build_index.py
```
Optional flags:
- `--output-dir <path>`: Write compiled bundles to a custom directory instead of `web/public/data/`.
- `--search-records`: Emit `search_records.json` strictly for `public_domain` works (`43,123` records).
- `--pagefind-dir <path>`: Emit semantic Pagefind-ready HTML pages strictly for `public_domain` works.

### Web Reader Setup, Tests & Local Preview (`web/`)
The dual-mode web reader under [`web/`](web/) uses React 19, Vite 8, Vitest 5, Pagefind 1.6, and strict TypeScript, reading pre-compiled JSON bundles and static Pagefind search shards from gitignored `web/public/data/` and `web/public/pagefind/` (`web/.pagefind-src/`, `.pagefind-src/`, `web/node_modules/`, and `web/dist/` are also gitignored). It provides a header `Read | Study` mode switcher with viewport-aware defaults (`<= 767px` mobile defaults to **Read Mode** with a simplified Library Bookshelf and centered `68ch` single-column `ReadBookFrame` widening to a `92ch` two-column Latin | English spread for `roman-missal` in `Parallel` mode, featuring distraction-free multi-verse prose paragraphs, hanging-indent Psalter/poetry typesetting, persisted `Aa` Display Options including text size and `Missal Language` (`Parallel | English | Latin`), and automatic end-of-chapter Versification Notes; `> 767px` desktop defaults to **Study Mode** with 3 to 5 side-by-side cards, scroll-driven collapsible left vertical spines, and lossless `Study -> Read -> Study` chain preservation), a balanced 5-work `WelcomeShelf` (`Library Works` / `Library Bookshelf`) featuring the `Complete 5-Work Eucharistic Study Chain`, a grouped collapsible 500-Mass `roman-missal` Table of Contents browser inside `TocDrawer` (6 liturgical divisions with `MM-DD` feast badges, vestment color dots, italic Latin incipits, and auto-expanding date/incipit search), a universal header dual-versification Citation Jump & Pagefind Full-Text Search Bar (`/` or `Ctrl+K` / `Cmd+K` for Scripture, Catechism, and Roman Missal liturgical jumps like `Ps 23:1`, `1 Kings 16:1`, `John vi. 54`, `CCC 1384`, `Trent 2.4.25`, `Baltimore Q. 845`, `Missal Easter Sunday`, `Missal Aug 15`, `Ordo Canon`, `Dies irae`, plus full-text search across public-domain works with work filters including the `Roman Missal` bilingual Latin and English pill), specialized work renderers (`DouayRheimsRenderer`, `BaltimoreCatechismRenderer`, `CatechismOfTrentRenderer`, bilingual `RomanMissalRenderer`, and zero-prose `CatechismCccRenderer`), a lazy-loaded interactive citation/backlink explorer (`LinkDrawer`), and a build-time site footer release indicator (`v<VERSION>` on tagged releases, or `v<VERSION> (<short-sha>)` when ahead of the release tag):
```powershell
npm --prefix web install
npm --prefix web run build:search
npm --prefix web test
npm --prefix web run build
python pipeline/verify_dist.py --dist-dir web/dist --pagefind-dir web/.pagefind-src
npm --prefix web run dev
```
- `npm --prefix web run build:data`: Compiles static chunks, routes, TOCs, and versification JSON from `corpus/` into `web/public/data/`.
- `npm --prefix web run build:search`: Compiles `web/public/data/` and public-domain Pagefind HTML into `web/.pagefind-src/` and builds the static Pagefind search index into `web/public/pagefind/` (`1,917` public-domain chunk pages, zero `catechism-ccc` prose).
- `npm --prefix web test`: Runs the `113` Vitest unit and component tests across `20` test files (`hashRouter`, `themeTokens`, `dataClient`, `citationJump`, `pagefindClient`, `readerMode`, `readerSettings`, `versificationNote`, `workMeta`, `LibraryFooter`, `vite.config`, `App` shell, `CardDeck` + collapsible spines, `ReadModeShell`, `ReadModeReader`, `JumpSearchBar`, `missalToc` + `TocDrawer`, specialized work renderers including `RomanMissalRenderer`, and lazy `LinkDrawer`).
- `npm --prefix web run build`: Runs strict TypeScript typechecking (`tsc -b`) and builds the production static bundle into `web/dist/` (`npm --prefix web run preview` serves the built bundle locally).
- `python pipeline/verify_dist.py --dist-dir web/dist --pagefind-dir web/.pagefind-src`: Verifies `CNAME`, `.nojekyll`, `favicon.svg`, canonical/OG tags in `index.html`, compiled `data/` & `pagefind/` bundles, zero `.pagefind-src` leakage, and strict `REQ-ARCH-03` copyright separation across `web/dist/`.

### GitHub Pages Deployment & CI Overview
- **Live Site:** [`https://canoncontextus.org`](https://canoncontextus.org) (configured via `web/public/CNAME`, `web/public/.nojekyll`, canonical/Open Graph tags in `web/index.html`, and root Vite `base: "/"`).
- **Repository GitHub Pages Setup:** Under repository **Settings -> Pages**, configure Build and deployment Source to **GitHub Actions**, Custom domain to `canoncontextus.org`, and **Enforce HTTPS** enabled.
- **CI Verification (`.github/workflows/verify.yml`):** Runs on every pull request and push to `main`, executing all `166` Python unit tests, `pipeline/verify_corpus.py`, `npm --prefix web ci`, `npm --prefix web run build:search`, `npm --prefix web test` (`113` Vitest tests), `npm --prefix web run build`, and `pipeline/verify_dist.py` (checking out with `fetch-tags: true` so release tags at `HEAD` are accurately resolved).
- **Automated Deployment (`.github/workflows/deploy.yml`):** Runs on pushes to `main` and `workflow_dispatch`, executing the full corpus verification, static index/Pagefind build, Vitest suite, Vite production build, and `pipeline/verify_dist.py` hygiene gate before publishing `web/dist` via `actions/configure-pages@v5`, `actions/upload-pages-artifact@v3`, and `actions/deploy-pages@v4`.

### Resolve & Parse Scripture Citations (CLI Helpers)
```powershell
python pipeline/versification.py "Ps 23:1" --from-scheme modern --to-scheme vulgate
python -m pipeline.citations "John vi. 54; 1 Cor. xi. 23-29" --scheme vulgate
python pipeline/citations/parser.py "Cf. Ps 23:1-6; Mal 4:5." --scheme modern --mode extract --dual-label
```

### Re-Ingest Corpus Works (Optional)
```powershell
python pipeline/ingest_douay_rheims.py --source-dir .cache --skip-download
python pipeline/ingest_baltimore_catechism.py --source-dir .cache --skip-download
python pipeline/ingest_catechism_of_trent.py --source-dir .cache --skip-download
python pipeline/ingest_catechism_ccc.py --source-dir .cache/catechism-ccc --skip-download
python pipeline/ingest_roman_missal.py --source-dir .cache --skip-download --audit-ocr
python pipeline/missal_page_helper.py --audit-divisions
python pipeline/missal_page_helper.py --audit-divisions --include-earlier-ocr-glitches
```

---

## Documentation & Specifications

- **[System & Schema Requirements (`documents/requirements.md`)](documents/requirements.md):** Detailed JSON schemas, canonical node IDs, versification rules, static index compiler behavior, and reader UI requirements.
- **[Canonical References & Provenance Ledger (`documents/references.md`)](documents/references.md):** Primary source editions, publication dates, *Imprimatur* records, and copyright verification links for every work in the corpus.
- **[Manual Testing Guide (`documents/manual_testing.md`)](documents/manual_testing.md):** Validation checklists for data integrity and reader UI workflows.
- **[AI Agent Operations Guide (`AGENTS.md`)](AGENTS.md):** Environment constraints, testing gates, and multi-agent issue orchestration rules.
- **[Contributing Guide (`CONTRIBUTING.md`)](CONTRIBUTING.md):** Contribution workflow, pre-1931 provenance rules, and local verification setup.
- **[Security Policy (`SECURITY.md`)](SECURITY.md):** Private vulnerability reporting and provenance contact procedures.

---

## Contact & Community

- **Website:** [https://canoncontextus.org](https://canoncontextus.org)
- **GitHub Repository:** [github.com/draino7n7/CanonContextus](https://github.com/draino7n7/CanonContextus)
- **Email:** [contact@canoncontextus.org](mailto:contact@canoncontextus.org)
- **Issues & Feature Requests:** [GitHub Issues](https://github.com/draino7n7/CanonContextus/issues)

---

## License

All public-domain texts, JSON datasets, metadata indices, documentation, and software scripts in this repository are dedicated to the **Public Domain** under [The Unlicense](LICENSE).
