#!/usr/bin/env python3
"""
Static Reader Chunk & Bidirectional Backlink Compiler for Canon Contextus.

Compiles verified JSON works under `corpus/works/`, versification metadata under
`corpus/versification/`, and standalone link sets under `corpus/links/*.json`
into lightweight, on-demand static JSON bundles (default: `web/public/data/`)
for the zero-server React + Vite card-deck reader without modifying `corpus/`.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
import html
import json
from pathlib import Path
import re
import shutil
import sys
import time
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple, Union

_PIPELINE_DIR = Path(__file__).resolve().parent
if str(_PIPELINE_DIR) not in sys.path:
    sys.path.insert(0, str(_PIPELINE_DIR))

from citations.aliases import BookIndex, ENGLISH_MODERN_BOUNDARY_BOOKS
from versification import VersificationCatalog

SCHEMA_VERSION = "1.0.0"
VALID_TEXT_STATUSES = {"public_domain", "external_copyrighted"}
CANONICAL_NODE_ID_RE = re.compile(r"^([a-z0-9]+(?:-[a-z0-9]+)*):([^\s]+)$")
SAFE_CHUNK_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
FORBIDDEN_EXTERNAL_PROSE_FIELDS = (
    "text",
    "body",
    "footnotes",
    "notes",
    "question",
    "answer",
    "prose",
    "quote",
    "content",
    "snippet",
    "preview",
)
MANAGED_ROOT_FILES = (
    "catalog.json",
    "toc.json",
    "versification.json",
    "routes.json",
    "search_records.json",
)
MANAGED_SUBDIRS = ("toc", "routes", "chunks", "links")
MAX_SNIPPET_CHARS = 100
LITURGICAL_METADATA_KEYS = (
    "division",
    "division_title",
    "mass_id",
    "mass_title",
    "latin_incipit",
    "liturgical_rank",
    "liturgical_color",
    "roman_station",
    "feast_date",
    "season",
)


class BuildIndexError(ValueError):
    """Raised when corpus validation, copyright enforcement, or graph checks fail."""


@dataclass
class NodeRecord:
    """In-memory index record for a single canonical addressable passage."""

    node_id: str
    work: str
    work_title: str
    text_status: str
    chunk_id: str
    global_order: int
    work_priority: int
    label: str
    breadcrumb: str
    dual_label: Optional[str] = None
    external_url: Optional[str] = None
    snippet: Optional[str] = None
    search_text: Optional[str] = None


@dataclass
class ChunkSpec:
    """Compiled reader chunk ready to emit to chunks/<work>/<chunk_id>.json."""

    work: str
    work_title: str
    text_status: str
    chunk_id: str
    payload: Dict[str, Any]
    node_ids: List[str] = field(default_factory=list)
    chapter_node_id: Optional[str] = None
    search_title: str = ""
    search_breadcrumb: str = ""


def write_deterministic_json(path: Path, payload: Any) -> None:
    """Write UTF-8 JSON without BOM and with consistent LF line endings."""
    path.parent.mkdir(parents=True, exist_ok=True)
    serialized = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    path.write_text(serialized, encoding="utf-8", newline="\n")


def _load_json(path: Path, label: str) -> Any:
    if not path.exists():
        raise BuildIndexError(f"Missing required JSON file ({label}): {path}")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise BuildIndexError(f"Invalid JSON in {label} ({path}): {exc}") from exc


def _truncate_snippet(raw: str, max_len: int = MAX_SNIPPET_CHARS) -> str:
    collapsed = " ".join(raw.split()).strip()
    if len(collapsed) <= max_len:
        return collapsed
    cutoff = collapsed.rfind(" ", 0, max_len - 3)
    if cutoff < max_len // 2:
        cutoff = max_len - 3
    return collapsed[:cutoff].rstrip(" ,;:") + "..."


def _validate_chunk_id(chunk_id: str, work: str) -> str:
    if not SAFE_CHUNK_ID_RE.match(chunk_id) or ".." in chunk_id:
        raise BuildIndexError(f"Unsafe or invalid chunk_id {chunk_id!r} for work '{work}'")
    return chunk_id


def _work_sort_priority(work_slug: str, text_status: str) -> int:
    """Order commentary/catechism works before Scripture cross-references in backlinks."""
    if work_slug == "douay-rheims":
        return 2
    if text_status == "external_copyrighted":
        return 1
    return 0


def _assert_no_external_prose(obj: Dict[str, Any], loc: str) -> None:
    for field_name in FORBIDDEN_EXTERNAL_PROSE_FIELDS:
        if field_name in obj:
            raise BuildIndexError(
                f"Copyright guardrail violation in {loc}: "
                f"external_copyrighted data must not contain '{field_name}'"
            )


def _format_node_label(
    work: str,
    node: Dict[str, Any],
    default_mass_title: Optional[str] = None,
) -> str:
    if isinstance(node.get("label"), str) and node["label"].strip():
        return node["label"].strip()
    node_type = node.get("type")
    if work == "baltimore-catechism":
        if node_type == "prayer":
            p_num = node.get("prayer_number")
            title = str(node.get("title", "")).strip()
            return f"Prayer {p_num}: {title}" if title else f"Prayer {p_num}"
        if node_type == "lesson_intro":
            return str(node.get("title") or f"Lesson {node.get('lesson')} Introduction").strip()
        if node_type == "qa":
            q_num = node.get("question_number")
            lesson = node.get("lesson")
            return f"Lesson {lesson}, Q. {q_num}"
    if work == "catechism-of-trent":
        part = node.get("part")
        chapter = node.get("chapter")
        paragraph = node.get("paragraph")
        return f"Trent {part}.{chapter}.{paragraph}"
    mass_title = str(node.get("mass_title") or default_mass_title or "").strip()
    node_title = str(node.get("title") or "").strip()
    if mass_title and node_title:
        return mass_title if mass_title == node_title else f"{mass_title}: {node_title}"
    if mass_title:
        return mass_title
    if node_title and "mass_id" in node:
        return node_title
    raw_id = str(node.get("id", ""))
    if ":" in raw_id:
        return raw_id.split(":", 1)[1]
    return raw_id


def _format_node_snippet(work: str, node: Dict[str, Any]) -> str:
    if work == "baltimore-catechism" and node.get("type") == "qa":
        q_num = node.get("question_number")
        question = str(node.get("question", "")).strip()
        answer = str(node.get("text", "")).strip()
        combined = f"Q. {q_num}: {question} {answer}".strip()
        return _truncate_snippet(combined)
    if (
        node.get("type") == "prayer"
        and node.get("title")
        and "mass_id" not in node
        and not node.get("mass_title")
    ):
        combined = f"{node['title']}: {node.get('text', '')}".strip()
        return _truncate_snippet(combined)
    return _truncate_snippet(str(node.get("text", "")))


def _build_node_search_text(node: Dict[str, Any]) -> str:
    parts: List[str] = []
    for key in ("title", "latin_incipit", "question", "latin_text", "text"):
        val = node.get(key)
        if isinstance(val, str) and val.strip():
            parts.append(" ".join(val.split()))
    for list_key in ("rubrics", "footnotes", "notes"):
        items = node.get(list_key)
        if isinstance(items, list):
            for entry in items:
                if isinstance(entry, str) and entry.strip():
                    parts.append(" ".join(entry.split()))
    return "\n".join(parts)


def _format_chapter_header(
    book: Any, ch_key: str, versification: VersificationCatalog
) -> Tuple[str, str, Dict[str, Any]]:
    v_title = "Psalm" if book.osis == "Ps" else book.vulgate_title
    ch_label = "Prologue" if ch_key == "P" else ch_key
    title = f"{v_title} {ch_label}"
    dual_label = versification.format_dual_label(book.osis, ch_key)
    norm_ch: Union[int, str] = "P" if ch_key == "P" else int(ch_key)

    modern_chapters: List[Union[int, str]] = [norm_ch]
    if book.osis == "Ps" and isinstance(norm_ch, int):
        segs = versification._segments_by_osis.get("Ps", [])
        m_chs = sorted({int(s.m_chapter) for s in segs if s.v_chapter == norm_ch and s.m_start > 0})
        if m_chs:
            modern_chapters = list(m_chs)
    elif book.osis in versification._segments_by_osis:
        segs = versification._segments_by_osis[book.osis]
        m_chs_set = {
            s.m_chapter
            for s in segs
            if s.v_chapter == norm_ch and s.m_start > 0
        }
        if m_chs_set:
            modern_chapters = sorted(m_chs_set, key=lambda x: (0 if x == "P" else 1, str(x)))

    title_differs = book.vulgate_title != book.modern_title
    chapter_differs = modern_chapters != [norm_ch]
    meta: Dict[str, Any] = {
        "scheme": "vulgate",
        "title_differs": title_differs,
        "chapter_differs": chapter_differs,
        "vulgate_title": book.vulgate_title,
        "modern_title": book.modern_title,
        "modern_abbrev": book.modern_abbrev,
        "modern_chapters": modern_chapters,
        "dual_label": dual_label,
    }
    return title, dual_label, meta


def _collect_citation_targets(cit: Dict[str, Any]) -> List[str]:
    seen: Set[str] = set()
    ordered: List[str] = []
    primary = cit.get("target")
    if isinstance(primary, str) and primary:
        seen.add(primary)
        ordered.append(primary)
    targets = cit.get("targets")
    if isinstance(targets, list):
        for tgt in targets:
            if isinstance(tgt, str) and tgt and tgt not in seen:
                seen.add(tgt)
                ordered.append(tgt)
    return ordered


def _compile_chapter_work(
    work_slug: str,
    work_title: str,
    text_status: str,
    manifest: Dict[str, Any],
    work_dir: Path,
    versification: VersificationCatalog,
    node_registry: Dict[str, NodeRecord],
    raw_outgoing_edges: List[Tuple[str, str, Dict[str, Any]]],
    global_order_start: int,
) -> Tuple[List[ChunkSpec], Dict[str, Any], Dict[str, Any], Dict[str, Dict[str, Any]], int]:
    """Compile a chapter-based public_domain work (such as douay-rheims)."""
    if text_status != "public_domain":
        raise BuildIndexError(
            f"Chapter-based work '{work_slug}' must have text_status 'public_domain'"
        )

    files = manifest.get("files", [])
    if not isinstance(files, list) or not files:
        raise BuildIndexError(f"Work '{work_slug}' manifest has empty or invalid 'files'")

    work_priority = _work_sort_priority(work_slug, text_status)
    global_order = global_order_start
    chunks: List[ChunkSpec] = []
    toc_books: List[Dict[str, Any]] = []
    chapter_route_map: Dict[str, str] = {}
    book_route_shards: Dict[str, Dict[str, Any]] = {}

    for rel_name in files:
        payload = _load_json(work_dir / rel_name, f"{work_slug}/{rel_name}")
        osis = str(payload.get("osis") or payload.get("book") or "").strip()
        if not osis:
            raise BuildIndexError(f"{work_slug}/{rel_name}: missing 'osis' or 'book'")

        book = versification.get_book(osis, scheme="vulgate")
        chapters = payload.get("chapters")
        if not isinstance(chapters, dict) or not chapters:
            raise BuildIndexError(f"{work_slug}/{rel_name}: missing non-empty 'chapters'")

        book_meta = {
            "order": book.order,
            "testament": book.testament,
            "testament_order": book.testament_order,
            "code": book.code,
            "osis": book.osis,
            "usfm": book.usfm,
            "vulgate_title": book.vulgate_title,
            "modern_title": book.modern_title,
            "deuterocanonical": book.deuterocanonical,
            "has_prologue": book.has_prologue,
        }
        toc_chapters: List[Dict[str, Any]] = []
        book_nodes_map: Dict[str, str] = {}

        for ch_key, verses_map in chapters.items():
            if not isinstance(verses_map, dict) or not verses_map:
                raise BuildIndexError(f"{work_slug}/{rel_name} chapter {ch_key!r}: empty chapter")

            chunk_id = _validate_chunk_id(f"{book.osis}.{ch_key}", work_slug)
            ch_node_id = f"{work_slug}:{book.osis}.{ch_key}"
            if ch_node_id in node_registry:
                raise BuildIndexError(f"Duplicate canonical node ID: {ch_node_id}")

            ch_title, ch_dual_label, vers_meta = _format_chapter_header(
                book, ch_key, versification
            )
            breadcrumb = f"{work_title} > {book.vulgate_title} > {ch_title}"

            # Register chapter-level node so chapter-granularity citations resolve cleanly.
            first_verse_text = ""
            for v_obj in verses_map.values():
                if isinstance(v_obj, dict) and isinstance(v_obj.get("text"), str):
                    first_verse_text = v_obj["text"]
                    break
            node_registry[ch_node_id] = NodeRecord(
                node_id=ch_node_id,
                work=work_slug,
                work_title=work_title,
                text_status=text_status,
                chunk_id=chunk_id,
                global_order=global_order,
                work_priority=work_priority,
                label=ch_title,
                breadcrumb=breadcrumb,
                dual_label=ch_dual_label if ch_dual_label != ch_title else None,
                snippet=_truncate_snippet(first_verse_text) if first_verse_text else None,
            )
            global_order += 1
            chapter_route_map[ch_node_id] = chunk_id
            book_nodes_map[ch_node_id] = chunk_id

            compiled_nodes: List[Dict[str, Any]] = []
            chunk_node_ids: List[str] = [ch_node_id]
            has_verse_differences = False
            norm_ch: Union[int, str] = "P" if ch_key == "P" else int(ch_key)

            for v_key, v_obj in verses_map.items():
                if not isinstance(v_obj, dict) or not isinstance(v_obj.get("text"), str):
                    raise BuildIndexError(
                        f"{work_slug}/{rel_name} {ch_key}:{v_key}: missing verse 'text'"
                    )
                if not v_key.isdigit():
                    raise BuildIndexError(
                        f"{work_slug}/{rel_name} {ch_key}:{v_key}: verse key must be numeric"
                    )
                v_num = int(v_key)
                v_node_id = f"{work_slug}:{book.osis}.{ch_key}.{v_key}"
                if v_node_id in node_registry:
                    raise BuildIndexError(f"Duplicate canonical node ID: {v_node_id}")

                v_title = "Psalm" if book.osis == "Ps" else book.vulgate_title
                v_ch_disp = "Prologue" if ch_key == "P" else ch_key
                v_label = f"{v_title} {v_ch_disp}:{v_num}"
                v_dual_label = versification.format_dual_label(book.osis, norm_ch, v_num)
                mapped = versification.convert(
                    book=book.osis,
                    chapter=norm_ch,
                    verse=v_num,
                    from_scheme="vulgate",
                    to_scheme="modern",
                )
                differs = v_dual_label != v_label
                if differs:
                    has_verse_differences = True

                text_val = v_obj["text"]
                node_registry[v_node_id] = NodeRecord(
                    node_id=v_node_id,
                    work=work_slug,
                    work_title=work_title,
                    text_status=text_status,
                    chunk_id=chunk_id,
                    global_order=global_order,
                    work_priority=work_priority,
                    label=v_label,
                    breadcrumb=f"{book.vulgate_title} {v_ch_disp}",
                    dual_label=v_dual_label if differs else None,
                    snippet=_truncate_snippet(text_val),
                    search_text=_build_node_search_text(v_obj),
                )
                global_order += 1
                book_nodes_map[v_node_id] = chunk_id
                chunk_node_ids.append(v_node_id)

                node_out: Dict[str, Any] = {
                    "id": v_node_id,
                    "verse": v_key,
                    "verse_number": v_num,
                    "label": v_label,
                }
                if differs:
                    node_out["dual_label"] = v_dual_label
                    m_ch_disp = "Prologue" if mapped.chapter == "P" else str(mapped.chapter)
                    if mapped.is_superscription:
                        m_label = f"{book.modern_abbrev} {m_ch_disp} Title"
                    elif mapped.verse_end is not None:
                        m_label = (
                            f"{book.modern_abbrev} {m_ch_disp}:{mapped.verse}-{mapped.verse_end}"
                        )
                    else:
                        m_label = f"{book.modern_abbrev} {m_ch_disp}:{mapped.verse}"
                    modern_ref: Dict[str, Any] = {
                        "chapter": mapped.chapter,
                        "verse": mapped.verse,
                        "label": m_label,
                    }
                    if mapped.verse_end is not None:
                        modern_ref["verse_end"] = mapped.verse_end
                    if mapped.is_superscription:
                        modern_ref["is_superscription"] = True
                    if mapped.note:
                        modern_ref["note"] = mapped.note
                    node_out["modern_ref"] = modern_ref

                node_out["text"] = text_val
                for flow_flag in ("paragraph_start", "poetry", "stanza_start"):
                    if v_obj.get(flow_flag) is True:
                        node_out[flow_flag] = True
                if "footnotes" in v_obj:
                    node_out["footnotes"] = v_obj["footnotes"]
                if "citations" in v_obj:
                    node_out["citations"] = v_obj["citations"]
                    for cit in v_obj["citations"]:
                        for tgt in _collect_citation_targets(cit):
                            raw_outgoing_edges.append(
                                (
                                    v_node_id,
                                    tgt,
                                    {
                                        "relationship": cit.get("relationship", "citation"),
                                        "origin": "inline_citation",
                                        "citation_label": cit.get("label"),
                                        "qualifier": cit.get("qualifier"),
                                        "exact": cit.get("exact"),
                                        "note": cit.get("note"),
                                    },
                                )
                            )
                compiled_nodes.append(node_out)

            vers_meta["has_verse_differences"] = has_verse_differences
            chunk_payload: Dict[str, Any] = {
                "schema_version": SCHEMA_VERSION,
                "work": work_slug,
                "work_title": work_title,
                "text_status": text_status,
                "chunk_id": chunk_id,
                "node_id": ch_node_id,
                "title": ch_title,
            }
            if ch_dual_label != ch_title:
                chunk_payload["dual_label"] = ch_dual_label
            chunk_payload.update(
                {
                    "breadcrumb": breadcrumb,
                    "book": book_meta,
                    "chapter": ch_key,
                    "versification": vers_meta,
                    "prev_chunk_id": None,
                    "next_chunk_id": None,
                    "links_path": f"links/{work_slug}/{chunk_id}.json",
                    "node_count": len(compiled_nodes),
                    "nodes": compiled_nodes,
                }
            )
            chunks.append(
                ChunkSpec(
                    work=work_slug,
                    work_title=work_title,
                    text_status=text_status,
                    chunk_id=chunk_id,
                    payload=chunk_payload,
                    node_ids=chunk_node_ids,
                    chapter_node_id=ch_node_id,
                    search_title=ch_dual_label,
                    search_breadcrumb=breadcrumb,
                )
            )

            toc_ch_entry: Dict[str, Any] = {
                "chunk_id": chunk_id,
                "chapter": ch_key,
                "label": ch_title,
                "first_node_id": compiled_nodes[0]["id"],
                "verse_count": len(compiled_nodes),
            }
            if ch_dual_label != ch_title:
                toc_ch_entry["dual_label"] = ch_dual_label
            if vers_meta["chapter_differs"]:
                toc_ch_entry["modern_chapters"] = vers_meta["modern_chapters"]
            toc_chapters.append(toc_ch_entry)

        toc_books.append(
            {
                **book_meta,
                "chapter_count": len(toc_chapters),
                "chapters": toc_chapters,
            }
        )
        book_route_shards[book.osis] = {
            "schema_version": SCHEMA_VERSION,
            "work": work_slug,
            "osis": book.osis,
            "node_count": len(book_nodes_map),
            "nodes": book_nodes_map,
        }

    toc_payload: Dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "work": work_slug,
        "work_title": work_title,
        "text_status": text_status,
        "book_count": len(toc_books),
        "chunk_count": len(chunks),
        "books": toc_books,
    }
    route_index_payload: Dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "work": work_slug,
        "work_title": work_title,
        "chapter_count": len(chapter_route_map),
        "verse_count": sum(len(s["nodes"]) for s in book_route_shards.values())
        - len(chapter_route_map),
        "books": {
            b["osis"]: f"routes/{work_slug}/{b['osis']}.json" for b in toc_books
        },
        "chapters": chapter_route_map,
    }
    return chunks, toc_payload, route_index_payload, book_route_shards, global_order


def _partition_mass_work(
    work_slug: str,
    all_nodes: List[Tuple[str, Dict[str, Any], Dict[str, Any]]],
) -> List[Tuple[str, Dict[str, Any], List[Dict[str, Any]]]]:
    """Partition liturgical nodes carrying `mass_id` into one chunk per Mass or Ordinary section."""
    grouped_items: List[Tuple[str, List[Tuple[Dict[str, Any], Dict[str, Any]]]]] = []
    group_idx: Dict[str, int] = {}

    for rel_name, file_payload, node in all_nodes:
        raw_mass_id = node.get("mass_id")
        if not isinstance(raw_mass_id, str):
            raise BuildIndexError(
                f"{work_slug}/{rel_name} ({node['id']}): missing string 'mass_id'"
            )
        cid = _validate_chunk_id(raw_mass_id, work_slug)
        if cid not in group_idx:
            group_idx[cid] = len(grouped_items)
            grouped_items.append((cid, []))
        grouped_items[group_idx[cid]][1].append((file_payload, node))

    groups: List[Tuple[str, Dict[str, Any], List[Dict[str, Any]]]] = []
    for cid, items in grouped_items:
        mass_index_entry: Dict[str, Any] = {}
        for file_payload, _ in items:
            raw_index = file_payload.get("mass_index")
            if isinstance(raw_index, list):
                for entry in raw_index:
                    if isinstance(entry, dict) and entry.get("mass_id") == cid:
                        mass_index_entry = entry
                        break
            if mass_index_entry:
                break

        meta: Dict[str, Any] = {"kind": "mass", "mass_id": cid}

        div_val = mass_index_entry.get("division")
        if div_val is None:
            for _, node in items:
                if node.get("division") is not None:
                    div_val = node["division"]
                    break
        if div_val is None:
            for file_payload, _ in items:
                if file_payload.get("division") is not None:
                    div_val = file_payload["division"]
                    break
        if div_val is not None:
            meta["division"] = div_val

        for key in LITURGICAL_METADATA_KEYS:
            if key in ("division", "mass_id"):
                continue
            val = mass_index_entry.get(key)
            if not (isinstance(val, str) and val.strip()):
                val = None
                for _, node in items:
                    cand = node.get(key)
                    if isinstance(cand, str) and cand.strip():
                        val = cand.strip()
                        break
            if val is None:
                for file_payload, _ in items:
                    cand = file_payload.get(key)
                    if isinstance(cand, str) and cand.strip():
                        val = cand.strip()
                        break
            if isinstance(val, str) and val.strip():
                meta[key] = val.strip()

        title = str(
            meta.get("mass_title")
            or items[0][1].get("title")
            or items[0][0].get("title")
            or cid
        ).strip()
        div_title = meta.get("division_title")
        breadcrumb = (
            f"{div_title} > {title}"
            if isinstance(div_title, str) and div_title and div_title != title
            else title
        )
        meta["title"] = title
        meta["breadcrumb"] = breadcrumb
        groups.append((cid, meta, [node for _, node in items]))

    return groups


def _partition_node_work(
    work_slug: str,
    file_entries: List[Tuple[str, Dict[str, Any]]],
    text_status: str,
) -> List[Tuple[str, Dict[str, Any], List[Dict[str, Any]]]]:
    """
    Partition a node-based work into responsive reading chunks.

    - Liturgical Missal style (`mass_id`): `<mass_id>` (e.g., `ordo.canon`, `tempora.easter-sunday`)
    - Baltimore Catechism style (`lesson` + optional `prayer` type): `P`, `L0`..`L37`
    - Catechism of Trent style (`part` + `chapter`): `<part>.<chapter>`
    - External copyrighted / structural catechism (`catechism-ccc`): contiguous
      `(part, section_title, chapter_title, article_title, subsection_title)` sections
    - Fallback: one chunk per source file stem
    """
    all_nodes: List[Tuple[str, Dict[str, Any], Dict[str, Any]]] = []
    for rel_name, payload in file_entries:
        nodes = payload.get("nodes")
        if not isinstance(nodes, list) or not nodes:
            raise BuildIndexError(f"{work_slug}/{rel_name}: 'nodes' must be a non-empty list")
        if text_status == "external_copyrighted":
            _assert_no_external_prose(payload, f"{work_slug}/{rel_name}")
        for node in nodes:
            if not isinstance(node, dict) or not isinstance(node.get("id"), str):
                raise BuildIndexError(f"{work_slug}/{rel_name}: invalid node entry")
            if text_status == "external_copyrighted":
                _assert_no_external_prose(node, f"{work_slug}/{rel_name} ({node['id']})")
                ext_url = node.get("external_url", "")
                if not isinstance(ext_url, str) or not ext_url.startswith("https://"):
                    raise BuildIndexError(
                        f"{work_slug}/{rel_name} ({node['id']}): missing https:// external_url"
                    )
            all_nodes.append((rel_name, payload, node))

    # Case 0: Liturgical Mass-partitioned work (e.g., roman-missal)
    if any("mass_id" in node for _, _, node in all_nodes):
        return _partition_mass_work(work_slug, all_nodes)

    first_node = all_nodes[0][2]

    # Case 1: Lesson-based Q&A catechism (e.g., baltimore-catechism)
    if "lesson" in first_node:
        groups: List[Tuple[str, Dict[str, Any], List[Dict[str, Any]]]] = []
        group_idx: Dict[str, int] = {}
        for _, file_payload, node in all_nodes:
            if node.get("type") == "prayer":
                cid = "P"
                meta: Dict[str, Any] = {
                    "kind": "lesson",
                    "lesson": 0,
                    "title": "Preliminary Prayers",
                    "breadcrumb": "Preliminary Prayers",
                }
            else:
                lesson_num = node["lesson"]
                cid = f"L{lesson_num}"
                raw_title = str(file_payload.get("lesson_title") or f"Lesson {lesson_num}").strip()
                if lesson_num == 0:
                    title = "Lesson 0: Introductory Catechism"
                else:
                    title = f"Lesson {lesson_num}: {raw_title}"
                meta = {
                    "kind": "lesson",
                    "lesson": lesson_num,
                    "title": title,
                    "breadcrumb": title,
                }
                if isinstance(file_payload.get("question_range"), list):
                    meta["question_range"] = file_payload["question_range"]
            if cid not in group_idx:
                group_idx[cid] = len(groups)
                groups.append((cid, meta, []))
            groups[group_idx[cid]][2].append(node)
        return groups

    # Case 2: Part + Chapter numbered work (e.g., catechism-of-trent)
    if "part" in first_node and "chapter" in first_node:
        groups = []
        group_idx = {}
        for _, file_payload, node in all_nodes:
            part = node["part"]
            chapter = node["chapter"]
            cid = f"{part}.{chapter}"
            if cid not in group_idx:
                part_title = str(
                    node.get("part_title") or file_payload.get("part_title") or f"Part {part}"
                ).strip()
                chapter_title = str(node.get("chapter_title") or f"Chapter {chapter}").strip()
                chapter_quote: Optional[str] = None
                for ch_entry in file_payload.get("chapter_index", []):
                    if isinstance(ch_entry, dict) and ch_entry.get("chapter") == chapter:
                        if isinstance(ch_entry.get("chapter_quote"), str):
                            chapter_quote = ch_entry["chapter_quote"]
                        break
                meta = {
                    "kind": "chapter",
                    "part": part,
                    "part_title": part_title,
                    "chapter": chapter,
                    "chapter_title": chapter_title,
                    "title": chapter_title,
                    "breadcrumb": f"{part_title} > {chapter_title}",
                }
                if chapter_quote:
                    meta["chapter_quote"] = chapter_quote
                group_idx[cid] = len(groups)
                groups.append((cid, meta, []))
            groups[group_idx[cid]][2].append(node)
        return groups

    # Case 3: Hierarchical external_copyrighted or structural section work (e.g., catechism-ccc)
    if text_status == "external_copyrighted" or "paragraph" in first_node:
        grouped_sections: List[Tuple[Tuple[Any, ...], List[Dict[str, Any]]]] = []
        for _, _, node in all_nodes:
            struct_key = (
                node.get("part"),
                node.get("section_title") or "",
                node.get("chapter_title") or "",
                node.get("article_title") or "",
                node.get("subsection_title") or "",
            )
            if not grouped_sections or grouped_sections[-1][0] != struct_key:
                grouped_sections.append((struct_key, []))
            grouped_sections[-1][1].append(node)

        groups = []
        for idx, (_, sec_nodes) in enumerate(grouped_sections, start=1):
            head = sec_nodes[0]
            tail = sec_nodes[-1]
            if isinstance(head.get("paragraph"), int) and isinstance(tail.get("paragraph"), int):
                p_start = head["paragraph"]
                p_end = tail["paragraph"]
                cid = str(p_start) if p_start == p_end else f"{p_start}-{p_end}"
                para_range = [p_start, p_end]
                default_title = (
                    f"CCC {p_start}" if p_start == p_end else f"CCC {p_start}-{p_end}"
                )
            else:
                cid = f"sec-{idx}"
                para_range = None
                default_title = f"Section {idx}"

            title = str(
                head.get("subsection_title")
                or head.get("article_title")
                or head.get("chapter_title")
                or head.get("section_title")
                or head.get("part_title")
                or default_title
            ).strip()
            meta = {
                "kind": "section",
                "title": title,
                "breadcrumb": str(head.get("breadcrumb") or title),
            }
            for h_key in (
                "part",
                "part_title",
                "section_title",
                "chapter_title",
                "article_title",
                "subsection_title",
                "external_url",
            ):
                if head.get(h_key) is not None:
                    meta[h_key] = head[h_key]
            if para_range is not None:
                meta["paragraph_range"] = para_range
            groups.append((cid, meta, sec_nodes))
        return groups

    # Case 4: Generic per-file fallback
    groups = []
    for rel_name, file_payload, _ in all_nodes:
        stem = Path(rel_name).stem
        if not any(g[0] == stem for g in groups):
            f_nodes = list(file_payload["nodes"])
            title = str(
                file_payload.get("title")
                or file_payload.get("part_title")
                or stem.replace("-", " ").replace("_", " ")
            )
            groups.append(
                (
                    stem,
                    {"kind": "section", "title": title, "breadcrumb": title},
                    f_nodes,
                )
            )
    return groups


def _compile_node_work(
    work_slug: str,
    work_title: str,
    text_status: str,
    manifest: Dict[str, Any],
    work_dir: Path,
    node_registry: Dict[str, NodeRecord],
    raw_outgoing_edges: List[Tuple[str, str, Dict[str, Any]]],
    global_order_start: int,
) -> Tuple[List[ChunkSpec], Dict[str, Any], Dict[str, Any], int]:
    """Compile a node-based work (public_domain or external_copyrighted)."""
    files = manifest.get("files", [])
    if not isinstance(files, list) or not files:
        raise BuildIndexError(f"Work '{work_slug}' manifest has empty or invalid 'files'")

    file_entries: List[Tuple[str, Dict[str, Any]]] = []
    for rel_name in files:
        payload = _load_json(work_dir / rel_name, f"{work_slug}/{rel_name}")
        file_entries.append((rel_name, payload))

    grouped = _partition_node_work(work_slug, file_entries, text_status)
    work_priority = _work_sort_priority(work_slug, text_status)
    global_order = global_order_start

    chunks: List[ChunkSpec] = []
    toc_sections: List[Dict[str, Any]] = []
    route_nodes: Dict[str, str] = {}
    ccc_ranges: List[Dict[str, Any]] = []

    for raw_cid, meta, nodes in grouped:
        chunk_id = _validate_chunk_id(raw_cid, work_slug)
        compiled_nodes: List[Dict[str, Any]] = []
        chunk_node_ids: List[str] = []

        for node in nodes:
            node_id = str(node["id"])
            id_match = CANONICAL_NODE_ID_RE.match(node_id)
            if not id_match or id_match.group(1) != work_slug:
                raise BuildIndexError(
                    f"Invalid canonical node ID {node_id!r} inside work '{work_slug}'"
                )
            if node_id in node_registry:
                raise BuildIndexError(f"Duplicate canonical node ID: {node_id}")

            label = _format_node_label(
                work_slug,
                node,
                default_mass_title=meta.get("mass_title"),
            )
            breadcrumb = str(node.get("breadcrumb") or meta["breadcrumb"]).strip()
            ext_url = node.get("external_url") if text_status == "external_copyrighted" else None
            snippet = _format_node_snippet(work_slug, node) if text_status == "public_domain" else None
            search_text = _build_node_search_text(node) if text_status == "public_domain" else None

            node_registry[node_id] = NodeRecord(
                node_id=node_id,
                work=work_slug,
                work_title=work_title,
                text_status=text_status,
                chunk_id=chunk_id,
                global_order=global_order,
                work_priority=work_priority,
                label=label,
                breadcrumb=breadcrumb,
                external_url=ext_url,
                snippet=snippet,
                search_text=search_text,
            )
            global_order += 1
            route_nodes[node_id] = chunk_id
            chunk_node_ids.append(node_id)

            node_out = dict(node)
            if text_status == "external_copyrighted":
                _assert_no_external_prose(node_out, f"compiled {work_slug} node {node_id}")
            if "label" not in node_out:
                node_out["label"] = label

            if "citations" in node:
                for cit in node["citations"]:
                    for tgt in _collect_citation_targets(cit):
                        raw_outgoing_edges.append(
                            (
                                node_id,
                                tgt,
                                {
                                    "relationship": cit.get("relationship", "citation"),
                                    "origin": "inline_citation",
                                    "citation_label": cit.get("label"),
                                    "qualifier": cit.get("qualifier"),
                                    "exact": cit.get("exact"),
                                    "note": cit.get("note"),
                                },
                            )
                        )
            compiled_nodes.append(node_out)

        chunk_payload: Dict[str, Any] = {
            "schema_version": SCHEMA_VERSION,
            "work": work_slug,
            "work_title": work_title,
            "text_status": text_status,
            "chunk_id": chunk_id,
            "title": meta["title"],
            "breadcrumb": meta["breadcrumb"],
        }
        for opt_key in (
            "lesson",
            "question_range",
            "part",
            "part_title",
            "chapter",
            "chapter_title",
            "chapter_quote",
            "section_title",
            "article_title",
            "subsection_title",
            "paragraph_range",
            "external_url",
            *LITURGICAL_METADATA_KEYS,
        ):
            if meta.get(opt_key) is not None:
                chunk_payload[opt_key] = meta[opt_key]

        if text_status == "external_copyrighted":
            _assert_no_external_prose(chunk_payload, f"compiled chunk {work_slug}/{chunk_id}")

        chunk_payload.update(
            {
                "prev_chunk_id": None,
                "next_chunk_id": None,
                "links_path": f"links/{work_slug}/{chunk_id}.json",
                "node_count": len(compiled_nodes),
                "nodes": compiled_nodes,
            }
        )
        chunks.append(
            ChunkSpec(
                work=work_slug,
                work_title=work_title,
                text_status=text_status,
                chunk_id=chunk_id,
                payload=chunk_payload,
                node_ids=chunk_node_ids,
                search_title=f"{work_title}: {meta['title']}",
                search_breadcrumb=meta["breadcrumb"],
            )
        )

        toc_entry: Dict[str, Any] = {
            "chunk_id": chunk_id,
            "title": meta["title"],
            "breadcrumb": meta["breadcrumb"],
            "node_count": len(compiled_nodes),
            "first_node_id": compiled_nodes[0]["id"],
        }
        for opt_key in (
            "lesson",
            "question_range",
            "part",
            "part_title",
            "chapter",
            "chapter_title",
            "section_title",
            "article_title",
            "subsection_title",
            "paragraph_range",
            "external_url",
            *LITURGICAL_METADATA_KEYS,
        ):
            if meta.get(opt_key) is not None:
                toc_entry[opt_key] = meta[opt_key]
        toc_sections.append(toc_entry)

        if "paragraph_range" in meta:
            p_start, p_end = meta["paragraph_range"]
            ccc_ranges.append({"start": p_start, "end": p_end, "chunk_id": chunk_id})

    toc_payload: Dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "work": work_slug,
        "work_title": work_title,
        "text_status": text_status,
        "chunk_count": len(chunks),
        "sections": toc_sections,
    }
    route_payload: Dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "work": work_slug,
        "work_title": work_title,
        "node_count": len(route_nodes),
        "nodes": route_nodes,
    }
    if ccc_ranges:
        route_payload["ranges"] = ccc_ranges

    return chunks, toc_payload, route_payload, global_order


def _link_prev_next(chunks: List[ChunkSpec]) -> None:
    for idx, spec in enumerate(chunks):
        spec.payload["prev_chunk_id"] = chunks[idx - 1].chunk_id if idx > 0 else None
        spec.payload["next_chunk_id"] = (
            chunks[idx + 1].chunk_id if idx + 1 < len(chunks) else None
        )


def _load_standalone_links(
    links_dir: Path,
    raw_outgoing_edges: List[Tuple[str, str, Dict[str, Any]]],
) -> int:
    if not links_dir.exists():
        return 0
    link_files = sorted(links_dir.glob("*.json"))
    for link_path in link_files:
        payload = _load_json(link_path, f"links/{link_path.name}")
        link_set = str(payload.get("link_set") or link_path.stem)
        links = payload.get("links")
        if not isinstance(links, list):
            raise BuildIndexError(f"links/{link_path.name}: 'links' must be a list")
        for idx, edge in enumerate(links):
            if not isinstance(edge, dict):
                raise BuildIndexError(f"links/{link_path.name}.links[{idx}]: must be an object")
            src = edge.get("source")
            tgt = edge.get("target")
            if not isinstance(src, str) or not isinstance(tgt, str):
                raise BuildIndexError(
                    f"links/{link_path.name}.links[{idx}]: missing 'source' or 'target'"
                )
            raw_outgoing_edges.append(
                (
                    src,
                    tgt,
                    {
                        "relationship": edge.get("relationship", edge.get("type", "cross_reference")),
                        "origin": "standalone_link_set",
                        "link_set": link_set,
                        "citation_label": edge.get("label"),
                        "note": edge.get("note"),
                    },
                )
            )
    return len(link_files)


def _deduplicate_and_validate_edges(
    raw_edges: List[Tuple[str, str, Dict[str, Any]]],
    node_registry: Dict[str, NodeRecord],
) -> Tuple[Dict[str, List[Tuple[str, Dict[str, Any]]]], Dict[str, List[Tuple[str, Dict[str, Any]]]], int]:
    """Validate all edge endpoints against node_registry and deduplicate by (source, target)."""
    broken: List[str] = []
    deduped: Dict[Tuple[str, str], Dict[str, Any]] = {}

    for src, tgt, meta in raw_edges:
        if src not in node_registry:
            broken.append(f"Unknown source node '{src}' -> '{tgt}'")
            continue
        if tgt not in node_registry:
            broken.append(f"Broken reference from '{src}' -> non-existent target '{tgt}'")
            continue
        if src == tgt:
            continue

        key = (src, tgt)
        if key not in deduped:
            deduped[key] = dict(meta)
        else:
            existing = deduped[key]
            if not existing.get("citation_label") and meta.get("citation_label"):
                existing["citation_label"] = meta["citation_label"]
            if not existing.get("qualifier") and meta.get("qualifier"):
                existing["qualifier"] = meta["qualifier"]
            if not existing.get("note") and meta.get("note"):
                existing["note"] = meta["note"]
            if meta.get("origin") == "inline_citation" and existing.get("origin") != "inline_citation":
                existing["origin"] = "inline_citation"
                existing["relationship"] = meta.get("relationship", existing.get("relationship"))
            if not existing.get("link_set") and meta.get("link_set"):
                existing["link_set"] = meta["link_set"]

    if broken:
        preview = "\n  - ".join(broken[:20])
        suffix = f"\n  ... and {len(broken) - 20} more" if len(broken) > 20 else ""
        raise BuildIndexError(
            f"Broken canonical node reference(s) detected ({len(broken)}):\n  - {preview}{suffix}"
        )

    outgoing_by_node: Dict[str, List[Tuple[str, Dict[str, Any]]]] = {}
    backlinks_by_node: Dict[str, List[Tuple[str, Dict[str, Any]]]] = {}
    for (src, tgt), meta in deduped.items():
        outgoing_by_node.setdefault(src, []).append((tgt, meta))
        backlinks_by_node.setdefault(tgt, []).append((src, meta))

    for src, items in outgoing_by_node.items():
        items.sort(
            key=lambda pair: (
                node_registry[pair[0]].work_priority,
                node_registry[pair[0]].global_order,
                pair[0],
            )
        )
    for tgt, items in backlinks_by_node.items():
        items.sort(
            key=lambda pair: (
                node_registry[pair[0]].work_priority,
                node_registry[pair[0]].global_order,
                pair[0],
            )
        )

    return outgoing_by_node, backlinks_by_node, len(deduped)


def _format_edge_record(
    peer: NodeRecord, meta: Dict[str, Any], prefix: str
) -> Dict[str, Any]:
    """Serialize an outgoing ('target') or reverse-backlink ('source') link entry."""
    entry: Dict[str, Any] = {
        prefix: peer.node_id,
        f"{prefix}_work": peer.work,
        f"{prefix}_work_title": peer.work_title,
        f"{prefix}_text_status": peer.text_status,
        f"{prefix}_chunk_id": peer.chunk_id,
        f"{prefix}_label": peer.label,
    }
    if peer.dual_label:
        entry[f"{prefix}_dual_label"] = peer.dual_label
    entry[f"{prefix}_breadcrumb"] = peer.breadcrumb
    entry["relationship"] = meta.get("relationship") or "citation"
    entry["origin"] = meta.get("origin") or "inline_citation"
    for opt_key in ("citation_label", "qualifier", "note", "link_set"):
        if meta.get(opt_key):
            entry[opt_key] = meta[opt_key]
    if meta.get("exact") is False:
        entry["exact"] = False
    if peer.text_status == "external_copyrighted":
        if peer.external_url:
            entry["external_url"] = peer.external_url
    elif peer.snippet:
        entry["snippet"] = peer.snippet
    return entry


def _build_versification_bundle(
    versification_dir: Path, versification: VersificationCatalog
) -> Dict[str, Any]:
    books_raw = _load_json(versification_dir / "books.json", "versification/books.json")
    map_raw = _load_json(
        versification_dir / "vulgate_modern_map.json", "versification/vulgate_modern_map.json"
    )
    book_index = BookIndex(versification)

    books_enriched: List[Dict[str, Any]] = []
    for item in books_raw.get("books", []):
        copy_item = dict(item)
        copy_item["title_differs"] = item.get("vulgate_title") != item.get("modern_title")
        books_enriched.append(copy_item)

    alias_lookup: Dict[str, str] = {
        k: b.osis for k, b in sorted(book_index._alias_map.items())
    }
    for book in versification.all_books():
        alias_lookup.setdefault(book.code.lower(), book.osis)

    return {
        "schema_version": SCHEMA_VERSION,
        "work": "douay-rheims",
        "work_title": "Douay-Rheims Catholic Bible (1899)",
        "vulgate_scheme": map_raw.get("vulgate_scheme", "vulgate"),
        "modern_scheme": map_raw.get("modern_scheme", "modern"),
        "book_count": len(books_enriched),
        "books": books_enriched,
        "lookup": {
            "vulgate": {k: b.osis for k, b in sorted(book_index._vulgate_map.items())},
            "modern": {k: b.osis for k, b in sorted(book_index._modern_map.items())},
            "alias": alias_lookup,
        },
        "english_modern_boundary_books": sorted(ENGLISH_MODERN_BOUNDARY_BOOKS),
        "psalms": map_raw.get("psalms", {}),
        "book_rules": map_raw.get("book_rules", []),
    }


def _clean_output_dir(output_dir: Path) -> None:
    if not output_dir.exists():
        output_dir.mkdir(parents=True, exist_ok=True)
        return
    for root_file in MANAGED_ROOT_FILES:
        target = output_dir / root_file
        if target.exists():
            target.unlink()
    for subdir in MANAGED_SUBDIRS:
        target_dir = output_dir / subdir
        if target_dir.exists():
            shutil.rmtree(target_dir)


def _export_pagefind_html(
    pagefind_dir: Path,
    chunks_by_work: Dict[str, List[ChunkSpec]],
    node_registry: Dict[str, NodeRecord],
) -> int:
    """Export semantic Pagefind HTML strictly for public_domain works only."""
    if pagefind_dir.exists():
        shutil.rmtree(pagefind_dir)
    pagefind_dir.mkdir(parents=True, exist_ok=True)

    work_links: List[str] = []
    exported_pages = 0

    for work_slug, specs in chunks_by_work.items():
        if not specs or specs[0].text_status != "public_domain":
            continue
        work_title = specs[0].work_title
        chunk_links: List[str] = []
        for spec in specs:
            rel_href = f"{work_slug}/{spec.chunk_id}.html"
            chunk_links.append(
                f'<li><a href="{html.escape(rel_href)}">{html.escape(spec.search_title)}</a></li>'
            )
            articles: List[str] = []
            for node in spec.payload.get("nodes", []):
                nid = str(node["id"])
                rec = node_registry[nid]
                if rec.text_status != "public_domain" or not rec.search_text:
                    continue
                label_esc = html.escape(rec.dual_label or rec.label)
                nid_esc = html.escape(nid)
                text_esc = html.escape(rec.search_text)
                articles.append(
                    f'<article data-node-id="{nid_esc}">'
                    f'<h2 id="{nid_esc}"><a href="/#{nid_esc}">{label_esc}</a></h2>'
                    f"<p>{text_esc}</p>"
                    "</article>"
                )
            title_esc = html.escape(f"{spec.search_title} - {work_title}")
            breadcrumb_esc = html.escape(spec.search_breadcrumb)
            work_esc = html.escape(work_slug)
            chunk_esc = html.escape(spec.chunk_id)
            doc = (
                "<!DOCTYPE html>\n"
                '<html lang="en">\n'
                "<head>\n"
                '<meta charset="utf-8">\n'
                f"<title>{title_esc}</title>\n"
                "</head>\n"
                "<body>\n"
                f'<main data-pagefind-body data-pagefind-filter="work:{work_esc}" '
                f'data-pagefind-meta="work:{work_esc}">\n'
                f'<span data-pagefind-meta="chunk:{chunk_esc}" hidden></span>\n'
                f"<h1>{html.escape(spec.search_title)}</h1>\n"
                f"<p>{breadcrumb_esc}</p>\n"
                + "\n".join(articles)
                + "\n</main>\n"
                "</body>\n"
                "</html>\n"
            )
            out_file = pagefind_dir / work_slug / f"{spec.chunk_id}.html"
            out_file.parent.mkdir(parents=True, exist_ok=True)
            out_file.write_text(doc, encoding="utf-8", newline="\n")
            exported_pages += 1

        work_links.append(
            f"<section><h2>{html.escape(work_title)}</h2><ul>{''.join(chunk_links)}</ul></section>"
        )

    index_html = (
        "<!DOCTYPE html>\n"
        '<html lang="en">\n'
        '<head><meta charset="utf-8"><title>Canon Contextus Search Index</title></head>\n'
        "<body><main><h1>Canon Contextus Public Domain Search Index</h1>"
        + "\n".join(work_links)
        + "</main></body>\n</html>\n"
    )
    (pagefind_dir / "index.html").write_text(index_html, encoding="utf-8", newline="\n")
    return exported_pages


def build_index(
    repo_root: Path,
    output_dir: Optional[Path] = None,
    write_search_records: bool = False,
    pagefind_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Compile static reader chunks, routing maps, TOCs, dual-versification index,
    and bidirectional backlink bundles from `corpus/` into `output_dir`.
    """
    t_start = time.perf_counter()
    resolved_root = repo_root.resolve()
    resolved_output = (output_dir or (resolved_root / "web" / "public" / "data")).resolve()
    corpus_dir = resolved_root / "corpus"
    versification_dir = corpus_dir / "versification"

    catalog_data = _load_json(corpus_dir / "catalog.json", "corpus/catalog.json")
    works = catalog_data.get("works")
    if not isinstance(works, list) or not works:
        raise BuildIndexError("corpus/catalog.json: 'works' must be a non-empty list")

    versification = VersificationCatalog(versification_dir)

    node_registry: Dict[str, NodeRecord] = {}
    raw_outgoing_edges: List[Tuple[str, str, Dict[str, Any]]] = []
    chunks_by_work: Dict[str, List[ChunkSpec]] = {}
    toc_by_work: Dict[str, Dict[str, Any]] = {}
    route_by_work: Dict[str, Dict[str, Any]] = {}
    route_shards_by_work: Dict[str, Dict[str, Dict[str, Any]]] = {}
    work_manifests: Dict[str, Dict[str, Any]] = {}
    seen_works: Set[str] = set()
    global_order = 0

    for entry in works:
        if not isinstance(entry, dict):
            raise BuildIndexError("corpus/catalog.json: each entry in 'works' must be an object")
        work_slug = str(entry.get("work", "")).strip()
        work_title = str(entry.get("work_title", "")).strip()
        text_status = str(entry.get("text_status", "")).strip()
        if not work_slug or not work_title or text_status not in VALID_TEXT_STATUSES:
            raise BuildIndexError(f"corpus/catalog.json: invalid work entry {entry!r}")
        if work_slug in seen_works:
            raise BuildIndexError(f"corpus/catalog.json: duplicate work slug '{work_slug}'")
        seen_works.add(work_slug)

        work_dir = corpus_dir / "works" / work_slug
        manifest = _load_json(work_dir / "manifest.json", f"{work_slug}/manifest.json")
        if manifest.get("work") != work_slug or manifest.get("work_title") != work_title:
            raise BuildIndexError(
                f"{work_slug}/manifest.json: metadata does not match catalog entry"
            )
        if manifest.get("text_status") != text_status:
            raise BuildIndexError(
                f"{work_slug}/manifest.json: text_status does not match catalog entry"
            )
        work_manifests[work_slug] = manifest

        first_rel = manifest.get("files", [None])[0]
        if not isinstance(first_rel, str):
            raise BuildIndexError(f"{work_slug}/manifest.json: missing first data file")
        first_payload = _load_json(work_dir / first_rel, f"{work_slug}/{first_rel}")

        if "chapters" in first_payload:
            chunks, toc_payload, route_payload, shards, global_order = _compile_chapter_work(
                work_slug=work_slug,
                work_title=work_title,
                text_status=text_status,
                manifest=manifest,
                work_dir=work_dir,
                versification=versification,
                node_registry=node_registry,
                raw_outgoing_edges=raw_outgoing_edges,
                global_order_start=global_order,
            )
            route_shards_by_work[work_slug] = shards
        elif "nodes" in first_payload:
            chunks, toc_payload, route_payload, global_order = _compile_node_work(
                work_slug=work_slug,
                work_title=work_title,
                text_status=text_status,
                manifest=manifest,
                work_dir=work_dir,
                node_registry=node_registry,
                raw_outgoing_edges=raw_outgoing_edges,
                global_order_start=global_order,
            )
        else:
            raise BuildIndexError(
                f"{work_slug}/{first_rel}: must contain 'chapters' or 'nodes'"
            )

        _link_prev_next(chunks)
        chunks_by_work[work_slug] = chunks
        toc_by_work[work_slug] = toc_payload
        route_by_work[work_slug] = route_payload

    link_set_count = _load_standalone_links(corpus_dir / "links", raw_outgoing_edges)
    outgoing_by_node, backlinks_by_node, unique_edge_count = _deduplicate_and_validate_edges(
        raw_outgoing_edges, node_registry
    )

    _clean_output_dir(resolved_output)

    # Write compiled chunks and paired per-chunk bidirectional link files
    work_edge_counts: Dict[str, Tuple[int, int]] = {}
    for work_slug, chunks in chunks_by_work.items():
        work_out_total = 0
        work_in_total = 0
        for spec in chunks:
            chunk_outgoing: Dict[str, List[Dict[str, Any]]] = {}
            chunk_backlinks: Dict[str, List[Dict[str, Any]]] = {}
            chunk_out_count = 0
            chunk_in_count = 0

            if spec.chapter_node_id is not None:
                ch_in = backlinks_by_node.get(spec.chapter_node_id, [])
                if ch_in:
                    formatted_ch_in = [
                        _format_edge_record(node_registry[src_id], meta, "source")
                        for src_id, meta in ch_in
                    ]
                    chunk_backlinks[spec.chapter_node_id] = formatted_ch_in
                    chunk_in_count += len(formatted_ch_in)
                spec.payload["chapter_backlink_count"] = len(ch_in)

            for node_obj in spec.payload["nodes"]:
                nid = node_obj["id"]
                out_edges = outgoing_by_node.get(nid, [])
                in_edges = backlinks_by_node.get(nid, [])
                node_obj["outgoing_count"] = len(out_edges)
                node_obj["backlink_count"] = len(in_edges)
                if out_edges:
                    chunk_outgoing[nid] = [
                        _format_edge_record(node_registry[tgt_id], meta, "target")
                        for tgt_id, meta in out_edges
                    ]
                    chunk_out_count += len(out_edges)
                if in_edges:
                    chunk_backlinks[nid] = [
                        _format_edge_record(node_registry[src_id], meta, "source")
                        for src_id, meta in in_edges
                    ]
                    chunk_in_count += len(in_edges)

            spec.payload["outgoing_count"] = chunk_out_count
            spec.payload["backlink_count"] = chunk_in_count
            work_out_total += chunk_out_count
            work_in_total += chunk_in_count

            write_deterministic_json(
                resolved_output / "chunks" / work_slug / f"{spec.chunk_id}.json",
                spec.payload,
            )
            links_payload = {
                "schema_version": SCHEMA_VERSION,
                "work": work_slug,
                "work_title": spec.work_title,
                "text_status": spec.text_status,
                "chunk_id": spec.chunk_id,
                "outgoing_count": chunk_out_count,
                "backlink_count": chunk_in_count,
                "outgoing": chunk_outgoing,
                "backlinks": chunk_backlinks,
            }
            write_deterministic_json(
                resolved_output / "links" / work_slug / f"{spec.chunk_id}.json",
                links_payload,
            )
        work_edge_counts[work_slug] = (work_out_total, work_in_total)

    # Write TOCs
    master_toc_works: List[Dict[str, Any]] = []
    catalog_works: List[Dict[str, Any]] = []
    routes_manifest_works: Dict[str, Any] = {}
    total_chunks = 0

    for entry in works:
        work_slug = entry["work"]
        manifest = work_manifests[work_slug]
        chunks = chunks_by_work[work_slug]
        total_chunks += len(chunks)
        work_nodes_count = sum(1 for rec in node_registry.values() if rec.work == work_slug)
        first_chunk = chunks[0]
        first_node_id = first_chunk.payload["nodes"][0]["id"]
        out_cnt, in_cnt = work_edge_counts[work_slug]

        write_deterministic_json(
            resolved_output / "toc" / f"{work_slug}.json",
            toc_by_work[work_slug],
        )
        write_deterministic_json(
            resolved_output / "routes" / f"{work_slug}.json",
            route_by_work[work_slug],
        )
        if work_slug in route_shards_by_work:
            for osis, shard_payload in route_shards_by_work[work_slug].items():
                write_deterministic_json(
                    resolved_output / "routes" / work_slug / f"{osis}.json",
                    shard_payload,
                )
            routes_manifest_works[work_slug] = {
                "strategy": "book_shard",
                "index_path": f"routes/{work_slug}.json",
                "shard_pattern": f"routes/{work_slug}/{{book}}.json",
            }
        else:
            routes_manifest_works[work_slug] = {
                "strategy": "work_map",
                "index_path": f"routes/{work_slug}.json",
            }

        master_toc_works.append(
            {
                "work": work_slug,
                "work_title": entry["work_title"],
                "text_status": entry["text_status"],
                "toc_path": f"toc/{work_slug}.json",
                "chunk_count": len(chunks),
                "node_count": work_nodes_count,
                "default_chunk_id": first_chunk.chunk_id,
                "default_node_id": first_node_id,
            }
        )

        work_summary: Dict[str, Any] = {
            "work": work_slug,
            "work_title": entry["work_title"],
            "text_status": entry["text_status"],
            "language": manifest.get("language", entry.get("language", "en")),
        }
        for opt_key in (
            "versification_scheme",
            "citation_scheme",
            "edition",
            "imprimatur",
            "notes_source",
            "official_external_url",
            "primary_sources",
        ):
            val = manifest.get(opt_key, entry.get(opt_key))
            if val is not None:
                work_summary[opt_key] = val
        work_summary.update(
            {
                "toc_path": f"toc/{work_slug}.json",
                "routing_path": f"routes/{work_slug}.json",
                "chunk_count": len(chunks),
                "node_count": work_nodes_count,
                "default_chunk_id": first_chunk.chunk_id,
                "default_node_id": first_node_id,
                "outgoing_edge_count": out_cnt,
                "incoming_backlink_count": in_cnt,
            }
        )
        catalog_works.append(work_summary)

    write_deterministic_json(
        resolved_output / "toc.json",
        {"schema_version": SCHEMA_VERSION, "works": master_toc_works},
    )
    write_deterministic_json(
        resolved_output / "routes.json",
        {"schema_version": SCHEMA_VERSION, "works": routes_manifest_works},
    )
    write_deterministic_json(
        resolved_output / "versification.json",
        _build_versification_bundle(versification_dir, versification),
    )

    stats = {
        "work_count": len(catalog_works),
        "chunk_count": total_chunks,
        "node_count": len(node_registry),
        "outgoing_edge_count": unique_edge_count,
        "reverse_backlink_count": unique_edge_count,
        "link_set_count": link_set_count,
    }
    compiled_catalog = {
        "schema_version": SCHEMA_VERSION,
        "project": catalog_data.get("project", "Canon Contextus"),
        "website": catalog_data.get("website", "https://canoncontextus.org"),
        "license": catalog_data.get("license", "The Unlicense (Public Domain)"),
        "stats": stats,
        "works": catalog_works,
    }
    write_deterministic_json(resolved_output / "catalog.json", compiled_catalog)

    search_record_count = 0
    if write_search_records:
        records: List[Dict[str, Any]] = []
        for rec in node_registry.values():
            if rec.text_status != "public_domain" or not rec.search_text:
                continue
            item: Dict[str, Any] = {
                "id": rec.node_id,
                "work": rec.work,
                "work_title": rec.work_title,
                "chunk_id": rec.chunk_id,
                "label": rec.label,
                "breadcrumb": rec.breadcrumb,
                "text": rec.search_text,
            }
            if rec.dual_label:
                item["dual_label"] = rec.dual_label
            records.append(item)
        search_record_count = len(records)
        write_deterministic_json(
            resolved_output / "search_records.json",
            {
                "schema_version": SCHEMA_VERSION,
                "record_count": search_record_count,
                "records": records,
            },
        )

    pagefind_pages = 0
    if pagefind_dir is not None:
        pagefind_pages = _export_pagefind_html(
            pagefind_dir.resolve(), chunks_by_work, node_registry
        )

    elapsed_ms = int(round((time.perf_counter() - t_start) * 1000))
    return {
        **stats,
        "search_record_count": search_record_count,
        "pagefind_pages": pagefind_pages,
        "elapsed_ms": elapsed_ms,
        "output_dir": str(resolved_output),
    }


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    default_root = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(
        description=(
            "Compile static reader chunks, routing maps, dual-versification index, "
            "and bidirectional backlinks for Canon Contextus."
        )
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=default_root,
        help="Path to the CanonContextus repository root",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Destination directory for compiled JSON bundles (default: <repo-root>/web/public/data)",
    )
    parser.add_argument(
        "--search-records",
        action="store_true",
        help="Emit search_records.json inside output-dir for public_domain works only",
    )
    parser.add_argument(
        "--pagefind-dir",
        type=Path,
        default=None,
        help="Optional output directory for Pagefind-ready HTML pages (public_domain works only)",
    )
    return parser.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")

    args = parse_args(argv)
    try:
        stats = build_index(
            repo_root=args.repo_root,
            output_dir=args.output_dir,
            write_search_records=args.search_records,
            pagefind_dir=args.pagefind_dir,
        )
    except BuildIndexError as exc:
        print(f"INDEX BUILD FAILED: {exc}", file=sys.stderr)
        return 1

    print(
        "Compiled static index: "
        f"{stats['work_count']} work(s), "
        f"{stats['chunk_count']} chunk(s), "
        f"{stats['node_count']} node(s), "
        f"{stats['outgoing_edge_count']} outgoing edge(s), "
        f"{stats['reverse_backlink_count']} reverse backlink(s) "
        f"in {stats['elapsed_ms']} ms -> {stats['output_dir']}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
