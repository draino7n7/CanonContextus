#!/usr/bin/env python3
"""
Automated Corpus, Versification, Provenance & Copyright Verifier for Canon Contextus.

Validates:
  1. corpus/catalog.json structure, schema_version, and unique human-readable work slugs
  2. Each registered work's manifest.json and referenced JSON content files
  3. Copyright guardrail: works marked "external_copyrighted" must NEVER contain prose "text" fields,
     and no restricted third-party markup or CPDV biblical prose is imported into corpus/
  4. Provenance guardrail: documents/references.md exists, uses only secure https:// links,
     has no unencoded parentheses inside Markdown URL targets, and records every registered work
  5. corpus/versification/books.json (73 Catholic books: 46 OT + 27 NT) and
     corpus/versification/vulgate_modern_map.json (150 Psalms + book rules integrity)
  6. corpus/links/*.json standalone link set schema and canonical node ID validation
"""

import argparse
import json
from pathlib import Path
import re
import sys
from typing import Any, Dict, List, Optional, Set, Tuple, Union

SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
MIN_WORK_SLUG_LEN = 5
VALID_TEXT_STATUSES = {"public_domain", "external_copyrighted"}
HTTP_LINK_RE = re.compile(r"http://[^\s)\]>\"']+", re.IGNORECASE)
MD_LINK_UNENCODED_PAREN_RE = re.compile(r"\[[^\]]+\]\((https?://[^)\s]*\([^)]*)\)")
CANONICAL_NODE_ID_RE = re.compile(r"^([a-z0-9]+(?:-[a-z0-9]+)*):([^\s]+)$")
HTML_TAG_RE = re.compile(r"<[A-Za-z/][^>]*>")
USFM_BACKSLASH_RE = re.compile(r"\\[A-Za-z0-9+*_-]+")
MAX_LINK_FILE_BYTES = 50 * 1024 * 1024
FORBIDDEN_CPDV_MARKERS = (
    "sacredbible.org/catholic",
    "catholic public domain version",
    "<thml",
)
VALID_PSALM_SUP_MODES = {"none", "inline_v1", "separate_v1", "separate_v1_v2"}


def validate_references_doc(
    references_path: Path, registered_slugs: Set[str], errors: List[str]
) -> None:
    """Ensure documents/references.md exists, enforces URL hygiene, and lists all registered works."""
    if not references_path.exists():
        errors.append(f"Missing canonical provenance ledger: {references_path}")
        return

    content = references_path.read_text(encoding="utf-8")

    for match in HTTP_LINK_RE.finditer(content):
        errors.append(f"Insecure http:// URL in {references_path.name}: {match.group(0)}")

    for match in MD_LINK_UNENCODED_PAREN_RE.finditer(content):
        errors.append(
            f"Unencoded parentheses in Markdown link in {references_path.name} "
            f"(encode '(' as %28 and ')' as %29): {match.group(0)}"
        )

    for slug in sorted(registered_slugs):
        if f"`{slug}`" not in content:
            errors.append(
                f"Registered work '{slug}' is missing a provenance entry (`{slug}`) in {references_path.name}"
            )


def _check_forbidden_source_markers(
    raw_text: str, file_label: str, errors: List[str]
) -> None:
    """Reject imported CPDV text or restricted third-party XML markup in corpus files."""
    lowered = raw_text.lower()
    for marker in FORBIDDEN_CPDV_MARKERS:
        if marker in lowered:
            errors.append(
                f"Prohibited source marker {marker!r} detected in {file_label}: "
                "CPDV biblical prose and restricted ThML markup must never be imported."
            )


def _check_external_copyright_nodes(
    nodes: List[Dict[str, Any]],
    file_label: str,
    errors: List[str],
    pending_citation_checks: Optional[List[Tuple[str, str]]] = None,
    slug: Optional[str] = None,
    work_nodes: Optional[Set[str]] = None,
) -> None:
    """Verify that external_copyrighted nodes never bundle prose text or footnotes."""
    forbidden_fields = (
        "text",
        "body",
        "footnotes",
        "notes",
        "question",
        "answer",
        "prose",
        "quote",
        "content",
    )
    for idx, node in enumerate(nodes):
        if not isinstance(node, dict):
            errors.append(f"{file_label}[{idx}]: node entry must be an object")
            continue
        raw_id = node.get("id")
        node_id = raw_id if isinstance(raw_id, str) else f"index-{idx}"
        if slug is not None:
            if not isinstance(raw_id, str):
                errors.append(f"{file_label} ({node_id}): missing string 'id'")
            else:
                id_match = CANONICAL_NODE_ID_RE.match(raw_id)
                if not id_match or id_match.group(1) != slug:
                    errors.append(
                        f"{file_label} ({node_id}): invalid canonical node ID {raw_id!r} for work '{slug}'"
                    )
                elif work_nodes is not None:
                    if raw_id in work_nodes:
                        errors.append(f"{file_label} ({node_id}): duplicate canonical node ID {raw_id!r}")
                    else:
                        work_nodes.add(raw_id)
        for field in forbidden_fields:
            if field in node:
                errors.append(
                    f"Copyright guardrail violation in {file_label} ({node_id}): "
                    f"external_copyrighted node must not contain '{field}'"
                )
        ext_url = node.get("external_url", "")
        if not isinstance(ext_url, str) or not ext_url.startswith("https://"):
            errors.append(
                f"{file_label} ({node_id}): external_copyrighted node requires an https:// 'external_url'"
            )
        if "citations" in node and pending_citation_checks is not None:
            _validate_citations_array(
                node["citations"],
                f"{file_label} ({node_id})",
                errors,
                pending_citation_checks,
                allow_empty=True,
            )


