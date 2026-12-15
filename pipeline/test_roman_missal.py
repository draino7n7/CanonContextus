#!/usr/bin/env python3
"""Unit and integration tests for Roman Missal hOCR parser and Issue #38 ingestion."""

from __future__ import annotations

import gzip
import json
import sys
import tempfile
import unittest
from pathlib import Path

PIPELINE_DIR = Path(__file__).resolve().parent
REPO_ROOT = PIPELINE_DIR.parent
if str(PIPELINE_DIR) not in sys.path:
    sys.path.insert(0, str(PIPELINE_DIR))

import ingest_roman_missal  # noqa: E402
import missal_hocr  # noqa: E402
import missal_repairs  # noqa: E402


def _make_synthetic_hocr(body_inner: str, *, width: int = 1500, height: int = 2400) -> str:
    """Wrap one synthetic page element in minimal valid XHTML hOCR markup."""
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<html xmlns="http://www.w3.org/1999/xhtml">\n'
        "<body>\n"
        f'<div class="ocr_page" id="page_1" title="bbox 0 0 {width} {height}; ppageno 0">\n'
        f"{body_inner}\n"
        "</div>\n"
        "</body>\n"
        "</html>\n"
    )


def _line_span(
    line_id: str,
    y0: int,
    y1: int,
    words: list[tuple[int, int, str]],
) -> str:
    """Build one hOCR `ocr_line` span containing `ocrx_word` children."""
    lx0 = min(w[0] for w in words)
    lx1 = max(w[1] for w in words)
    word_html = " ".join(
        f'<span class="ocrx_word" id="w_{line_id}_{idx}" title="bbox {x0} {y0} {x1} {y1}">{txt}</span>'
        for idx, (x0, x1, txt) in enumerate(words)
    )
    return (
        f'<span class="ocr_line" id="{line_id}" '
        f'title="bbox {lx0} {y0} {lx1} {y1}; baseline 0 -4; x_size 34">\n'
        f"  {word_html}\n"
        f"</span>"
    )


