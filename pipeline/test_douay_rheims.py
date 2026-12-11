#!/usr/bin/env python3
"""Unit and corpus integrity tests for 1899 Douay-Rheims ingestion and TSK cross-references."""

from __future__ import annotations

import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ingest_douay_rheims as idr
from versification import VersificationCatalog

REPO_ROOT = Path(__file__).resolve().parent.parent
HTML_TAG_RE = re.compile(r"<[A-Za-z/][^>]*>")
USFM_MARKER_RE = re.compile(r"\\[A-Za-z0-9+*_-]+")


class DouayRheimsEncoderUnitTests(unittest.TestCase):
    """Fast, offline unit tests for USFM parsing, footnote/xref extraction, and KJV bridging."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.catalog = VersificationCatalog(REPO_ROOT / "corpus" / "versification")

    def test_usfm_parser_strips_strongs_extracts_footnotes_and_xrefs(self) -> None:
        sample_usfm = (
            "\\id JHN\n"
            "\\h John\n"
            "\\toc1 The Holy Gospel of Jesus Christ According to St. John\n"
            "\\c 6\n"
            "\\p\n"
            "\\v 54 \\w Then|strong=\"G3767\"\\w* Jesus said to them: "
            "\\f + \\fr 6:54 \\ft Compare \\fq bread of life \\ft in St. Matt. xxvi. 26.\\f*"
            "\\x + \\xo 6:54 \\xt 1 Cor. xi. 23-24\\x*"
            "Except you \\w eat|strong=\"G5315\"\\w* the flesh.\n"
            "\\q1\n"
            "\\v 55 He that eateth <b>my</b> flesh hath everlasting life.\n"
        )
        parsed = idr.parse_usfm_book(sample_usfm)
        self.assertEqual(parsed.usfm_id, "JHN")
        v54 = parsed.chapters["6"]["54"]
        self.assertEqual(v54["text"], "Then Jesus said to them: Except you eat the flesh.")
        self.assertNotIn("\\", v54["text"])
        self.assertEqual(
            v54["usfm_footnotes"],
            ["6:54 Compare bread of life in St. Matt. xxvi. 26."],
        )
        self.assertEqual(v54["usfm_xrefs"], ["6:54 1 Cor. xi. 23-24"])
        v55 = parsed.chapters["6"]["55"]
        self.assertEqual(v55["text"], "He that eateth my flesh hath everlasting life.")
        self.assertFalse(HTML_TAG_RE.search(v55["text"]))

    def test_kjv_to_vulgate_bridge_classic_offsets(self) -> None:
        empty_bounds: dict[str, dict[int, int]] = {}
        self.assertEqual(
            idr.kjv_to_vulgate_ids("Ps", 23, 1, self.catalog, empty_bounds),
            ["douay-rheims:Ps.22.1"],
        )
        self.assertEqual(
            idr.kjv_to_vulgate_ids("John", 6, 53, self.catalog, empty_bounds),
            ["douay-rheims:John.6.54"],
        )
        self.assertEqual(
            idr.kjv_to_vulgate_ids("Mal", 4, 5, self.catalog, empty_bounds),
            ["douay-rheims:Mal.4.5"],
        )
        self.assertEqual(
            idr.kjv_to_vulgate_ids("Gen", 31, 55, self.catalog, empty_bounds),
            ["douay-rheims:Gen.31.55"],
        )
        self.assertEqual(
            idr.kjv_to_vulgate_ids("Dan", 4, 1, self.catalog, empty_bounds),
            ["douay-rheims:Dan.3.98"],
        )
        self.assertEqual(
            idr.kjv_to_vulgate_ids("1Sam", 23, 29, self.catalog, empty_bounds),
            ["douay-rheims:1Sam.24.1"],
        )
        self.assertEqual(
            idr.kjv_to_vulgate_ids("Rev", 13, 1, self.catalog, empty_bounds),
            ["douay-rheims:Rev.12.18", "douay-rheims:Rev.13.1"],
        )

    def test_deterministic_json_formatting_and_no_bom(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_path = Path(tmp) / "sample.json"
            payload = {"work": "douay-rheims", "title": "Douay-Rheims: Lord’s Word", "items": [1, 2]}
            idr.write_deterministic_json(out_path, payload)
            raw_bytes = out_path.read_bytes()
            self.assertFalse(raw_bytes.startswith(b"\xef\xbb\xbf"))
            self.assertNotIn(b"\r", raw_bytes)
            text = raw_bytes.decode("utf-8")
            self.assertTrue(text.endswith("\n"))
            self.assertEqual(text, json.dumps(payload, indent=2, ensure_ascii=False) + "\n")

    def test_cli_skip_download_fails_when_cache_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            script_path = Path(__file__).resolve().parent / "ingest_douay_rheims.py"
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

    def test_flow_helper_poetic_ranges_pg1581_stanzas_and_sentence_breaks(self) -> None:
        # Poetic vs prose book/section ranges
        self.assertTrue(idr.is_poetic_verse("Ps", "22", 1))
        self.assertTrue(idr.is_poetic_verse("Song", "1", 1))
        self.assertTrue(idr.is_poetic_verse("Prov", "12", 5))
        self.assertTrue(idr.is_poetic_verse("Wis", "7", 1))
        self.assertFalse(idr.is_poetic_verse("Sir", "P", 1))
        self.assertTrue(idr.is_poetic_verse("Sir", "1", 1))
        self.assertFalse(idr.is_poetic_verse("Lam", "P", 1))
        self.assertTrue(idr.is_poetic_verse("Lam", "3", 1))
        self.assertFalse(idr.is_poetic_verse("Job", "1", 1))
        self.assertFalse(idr.is_poetic_verse("Job", "2", 13))
        self.assertTrue(idr.is_poetic_verse("Job", "3", 1))
        self.assertTrue(idr.is_poetic_verse("Job", "42", 6))
        self.assertFalse(idr.is_poetic_verse("Job", "42", 7))
        self.assertFalse(idr.is_poetic_verse("Tob", "1", 1))

        # PG #1581 Psalm 118 ALEPH..TAU header extraction
        headers = [
            "ALEPH.", "BETH.", "GIMEL.", "DALETH.", "HE.", "VAU.", "ZAIN.", "HETH.",
            "TETH.", "JOD.", "CAPH.", "LAMED.", "MEM.", "NUN.", "SAMECH.", "AIN.",
            "PHE.", "SADE.", "COPH.", "RES.", "SIN.", "TAU.",
        ]
        blocks = ["Psalms Chapter 118\n"]
        for idx, hdr in enumerate(headers):
            v_start = 1 + idx * 8
            blocks.append(f"\n{hdr}\n\n118:{v_start}. Blessed verse {v_start}.\n")
        blocks.append("\nPsalms Chapter 119\n")
        parsed_stanzas = idr.parse_pg1581_ps118_stanzas("\n".join(blocks))
        self.assertEqual(sorted(parsed_stanzas), [1 + 8 * i for i in range(22)])

        # Synthetic prose chapter: mid-sentence KJV \p gets nudged to terminal punctuation,
        # and long unbroken stretch > 12 verses is subdivided cleanly at sentence ends.
        verses = {}
        for v in range(1, 22):
            if v == 5:
                verses[str(v)] = {"text": "He walked along the road,"}
            elif v in (6, 12, 13, 14):
                verses[str(v)] = {"text": f"Verse {v} continues and finishes."}
            else:
                verses[str(v)] = {"text": f"Verse {v} ends cleanly."}
        kjv_p = {"Tob": {"1": {6}}}  # 6 follows comma on v5 -> must nudge to v7
        para_starts, poetic_vs, stanza_starts = idr.compute_chapter_flow_flags(
            osis="Tob",
            ch_key="1",
            verses=verses,
            kjv_p=kjv_p,
            kjv_b={},
            ps118_stanzas=set(),
        )
        self.assertEqual(poetic_vs, set())
        self.assertEqual(stanza_starts, set())
        self.assertIn(1, para_starts)
        self.assertNotIn(6, para_starts)
        self.assertIn(7, para_starts)
        self.assertGreaterEqual(len(para_starts), 3)


class DouayRheimsCorpusIntegrityTests(unittest.TestCase):
    """End-to-end validation of the committed 1899 Douay-Rheims corpus and links."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.catalog = VersificationCatalog(REPO_ROOT / "corpus" / "versification")
        cls.work_dir = REPO_ROOT / "corpus" / "works" / "douay-rheims"
        cls.links_dir = REPO_ROOT / "corpus" / "links"
        cls.manifest = json.loads((cls.work_dir / "manifest.json").read_text(encoding="utf-8"))

        cls.books_data: dict[str, dict] = {}
        cls.valid_verses: set[str] = set()
        cls.valid_chapters: set[str] = set()
        for rel_name in cls.manifest["files"]:
            book_obj = json.loads((cls.work_dir / rel_name).read_text(encoding="utf-8"))
            cls.books_data[rel_name] = book_obj
            osis = book_obj["osis"]
            for ch_key, ch_map in book_obj["chapters"].items():
                cls.valid_chapters.add(f"douay-rheims:{osis}.{ch_key}")
                for v_key in ch_map:
                    cls.valid_verses.add(f"douay-rheims:{osis}.{ch_key}.{v_key}")

    def test_catalog_and_manifest_headers_and_73_books(self) -> None:
        master_catalog = json.loads(
            (REPO_ROOT / "corpus" / "catalog.json").read_text(encoding="utf-8")
        )
        dr_entries = [w for w in master_catalog["works"] if w.get("work") == "douay-rheims"]
        self.assertEqual(len(dr_entries), 1)
        self.assertEqual(dr_entries[0]["work_title"], "Douay-Rheims Catholic Bible (1899)")
        self.assertEqual(dr_entries[0]["text_status"], "public_domain")

        self.assertEqual(self.manifest["work"], "douay-rheims")
        self.assertEqual(self.manifest["work_title"], "Douay-Rheims Catholic Bible (1899)")
        self.assertEqual(self.manifest["text_status"], "public_domain")
        self.assertEqual(self.manifest["book_count"], 73)
        self.assertEqual(len(self.manifest["files"]), 73)

        expected_files = [f"{b.code}.json" for b in self.catalog.all_books()]
        self.assertEqual(self.manifest["files"], expected_files)

        ot_count = sum(1 for b in self.books_data.values() if b["testament"] == "OT")
        nt_count = sum(1 for b in self.books_data.values() if b["testament"] == "NT")
        self.assertEqual(ot_count, 46)
        self.assertEqual(nt_count, 27)

        # Authentic 1899 Douay-Rheims Vulgate titles preserved verbatim
        self.assertEqual(self.books_data["OT-09_1-Samuel.json"]["vulgate_title"], "1 Kings")
        self.assertEqual(self.books_data["OT-11_1-Kings.json"]["vulgate_title"], "3 Kings")
        self.assertEqual(self.books_data["OT-26_Sirach.json"]["vulgate_title"], "Ecclesiasticus")
        self.assertEqual(self.books_data["NT-27_Revelation.json"]["vulgate_title"], "Apocalypse")

    def test_chapter_verse_alignment_clean_prose_and_json_formatting(self) -> None:
        # Check manifest UTF-8 no BOM & deterministic indent=2 formatting
        manifest_bytes = (self.work_dir / "manifest.json").read_bytes()
        self.assertFalse(manifest_bytes.startswith(b"\xef\xbb\xbf"))
        manifest_txt = (self.work_dir / "manifest.json").read_text(encoding="utf-8")
        self.assertEqual(
            manifest_txt,
            json.dumps(self.manifest, indent=2, ensure_ascii=False) + "\n",
        )

        for binfo in self.catalog.all_books():
            fname = f"{binfo.code}.json"
            raw_bytes = (self.work_dir / fname).read_bytes()
            self.assertFalse(raw_bytes.startswith(b"\xef\xbb\xbf"), f"BOM found in {fname}")
            raw_txt = raw_bytes.decode("utf-8")
            self.assertTrue(raw_txt.endswith("\n"), f"Missing trailing newline in {fname}")

            book_obj = self.books_data[fname]
            self.assertEqual(book_obj["work"], "douay-rheims")
            self.assertEqual(book_obj["work_title"], "Douay-Rheims Catholic Bible (1899)")
            self.assertEqual(book_obj["vulgate_title"], binfo.vulgate_title)

            chapters = book_obj["chapters"]
            if binfo.has_prologue:
                self.assertIn("P", chapters, f"{binfo.osis} missing Prologue chapter 'P'")
                self.assertIn("1", chapters["P"])
            else:
                self.assertNotIn("P", chapters)

            for ch_str, exp_count in binfo.vulgate_chapter_verses.items():
                self.assertIn(ch_str, chapters, f"{binfo.osis} missing chapter {ch_str}")
                ch_verses = chapters[ch_str]
                self.assertEqual(
                    sorted(ch_verses.keys(), key=int),
                    [str(i) for i in range(1, exp_count + 1)],
                    f"{binfo.osis} chapter {ch_str} verse numbering mismatch",
                )

            for ch_str, ch_verses in chapters.items():
                for v_str, v_obj in ch_verses.items():
                    v_text = v_obj["text"]
                    self.assertTrue(v_text.strip(), f"Empty text at {binfo.osis} {ch_str}:{v_str}")
                    self.assertFalse(
                        HTML_TAG_RE.search(v_text),
                        f"HTML tag found in {binfo.osis} {ch_str}:{v_str}: {v_text}",
                    )
                    self.assertFalse(
                        USFM_MARKER_RE.search(v_text),
                        f"USFM marker found in {binfo.osis} {ch_str}:{v_str}: {v_text}",
                    )
                    if "footnotes" in v_obj:
                        self.assertTrue(v_obj["footnotes"], f"Empty footnotes list at {binfo.osis} {ch_str}:{v_str}")
                    if "citations" in v_obj:
                        self.assertTrue(v_obj["citations"], f"Empty citations list at {binfo.osis} {ch_str}:{v_str}")

    def test_classic_verses_challoner_footnotes_and_citations(self) -> None:
        gen_3_15 = self.books_data["OT-01_Genesis.json"]["chapters"]["3"]["15"]
        self.assertIn("she shall crush thy head", gen_3_15["text"])
        self.assertTrue(any("Ipsa, the woman" in fn for fn in gen_3_15["footnotes"]))

        ps_22_1 = self.books_data["OT-21_Psalms.json"]["chapters"]["22"]["1"]
        self.assertIn("The Lord ruleth me", ps_22_1["text"])
        self.assertTrue(any("Is my shepherd" in fn for fn in ps_22_1["footnotes"]))

        matt_16_18 = self.books_data["NT-01_Matthew.json"]["chapters"]["16"]["18"]
        self.assertIn("upon this rock I will build my church", matt_16_18["text"])
        self.assertTrue(any("Thou art Peter" in fn for fn in matt_16_18["footnotes"]))
        matt_targets = {c["target"] for c in matt_16_18["citations"]}
        self.assertTrue(
            {"douay-rheims:John.1.42", "douay-rheims:Matt.7.24", "douay-rheims:Matt.7.25"}.issubset(
                matt_targets
            )
        )

        luke_1_28 = self.books_data["NT-03_Luke.json"]["chapters"]["1"]["28"]
        self.assertIn("Hail, full of grace", luke_1_28["text"])
        self.assertNotIn("footnotes", luke_1_28)
        self.assertNotIn("citations", luke_1_28)

        john_6_54 = self.books_data["NT-04_John.json"]["chapters"]["6"]["54"]
        self.assertIn("Except you eat the flesh of the Son of man", john_6_54["text"])
        self.assertTrue(any("divine precept" in fn for fn in john_6_54["footnotes"]))
        john_targets = {c["target"] for c in john_6_54["citations"]}
        self.assertTrue(
            {"douay-rheims:John.6.52", "douay-rheims:John.6.58", "douay-rheims:John.6.59"}.issubset(
                john_targets
            )
        )

        self.assertIn("douay-rheims:Sir.P.1", self.valid_verses)
        self.assertIn("douay-rheims:Lam.P.1", self.valid_verses)
        lam_p1 = self.books_data["OT-29_Lamentations.json"]["chapters"]["P"]["1"]
        self.assertIn("footnotes", lam_p1)

    def test_all_footnote_citations_and_standalone_links_targets_exist(self) -> None:
        citation_count = 0
        for fname, book_obj in self.books_data.items():
            for ch_str, ch_verses in book_obj["chapters"].items():
                for v_str, v_obj in ch_verses.items():
                    for cit in v_obj.get("citations", []):
                        citation_count += 1
                        valid_pool = (
                            self.valid_verses
                            if cit.get("granularity", "verse") == "verse"
                            else self.valid_chapters
                        )
                        self.assertIn(
                            cit["target"],
                            valid_pool,
                            f"{fname} {ch_str}:{v_str} invalid citation target {cit['target']}",
                        )
                        for tgt in cit["targets"]:
                            self.assertIn(tgt, valid_pool)
        self.assertGreater(citation_count, 400)

        link_files = sorted(self.links_dir.glob("*.json"))
        self.assertEqual(len(link_files), 6)

        total_edges = 0
        spot_edges: dict[str, set[str]] = {
            "douay-rheims:Gen.1.1": set(),
            "douay-rheims:Ps.22.1": set(),
            "douay-rheims:Isa.7.14": set(),
            "douay-rheims:John.6.54": set(),
        }
        for link_path in link_files:
            self.assertLess(link_path.stat().st_size, 50 * 1024 * 1024)
            raw_bytes = link_path.read_bytes()
            self.assertFalse(raw_bytes.startswith(b"\xef\xbb\xbf"))
            payload = json.loads(raw_bytes.decode("utf-8"))
            self.assertEqual(payload["schema_version"], "1.0.0")
            self.assertTrue(payload["provenance_url"].startswith("https://"))
            links = payload["links"]
            self.assertEqual(payload["edge_count"], len(links))
            total_edges += len(links)

            for edge in links:
                src = edge["source"]
                tgt = edge["target"]
                self.assertNotEqual(src, tgt)
                self.assertIn(src, self.valid_verses, f"{link_path.name}: missing source {src}")
                self.assertIn(tgt, self.valid_verses, f"{link_path.name}: missing target {tgt}")
                if src in spot_edges:
                    spot_edges[src].add(tgt)

        self.assertGreater(total_edges, 300000)
        self.assertIn("douay-rheims:John.1.1", spot_edges["douay-rheims:Gen.1.1"])
        self.assertIn("douay-rheims:Isa.40.11", spot_edges["douay-rheims:Ps.22.1"])
        self.assertIn("douay-rheims:1Tim.3.16", spot_edges["douay-rheims:Isa.7.14"])
        self.assertIn("douay-rheims:John.6.56", spot_edges["douay-rheims:John.6.54"])

    def test_prose_paragraph_and_poetic_stanza_flow_metadata(self) -> None:
        # Preserve exact Wave 1 manifest counts
        self.assertEqual(self.manifest["book_count"], 73)
        self.assertEqual(self.manifest["verse_count"], 35813)
        self.assertEqual(self.manifest["footnote_count"], 1943)
        self.assertEqual(self.manifest["citation_count"], 508)

        # Global invariants across all 73 books and 35,813 verses
        sentence_end_re = re.compile(r'[.?!:][\'")\]’”*]*$')
        for fname, book_obj in self.books_data.items():
            osis = book_obj["osis"]
            for ch_str, ch_verses in book_obj["chapters"].items():
                ordered_vs = sorted(ch_verses.keys(), key=int)
                for idx, v_str in enumerate(ordered_vs):
                    v_obj = ch_verses[v_str]
                    v_num = int(v_str)
                    for flag in ("paragraph_start", "poetry", "stanza_start"):
                        if flag in v_obj:
                            self.assertIs(
                                v_obj[flag],
                                True,
                                f"{fname} {ch_str}:{v_str} has non-True '{flag}': {v_obj[flag]!r}",
                            )
                    self.assertFalse(
                        v_obj.get("paragraph_start") is True and v_obj.get("poetry") is True,
                        f"{fname} {ch_str}:{v_str} sets both paragraph_start and poetry",
                    )
                    if v_obj.get("stanza_start") is True:
                        self.assertIs(
                            v_obj.get("poetry"),
                            True,
                            f"{fname} {ch_str}:{v_str} sets stanza_start without poetry",
                        )

                    expected_poetry = idr.is_poetic_verse(osis, ch_str, v_num)
                    self.assertEqual(
                        v_obj.get("poetry", False),
                        expected_poetry,
                        f"{fname} {ch_str}:{v_str} poetry mismatch",
                    )

                    # Every multi-verse prose paragraph break (after verse 1 and after Job 42:7)
                    # must not break after a mid-sentence comma or bare alphabetic word.
                    if v_obj.get("paragraph_start") is True and idx > 0 and not (
                        osis == "Job" and ch_str == "42" and v_num == 7
                    ):
                        prev_txt = ch_verses[ordered_vs[idx - 1]]["text"].strip()
                        self.assertRegex(
                            prev_txt,
                            sentence_end_re,
                            f"Mid-sentence paragraph break at {osis} {ch_str}:{v_str} after {prev_txt[-40:]!r}",
                        )

        # Poetic spot checks: Ps.22, Ps.118, Song.1, Job.3, Lam.3
        ps22 = self.books_data["OT-21_Psalms.json"]["chapters"]["22"]
        self.assertTrue(all(v.get("poetry") is True for v in ps22.values()))
        self.assertIs(ps22["1"].get("stanza_start"), True)
        self.assertNotIn("stanza_start", ps22["2"])
        self.assertNotIn("paragraph_start", ps22["1"])

        ps118 = self.books_data["OT-21_Psalms.json"]["chapters"]["118"]
        self.assertTrue(all(v.get("poetry") is True for v in ps118.values()))
        ps118_stanzas = [int(k) for k, v in ps118.items() if v.get("stanza_start") is True]
        self.assertEqual(sorted(ps118_stanzas), [1 + 8 * i for i in range(22)])

        song1 = self.books_data["OT-24_Song-of-Songs.json"]["chapters"]["1"]
        self.assertTrue(all(v.get("poetry") is True for v in song1.values()))
        self.assertIs(song1["1"].get("stanza_start"), True)
        self.assertGreaterEqual(
            sum(1 for v in song1.values() if v.get("stanza_start") is True), 3
        )

        job = self.books_data["OT-20_Job.json"]["chapters"]
        self.assertIs(job["1"]["1"].get("paragraph_start"), True)
        self.assertTrue(all("poetry" not in v for v in job["1"].values()))
        self.assertTrue(all("poetry" not in v for v in job["2"].values()))
        self.assertTrue(all(v.get("poetry") is True for v in job["3"].values()))
        self.assertIs(job["3"]["1"].get("stanza_start"), True)
        self.assertEqual(
            [int(k) for k, v in job["3"].items() if v.get("stanza_start") is True],
            [1, 11, 20],
        )
        for v_i in range(1, 7):
            self.assertIs(job["42"][str(v_i)].get("poetry"), True)
            self.assertNotIn("paragraph_start", job["42"][str(v_i)])
        self.assertIs(job["42"]["7"].get("paragraph_start"), True)
        for v_i in range(7, 17):
            self.assertNotIn("poetry", job["42"][str(v_i)])

        # Sirach & Lamentations prologues are prose; chapters are poetic
        sir = self.books_data["OT-26_Sirach.json"]["chapters"]
        self.assertIs(sir["P"]["1"].get("paragraph_start"), True)
        self.assertNotIn("poetry", sir["P"]["1"])
        self.assertIs(sir["1"]["1"].get("poetry"), True)
        self.assertIs(sir["1"]["1"].get("stanza_start"), True)

        lam = self.books_data["OT-29_Lamentations.json"]["chapters"]
        self.assertIs(lam["P"]["1"].get("paragraph_start"), True)
        self.assertNotIn("poetry", lam["P"]["1"])
        self.assertEqual(
            sorted(int(k) for k, v in lam["3"].items() if v.get("stanza_start") is True),
            [1 + 3 * i for i in range(22)],
        )

        # Long prose chapters have multiple deterministic paragraph_start breaks
        for fname, ch_str, min_paras in (
            ("OT-01_Genesis.json", "1", 5),
            ("NT-04_John.json", "6", 6),
            ("OT-17_Tobit.json", "1", 3),
            ("OT-45_1-Maccabees.json", "1", 5),
        ):
            ch_map = self.books_data[fname]["chapters"][ch_str]
            self.assertIs(ch_map["1"].get("paragraph_start"), True)
            para_cnt = sum(1 for v in ch_map.values() if v.get("paragraph_start") is True)
            self.assertGreaterEqual(
                para_cnt,
                min_paras,
                f"Expected >= {min_paras} paragraphs in {fname} ch {ch_str}, got {para_cnt}",
            )


if __name__ == "__main__":
    unittest.main()