def _validate_clean_prose(
    value: Any, field_name: str, loc_label: str, errors: List[str]
) -> None:
    """Validate a required non-empty prose field is free of raw HTML and USFM markers."""
    if not isinstance(value, str) or not value.strip():
        errors.append(f"{loc_label}: missing non-empty '{field_name}'")
        return
    if HTML_TAG_RE.search(value):
        errors.append(f"{loc_label}: '{field_name}' must not contain HTML tags")
    if USFM_BACKSLASH_RE.search(value):
        errors.append(f"{loc_label}: '{field_name}' must not contain raw USFM markers")


def _validate_string_list_field(
    value: Any, field_name: str, loc_label: str, errors: List[str]
) -> None:
    """Validate an optional non-empty list of clean prose strings."""
    if not isinstance(value, list) or not value:
        errors.append(
            f"{loc_label}: '{field_name}' must be omitted if empty or be a non-empty list"
        )
        return
    for idx, item in enumerate(value):
        if not isinstance(item, str) or not item.strip():
            errors.append(f"{loc_label}.{field_name}[{idx}]: must be a non-empty string")
        elif HTML_TAG_RE.search(item):
            errors.append(f"{loc_label}.{field_name}[{idx}]: must not contain HTML tags")
        elif USFM_BACKSLASH_RE.search(item):
            errors.append(f"{loc_label}.{field_name}[{idx}]: must not contain raw USFM markers")


def _validate_citations_array(
    cits: Any,
    loc_label: str,
    errors: List[str],
    pending_citation_checks: List[Tuple[str, str]],
    allow_empty: bool = False,
) -> None:
    """Validate an optional 'citations' array and queue targets for cross-work resolution."""
    if not isinstance(cits, list) or (not allow_empty and not cits):
        errors.append(f"{loc_label}: 'citations' must be omitted if empty or be a non-empty list")
        return
    for c_idx, cit in enumerate(cits):
        if not isinstance(cit, dict):
            errors.append(f"{loc_label}.citations[{c_idx}]: must be an object")
            continue
        tgt = cit.get("target")
        if not isinstance(tgt, str) or not CANONICAL_NODE_ID_RE.match(tgt):
            errors.append(f"{loc_label}.citations[{c_idx}]: invalid 'target' {tgt!r}")
        else:
            pending_citation_checks.append((f"{loc_label}.citations[{c_idx}]", tgt))
        tgts = cit.get("targets")
        if tgts is not None:
            if not isinstance(tgts, list) or not tgts:
                errors.append(f"{loc_label}.citations[{c_idx}]: 'targets' must be a non-empty list")
            else:
                for sub_t in tgts:
                    if not isinstance(sub_t, str) or not CANONICAL_NODE_ID_RE.match(sub_t):
                        errors.append(
                            f"{loc_label}.citations[{c_idx}]: invalid target in 'targets': {sub_t!r}"
                        )
                    else:
                        pending_citation_checks.append((f"{loc_label}.citations[{c_idx}]", sub_t))


def _validate_flow_flags(
    entry: Dict[str, Any],
    loc_label: str,
    errors: List[str],
    allowed_flags: Tuple[str, ...],
) -> None:
    """Validate optional strictly-true boolean flow flags and mutual dependencies."""
    for flow_flag in allowed_flags:
        if flow_flag in entry and entry[flow_flag] is not True:
            errors.append(
                f"{loc_label}: '{flow_flag}' must be strictly boolean true when present (omit when false)"
            )

    if (
        "paragraph_start" in allowed_flags
        and entry.get("paragraph_start") is True
        and entry.get("poetry") is True
    ):
        errors.append(
            f"{loc_label}: verse cannot simultaneously set 'paragraph_start' and 'poetry'"
        )

    if entry.get("stanza_start") is True and entry.get("poetry") is not True:
        errors.append(
            f"{loc_label}: 'stanza_start' requires 'poetry': true"
        )


def _validate_public_domain_chapters(
    slug: str,
    payload: Dict[str, Any],
    file_label: str,
    errors: List[str],
    work_nodes: Set[str],
    pending_citation_checks: List[Tuple[str, str]],
) -> None:
    """Validate clean prose, footnotes, and citations inside a chapter-based work JSON file."""
    chapters = payload.get("chapters")
    if not isinstance(chapters, dict) or not chapters:
        errors.append(f"{file_label}: 'chapters' must be a non-empty object")
        return

    book_id = payload.get("osis") or payload.get("book")
    for ch_key, ch_map in chapters.items():
        if not isinstance(ch_key, str) or not isinstance(ch_map, dict) or not ch_map:
            errors.append(f"{file_label} chapter {ch_key!r}: must be a non-empty verse object")
            continue
        if isinstance(book_id, str) and book_id:
            work_nodes.add(f"{slug}:{book_id}.{ch_key}")

        for v_key, v_obj in ch_map.items():
            if not isinstance(v_key, str) or not isinstance(v_obj, dict):
                errors.append(f"{file_label} {ch_key}:{v_key}: verse entry must be an object")
                continue

            if isinstance(book_id, str) and book_id:
                work_nodes.add(f"{slug}:{book_id}.{ch_key}.{v_key}")

            loc_label = f"{file_label} {ch_key}:{v_key}"
            _validate_clean_prose(v_obj.get("text"), "text", loc_label, errors)

            _validate_flow_flags(
                v_obj,
                loc_label,
                errors,
                allowed_flags=("paragraph_start", "poetry", "stanza_start"),
            )

            if "footnotes" in v_obj:
                _validate_string_list_field(v_obj["footnotes"], "footnotes", loc_label, errors)

            if "citations" in v_obj:
                _validate_citations_array(
                    v_obj["citations"], loc_label, errors, pending_citation_checks
                )