class TestMissalHocrEngine(unittest.TestCase):
    """Test geometric two-column bbox parsing, glyph spacing, dehyphenation, and provenance."""

    def test_glyph_cinfo_word_bounding_box_ignores_trailing_space_slot(self) -> None:
        html = _make_synthetic_hocr(
            '<span class="ocr_line" id="line_1" title="bbox 100 300 1300 340; x_size 32">'
            '<span class="ocrx_word" id="w1" title="bbox 100 300 400 340">'
            '<span class="ocrx_cinfo" title="x_bboxes 100 300 130 340">O</span>'
            '<span class="ocrx_cinfo" title="x_bboxes 132 300 165 340">r</span>'
            '<span class="ocrx_cinfo" title="x_bboxes 167 300 198 340">a</span>'
            "</span>"
            '<span class="ocrx_word" id="w2" title="bbox 790 300 1100 340">Pray</span>'
            "</span>"
        )
        _, _, lines = missal_hocr.extract_page_lines(html, strip_headers=False)
        self.assertEqual(len(lines), 1)
        # First word x1 is clipped tightly to glyph 'a' (198) rather than inflated word bbox (400).
        self.assertEqual(lines[0].words[0].x1, 198)
        self.assertEqual(lines[0].words[1].x0, 790)

    def test_strip_headers_preserves_high_body_prose_and_removes_titles(self) -> None:
        header_line = _line_span("hdr", 95, 130, [(580, 710, "THE"), (720, 890, "CANON")])
        high_body = _line_span(
            "body1",
            122,
            158,
            [
                (120, 220, "Jube,"),
                (235, 360, "Domine,"),
                (375, 580, "benedicere."),
                (790, 960, "Vouchsafe"),
                (970, 1020, "to"),
                (1030, 1140, "bless"),
                (1150, 1210, "me."),
            ],
        )
        footer_sig = _line_span("sig", 2290, 2325, [(200, 245, "B2")])
        html = _make_synthetic_hocr(f"{header_line}\n{high_body}\n{footer_sig}")
        _, _, kept = missal_hocr.extract_page_lines(html, strip_headers=True)
        texts = [ln.text for ln in kept]
        self.assertEqual(len(texts), 1)
        self.assertIn("benedicere.", texts[0])

    def test_two_column_parser_separates_headings_full_rubrics_and_bilingual_columns(self) -> None:
        heading = _line_span("h1", 220, 260, [(520, 620, "AT"), (635, 730, "THE"), (745, 930, "GOSPEL.")])
        rubric = _line_span(
            "r1",
            290,
            325,
            [(140, 250, "The"), (265, 390, "Priest"), (405, 560, "bowing"), (575, 720, "down,"), (735, 860, "says:")],
        )
        row1 = _line_span(
            "b1",
            370,
            405,
            [
                (120, 230, "Dominus"),
                (245, 390, "vobiscum:"),
                (405, 450, "et"),
                (465, 550, "cum"),
                (565, 680, "spiritu"),
                (790, 860, "The"),
                (875, 965, "Lord"),
                (980, 1030, "be"),
                (1045, 1135, "with"),
                (1150, 1245, "you:"),
            ],
        )
        row2 = _line_span(
            "b2",
            415,
            450,
            [
                (120, 210, "tuo."),
                (225, 330, "Amen."),
                (790, 880, "and"),
                (895, 985, "with"),
                (1000, 1080, "thy"),
                (1095, 1215, "spirit."),
            ],
        )
        html = _make_synthetic_hocr(f"{heading}\n{rubric}\n{row1}\n{row2}")
        _, _, gutter, zones = missal_hocr.parse_two_column_page(html)
        self.assertGreater(gutter, 680.0)
        self.assertLess(gutter, 800.0)
        full_zones = [z for z in zones if z.kind == "full"]
        col_zones = [z for z in zones if z.kind == "2col"]
        self.assertTrue(any("AT THE GOSPEL." in " ".join(l.full_text for l in z.full_lines) for z in full_zones))
        self.assertEqual(len(col_zones), 1)
        left_joined = missal_hocr.dehyphenate_lines(col_zones[0].left_lines)
        right_joined = missal_hocr.dehyphenate_lines(col_zones[0].right_lines)
        self.assertIn("Dominus vobiscum", left_joined)
        self.assertNotIn("The Lord", left_joined)
        self.assertIn("The Lord be with you", right_joined)
        self.assertNotIn("Dominus", right_joined)

    def test_dehyphenate_preserves_compounds_and_joins_line_breaks(self) -> None:
        text = missal_hocr.dehyphenate_lines(
            [
                "blessed Mary ever-",
                "virgin in the sacri-",
                "fice during Easter-",
                "time.",
            ]
        )
        self.assertEqual(text, "blessed Mary ever-virgin in the sacrifice during Easter-time.")

    def test_extract_calendar_half_columns_splits_left_and_right_months(self) -> None:
        cal_line = _line_span(
            "c1",
            400,
            435,
            [
                (120, 145, "a"),
                (155, 185, "1"),
                (220, 420, "Circumcision,"),
                (435, 485, "d2."),
                (790, 815, "f"),
                (825, 860, "1"),
                (895, 1085, "Remigius"),
                (1100, 1170, "BC."),
            ],
        )
        html = _make_synthetic_hocr(cal_line)
        rows = missal_hocr.extract_calendar_half_columns(html)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["left_day"], "a 1")
        self.assertIn("Circumcision", rows[0]["left_feast"])
        self.assertEqual(rows[0]["right_day"], "f 1")
        self.assertIn("Remigius", rows[0]["right_feast"])

    def test_verify_pre1931_source_header_accepts_westminster_and_rejects_post1930_or_ccel(self) -> None:
        def _page_from_words(line_id: str, tokens: list[str]) -> str:
            word_tuples = [(100 + i * 90, 175 + i * 90, tok) for i, tok in enumerate(tokens)]
            return _make_synthetic_hocr(_line_span(line_id, 300, 340, word_tuples))

        valid_pages = [
            _page_from_words("v1", ["THE", "ROMAN", "MISSAL", "POPE", "PIUS", "X."]),
            _page_from_words(
                "v2",
                [
                    "Decree",
                    "of",
                    "October",
                    "28,",
                    "1913",
                    "Nihil",
                    "Obstat:",
                    "F.",
                    "Thos.",
                    "Bergh,",
                    "O.S.B.",
                    "Imprimatur:",
                    "Edm.",
                    "Canonicus",
                    "Surmont,",
                    "Vicarius",
                    "Generalis.",
                ],
            ),
        ]
        meta = missal_hocr.verify_pre1931_source_header(valid_pages)
        self.assertIn("F. Thos. Bergh, O.S.B.", meta["nihil_obstat"])
        self.assertIn("Surmont", meta["imprimatur"])

        with self.assertRaises(ValueError):
            missal_hocr.verify_pre1931_source_header(
                [_page_from_words("r1", ["The", "Roman", "Missal", "Copyright", "1973", "ICEL"])]
            )

        with self.assertRaises(ValueError):
            missal_hocr.verify_pre1931_source_header(
                [
                    valid_pages[0],
                    valid_pages[1],
                    _make_synthetic_hocr("<ThML>Christian Classics Ethereal Library</ThML>"),
                ]
            )


