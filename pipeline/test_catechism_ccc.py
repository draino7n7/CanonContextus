"""Unit and corpus integrity tests for the 1992 CCC factual structure and citation index."""

from __future__ import annotations

import json
import re
import tempfile
import unittest
from pathlib import Path
from typing import Any, Dict, List, Set

from citations import CitationParser
from ingest_catechism_ccc import (
    DIVISION_FILES,
    TOTAL_PARAGRAPHS,
    WORK_SLUG,
    WORK_TITLE,
    RawParagraphRecord,
    assign_structural_fields,
    build_catechism_ccc_corpus,
    extract_paragraph_citations,
    format_ccc_heading,
    load_douay_rheims_node_ids,
    parse_cross_reference_page,
    repair_ccc_citation_text,
    write_deterministic_json,
)
from versification import VersificationCatalog

REPO_ROOT = Path(__file__).resolve().parent.parent
HTML_TAG_RE = re.compile(r"<[A-Za-z/][^>]*>")
FORBIDDEN_PROSE_FIELDS = (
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
VATICAN_URL_RE = re.compile(r"^https://www\.vatican\.va/archive/ENG0015/__P[0-9A-Z]+\.HTM$")


class TestCatechismCCCPipeline(unittest.TestCase):
    """Fast offline unit tests for CCC heading formatting, OCR repairs, cross-refs, and copyright guards."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.catalog = VersificationCatalog(REPO_ROOT / "corpus" / "versification")
        cls.parser = CitationParser(catalog=cls.catalog)
        cls.dr_ids = load_douay_rheims_node_ids(REPO_ROOT)

    def test_format_ccc_heading_and_structural_fields(self) -> None:
        self.assertEqual(format_ccc_heading("PROLOGUE"), "Prologue")
        self.assertEqual(
            format_ccc_heading("PART TWO: THE CELEBRATION OF THE CHRISTIAN MYSTERY"),
            "Part II: The Celebration of the Christian Mystery",
        )
        self.assertEqual(
            format_ccc_heading("SECTION TWO THE SEVEN SACRAMENTS OF THE CHURCH"),
            "Section Two: The Seven Sacraments of the Church",
        )
        self.assertEqual(
            format_ccc_heading('Article 7 "FROM THENCE HE WILL COME AGAlN TO JUDGE THE LIVING AND THE DEAD"'),
            'Article 7: "From Thence He Will Come Again to Judge the Living and the Dead"',
        )
        self.assertEqual(
            format_ccc_heading("SECTION TWO I. THE CREEDS"),
            "Section Two: The Creeds",
        )

        part_num, meta = assign_structural_fields(
            (
                "Part II: The Celebration of the Christian Mystery",
                "Section Two: The Seven Sacraments of the Church",
                "Chapter One: The Sacraments of Christian Initiation",
                "Article 3: The Sacrament of the Eucharist",
                "VI. The Paschal Banquet",
            )
        )
        self.assertEqual(part_num, 2)
        self.assertEqual(meta["section_title"], "Section Two: The Seven Sacraments of the Church")
        self.assertEqual(meta["chapter_title"], "Chapter One: The Sacraments of Christian Initiation")
        self.assertEqual(meta["article_title"], "Article 3: The Sacrament of the Eucharist")
        self.assertEqual(meta["subsection_title"], "VI. The Paschal Banquet")
        self.assertIn("Article 3: The Sacrament of the Eucharist > VI. The Paschal Banquet", meta["breadcrumb"])

    def test_repair_ccc_citation_text_and_parse_cross_references(self) -> None:
        self.assertEqual(repair_ccc_citation_text("Jn 17 3"), "Jn 17:3")
        self.assertEqual(repair_ccc_citation_text("Cf. Cal 3:1; l Cor 7:34-35."), "Cf. Gal 3:1; 1 Cor 7:34-35.")
        self.assertEqual(repair_ccc_citation_text("In 6:68; Dt (LXX) 32:8"), "Jn 6:68; Dt 32:8")
        self.assertEqual(repair_ccc_citation_text("Gen 1:l - 2:4."), "Gen 1:1 - 2:4.")

        cr_html = (
            "<h1>Cross-references</h1>"
            '<A HREF="../p3s2c1a1.htm#2119">2119</A>, '
            '<A HREF="../p122a3p3.htm#519">519-2849</A>, '
            '<A HREF="../p122a3p3.htm#426">426-429</A>'
            "<form>"
        )
        parsed = parse_cross_reference_page(cr_html)
        self.assertEqual(parsed, [(2119, None), (519, None), (2849, None), (426, 429)])

    def test_extract_paragraph_citations_resolves_scripture_and_internal_xrefs(self) -> None:
        rec = RawParagraphRecord(
            paragraph=1384,
            page_file="__P42.HTM",
            headings=("Part II: The Celebration of the Christian Mystery",),
            parentheticals=("cf. Rom 11:17-18, 24",),
            footnotes=("Jn 6:53.",),
        )
        cits, sc_cnt, cc_cnt = extract_paragraph_citations(
            self.parser,
            rec,
            internal_xrefs=[(2835, None)],
            valid_dr_nodes=self.dr_ids,
        )
        self.assertEqual(sc_cnt, 3)
        self.assertEqual(cc_cnt, 1)
        targets = [c["target"] for c in cits]
        self.assertEqual(
            targets,
            [
                "douay-rheims:Rom.11.17",
                "douay-rheims:Rom.11.24",
                "douay-rheims:John.6.54",
                "catechism-ccc:2835",
            ],
        )

        with self.assertRaises(ValueError):
            extract_paragraph_citations(
                self.parser,
                rec,
                internal_xrefs=[],
                valid_dr_nodes={"douay-rheims:Gen.1.1"},
            )

    def test_write_deterministic_json_and_skip_download_guard(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out_path = root / "sample.json"
            payload = {"work": WORK_SLUG, "work_title": WORK_TITLE, "nodes": []}
            write_deterministic_json(out_path, payload)
            raw = out_path.read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"))
            self.assertNotIn(b"\r", raw)
            self.assertEqual(
                out_path.read_text(encoding="utf-8"),
                json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
            )

            with self.assertRaises(FileNotFoundError):
                build_catechism_ccc_corpus(
                    repo_root=root,
                    source_dir=root / "missing_cache",
                    catalog=self.catalog,
                    skip_download=True,
                )


class TestCatechismCCCCorpus(unittest.TestCase):
    """End-to-end corpus integrity verification for generated `catechism-ccc` JSON files."""

    work_dir: Path
    catalog: Dict[str, Any]
    manifest: Dict[str, Any]
    divisions: List[Dict[str, Any]]
    nodes_by_id: Dict[str, Dict[str, Any]]
    nodes_by_para: Dict[int, Dict[str, Any]]
    dr_ids: Set[str]

    @classmethod
    def setUpClass(cls) -> None:
        cls.work_dir = REPO_ROOT / "corpus" / "works" / WORK_SLUG
        cls.catalog = json.loads((REPO_ROOT / "corpus" / "catalog.json").read_text(encoding="utf-8"))
        cls.manifest = json.loads((cls.work_dir / "manifest.json").read_text(encoding="utf-8"))
        cls.divisions = [
            json.loads((cls.work_dir / fname).read_text(encoding="utf-8"))
            for fname in cls.manifest["files"]
        ]
        cls.nodes_by_id = {}
        cls.nodes_by_para = {}
        for div in cls.divisions:
            for node in div["nodes"]:
                cls.nodes_by_id[node["id"]] = node
                cls.nodes_by_para[node["paragraph"]] = node
        dr_loaded = load_douay_rheims_node_ids(REPO_ROOT)
        assert dr_loaded is not None
        cls.dr_ids = dr_loaded

    def test_catalog_and_manifest_metadata(self) -> None:
        entries = {w["work"]: w for w in self.catalog["works"]}
        self.assertIn(WORK_SLUG, entries)
        cat_entry = entries[WORK_SLUG]
        self.assertEqual(cat_entry["work_title"], WORK_TITLE)
        self.assertEqual(cat_entry["text_status"], "external_copyrighted")
        self.assertEqual(cat_entry["paragraph_count"], TOTAL_PARAGRAPHS)
        self.assertEqual(cat_entry["node_count"], TOTAL_PARAGRAPHS)

        self.assertEqual(self.manifest["work"], WORK_SLUG)
        self.assertEqual(self.manifest["work_title"], WORK_TITLE)
        self.assertEqual(self.manifest["text_status"], "external_copyrighted")
        self.assertEqual(self.manifest["citation_scheme"], "modern")
        self.assertEqual(self.manifest["division_count"], 5)
        self.assertEqual(self.manifest["paragraph_count"], TOTAL_PARAGRAPHS)
        self.assertEqual(self.manifest["node_count"], TOTAL_PARAGRAPHS)
        self.assertEqual(
            self.manifest["files"],
            ["prologue.json", "part-1.json", "part-2.json", "part-3.json", "part-4.json"],
        )
        self.assertEqual(
            self.manifest["official_external_url"],
            "https://www.vatican.va/archive/ENG0015/_INDEX.HTM",
        )

    def test_complete_1_to_2865_coverage_zero_prose_and_formatting(self) -> None:
        manifest_path = self.work_dir / "manifest.json"
        self.assertFalse(manifest_path.read_bytes().startswith(b"\xef\xbb\xbf"))
        self.assertEqual(
            manifest_path.read_text(encoding="utf-8"),
            json.dumps(self.manifest, indent=2, ensure_ascii=False) + "\n",
        )

        expected_ranges = {
            0: [1, 25],
            1: [26, 1065],
            2: [1066, 1690],
            3: [1691, 2557],
            4: [2558, 2865],
        }
        seen_ids: Set[str] = set()
        seen_paras: List[int] = []

        for part_idx, fname in enumerate(self.manifest["files"]):
            fpath = self.work_dir / fname
            raw_bytes = fpath.read_bytes()
            self.assertFalse(raw_bytes.startswith(b"\xef\xbb\xbf"), f"BOM found in {fname}")
            raw_text = fpath.read_text(encoding="utf-8")
            self.assertTrue(raw_text.endswith("\n"), f"Missing trailing newline in {fname}")

            div = self.divisions[part_idx]
            self.assertEqual(raw_text, json.dumps(div, indent=2, ensure_ascii=False) + "\n")
            self.assertEqual(div["work"], WORK_SLUG)
            self.assertEqual(div["work_title"], WORK_TITLE)
            self.assertEqual(div["text_status"], "external_copyrighted")
            self.assertEqual(div["part"], part_idx)
            self.assertEqual(div["part_title"], DIVISION_FILES[part_idx][1])
            self.assertEqual(div["paragraph_range"], expected_ranges[part_idx])
            self.assertEqual(div["node_count"], len(div["nodes"]))
            for field in FORBIDDEN_PROSE_FIELDS:
                self.assertNotIn(field, div, f"Top-level prose field {field!r} in {fname}")

            for node in div["nodes"]:
                nid = node["id"]
                p_num = node["paragraph"]
                self.assertNotIn(nid, seen_ids)
                seen_ids.add(nid)
                seen_paras.append(p_num)
                self.assertEqual(nid, f"{WORK_SLUG}:{p_num}")
                self.assertEqual(node["label"], f"CCC {p_num}")
                self.assertEqual(node["part"], part_idx)
                self.assertTrue(node["breadcrumb"].startswith(div["part_title"]))
                self.assertNotIn("\u2014", node["breadcrumb"])
                self.assertNotIn("\u2013", node["breadcrumb"])
                self.assertRegex(node["external_url"], VATICAN_URL_RE)

                for field in FORBIDDEN_PROSE_FIELDS:
                    self.assertNotIn(field, node, f"Forbidden field {field!r} on {nid}")

                if "citations" in node:
                    self.assertTrue(node["citations"], f"Empty citations array on {nid}")
                    for cit in node["citations"]:
                        if "raw" in cit:
                            self.assertLessEqual(len(cit["raw"]), 32, f"Unexpected long raw token on {nid}: {cit['raw']!r}")
                            self.assertIsNone(HTML_TAG_RE.search(cit["raw"]))

        self.assertEqual(seen_paras, list(range(1, TOTAL_PARAGRAPHS + 1)))
        self.assertEqual(len(self.nodes_by_id), TOTAL_PARAGRAPHS)

    def test_all_scripture_and_internal_citations_resolve_and_spot_checks(self) -> None:
        scripture_count = 0
        internal_count = 0

        for node in self.nodes_by_id.values():
            for cit in node.get("citations", []):
                tgt = cit["target"]
                tgts = cit.get("targets", [])
                self.assertTrue(tgts, f"Missing targets list on {node['id']}")
                if tgt.startswith("douay-rheims:"):
                    scripture_count += 1
                    self.assertIn(tgt, self.dr_ids, f"Missing DR target {tgt} on {node['id']}")
                    for sub_t in tgts:
                        self.assertIn(sub_t, self.dr_ids, f"Missing DR target {sub_t} on {node['id']}")
                elif tgt.startswith("catechism-ccc:"):
                    internal_count += 1
                    self.assertIn(tgt, self.nodes_by_id, f"Missing CCC target {tgt} on {node['id']}")
                    for sub_t in tgts:
                        self.assertIn(sub_t, self.nodes_by_id, f"Missing CCC target {sub_t} on {node['id']}")
                else:
                    self.fail(f"Unexpected citation target namespace on {node['id']}: {tgt!r}")

        self.assertGreaterEqual(scripture_count, 4000)
        self.assertGreaterEqual(internal_count, 3000)
        self.assertEqual(scripture_count, self.manifest["scripture_citation_count"])
        self.assertEqual(internal_count, self.manifest["internal_cross_reference_count"])

        # Prologue epigraph + first paragraph
        p1 = self.nodes_by_para[1]
        p1_targets = {c["target"] for c in p1["citations"]}
        self.assertIn("douay-rheims:John.17.3", p1_targets)
        self.assertIn("douay-rheims:1Tim.2.3", p1_targets)
        self.assertIn("douay-rheims:Acts.4.12", p1_targets)

        # Eucharist anchor: CCC 1384 (Jn 6:53 -> Douay-Rheims John 6:54, plus CCC 2835)
        p1384 = self.nodes_by_para[1384]
        self.assertEqual(p1384["external_url"], "https://www.vatican.va/archive/ENG0015/__P42.HTM")
        p1384_targets = {c["target"] for c in p1384["citations"]}
        self.assertIn("douay-rheims:John.6.54", p1384_targets)
        self.assertIn("catechism-ccc:2835", p1384_targets)

        # Centurion prayer anchor: CCC 1386 -> Matt 8:8
        p1386_targets = {c["target"] for c in self.nodes_by_para[1386]["citations"]}
        self.assertIn("douay-rheims:Matt.8.8", p1386_targets)

        # Versification boundary checks: Exod 40:36-38 (CCC 697) and Zech 2:14 (CCC 722)
        p697_targets = {t for c in self.nodes_by_para[697]["citations"] for t in c["targets"]}
        self.assertIn("douay-rheims:Exod.40.34", p697_targets)
        self.assertIn("douay-rheims:Exod.40.36", p697_targets)
        p722_targets = {c["target"] for c in self.nodes_by_para[722]["citations"]}
        self.assertIn("douay-rheims:Zech.2.10", p722_targets)

        # Edge recovery checks: shared <p> paragraphs (2077, 2436) and missing-meta page (2337)
        self.assertEqual(self.nodes_by_para[2077]["part"], 3)
        self.assertIn("Article 6: The Sixth Commandment", self.nodes_by_para[2337]["breadcrumb"])
        self.assertEqual(self.nodes_by_para[2436]["part"], 3)
        self.assertEqual(self.nodes_by_para[2865]["external_url"], "https://www.vatican.va/archive/ENG0015/__PAE.HTM")


if __name__ == "__main__":
    unittest.main()
