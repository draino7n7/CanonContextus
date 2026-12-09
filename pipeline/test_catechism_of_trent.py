"""Unit and corpus integrity tests for the 1923 Catechism of the Council of Trent."""

from __future__ import annotations

import json
import re
import tempfile
import unittest
from pathlib import Path
from typing import Any, Dict, List, Set

from citations import CitationContext, CitationParser
from versification import VersificationCatalog
from ingest_catechism_of_trent import (
    CHAPTER_SPECS,
    DIVISION_FILES,
    WORK_SLUG,
    WORK_TITLE,
    extract_node_citations,
    format_heading_title,
    join_wrapped_lines,
    load_douay_rheims_node_ids,
    repair_footnote_line,
    resolve_or_download_source,
    verify_pre1931_source_header,
    write_deterministic_json,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
HTML_TAG_RE = re.compile(r"<[A-Za-z/][^>]*>")
USFM_MARKER_RE = re.compile(r"\\[A-Za-z0-9+*_-]+")
DIGIT_GLITCH_RE = re.compile(r"[a-z]{3,}\d{1,2}[.,;:]")


def _make_hocr_page(text: str) -> str:
    """Build a minimal hOCR page wrapper around whitespace-separated tokens for unit tests."""
    spans = []
    for word in text.split():
        cinfs = "".join(
            f'<span class="ocrx_cinfo" title="x_bboxes 0 0 10 20; x_conf 95">{ch}</span>'
            for ch in word
        )
        spans.append(f'<span class="ocrx_word" title="bbox 0 0 10 20">{cinfs}</span>')
    return '<div class="ocr_page" title="bbox 0 0 1680 2600">' + " ".join(spans) + "</div>"


class TestCatechismOfTrentPipeline(unittest.TestCase):
    """Fast offline unit tests for provenance, formatting, OCR repair, and citation extraction."""

    def test_verify_pre1931_source_header_accepts_1923_edition_and_rejects_post1930(self) -> None:
        valid_text = (
            "CATECHISM OF THE COUNCIL OF TRENT FOR PARISH PRIESTS "
            "Translated by John A. McHugh, O.P., and Charles J. Callan, O.P. "
            "Imprimatur: Patrick Cardinal Hayes, Archbishop of New York, Jan. 3, 1923 "
            "Copyright, 1923, by Joseph F. Wagner, Inc., New York."
        )
        verify_pre1931_source_header([_make_hocr_page(valid_text)])

        for label, payload in (
            ("Copyright, 1934", _make_hocr_page(f"{valid_text} Copyright, 1934, Second Revised Edition")),
            ("Sixth Printing", _make_hocr_page(f"{valid_text} Sixth Printing")),
            ("<THML>", f"<THML><head></head></THML>{_make_hocr_page(valid_text)}"),
            ("SACREDBIBLE.ORG", _make_hocr_page(f"{valid_text} Digitized by SACREDBIBLE.ORG")),
        ):
            with self.subTest(marker=label):
                with self.assertRaises(ValueError):
                    verify_pre1931_source_header([payload])

        with self.assertRaises(ValueError):
            verify_pre1931_source_header([_make_hocr_page("Anonymous undated catechism scan")])

    def test_format_heading_title_and_join_wrapped_lines(self) -> None:
        self.assertEqual(
            format_heading_title("THE NECESSITY OF RELIGIOUS INSTRUCTION"),
            "The Necessity of Religious Instruction",
        )
        self.assertEqual(
            format_heading_title("THESE TWO COMMANDMENTS TEACH GOD'S LOVE FOR US AND OUR ries ie NEED OF HIM"),
            "These Two Commandments Teach God's Love for Us and Our Need of Him",
        )
        self.assertEqual(
            join_wrapped_lines(["clearly seen, being under-", "- stood by the things"]),
            "clearly seen, being understood by the things",
        )
        self.assertEqual(
            join_wrapped_lines(["this Sacrament is well-", "known among the faithful"]),
            "this Sacrament is well-known among the faithful",
        )

    def test_repair_footnote_line_and_citation_resolution(self) -> None:
        repaired = repair_footnote_line(
            "* On prayer see Samina Theol. 2a. 2x. lxxxiii. 9; St. Thomas, -Collationes De Pater Noster. | fe;",
            4,
        )
        self.assertIn("Summa Theol. 2a. 2ae. lxxxiii. 9", repaired)
        self.assertIn("Collationes De Pater Noster.", repaired)
        self.assertNotIn("| fe", repaired)

        eccli_repaired = repair_footnote_line("Ecclus. vii. 40; Iviii. 2; Gal. iii. 13.", 4)
        self.assertIn("Eccli. vii. 40", eccli_repaired)
        self.assertIn("lviii. 2", eccli_repaired)

        dr_ids = load_douay_rheims_node_ids(REPO_ROOT)
        catalog = VersificationCatalog(REPO_ROOT / "corpus" / "versification")
        parser = CitationParser(catalog=catalog)
        cits = extract_node_citations(
            parser,
            ["As our Lord taught in Matt. xxvi. 26 and 1 John i. 3."],
            valid_dr_nodes=dr_ids,
        )
        targets = {c["target"] for c in cits}
        self.assertEqual(targets, {"douay-rheims:Matt.26.26", "douay-rheims:1John.1.3"})

        with self.assertRaises(ValueError):
            extract_node_citations(
                parser,
                ["As our Lord taught in Matt. xxvi. 26."],
                valid_dr_nodes={"douay-rheims:Gen.1.1"},
            )

    def test_write_deterministic_json_and_skip_download_guard(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out_path = root / "sample.json"
            payload = {"work": WORK_SLUG, "work_title": WORK_TITLE, "items": [1, 2]}
            write_deterministic_json(out_path, payload)
            raw = out_path.read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"))
            self.assertNotIn(b"\r", raw)
            self.assertEqual(raw.decode("utf-8"), json.dumps(payload, indent=2, ensure_ascii=False) + "\n")

            with self.assertRaises(FileNotFoundError):
                resolve_or_download_source(
                    "https://example.invalid/missing.html.gz",
                    root / "cache",
                    "missing.html.gz",
                    skip_download=True,
                )


class TestCatechismOfTrentCorpus(unittest.TestCase):
    """End-to-end corpus integrity verification for generated Catechism of Trent JSON files."""

    work_dir: Path
    catalog: Dict[str, Any]
    manifest: Dict[str, Any]
    divisions: List[Dict[str, Any]]
    nodes_by_id: Dict[str, Dict[str, Any]]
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
        for div in cls.divisions:
            for node in div["nodes"]:
                cls.nodes_by_id[node["id"]] = node
        cls.dr_ids = load_douay_rheims_node_ids(REPO_ROOT)

    def test_catalog_and_manifest_metadata(self) -> None:
        entries = {w["work"]: w for w in self.catalog["works"]}
        self.assertIn(WORK_SLUG, entries)
        cat_entry = entries[WORK_SLUG]
        self.assertEqual(cat_entry["work_title"], WORK_TITLE)
        self.assertEqual(cat_entry["text_status"], "public_domain")

        self.assertEqual(self.manifest["work"], WORK_SLUG)
        self.assertEqual(self.manifest["work_title"], WORK_TITLE)
        self.assertEqual(self.manifest["text_status"], "public_domain")
        self.assertEqual(self.manifest["citation_scheme"], "vulgate")
        self.assertEqual(self.manifest["division_count"], 5)
        self.assertEqual(self.manifest["chapter_count"], 42)
        self.assertEqual(self.manifest["node_count"], len(self.nodes_by_id))
        self.assertEqual(len(self.manifest["files"]), 5)
        self.assertIn("https://archive.org/details/catechismofcounc0000jose", self.manifest["primary_sources"])

    def test_complete_division_chapter_coverage_and_clean_formatting(self) -> None:
        manifest_path = self.work_dir / "manifest.json"
        self.assertFalse(manifest_path.read_bytes().startswith(b"\xef\xbb\xbf"))
        self.assertEqual(
            manifest_path.read_text(encoding="utf-8"),
            json.dumps(self.manifest, indent=2, ensure_ascii=False) + "\n",
        )

        expected_chapters_by_part = {
            0: [1],
            1: list(range(1, 14)),
            2: list(range(1, 9)),
            3: list(range(1, 11)),
            4: list(range(1, 11)),
        }

        seen_chapters_by_part: Dict[int, List[int]] = {}
        seen_ids: Set[str] = set()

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
            self.assertEqual(div["text_status"], "public_domain")
            self.assertEqual(div["part"], part_idx)
            self.assertEqual(div["part_title"], DIVISION_FILES[part_idx][1])
            self.assertEqual(div["node_count"], len(div["nodes"]))

            seen_chapters_by_part[part_idx] = [ch["chapter"] for ch in div["chapter_index"]]

            paras_by_ch: Dict[int, List[int]] = {}
            for node in div["nodes"]:
                nid = node["id"]
                self.assertNotIn(nid, seen_ids)
                seen_ids.add(nid)
                self.assertEqual(nid, f"{WORK_SLUG}:{node['part']}.{node['chapter']}.{node['paragraph']}")
                self.assertEqual(node["part"], part_idx)
                paras_by_ch.setdefault(node["chapter"], []).append(node["paragraph"])

                txt = node["text"]
                self.assertGreaterEqual(len(txt.strip()), 25, f"Unexpected tiny fragment in {nid}: {txt!r}")
                self.assertTrue(node["breadcrumb"].startswith(div["part_title"]))
                self.assertNotIn("\u2014", txt, f"Em-dash found in {nid}")
                self.assertNotIn("\u2013", txt, f"En-dash found in {nid}")
                self.assertIsNone(HTML_TAG_RE.search(txt), f"HTML tag leaked in {nid}")
                self.assertIsNone(USFM_MARKER_RE.search(txt), f"USFM marker leaked in {nid}")
                self.assertIsNone(DIGIT_GLITCH_RE.search(txt), f"OCR superscript digit in {nid}")

                for fn in node.get("footnotes", []):
                    self.assertGreaterEqual(len(fn.strip()), 5, f"Tiny broken footnote in {nid}: {fn!r}")
                    self.assertFalse(fn.startswith((".", ",", ";")), f"Leading punctuation footnote in {nid}: {fn!r}")
                    self.assertNotIn("\u2014", fn, f"Em-dash in footnote of {nid}")
                    self.assertNotIn("\u2013", fn, f"En-dash in footnote of {nid}")
                    self.assertIsNone(HTML_TAG_RE.search(fn), f"HTML tag in footnote of {nid}")

            for ch_num, p_nums in paras_by_ch.items():
                self.assertEqual(
                    p_nums,
                    list(range(1, len(p_nums) + 1)),
                    f"Non-sequential paragraph numbering in part {part_idx} chapter {ch_num}",
                )

        self.assertEqual(seen_chapters_by_part, expected_chapters_by_part)
        self.assertEqual(len(self.nodes_by_id), sum(d["node_count"] for d in self.divisions))

    def test_all_scripture_citations_resolve_to_douay_rheims_and_canonical_anchors(self) -> None:
        total_citations = 0
        eucharist_targets: Set[str] = set()

        for div in self.divisions:
            for node in div["nodes"]:
                for cit in node.get("citations", []):
                    total_citations += 1
                    self.assertIn(cit["target"], self.dr_ids, f"Unresolved target in {node['id']}: {cit}")
                    for tid in cit.get("targets", []):
                        self.assertIn(tid, self.dr_ids, f"Unresolved range target in {node['id']}: {tid}")
                    if node["part"] == 2 and node["chapter"] == 4:
                        eucharist_targets.add(cit["target"])

        self.assertGreaterEqual(total_citations, 1500)
        self.assertTrue(any(t.startswith("douay-rheims:1Cor.11.") for t in eucharist_targets))
        self.assertTrue(any(t.startswith("douay-rheims:Luke.22.") for t in eucharist_targets))

        # Doctrinal anchor spot checks across Introductory and Parts I to IV
        intro_first = self.nodes_by_id["catechism-of-trent:0.1.1"]
        self.assertTrue(intro_first["text"].startswith("Such is the nature of the human mind"))

        eucharist_node = self.nodes_by_id["catechism-of-trent:2.4.25"]
        self.assertEqual(eucharist_node["chapter_title"], "The Sacrament of the Eucharist")
        self.assertIn("Eucharist", eucharist_node["breadcrumb"])

        first_cmd = self.nodes_by_id["catechism-of-trent:3.2.1"]
        cmd_targets = {c["target"] for c in first_cmd.get("citations", [])}
        self.assertIn("douay-rheims:Exod.20.2", cmd_targets)
        self.assertIn("douay-rheims:Ps.94.7", cmd_targets)

        amen_node = self.nodes_by_id["catechism-of-trent:4.10.1"]
        self.assertIn("Amen", amen_node["chapter_title"])


if __name__ == "__main__":
    unittest.main()
