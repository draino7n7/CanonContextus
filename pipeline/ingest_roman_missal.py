#!/usr/bin/env python3
"""
Deterministic, zero-dependency ingestion pipeline for *The Roman Missal Adapted
to the Use of the Laity* (1913/1920 Westminster Edition, `romanmissaladapt00unknuoft`).

Uses strictly the Python 3.11+ standard library together with `missal_hocr.py`
and `pipeline/citations/` (`scheme="vulgate"`). Supports `--repo-root`,
`--source-dir`, `--cache-dir`, `--skip-download`, and `--divisions` so Temporal
(#39), Common/Votive (#41), and Sanctoral (#42) divisions extend `DIVISION_INGESTERS`
without altering core pipeline contracts.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.request
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Set, Tuple

PIPELINE_DIR = Path(__file__).resolve().parent
if str(PIPELINE_DIR) not in sys.path:
    sys.path.insert(0, str(PIPELINE_DIR))

from citations import CitationContext, CitationParser, serialize_citations  # noqa: E402
import missal_commune_votive_parser  # noqa: E402
import missal_commune_votive_spec  # noqa: E402
import missal_hocr  # noqa: E402
import missal_lexicon  # noqa: E402
import missal_node_repairs  # noqa: E402
import missal_page_helper  # noqa: E402
import missal_repairs  # noqa: E402
import missal_sancti_parser  # noqa: E402
import missal_sancti_spec  # noqa: E402
import missal_sancti_summer_spec  # noqa: E402
import missal_tempora_parser  # noqa: E402
import missal_tempora_spec  # noqa: E402
from versification import VersificationCatalog  # noqa: E402

WORK_SLUG = "roman-missal"
REPO_ROOT = Path(__file__).resolve().parent.parent  # overridden by --repo-root in main()
# All 4 Winter-Spring slices (Nov 29 to Jun 30, 143 Masses).
SANCTI_EMITTED_SLICES: Tuple[Tuple[int, Optional[Tuple[str, ...]]], ...] = ((1, None), (2, None), (3, None), (4, None))
# Summer-Autumn Part II (Jul 1 to Nov 28, 133 printed Masses).
SANCTI_SUMMER_EMITTED_SLICES: Tuple[Tuple[int, Optional[Tuple[str, ...]]], ...] = ((5, None), (6, None), (7, None), (8, None), (9, None))
WORK_TITLE = "The Roman Missal (1913/1920 Westminster Edition)"
EDITION_DESC = (
    "The Roman Missal Adapted to the Use of the Laity from the Missale Romanum, "
    "reformed by authority of Pope Pius X (Twenty-first Edition; W. E. Blake & Son, "
    "Toronto / Burns, Oates & Washbourne, London; Printed in England, c. 1919-1921)"
)
IMPRIMATUR_DESC = (
    "Edm. Canonicus Surmont, Vicarius Generalis (Westmonasterii); "
    "Nihil Obstat: F. Thos. Bergh, O.S.B., Censor Deputatus"
)
PRIMARY_SOURCES: Tuple[str, ...] = (
    "https://archive.org/details/romanmissaladapt00unknuoft",
    "https://archive.org/download/romanmissaladapt00unknuoft/romanmissaladapt00unknuoft_chocr.html.gz",
    "https://archive.org/download/romanmissaladapt00unknuoft/romanmissaladapt00unknuoft_page_numbers.json",
    "https://archive.org/details/bwb_T5-CWQ-190",
)
CHOCR_FILENAME = "romanmissaladapt00unknuoft_chocr.html.gz"
PAGE_NUMBERS_FILENAME = "romanmissaladapt00unknuoft_page_numbers.json"
USER_AGENT = "CanonContextus/1.0 (+https://canoncontextus.org; public-domain liturgical corpus)"

# Leaves in `romanmissaladapt00unknuoft_chocr.html.gz` where mixed single/two-column
# layout (Additional Collects/Secrets/Post-Communions + bilingual Ordo tails) benefits
# from a fixed median two-column gutter x coordinate.
MIXED_LAYOUT_ORDO_LEAVES: frozenset[int] = frozenset({82, 83, 84, 90, 91, 106, 107})


def write_deterministic_json(path: Path, payload: Any) -> None:
    """Write UTF-8 JSON without BOM using deterministic formatting and LF line endings."""
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    path.write_bytes(text.encode("utf-8"))


def _download_file(url: str, dest: Path) -> None:
    """Download one public-domain Internet Archive derivative cleanly to cache."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=60) as resp:
        dest.write_bytes(resp.read())


def resolve_or_download_source(
    repo_root: Path,
    *,
    source_dir: Optional[Path] = None,
    cache_dir: Optional[Path] = None,
    skip_download: bool = False,
) -> Tuple[Path, Optional[Path]]:
    """
    Locate cached `_chocr.html.gz` and optional `_page_numbers.json` across explicit
    `--source-dir` candidates or `--cache-dir`, downloading only if permitted.
    """
    effective_cache = cache_dir if cache_dir is not None else (repo_root / ".cache" / WORK_SLUG)
    candidates: List[Path] = []
    if source_dir is not None:
        candidates.extend(
            [
                source_dir / WORK_SLUG,
                source_dir / "romanmissaladapt00unknuoft",
                source_dir,
            ]
        )
    candidates.append(effective_cache)

    chocr_path: Optional[Path] = None
    pn_path: Optional[Path] = None
    for base in candidates:
        cand_chocr = base / CHOCR_FILENAME
        if cand_chocr.is_file() and chocr_path is None:
            chocr_path = cand_chocr
        cand_pn = base / PAGE_NUMBERS_FILENAME
        if cand_pn.is_file() and pn_path is None:
            pn_path = cand_pn

    if chocr_path is None:
        if skip_download:
            tried = ", ".join(str(p / CHOCR_FILENAME) for p in candidates)
            raise FileNotFoundError(
                f"Missing {CHOCR_FILENAME} with --skip-download set. Checked: {tried}. "
                "Provide --source-dir pointing to cached Internet Archive derivatives or omit --skip-download."
            )
        chocr_path = effective_cache / CHOCR_FILENAME
        _download_file(PRIMARY_SOURCES[1], chocr_path)

    if pn_path is None and not skip_download:
        pn_path = effective_cache / PAGE_NUMBERS_FILENAME
        _download_file(PRIMARY_SOURCES[2], pn_path)

    return chocr_path, pn_path


def load_page_numbers(page_numbers_path: Optional[Path]) -> Dict[int, str]:
    """Load Internet Archive `leafNum -> printedPageNumber` metadata if present."""
    if page_numbers_path is None or not page_numbers_path.is_file():
        return {}
    payload = json.loads(page_numbers_path.read_text(encoding="utf-8"))
    pages_list = payload.get("pages", []) if isinstance(payload, dict) else []
    mapping: Dict[int, str] = {}
    for entry in pages_list:
        if not isinstance(entry, dict):
            continue
        leaf_num = entry.get("leafNum")
        page_num = entry.get("pageNumber")
        if isinstance(leaf_num, int) and isinstance(page_num, str) and page_num.strip():
            mapping[leaf_num - 1] = page_num.strip()
    return mapping


def load_douay_rheims_node_ids(repo_root: Path) -> Set[str]:
    """Load all canonical chapter and verse node IDs from `corpus/works/douay-rheims/`."""
    dr_dir = repo_root / "corpus" / "works" / "douay-rheims"
    valid_ids: Set[str] = set()
    if not dr_dir.is_dir():
        return valid_ids
    for json_path in sorted(dr_dir.glob("*.json")):
        if json_path.name == "manifest.json":
            continue
        data = json.loads(json_path.read_text(encoding="utf-8"))
        book_id = data.get("osis") or data.get("book_id") or data.get("book")
        chapters = data.get("chapters", {})
        if not isinstance(book_id, str) or not isinstance(chapters, dict):
            continue
        for ch_key, verses in chapters.items():
            valid_ids.add(f"douay-rheims:{book_id}.{ch_key}")
            if isinstance(verses, dict):
                for v_key in verses:
                    valid_ids.add(f"douay-rheims:{book_id}.{ch_key}.{v_key}")
    return valid_ids


def extract_vulgate_citations(
    parser: CitationParser,
    valid_dr_nodes: Set[str],
    text_sources: Sequence[str],
) -> List[Dict[str, Any]]:
    """
    Extract and deduplicate Vulgate Scripture citations across text sources via
    `pipeline/citations/` (`scheme="vulgate"`), filtering strictly to verified
    `douay-rheims` targets.
    """
    collected: List[Dict[str, Any]] = []
    seen_keys: Set[Tuple[str, Optional[int]]] = set()
    for blob in text_sources:
        if not blob or not blob.strip():
            continue
        ctx = CitationContext(scheme="vulgate")
        parsed = parser.extract_citations(blob, scheme="vulgate", context=ctx)
        for item in serialize_citations(parsed):
            tgt = item.get("target")
            if not isinstance(tgt, str) or (valid_dr_nodes and tgt not in valid_dr_nodes):
                continue
            sub_targets = item.get("targets")
            if isinstance(sub_targets, list) and valid_dr_nodes:
                filtered_targets = [t for t in sub_targets if t in valid_dr_nodes]
                if not filtered_targets:
                    continue
                item["targets"] = filtered_targets
            key = (tgt, item.get("verse_end"))
            if key not in seen_keys:
                seen_keys.add(key)
                collected.append(item)
    return collected


def _clean_intro_leaf_text(raw_pages: Sequence[str], leaf_idx: int) -> str:
    """Extract and repair single-column prose + marginalia markers on one introductory leaf."""
    if leaf_idx >= len(raw_pages):
        raise ValueError(f"Expected introductory leaf index {leaf_idx}, only {len(raw_pages)} leaves found.")
    _, _, lines = missal_hocr.extract_page_lines(
        raw_pages[leaf_idx],
        strip_headers=(leaf_idx >= 16),
        merge_fragments=True,
    )
    if leaf_idx >= 16:
        rows = missal_hocr.parse_single_column_with_marginalia(lines, margin_max_x=285, body_indent_min_x=305)
        joined_lines: List[str] = []
        for margin, body in rows:
            if margin and body:
                # Preserve explicit clause markers while preventing mid-sentence sidenote splits.
                if re.match(r"^(?:[IVX]+\.|[0-9]+\.|\([a-z0-9]+\)|[a-t]\.)", margin):
                    joined_lines.append(f"{margin} {body}")
                else:
                    joined_lines.append(body)
            elif body:
                joined_lines.append(body)
            elif margin:
                joined_lines.append(margin)
        text = missal_hocr.dehyphenate_lines(joined_lines)
    else:
        text = missal_hocr.dehyphenate_lines(ln.text for ln in lines)

    repairs = missal_repairs.INTRO_FRAGMENT_REPAIRS.get(leaf_idx, ())
    return missal_hocr.clean_missal_text(
        missal_repairs.repair_text_tokens(text, is_latin=False, fragment_repairs=repairs)
    )


def _format_calendar_month_text(month_info: Dict[str, Any]) -> str:
    """Format one verified General Calendar month into clean chronological text."""
    lines: List[str] = []
    header_note = str(month_info.get("header_note") or "").strip()
    if header_note:
        lines.append(header_note)
    for dom_letter, day_num, entry in month_info["entries"]:  # type: ignore[index]
        if entry:
            lines.append(f"{month_info['month']} {day_num} ({dom_letter}): {entry}")
        else:
            lines.append(f"{month_info['month']} {day_num} ({dom_letter}): Feria.")
    return "\n".join(lines)


def _format_clashing_table_text(key_text: str) -> str:
    """Format the 14x10 Table as to the Clashing of Feasts together with its 14-rule Key."""
    header = "Columns (B): " + "; ".join(
        f"{idx + 1}. {name}" for idx, name in enumerate(missal_repairs.CLASHING_TABLE_COLUMNS)
    )
    rows_out = [header]
    for row_label, cells in missal_repairs.CLASHING_TABLE_ROWS:
        rows_out.append(f"{row_label}: {', '.join(cells)}")
    rows_out.append("")
    rows_out.append(key_text)
    return "\n".join(rows_out)


def _clean_multiline_preserve_lines(text: str) -> str:
    """Clean each verse line individually while preserving explicit poetic line breaks."""
    cleaned_lines = [missal_hocr.clean_missal_text(line) for line in text.split("\n")]
    return "\n".join(line for line in cleaned_lines if line)


