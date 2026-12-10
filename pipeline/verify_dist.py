#!/usr/bin/env python3
"""
Production Dist Artifact & Copyright Hygiene Verifier for Canon Contextus.

Validates the compiled static bundle (`web/dist` and optional `web/.pagefind-src`):
  1. Custom domain & static hosting files (`CNAME`, `.nojekyll`, `favicon.svg`, `index.html`)
  2. Compiled corpus index files (`data/catalog.json`, `toc.json`, `routes.json`, `versification.json`)
  3. Compiled Pagefind static search shards (`pagefind/pagefind.js`, `pagefind/pagefind-entry.json`)
  4. Zero `.pagefind-src` leakage inside `web/dist`
  5. Strict REQ-ARCH-03 zero-prose copyright separation across `external_copyrighted` chunks,
     compiled link bundles, optional `search_records.json`, and `web/.pagefind-src`
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any, Dict, List, Optional, Sequence, Set

_PIPELINE_DIR = Path(__file__).resolve().parent
if str(_PIPELINE_DIR) not in sys.path:
    sys.path.insert(0, str(_PIPELINE_DIR))

from build_index import FORBIDDEN_EXTERNAL_PROSE_FIELDS  # noqa: E402

UTF8_BOM = b"\xef\xbb\xbf"


def _load_json_dict(path: Path, label: str, errors: List[str]) -> Optional[Dict[str, Any]]:
    if not path.is_file():
        errors.append(f"Missing required JSON artifact: {label} ({path})")
        return None
    raw_bytes = path.read_bytes()
    if raw_bytes.startswith(UTF8_BOM):
        errors.append(f"{label}: must be UTF-8 without BOM")
        return None
    try:
        parsed = json.loads(raw_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        errors.append(f"Invalid JSON in {label}: {exc}")
        return None
    if not isinstance(parsed, dict):
        errors.append(f"{label}: top-level JSON value must be an object")
        return None
    return parsed


def _check_static_root_assets(
    dist_dir: Path, expected_domain: str, errors: List[str]
) -> None:
    cname_path = dist_dir / "CNAME"
    if not cname_path.is_file():
        errors.append(f"Missing custom domain file: {cname_path}")
    else:
        cname_bytes = cname_path.read_bytes()
        if cname_bytes.startswith(UTF8_BOM):
            errors.append("dist/CNAME must be encoded as UTF-8 without BOM")
        cname_value = cname_bytes.decode("utf-8", errors="replace").strip()
        if cname_value != expected_domain:
            errors.append(
                f"dist/CNAME expected {expected_domain!r}, found {cname_value!r}"
            )

    nojekyll_path = dist_dir / ".nojekyll"
    if not nojekyll_path.is_file():
        errors.append(f"Missing GitHub Pages marker file: {nojekyll_path}")

    favicon_path = dist_dir / "favicon.svg"
    if not favicon_path.is_file() or favicon_path.stat().st_size == 0:
        errors.append(f"Missing or empty favicon asset: {favicon_path}")

    index_path = dist_dir / "index.html"
    if not index_path.is_file():
        errors.append(f"Missing built entry HTML: {index_path}")
    else:
        html_text = index_path.read_text(encoding="utf-8")
        canonical_url = f"https://{expected_domain}/"
        if "<title>" not in html_text:
            errors.append("dist/index.html is missing a <title> element")
        if f'rel="canonical" href="{canonical_url}"' not in html_text:
            errors.append(
                f"dist/index.html is missing canonical link for {canonical_url}"
            )
        if f'property="og:url" content="{canonical_url}"' not in html_text:
            errors.append(
                f"dist/index.html is missing Open Graph og:url for {canonical_url}"
            )
        if "\u2014" in html_text or "\u2013" in html_text:
            errors.append("dist/index.html must not contain em-dashes or en-dashes")


def _check_no_pagefind_src_leakage(dist_dir: Path, errors: List[str]) -> None:
    for entry in dist_dir.rglob("*"):
        rel_parts = entry.relative_to(dist_dir).parts
        if ".pagefind-src" in rel_parts:
            errors.append(
                f"Source Pagefind staging directory leaked into dist: {entry.relative_to(dist_dir)}"
            )


def _check_external_copyright_hygiene(
    data_dir: Path, external_works: Set[str], errors: List[str]
) -> None:
    for work_slug in sorted(external_works):
        chunks_dir = data_dir / "chunks" / work_slug
        if not chunks_dir.is_dir():
            errors.append(
                f"Missing compiled chunks directory for external work '{work_slug}': {chunks_dir}"
            )
            continue
        chunk_files = sorted(chunks_dir.glob("*.json"))
        if not chunk_files:
            errors.append(f"No compiled chunk JSON files found in {chunks_dir}")
            continue
        for chunk_path in chunk_files:
            payload = _load_json_dict(
                chunk_path, f"data/chunks/{work_slug}/{chunk_path.name}", errors
            )
            if payload is None:
                continue
            if payload.get("text_status") != "external_copyrighted":
                errors.append(
                    f"data/chunks/{work_slug}/{chunk_path.name}: expected text_status 'external_copyrighted'"
                )
            for forbidden in FORBIDDEN_EXTERNAL_PROSE_FIELDS:
                if forbidden in payload:
                    errors.append(
                        f"REQ-ARCH-03 violation in data/chunks/{work_slug}/{chunk_path.name}: "
                        f"top-level forbidden key '{forbidden}'"
                    )
            nodes = payload.get("nodes", [])
            if not isinstance(nodes, list) or not nodes:
                errors.append(
                    f"data/chunks/{work_slug}/{chunk_path.name}: missing non-empty 'nodes'"
                )
                continue
            for node in nodes:
                if not isinstance(node, dict):
                    errors.append(
                        f"data/chunks/{work_slug}/{chunk_path.name}: node must be an object"
                    )
                    continue
                node_id = node.get("id", "<unknown>")
                ext_url = node.get("external_url")
                if not isinstance(ext_url, str) or not ext_url.startswith("https://"):
                    errors.append(
                        f"data/chunks/{work_slug}/{chunk_path.name} ({node_id}): missing https:// external_url"
                    )
                for forbidden in FORBIDDEN_EXTERNAL_PROSE_FIELDS:
                    if forbidden in node:
                        errors.append(
                            f"REQ-ARCH-03 violation in data/chunks/{work_slug}/{chunk_path.name} ({node_id}): "
                            f"forbidden key '{forbidden}'"
                        )

    links_dir = data_dir / "links"
    if not links_dir.is_dir():
        errors.append(f"Missing compiled links directory: {links_dir}")
    else:
        for link_path in sorted(links_dir.rglob("*.json")):
            rel_label = f"data/{link_path.relative_to(data_dir).as_posix()}"
            link_payload = _load_json_dict(link_path, rel_label, errors)
            if link_payload is None:
                continue
            for direction, status_key in (
                ("backlinks", "source_text_status"),
                ("outgoing", "target_text_status"),
            ):
                grouped = link_payload.get(direction, {})
                if not isinstance(grouped, dict):
                    continue
                for edge_list in grouped.values():
                    if not isinstance(edge_list, list):
                        continue
                    for edge in edge_list:
                        if not isinstance(edge, dict):
                            continue
                        if edge.get(status_key) == "external_copyrighted":
                            ext_url = edge.get("external_url")
                            if not isinstance(ext_url, str) or not ext_url.startswith("https://"):
                                errors.append(
                                    f"REQ-ARCH-03 violation in {rel_label}: external edge missing https:// external_url"
                                )
                            for forbidden in FORBIDDEN_EXTERNAL_PROSE_FIELDS:
                                if forbidden in edge:
                                    errors.append(
                                        f"REQ-ARCH-03 violation in {rel_label}: external edge contains forbidden key '{forbidden}'"
                                    )

    search_records_path = data_dir / "search_records.json"
    if search_records_path.is_file():
        sr_payload = _load_json_dict(search_records_path, "data/search_records.json", errors)
        if sr_payload is not None:
            for record in sr_payload.get("records", []):
                if isinstance(record, dict) and record.get("work") in external_works:
                    errors.append(
                        f"REQ-ARCH-03 violation in data/search_records.json: external work '{record.get('work')}' must not be indexed"
                    )


def _check_pagefind_source_dir(
    pagefind_dir: Path, external_works: Set[str], errors: List[str]
) -> None:
    if not pagefind_dir.is_dir():
        errors.append(f"Missing Pagefind staging directory: {pagefind_dir}")
        return
    index_html = pagefind_dir / "index.html"
    if not index_html.is_file():
        errors.append(f"Missing Pagefind staging index.html: {index_html}")
    else:
        index_text = index_html.read_text(encoding="utf-8")
        for work_slug in sorted(external_works):
            if work_slug in index_text:
                errors.append(
                    f"REQ-ARCH-03 violation in {index_html}: external work '{work_slug}' referenced in Pagefind source"
                )

    html_pages = 0
    for path in pagefind_dir.rglob("*"):
        rel = path.relative_to(pagefind_dir)
        for part in rel.parts:
            if part in external_works:
                errors.append(
                    f"REQ-ARCH-03 violation in {pagefind_dir}: external work artifact '{rel.as_posix()}' must not exist"
                )
        if path.is_file() and path.suffix.lower() == ".html" and path != index_html:
            html_pages += 1

    if html_pages == 0:
        errors.append(
            f"Pagefind staging directory {pagefind_dir} contains zero public-domain HTML pages"
        )


def verify_dist(
    dist_dir: Path,
    pagefind_dir: Optional[Path] = None,
    expected_domain: str = "canoncontextus.org",
) -> List[str]:
    """Validate compiled web/dist artifacts, Pagefind outputs, and REQ-ARCH-03 hygiene."""
    errors: List[str] = []
    resolved_dist = dist_dir.resolve()
    if not resolved_dist.is_dir():
        return [f"Built dist directory does not exist: {resolved_dist}"]

    _check_static_root_assets(resolved_dist, expected_domain, errors)
    _check_no_pagefind_src_leakage(resolved_dist, errors)

    data_dir = resolved_dist / "data"
    catalog = _load_json_dict(data_dir / "catalog.json", "data/catalog.json", errors)
    _load_json_dict(data_dir / "toc.json", "data/toc.json", errors)
    _load_json_dict(data_dir / "routes.json", "data/routes.json", errors)
    _load_json_dict(data_dir / "versification.json", "data/versification.json", errors)

    external_works: Set[str] = {"catechism-ccc"}
    if catalog is not None:
        expected_site = f"https://{expected_domain}"
        if catalog.get("website") != expected_site:
            errors.append(
                f"data/catalog.json expected website {expected_site!r}, found {catalog.get('website')!r}"
            )
        works = catalog.get("works")
        if not isinstance(works, list) or not works:
            errors.append("data/catalog.json: 'works' must be a non-empty list")
        else:
            for entry in works:
                if not isinstance(entry, dict):
                    errors.append("data/catalog.json: work entry must be an object")
                    continue
                slug = entry.get("work")
                status = entry.get("text_status")
                if status == "external_copyrighted" and isinstance(slug, str) and slug:
                    external_works.add(slug)
                for path_key in ("toc_path", "routing_path"):
                    rel_path = entry.get(path_key)
                    if not isinstance(rel_path, str) or not (data_dir / rel_path).is_file():
                        errors.append(
                            f"data/catalog.json ({slug}): missing compiled {path_key} file {rel_path!r}"
                        )

    _check_external_copyright_hygiene(data_dir, external_works, errors)

    pagefind_out = resolved_dist / "pagefind"
    for required_name in ("pagefind.js", "pagefind-entry.json"):
        req_file = pagefind_out / required_name
        if not req_file.is_file() or req_file.stat().st_size == 0:
            errors.append(f"Missing or empty Pagefind bundle artifact: {req_file}")

    if pagefind_dir is not None:
        _check_pagefind_source_dir(pagefind_dir.resolve(), external_works, errors)

    return errors


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    default_root = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(
        description="Verify compiled web/dist deployment bundle and REQ-ARCH-03 hygiene."
    )
    parser.add_argument(
        "--dist-dir",
        type=Path,
        default=default_root / "web" / "dist",
        help="Path to built Vite distribution directory (default: <repo-root>/web/dist)",
    )
    parser.add_argument(
        "--pagefind-dir",
        type=Path,
        default=None,
        help="Optional path to Pagefind staging HTML directory (e.g. web/.pagefind-src)",
    )
    parser.add_argument(
        "--expected-domain",
        default="canoncontextus.org",
        help="Expected custom domain in dist/CNAME and canonical HTML metadata",
    )
    return parser.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")

    args = parse_args(argv)
    errors = verify_dist(
        dist_dir=args.dist_dir,
        pagefind_dir=args.pagefind_dir,
        expected_domain=args.expected_domain,
    )
    if errors:
        print(f"DIST VERIFICATION FAILED ({len(errors)} error(s)):", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    print(
        f"ALL DIST & COPYRIGHT HYGIENE CHECKS PASSED ({args.dist_dir.resolve()})."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