def _validate_public_domain_nodes(
    slug: str,
    payload: Dict[str, Any],
    file_label: str,
    errors: List[str],
    work_nodes: Set[str],
    pending_citation_checks: List[Tuple[str, str]],
) -> None:
    """Validate clean prose, Q&A/bilingual fields, notes/rubrics, flow flags, and citations inside a node-based work JSON file."""
    nodes = payload.get("nodes")
    if not isinstance(nodes, list) or not nodes:
        errors.append(f"{file_label}: 'nodes' must be a non-empty list")
        return

    for idx, node in enumerate(nodes):
        if not isinstance(node, dict):
            errors.append(f"{file_label}.nodes[{idx}]: node entry must be an object")
            continue

        node_id = node.get("id")
        loc_label = f"{file_label} ({node_id if isinstance(node_id, str) else f'nodes[{idx}]'})"
        if not isinstance(node_id, str):
            errors.append(f"{loc_label}: missing string 'id'")
        else:
            id_match = CANONICAL_NODE_ID_RE.match(node_id)
            if not id_match or id_match.group(1) != slug:
                errors.append(
                    f"{loc_label}: invalid canonical node ID {node_id!r} for work '{slug}'"
                )
            elif node_id in work_nodes:
                errors.append(f"{loc_label}: duplicate canonical node ID {node_id!r}")
            else:
                work_nodes.add(node_id)

        _validate_clean_prose(node.get("text"), "text", loc_label, errors)

        for opt_prose_field in ("question", "title", "latin_text", "latin_incipit"):
            if opt_prose_field in node:
                _validate_clean_prose(node[opt_prose_field], opt_prose_field, loc_label, errors)

        _validate_flow_flags(
            node,
            loc_label,
            errors,
            allowed_flags=("poetry", "stanza_start"),
        )

        for list_field in ("notes", "footnotes", "rubrics"):
            if list_field in node:
                _validate_string_list_field(node[list_field], list_field, loc_label, errors)

        if "citations" in node:
            _validate_citations_array(
                node["citations"], loc_label, errors, pending_citation_checks
            )