class TestIngestCliAndRegistry(unittest.TestCase):
    """Test extensible DIVISION_INGESTERS contract and offline cache error handling."""

    def test_division_ingesters_registry_contains_intro_and_ordo(self) -> None:
        self.assertIn("intro", ingest_roman_missal.DIVISION_INGESTERS)
        self.assertIn("ordo", ingest_roman_missal.DIVISION_INGESTERS)

    def test_skip_download_fails_loudly_when_source_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            with self.assertRaises(FileNotFoundError):
                ingest_roman_missal.resolve_or_download_source(
                    tmp_root,
                    source_dir=tmp_root / "missing-src",
                    cache_dir=tmp_root / "empty-cache",
                    skip_download=True,
                )

    def test_parse_hocr_pages_reads_gzipped_stream(self) -> None:
        sample = _make_synthetic_hocr(_line_span("x1", 200, 240, [(200, 400, "OREMUS")]))
        with tempfile.TemporaryDirectory() as tmp:
            gz_path = Path(tmp) / "sample_chocr.html.gz"
            gz_path.write_bytes(gzip.compress(sample.encode("utf-8")))
            pages = missal_hocr.parse_hocr_pages(gz_path)
            self.assertEqual(len(pages), 1)
            self.assertIn("OREMUS", pages[0])