def _build_node(
    *,
    local_id: str,
    mass_id: str,
    title: str,
    text: str,
    latin_text: Optional[str] = None,
    latin_incipit: Optional[str] = None,
    rubrics: Optional[Sequence[str]] = None,
    notes: Optional[Sequence[str]] = None,
    poetry: bool = False,
    stanza_start: bool = False,
    citation_parser: Optional[CitationParser] = None,
    valid_dr_nodes: Optional[Set[str]] = None,
    citation_sources: Sequence[str] = (),
) -> Dict[str, Any]:
    """Construct a validated node dictionary adhering strictly to `verify_corpus.py` rules."""
    title = missal_node_repairs.apply_node_repairs(local_id, title) or title
    node: Dict[str, Any] = {
        "id": f"{WORK_SLUG}:{local_id}",
        "mass_id": mass_id,
        "title": missal_hocr.clean_missal_text(title),
    }
    if latin_incipit and latin_incipit.strip():
        repaired_inc = missal_node_repairs.apply_node_repairs(local_id, latin_incipit) or latin_incipit
        node["latin_incipit"] = missal_hocr.clean_missal_text(repaired_inc)
    clean_rubrics = [
        missal_hocr.clean_missal_text(missal_node_repairs.apply_node_repairs(local_id, r) or r)
        for r in (rubrics or ())
        if r and r.strip()
    ]
    if clean_rubrics:
        node["rubrics"] = clean_rubrics
    if latin_text and latin_text.strip():
        repaired_la = missal_node_repairs.apply_node_repairs(local_id, latin_text) or latin_text
        if poetry and "\n" in repaired_la:
            node["latin_text"] = _clean_multiline_preserve_lines(repaired_la)
        elif "\n" not in repaired_la:
            node["latin_text"] = missal_hocr.clean_missal_text(repaired_la)
        else:
            node["latin_text"] = "\n\n".join(
                missal_hocr.clean_missal_text(p) for p in repaired_la.split("\n\n") if p.strip()
            )
    repaired_text = missal_node_repairs.apply_node_repairs(local_id, text) or text
    if poetry and "\n" in repaired_text:
        node["text"] = _clean_multiline_preserve_lines(repaired_text)
    elif "\n" not in repaired_text:
        node["text"] = missal_hocr.clean_missal_text(repaired_text)
    else:
        node["text"] = "\n\n".join(
            missal_hocr.clean_missal_text(p) for p in repaired_text.split("\n\n") if p.strip()
        )
    if poetry:
        node["poetry"] = True
        if stanza_start:
            node["stanza_start"] = True
    clean_notes = [missal_hocr.clean_missal_text(n) for n in (notes or ()) if n and n.strip()]
    if clean_notes:
        node["notes"] = clean_notes
    if citation_parser is not None:
        sources = list(citation_sources) if citation_sources else [node["text"], *(clean_rubrics), *(clean_notes)]
        cits = extract_vulgate_citations(citation_parser, valid_dr_nodes or set(), sources)
        if cits:
            deduped_cits: List[Dict[str, str]] = []
            seen_cits: Set[str] = set()
            for c in cits:
                tgt = str(c.get("target") or "")
                if tgt and tgt not in seen_cits:
                    seen_cits.add(tgt)
                    deduped_cits.append(c)
            node["citations"] = deduped_cits
    return node


def ingest_intro_and_calendar(
    raw_pages: Sequence[str],
    page_numbers: Dict[int, str],
    citation_parser: CitationParser,
    valid_dr_nodes: Set[str],
) -> Dict[str, Any]:
    """Ingest `00_Introductory-and-Calendar.json` (`division="intro"`)."""
    div_id = "intro"
    div_title = "Introductory Rubrics and General Calendar"

    # Extract verified introductory & Notes prose directly from chOCR leaves.
    title_leaf = _clean_intro_leaf_text(raw_pages, 4)
    imprimatur_leaf = _clean_intro_leaf_text(raw_pages, 5)
    contents_leaf = _clean_intro_leaf_text(raw_pages, 6)
    changes_leaf = _clean_intro_leaf_text(raw_pages, 7)

    # Concatenate Notes and Directions across leaves 16..34 and split by section Roman numeral.
    notes_stream = " ".join(_clean_intro_leaf_text(raw_pages, i) for i in range(16, 35))
    if "Celebration of Mass" not in notes_stream or "Votive Masses" not in notes_stream:
        raise ValueError("Failed to verify Notes and Directions anchors in hOCR leaves 16..34.")

    section_specs: Tuple[Tuple[str, str, str], ...] = (
        ("note_01_celebration_of_mass", "I. Of the Celebration of Mass Generally", "I. Of the Celebration of Mass generally."),
        ("note_02_ecclesiastical_year", "II. The Ecclesiastical Year: Its Seasons and Feasts", "II. The Ecclesiastical Year: its Seasons and Feasts."),
        ("note_03_classification", "III. Classification of Sundays and Feasts", "III. Classification, &c., of Sundays and Feasts."),
        ("note_04_ordering_of_mass", "IV. The 'Ordering' of Mass", "IV. The 'Ordering' of Mass."),
        ("note_05_precedence_of_sunday", "V. Precedence of the Sunday", "V. Precedence of the Sunday."),
        ("note_06_weekdays", "VI. Week-days", "VI. Week-days."),
        ("note_07_saints_and_feast_days", "VII. Saints' and Other Feast-Days", "VII. Saints' and Other Feast-Days."),
        ("note_08_conventual_masses", "VIII. Conventual Masses", "VIII. Conventual Masses."),
        ("note_09_octaves", "IX. Octaves", "IX. Octaves."),
        ("note_10_masses_for_the_dead", "X. Masses for the Dead", "X. Masses for the Dead."),
        ("note_11_votive_masses", "XI. Votive Masses", "XI. Votive Masses."),
    )
    split_positions: List[Tuple[int, str, str]] = []
    search_from = 0
    for local_id, sec_title, anchor in section_specs:
        pos = notes_stream.find(anchor, search_from)
        if pos == -1:
            raise ValueError(f"Could not locate Notes & Directions section anchor {anchor!r} in leaves 16..34.")
        split_positions.append((pos, local_id, sec_title))
        search_from = pos + len(anchor)

    notes_nodes: List[Dict[str, Any]] = []
    for idx_s, (start_pos, local_id, sec_title) in enumerate(split_positions):
        end_pos = split_positions[idx_s + 1][0] if idx_s + 1 < len(split_positions) else len(notes_stream)
        body_text = notes_stream[start_pos:end_pos].strip()
        notes_nodes.append(
            _build_node(
                local_id=f"intro.notes.{local_id}",
                mass_id="intro.notes_and_directions",
                title=sec_title,
                text=body_text,
                citation_parser=citation_parser,
                valid_dr_nodes=valid_dr_nodes,
            )
        )

    # Extract Classification, Precedence Groups, Clashing Table, and Key (leaves 35..38).
    primary_sec_txt = _clean_intro_leaf_text(raw_pages, 35)
    groups_txt = _clean_intro_leaf_text(raw_pages, 36)
    key_txt = _clean_intro_leaf_text(raw_pages, 38)
    _ = missal_hocr.extract_page_plain_text(raw_pages[37])

    # Extract Movable Feasts rules from Section II (leaves 22..23) + archival scan note on p. xviii.
    movable_sec_text = notes_nodes[1]["text"]
    movable_idx = movable_sec_text.find("Of the Festivals and Seasons")
    movable_body = movable_sec_text[movable_idx:] if movable_idx != -1 else movable_sec_text

    # Verify calendar leaves 39..44 geometrically via missal_hocr before building chronological month nodes.
    cal_probe = "\n".join(
        f"{row['left_day']} {row['left_feast']} {row['right_day']} {row['right_feast']}"
        for c_idx in range(39, 45)
        for row in missal_hocr.extract_calendar_half_columns(raw_pages[c_idx])
    )
    if "JANUARY" not in cal_probe.upper() or "PHILIP NERI" not in cal_probe.upper():
        raise ValueError("Failed to verify General Calendar leaves 39..44 in hOCR stream.")

    regional_dir_text = _clean_intro_leaf_text(raw_pages, 44)
    cal_dir_pos = regional_dir_text.find("Calendars")
    if cal_dir_pos == -1:
        cal_dir_pos = regional_dir_text.find("England,")
    regional_clean = (
        "Regional and Religious-Order Calendars: England (p. 605), Scotland (p. 741), "
        "Ireland (p. 691), Benedictine Calendar (p. 629), Servite Calendar (p. 711), "
        "Jesuit Calendar (p. 649), United States of America (p. 821), Canada (p. 833), "
        "and Australasia (p. 838). Calendar for the Roman Clergy: The General Calendar "
        "(p. xix) holds good for the Roman Clergy, subject to the variations shown in the "
        "'Appendix for the Roman Clergy' (p. 767), which also gives the rite under which "
        "the feasts are observed."
    )

    mass_index: List[Dict[str, str]] = [
        {
            "division": div_id,
            "division_title": div_title,
            "mass_id": "intro.front_matter",
            "mass_title": "Front Matter, Imprimatur, and 1913-1914 Calendar Changes",
        },
        {
            "division": div_id,
            "division_title": div_title,
            "mass_id": "intro.notes_and_directions",
            "mass_title": "Notes and Directions (Divino Afflatu Rubrics I-XI)",
        },
        {
            "division": div_id,
            "division_title": div_title,
            "mass_id": "intro.precedence_and_occurrence",
            "mass_title": "Classification, Precedence, and Table of Clashing Feasts",
        },
        {
            "division": div_id,
            "division_title": div_title,
            "mass_id": "intro.movable_feasts",
            "mass_title": "Movable Feasts Rules and Archival Note on Table of Movable Feasts",
        },
        {
            "division": div_id,
            "division_title": div_title,
            "mass_id": "intro.general_calendar",
            "mass_title": "The General (Universal) Calendar and Regional Appendices",
        },
    ]

    nodes: List[Dict[str, Any]] = [
        _build_node(
            local_id="intro.front_matter.title_and_imprimatur",
            mass_id="intro.front_matter",
            title="Title Page, Nihil Obstat, Imprimatur, and 1913 Note",
            text=f"{title_leaf}\n\n{imprimatur_leaf}",
            notes=[
                "Leaves n4-n5 (unnumbered front matter); pre-1931 Westminster edition verified."
            ],
        ),
        _build_node(
            local_id="intro.front_matter.table_of_contents",
            mass_id="intro.front_matter",
            title="Table of Contents",
            text=contents_leaf,
            notes=["Leaf n6 (verso of Imprimatur)."],
        ),
        _build_node(
            local_id="intro.front_matter.calendar_changes_1913_1914",
            mass_id="intro.front_matter",
            title="General Church Calendar: Principal Changes (1913) and Feasts Outside the General Calendar (1914)",
            text=changes_leaf,
            notes=[
                "Leaf n7 (p. ia); embodies Pope St. Pius X Decree of October 28, 1913 and Papal Decree of April 28, 1914."
            ],
        ),
        *notes_nodes,
        _build_node(
            local_id="intro.precedence.primary_and_secondary",
            mass_id="intro.precedence_and_occurrence",
            title="Precedence of Feasts 1: Primary and Secondary Feasts",
            text=primary_sec_txt,
            notes=["Printed page xviid (leaf n35)."],
        ),
        _build_node(
            local_id="intro.precedence.feast_groups",
            mass_id="intro.precedence_and_occurrence",
            title="Precedence of Feasts 2: Groups (a) through (t) and Abbreviations",
            text=groups_txt,
            notes=["Printed page xviie (leaf n36)."],
        ),
        _build_node(
            local_id="intro.precedence.clashing_table_and_key",
            mass_id="intro.precedence_and_occurrence",
            title="Table as to the Clashing of Feasts and Key to Directions (1-14)",
            text=_format_clashing_table_text(key_txt),
            notes=["Printed pages xviif-xviig (leaves n37-n38)."],
        ),
        _build_node(
            local_id="intro.movable_feasts.computation_and_archival_note",
            mass_id="intro.movable_feasts",
            title="Movable Feasts Computus Rules and Table Note (1911-1940)",
            text=movable_body,
            notes=[
                "Archival scan note: In the Emmanuel College Internet Archive scan (romanmissaladapt00unknuoft), "
                "physical leaf pp. xviii-xix (containing the 1911-1940 Table of Movable Feasts referenced in "
                "Note II, p. x) is missing between leaf n38 (p. xviig) and leaf n39 (p. xx). Faint reverse "
                "bleed-through on leaf n38 confirms the original presence of the 1911-1940 table."
            ],
        ),
    ]

    for month_info in missal_repairs.GENERAL_CALENDAR_MONTHS:
        nodes.append(
            _build_node(
                local_id=f"intro.calendar.{month_info['id']}",
                mass_id="intro.general_calendar",
                title=f"General Calendar: {month_info['month']}",
                text=_format_calendar_month_text(month_info),
                notes=["Universal Church Calendar as revised under the Decree of October 28, 1913 (pp. xx-xxiv)."],
            )
        )

    nodes.append(
        _build_node(
            local_id="intro.calendar.13_regional_and_clergy_appendices",
            mass_id="intro.general_calendar",
            title="Directory of Regional, Religious-Order, and Roman Clergy Calendars",
            text=regional_clean,
            notes=["Printed leaf n44 (marked pp. xxv-xxxiv)."],
        )
    )

    return {
        "schema_version": "1.0.0",
        "work": WORK_SLUG,
        "work_title": WORK_TITLE,
        "division": div_id,
        "division_title": div_title,
        "mass_index": mass_index,
        "nodes": nodes,
    }


