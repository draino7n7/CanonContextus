#!/usr/bin/env python3
"""
Automated Corpus, Provenance & Copyright Verifier for Canon Contextus.

Validates:
  1. corpus/catalog.json structure, schema_version, and unique human-readable work slugs
  2. Each registered work's manifest.json and referenced JSON content files
  3. Copyright guardrail: works marked "external_copyrighted" must NEVER contain prose "text" fields
  4. Provenance guardrail: documents/references.md exists, uses only secure https:// links,
     has no unencoded parentheses inside Markdown URL targets, and records every registered work
"""

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Set

SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
MIN_WORK_SLUG_LEN = 5
VALID_TEXT_STATUSES = {"public_domain", "external_copyrighted"}
HTTP_LINK_RE = re.compile(r"http://[^\s)\]>\"']+", re.IGNORECASE)
MD_LINK_UNENCODED_PAREN_RE = re.compile(r"\[[^\]]+\]\((https?://[^)\s]*\([^)]*)\)")


def validate_references_doc(references_path: Path, registered_slugs: Set[str], errors: List[str]) -> None:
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


def _check_external_copyright_nodes(nodes: List[Dict[str, Any]], file_label: str, errors: List[str]) -> None:
    """Verify that external_copyrighted nodes never bundle prose text or footnotes."""
    forbidden_fields = ("text", "body", "footnotes", "question")
    for idx, node in enumerate(nodes):
        node_id = node.get("id", f"index-{idx}")
        for field in forbidden_fields:
            if field in node and node[field]:
                errors.append(
                    f"Copyright guardrail violation in {file_label} ({node_id}): "
                    f"external_copyrighted node must not contain '{field}'"
                )
        ext_url = node.get("external_url", "")
        if not isinstance(ext_url, str) or not ext_url.startswith("https://"):
            errors.append(
                f"{file_label} ({node_id}): external_copyrighted node requires an https:// 'external_url'"
            )


def validate_work(corpus_dir: Path, entry: Dict[str, Any], errors: List[str]) -> None:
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
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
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

        try:
            payload = json.loads(data_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errors.append(f"Invalid JSON in {data_path}: {exc}")
            continue

        file_label = f"{slug}/{rel_name}"
        if payload.get("work") != slug:
            errors.append(f"{file_label}: 'work' must equal '{slug}'")
        if payload.get("work_title") != work_title:
            errors.append(f"{file_label}: 'work_title' must equal {work_title!r}")

        if text_status == "external_copyrighted":
            if payload.get("text_status") != "external_copyrighted":
                errors.append(f"{file_label}: must declare 'text_status': 'external_copyrighted'")
            if "chapters" in payload:
                errors.append(f"{file_label}: external_copyrighted work cannot contain full-text 'chapters'")
            nodes = payload.get("nodes", [])
            if not isinstance(nodes, list):
                errors.append(f"{file_label}: 'nodes' must be a list")
            else:
                _check_external_copyright_nodes(nodes, file_label, errors)


def verify_corpus(repo_root: Path) -> List[str]:
    """Run all corpus and provenance verification checks and return a list of errors."""
    errors: List[str] = []
    corpus_dir = repo_root / "corpus"
    catalog_path = corpus_dir / "catalog.json"
    references_path = repo_root / "documents" / "references.md"

    if not catalog_path.exists():
        errors.append(f"Missing master catalog: {catalog_path}")
        return errors

    try:
        catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        errors.append(f"Invalid JSON in {catalog_path}: {exc}")
        return errors

    if catalog.get("schema_version") != "1.0.0":
        errors.append(f"catalog.json: expected schema_version '1.0.0', found {catalog.get('schema_version')!r}")

    works = catalog.get("works")
    if not isinstance(works, list):
        errors.append("catalog.json: 'works' must be a list")
        return errors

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
        validate_work(corpus_dir, entry, errors)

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

    errors = verify_corpus(args.repo_root)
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
