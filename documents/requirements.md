# Canon Contextus: System & Data Format Requirements

This document is the authoritative specification for the **Canon Contextus** JSON corpus, versification and link-compilation pipeline, and static horizontal card-deck web reader (`https://canoncontextus.org`).

---

## 1. Core Architectural Requirements

- **REQ-ARCH-01 (Plain-Text JSON Source of Truth):** All corpus texts, footnotes, versification maps, and cross-reference sets checked into Git must be human-readable UTF-8 JSON serialized with `indent=2` and `ensure_ascii=False` (no binary databases or XML files as source of truth).
- **REQ-ARCH-02 (Public-Domain Zero-Dependency Pipeline):** All ingestion, parsing, verification, and index-compilation scripts under `pipeline/` must run on Python 3.11+ using only the Python standard library and be dedicated to the public domain under The Unlicense.
- **REQ-ARCH-03 (Copyright Separation):** Works with `"text_status": "public_domain"` store verified pre-1931 (or explicitly dedicated public-domain) English prose. Works with `"text_status": "external_copyrighted"` store only factual structural metadata, citation edges, and official `https://` deep links, with zero copyrighted prose or footnotes in Git.
- **REQ-ARCH-04 (Static Zero-Server Deployment):** At build time, `pipeline/build_index.py` compiles static per-chapter/per-section reader chunks and bidirectional backlink bundles, paired with a Pagefind static full-text search index, deployed via GitHub Actions to GitHub Pages on `canoncontextus.org`.

---

## 2. Corpus JSON Format Specifications

### 2.1 Human-Readable Work Identifiers
- **REQ-DATA-01:** Every work uses a self-explanatory lowercase hyphenated slug (`"work"`, minimum 5 characters; never cryptic 3-letter codes such as `"dra"`).
- **REQ-DATA-02:** Every `manifest.json` and every work content JSON file must include both `"work"` and `"work_title"` at the top level so a human reader never has to guess which document they are viewing.
- **REQ-DATA-03 (Canonical Node IDs):** Every addressable passage across the library uses `<work>:<local_id>`:
  - Scripture (`douay-rheims`): `douay-rheims:<OSISBook>.<Chapter>.<Verse>` (e.g., `douay-rheims:John.6.54`, `douay-rheims:Ps.22.1`, `douay-rheims:1Sam.16.1`, `douay-rheims:Sir.P.1`).
  - Numbered Magisterial / Catechism works (`catechism-of-trent`): `catechism-of-trent:<part>.<chapter>.<paragraph>` (e.g., `catechism-of-trent:2.4.25`).
  - Question-and-Answer Catechisms (`baltimore-catechism`): `baltimore-catechism:L<lesson>.Q<number>` (e.g., `baltimore-catechism:L22.Q845`).
  - External Citation Indexes (`catechism-ccc`): `catechism-ccc:<paragraph>` (e.g., `catechism-ccc:1384`).

### 2.2 Clean Prose & Sibling Annotations
- **REQ-DATA-04:** Body prose (`"text"`) must remain clean UTF-8 text (optional minimal Markdown `*italics*` where needed for fidelity), free of raw HTML tags (`<BR>`, `<P>`, etc.).
- **REQ-DATA-05:** Footnotes and outgoing citations live in structured sibling arrays (`"footnotes"`, `"citations"`) on the verse or node object. Empty optional arrays are omitted to keep common verses compact and readable.

### 2.3 Versification & Cross-Reference Resolution
- **REQ-VERS-01 (73-Book Canon Catalog, `corpus/versification/books.json`):** Authentic 1899 Douay-Rheims book titles (`1 Kings`, `Ecclesiasticus`, `Apocalypse`) and Vulgate chapter/verse numbers (`Psalm 22:1`, `John 6:54`) are preserved verbatim in `corpus/works/douay-rheims/`. `corpus/versification/books.json` (`schema_version: "1.0.0"`) declares `book_count: 73`, `old_testament_count: 46`, `new_testament_count: 27`, and a `books` array where every book object provides:
  - `order` (`1` to `73`), `testament` (`"OT"` or `"NT"`), `testament_order` (`1` to `46` for OT, `1` to `27` for NT), and `code` (`OT-01_Genesis` through `NT-27_Revelation`).
  - `osis` and 3-character uppercase `usfm` identifiers.
  - Scheme-specific naming: `vulgate_title`, `vulgate_abbrev`, `vulgate_abbreviations`, `modern_title`, `modern_abbrev`, `modern_abbreviations`, and optional `aliases`.
  - Canonical attributes and bounds: `deuterocanonical` (boolean), `has_prologue` (boolean, `true` for `Sir` and `Lam`), `vulgate_chapters`, `modern_chapters`, and `vulgate_chapter_verses` (mapping each Vulgate chapter string, including `"P"` or Esther Greek sections where applicable, to its verse count).