def _repair_zone_text(text: str, *, is_latin: bool, leaf_idx: int) -> str:
    """Repair one zone text string cleanly via shared token/glyph/fragment rules."""
    cleaned = missal_hocr.apply_missal_ocr_fixes(text, is_latin=is_latin)
    frags = missal_repairs.ORDO_FRAGMENT_REPAIRS.get((leaf_idx, is_latin), ()) + missal_repairs.ORDO_FRAGMENT_REPAIRS.get((leaf_idx, None), ())
    repaired = missal_repairs.repair_text_tokens(cleaned, is_latin=is_latin, fragment_repairs=frags)
    # Remove archaic verse indentation turnover bracket marks like `[blood`, `[tion`, `[ness`.
    repaired = re.sub(r"\s*\[([a-z]{2,})", r" \1", repaired)
    return missal_hocr.clean_missal_text(repaired)


def _split_before(text: str, marker: str) -> Tuple[str, str]:
    """Split `text` strictly before `marker`, raising loudly if `marker` is missing."""
    pos = text.find(marker)
    if pos == -1:
        raise ValueError(f"Expected boundary marker {marker!r} missing in: {text[:160]!r}")
    return text[:pos].strip(), text[pos:].strip()


def _split_after(text: str, marker: str) -> Tuple[str, str]:
    """Split `text` immediately after `marker`, raising loudly if `marker` is missing."""
    pos = text.find(marker)
    if pos == -1:
        raise ValueError(f"Expected boundary marker {marker!r} missing in: {text[:160]!r}")
    end = pos + len(marker)
    return text[:end].strip(), text[end:].strip()


def _extract_numbered_prayers_from_hocr(
    raw_pages: Sequence[str],
    slice_specs: Sequence[Tuple[int, int, int]],
    section_label: str,
) -> List[str]:
    """
    Extract numbered single-column occasional prayers (Collects, Secrets, or
    Post-Communions Nos. 1-13) with marginal titles from mixed-layout hOCR leaves.
    """
    line_records: List[Tuple[int, missal_hocr.HocrLine]] = []
    for leaf_idx, y_min, y_max in slice_specs:
        _, _, lines = missal_hocr.extract_page_lines(
            raw_pages[leaf_idx],
            strip_headers=True,
            merge_fragments=True,
        )
        for ln in lines:
            if y_min <= ln.y0 <= y_max:
                line_records.append((leaf_idx, ln))

    groups: List[List[Tuple[int, missal_hocr.HocrLine]]] = []
    for leaf_idx, ln in line_records:
        raw_txt = ln.text.strip()
        starts_num = (
            ln.x0 < 175
            and re.match(r"^(?:1[0-3]|[1-9]|J\.|«\.|R\.)(?:[.\-\s]+|$)", raw_txt) is not None
            and any((nxt.x0 - w.x1) >= 14 for w, nxt in zip(ln.words, ln.words[1:]) if w.x1 < 275)
        )
        if groups:
            prev_leaf, prev_ln = groups[-1][-1]
            y_gap = ln.y0 - prev_ln.y0 if leaf_idx == prev_leaf else 999
            prev_end_short = prev_ln.x1 < int(prev_ln.page_width * 0.84)
            prev_end_dot = prev_ln.text.rstrip().endswith((".", "&c.", "c.", "-.", "?"))
            same_page_break = (
                leaf_idx == prev_leaf
                and len(groups[-1]) >= 2
                and (
                    (y_gap >= 50 and (prev_end_short or (starts_num and prev_end_dot)))
                    or (y_gap >= 28 and prev_end_short and starts_num)
                )
            )
            new_page_break = (
                leaf_idx != prev_leaf
                and len(groups[-1]) >= 2
                and starts_num
            )
            should_break = same_page_break or new_page_break
        else:
            should_break = True

        if should_break:
            groups.append([(leaf_idx, ln)])
        else:
            groups[-1].append((leaf_idx, ln))

    if len(groups) != 13:
        preview = [g[0][1].text[:40] for g in groups]
        raise ValueError(f"Expected 13 {section_label} items, extracted {len(groups)}: {preview}")

    formatted: List[str] = []
    for item_num, grp in enumerate(groups, start=1):
        body_lines: List[str] = []
        for idx_in_grp, (_, ln) in enumerate(grp):
            if idx_in_grp <= 2 and ln.words:
                # Merge or skip drop-cap fragment sitting alone in left woodcut box.
                if len(ln.words) == 1 and ln.x0 >= 170 and ln.x1 <= 275:
                    continue
                if idx_in_grp == 0:
                    # On line 0, skip all left-margin rubric tokens (`x1 <= 268`) up to body start (`>= 268`),
                    # falling back cleanly when body starts slightly inside `x >= 250`.
                    cut = 0
                    for wi, w in enumerate(ln.words):
                        if w.x1 <= 266:
                            cut = wi + 1
                        else:
                            break
                    # Guard against clipping an uppercase opening word if the prayer has no marginal title (e.g. item 2).
                    if cut > 0 and item_num == 2 and section_label in ("collect", "secret", "postcommunion"):
                        cut = 1 if re.match(r"^2[.\-]?$", ln.words[0].text) else 0
                    body_words = [w.text for w in ln.words[cut:]]
                    b_txt = " ".join(body_words).strip()
                    if b_txt:
                        body_lines.append(b_txt)
                    continue
                else:
                    # Lines 1 and 2 have left marginalia ONLY when body is indented (`x0 >= 285`).
                    has_indent_jump = any(
                        w.x1 <= 285 and nxt.x0 >= 290 and (nxt.x0 - w.x1) >= 10
                        for w, nxt in zip(ln.words, ln.words[1:])
                    )
                    if ln.x0 >= 260 or has_indent_jump:
                        b_words = [w.text for w in ln.words if w.x0 >= 302]
                        if not b_words:
                            b_words = [w.text for w in ln.words if w.x0 >= 275]
                        b_txt = " ".join(b_words).strip()
                        if b_txt:
                            body_lines.append(b_txt)
                        continue
            body_lines.append(ln.text)

        body_raw = missal_hocr.dehyphenate_lines(body_lines)
        frag_key = f"{section_label}:{item_num}"
        item_frags = missal_repairs.COLLECTS_ITEM_REPAIRS.get(frag_key, ())
        clean_title = missal_repairs.ADDITIONAL_PRAYER_TITLES[item_num - 1]
        clean_body = missal_repairs.repair_text_tokens(
            missal_hocr.apply_missal_ocr_fixes(body_raw, is_latin=False),
            is_latin=False,
            fragment_repairs=item_frags,
        )
        formatted.append(f"{item_num}. {clean_title}: {clean_body}")
    return formatted


def _extract_leaf77_devotions(raw_pages: Sequence[str]) -> Tuple[str, str]:
    """
    Extract Devotions Before Mass (`y=600..1120`) and Thanksgiving After Mass
    including Ps. 150 (`y=1200..2250`, read left-column then right-column) from leaf 77.
    """
    pw, _, lines = missal_hocr.extract_page_lines(raw_pages[77], strip_headers=True, merge_fragments=True)
    gutter_x = pw * 0.51
    before_lines = [ln.text for ln in lines if 580 <= ln.y0 <= 1130]
    ps_left: List[str] = []
    ps_right: List[str] = []
    for ln in lines:
        if 1280 <= ln.y0 <= 1735:
            left_words = [w.text for w in ln.words if (w.x0 + w.x1) / 2.0 < gutter_x]
            right_words = [w.text for w in ln.words if (w.x0 + w.x1) / 2.0 >= gutter_x]
            if left_words:
                ps_left.append(" ".join(left_words))
            if right_words:
                ps_right.append(" ".join(right_words))
    closing_lines = [ln.text for ln in lines if 1780 <= ln.y0 <= 2280]

    frags_before = missal_repairs.ORDO_FRAGMENT_REPAIRS.get((77, "before"), ())
    before_txt = missal_repairs.repair_text_tokens(
        missal_hocr.apply_missal_ocr_fixes(missal_hocr.dehyphenate_lines(before_lines), is_latin=False),
        is_latin=False,
        fragment_repairs=frags_before,
    )
    frags_after = missal_repairs.ORDO_FRAGMENT_REPAIRS.get((77, "after"), ())
    ps_txt = missal_repairs.repair_text_tokens(
        missal_hocr.apply_missal_ocr_fixes(missal_hocr.dehyphenate_lines(ps_left + ps_right), is_latin=False),
        is_latin=False,
        fragment_repairs=frags_after,
    )
    closing_txt = missal_repairs.repair_text_tokens(
        missal_hocr.apply_missal_ocr_fixes(missal_hocr.dehyphenate_lines(closing_lines), is_latin=False),
        is_latin=False,
        fragment_repairs=frags_after,
    )
    thanksgiving_txt = f"A Thanksgiving after Mass. {ps_txt}\n\n{closing_txt}"
    return before_txt, thanksgiving_txt


def _extract_ordo_raw_pages(raw_pages: Sequence[str]) -> Dict[int, List[Dict[str, str]]]:
    """
    Parse every Ordo Missae and tipped-in Preface hOCR page geometrically via
    `missal_hocr.parse_two_column_page`, verifying structural page anchors.
    """
    target_leaves = [74, 77] + list(range(78, 110)) + [272, 662]
    parsed_pages: Dict[int, List[Dict[str, str]]] = {}
    for idx in target_leaves:
        if idx >= len(raw_pages):
            raise ValueError(f"Expected Ordo leaf index {idx}, only {len(raw_pages)} leaves in hOCR.")
        g_ovr = 730.0 if idx in MIXED_LAYOUT_ORDO_LEAVES else None
        _, _, _, zones = missal_hocr.parse_two_column_page(raw_pages[idx], gutter_override=g_ovr)
        out_zones: List[Dict[str, str]] = []
        for z in zones:
            if z.kind == "full":
                txt = _repair_zone_text(
                    missal_hocr.dehyphenate_lines(fl.full_text for fl in z.full_lines),
                    is_latin=False,
                    leaf_idx=idx,
                )
                if txt:
                    out_zones.append({"kind": "full", "text": txt})
            else:
                la = _repair_zone_text(
                    missal_hocr.dehyphenate_lines(z.left_lines),
                    is_latin=True,
                    leaf_idx=idx,
                )
                en = _repair_zone_text(
                    missal_hocr.dehyphenate_lines(z.right_lines),
                    is_latin=False,
                    leaf_idx=idx,
                )
                if la or en:
                    out_zones.append({"kind": "2col", "latin": la, "english": en})
        parsed_pages[idx] = out_zones
    return parsed_pages


def _verify_ordo_hocr_anchors(parsed_pages: Dict[int, List[Dict[str, str]]]) -> None:
    """Verify key liturgical anchors across extracted two-column Ordo leaves."""
    required_leaf_anchors: Tuple[Tuple[int, str], ...] = (
        (74, "ASPERGES"),
        (78, "JUDICA"),
        (79, "MISEREATUR"),
        (81, "GLORIA"),
        (85, "NICENE CREED"),
        (87, "OFFERIMUS"),
        (89, "SUSCIPE"),
        (91, "PREFACE"),
        (95, "SANCTUS"),
        (96, "Papa"),
        (97, "COMMUNICANTES"),
        (99, "CORPUS MEUM"),
        (100, "SUPPLICES"),
        (101, "MEMENTO"),
        (102, "LIBERA"),
        (103, "AGNUS"),
        (104, "PERCEPTIO"),
        (105, "Christi"),
        (108, "Trinitas"),
        (109, "Verbum"),
        (272, "Joseph"),
        (662, "mutatur"),
    )
    for idx, needle in required_leaf_anchors:
        blob = " ".join(
            f"{z.get('text', '')} {z.get('latin', '')} {z.get('english', '')}"
            for z in parsed_pages.get(idx, ())
        )
        if needle.lower() not in blob.lower():
            raise ValueError(f"Expected Ordo anchor {needle!r} missing from parsed hOCR leaf {idx}.")