def validate_work(
    corpus_dir: Path,
    entry: Dict[str, Any],
    errors: List[str],
    books_by_osis: Optional[Dict[str, Dict[str, Any]]] = None,
    known_nodes: Optional[Dict[str, Set[str]]] = None,
    pending_citation_checks: Optional[List[Tuple[str, str]]] = None,
) -> None:
    """Validate a single registered work's manifest and data files."""
    slug = entry.get("work", "")
    work_title = entry.get("work_title", "")
    text_status = entry.get("text_status", "")

    if not isinstance(slug, str) or not SLUG_RE.match(slug) or len(slug) < MIN_WORK_SLUG_LEN:
        errors.append(
            f"Invalid work slug {slug!r}: must be a clear, human-readable lowercase hyphenated name "
            f"(at least {MIN_WORK_SLUG_LEN} chars, no cryptic 3-letter codes)"
        )
        return

    if not isinstance(work_title, str) or not work_title.strip():
        errors.append(f"Work '{slug}' in catalog.json is missing a human-readable 'work_title'")

    if text_status not in VALID_TEXT_STATUSES:
        errors.append(
            f"Work '{slug}' has invalid text_status {text_status!r}; expected one of {sorted(VALID_TEXT_STATUSES)}"
        )
        return

    work_dir = corpus_dir / "works" / slug
    manifest_path = work_dir / "manifest.json"
    if not manifest_path.exists():
        errors.append(f"Work '{slug}' missing manifest file: {manifest_path}")
        return

    try:
        manifest_raw = manifest_path.read_text(encoding="utf-8")
        _check_forbidden_source_markers(manifest_raw, f"{slug}/manifest.json", errors)
        manifest = json.loads(manifest_raw)
    except json.JSONDecodeError as exc:
        errors.append(f"Invalid JSON in {manifest_path}: {exc}")
        return

    if manifest.get("work") != slug:
        errors.append(f"{manifest_path}: 'work'={manifest.get('work')!r} does not match folder '{slug}'")
    if manifest.get("work_title") != work_title:
        errors.append(
            f"{manifest_path}: 'work_title'={manifest.get('work_title')!r} does not match catalog {work_title!r}"
        )
    if manifest.get("text_status") != text_status:
        errors.append(
            f"{manifest_path}: 'text_status'={manifest.get('text_status')!r} does not match catalog {text_status!r}"
        )

    files = manifest.get("files", [])
    if not isinstance(files, list) or not files:
        errors.append(f"{manifest_path}: 'files' must be a non-empty list of JSON filenames")
        return

    for rel_name in files:
        data_path = work_dir / rel_name
        if not data_path.exists():
            errors.append(f"Work '{slug}' missing listed data file: {data_path}")
            continue

        file_label = f"{slug}/{rel_name}"
        try:
            raw_payload = data_path.read_text(encoding="utf-8")
            _check_forbidden_source_markers(raw_payload, file_label, errors)
            payload = json.loads(raw_payload)
        except json.JSONDecodeError as exc:
            errors.append(f"Invalid JSON in {data_path}: {exc}")
            continue

        if payload.get("work") != slug:
            errors.append(f"{file_label}: 'work' must equal '{slug}'")
        if payload.get("work_title") != work_title:
            errors.append(f"{file_label}: 'work_title' must equal {work_title!r}")

        if text_status == "external_copyrighted":
            if payload.get("text_status") != "external_copyrighted":
                errors.append(f"{file_label}: must declare 'text_status': 'external_copyrighted'")
            for forbidden_top in ("chapters", "text", "body", "footnotes", "notes"):
                if forbidden_top in payload:
                    errors.append(
                        f"{file_label}: external_copyrighted work cannot contain '{forbidden_top}'"
                    )
            nodes = payload.get("nodes", [])
            if not isinstance(nodes, list) or not nodes:
                errors.append(f"{file_label}: 'nodes' must be a non-empty list")
            else:
                checks = pending_citation_checks if pending_citation_checks is not None else []
                bucket = known_nodes.setdefault(slug, set()) if known_nodes is not None else set()
                _check_external_copyright_nodes(
                    nodes,
                    file_label,
                    errors,
                    pending_citation_checks=checks,
                    slug=slug,
                    work_nodes=bucket,
                )
        elif text_status == "public_domain":
            bucket = known_nodes.setdefault(slug, set()) if known_nodes is not None else set()
            checks = pending_citation_checks if pending_citation_checks is not None else []
            if "chapters" in payload:
                _validate_public_domain_chapters(
                    slug=slug,
                    payload=payload,
                    file_label=file_label,
                    errors=errors,
                    work_nodes=bucket,
                    pending_citation_checks=checks,
                )
                if (
                    slug == "douay-rheims"
                    and books_by_osis
                    and len(files) == 73
                    and isinstance(payload.get("osis"), str)
                    and payload["osis"] in books_by_osis
                ):
                    bmeta = books_by_osis[payload["osis"]]
                    chapters_obj = payload.get("chapters", {})
                    if isinstance(chapters_obj, dict):
                        for ch_str, exp_cnt in bmeta.get("vulgate_chapter_verses", {}).items():
                            got_ch = chapters_obj.get(ch_str)
                            if not isinstance(got_ch, dict) or len(got_ch) != exp_cnt:
                                errors.append(
                                    f"{file_label} chapter {ch_str}: expected {exp_cnt} verses per books.json, "
                                    f"found {len(got_ch) if isinstance(got_ch, dict) else 'missing'}"
                                )
            elif "nodes" in payload:
                _validate_public_domain_nodes(
                    slug=slug,
                    payload=payload,
                    file_label=file_label,
                    errors=errors,
                    work_nodes=bucket,
                    pending_citation_checks=checks,
                )
            else:
                errors.append(
                    f"{file_label}: public_domain work file must contain 'chapters' or 'nodes'"
                )


def _validate_non_empty_str_list(value: Any, label: str, errors: List[str], allow_empty: bool = False) -> None:
    if not isinstance(value, list):
        errors.append(f"{label}: expected a list of strings")
        return
    if not allow_empty and not value:
        errors.append(f"{label}: list must not be empty")
        return
    for item in value:
        if not isinstance(item, str) or not item.strip():
            errors.append(f"{label}: all items must be non-empty strings")
            break


