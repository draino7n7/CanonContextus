#!/usr/bin/env python3
"""Unit and corpus integrity tests for 1885 Baltimore Catechism No. 3 ingestion."""

from __future__ import annotations

import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ingest_baltimore_catechism as ibc

REPO_ROOT = Path(__file__).resolve().parent.parent
HTML_TAG_RE = re.compile(r"<[A-Za-z/][^>]*>")
USFM_MARKER_RE = re.compile(r"\\[A-Za-z0-9+*_-]+")
NODE_ID_RE = re.compile(
    r"^baltimore-catechism:(?:P\.\d+|L\d+\.Intro|L\d+\.Q\d+)$"
)


class BaltimoreCatechismEncoderUnitTests(unittest.TestCase):
    """Fast offline unit tests for No. 3 / 1891 Kinkead parsing and deterministic JSON."""

    def test_format_lesson_title_and_filename(self) -> None:
        self.assertEqual(ibc.format_lesson_title("ON THE END OF MAN."), "On the End of Man")
        self.assertEqual(
            ibc.format_lesson_title("ON OUR LORD'S PASSION, DEATH, RESURRECTION, AND ASCENSION."),
            "On Our Lord's Passion, Death, Resurrection, and Ascension",
        )
        self.assertEqual(
            ibc.format_lesson_title("THE FIRST COMMANDMENT--ON THE HONOR AND INVOCATION OF THE SAINTS."),
            "The First Commandment: On the Honor and Invocation of the Saints",
        )
        self.assertEqual(ibc.lesson_filename(0, "Prayers"), "00_Prayers.json")
        self.assertEqual(
            ibc.lesson_filename(8, "On Our Lord's Passion, Death, Resurrection, and Ascension"),
            "08_On-Our-Lords-Passion-Death-Resurrection-and-Ascension.json",
        )

    def test_parse_pg14553_quirks_tn_removal_and_pre1931_overrides(self) -> None:
        sample_no3 = (
            "Header\n"
            "PRAYERS\n\n"
            "The Lord's Prayer.\n\n"
            "Our Father, who art in heaven.\n\n"
            "The Angelical Salutation.\n\nHail Mary.\n\n"
            "The Apostles' Creed.\n\nI believe.\n\n"
            "The Confiteor.\n\nI confess.\n\nMay the Almighty God.\n\nMay the Almighty.\n\n"
            "An Act of Faith.\n\nO my God, faith.\n\n"
            "An Act of Hope.\n\nO my God, hope.\n\n"
            "An Act of Love.\n\nO my God, love.\n\n"
            "An Act of Contrition.\n\nO my God, sorry.\n\n"
            "The Blessing before Meals.\n\nBless us.\n\n"
            "Grace after Meals.\n\nWe give Thee thanks.\n\n"
            "The Manner in which a Lay Person is to Baptize in Case of Necessity:\n\n"
            "Pour common water.\n\n\"I baptize thee.\"\n\nN.B. Any person.\n\n"
            "CATECHISM\n\n"
            "THE LORD'S PRAYER.\n\n"
            "Q. 53 Who were the Apostles?\n"
            "A. The Apostles were twelve men.\n\n"
            "LESSON FIRST.\n"
            "ON THE END OF MAN.\n\n"
            "Q. 630. {1} Why is there a double punishment?\n"
            "There is a double punishment attached to actual sins.\n\n"
            "{T.N.: Editorial note to strip.}\n\n"
            "Q. 905. {257} What is the fast necessary for Holy Communion?\n"
            "A. Abstaining for one hour.\n\n"
            "{T.N.: Reprint note to strip.}\n\n"
            "Q. 1397. What does St. Paul say of heaven?\n"
            "A. St. Paul says \"eye hath not seen.\" (I. Cor. ii., 9.)\n"
            "End of Project Gutenberg's Baltimore Catechism No. 3 (of 4), by Anonymous\n"
        )
        lessons = ibc.parse_pg14553_no3(sample_no3)
        self.assertEqual(len(lessons), 2)
        self.assertEqual(len(lessons[0].prayers), 11)
        self.assertEqual(lessons[0].questions[0].number, 53)
        self.assertEqual(lessons[0].questions[0].section_title, "The Lord's Prayer")
        q630, q905, q1397 = lessons[1].questions
        self.assertEqual(q630.council_question, 1)
        self.assertEqual(q630.text, "There is a double punishment attached to actual sins.")
        self.assertIn("from midnight", q905.text)
        self.assertNotIn("one hour", q905.text)
        self.assertNotIn("T.N.", q905.text)
        self.assertNotIn("End of Project Gutenberg", q1397.text)

    def test_parse_pg14554_explanations_and_pre1931_cleanup(self) -> None:
        sample_no4 = (
            "THE LORD'S PRAYER\n\n"
            "Our Father.\n\n"
            "Made by Our Lord (Matt. 6:9; Luke 11:2).\n\n"
            "THE ANGELICAL SALUTATION\n\nHail Mary.\n\n"
            "THE APOSTLES' CREED\n\nI believe.\n\n"
            "THE CONFITEOR\n\nPara 1.\n\nPara 2.\n\nPara 3.\n\nConfiteor note.\n\n"
            "AN ACT OF FAITH\n\nAct.\n\n"
            "AN ACT OF HOPE\n\nAct.\n\n"
            "AN ACT OF LOVE\n\nAct.\n\n"
            "AN ACT OF CONTRITION\n\nAct.\n\n"
            "THE BLESSING BEFORE MEALS\n\nBless.\n\n"
            "GRACE AFTER MEALS\n\nThanks.\n\n"
            "THE MANNER IN WHICH A LAY PERSON IS TO BAPTIZE IN CASE OF NECESSITY\n\n"
            "Pour.\n\nSay.\n\nN.B.\n\n"
            "CATECHISM\n\n"
            "Questions marked * are not in No. 1 Catechism.\n\n"
            "A catechism is a compendium.\n\n"
            "Lesson 22\n"
            "ON THE HOLY EUCHARIST\n\n"
            "*239 Q. When did Christ institute the Holy Eucharist?\n"
            "A. At the Last Supper.\n\n"
            "\"Last Supper,\" on Holy Thursday night. (See Explanation of the Passion,\n"
            "Lesson 8, Question 78.)\n\n"
            "*254 Q. What is necessary to make a good Communion?\n"
            "A. To be fasting.\n\n"
            "Post-1930 one hour text.\n\n"
            "{T.N.: Minor revisions note.}\n\n"
            "300 Q. Marriage rule?\n"
            "A. Yes.\n\n"
            "Excommunicated. [In 1966 the penalty was lifted.] Keep the faith.\n\n"
            "NOTE--Wherever in the foregoing pages explanations have been omitted.\n\n"
            "QUESTIONS ON THE EXPLANATIONS\n"
        )
        expl = ibc.parse_pg14554_explanations(sample_no4)
        self.assertEqual(expl.prayer_notes[1], ["Made by Our Lord (Matt. 6:9; Luke 11:2)."])
        self.assertEqual(expl.prayer_notes[4], ["Confiteor note."])
        self.assertEqual(expl.lesson_intros[0], ["A catechism is a compendium."])
        self.assertIn(239, expl.council_notes)
        self.assertNotIn(8, expl.lesson_intros)
        self.assertIn("twelve o'clock at night", expl.council_notes[254][0])
        self.assertNotIn("1966", expl.council_notes[300][0])

    def test_deterministic_json_formatting_and_no_bom(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_path = Path(tmp) / "lesson.json"
            payload = {"work": "baltimore-catechism", "lesson": 1, "nodes": []}
            ibc.write_deterministic_json(out_path, payload)
            raw_bytes = out_path.read_bytes()
            self.assertFalse(raw_bytes.startswith(b"\xef\xbb\xbf"))
            self.assertNotIn(b"\r", raw_bytes)
            text = raw_bytes.decode("utf-8")
            self.assertTrue(text.endswith("\n"))
            self.assertEqual(text, json.dumps(payload, indent=2, ensure_ascii=False) + "\n")

    def test_cli_skip_download_fails_when_cache_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            script_path = Path(__file__).resolve().parent / "ingest_baltimore_catechism.py"
            proc = subprocess.run(
                [
                    sys.executable,
                    str(script_path),
                    "--repo-root",
                    str(REPO_ROOT),
                    "--source-dir",
                    tmp,
                    "--skip-download",
                ],
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("Missing cached source file", proc.stderr)


class BaltimoreCatechismCorpusIntegrityTests(unittest.TestCase):
    """End-to-end validation of the committed Baltimore Catechism No. 3 corpus."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.work_dir = REPO_ROOT / "corpus" / "works" / "baltimore-catechism"
        cls.manifest = json.loads((cls.work_dir / "manifest.json").read_text(encoding="utf-8"))
        cls.sections: list[dict] = []
        cls.nodes_by_id: dict[str, dict] = {}
        cls.qa_nodes_by_num: dict[int, dict] = {}
        cls.council_nodes_by_num: dict[int, dict] = {}

        for rel_name in cls.manifest["files"]:
            section = json.loads((cls.work_dir / rel_name).read_text(encoding="utf-8"))
            cls.sections.append(section)
            for node in section["nodes"]:
                nid = node["id"]
                cls.nodes_by_id[nid] = node
                if node.get("type") == "qa":
                    cls.qa_nodes_by_num[node["question_number"]] = node
                    if "council_question" in node:
                        cls.council_nodes_by_num[node["council_question"]] = node

        dr_dir = REPO_ROOT / "corpus" / "works" / "douay-rheims"
        dr_manifest = json.loads((dr_dir / "manifest.json").read_text(encoding="utf-8"))
        cls.valid_dr_nodes: set[str] = set()
        for rel_name in dr_manifest["files"]:
            bobj = json.loads((dr_dir / rel_name).read_text(encoding="utf-8"))
            osis = bobj["osis"]
            for ch_key, ch_map in bobj["chapters"].items():
                cls.valid_dr_nodes.add(f"douay-rheims:{osis}.{ch_key}")
                for v_key in ch_map:
                    cls.valid_dr_nodes.add(f"douay-rheims:{osis}.{ch_key}.{v_key}")

    def test_catalog_manifest_and_section_counts(self) -> None:
        catalog = json.loads((REPO_ROOT / "corpus" / "catalog.json").read_text(encoding="utf-8"))
        entries = [w for w in catalog["works"] if w.get("work") == "baltimore-catechism"]
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["work_title"], "Baltimore Catechism No. 3 (1885)")
        self.assertEqual(entries[0]["text_status"], "public_domain")
        self.assertEqual(entries[0]["lesson_count"], 37)
        self.assertEqual(entries[0]["question_count"], 1400)

        self.assertEqual(self.manifest["work"], "baltimore-catechism")
        self.assertEqual(self.manifest["work_title"], "Baltimore Catechism No. 3 (1885)")
        self.assertEqual(self.manifest["text_status"], "public_domain")
        self.assertEqual(self.manifest["section_count"], 38)
        self.assertEqual(self.manifest["lesson_count"], 37)
        self.assertEqual(self.manifest["prayer_count"], 11)
        self.assertEqual(self.manifest["intro_count"], 12)
        self.assertEqual(self.manifest["question_count"], 1400)
        self.assertEqual(self.manifest["council_question_count"], 421)
        self.assertEqual(self.manifest["node_count"], 1423)
        self.assertEqual(len(self.manifest["files"]), 38)
        self.assertEqual(len(self.nodes_by_id), 1423)

    def test_complete_question_and_council_coverage_and_clean_formatting(self) -> None:
        self.assertEqual(sorted(self.qa_nodes_by_num.keys()), list(range(1, 1401)))
        self.assertEqual(sorted(self.council_nodes_by_num.keys()), list(range(1, 422)))

        manifest_bytes = (self.work_dir / "manifest.json").read_bytes()
        self.assertFalse(manifest_bytes.startswith(b"\xef\xbb\xbf"))
        self.assertEqual(
            manifest_bytes.decode("utf-8"),
            json.dumps(self.manifest, indent=2, ensure_ascii=False) + "\n",
        )

        odd_quote_nodes: list[str] = []
        for idx, rel_name in enumerate(self.manifest["files"]):
            fpath = self.work_dir / rel_name
            raw_bytes = fpath.read_bytes()
            self.assertFalse(raw_bytes.startswith(b"\xef\xbb\xbf"), f"BOM found in {rel_name}")
            self.assertNotIn(b"\r", raw_bytes, f"CRLF found in {rel_name}")
            raw_txt = raw_bytes.decode("utf-8")
            self.assertTrue(raw_txt.endswith("\n"))
            section = self.sections[idx]
            self.assertEqual(raw_txt, json.dumps(section, indent=2, ensure_ascii=False) + "\n")
            self.assertEqual(section["work"], "baltimore-catechism")
            self.assertEqual(section["work_title"], "Baltimore Catechism No. 3 (1885)")
            self.assertEqual(section["text_status"], "public_domain")
            self.assertEqual(section["lesson"], idx)

            for node in section["nodes"]:
                nid = node["id"]
                self.assertRegex(nid, NODE_ID_RE)
                for field_name in ("question", "text", "title"):
                    if field_name in node:
                        val = node[field_name]
                        self.assertTrue(val.strip(), f"Empty {field_name} at {nid}")
                        self.assertFalse(HTML_TAG_RE.search(val), f"HTML tag in {nid}.{field_name}")
                        self.assertFalse(USFM_MARKER_RE.search(val), f"USFM marker in {nid}.{field_name}")
                        self.assertNotIn("\u2014", val, f"Em-dash found in {nid}.{field_name}")
                        self.assertNotIn("\u2013", val, f"En-dash found in {nid}.{field_name}")
                        self.assertNotIn("{T.N.", val)
                        self.assertNotIn("[In 1966", val)
                if node.get("type") in ("qa", "prayer") and node["text"].count('"') % 2 != 0:
                    self.fail(f"Unbalanced quotes in {nid}: {node['text']}")
                if "notes" in node:
                    self.assertTrue(node["notes"], f"Empty notes array in {nid}")
                    for n_idx, note in enumerate(node["notes"]):
                        self.assertTrue(note.strip())
                        self.assertFalse(HTML_TAG_RE.search(note))
                        self.assertNotIn("\u2014", note)
                        self.assertNotIn("\u2013", note)
                        self.assertNotIn("{T.N.", note)
                        self.assertNotIn("[In 1966", note)
                        if note.count('"') % 2 != 0:
                            odd_quote_nodes.append(f"{nid}.notes[{n_idx}]")
                if "citations" in node:
                    self.assertTrue(node["citations"], f"Empty citations array in {nid}")

        # Only the documented 1891 Benziger print unclosed soliloquy quote on Q.410 (L37.Q1374)
        self.assertEqual(odd_quote_nodes, ["baltimore-catechism:L37.Q1374.notes[0]"])

    def test_pre1931_authenticity_and_all_douay_rheims_citations_resolve(self) -> None:
        # Pre-1931 Eucharistic fast and Lenten fast preserved (no post-1930 1-hour / meatless edits)
        self.assertIn("from midnight", self.qa_nodes_by_num[901]["text"])
        self.assertIn("from midnight", self.qa_nodes_by_num[905]["text"])
        self.assertNotIn("one hour", self.qa_nodes_by_num[905]["text"])
        self.assertIn("two ounces of food", self.qa_nodes_by_num[1338]["text"])
        self.assertNotIn("meatless", self.qa_nodes_by_num[1338]["text"])

        total_citations = 0
        for nid, node in self.nodes_by_id.items():
            for cit in node.get("citations", []):
                total_citations += 1
                self.assertNotEqual(cit["raw"], "Sir, I")
                self.assertEqual(cit["scheme"], "vulgate")
                self.assertIn(cit["target"], self.valid_dr_nodes, f"Missing DR target in {nid}")
                for sub_t in cit["targets"]:
                    self.assertIn(sub_t, self.valid_dr_nodes, f"Missing DR targets[] entry in {nid}")

        self.assertGreaterEqual(total_citations, 85)

        # Spot-check iconic cross-references
        p1_targets = {c["target"] for c in self.nodes_by_id["baltimore-catechism:P.1"]["citations"]}
        self.assertTrue({"douay-rheims:Matt.6.9", "douay-rheims:Luke.11.2"}.issubset(p1_targets))

        l1_intro_targets = {c["target"] for c in self.nodes_by_id["baltimore-catechism:L1.Intro"]["citations"]}
        self.assertIn("douay-rheims:Gen.1", l1_intro_targets)

        q344_targets = {c["target"] for c in self.nodes_by_id["baltimore-catechism:L7.Q344"]["citations"]}
        self.assertIn("douay-rheims:Gen.3.15", q344_targets)

        q876_targets = {c["target"] for c in self.nodes_by_id["baltimore-catechism:L22.Q876"]["citations"]}
        self.assertIn("douay-rheims:John.2", q876_targets)

        q895_targets = {c["target"] for c in self.nodes_by_id["baltimore-catechism:L23.Q895"]["citations"]}
        self.assertIn("douay-rheims:John.6.55", q895_targets)

        q1211_targets = {c["target"] for c in self.nodes_by_id["baltimore-catechism:L31.Q1211"]["citations"]}
        self.assertIn("douay-rheims:2Kgs.13.21", q1211_targets)

        q1397_targets = {c["target"] for c in self.nodes_by_id["baltimore-catechism:L37.Q1397"]["citations"]}
        self.assertEqual(q1397_targets, {"douay-rheims:1Cor.2.9"})


if __name__ == "__main__":
    unittest.main()