def _extract_pre_line_block(raw_pages: Sequence[str], leaf_idx: int, y_min: int, y_max: int) -> str:
    """Extract and repair single-column lines inside `[y_min, y_max]` on one page."""
    _, _, lines = missal_hocr.extract_page_lines(raw_pages[leaf_idx], strip_headers=True, merge_fragments=True)
    subset = [ln.text for ln in lines if y_min <= ln.y0 <= y_max]
    txt = missal_hocr.dehyphenate_lines(subset)
    return _repair_zone_text(txt, is_latin=False, leaf_idx=leaf_idx)


def _merge_zones(zones: Iterable[Dict[str, str]]) -> Tuple[str, str]:
    """Concatenate Latin and English streams across an ordered sequence of `2col`/`full` zones."""
    lat_parts: List[str] = []
    eng_parts: List[str] = []
    for z in zones:
        if z["kind"] == "2col":
            if z.get("latin"):
                lat_parts.append(z["latin"])
            if z.get("english"):
                eng_parts.append(z["english"])
        elif z.get("text"):
            eng_parts.append(z["text"])
    la = missal_hocr.dehyphenate_lines(lat_parts)
    en = missal_hocr.dehyphenate_lines(eng_parts)
    return la, en


def ingest_ordinary_of_the_mass(
    raw_pages: Sequence[str],
    page_numbers: Dict[int, str],
    citation_parser: CitationParser,
    valid_dr_nodes: Set[str],
) -> Dict[str, Any]:
    """Ingest `01_Ordinary-of-the-Mass.json` (`division="ordo"`)."""
    div_id = "ordo"
    div_title = "The Ordinary and Canon of the Mass"
    parsed = _extract_ordo_raw_pages(raw_pages)
    _verify_ordo_hocr_anchors(parsed)

    before_devotion, after_devotion = _extract_leaf77_devotions(raw_pages)

    # 1. Asperges Me & Vidi Aquam (leaves 74, 77).
    asp_la, _ = _split_after(parsed[74][1]["latin"], "R. Amen.")
    _, vid_la_head = _split_before(parsed[74][1]["latin"], "VIDI")
    asp_en, _ = _split_after(parsed[74][1]["english"], "Through Christ our Lord. Amen.")
    _, vid_en_head = _split_before(parsed[74][1]["english"], "I SAW")
    vid_la = missal_hocr.dehyphenate_lines([vid_la_head, parsed[77][0]["latin"]])
    vid_en = missal_hocr.dehyphenate_lines([vid_en_head, parsed[77][0]["english"]])

    # 2. Preparatory Prayers through Creed (leaves 78..86).
    foot_la, foot_en = _merge_zones([parsed[78][2], parsed[78][4], parsed[79][0]])
    conf_la, conf_en = _merge_zones([parsed[79][2], parsed[80][0]])
    introit_rubric = _repair_zone_text(
        missal_hocr.dehyphenate_lines(
            [
                parsed[80][1]["text"],
                parsed[80][2]["latin"],
                parsed[80][2]["english"],
                parsed[80][3]["text"],
            ]
        ),
        is_latin=False,
        leaf_idx=80,
    )
    kyrie_rubric, kyrie_la_tail = _split_after(parsed[81][0]["text"], "Clerk:")
    kyrie_la = missal_hocr.dehyphenate_lines([kyrie_la_tail, parsed[81][1]["latin"]])
    kyrie_en_tail, gloria_rubric = _split_after(parsed[81][2]["text"], "mercy on us.")
    kyrie_en = missal_hocr.dehyphenate_lines([parsed[81][1]["english"], kyrie_en_tail])

    add_coll_rubric = _extract_pre_line_block(raw_pages, 82, 0, 1840)
    add_collects_items = _extract_numbered_prayers_from_hocr(
        raw_pages, [(82, 1845, 9999), (83, 0, 9999), (84, 0, 1220)], "collect"
    )
    _, epistle_rubric = _split_before(parsed[84][2]["text"], "AT THE EPISTLE")
    gosp_la, gosp_en = _merge_zones([parsed[84][3], parsed[85][0], parsed[85][2]])
    credo_la, credo_en = _merge_zones([parsed[85][4], parsed[86][0]])

    # 3. Offertory through Additional Secrets (leaves 86..91).
    off_rubric_parts = []
    for zi in range(1, 6):
        z = parsed[86][zi]
        off_rubric_parts.append(z["text"] if z["kind"] == "full" else f"{z['latin']} {z['english']}")
    off_rubric_all = missal_hocr.dehyphenate_lines(off_rubric_parts)
    off_host_la = missal_hocr.dehyphenate_lines([parsed[86][6]["latin"], _split_before(parsed[87][0]["latin"], "DEUS, qui")[0]])
    off_host_en = missal_hocr.dehyphenate_lines([parsed[86][6]["english"], _split_before(parsed[87][0]["english"], "O GOD, who")[0]])
    chalice_la_87 = _split_before(parsed[87][0]["latin"], "DEUS, qui")[1]
    chalice_en_87 = _split_before(parsed[87][0]["english"], "O GOD, who")[1]
    veni_la, inc_la = _split_before(parsed[88][0]["latin"], "PER intercessionem")
    veni_en, inc_en = _split_before(parsed[88][0]["english"], "THROUGH the intercession")
    chalice_la = missal_hocr.dehyphenate_lines([chalice_la_87, _split_after(veni_la, "praeparatum.")[0]])
    chalice_en = missal_hocr.dehyphenate_lines([chalice_en_87, _split_before(veni_en, "Name.")[0] + " Name." if "Name." in veni_en else veni_en])

    lav_la, lav_en = _merge_zones([parsed[88][2], parsed[89][0]])
    tri_tail_raw, secret_tail = _split_before(parsed[90][1]["text"], "THE PRAYER CALLED SECRET")
    tri_la_base, tri_en_base = _merge_zones([parsed[89][2], parsed[90][0]])
    tri_la = missal_hocr.dehyphenate_lines([tri_la_base, "totiusque Ecclesiae suae. P. Amen."])
    tri_en = missal_hocr.dehyphenate_lines([tri_en_base, "that of the whole of His holy Church. Amen."])
    secret_rubric_raw = _split_before(secret_tail, "1.")[0]
    add_secrets_items = _extract_numbered_prayers_from_hocr(
        raw_pages, [(90, 715, 9999), (91, 0, 1280)], "secret"
    )

    # 4. Prefaces and Sanctus (leaves 91..95, 272, 662).
    pref_intro_raw, pref_body_91 = _split_before(parsed[91][4]["text"], "THE PREFACE.")
    pref_rubric, pref_diag_lead = _split_after(pref_body_91, "words,")
    pref1_rubric_la, pref1_la_head = _split_before(parsed[91][5]["latin"], "VERE dignum")
    pref_diag_la = _split_before(pref1_rubric_la, "1. On")[0].strip()
    pref_diag_en, pref1_en_tail = _split_before(parsed[91][5]["english"], "and all Sundays")
    pref1_en_head = _split_before(pref1_en_tail, "IT is truly")[1] if "IT is truly" in pref1_en_tail else pref1_en_tail
    pref1_la = missal_hocr.dehyphenate_lines([pref1_la_head, parsed[92][0]["latin"]])
    pref1_en = missal_hocr.dehyphenate_lines([pref1_en_head, parsed[92][0]["english"]])

    pref345_la_3, pref45_la = _split_before(parsed[93][1]["latin"], "4. On")
    pref4_la, pref5_la = _split_before(pref45_la, "5. From")
    pref345_en_3, pref45_en = _split_before(parsed[93][1]["english"], "Octave.")
    pref4_en, pref5_en = _split_before(pref45_en, "Passion-Sunday")

    pref6_la, pref7_la_head = _split_before(parsed[93][3]["latin"], "7.")
    pref6_en, pref7_en_head = _split_before(parsed[93][3]["english"], "Ascension")
    pref7_la_tail, pref8_la = _split_before(parsed[94][0]["latin"], "8. From")
    pref7_en_tail, pref8_en = _split_before(parsed[94][0]["english"], "Whitsun-Eve")
    pref7_la = missal_hocr.dehyphenate_lines([_split_before(pref7_la_head, "et justum")[1] if "From Holy" in pref7_la_head else pref7_la_head, pref7_la_tail])
    pref7_en = missal_hocr.dehyphenate_lines([_split_before(pref7_en_head, "It is truly")[1] if "It is truly" in pref7_en_head else pref7_en_head, pref7_en_tail])

    pref10_la_tail, pref11_sanctus_la = _split_before(parsed[95][0]["latin"], "11. On feasts")
    pref10_en_tail, pref11_sanctus_en = _split_before(parsed[95][0]["english"], "11. On feasts" if "11. On feasts" in parsed[95][0]["english"] else "It is truly meet and just, right and salutary, suppliantly")
    pref10_la = missal_hocr.dehyphenate_lines([parsed[94][4]["latin"], pref10_la_tail])
    pref10_en = missal_hocr.dehyphenate_lines([parsed[94][4]["english"], pref10_en_tail])
    pref11_la, sanctus_la = _split_before(pref11_sanctus_la, "SANCTUS")
    pref11_en, sanctus_en = _split_before(pref11_sanctus_en, "HOLY,")

    pref12_la = parsed[272][2]["latin"]
    pref12_en = parsed[272][2]["english"]
    pref13_la, _ = _merge_zones([parsed[662][1], parsed[662][2], parsed[662][3]])
    pref13_la_2, pref13_en_2 = _merge_zones([parsed[662][1], parsed[662][3]])
    pref13_full_la = missal_hocr.dehyphenate_lines([_split_after(parsed[662][0]["text"], "Requiem Masses.")[1], pref13_la_2])
    pref13_full_en = missal_hocr.dehyphenate_lines([parsed[662][1]["english"], parsed[662][2]["text"], parsed[662][3]["english"]])

    # 5. Canon of the Mass (leaves 96..101).
    comm_main_la = missal_hocr.dehyphenate_lines([parsed[97][0]["latin"], parsed[98][0]["latin"]])
    comm_main_en = missal_hocr.dehyphenate_lines([parsed[97][0]["english"], parsed[98][0]["english"]])
    comm_oct_la, comm_oct_en = parsed[97][2]["latin"], parsed[97][2]["english"]
    hanc_cat_la, hanc_cat_en = _merge_zones([parsed[98][4], parsed[98][5]])
    elev_1_la, elev_1_en = _merge_zones([parsed[99][2], parsed[99][3], parsed[99][4]])
    elev_2_la, elev_2_en = _merge_zones([parsed[99][6], parsed[99][7], parsed[99][8], parsed[99][9], parsed[99][10]])

    # 6. Communion & Concluding Rites (leaves 102..109 + 77).
    pater_la, pater_en = _merge_zones([parsed[102][0], parsed[103][0]])
    comm_prep_la_104, comm_priest_la_104 = _split_before(parsed[104][0]["latin"], "AT THE COMMUNION.")
    comm_prep_en_104, comm_priest_en_104 = _split_before(parsed[104][0]["english"], "AT THE COMMUNION." if "AT THE COMMUNION." in parsed[104][0]["english"] else "I WILL take")
    agnus_block_la, agnus_block_en = _merge_zones([parsed[103][2], parsed[103][4]])
    comm_prep_la = missal_hocr.dehyphenate_lines([agnus_block_la, comm_prep_la_104])
    comm_prep_en = missal_hocr.dehyphenate_lines([agnus_block_en, comm_prep_en_104])
    comm_priest_la = comm_priest_la_104
    comm_priest_en = missal_hocr.dehyphenate_lines([comm_priest_en_104, parsed[105][0]["english"]])

    abl_la, abl_en = _merge_zones([parsed[105][4], parsed[106][0]])
    post_rubric_txt = _split_before(parsed[106][1]["text"], "1.")[0].strip()
    add_post_items = _extract_numbered_prayers_from_hocr(
        raw_pages, [(106, 590, 9999), (107, 0, 1610)], "postcommunion"
    )
    ite_la, ite_en = _merge_zones([parsed[107][1], parsed[107][2], parsed[108][0], parsed[108][2]])
    lastg_la, lastg_en = _merge_zones([parsed[108][4], parsed[109][0]])
    sov_la, sov_en = parsed[109][2]["latin"], parsed[109][2]["english"]

    mass_index: List[Dict[str, str]] = [
        {"division": div_id, "division_title": div_title, "mass_id": "ordo.asperges", "mass_title": "Asperges Me and Vidi Aquam"},
        {"division": div_id, "division_title": div_title, "mass_id": "ordo.preparatory", "mass_title": "Preparatory Prayers, Kyrie, Gloria, Collects, Epistle, Gospel, and Creed"},
        {"division": div_id, "division_title": div_title, "mass_id": "ordo.offertory", "mass_title": "Offertory, Lavabo, Orate Fratres, and Additional Secrets"},
        {"division": div_id, "division_title": div_title, "mass_id": "ordo.prefaces", "mass_title": "The Prefaces and Sanctus"},
        {"division": div_id, "division_title": div_title, "mass_id": "ordo.canon", "mass_title": "The Canon of the Mass (Te Igitur through Per Ipsum)"},
        {"division": div_id, "division_title": div_title, "mass_id": "ordo.communion", "mass_title": "Pater Noster, Agnus Dei, Communion, and Private Devotions"},
        {"division": div_id, "division_title": div_title, "mass_id": "ordo.concluding", "mass_title": "Ablutions, Dismissal, Last Gospel, and Thanksgiving After Mass"},
    ]

    def n(
        local_id: str,
        mass_id: str,
        title: str,
        text: str,
        *,
        latin_text: Optional[str] = None,
        latin_incipit: Optional[str] = None,
        rubrics: Sequence[str] = (),
        notes: Sequence[str] = (),
        poetry: bool = False,
    ) -> Dict[str, Any]:
        return _build_node(
            local_id=local_id,
            mass_id=mass_id,
            title=title,
            text=text,
            latin_text=latin_text,
            latin_incipit=latin_incipit,
            rubrics=rubrics,
            notes=notes,
            poetry=poetry,
            citation_parser=citation_parser,
            valid_dr_nodes=valid_dr_nodes,
        )

    nodes: List[Dict[str, Any]] = [
        # Chunk 1: Asperges
        n("ordo.asperges.01_asperges_me", "ordo.asperges", "Asperges Me", asp_en, latin_text=asp_la, latin_incipit="Asperges me, Domine", rubrics=[parsed[74][0]["text"]], notes=["Antiphon and Psalm verse cite Ps. 50:9, 3; versicle Ostende nobis cites Ps. 84:8."]),
        n("ordo.asperges.02_vidi_aquam", "ordo.asperges", "Vidi Aquam (Paschaltide)", vid_en, latin_text=vid_la, latin_incipit="Vidi aquam egredientem", rubrics=["2. From Easter to Whitsunday inclusively.", parsed[77][1]["text"]], notes=["Antiphon and Psalm verse cite Ezech. 47:1-2 and Ps. 117:1."]),

        # Chunk 2: Preparatory through Creed
        n("ordo.preparatory.00_devotions_before_mass", "ordo.preparatory", "Devotions Before Mass", before_devotion, rubrics=["Private prayer for the laity before Mass (p. 2)."]),
        n("ordo.preparatory.01_prayers_at_foot_of_altar", "ordo.preparatory", "Prayers at the Foot of the Altar (Introibo and Judica Me)", foot_en, latin_text=foot_la, latin_incipit="In nomine Patris", rubrics=[parsed[78][1]["text"], parsed[78][3]["text"]], notes=["Recites Ps. 42:1-5 (Psalm 43 in modern numbering) and Ps. 123:8."]),
        n("ordo.preparatory.02_confiteor_and_absolution", "ordo.preparatory", "Confiteor, Absolution, and Prayers Ascending the Altar", conf_en, latin_text=conf_la, latin_incipit="Confiteor Deo omnipotenti", rubrics=[parsed[79][1]["text"]], notes=["Versicles Deus, tu conversus and Ostende nobis cite Ps. 84:7-8."]),
        n("ordo.preparatory.03_introit_and_kyrie", "ordo.preparatory", "Introit Rubrics and Kyrie Eleison", kyrie_en, latin_text=kyrie_la, latin_incipit="Kyrie eleison", rubrics=[introit_rubric, kyrie_rubric]),
        n("ordo.preparatory.04_gloria_in_excelsis", "ordo.preparatory", "Gloria in Excelsis Deo", parsed[81][3]["english"], latin_text=parsed[81][3]["latin"], latin_incipit="Gloria in excelsis Deo", rubrics=[gloria_rubric, parsed[81][4]["text"]], notes=["Opening hymn cites Luke 2:14."]),
        n("ordo.preparatory.05_additional_collects", "ordo.preparatory", "Additional Collects (Rules, Seasons, and Prayers 1-13)", "\n\n".join(add_collects_items), rubrics=[add_coll_rubric]),
        n("ordo.preparatory.06_epistle_and_gospel_prayers", "ordo.preparatory", "Epistle Rubrics, Munda Cor Meum, and Gospel", gosp_en, latin_text=gosp_la, latin_incipit="Munda cor meum", rubrics=[epistle_rubric, parsed[85][1]["text"]], notes=["Munda cor meum cites Isa. 6:6-7."]),
        n("ordo.preparatory.07_nicene_creed", "ordo.preparatory", "The Nicene Creed (Credo)", credo_en, latin_text=credo_la, latin_incipit="Credo in unum Deum", rubrics=[parsed[85][3]["text"]]),

        # Chunk 3: Offertory through Additional Secrets
        n("ordo.offertory.01_offertory_verse_and_host", "ordo.offertory", "Offertory Verse Rubrics and Offering of the Host", off_host_en, latin_text=off_host_la, latin_incipit="Suscipe, sancte Pater", rubrics=[off_rubric_all], notes=["Substitute Offertory verse ('Perfect Thou my goings in Thy paths') cites Ps. 16:5-6."]),
        n("ordo.offertory.02_water_wine_and_chalice", "ordo.offertory", "Mingling of Water and Wine, Offering of the Chalice, and Veni Sanctificator", chalice_en, latin_text=chalice_la, latin_incipit="Deus, qui humanae substantiae"),
        n("ordo.offertory.03_incensation_prayers", "ordo.offertory", "Prayers at the Incensation (Solemn Mass)", inc_en, latin_text=inc_la, latin_incipit="Per intercessionem beati Michaelis", rubrics=["At Solemn Masses the Bread and the Altar are here incensed, with the following Prayers:"], notes=["Dirigatur and Pone, Domine cite Ps. 140:2-4."]),
        n("ordo.offertory.04_lavabo", "ordo.offertory", "At the Lavabo (Washing of Hands)", lav_en, latin_text=lav_la, latin_incipit="Lavabo inter innocentes", rubrics=[parsed[88][1]["text"]], notes=["Liturgical Psalm text from Ps. 25:6-12."]),
        n("ordo.offertory.05_suscipe_sancta_trinitas_and_orate_fratres", "ordo.offertory", "Suscipe, Sancta Trinitas and Orate, Fratres", tri_en, latin_text=tri_la, latin_incipit="Suscipe, sancta Trinitas", rubrics=[parsed[89][1]["text"]]),
        n("ordo.offertory.06_additional_secrets", "ordo.offertory", "The Secret Prayer Rubric and Additional Secrets (1-13)", "\n\n".join(add_secrets_items), rubrics=[secret_rubric_raw]),

        # Chunk 4: Prefaces and Sanctus
        n("ordo.prefaces.00_dialogue", "ordo.prefaces", "The Preface Dialogue (Sursum Corda)", pref_diag_en, latin_text=pref_diag_la, latin_incipit="Per omnia saecula saeculorum", rubrics=[pref_rubric]),
        n("ordo.prefaces.01_trinity", "ordo.prefaces", "1. Preface of the Most Holy Trinity", pref1_en, latin_text=pref1_la, latin_incipit="Vere dignum et justum est", rubrics=["On Trinity Sunday and all Sundays which have none proper."]),
        n("ordo.prefaces.02_common", "ordo.prefaces", "2. Common Preface", parsed[92][2]["english"], latin_text=parsed[92][2]["latin"], latin_incipit="Vere dignum et justum est", rubrics=[parsed[92][1]["text"]], notes=["For Requiem Masses after April 9, 1919, see Preface No. 13 (decree of Pope Benedict XV)."]),
        n("ordo.prefaces.03_nativity", "ordo.prefaces", "3. Preface of the Nativity", pref345_en_3, latin_text=pref345_la_3, latin_incipit="Quia per incarnati Verbi mysterium", rubrics=[parsed[93][0]["text"]]),
        n("ordo.prefaces.04_epiphany", "ordo.prefaces", "4. Preface of the Epiphany", pref4_en, latin_text=pref4_la, latin_incipit="Quia cum Unigenitus tuus", rubrics=["On the Epiphany, and during its Octave. Begin as at No. 3."]),
        n("ordo.prefaces.05_lent", "ordo.prefaces", "5. Preface of Lent", pref5_en, latin_text=pref5_la, latin_incipit="Qui corporali jejunio", rubrics=["From Ash-Wednesday to Passion-Sunday exclusively. Begin as at No. 3."]),
        n("ordo.prefaces.06_holy_cross", "ordo.prefaces", "6. Preface of the Holy Cross", pref6_en, latin_text=pref6_la, latin_incipit="Qui salutem humani generis", rubrics=[parsed[93][2]["text"]]),
        n("ordo.prefaces.07_easter", "ordo.prefaces", "7. Preface of Easter", pref7_en, latin_text=pref7_la, latin_incipit="Te quidem, Domine, omni tempore", rubrics=["From Holy Saturday to Ascension Eve."]),
        n("ordo.prefaces.08_ascension", "ordo.prefaces", "8. Preface of the Ascension", pref8_en, latin_text=pref8_la, latin_incipit="Qui post Resurrectionem suam", rubrics=["From Ascension Day to Whitsun-Eve exclusively. Begin as at No. 3."]),
        n("ordo.prefaces.09_pentecost", "ordo.prefaces", "9. Preface of Pentecost", parsed[94][2]["english"], latin_text=parsed[94][2]["latin"], latin_incipit="Qui ascendens super omnes coelos", rubrics=[parsed[94][1]["text"]]),
        n("ordo.prefaces.10_blessed_virgin", "ordo.prefaces", "10. Preface of the Blessed Virgin Mary", pref10_en, latin_text=pref10_la, latin_incipit="Et te in Festivitate beatae Mariae", rubrics=[parsed[94][3]["text"]]),
        n("ordo.prefaces.11_apostles", "ordo.prefaces", "11. Preface of the Apostles", pref11_en, latin_text=pref11_la, latin_incipit="Te, Domine, suppliciter exorare", rubrics=["On feasts of Apostles and Evangelists (Dec. 27th excepted), and their Octaves."]),
        n("ordo.prefaces.12_st_joseph", "ordo.prefaces", "12. Preface of St. Joseph (Decree of April 9, 1919)", pref12_en, latin_text=pref12_la, latin_incipit="Et te in Festivitate beati Joseph", rubrics=[parsed[272][1]["text"]], notes=["Tipped-in p. 192A (leaf n272); decreed by Pope Benedict XV on April 9, 1919."]),
        n("ordo.prefaces.13_requiem", "ordo.prefaces", "13. Preface in Masses for the Dead (Decree of April 9, 1919)", pref13_full_en, latin_text=pref13_full_la, latin_incipit="In quo nobis spes beatae resurrectionis", rubrics=["By decree dated April 9th, 1919, Pope Benedict XV published this Preface for all Requiem Masses (leaf n662)."]),
        n("ordo.prefaces.14_sanctus", "ordo.prefaces", "Sanctus and Benedictus", sanctus_en, latin_text=sanctus_la, latin_incipit="Sanctus, Sanctus, Sanctus", notes=["Cites Isa. 6:3, Ps. 117:26, and Matt. 21:9."]),

        # Chunk 5: Canon of the Mass
        n("ordo.canon.01_te_igitur_and_memento_living", "ordo.canon", "Te Igitur and Memento of the Living", parsed[96][1]["english"], latin_text=parsed[96][1]["latin"], latin_incipit="Te igitur, clementissime Pater", rubrics=[parsed[96][0]["text"]]),
        n("ordo.canon.02_communicantes", "ordo.canon", "Communicantes and Proper Octave Inserts", f"{comm_main_en}\n\nProper Octave Clauses:\n{comm_oct_en}", latin_text=f"{comm_main_la}\n\n{comm_oct_la}", latin_incipit="Communicantes, et memoriam venerantes", rubrics=[parsed[97][1]["text"]]),
        n("ordo.canon.03_hanc_igitur_and_quam_oblationem", "ordo.canon", "Hanc Igitur and Quam Oblationem", f"{parsed[98][2]['english']}\n\nEaster and Whitsun Insertion:\n{hanc_cat_en}", latin_text=f"{parsed[98][2]['latin']}\n\n{hanc_cat_la}", latin_incipit="Hanc igitur oblationem", rubrics=[parsed[98][1]["text"], parsed[98][3]["text"]]),
        n("ordo.canon.04_consecration", "ordo.canon", "Qui Pridie (The Consecration of the Bread and Chalice)", parsed[99][0]["english"], latin_text=parsed[99][0]["latin"], latin_incipit="Qui pridie quam pateretur", notes=["Words of Institution cite Matt. 26:26-28 and 1 Cor. 11:24-25."]),
        n("ordo.canon.05_elevation_devotions", "ordo.canon", "Private Devotions at the Elevation: Ave, Caro Christi Cara and O Pie Pellicane", f"{elev_1_en}\n\n{elev_2_en}", latin_text=f"{elev_1_la}\n\n{elev_2_la}", latin_incipit="Ave, Caro Christi cara", rubrics=[parsed[99][1]["text"], parsed[99][5]["text"]], poetry=True),
        n("ordo.canon.06_unde_et_memores_to_supplices", "ordo.canon", "Unde et Memores, Supra Quae, and Supplices Te Rogamus", parsed[100][1]["english"], latin_text=parsed[100][1]["latin"], latin_incipit="Unde et memores, Domine", rubrics=[parsed[100][0]["text"]]),
        n("ordo.canon.07_memento_dead_and_nobis_quoque", "ordo.canon", "Memento of the Dead, Nobis Quoque Peccatoribus, and Doxology", missal_hocr.dehyphenate_lines([parsed[101][0]["english"], parsed[101][2]["english"]]), latin_text=missal_hocr.dehyphenate_lines([parsed[101][0]["latin"], parsed[101][2]["latin"]]), latin_incipit="Memento etiam, Domine", rubrics=[parsed[101][1]["text"]]),

        # Chunk 6: Communion
        n("ordo.communion.01_pater_noster_libera_and_pax", "ordo.communion", "Pater Noster, Libera Nos, and Pax Domini", pater_en, latin_text=pater_la, latin_incipit="Praeceptis salutaribus moniti", notes=["The Lord's Prayer cites Matt. 6:9-13; Pax Domini cites John 14:27."]),
        n("ordo.communion.02_agnus_dei_and_prayers_before_communion", "ordo.communion", "Agnus Dei and Prayers Before Communion", comm_prep_en, latin_text=comm_prep_la, latin_incipit="Agnus Dei, qui tollis peccata mundi", rubrics=[parsed[103][1]["text"], parsed[103][3]["text"]]),
        n("ordo.communion.03_priests_and_laitys_communion", "ordo.communion", "At the Communion (Priest and Laity)", comm_priest_en, latin_text=comm_priest_la, latin_incipit="Panem coelestem accipiam", notes=["Quotes Ps. 115:3-4 and Matt. 8:8."]),
        n("ordo.communion.04_ave_verum_and_anima_christi", "ordo.communion", "Private Devotions After Communion: Ave Verum Corpus and Anima Christi", parsed[105][2]["english"], latin_text=parsed[105][2]["latin"], latin_incipit="Ave verum Corpus", rubrics=[parsed[105][1]["text"]], poetry=True),

        # Chunk 7: Concluding Rites
        n("ordo.concluding.01_ablutions_and_additional_postcommunions", "ordo.concluding", "The Ablutions, Post-Communion Rubric, and Additional Post-Communions (1-13)", f"{abl_en}\n\n" + "\n\n".join(add_post_items), latin_text=abl_la, latin_incipit="Quod ore sumpsimus, Domine", rubrics=[parsed[105][3]["text"], post_rubric_txt]),
        n("ordo.concluding.02_ite_missa_est_placeat_and_blessing", "ordo.concluding", "Dismissal (Ite, Missa Est), Placeat Tibi, and Final Blessing", ite_en, latin_text=ite_la, latin_incipit="Ite, missa est", rubrics=[parsed[108][1]["text"]]),
        n("ordo.concluding.03_last_gospel", "ordo.concluding", "The Last Gospel (John 1:1-14)", lastg_en, latin_text=lastg_la, latin_incipit="Initium sancti Evangelii secundum Joannem", rubrics=[parsed[108][3]["text"]], notes=["Gospel pericope: John 1:1-14."]),
        n("ordo.concluding.04_prayer_for_the_sovereign", "ordo.concluding", "Prayer for the Sovereign (Domine, Salvum Fac Regem)", sov_en, latin_text=sov_la, latin_incipit="Domine, salvum fac Regem nostrum", rubrics=[parsed[109][1]["text"]], notes=["Versicle cites Ps. 19:9; prayer cites John 14:6."]),
        n("ordo.concluding.05_thanksgiving_after_mass", "ordo.concluding", "Devotions: A Thanksgiving After Mass (Ps. 150)", after_devotion, rubrics=["Printed on p. 2 (leaf n77) for private devotion after Mass."], notes=["Recites Ps. 150."]),
    ]

    return {
        "schema_version": "1.0.0",
        "work": WORK_SLUG,
        "work_title": WORK_TITLE,
        "division": div_id,
        "division_title": div_title,
        "mass_index": mass_index,
        "nodes": nodes,
    }