def validate_versification_books(
    books_path: Path, errors: List[str]
) -> Dict[str, Dict[str, Any]]:
    """Validate corpus/versification/books.json (73 Catholic canonical books) and return osis map."""
    if not books_path.exists():
        errors.append(f"Missing versification books catalog: {books_path}")
        return {}

    try:
        raw = books_path.read_text(encoding="utf-8")
        _check_forbidden_source_markers(raw, "versification/books.json", errors)
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        errors.append(f"Invalid JSON in {books_path}: {exc}")
        return {}

    if not isinstance(payload, dict):
        errors.append(f"{books_path.name}: top-level JSON must be an object")
        return {}

    if payload.get("schema_version") != "1.0.0":
        errors.append(
            f"{books_path.name}: expected schema_version '1.0.0', found {payload.get('schema_version')!r}"
        )
    if payload.get("book_count") != 73:
        errors.append(f"{books_path.name}: 'book_count' must equal 73")
    if payload.get("old_testament_count") != 46:
        errors.append(f"{books_path.name}: 'old_testament_count' must equal 46")
    if payload.get("new_testament_count") != 27:
        errors.append(f"{books_path.name}: 'new_testament_count' must equal 27")

    books = payload.get("books")
    if not isinstance(books, list):
        errors.append(f"{books_path.name}: 'books' must be a list")
        return {}
    if len(books) != 73:
        errors.append(f"{books_path.name}: expected exactly 73 books, found {len(books)}")

    books_by_osis: Dict[str, Dict[str, Any]] = {}
    seen_usfm: Set[str] = set()
    seen_codes: Set[str] = set()
    seen_orders: List[int] = []
    ot_orders: List[int] = []
    nt_orders: List[int] = []

    str_fields = (
        "code",
        "osis",
        "usfm",
        "vulgate_title",
        "vulgate_abbrev",
        "modern_title",
        "modern_abbrev",
    )

    for idx, book in enumerate(books):
        if not isinstance(book, dict):
            errors.append(f"{books_path.name}[{idx}]: book entry must be an object")
            continue

        if any(k in book for k in ("text", "body", "chapters", "verses")):
            errors.append(
                f"{books_path.name}[{idx}]: versification metadata must not contain prose fields"
            )

        for field in str_fields:
            val = book.get(field)
            if not isinstance(val, str) or not val.strip():
                errors.append(f"{books_path.name}[{idx}]: missing non-empty '{field}'")

        osis = str(book.get("osis", ""))
        usfm = str(book.get("usfm", ""))
        code = str(book.get("code", ""))

        if osis:
            if osis in books_by_osis:
                errors.append(f"{books_path.name}: duplicate OSIS ID '{osis}'")
            else:
                books_by_osis[osis] = book
        if usfm:
            if len(usfm) != 3 or not usfm.isupper():
                errors.append(f"{books_path.name} ({osis}): 'usfm' must be a 3-char uppercase ID, got {usfm!r}")
            if usfm in seen_usfm:
                errors.append(f"{books_path.name}: duplicate USFM ID '{usfm}'")
            seen_usfm.add(usfm)
        if code:
            if code in seen_codes:
                errors.append(f"{books_path.name}: duplicate book code '{code}'")
            seen_codes.add(code)

        _validate_non_empty_str_list(book.get("vulgate_abbreviations"), f"{books_path.name} ({osis}).vulgate_abbreviations", errors)
        _validate_non_empty_str_list(book.get("modern_abbreviations"), f"{books_path.name} ({osis}).modern_abbreviations", errors)
        _validate_non_empty_str_list(book.get("aliases"), f"{books_path.name} ({osis}).aliases", errors, allow_empty=True)

        for bool_field in ("deuterocanonical", "has_prologue"):
            if not isinstance(book.get(bool_field), bool):
                errors.append(f"{books_path.name} ({osis}): '{bool_field}' must be a boolean")

        order = book.get("order")
        t_order = book.get("testament_order")
        testament = book.get("testament")
        if isinstance(order, int) and not isinstance(order, bool):
            seen_orders.append(order)
        else:
            errors.append(f"{books_path.name} ({osis}): 'order' must be an integer")

        if testament == "OT" and isinstance(t_order, int) and not isinstance(t_order, bool):
            ot_orders.append(t_order)
        elif testament == "NT" and isinstance(t_order, int) and not isinstance(t_order, bool):
            nt_orders.append(t_order)
        else:
            errors.append(f"{books_path.name} ({osis}): invalid 'testament' ({testament!r}) or 'testament_order'")

        v_ch = book.get("vulgate_chapters")
        m_ch = book.get("modern_chapters")
        if not isinstance(v_ch, int) or isinstance(v_ch, bool) or v_ch < 1:
            errors.append(f"{books_path.name} ({osis}): 'vulgate_chapters' must be a positive integer")
        if not isinstance(m_ch, int) or isinstance(m_ch, bool) or m_ch < 1:
            errors.append(f"{books_path.name} ({osis}): 'modern_chapters' must be a positive integer")

        ch_verses = book.get("vulgate_chapter_verses")
        if not isinstance(ch_verses, dict) or not ch_verses:
            errors.append(f"{books_path.name} ({osis}): 'vulgate_chapter_verses' must be a non-empty object")
        else:
            if isinstance(v_ch, int) and len(ch_verses) != v_ch:
                errors.append(
                    f"{books_path.name} ({osis}): 'vulgate_chapter_verses' has {len(ch_verses)} chapter(s), expected {v_ch}"
                )
            for ch_key, v_cnt in ch_verses.items():
                if not isinstance(ch_key, str) or not isinstance(v_cnt, int) or isinstance(v_cnt, bool) or v_cnt < 1:
                    errors.append(
                        f"{books_path.name} ({osis}): invalid chapter/verse count {ch_key!r}: {v_cnt!r}"
                    )

    if len(books) == 73:
        if seen_orders != list(range(1, 74)):
            errors.append(f"{books_path.name}: book 'order' values must be sequential 1..73")
        if ot_orders != list(range(1, 47)):
            errors.append(f"{books_path.name}: Old Testament 'testament_order' values must be sequential 1..46")
        if nt_orders != list(range(1, 28)):
            errors.append(f"{books_path.name}: New Testament 'testament_order' values must be sequential 1..27")

    for prol_osis in ("Sir", "Lam"):
        if prol_osis in books_by_osis and books_by_osis[prol_osis].get("has_prologue") is not True:
            errors.append(f"{books_path.name}: '{prol_osis}' must set 'has_prologue': true")

    return books_by_osis