class TestRomanMissalCorpusOutput(unittest.TestCase):
    """Verify live ingested Roman Missal data files in `corpus/` for schema, cleanliness, and Vulgate citations."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.corpus_dir = REPO_ROOT / "corpus"
        cls.work_dir = cls.corpus_dir / "works" / "roman-missal"
        cls.catalog = json.loads((cls.corpus_dir / "catalog.json").read_text(encoding="utf-8"))
        cls.manifest = json.loads((cls.work_dir / "manifest.json").read_text(encoding="utf-8"))
        cls.intro = json.loads((cls.work_dir / "00_Introductory-and-Calendar.json").read_text(encoding="utf-8"))
        cls.ordo = json.loads((cls.work_dir / "01_Ordinary-of-the-Mass.json").read_text(encoding="utf-8"))

    def test_catalog_and_manifest_metadata(self) -> None:
        entries = [w for w in self.catalog["works"] if w["work"] == "roman-missal"]
        self.assertEqual(len(entries), 1)
        entry = entries[0]
        self.assertEqual(entry["work_title"], "The Roman Missal (1913/1920 Westminster Edition)")
        self.assertEqual(entry["text_status"], "public_domain")
        self.assertEqual(entry["language"], "la-en")
        self.assertEqual(entry["citation_scheme"], "vulgate")

        self.assertEqual(self.manifest["work_title"], entry["work_title"])
        self.assertEqual(self.manifest["division_count"], 2)
        self.assertEqual(self.manifest["mass_count"], 12)
        self.assertEqual(self.manifest["node_count"], 78)
        self.assertEqual(
            self.manifest["files"],
            ["00_Introductory-and-Calendar.json", "01_Ordinary-of-the-Mass.json"],
        )

    def test_intro_and_calendar_completeness(self) -> None:
        mass_ids = [m["mass_id"] for m in self.intro["mass_index"]]
        self.assertEqual(
            mass_ids,
            [
                "intro.front_matter",
                "intro.notes_and_directions",
                "intro.precedence_and_occurrence",
                "intro.movable_feasts",
                "intro.general_calendar",
            ],
        )
        nodes_by_id = {n["id"]: n for n in self.intro["nodes"]}
        self.assertEqual(len(nodes_by_id), 31)
        # All 11 Notes & Directions sections present.
        note_nodes = [nid for nid in nodes_by_id if nid.startswith("roman-missal:intro.notes.note_")]
        self.assertEqual(len(note_nodes), 11)
        # Precedence & 14x10 Clashing Table present.
        clashing = nodes_by_id["roman-missal:intro.precedence.clashing_table_and_key"]
        for label, _ in missal_repairs.CLASHING_TABLE_ROWS:
            self.assertIn(label, clashing["text"])
        # Archival scan disclosure for missing pp. xviii-xix (1911-1940 table).
        movable = nodes_by_id["roman-missal:intro.movable_feasts.computation_and_archival_note"]
        self.assertIn("pp. xviii-xix", movable["notes"][0])
        # All 12 calendar months + Regional appendices directory present.
        cal_nodes = [nid for nid in nodes_by_id if nid.startswith("roman-missal:intro.calendar.")]
        self.assertEqual(len(cal_nodes), 13)

    def test_ordinary_of_the_mass_bilingual_structure_and_citations(self) -> None:
        mass_ids = [m["mass_id"] for m in self.ordo["mass_index"]]
        self.assertEqual(
            mass_ids,
            [
                "ordo.asperges",
                "ordo.preparatory",
                "ordo.offertory",
                "ordo.prefaces",
                "ordo.canon",
                "ordo.communion",
                "ordo.concluding",
            ],
        )
        nodes_by_id = {n["id"]: n for n in self.ordo["nodes"]}
        self.assertEqual(len(nodes_by_id), 47)

        # Verify key bilingual Ordinary, 1919 Benedict XV Preface, and Canon nodes carry both languages.
        required_bilingual = (
            "roman-missal:ordo.asperges.01_asperges_me",
            "roman-missal:ordo.preparatory.01_prayers_at_foot_of_altar",
            "roman-missal:ordo.preparatory.04_gloria_in_excelsis",
            "roman-missal:ordo.preparatory.07_nicene_creed",
            "roman-missal:ordo.offertory.04_lavabo",
            "roman-missal:ordo.prefaces.01_trinity",
            "roman-missal:ordo.prefaces.12_st_joseph",
            "roman-missal:ordo.prefaces.13_requiem",
            "roman-missal:ordo.prefaces.14_sanctus",
            "roman-missal:ordo.canon.01_te_igitur_and_memento_living",
            "roman-missal:ordo.canon.04_consecration",
            "roman-missal:ordo.communion.01_pater_noster_libera_and_pax",
            "roman-missal:ordo.concluding.03_last_gospel",
        )
        for nid in required_bilingual:
            node = nodes_by_id[nid]
            self.assertTrue(node["text"].strip(), f"Empty text on {nid}")
            self.assertTrue(node.get("latin_text", "").strip(), f"Missing latin_text on {nid}")

        # Verify Additional Collects, Secrets, Post-Communions each extract all 13 numbered prayers.
        for add_id in (
            "roman-missal:ordo.preparatory.05_additional_collects",
            "roman-missal:ordo.offertory.06_additional_secrets",
            "roman-missal:ordo.concluding.01_ablutions_and_additional_postcommunions",
        ):
            txt = nodes_by_id[add_id]["text"]
            for num in range(1, 14):
                self.assertIn(f"{num}. {missal_repairs.ADDITIONAL_PRAYER_TITLES[num - 1]}:", txt)

        # Verify key Vulgate Scripture citations resolve cleanly to Douay-Rheims targets.
        foot_cits = {c["target"] for c in nodes_by_id["roman-missal:ordo.preparatory.01_prayers_at_foot_of_altar"].get("citations", [])}
        self.assertTrue(any(t.startswith("douay-rheims:Ps.42.") for t in foot_cits))
        sanctus_cits = {c["target"] for c in nodes_by_id["roman-missal:ordo.prefaces.14_sanctus"].get("citations", [])}
        self.assertTrue(any(t.startswith("douay-rheims:Isa.6.") for t in sanctus_cits))
        comm_cits = {c["target"] for c in nodes_by_id["roman-missal:ordo.communion.03_priests_and_laitys_communion"].get("citations", [])}
        self.assertTrue(any(t.startswith("douay-rheims:Matt.8.") for t in comm_cits))
        lastg_cits = {c["target"] for c in nodes_by_id["roman-missal:ordo.concluding.03_last_gospel"].get("citations", [])}
        self.assertTrue(any(t.startswith("douay-rheims:John.1.") for t in lastg_cits))

    def test_zero_em_dashes_or_unclean_ocr_characters_in_emitted_json(self) -> None:
        for payload in (self.intro, self.ordo):
            raw = json.dumps(payload, ensure_ascii=False)
            self.assertNotIn("\u2014", raw)
            self.assertNotIn("\u2013", raw)
            for node in payload["nodes"]:
                for fld in ("title", "text", "latin_text", "rubrics", "notes"):
                    val = node.get(fld)
                    strs = val if isinstance(val, list) else ([val] if isinstance(val, str) else [])
                    for s in strs:
                        for ch in ("<", ">", "\\", "\u2022", "\u00ab", "\u00bb"):
                            self.assertNotIn(ch, s, f"Unclean char {ch!r} in {node['id']} [{fld}]")


if __name__ == "__main__":
    unittest.main()