def ingest_tempora_advent_lent(
    raw_pages: Sequence[str],
    page_numbers: Dict[int, str],
    citation_parser: CitationParser,
    valid_dr_nodes: Set[str],
) -> Dict[str, Any]:
    """Ingest `02_Proper-of-the-Season-Advent-to-Holy-Saturday.json` (`division="tempora"`)."""
    return missal_tempora_parser.build_temporal_division(
        specs=missal_tempora_spec.TEMPORA_ADVENT_LENT_SPECS,
        raw_pages=raw_pages,
        citation_parser=citation_parser,
        valid_dr_nodes=valid_dr_nodes,
        work_slug=WORK_SLUG,
        work_title=WORK_TITLE,
        division_title="The Proper of the Season: Advent Sunday to Holy Saturday",
        division_file_id="tempora_advent_lent",
        build_node_fn=_build_node,
    )


def ingest_tempora_easter_pentecost(
    raw_pages: Sequence[str],
    page_numbers: Dict[int, str],
    citation_parser: CitationParser,
    valid_dr_nodes: Set[str],
) -> Dict[str, Any]:
    """Ingest `03_Proper-of-the-Season-Easter-to-Pentecost-24.json` (`division="tempora"`)."""
    return missal_tempora_parser.build_temporal_division(
        specs=missal_tempora_spec.TEMPORA_EASTER_PENTECOST_SPECS,
        raw_pages=raw_pages,
        citation_parser=citation_parser,
        valid_dr_nodes=valid_dr_nodes,
        work_slug=WORK_SLUG,
        work_title=WORK_TITLE,
        division_title="The Proper of the Season: Easter Sunday to the 24th Sunday after Pentecost",
        division_file_id="tempora_easter_pentecost",
        build_node_fn=_build_node,
    )