def _validate_segments_block(
    segments: Any,
    label: str,
    book_meta: Optional[Dict[str, Any]],
    v_used: Set[Tuple[Union[int, str], int]],
    m_used: Set[Tuple[Union[int, str], int]],
    errors: List[str],
) -> None:
    if not isinstance(segments, list) or not segments:
        errors.append(f"{label}: 'segments' must be a non-empty list")
        return

    ch_verses = book_meta.get("vulgate_chapter_verses", {}) if book_meta else {}

    for idx, seg in enumerate(segments):
        if not isinstance(seg, dict):
            errors.append(f"{label}[{idx}]: segment must be an object")
            continue

        v_ch = seg.get("v_chapter")
        m_ch = seg.get("m_chapter")
        v_start = seg.get("v_start")
        v_end = seg.get("v_end")
        m_start = seg.get("m_start")
        m_end = seg.get("m_end")

        if not isinstance(v_ch, (int, str)) or isinstance(v_ch, bool):
            errors.append(f"{label}[{idx}]: invalid 'v_chapter' {v_ch!r}")
            continue
        if not isinstance(m_ch, (int, str)) or isinstance(m_ch, bool):
            errors.append(f"{label}[{idx}]: invalid 'm_chapter' {m_ch!r}")
            continue

        for name, val in (("v_start", v_start), ("v_end", v_end), ("m_start", m_start), ("m_end", m_end)):
            if not isinstance(val, int) or isinstance(val, bool):
                errors.append(f"{label}[{idx}]: '{name}' must be an integer")
                return

        if v_start < 1 or v_end < v_start:
            errors.append(f"{label}[{idx}]: invalid Vulgate range {v_start}..{v_end}")
            continue
        if m_start < 0 or m_end < m_start or (m_start == 0 and m_end != 0):
            errors.append(f"{label}[{idx}]: invalid Modern range {m_start}..{m_end}")
            continue

        if ch_verses:
            max_v = ch_verses.get(str(v_ch))
            if max_v is None:
                errors.append(f"{label}[{idx}]: v_chapter {v_ch!r} does not exist in books.json")
            elif v_end > max_v:
                errors.append(
                    f"{label}[{idx}]: v_end {v_end} exceeds Vulgate chapter {v_ch} verse count ({max_v})"
                )

        for vv in range(v_start, v_end + 1):
            coord = (v_ch, vv)
            if coord in v_used:
                errors.append(f"{label}[{idx}]: overlapping Vulgate coordinate {coord}")
                break
            v_used.add(coord)

        if m_start > 0:
            for mv in range(m_start, m_end + 1):
                coord = (m_ch, mv)
                if coord in m_used:
                    errors.append(f"{label}[{idx}]: overlapping Modern coordinate {coord}")
                    break
                m_used.add(coord)