- **REQ-VERS-02 (Bidirectional Versification Map & Resolver, `corpus/versification/vulgate_modern_map.json`, `pipeline/versification.py`):** `corpus/versification/vulgate_modern_map.json` (`schema_version: "1.0.0"`, `vulgate_scheme: "vulgate"`, `modern_scheme: "modern"`) maps bidirectionally between 1899 Douay-Rheims (`"vulgate"`) and Modern Catholic/Hebrew (`"modern"`) coordinates:
  - `psalms.entries`: 150 entries keyed by `vulgate_chapter` (`1` to `150`) with `vulgate_verses`, `modern_chapters`, `superscription_mode` (`"none"`, `"inline_v1"`, `"separate_v1"`, or `"separate_v1_v2"`), and `segments`.
  - `book_rules`: array of non-Psalm book mapping objects (`osis`, `description`, `segments`), covering chapter/verse shifts plus `"P"` prologue chapters (such as `Sir`) and `"A"` through `"F"` Greek Addition chapters in Esther (`Esth`).
  - Segment objects: `{ "v_chapter", "v_start", "v_end", "m_chapter", "m_start", "m_end", "note" (optional) }`, where `m_start: 0` and `m_end: 0` denote a Modern Psalm superscription.
  - `pipeline/versification.py` exposes `VersificationCatalog` and module-level helpers (`get_book`, `parse_citation`, `convert`, `resolve_reference`, `to_canonical_node_id`, `format_dual_label`) plus a CLI (`python pipeline/versification.py "<citation>" --from-scheme modern --to-scheme vulgate`) for scheme-aware lookup and canonical `douay-rheims:<OSIS>.<Chapter>.<Verse>` resolution.
- **REQ-LINK-01 (Hybrid Link Graph & Standalone `corpus/links/*.json` Schema):** Outgoing citations extracted from a work live alongside its nodes/footnotes, standalone cross-reference tables live under `corpus/links/*.json`, and `pipeline/build_index.py` automatically compiles reverse backlinks at build time without modifying source JSON files. Each standalone `corpus/links/*.json` file validated by `pipeline/verify_corpus.py` requires:
  - Top-level `schema_version` (`"1.0.0"`), a non-empty `title` (or `link_set`) identifier, and a `links` array (never top-level `text`, `body`, or `chapters` prose fields).
  - Edge objects with canonical `source` and `target` node IDs (`<work>:<local_id>` with at least 5-character work slugs), optional non-empty `relationship` (or `type`), optional `https://` `external_url` / `source_url`, optional HTML-free `note` / `label`, and zero prose fields (`text`, `body`, `footnotes`, `question`).

---

## 3. Web Reader UI Requirements (`web/`)

- **REQ-UI-01 (Horizontal Scrollable Card Deck):** Built with React + Vite + TypeScript. Clicking a verse link badge or citation opens the linked reference list or target document in a new reading card immediately to the right, allowing 3 to 5 connected documents to be read side by side on wide screens. Off-screen cards on the left collapse into clickable title spines; mobile screens adapt cleanly to stacked/swipeable cards.
- **REQ-UI-02 (URL-Synced Study Chains):** The open card stack and active node focus synchronize directly to the URL hash (e.g., `#douay-rheims:John.6.54|catechism-of-trent:2.4.25|catechism-ccc:1384`) for instant sharing in Bible studies or research notes.
- **REQ-UI-03 (Dual-Versification Display & Jump Bar):** Whenever Vulgate and Modern titles or numbers differ, cards display dual labels (such as `Psalm 22 (Modern Ps 23)` and `1 Kings (Modern 1 Samuel)`), and the top jump bar resolves queries entered in either numbering scheme alongside Pagefind static full-text search.