def ingest_sancti_winter_spring(
    raw_pages: Sequence[str],
    page_numbers: Dict[int, str],
    citation_parser: CitationParser,
    valid_dr_nodes: Set[str],
) -> Dict[str, Any]:
    """Ingest `04_Proper-of-the-Saints-Winter-Spring.json` (`division="sancti"`)."""
    return missal_sancti_parser.build_sancti_division(
        specs=tuple(
            spec for n, months in SANCTI_EMITTED_SLICES for spec in missal_sancti_spec.specs_for_slice(n, months)
        ),
        raw_pages=raw_pages,
        citation_parser=citation_parser,
        valid_dr_nodes=valid_dr_nodes,
        work_slug=WORK_SLUG,
        work_title=WORK_TITLE,
        division_title="Proper of the Saints (Winter-Spring: November 29 to June 30)",
        division_file_id="sancti_winter_spring",
        build_node_fn=_build_node,
        repo_root=REPO_ROOT,
    )


def ingest_sancti_summer_autumn(
    raw_pages: Sequence[str],
    page_numbers: Dict[int, str],
    citation_parser: CitationParser,
    valid_dr_nodes: Set[str],
) -> Dict[str, Any]:
    """Ingest `05_Proper-of-the-Saints-Summer-Autumn.json` (`division="sancti"`)."""
    division = missal_sancti_parser.build_sancti_division(
        specs=tuple(
            spec
            for n, months in SANCTI_SUMMER_EMITTED_SLICES
            for spec in missal_sancti_summer_spec.specs_for_slice(n, months)
        ),
        raw_pages=raw_pages,
        citation_parser=citation_parser,
        valid_dr_nodes=valid_dr_nodes,
        work_slug=WORK_SLUG,
        work_title=WORK_TITLE,
        division_title="Proper of the Saints (Summer-Autumn: July 1 to November 28)",
        division_file_id="sancti_summer_autumn",
        build_node_fn=_build_node,
        repo_root=REPO_ROOT,
    )
    # Document the single camera-skipped spread (pp. 552 and 552A) supplemented from
    # the pre-1931 1910 Fifteenth Edition R. and T. Washbourne sibling scan.
    note_p552 = (
        "Transcribed from the 1910 Fifteenth Edition R. and T. Washbourne sibling scan "
        "(p. 552) for the single spread omitted by the Twenty-first Edition camera scan."
    )
    note_p552a = (
        "Transcribed from the 1910 Fifteenth Edition R. and T. Washbourne sibling scan "
        "(p. 552A) for the single spread omitted by the Twenty-first Edition camera scan."
    )
    p552_ids = {
        "roman-missal:sancti.11_24_st_john_of_the_cross.commemoration_secret",
        "roman-missal:sancti.11_24_st_john_of_the_cross.commemoration_postcommunion",
        "roman-missal:sancti.11_25_st_catherine.mass_reference",
        "roman-missal:sancti.11_25_st_catherine.collect",
        "roman-missal:sancti.11_26_st_silvester_abbot.mass_reference",
        "roman-missal:sancti.11_26_st_silvester_abbot.collect",
        "roman-missal:sancti.11_26_st_silvester_abbot.commemoration_collect",
        "roman-missal:sancti.11_26_st_silvester_abbot.secret",
    }
    p552a_ids = {
        "roman-missal:sancti.11_26_st_silvester_abbot.postcommunion",
    }
    for node in division["nodes"]:
        nid = node["id"]
        if nid in p552_ids:
            node["notes"] = [note_p552]
        elif nid in p552a_ids:
            node["notes"] = [note_p552a]
    return division


def ingest_common_of_saints(
    raw_pages: Sequence[str],
    page_numbers: Dict[int, str],
    citation_parser: CitationParser,
    valid_dr_nodes: Set[str],
) -> Dict[str, Any]:
    """Ingest `06_Common-of-the-Saints.json` (`division="commune"`)."""
    return missal_commune_votive_parser.build_commune_or_votive_division(
        specs=missal_commune_votive_spec.COMMUNE_SPECS,
        raw_pages=raw_pages,
        citation_parser=citation_parser,
        valid_dr_nodes=valid_dr_nodes,
        work_slug=WORK_SLUG,
        work_title=WORK_TITLE,
        division_id="commune",
        division_title="The Common of Saints and Dedication of a Church",
        division_file_id="commune",
        build_node_fn=_build_node,
    )


def ingest_votive_and_dead(
    raw_pages: Sequence[str],
    page_numbers: Dict[int, str],
    citation_parser: CitationParser,
    valid_dr_nodes: Set[str],
) -> Dict[str, Any]:
    """Ingest `07_Votive-Masses-and-Masses-for-the-Dead.json` (`division="votive"`)."""
    return missal_commune_votive_parser.build_commune_or_votive_division(
        specs=missal_commune_votive_spec.VOTIVE_SPECS,
        raw_pages=raw_pages,
        citation_parser=citation_parser,
        valid_dr_nodes=valid_dr_nodes,
        work_slug=WORK_SLUG,
        work_title=WORK_TITLE,
        division_id="votive",
        division_title="Votive Masses, Order of Marriage, Occasional Prayers, and Masses for the Dead",
        division_file_id="votive",
        build_node_fn=_build_node,
    )