def validate_versification_map(
    map_path: Path, books_by_osis: Dict[str, Dict[str, Any]], errors: List[str]
) -> None:
    """Validate corpus/versification/vulgate_modern_map.json structure and bijective integrity."""
    if not map_path.exists():
        errors.append(f"Missing versification map: {map_path}")
        return

    try:
        raw = map_path.read_text(encoding="utf-8")
        _check_forbidden_source_markers(raw, "versification/vulgate_modern_map.json", errors)
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        errors.append(f"Invalid JSON in {map_path}: {exc}")
        return

    if not isinstance(payload, dict):
        errors.append(f"{map_path.name}: top-level JSON must be an object")
        return

    if payload.get("schema_version") != "1.0.0":
        errors.append(
            f"{map_path.name}: expected schema_version '1.0.0', found {payload.get('schema_version')!r}"
        )
    if payload.get("vulgate_scheme") != "vulgate" or payload.get("modern_scheme") != "modern":
        errors.append(f"{map_path.name}: must declare 'vulgate_scheme': 'vulgate' and 'modern_scheme': 'modern'")

    psalms_block = payload.get("psalms")
    if not isinstance(psalms_block, dict):
        errors.append(f"{map_path.name}: 'psalms' must be an object")
    else:
        entries = psalms_block.get("entries")
        if not isinstance(entries, list):
            errors.append(f"{map_path.name}: 'psalms.entries' must be a list")
        else:
            if len(entries) != 150:
                errors.append(f"{map_path.name}: expected 150 Psalm entries, found {len(entries)}")
            ps_meta = books_by_osis.get("Ps")
            v_used_ps: Set[Tuple[Union[int, str], int]] = set()
            m_used_ps: Set[Tuple[Union[int, str], int]] = set()
            seen_v_chapters: Set[int] = set()

            for idx, entry in enumerate(entries):
                if not isinstance(entry, dict):
                    errors.append(f"{map_path.name}.psalms.entries[{idx}]: must be an object")
                    continue
                vc = entry.get("vulgate_chapter")
                vv = entry.get("vulgate_verses")
                mod_chs = entry.get("modern_chapters")
                sup_mode = entry.get("superscription_mode")
                if not isinstance(vc, int) or isinstance(vc, bool) or not (1 <= vc <= 150):
                    errors.append(f"{map_path.name}.psalms.entries[{idx}]: invalid vulgate_chapter {vc!r}")
                    continue
                if vc in seen_v_chapters:
                    errors.append(f"{map_path.name}: duplicate Psalm entry for Vulgate Ps {vc}")
                seen_v_chapters.add(vc)

                if ps_meta:
                    expected_vv = ps_meta.get("vulgate_chapter_verses", {}).get(str(vc))
                    if expected_vv != vv:
                        errors.append(
                            f"{map_path.name} Ps {vc}: vulgate_verses={vv!r} does not match books.json ({expected_vv!r})"
                        )
                if not isinstance(mod_chs, list) or not mod_chs or not all(
                    isinstance(c, int) and not isinstance(c, bool) and 1 <= c <= 150 for c in mod_chs
                ):
                    errors.append(f"{map_path.name} Ps {vc}: invalid modern_chapters {mod_chs!r}")
                if sup_mode not in VALID_PSALM_SUP_MODES:
                    errors.append(f"{map_path.name} Ps {vc}: invalid superscription_mode {sup_mode!r}")

                entry_v_used: Set[Tuple[Union[int, str], int]] = set()
                _validate_segments_block(
                    entry.get("segments"),
                    f"{map_path.name}.psalms[{vc}]",
                    ps_meta,
                    entry_v_used,
                    m_used_ps,
                    errors,
                )
                for coord in entry_v_used:
                    if coord[0] != vc:
                        errors.append(
                            f"{map_path.name} Ps {vc}: segment v_chapter {coord[0]!r} does not match {vc}"
                        )
                    if coord in v_used_ps:
                        errors.append(f"{map_path.name} Ps {vc}: duplicate Vulgate verse {coord}")
                    v_used_ps.add(coord)
                if isinstance(vv, int) and len(entry_v_used) != vv:
                    errors.append(
                        f"{map_path.name} Ps {vc}: segments cover {len(entry_v_used)} verse(s), expected {vv}"
                    )

            if len(entries) == 150 and seen_v_chapters != set(range(1, 151)):
                errors.append(f"{map_path.name}: Psalm entries must cover all chapters 1..150")
            mod_chapters_covered = {int(c) for c, _ in m_used_ps}
            if len(entries) == 150 and mod_chapters_covered != set(range(1, 151)):
                errors.append(f"{map_path.name}: Modern Psalm chapters covered must equal 1..150")

    book_rules = payload.get("book_rules")
    if not isinstance(book_rules, list) or not book_rules:
        errors.append(f"{map_path.name}: 'book_rules' must be a non-empty list")
        return

    seen_rule_osis: Set[str] = set()
    for idx, rule in enumerate(book_rules):
        if not isinstance(rule, dict):
            errors.append(f"{map_path.name}.book_rules[{idx}]: must be an object")
            continue
        osis = rule.get("osis")
        desc = rule.get("description")
        if not isinstance(osis, str) or osis not in books_by_osis:
            errors.append(f"{map_path.name}.book_rules[{idx}]: unknown OSIS book {osis!r}")
            continue
        if osis in seen_rule_osis:
            errors.append(f"{map_path.name}: duplicate book_rules entry for '{osis}'")
            continue
        seen_rule_osis.add(osis)

        if not isinstance(desc, str) or not desc.strip():
            errors.append(f"{map_path.name}.book_rules ({osis}): missing non-empty 'description'")

        _validate_segments_block(
            rule.get("segments"),
            f"{map_path.name}.book_rules[{osis}]",
            books_by_osis.get(osis),
            set(),
            set(),
            errors,
        )


def validate_links_dir(
    links_dir: Path,
    errors: List[str],
    known_nodes: Optional[Dict[str, Set[str]]] = None,
) -> None:
    """Validate standalone JSON link sets under corpus/links/ when present."""
    if not links_dir.exists():
        return

    for link_path in sorted(links_dir.glob("*.json")):
        file_label = f"links/{link_path.name}"
        if link_path.stat().st_size >= MAX_LINK_FILE_BYTES:
            errors.append(
                f"{file_label}: file size {link_path.stat().st_size} bytes exceeds {MAX_LINK_FILE_BYTES} byte limit"
            )
        try:
            raw = link_path.read_text(encoding="utf-8")
            _check_forbidden_source_markers(raw, file_label, errors)
            payload = json.loads(raw)
        except json.JSONDecodeError as exc:
            errors.append(f"Invalid JSON in {link_path}: {exc}")
            continue

        if not isinstance(payload, dict):
            errors.append(f"{file_label}: top-level JSON must be an object")
            continue

        if payload.get("schema_version") != "1.0.0":
            errors.append(
                f"{file_label}: expected schema_version '1.0.0', found {payload.get('schema_version')!r}"
            )

        title = payload.get("title") or payload.get("link_set")
        if not isinstance(title, str) or not title.strip():
            errors.append(f"{file_label}: missing non-empty 'title' or 'link_set' identifier")

        prov_url = payload.get("provenance_url")
        if prov_url is not None and (not isinstance(prov_url, str) or not prov_url.startswith("https://")):
            errors.append(f"{file_label}: 'provenance_url' must start with https://")

        for forbidden_top in ("text", "body", "chapters"):
            if forbidden_top in payload:
                errors.append(f"{file_label}: standalone link file must not contain prose field '{forbidden_top}'")

        links = payload.get("links")
        if not isinstance(links, list):
            errors.append(f"{file_label}: 'links' must be a list")
            continue

        for idx, edge in enumerate(links):
            if not isinstance(edge, dict):
                errors.append(f"{file_label}.links[{idx}]: edge must be an object")
                continue

            for forbidden_edge in ("text", "body", "footnotes", "question"):
                if forbidden_edge in edge and edge[forbidden_edge]:
                    errors.append(
                        f"{file_label}.links[{idx}]: link edge must not contain prose field '{forbidden_edge}'"
                    )

            for endpoint in ("source", "target"):
                val = edge.get(endpoint)
                if not isinstance(val, str):
                    errors.append(f"{file_label}.links[{idx}]: '{endpoint}' must be a string")
                    continue
                match = CANONICAL_NODE_ID_RE.match(val)
                if not match or len(match.group(1)) < MIN_WORK_SLUG_LEN:
                    errors.append(
                        f"{file_label}.links[{idx}]: invalid canonical node ID {val!r} for '{endpoint}'"
                    )
                elif known_nodes and match.group(1) in known_nodes and val not in known_nodes[match.group(1)]:
                    errors.append(
                        f"{file_label}.links[{idx}]: '{endpoint}' node {val!r} does not exist in work '{match.group(1)}'"
                    )

            rel = edge.get("relationship", edge.get("type"))
            if rel is not None and (not isinstance(rel, str) or not rel.strip()):
                errors.append(f"{file_label}.links[{idx}]: relationship/type must be a non-empty string")

            for url_key in ("external_url", "source_url"):
                if url_key in edge and edge[url_key] is not None:
                    url_val = edge[url_key]
                    if not isinstance(url_val, str) or not url_val.startswith("https://"):
                        errors.append(f"{file_label}.links[{idx}]: '{url_key}' must start with https://")

            for text_key in ("note", "label"):
                if text_key in edge and edge[text_key] is not None:
                    val = edge[text_key]
                    if not isinstance(val, str):
                        errors.append(f"{file_label}.links[{idx}]: '{text_key}' must be a string")
                    elif HTML_TAG_RE.search(val):
                        errors.append(f"{file_label}.links[{idx}]: '{text_key}' must not contain raw HTML tags")