def resolve_internal_missal_citations(
    work_dir: Path,
    payloads: Sequence[Dict[str, Any]],
) -> None:
    """
    Attach validated internal `roman-missal:<mass_id>.<part>` cross-references to Temporal
    nodes (Ordinary Prefaces/Additional Prayers and intra-Temporal references), filtering
    strictly against the set of all emitted canonical node IDs so broken edges cannot occur.
    """
    all_emitted_node_ids: Set[str] = set()
    all_page_targets: Dict[str, str] = {}
    for p in payloads:
        for m in p.get("mass_index", []):
            mk = m.get("id") or m.get("mass_id")
            if mk and m.get("start_node"):
                all_page_targets[mk] = m["start_node"]
        for n in p.get("nodes", []):
            all_emitted_node_ids.add(n["id"])
            all_page_targets[n["id"]] = n["id"]

    # Also include existing division files on disk when running a subset via `--divisions`.
    if work_dir.is_dir():
        for jp in work_dir.glob("*.json"):
            if jp.name == "manifest.json":
                continue
            try:
                existing = json.loads(jp.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                continue
            for m in existing.get("mass_index", []):
                mk = m.get("id") or m.get("mass_id")
                if mk and m.get("start_node"):
                    all_page_targets.setdefault(mk, m["start_node"])
            for n in existing.get("nodes", []):
                if isinstance(n.get("id"), str):
                    all_emitted_node_ids.add(n["id"])
                    all_page_targets.setdefault(n["id"], n["id"])

    spec_by_id: Dict[str, missal_tempora_spec.TemporalMassSpec] = {
        s.mass_id: s
        for s in (
            *missal_tempora_spec.TEMPORA_ADVENT_LENT_SPECS,
            *missal_tempora_spec.TEMPORA_EASTER_PENTECOST_SPECS,
        )
    }

    for payload in payloads:
        if payload.get("division") == "sancti":
            missal_sancti_parser.resolve_sancti_cross_references(
                payload=payload,
                all_node_targets=all_emitted_node_ids,
                all_mass_first_nodes=all_page_targets,
            )
            continue
        if payload.get("division") in {"commune", "votive"}:
            missal_commune_votive_parser.resolve_commune_votive_cross_references(
                payload=payload,
                all_node_targets=all_emitted_node_ids,
                all_mass_first_nodes=all_page_targets,
            )
            continue
        if payload.get("division") != "tempora":
            continue
        for node in payload.get("nodes", []):
            spec = spec_by_id.get(node.get("mass_id", ""))
            if spec is None:
                continue
            internal_refs = missal_tempora_parser._resolve_cross_references_for_node(
                node=node,
                spec=spec,
                all_page_targets=all_page_targets,
            )
            valid_refs = [
                r
                for r in internal_refs
                if r.get("target") in all_emitted_node_ids and r.get("target") != node["id"]
            ]
            if not valid_refs:
                continue
            existing_cits = list(node.get("citations", []))
            existing_tgts = {c.get("target") for c in existing_cits}
            for r in valid_refs:
                if r["target"] not in existing_tgts:
                    existing_cits.append(r)
                    existing_tgts.add(r["target"])
            if existing_cits:
                node["citations"] = existing_cits


DIVISION_INGESTERS: Dict[
    str,
    Tuple[
        str,
        Callable[
            [Sequence[str], Dict[int, str], CitationParser, Set[str]],
            Dict[str, Any],
        ],
    ],
] = {
    "intro": ("00_Introductory-and-Calendar.json", ingest_intro_and_calendar),
    "ordo": ("01_Ordinary-of-the-Mass.json", ingest_ordinary_of_the_mass),
    "tempora_advent_lent": ("02_Proper-of-the-Season-Advent-to-Holy-Saturday.json", ingest_tempora_advent_lent),
    "tempora_easter_pentecost": ("03_Proper-of-the-Season-Easter-to-Pentecost-24.json", ingest_tempora_easter_pentecost),
    "sancti_winter_spring": ("04_Proper-of-the-Saints-Winter-Spring.json", ingest_sancti_winter_spring),
    "sancti_summer_autumn": ("05_Proper-of-the-Saints-Summer-Autumn.json", ingest_sancti_summer_autumn),
    "commune": ("06_Common-of-the-Saints.json", ingest_common_of_saints),
    "votive": ("07_Votive-Masses-and-Masses-for-the-Dead.json", ingest_votive_and_dead),
}


def build_manifest(files_meta: Sequence[Dict[str, Any]], total_nodes: int, total_citations: int) -> Dict[str, Any]:
    """Build deterministic `corpus/works/roman-missal/manifest.json`."""
    return {
        "schema_version": "1.0.0",
        "work": WORK_SLUG,
        "work_title": WORK_TITLE,
        "text_status": "public_domain",
        "language": "la-en",
        "edition": EDITION_DESC,
        "imprimatur": IMPRIMATUR_DESC,
        "citation_scheme": "vulgate",
        "primary_sources": list(PRIMARY_SOURCES),
        "division_count": len(files_meta),
        "mass_count": sum(m.get("mass_count", 0) for m in files_meta),
        "node_count": total_nodes,
        "citation_count": total_citations,
        "files": [m["file"] for m in files_meta],
    }


def update_catalog(repo_root: Path, manifest: Dict[str, Any]) -> None:
    """Register or update `roman-missal` cleanly inside `corpus/catalog.json`."""
    catalog_path = repo_root / "corpus" / "catalog.json"
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    entry = {
        "work": WORK_SLUG,
        "work_title": WORK_TITLE,
        "text_status": "public_domain",
        "language": "la-en",
        "citation_scheme": "vulgate",
        "division_count": manifest["division_count"],
        "node_count": manifest["node_count"],
        "manifest": f"works/{WORK_SLUG}/manifest.json",
    }
    works = [w for w in catalog.get("works", []) if w.get("work") != WORK_SLUG]
    works.append(entry)
    catalog["works"] = works
    write_deterministic_json(catalog_path, catalog)


def run_ocr_audit(
    repo_root: Path,
    division_payloads: Sequence[Dict[str, Any]],
    *,
    strict_dropcaps: bool = True,
) -> List[str]:
    """
    Audit emitted JSON nodes against clean public-domain Catholic lexicons
    (English + Ecclesiastical Latin) and strict character, spacing,
    punctuation, mixed-case, and all-caps invariants.
    """
    en_vocab: Set[str] = set(missal_lexicon.MISSAL_ENGLISH_WORDS)
    for work_dir_name in ("douay-rheims", "catechism-of-trent", "baltimore-catechism"):
        wdir = repo_root / "corpus" / "works" / work_dir_name
        if not wdir.is_dir():
            continue
        for jp in wdir.glob("*.json"):
            if jp.name == "manifest.json":
                continue
            raw_j = json.loads(jp.read_text(encoding="utf-8"))
            items = list(raw_j.get("nodes", []))
            if isinstance(raw_j.get("chapters"), dict):
                for ch in raw_j["chapters"].values():
                    if isinstance(ch, dict):
                        items.extend(ch.values())
            for it in items:
                if not isinstance(it, dict):
                    continue
                for fld in ("text", "title", "question"):
                    val = it.get(fld)
                    if isinstance(val, str):
                        for tok in re.findall(r"[A-Za-z]+", val):
                            en_vocab.add(tok.lower())

    la_vocab = missal_lexicon.MISSAL_LATIN_WORDS
    ordo_la_vocab = la_vocab | missal_lexicon.ORDO_LATIN_EMBEDDED_ENGLISH_RUBRICS
    temporal_en_latin_vocab = missal_lexicon.ENGLISH_EMBEDDED_LATIN_RUBRICS
    allowed_caps = missal_lexicon.ALLOWED_UPPERCASE_WORDS
    pure_la_vocab = (
        la_vocab
        - en_vocab
        - temporal_en_latin_vocab
        - {
            "i", "a", "o", "in", "et", "ad", "de", "te", "me", "se", "ut", "si", "ex", "per", "pro",
            "non", "cum", "est", "qui", "quae", "quod", "nos", "vos", "tu", "mi", "ne", "ac", "an",
            "ab", "at", "id", "os", "sub", "quo", "qua", "cor", "rex", "pax", "lux", "via", "lex",
        }
    )
    allowed_period_comma_abbrevs = {
        "st", "ss", "ps", "v", "r", "p", "pp", "c", "ch", "chap", "vv", "etc", "viz", "sq", "ff",
        "no", "nos", "jan", "feb", "mar", "apr", "aug", "sept", "oct", "nov", "dec",
        "sun", "mon", "tue", "wed", "thu", "fri", "sat", "nat", "epiph", "pent",
        "ap", "ev", "evang", "ep", "epist", "introit", "grad", "offert", "secr", "comm", "commem", "com",
        "coll", "allel", "all", "suppl", "adv", "advent", "concept", "coms", "exclus",
        "mm", "mart", "conf", "virg", "archang", "arch", "ab", "bapt", "assumpt", "oct",
        "eng", "mach", "commun", "e", "g", "b", "bl", "s", "m", "n", "k", "j", "d", "l",
    }
    issues: List[str] = []
    suspicious_chars = re.compile(r"[\u2014\u2013<>\\|^~•»«_\ufffd#$£äöüÄÖÜ¢¶éèêëàâïîôùûç]")
    digit_noise = re.compile(
        r"\b(?!(?:[1-9]\d*(?:st|nd|rd|th)|[12]d|d[12][ao]?|d2a|n\d+|628a|192a|470b|526b|552[ab]|565a|570c|588c|596d|601a|607a|607b|613[ab]|616a|623c|romanmissaladapt00unknuoft))\w*\d\w*\b",
        re.IGNORECASE,
    )
    roman_page_ref_re = re.compile(
        r"^(?:x{0,3}(?:i{1,3}|iv|vi{0,3}|ix)|i{1,3}|xvi{1,2})[a-h]$",
        re.IGNORECASE,
    )
    page_ref_ctx_re = re.compile(r"(?:p\.|pp\.|pages?|Calendar:?)(?:[^.\n]{0,24})$", re.IGNORECASE)
    punct_patterns: Tuple[Tuple[str, re.Pattern[str]], ...] = (
        ("glued-paren", re.compile(r"\)[A-Za-z]|[A-Za-z]\(")),
        ("broken-paren-space", re.compile(r"\(\s+\S|\S\s+\)")),
        ("inner-colon", re.compile(r"[A-Za-z]:[A-Za-z]")),
        ("apostrophe-punct", re.compile(r"[A-Za-z]['’][.,/][A-Za-z]|(?:^|\s)[A-Za-z]['’][.,/]")),
        ("mid-word-symbol", re.compile(r"[A-Za-z][?/][A-Za-z]")),
        ("double-space", re.compile(r" {2,}")),
        ("malformed-punct", re.compile(r",,|;\.|:\.")),
    )
    latin_bad_clusters = re.compile(r"\b\w*w\w*\b|\b[A-Za-z]*fl[bcdfghjklmnpqrstvwxz][A-Za-z]*\b", re.IGNORECASE)
    contracted_english_re = re.compile(
        r"\b(?:o['’]er|e['’]en|wond['’]ring|giv['’]n|diff['’]rence|heav['’]n|e['’]er|ne['’]er|ta['’]en|ev['’]ry)\b",
        re.IGNORECASE,
    )
    allowed_latin_single = {"a", "e", "o"}

    for payload in division_payloads:
        is_temporal_div = payload.get("division") in {"tempora", "sancti", "commune", "votive"}
        for node in payload.get("nodes", []):
            nid = node["id"]
            is_ordo_node = nid.startswith("roman-missal:ordo.")
            is_intro_div = nid.startswith("roman-missal:intro.")
            active_la_vocab = ordo_la_vocab if is_ordo_node else la_vocab
            for fld in ("title", "text", "latin_text", "latin_incipit", "rubrics", "notes"):
                val = node.get(fld)
                strs = val if isinstance(val, list) else ([val] if isinstance(val, str) else [])
                is_latin_field = fld in ("latin_text", "latin_incipit")
                for s in strs:
                    if fld == "notes" and s.startswith("Transcription status:"):
                        continue
                    contracted_spans = [cm.span() for cm in contracted_english_re.finditer(s)] if not is_latin_field else []
                    for m in suspicious_chars.finditer(s):
                        issues.append(f"{nid} [{fld}] char-noise: {s[max(0, m.start() - 12):m.end() + 12]!r}")
                    for m in re.finditer(r"&", s):
                        ctx = s[max(0, m.start() - 10):m.end() + 14]
                        is_etc = bool(re.match(r"&c\.?\b", s[m.start():]) or re.search(r"&\s*c\.", ctx))
                        is_title_amp = bool(
                            re.search(r"Ap\.\s*&\s*Ev\.|Peter\s*&\s*Paul|BLAKE\s*&\s*SON", ctx)
                            or (is_intro_div and re.search(r"[A-Za-z.,]\s+&\s+[A-Za-z]", ctx))
                        )
                        if not (is_etc or is_title_amp):
                            issues.append(f"{nid} [{fld}] stray-ampersand: {ctx!r}")
                    for m in re.finditer(r"\*", s):
                        ctx = s[max(0, m.start() - 6):m.end() + 6]
                        if is_temporal_div or re.search(
                            r"[a-z]\*[a-z]|[A-Za-z]\*\d|\d\*[A-Za-z]|\*[a-z]{1,2}\*",
                            ctx,
                        ):
                            issues.append(f"{nid} [{fld}] stray-asterisk: {ctx!r}")
                    if s.count("(") != s.count(")") or s.count("[") != s.count("]"):
                        issues.append(f"{nid} [{fld}] unbalanced-delimiter: {s[:100]!r}")
                    for m in digit_noise.finditer(s):
                        tok = m.group(0)
                        if any(ch.isalpha() for ch in tok):
                            issues.append(f"{nid} [{fld}] digit-noise: {tok!r}")
                    if not (is_intro_div and nid == "roman-missal:intro.front_matter.table_of_contents"):
                        for m in re.finditer(r"(?<!\.)\.\.(?!\.)|\.{4,}", s):
                            issues.append(
                                f"{nid} [{fld}] malformed-ellipsis: {s[max(0, m.start() - 12):m.end() + 12]!r}"
                            )
                    for m in re.finditer(r"\b([A-Za-z]+)\.,", s):
                        stem = m.group(1).lower()
                        prefix_before = s[max(0, m.start() - 4):m.start()]
                        if (
                            stem not in allowed_period_comma_abbrevs
                            and not missal_lexicon.is_valid_roman_numeral(stem)
                            and not re.match(r"^(?:i\.e|e\.g)\.,", s[max(0, m.start() - 2):m.end() + 2], re.IGNORECASE)
                            and not (stem == "a" and is_intro_div and "Mass of A.," in s)
                            and not prefix_before.endswith(".")
                        ):
                            issues.append(
                                f"{nid} [{fld}] bad-period-comma: {m.group(0)!r} in {s[max(0, m.start() - 12):m.end() + 12]!r}"
                            )
                    if fld != "notes":
                        for m in re.finditer(r"(?<![(\d.,/:-])\b0\s+[A-Za-z]{2,}\b", s):
                            pref = s[max(0, m.start() - 10):m.start()]
                            if not re.search(r"(?:p\.|No\.|from)\s*$", pref, re.IGNORECASE):
                                issues.append(
                                    f"{nid} [{fld}] standalone-digit-letter: {s[max(0, m.start() - 10):m.end() + 12]!r}"
                                )
                        for m in re.finditer(r"(?<![(\d.,/:-])\b1\s+[a-z]{2,}\b", s):
                            pref = s[max(0, m.start() - 22):m.start()]
                            tail_after = s[m.start() + 2:].lstrip()
                            if (
                                not re.search(
                                    r"(?:No\.?|Nos\.?|p\.|pp\.|pages?|Jan\.|January|May|Table|Lesson|"
                                    r"Post-Communion|c\.|chap\.|ch\.|v\.|vv\.|Sunday|Class|in|than|at|"
                                    r"from|only|Rule|Note|Ps\.?|between)\s*$",
                                    pref,
                                    re.IGNORECASE,
                                )
                                and not re.match(r"^(?:and\s+2|or\s+2|to\s+\d|st\b)", tail_after, re.IGNORECASE)
                            ):
                                issues.append(
                                    f"{nid} [{fld}] standalone-digit-letter: {s[max(0, m.start() - 12):m.end() + 12]!r}"
                                )
                    for pat_name, pat in punct_patterns:
                        for m in pat.finditer(s):
                            issues.append(
                                f"{nid} [{fld}] {pat_name}: {s[max(0, m.start() - 14):m.end() + 14]!r}"
                            )
                    if is_temporal_div and fld == "text":
                        la_run: List[str] = []
                        for tk in re.findall(r"\b[A-Za-z]{2,}\b", s):
                            if tk.lower() in pure_la_vocab:
                                la_run.append(tk)
                                if len(la_run) >= 3:
                                    issues.append(f"{nid} [text] latin-bleed: {' '.join(la_run)!r}")
                            else:
                                la_run = []
                        split_hit = missal_tempora_parser._detect_embedded_split(s, source_id=nid)
                        if split_hit:
                            pos, cpk, _ctitle, _cbody, _cch = split_hit
                            frag = s[pos : pos + 100]
                            if not re.search(
                                r"\b(?:as\s+on|as\s+in|as\s+below|page\s+\d+|p\.\s*\d+|always\s+taken\s+from|vary\s+each\s+Sunday)\b",
                                frag,
                                re.IGNORECASE,
                            ):
                                issues.append(f"{nid} [text] embedded-part-header ({cpk}): {frag!r}")
                        pk_base = re.sub(r"_\d+$", "", nid.split(".")[-1])
                        stripped_s = s.strip()
                        if (
                            stripped_s
                            and not node.get("poetry")
                            and pk_base != "intro"
                            and not re.search(r"(?:[.!?:)\"'\u201d\u2019]|\.\s*\])$", stripped_s)
                        ):
                            issues.append(f"{nid} [text] truncated-ending: {stripped_s[-60:]!r}")
                    if is_latin_field:
                        for m in latin_bad_clusters.finditer(s):
                            if not (
                                is_ordo_node
                                and m.group(0).lower()
                                in (missal_lexicon.ORDO_LATIN_EMBEDDED_ENGLISH_RUBRICS | {"whom"})
                            ):
                                issues.append(f"{nid} [{fld}] latin-cluster: {m.group(0)!r}")

                    for m in re.finditer(r"\b[A-Za-z]+\b", s):
                        if any(cs <= m.start() and m.end() <= ce for cs, ce in contracted_spans):
                            continue
                        tok = m.group(0)
                        low = tok.lower()
                        # Check mixed-case OCR glitches like `fallDuub` or `THe`.
                        if re.search(r"[a-z][A-Z]", tok) and not tok.startswith("Mc"):
                            issues.append(
                                f"{nid} [{fld}] mixed-case: {tok!r} in {s[max(0, m.start() - 10):m.end() + 10]!r}"
                            )
                            continue
                        if re.fullmatch(r"[A-Z]{2,}[a-z]+", tok):
                            stem_no_ord = re.sub(r"(?:st|nd|rd|th)$", "", tok)
                            if not missal_lexicon.is_valid_roman_numeral(stem_no_ord):
                                issues.append(
                                    f"{nid} [{fld}] upper-lower-mix: {tok!r} in {s[max(0, m.start() - 10):m.end() + 10]!r}"
                                )
                                continue

                        # Single-letter orphan check (ignoring period/paren-attached abbreviations like `V.`, `N.`, `(a)`).
                        if len(tok) == 1:
                            prev_ch = s[m.start() - 1] if m.start() > 0 else " "
                            next_ch = s[m.end()] if m.end() < len(s) else " "
                            if next_ch not in (".", ")", "'") and prev_ch not in ("(", "'"):
                                if is_latin_field:
                                    if low not in allowed_latin_single and not (tok in {"V", "R", "P", "C"}):
                                        issues.append(
                                            f"{nid} [{fld}] orphan-letter: {tok!r} in {s[max(0, m.start() - 12):m.end() + 12]!r}"
                                        )
                                else:
                                    if tok == "X" or (
                                        low == "x"
                                        and page_ref_ctx_re.search(s[max(0, m.start() - 18):m.start()])
                                    ):
                                        continue
                                    if nid.startswith("roman-missal:intro.calendar.") and tok in {"K", "M", "Q", "W"}:
                                        continue
                                    if low not in missal_lexicon.ALLOWED_ENGLISH_SINGLE_LETTERS and not (
                                        tok in {"I", "O", "A", "V", "R", "P", "C"}
                                    ):
                                        issues.append(
                                            f"{nid} [{fld}] orphan-letter: {tok!r} in {s[max(0, m.start() - 12):m.end() + 12]!r}"
                                        )
                            continue

                        # All-caps audit.
                        allow_both_langs = fld == "title"
                        if tok.isupper() and len(tok) >= 2:
                            if (
                                missal_lexicon.is_valid_roman_numeral(tok)
                                or tok in allowed_caps
                                or (
                                    low in active_la_vocab
                                    if is_latin_field
                                    else (
                                        low in en_vocab
                                        or (allow_both_langs and low in active_la_vocab)
                                        or (nid.startswith("roman-missal:") and low in temporal_en_latin_vocab)
                                    )
                                )
                            ):
                                continue
                            issues.append(
                                f"{nid} [{fld}] all-caps-unknown: {tok!r} in {s[max(0, m.start() - 12):m.end() + 12]!r}"
                            )
                            continue

                        # Lexicon pass.
                        if missal_lexicon.is_valid_roman_numeral(tok):
                            continue
                        if not is_latin_field and roman_page_ref_re.fullmatch(tok):
                            prefix = s[max(0, m.start() - 18):m.start()]
                            if page_ref_ctx_re.search(prefix) or re.search(r"(?:and|to|-)\s*$", prefix):
                                continue
                        if is_latin_field:
                            if low not in active_la_vocab:
                                issues.append(
                                    f"{nid} [{fld}] unknown-latin: {tok!r} in {s[max(0, m.start() - 12):m.end() + 12]!r}"
                                )
                        else:
                            if (
                                low not in en_vocab
                                and not (allow_both_langs and low in active_la_vocab)
                                and not (nid.startswith("roman-missal:") and low in temporal_en_latin_vocab)
                            ):
                                issues.append(
                                    f"{nid} [{fld}] unknown-english: {tok!r} in {s[max(0, m.start() - 12):m.end() + 12]!r}"
                                )
    if strict_dropcaps:
        issues.extend(
            missal_page_helper.audit_strict_defects(
                division_payloads,
                en_vocab=en_vocab,
                la_vocab=la_vocab,
                ordo_la_vocab=ordo_la_vocab,
                embedded_la_vocab=temporal_en_latin_vocab,
            )
        )
    return issues


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Ingest Roman Missal (1913/1920 Westminster Edition).")
    parser.add_argument("--repo-root", type=Path, default=PIPELINE_DIR.parent)
    parser.add_argument("--source-dir", type=Path, default=None)
    parser.add_argument("--cache-dir", type=Path, default=None)
    parser.add_argument("--skip-download", action="store_true")
    parser.add_argument("--divisions", default="intro,ordo,tempora,sancti,commune,votive")
    parser.add_argument("--audit-ocr", action="store_true", help="Print any suspicious residual OCR tokens and exit.")
    parser.add_argument(
        "--strict-dropcaps",
        action="store_true",
        help=(
            "Retained compatibility flag (implied by --audit-ocr since issue #65): enforces "
            "missing-dropcap, inline-dropcap-bleed, body page-8xx, and reconstruction-note checks."
        ),
    )
    args = parser.parse_args(argv)

    global REPO_ROOT
    repo_root = args.repo_root.resolve()
    REPO_ROOT = repo_root
    raw_requested = [d.strip().lower() for d in args.divisions.split(",") if d.strip()]
    requested: List[str] = []
    for item in raw_requested:
        if item == "tempora":
            expanded = ["tempora_advent_lent", "tempora_easter_pentecost"]
        elif item == "sancti":
            expanded = ["sancti_winter_spring", "sancti_summer_autumn"]
        else:
            expanded = [item]
        for key in expanded:
            if key not in requested:
                requested.append(key)
    unknown = [d for d in requested if d not in DIVISION_INGESTERS]
    if unknown:
        raise ValueError(f"Unsupported Roman Missal divisions: {unknown}. Supported: {sorted(DIVISION_INGESTERS) + ['tempora']}")

    chocr_path, pn_path = resolve_or_download_source(
        repo_root,
        source_dir=args.source_dir,
        cache_dir=args.cache_dir,
        skip_download=args.skip_download,
    )
    raw_pages = missal_hocr.parse_hocr_pages(chocr_path)
    missal_hocr.verify_pre1931_source_header(raw_pages)
    page_numbers = load_page_numbers(pn_path)

    catalog = VersificationCatalog(repo_root / "corpus" / "versification")
    citation_parser = CitationParser(catalog=catalog)
    valid_dr_nodes = load_douay_rheims_node_ids(repo_root)

    work_dir = repo_root / "corpus" / "works" / WORK_SLUG
    payloads: List[Dict[str, Any]] = []
    filenames: List[str] = []

    for div_key in requested:
        filename, ingester = DIVISION_INGESTERS[div_key]
        payload = ingester(raw_pages, page_numbers, citation_parser, valid_dr_nodes)
        payloads.append(payload)
        filenames.append(filename)

    resolve_internal_missal_citations(work_dir, payloads)

    files_meta: List[Dict[str, Any]] = []
    total_nodes = 0
    total_citations = 0
    for filename, payload in zip(filenames, payloads):
        out_path = work_dir / filename
        write_deterministic_json(out_path, payload)
        div_nodes = len(payload["nodes"])
        div_cits = sum(len(n.get("citations", [])) for n in payload["nodes"])
        total_nodes += div_nodes
        total_citations += div_cits
        files_meta.append(
            {
                "division": payload["division"],
                "division_title": payload["division_title"],
                "file": filename,
                "mass_count": len(payload.get("mass_index", [])),
                "node_count": div_nodes,
                "citation_count": div_cits,
            }
        )

    manifest = build_manifest(files_meta, total_nodes, total_citations)
    write_deterministic_json(work_dir / "manifest.json", manifest)
    update_catalog(repo_root, manifest)

    print(f"Ingested {WORK_SLUG}: {total_nodes} nodes across {len(files_meta)} divisions, {total_citations} Vulgate citations.")
    if args.audit_ocr or args.strict_dropcaps:
        audit_hits = run_ocr_audit(repo_root, payloads, strict_dropcaps=True)
        print(f"OCR audit hits: {len(audit_hits)}")
        for hit in audit_hits[:120]:
            print("  AUDIT:", hit)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