def verify_corpus(repo_root: Path, require_versification: bool = False) -> List[str]:
    """Run all corpus, versification, link, and provenance verification checks."""
    errors: List[str] = []
    corpus_dir = repo_root / "corpus"
    catalog_path = corpus_dir / "catalog.json"
    references_path = repo_root / "documents" / "references.md"

    if not catalog_path.exists():
        errors.append(f"Missing master catalog: {catalog_path}")
        return errors

    try:
        catalog_raw = catalog_path.read_text(encoding="utf-8")
        _check_forbidden_source_markers(catalog_raw, "catalog.json", errors)
        catalog = json.loads(catalog_raw)
    except json.JSONDecodeError as exc:
        errors.append(f"Invalid JSON in {catalog_path}: {exc}")
        return errors

    if catalog.get("schema_version") != "1.0.0":
        errors.append(f"catalog.json: expected schema_version '1.0.0', found {catalog.get('schema_version')!r}")

    works = catalog.get("works")
    if not isinstance(works, list):
        errors.append("catalog.json: 'works' must be a list")
        return errors

    books_by_osis: Dict[str, Dict[str, Any]] = {}
    versification_dir = corpus_dir / "versification"
    if versification_dir.exists() or require_versification:
        if not versification_dir.exists():
            errors.append(f"Missing versification directory: {versification_dir}")
        else:
            books_by_osis = validate_versification_books(versification_dir / "books.json", errors)
            validate_versification_map(versification_dir / "vulgate_modern_map.json", books_by_osis, errors)

    known_nodes: Dict[str, Set[str]] = {}
    pending_citation_checks: List[Tuple[str, str]] = []
    seen_slugs: Set[str] = set()
    for entry in works:
        if not isinstance(entry, dict):
            errors.append("catalog.json: each item in 'works' must be an object")
            continue
        slug = entry.get("work", "")
        if slug in seen_slugs:
            errors.append(f"catalog.json: duplicate work slug '{slug}'")
            continue
        if isinstance(slug, str) and slug:
            seen_slugs.add(slug)
        validate_work(
            corpus_dir,
            entry,
            errors,
            books_by_osis=books_by_osis,
            known_nodes=known_nodes,
            pending_citation_checks=pending_citation_checks,
        )

    for loc_label, target_id in pending_citation_checks:
        t_match = CANONICAL_NODE_ID_RE.match(target_id)
        if t_match and t_match.group(1) in known_nodes and target_id not in known_nodes[t_match.group(1)]:
            errors.append(f"{loc_label}: target node {target_id!r} does not exist in work '{t_match.group(1)}'")

    validate_links_dir(corpus_dir / "links", errors, known_nodes=known_nodes)
    validate_references_doc(references_path, seen_slugs, errors)
    return errors


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    default_root = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description="Verify Canon Contextus JSON corpus and provenance ledger.")
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=default_root,
        help="Path to the CanonContextus repository root",
    )
    args = parser.parse_args()

    errors = verify_corpus(args.repo_root, require_versification=True)
    if errors:
        print(f"CORPUS VERIFICATION FAILED ({len(errors)} error(s)):")
        for err in errors:
            print(f"  - {err}")
        return 1

    catalog = json.loads((args.repo_root / "corpus" / "catalog.json").read_text(encoding="utf-8"))
    work_count = len(catalog.get("works", []))
    print(f"ALL CORPUS VERIFICATION CHECKS PASSED ({work_count} registered work(s)).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
