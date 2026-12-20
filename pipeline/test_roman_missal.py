#!/usr/bin/env python3
"""Unit and integration tests for Roman Missal hOCR parser and ingestion (Issues #38, #39, #41, #42)."""

from __future__ import annotations

import gzip
import json
import re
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
import missal_sancti_spec  # noqa: E402
import missal_tempora_parser  # noqa: E402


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
        cls.tempora_early = json.loads(
            (cls.work_dir / "02_Proper-of-the-Season-Advent-to-Holy-Saturday.json").read_text(encoding="utf-8")
        )
        cls.tempora_late = json.loads(
            (cls.work_dir / "03_Proper-of-the-Season-Easter-to-Pentecost-24.json").read_text(encoding="utf-8")
        )
        cls.sancti = json.loads(
            (cls.work_dir / "04_Proper-of-the-Saints-Winter-Spring.json").read_text(encoding="utf-8")
        )
        cls.sancti_summer = json.loads(
            (cls.work_dir / "05_Proper-of-the-Saints-Summer-Autumn.json").read_text(encoding="utf-8")
        )
        cls.commune = json.loads((cls.work_dir / "06_Common-of-the-Saints.json").read_text(encoding="utf-8"))
        cls.votive = json.loads(
            (cls.work_dir / "07_Votive-Masses-and-Masses-for-the-Dead.json").read_text(encoding="utf-8")
        )

    def test_catalog_and_manifest_metadata(self) -> None:
        entries = [w for w in self.catalog["works"] if w["work"] == "roman-missal"]
        self.assertEqual(len(entries), 1)
        entry = entries[0]
        self.assertEqual(entry["work_title"], "The Roman Missal (1913/1920 Westminster Edition)")
        self.assertEqual(entry["text_status"], "public_domain")
        self.assertEqual(entry["language"], "la-en")
        self.assertEqual(entry["citation_scheme"], "vulgate")

        self.assertEqual(self.manifest["work_title"], entry["work_title"])
        self.assertEqual(self.manifest["division_count"], 8)
        self.assertEqual(self.manifest["mass_count"], 224 + 21 + 22 + 18 + 15 + 16 + 26 + 25 + 29 + 33 + 24 + 24 + 23)
        self.assertIn("https://archive.org/details/bwb_T5-CWQ-190", self.manifest["primary_sources"])
        self.assertEqual(self.manifest["node_count"], 2307 + len(self.sancti["nodes"]) + len(self.sancti_summer["nodes"]))
        self.assertEqual(entry["node_count"], self.manifest["node_count"])
        self.assertEqual(entry["division_count"], 8)
        self.assertEqual(
            self.manifest["citation_count"],
            sum(
                len(n.get("citations", []))
                for payload in (
                    self.intro, self.ordo, self.tempora_early, self.tempora_late, self.sancti, self.sancti_summer, self.commune, self.votive
                )
                for n in payload["nodes"]
            ),
        )
        self.assertEqual(
            self.manifest["files"],
            [
                "00_Introductory-and-Calendar.json",
                "01_Ordinary-of-the-Mass.json",
                "02_Proper-of-the-Season-Advent-to-Holy-Saturday.json",
                "03_Proper-of-the-Season-Easter-to-Pentecost-24.json",
                "04_Proper-of-the-Saints-Winter-Spring.json",
                "05_Proper-of-the-Saints-Summer-Autumn.json",
                "06_Common-of-the-Saints.json",
                "07_Votive-Masses-and-Masses-for-the-Dead.json",
            ],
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

    def test_proper_of_the_season_temporal_cycle_and_metadata(self) -> None:
        self.assertEqual(self.tempora_early["division"], "tempora")
        self.assertEqual(self.tempora_late["division"], "tempora")

        early_masses = [m["id"] for m in self.tempora_early["mass_index"]]
        late_masses = [m["id"] for m in self.tempora_late["mass_index"]]
        self.assertEqual(len(early_masses), 90)
        self.assertEqual(early_masses[0], "advent_1")
        self.assertEqual(early_masses[-1], "holy_saturday")
        self.assertEqual(len(late_masses), 56)
        self.assertEqual(late_masses[0], "easter_sunday")
        self.assertEqual(late_masses[-1], "pentecost_24")

        self.assertEqual(len(self.tempora_early["nodes"]), 944)
        self.assertEqual(len(self.tempora_late["nodes"]), 587)

        all_nodes = {
            n["id"]: n
            for payload in (self.intro, self.ordo, self.tempora_early, self.tempora_late)
            for n in payload["nodes"]
        }

        # Verify chant latin_incipit metadata across Advent, Passiontide, Easter, and Corpus Christi.
        self.assertEqual(all_nodes["roman-missal:advent_1.introit"].get("latin_incipit"), "Ad te levavi animam")
        self.assertEqual(
            all_nodes["roman-missal:lent_4_sunday.introit"].get("latin_incipit"),
            "LAETARE Jerusalem et conventum",
        )
        self.assertEqual(all_nodes["roman-missal:easter_sunday.introit"].get("latin_incipit"), "RESURREXI et adhuc tecum")
        self.assertEqual(
            all_nodes["roman-missal:corpus_christi.introit"].get("latin_incipit"),
            "CIBAVIT eos ex adipe",
        )

        # Verify liturgical_rank and roman_station metadata on mass_index entries.
        early_meta = {m["id"]: m for m in self.tempora_early["mass_index"]}
        late_meta = {m["id"]: m for m in self.tempora_late["mass_index"]}
        self.assertEqual(early_meta["advent_1"]["liturgical_rank"], "Semidouble Sunday of the 1st Class")
        self.assertEqual(early_meta["advent_1"]["roman_station"], "St. Mary Major's")
        self.assertEqual(late_meta["easter_sunday"]["liturgical_rank"], "Double of the 1st Class")
        self.assertEqual(late_meta["easter_sunday"]["roman_station"], "St. Mary Major's")

        # Verify bilingual Sequences and Passiontide hymns carry poetry=True and stanza_start=True.
        for nid in (
            "roman-missal:easter_sunday.sequence_01",
            "roman-missal:pentecost.sequence_01",
            "roman-missal:corpus_christi.sequence_01",
            "roman-missal:good_friday.crux_fidelis_01",
            "roman-missal:good_friday.adoration_hymn_02",
        ):
            nd = all_nodes[nid]
            self.assertIs(nd.get("poetry"), True, nid)
            self.assertIs(nd.get("stanza_start"), True, nid)
            self.assertTrue(nd.get("latin_text", "").strip(), nid)
            self.assertTrue(nd.get("text", "").strip(), nid)

        # Verify every internal roman-missal citation target exists and covers seasonal Prefaces.
        internal_targets = set()
        for payload in (self.tempora_early, self.tempora_late):
            for nd in payload["nodes"]:
                for cit in nd.get("citations", []):
                    tgt = cit["target"]
                    if tgt.startswith("roman-missal:"):
                        self.assertIn(tgt, all_nodes, f"Broken internal citation from {nd['id']}")
                        internal_targets.add(tgt)
        for preface_id in (
            "roman-missal:ordo.prefaces.05_lent",
            "roman-missal:ordo.prefaces.06_holy_cross",
            "roman-missal:ordo.prefaces.07_easter",
            "roman-missal:ordo.prefaces.08_ascension",
            "roman-missal:ordo.prefaces.09_pentecost",
        ):
            self.assertIn(preface_id, internal_targets)

        # Verify Vulgate Scripture citations resolve cleanly to Douay-Rheims targets.
        adv1_gospel_targets = {
            c["target"] for c in all_nodes["roman-missal:advent_1.gospel"].get("citations", [])
        }
        self.assertTrue(any(t.startswith("douay-rheims:Luke.21.") for t in adv1_gospel_targets))

    def test_temporal_structural_completeness_and_no_embedded_headers(self) -> None:
        short_rubric_stubs = {
            "christmas_octave_mass",
            "octave_st_stephen",
            "octave_st_john",
            "octave_holy_innocents",
            "epiphany_vigil",
            "lent_3_friday_five_wounds",
            "lent_4_friday_precious_blood",
            "passion_friday_seven_sorrows",
            "ascension_vigil",
            "corpus_christi_octave",
        }
        cross_ref_or_special_masses = {
            "epiphany_octave",
            "epiphany_4",
            "epiphany_5",
            "epiphany_6",
            "ash_saturday",
            "lent_1_friday_spear_and_nails",
            "passion_saturday",
            "pentecost_thursday",
            "good_friday",
            "christmastide_prayers",
        }
        nodes_by_mass: dict[str, list[dict]] = {}
        parts_by_mass: dict[str, set[str]] = {}
        for payload in (self.tempora_early, self.tempora_late):
            for nd in payload["nodes"]:
                mid = nd["mass_id"]
                nodes_by_mass.setdefault(mid, []).append(nd)
                pk = re.sub(r"_\d+$", "", nd["id"].split(".")[-1])
                parts_by_mass.setdefault(mid, set()).add(pk)

                # Zero duplicate citation targets on any node.
                cits = nd.get("citations", [])
                tgts = [c["target"] for c in cits]
                self.assertEqual(len(tgts), len(set(tgts)), f"Duplicate citation targets on {nd['id']}: {tgts}")

                # Zero real unsplit embedded liturgical headers mid-prose.
                txt = (nd.get("text") or "").strip()
                split_hit = missal_tempora_parser._detect_embedded_split(txt, source_id=nd["id"])
                if split_hit:
                    frag = txt[split_hit[0] : split_hit[0] + 100]
                    self.assertRegex(
                        frag,
                        r"(?i)\b(?:as\s+on|as\s+in|page\s+\d+|p\.\s*\d+|always\s+taken\s+from|vary\s+each\s+Sunday)\b",
                        f"Unsplit embedded header in {nd['id']}: {frag!r}",
                    )

                # Every non-poetry, non-intro Temporal node ends cleanly with terminal punctuation.
                if txt and not nd.get("poetry") and pk != "intro":
                    self.assertRegex(
                        txt,
                        r"[.!?:)\"'\u201d\u2019]$",
                        f"Truncated ending in {nd['id']}: {txt[-60:]!r}",
                    )

        self.assertEqual(len(parts_by_mass), 146)
        for mid, parts in parts_by_mass.items():
            if mid in short_rubric_stubs:
                self.assertLessEqual(len(nodes_by_mass[mid]), 2, f"{mid} expected <=2 stub nodes")
                continue
            if mid in cross_ref_or_special_masses:
                continue
            self.assertIn("introit", parts, f"{mid} missing introit")
            self.assertTrue(parts & {"collect", "prayer"}, f"{mid} missing collect/prayer")
            self.assertTrue(parts & {"epistle", "lesson", "prophecy"}, f"{mid} missing reading")
            self.assertTrue(parts & {"gospel", "passion"}, f"{mid} missing gospel/passion")
            if mid != "holy_saturday":
                self.assertIn("offertory", parts, f"{mid} missing offertory")
            self.assertIn("secret", parts, f"{mid} missing secret")
            self.assertIn("communion", parts, f"{mid} missing communion")
            self.assertIn("postcommunion", parts, f"{mid} missing postcommunion")

        # Verify special-structure liturgies retain their full authentic parts.
        self.assertTrue(
            {"prophecy", "lesson", "passion", "solemn_prayers", "adoration_of_the_cross", "mass_of_the_presanctified"}
            <= parts_by_mass["good_friday"]
        )
        self.assertTrue({"collect", "secret", "postcommunion"} <= parts_by_mass["christmastide_prayers"])

    def test_issue_39_spot_check_masses_and_scripture_targets(self) -> None:
        all_nodes = {
            n["id"]: n
            for payload in (self.tempora_early, self.tempora_late)
            for n in payload["nodes"]
        }

        def dr_targets(local_id: str) -> set[str]:
            return {
                c["target"]
                for c in all_nodes[f"roman-missal:{local_id}"].get("citations", [])
                if c["target"].startswith("douay-rheims:")
            }

        core_parts = (
            "introit",
            "collect",
            "gradual",
            "gospel",
            "offertory",
            "secret",
            "communion",
            "postcommunion",
        )
        for mid in (
            "advent_1",
            "christmas_midnight",
            "christmas_dawn",
            "christmas_day",
            "epiphany",
            "passion_sunday",
            "palm_sunday",
            "easter_sunday",
            "ascension",
            "pentecost",
            "trinity_sunday",
            "corpus_christi",
            "sacred_heart_of_jesus",
            "pentecost_24",
        ):
            for part in core_parts:
                if mid == "pentecost" and part == "gradual":
                    continue
                self.assertIn(f"roman-missal:{mid}.{part}", all_nodes, f"{mid}.{part} missing")

        # Spot-check Douay-Rheims targets across Issue #39 key Masses and restored readings.
        expected_dr = {
            "advent_1.epistle": "douay-rheims:Rom.13.11",
            "advent_1.gospel": "douay-rheims:Luke.21.25",
            "christmas_midnight.epistle": "douay-rheims:Titus.2.11",
            "christmas_midnight.gospel": "douay-rheims:Luke.2.1",
            "christmas_day.epistle": "douay-rheims:Heb.1.1",
            "christmas_day.gospel": "douay-rheims:John.1.1",
            "holy_innocents.gospel": "douay-rheims:Matt.2.13",
            "epiphany_6.gospel": "douay-rheims:Matt.13.31",
            "lent_2_tuesday.lesson": "douay-rheims:1Kgs.17.8",
            "lent_3_saturday.lesson": "douay-rheims:Dan.13.1",
            "good_friday.prophecy_01": "douay-rheims:Hos.6.1",
            "palm_sunday.epistle": "douay-rheims:Phil.2.5",
            "palm_sunday.gospel": "douay-rheims:Matt.26.36",
            "easter_sunday.epistle": "douay-rheims:1Cor.5.7",
            "easter_sunday.gospel": "douay-rheims:Mark.16.1",
            "pentecost.lesson": "douay-rheims:Acts.2.1",
            "pentecost.gospel": "douay-rheims:John.14.23",
            "trinity_sunday.epistle": "douay-rheims:Rom.11.33",
            "trinity_sunday.gospel": "douay-rheims:Matt.28.18",
            "corpus_christi.epistle": "douay-rheims:1Cor.11.23",
            "corpus_christi.gospel": "douay-rheims:John.6.56",
            "pentecost_19.gospel": "douay-rheims:Matt.22.2",
            "pentecost_24.epistle": "douay-rheims:Col.1.9",
            "pentecost_24.gospel": "douay-rheims:Matt.24.15",
        }
        for local_id, tgt in expected_dr.items():
            self.assertIn(tgt, dr_targets(local_id), f"{local_id} missing expected target {tgt}")

        # Verify complete Sequences on Easter, Pentecost, and Corpus Christi + split parts.
        for i in range(1, 5):
            self.assertIn(f"roman-missal:easter_sunday.sequence_{i:02d}", all_nodes)
        self.assertIn("Victim", all_nodes["roman-missal:easter_sunday.sequence_01"]["text"])
        for i in range(1, 6):
            self.assertIn(f"roman-missal:pentecost.sequence_{i:02d}", all_nodes)
        for i in range(1, 14):
            self.assertIn(f"roman-missal:corpus_christi.sequence_{i:02d}", all_nodes)
        self.assertIn("Lauda", all_nodes["roman-missal:corpus_christi.sequence_01"]["latin_text"])
        self.assertEqual(all_nodes["roman-missal:pentecost_24.introit"]["latin_incipit"], "Dicit Dominus Ego cogito")

    def test_internal_missal_cross_references_exact_page_mapping(self) -> None:
        all_nodes = {
            n["id"]: n
            for payload in (self.tempora_early, self.tempora_late)
            for n in payload["nodes"]
        }
        for preface_id in ("roman-missal:easter_sunday.preface", "roman-missal:pentecost.preface"):
            tgts = {c["target"] for c in all_nodes[preface_id].get("citations", [])}
            self.assertIn("roman-missal:ordo.canon.02_communicantes", tgts)
            self.assertIn("roman-missal:ordo.canon.03_hanc_igitur_and_quam_oblationem", tgts)
            self.assertFalse(any("supplement" in t.lower() for t in tgts), tgts)

        p24_tgts = {c["target"] for c in all_nodes["roman-missal:pentecost_24.intro"].get("citations", [])}
        self.assertIn("roman-missal:intro.movable_feasts.computation_and_archival_note", p24_tgts)
        self.assertIn("roman-missal:pentecost_23.intro", p24_tgts)
        self.assertIn("roman-missal:epiphany_6.intro", p24_tgts)
        self.assertIn("roman-missal:epiphany_3.introit", p24_tgts)
        self.assertFalse(any("supplement" in t.lower() for t in p24_tgts), p24_tgts)

    def test_pr46_temporal_text_cleanups(self) -> None:
        all_nodes = {
            n["id"]: n
            for payload in (self.tempora_early, self.tempora_late)
            for n in payload["nodes"]
        }
        self.assertIn("the prayers of Thy people", all_nodes["roman-missal:easter_sunday.secret"]["text"])
        self.assertNotIn("prayers IV", all_nodes["roman-missal:easter_sunday.secret"]["text"])
        self.assertIn("the prayers of Thy people", all_nodes["roman-missal:lent_3_wednesday.secret"]["text"])
        self.assertNotIn("prayers It", all_nodes["roman-missal:lent_3_wednesday.secret"]["text"])
        self.assertIn(
            "The men of Ninive shall rise in judgment",
            all_nodes["roman-missal:lent_1_ember_wednesday.gospel"]["text"],
        )

    def test_issue_65_dropcap_bleed_and_page_ref_regressions(self) -> None:
        all_nodes = {
            n["id"]: n
            for payload in (
                self.intro,
                self.ordo,
                self.tempora_early,
                self.tempora_late,
                self.sancti,
                self.commune,
                self.votive,
            )
            for n in payload["nodes"]
        }
        # Ordinary thanksgiving drop-cap and inline bleed (IIIF L0077 / $78)
        thanksgiving = all_nodes["roman-missal:ordo.concluding.05_thanksgiving_after_mass"]["text"]
        self.assertIn("Ps. 150. O PRAISE the Lord in His holy places:", thanksgiving)
        self.assertNotIn("Lord V in", thanksgiving)

        # Advent, Christmas, Quinquagesima, Lent, and Easter drop-caps and inline bleed
        self.assertTrue(
            all_nodes["roman-missal:christmas_vigil.collect"]["text"].startswith(
                "O GOD, who gladdenest us with this yearly expectation"
            )
        )
        self.assertIn("by the prayers and offerings", all_nodes["roman-missal:advent_2.secret"]["text"])
        self.assertNotIn("tin D", all_nodes["roman-missal:advent_2.secret"]["text"])
        self.assertTrue(
            all_nodes["roman-missal:advent_ember_saturday.collect"]["text"].startswith(
                "O GOD, who to the Three Children didst render harmless the flames of fire:"
            )
        )
        self.assertTrue(
            all_nodes["roman-missal:quinquagesima.collect"]["text"].startswith(
                "DO Thou, we beseech Thee, O Lord, graciously hear our prayers;"
            )
        )
        self.assertIn("in Thy strength deliver me:", all_nodes["roman-missal:lent_4_monday.introit"]["text"])
        self.assertTrue(
            all_nodes["roman-missal:easter_sunday.collect"]["text"].startswith(
                "O GOD, Who on this day, through Thine Only-begotten Son,"
            )
        )
        self.assertIn("communion with Thee in this adorable Sacrament", all_nodes["roman-missal:pentecost_18.secret"]["text"])
        self.assertTrue(
            all_nodes["roman-missal:pentecost_18.secret"]["text"].startswith("O GOD, Who, by means of our communion with Thee")
        )
        self.assertIn("of Whose gift it cometh", all_nodes["roman-missal:pentecost_12.collect"]["text"])
        self.assertIn("Through &c. Other Collects, page 5.", all_nodes["roman-missal:pentecost_12.collect"]["text"])
        self.assertIn("haberet", all_nodes["roman-missal:sunday_within_christmas_octave.introit"]["latin_text"])
        self.assertIn("Dominus fortitudine", all_nodes["roman-missal:sunday_within_christmas_octave.introit"]["latin_text"])
        self.assertIn("things were in quiet silence", all_nodes["roman-missal:sunday_within_christmas_octave.introit"]["text"])

        # Common page 842 -> 342 repair resolves internal citation to commune.virgin_martyr_2.gospel
        virgin_gospel = all_nodes["roman-missal:commune.virgin_not_martyr_2.gospel"]
        self.assertEqual(virgin_gospel["text"], "Gospel: Matt. 13, page 342.")
        self.assertIn(
            "roman-missal:commune.virgin_martyr_2.gospel",
            {c["target"] for c in virgin_gospel.get("citations", [])},
        )
        self.assertIn("abound in us,", all_nodes["roman-missal:commune.one_martyr_bishop_2.epistle"]["text"])
        self.assertTrue(
            all_nodes["roman-missal:commune.many_martyrs_3.collect"]["text"].startswith(
                "O GOD, Who year by year gladdenest us"
            )
        )
        self.assertTrue(
            all_nodes["roman-missal:votive.requiem.collect_2_pope"]["text"].startswith(
                "O GOD, Who with ineffable providence"
            )
        )

    def test_commune_of_saints_completeness_and_canonical_formulars(self) -> None:
        self.assertEqual(self.commune["division"], "commune")
        self.assertEqual(len(self.commune["mass_index"]), 34)
        self.assertEqual(len(self.commune["nodes"]), 384)

        all_nodes = {
            n["id"]: n
            for payload in (
                self.intro,
                self.ordo,
                self.tempora_early,
                self.tempora_late,
                self.commune,
                self.votive,
            )
            for n in payload["nodes"]
        }

        expected_incipits = {
            "commune.bvm_advent": "RORATE coeli desuper et",
            "commune.bvm_pentecost_to_advent": "SALVE sancta Parens enixa",
            "commune.one_martyr_bishop_1": "STATUIT ei Dominus testamentum",
            "commune.one_martyr_bishop_2": "SACERDOTES Dei benedicite Dominum",
            "commune.confessor_bishop_1": "STATUIT ei Dominus testamentum",
            "commune.confessor_bishop_2": "SACERDOTES tui Domine induant",
            "commune.doctors": "IN medio Ecclesiae aperuit",
            "commune.confessor_not_bishop_1": "OS Justi meditabitur sapientiam",
            "commune.confessor_not_bishop_2": "JUSTUS ut palma florebit",
            "commune.abbots": "OS Justi meditabitur sapientiam",
            "commune.virgin_martyr_1": "LOQUEBAR de testimoniis tuis",
            "commune.virgin_martyr_2": "ME exspectaverunt peccatores ut",
            "commune.virgin_not_martyr_1": "DILEXISTI justitiam et odisti",
            "commune.virgin_not_martyr_2": "VULTUM tuum deprecabuntur omnes",
            "commune.holy_woman_not_martyr": "COGNOVI Domine quia aequitas",
            "commune.dedication_of_church": "TERRIBILIS est locus iste",
        }
        for mid, expected_inc in expected_incipits.items():
            introit = all_nodes[f"roman-missal:{mid}.introit"]
            self.assertEqual(introit.get("latin_incipit"), expected_inc, mid)
            self.assertTrue(introit.get("latin_text", "").strip(), mid)
            self.assertTrue(introit.get("text", "").strip(), mid)

        bvm_masses = {m["mass_id"] for m in self.commune["mass_index"]}
        self.assertTrue(
            {
                "commune.bvm_advent",
                "commune.bvm_christmas_to_candlemas",
                "commune.bvm_candlemas_to_easter",
                "commune.bvm_easter_to_pentecost",
                "commune.bvm_pentecost_to_advent",
            }
            <= bvm_masses
        )

        parts_by_mass: dict[str, set[str]] = {}
        for nd in self.commune["nodes"]:
            cits = nd.get("citations", [])
            tgts = [c["target"] for c in cits]
            self.assertEqual(len(tgts), len(set(tgts)), f"Duplicate citations on {nd['id']}")
            for tgt in tgts:
                if tgt.startswith("roman-missal:"):
                    self.assertIn(tgt, all_nodes, f"Broken internal citation from {nd['id']}")
            base_part = re.sub(r"_\d+$", "", nd["id"].split(".")[-1])
            parts_by_mass.setdefault(nd["mass_id"], set()).add(base_part)

        for mid in (
            "commune.bvm_advent",
            "commune.bvm_pentecost_to_advent",
            "commune.one_martyr_bishop_1",
            "commune.one_martyr_not_bishop_1",
            "commune.many_martyrs_1",
            "commune.confessor_bishop_1",
            "commune.doctors",
            "commune.confessor_not_bishop_1",
            "commune.abbots",
            "commune.virgin_martyr_1",
            "commune.virgin_not_martyr_1",
            "commune.holy_woman_not_martyr",
            "commune.dedication_of_church",
        ):
            parts = parts_by_mass[mid]
            for req in ("introit", "collect", "gospel", "offertory", "secret", "communion", "postcommunion"):
                self.assertIn(req, parts, f"{mid} missing {req}")
            self.assertTrue(parts & {"epistle", "lesson"}, f"{mid} missing reading")
            self.assertTrue(parts & {"gradual", "alleluia"}, f"{mid} missing gradual/alleluia")

        self.assertTrue(all(f"roman-missal:commune.many_martyrs_supplements.introit_{i}" in all_nodes for i in range(1, 6)))
        self.assertIn("roman-missal:commune.doctors.epistle_3", all_nodes)
        self.assertIn("roman-missal:commune.doctors.gradual_2", all_nodes)

    def test_votive_masses_and_masses_for_the_dead_completeness(self) -> None:
        self.assertEqual(self.votive["division"], "votive")
        self.assertEqual(len(self.votive["mass_index"]), 32)
        self.assertEqual(len(self.votive["nodes"]), 314)

        all_nodes = {
            n["id"]: n
            for payload in (
                self.intro,
                self.ordo,
                self.tempora_early,
                self.tempora_late,
                self.commune,
                self.votive,
            )
            for n in payload["nodes"]
        }

        votive_masses = {m["mass_id"] for m in self.votive["mass_index"]}
        for expected_mid in (
            "votive.general_rubrics",
            "votive.blessed_trinity",
            "votive.holy_ghost",
            "votive.blessed_sacrament",
            "votive.holy_cross",
            "votive.passion",
            "votive.saint_mary",
            "votive.immaculate_conception",
            "votive.sacred_heart",
            "votive.order_of_marriage",
            "votive.nuptial_mass",
            "votive.occasional_prayers",
            "votive.requiem",
            "votive.absolution_for_the_dead",
            "votive.all_souls_day",
        ):
            self.assertIn(expected_mid, votive_masses)

        for nd in self.votive["nodes"]:
            cits = nd.get("citations", [])
            tgts = [c["target"] for c in cits]
            self.assertEqual(len(tgts), len(set(tgts)), f"Duplicate citations on {nd['id']}")
            for tgt in tgts:
                if tgt.startswith("roman-missal:"):
                    self.assertIn(tgt, all_nodes, f"Broken internal citation from {nd['id']}")

        sacred_heart_cits = {c["target"] for c in all_nodes["roman-missal:votive.sacred_heart.intro"].get("citations", [])}
        self.assertIn("roman-missal:sacred_heart_of_jesus.intro", sacred_heart_cits)

        self.assertEqual(
            all_nodes["roman-missal:votive.nuptial_mass.introit"].get("latin_incipit"),
            "DEUS Israel conjungat vos",
        )
        for p in ("collect", "epistle", "gradual", "gospel", "offertory", "secret", "nuptial_blessing", "communion", "postcommunion", "solemn_blessing"):
            self.assertIn(f"roman-missal:votive.nuptial_mass.{p}", all_nodes)

        for idx in range(1, 11):
            for p in ("collect", "secret", "postcommunion"):
                self.assertIn(f"roman-missal:votive.occasional_prayers.prayer_{idx:02d}_{p}", all_nodes)

        # Verify Requiem Mass + Dies irae 19 stanzas + post-Sequence Gospels/Offertory/Secrets/Communion/Post-Communions.
        self.assertEqual(
            all_nodes["roman-missal:votive.requiem.introit"].get("latin_incipit"),
            "REQUIEM aeternam dona eis",
        )
        for i in range(1, 20):
            seq = all_nodes[f"roman-missal:votive.requiem.sequence_{i:02d}"]
            self.assertIs(seq.get("poetry"), True)
            self.assertIs(seq.get("stanza_start"), True)
            self.assertTrue(seq.get("latin_text", "").strip())
            self.assertTrue(seq.get("text", "").strip())
        for part in (
            "epistle_1",
            "epistle_2",
            "lesson_3",
            "lesson_4",
            "gradual",
            "tract",
            "gospel_1",
            "gospel_2",
            "gospel_3",
            "gospel_4",
            "offertory",
            "preface",
            "communion",
            "dismissal_rubric",
        ):
            self.assertIn(f"roman-missal:votive.requiem.{part}", all_nodes)
        for suffix in ("1", "3", "4", "5", "6a", "6b", "6c", "7", "8", "9"):
            for p in ("collect", "secret", "postcommunion"):
                self.assertIn(f"roman-missal:votive.requiem.{p}_{suffix}", all_nodes)
        for req_id in (
            "roman-missal:votive.requiem.collect_2_pope",
            "roman-missal:votive.requiem.collect_2_clergy",
            "roman-missal:votive.requiem.secret_2",
            "roman-missal:votive.requiem.postcommunion_2",
        ):
            self.assertIn(req_id, all_nodes)
        peace_cits = {c["target"] for c in all_nodes["roman-missal:votive.peace.postcommunion"].get("citations", [])}
        self.assertIn("roman-missal:ordo.concluding.01_ablutions_and_additional_postcommunions", peace_cits)
        self.assertEqual(
            all_nodes["roman-missal:votive.all_souls_day.third_readings"]["text"],
            "Epistle, No. 4, p. 556; Gospel, No. 4, p. 559.",
        )

        expected_requiem_dr = {
            "votive.requiem.epistle_1": "douay-rheims:1Cor.15.51",
            "votive.requiem.epistle_2": "douay-rheims:1Thess.4.12",
            "votive.requiem.lesson_3": "douay-rheims:2Macc.12.43",
            "votive.requiem.lesson_4": "douay-rheims:Rev.14.13",
            "votive.requiem.gospel_1": "douay-rheims:John.5.25",
            "votive.requiem.gospel_2": "douay-rheims:John.11.21",
            "votive.requiem.gospel_3": "douay-rheims:John.6.37",
            "votive.requiem.gospel_4": "douay-rheims:John.6.51",
        }
        for local_id, tgt in expected_requiem_dr.items():
            cits = {c["target"] for c in all_nodes[f"roman-missal:{local_id}"].get("citations", [])}
            self.assertIn(tgt, cits, f"{local_id} missing {tgt}")

        for abs_id in ("prayer_non_intres", "responsory_libera_me", "concluding_prayers", "anthem_in_paradisum"):
            self.assertIn(f"roman-missal:votive.absolution_for_the_dead.{abs_id}", all_nodes)
        for souls_id in ("intro", "second_collect", "second_readings", "third_collect", "third_postcommunion"):
            self.assertIn(f"roman-missal:votive.all_souls_day.{souls_id}", all_nodes)

    def _all_node_ids(self) -> set[str]:
        ids: set[str] = set()
        for payload in (
            self.intro, self.ordo, self.tempora_early, self.tempora_late, self.sancti, self.sancti_summer, self.commune, self.votive
        ):
            ids.update(n["id"] for n in payload["nodes"])
        return ids

    def test_sancti_slice_one_masses_dates_and_part_splitting(self) -> None:
        payload = self.sancti
        self.assertEqual(payload["division"], "sancti")
        self.assertEqual(payload["work"], "roman-missal")
        self.assertEqual(payload["work_title"], self.manifest["work_title"])
        expected = [s.mass_id for s in missal_sancti_spec.specs_for_slice(1)]
        expected += [s.mass_id for s in missal_sancti_spec.specs_for_slice(2)]
        expected += [s.mass_id for s in missal_sancti_spec.specs_for_slice(3)]
        expected += [s.mass_id for s in missal_sancti_spec.specs_for_slice(4)]
        self.assertEqual([m["mass_id"] for m in payload["mass_index"]], expected)
        self.assertEqual(len(expected), 21 + 22 + 18 + 15 + 16 + 26 + 25)
        self.assertEqual(len(set(expected)), len(expected))
        self.assertTrue(all(m["feast_date"][:2] in {"11", "12", "01", "02", "03", "04", "05", "06"} for m in payload["mass_index"]))

        by_mass: dict[str, list[dict]] = {}
        for node in payload["nodes"]:
            by_mass.setdefault(node["mass_id"], []).append(node)
        node_ids = {n["id"] for n in payload["nodes"]}
        for entry in payload["mass_index"]:
            self.assertRegex(entry["feast_date"], r"^\d{2}-\d{2}$")
            self.assertTrue(entry["mass_title"])
            self.assertTrue(entry.get("liturgical_rank"), entry["mass_id"])
            nodes = by_mass[entry["mass_id"]]
            self.assertEqual(entry["node_count"], len(nodes))
            self.assertIn(entry["start_node"], node_ids)
        # no Mass collapses into a catch-all node
        self.assertFalse([n["id"] for n in payload["nodes"] if n["id"].endswith(".intro")])

        immaculate = {n["id"].split(".")[-1]: n for n in by_mass["sancti.12_08_immaculate_conception"]}
        for part in (
            "introit", "collect", "lesson", "gradual", "gospel", "offertory", "secret", "communion", "postcommunion"
        ):
            self.assertIn(part, immaculate)
        dec8 = next(m for m in payload["mass_index"] if m["mass_id"] == "sancti.12_08_immaculate_conception")
        self.assertEqual(dec8["feast_date"], "12-08")
        self.assertEqual(dec8["liturgical_rank"], "Double of the 1st Class")
        self.assertTrue(immaculate["introit"]["latin_text"].startswith("GAUDENS gaudebo in Domino"))
        self.assertTrue(immaculate["introit"]["text"].startswith("REJOICING, I will rejoice"))
        self.assertEqual(immaculate["introit"]["latin_incipit"], "GAUDENS gaudebo in Domino")
        self.assertTrue(immaculate["gospel"]["text"].startswith("AT that time"))
        self.assertTrue(immaculate["collect"]["text"].startswith("O GOD, Who by the Virgin's Immaculate Conception"))
        self.assertEqual(immaculate["collect"]["rubrics"], ["Commemoration of Advent."])

    def test_sancti_january_slice_complete_and_split_into_parts(self) -> None:
        jan = [s.mass_id for s in missal_sancti_spec.specs_for_slice(2, ("01",))]
        self.assertEqual(len(jan), 22)
        self.assertEqual(len(missal_sancti_spec.specs_for_slice(2)), 40)
        by_mass: dict[str, list[dict]] = {}
        for node in self.sancti["nodes"]:
            by_mass.setdefault(node["mass_id"], []).append(node)
        for mass_id in jan:
            self.assertIn(mass_id, by_mass, mass_id)
            self.assertTrue(all(n["text"] for n in by_mass[mass_id]), mass_id)
        chair = {n["id"].split(".")[-1]: n for n in by_mass["sancti.01_18_st_peters_chair_at_rome"]}
        for part in ("introit", "collect", "epistle", "gradual", "tract", "gospel", "offertory", "secret", "communion", "postcommunion"):
            self.assertIn(part, chair)
        self.assertTrue(chair["introit"]["latin_text"].startswith("STATUIT ei Dominus"))
        self.assertIn("douay-rheims:1Pet.1.3", {t for c in chair["epistle"]["citations"] for t in c.get("targets", [])})
        paul = {n["id"].split(".")[-1]: n for n in by_mass["sancti.01_25_conversion_of_st_paul"]}
        self.assertIn("douay-rheims:Acts.9.1", {t for c in paul["epistle"]["citations"] for t in c.get("targets", [])})
        self.assertTrue(paul["introit"]["latin_text"].startswith("SCIO cui credidi"))

    def test_sancti_february_slice_complete_and_verified(self) -> None:
        feb = [s.mass_id for s in missal_sancti_spec.specs_for_slice(2, ("02",))]
        self.assertEqual(len(feb), 18)
        self.assertEqual(len(set(feb)), 18)
        emitted_ids = [m["mass_id"] for m in self.sancti["mass_index"] if m["feast_date"].startswith("02-")]
        self.assertEqual(emitted_ids, feb)

        by_mass: dict[str, list[dict]] = {}
        for node in self.sancti["nodes"]:
            by_mass.setdefault(node["mass_id"], []).append(node)
        for mass_id in feb:
            self.assertIn(mass_id, by_mass, mass_id)
            self.assertTrue(all(n["text"] for n in by_mass[mass_id]), mass_id)
            self.assertFalse([n["id"] for n in by_mass[mass_id] if n["id"].endswith(".intro")])

        # Feb. 2 Purification of the B.V. Mary (Candlemas)
        cand = {n["id"].split(".")[-1]: n for n in by_mass["sancti.02_02_purification_bvm"]}
        for part in (
            "blessing_intro",
            "blessing_prayer_01",
            "blessing_prayer_05",
            "distribution_antiphon",
            "distribution_canticle",
            "procession_prayer",
            "procession_antiphon_01",
            "procession_responsory",
            "introit",
            "collect",
            "lesson",
            "gradual",
            "tract",
            "gospel",
            "offertory",
            "secret",
            "preface",
            "communion",
            "postcommunion",
        ):
            self.assertIn(part, cand, part)
        self.assertTrue(cand["introit"]["latin_text"].startswith("SUSCEPIMUS, Deus"))
        self.assertIn("expend upon us", cand["secret"]["text"])
        self.assertIn("douay-rheims:Mal.3.1", {t for c in cand["lesson"]["citations"] for t in c.get("targets", [])})
        self.assertIn("douay-rheims:Luke.2.22", {t for c in cand["gospel"]["citations"] for t in c.get("targets", [])})
        self.assertIn("roman-missal:ordo.prefaces.03_nativity", {c["target"] for c in cand["preface"]["citations"]})

        # Feb. 24 St. Matthias the Apostle
        matthias = {n["id"].split(".")[-1]: n for n in by_mass["sancti.02_24_st_matthias"]}
        for part in ("introit", "collect", "lesson", "gradual", "gospel", "offertory", "secret", "preface", "communion", "postcommunion"):
            self.assertIn(part, matthias, part)
        self.assertIn("douay-rheims:Acts.1.15", {t for c in matthias["lesson"]["citations"] for t in c.get("targets", [])})
        self.assertIn("roman-missal:ordo.prefaces.11_apostles", {c["target"] for c in matthias["preface"]["citations"]})
        self.assertIn("607a", " ".join(matthias["introit"].get("notes", [])))
        self.assertIn("616a", " ".join(matthias["introit"].get("notes", [])))

        # Page-image-verified February references
        ignatius_g = next(n for n in by_mass["sancti.02_01_st_ignatius_of_antioch"] if n["id"].endswith(".gospel"))
        self.assertIn("page 496", ignatius_g["text"])
        ignatius_grad = next(n for n in by_mass["sancti.02_01_st_ignatius_of_antioch"] if n["id"].endswith(".gradual"))
        self.assertIn("legem Excelsi. Alleluia", ignatius_grad["latin_text"])
        titus_ref = next(n for n in by_mass["sancti.02_06_st_titus"] if n["id"].endswith(".mass_reference"))
        self.assertIn("page 323", titus_ref["text"])
        lourdes = next(n for n in by_mass["sancti.02_11_apparition_bvm_lourdes"] if n["id"].endswith(".mass_reference"))
        self.assertIn("Page 570c", lourdes["text"])
        chair_antioch = next(n for n in by_mass["sancti.02_22_st_peters_chair_at_antioch"] if n["id"].endswith(".mass_reference"))
        self.assertIn("roman-missal:sancti.01_18_st_peters_chair_at_rome.introit", {c["target"] for c in chair_antioch["citations"]})

        # PR #69 review + word-by-word JPEG audit regressions across February
        self.assertIn("and to praise Thee with their hymns:", cand["blessing_prayer_01"]["text"])
        self.assertIn("Afterwards the Candles", " ".join(cand["distribution_antiphon"].get("rubrics", [])))
        self.assertTrue(cand["procession_antiphon_02"]["latin_text"].endswith("ulnas suas."))
        self.assertIn("in lege Domini. Postquam", cand["procession_responsory"]["latin_text"])
        self.assertIn("Dei nostri, in monte", cand["introit"]["latin_text"])
        self.assertIn("in the substance of our flesh", cand["collect"]["text"])
        self.assertIn("and shall purify the sons of Levi,", cand["lesson"]["text"])
        self.assertNotIn("and he shall purify", cand["lesson"]["text"])
        self.assertIn("in the midst of Thy Temple", cand["gradual"]["text"])
        self.assertIn("in civitate Dei nostri", cand["gradual"]["latin_text"])
        self.assertIn("restored nature, both a present", cand["postcommunion"]["text"])
        self.assertIn(
            "grant unto Thy people so to follow",
            by_mass["sancti.02_04_st_andrew_corsini"][1]["text"],
        )
        agatha = {n["id"].split(".")[-1]: n for n in by_mass["sancti.02_05_st_agatha"]}
        self.assertIn("and redemption: that, as it is written,", agatha["epistle"]["text"])
        self.assertIn("Fluminis impetus laetificat civitatem Dei:", agatha["gradual"]["latin_text"])
        self.assertIn("city of God: the Most High", agatha["gradual"]["text"])
        self.assertIn("Allel., allel.", agatha["gradual"]["text"])
        self.assertIn("Who answering said to them,", agatha["gospel"]["text"])
        matha_c = next(n for n in by_mass["sancti.02_08_st_john_of_matha"] if n["id"].endswith(".collect"))
        self.assertIn("Order of the most Holy Trinity for the ransom of captives", matha_c["text"])
        schol_c = next(n for n in by_mass["sancti.02_10_st_scholastica"] if n["id"].endswith(".collect"))
        self.assertIn("under the appearance of a dove:", schol_c["text"])
        founders = {n["id"].split(".")[-1]: n for n in by_mass["sancti.02_12_seven_holy_founders"]}
        self.assertIn("for wisdom hath opened", founders["introit"]["text"])
        self.assertIn("Ps. Domine Dominus noster:", founders["introit"]["latin_text"])
        self.assertIn("as likewise to share in their joys.", founders["collect"]["text"])
        self.assertIn("Alleluia, alleluia. Their wisdom", founders["gradual"]["text"])
        self.assertIn("Alleluia, alleluia. Sapientiam ipsorum", founders["gradual"]["latin_text"])
        self.assertNotIn("Alleluia, alleluia. Alleluia, alleluia.", founders["gradual"]["latin_text"])
        self.assertIn("followed Thee: what, therefore, shall we have?", founders["gospel"]["text"])
        self.assertIn("Amen I say unto you,", founders["gospel"]["text"])
        self.assertIn("or lands, for my Name's sake,", founders["gospel"]["text"])
        self.assertIn(
            "by the intercession of Thy Saints, we may serve Thee with free minds, and be inflamed with the love of the most Sorrowing Virgin Mother of Thy Son.",
            founders["secret"]["text"],
        )
        self.assertIn("we beseech Thee, O Lord,", founders["postcommunion"]["text"])
        damian_c = next(n for n in by_mass["sancti.02_23_st_peter_damian"] if n["id"].endswith(".collect"))
        self.assertIn("to follow the teaching and example of blessed Peter", damian_c["text"])
        self.assertIn("And they gave them lots: and the lot fell upon Matthias,", matthias["lesson"]["text"])

    def test_sancti_march_slice_complete_and_verified(self) -> None:
        mar = [s.mass_id for s in missal_sancti_spec.specs_for_slice(3, ("03",))]
        self.assertEqual(len(mar), 15)
        self.assertEqual(len(set(mar)), 15)
        emitted_ids = [m["mass_id"] for m in self.sancti["mass_index"] if m["feast_date"].startswith("03-")]
        self.assertEqual(emitted_ids, mar)

        by_mass: dict[str, list[dict]] = {}
        for node in self.sancti["nodes"]:
            by_mass.setdefault(node["mass_id"], []).append(node)
        for mass_id in mar:
            self.assertIn(mass_id, by_mass, mass_id)
            self.assertTrue(all(n["text"] for n in by_mass[mass_id]), mass_id)
            self.assertFalse([n["id"] for n in by_mass[mass_id] if n["id"].endswith(".intro")])

        # Spec check: both St. Gabriel and St. Cyril stand on 03-18 in this pre-1921 Westminster printing.
        idx_map = {m["mass_id"]: m for m in self.sancti["mass_index"]}
        self.assertEqual(idx_map["sancti.03_18_st_gabriel"]["feast_date"], "03-18")
        self.assertEqual(idx_map["sancti.03_18_st_cyril_of_jerusalem"]["feast_date"], "03-18")

        # Mar. 19 St. Joseph, Spouse of the B.V. Mary
        joseph = {n["id"].split(".")[-1]: n for n in by_mass["sancti.03_19_st_joseph"]}
        for part in ("introit", "collect", "lesson", "alleluia", "gospel", "offertory", "secret", "communion", "postcommunion"):
            self.assertIn(part, joseph, part)
        self.assertTrue(joseph["introit"]["latin_text"].startswith("JUSTUS ut palma"))
        self.assertIn("Veritas mea", joseph["offertory"]["latin_text"])
        self.assertIn("exaltabitur", joseph["offertory"]["latin_text"])
        self.assertTrue(joseph["alleluia"]["text"].startswith("Alleluia, allel. The Lord loved him"))
        self.assertTrue(joseph["alleluia"]["latin_text"].startswith("Allel., allel. Amavit eum"))
        self.assertIn("Joseph, fili David", joseph["communion"]["latin_text"])
        self.assertIn("roman-missal:christmas_vigil.gospel", {c["target"] for c in joseph["gospel"]["citations"]})
        self.assertIn("roman-missal:commune.abbots.gradual", {c["target"] for c in joseph["gospel"]["citations"]})
        self.assertIn("Mar. 20", " ".join(joseph["introit"].get("notes", [])))
        self.assertIn("St. Cuthbert", " ".join(joseph["introit"].get("notes", [])))

        # Forward link activation from Jan. 23 Espousal B.V.M. to Mar. 19 St. Joseph
        espousal_ref = next(n for n in by_mass["sancti.01_23_espousal_bvm"] if n["id"].endswith(".mass_reference"))
        self.assertIn("roman-missal:sancti.03_19_st_joseph.collect", {c["target"] for c in espousal_ref["citations"]})

        # Mar. 25 Annunciation of the B.V. Mary
        ann = {n["id"].split(".")[-1]: n for n in by_mass["sancti.03_25_annunciation"]}
        for part in ("introit", "mass_reference", "gradual", "tract", "alleluia"):
            self.assertIn(part, ann, part)
        self.assertTrue(ann["introit"]["latin_text"].startswith("VULTUM tuum"))
        self.assertTrue(ann["introit"]["text"].startswith("THY countenance shall all"))
        self.assertIn("roman-missal:commune.bvm_advent.gradual", {c["target"] for c in ann["mass_reference"]["citations"]})
        self.assertIn("Propter veritatem et mansuetudinem et justitiam:", ann["gradual"]["latin_text"])
        self.assertIn("Adducentur in laetitia", ann["tract"]["latin_text"])
        self.assertLess(ann["alleluia"]["latin_text"].find("Ave Maria"), ann["alleluia"]["latin_text"].find("Virga Jesse"))

        # Scripture readings & cross-reference disambiguations across March
        gabriel_l = next(n for n in by_mass["sancti.03_18_st_gabriel"] if n["id"].endswith(".lesson"))
        self.assertIn("douay-rheims:Dan.9.21", {t for c in gabriel_l["citations"] for t in c.get("targets", [])})
        self.assertIn("to shew it unto thee", gabriel_l["text"])
        self.assertIn("and everlasting justice may be brought,", gabriel_l["text"])
        dam_g = next(n for n in by_mass["sancti.03_27_st_john_damascene"] if n["id"].endswith(".gospel"))
        self.assertIn("douay-rheims:Luke.6.6", {t for c in dam_g["citations"] for t in c.get("targets", [])})
        self.assertIn("and talked one with another,", dam_g["text"])
        cap_l = next(n for n in by_mass["sancti.03_28_st_john_of_capistran"] if n["id"].endswith(".lesson"))
        self.assertIn("douay-rheims:Wis.10", {c["target"] for c in cap_l["citations"]})
        cap_g = next(n for n in by_mass["sancti.03_28_st_john_of_capistran"] if n["id"].endswith(".gospel"))
        self.assertIn("douay-rheims:Luke.9.1", {t for c in cap_g["citations"] for t in c.get("targets", [])})
        self.assertIn("And He sent them", cap_g["text"])
        self.assertIn("And into whatsoever house ye shall enter, there abide, and depart not from thence.", cap_g["text"])
        self.assertIn("dust of your feet for a testimony", cap_g["text"])

        patrick = next(n for n in by_mass["sancti.03_17_st_patrick"] if n["id"].endswith(".mass_reference"))
        self.assertIn("roman-missal:commune.confessor_bishop_1.introit", {c["target"] for c in patrick["citations"]})
        aquinas = next(n for n in by_mass["sancti.03_07_st_thomas_aquinas"] if n["id"].endswith(".mass_reference"))
        self.assertIn("roman-missal:commune.doctors.introit", {c["target"] for c in aquinas["citations"]})
        casimir = next(n for n in by_mass["sancti.03_04_st_casimir"] if n["id"].endswith(".mass_reference"))
        self.assertIn("roman-missal:commune.confessor_not_bishop_1.introit", {c["target"] for c in casimir["citations"]})
        perpetua = next(n for n in by_mass["sancti.03_06_sts_perpetua_and_felicitas"] if n["id"].endswith(".mass_reference"))
        self.assertIn("roman-missal:commune.holy_woman_martyr_not_virgin.introit", {c["target"] for c in perpetua["citations"]})

    def test_sancti_april_and_slice3_complete_and_verified(self) -> None:
        apr = [s.mass_id for s in missal_sancti_spec.specs_for_slice(3, ("04",))]
        self.assertEqual(len(apr), 16)
        self.assertEqual(len(set(apr)), 16)
        emitted_apr = [m["mass_id"] for m in self.sancti["mass_index"] if m["feast_date"].startswith("04-")]
        self.assertEqual(emitted_apr, apr)

        slice3 = [s.mass_id for s in missal_sancti_spec.specs_for_slice(3)]
        self.assertEqual(len(slice3), 31)
        emitted_s3 = [
            m["mass_id"] for m in self.sancti["mass_index"]
            if m["feast_date"].startswith(("03-", "04-"))
        ]
        self.assertEqual(emitted_s3, slice3)

        by_mass: dict[str, list[dict]] = {}
        for node in self.sancti["nodes"]:
            by_mass.setdefault(node["mass_id"], []).append(node)
        for mass_id in apr:
            self.assertIn(mass_id, by_mass, mass_id)
            self.assertTrue(all(n["text"] for n in by_mass[mass_id]), mass_id)
            self.assertFalse([n["id"] for n in by_mass[mass_id] if n["id"].endswith(".intro")])

        idx_map = {m["mass_id"]: m for m in self.sancti["mass_index"]}
        self.assertEqual(idx_map["sancti.04_25_st_mark"]["roman_station"], "St. Peter's")
        self.assertEqual(idx_map["sancti.04_30_st_catherine_of_sienna"]["mass_title"], "St. Catherine of Sienna, Virgin")

        # Apr. 11 St. Leo I
        leo = {n["id"].split(".")[-1]: n for n in by_mass["sancti.04_11_st_leo_i"]}
        for part in ("introit", "collect", "lesson", "gospel", "offertory", "communion"):
            self.assertIn(part, leo, part)
        self.assertIn("roman-missal:commune.doctors.introit", {c["target"] for c in leo["introit"]["citations"]})
        self.assertIn("roman-missal:commune.confessor_bishop_2.collect", {c["target"] for c in leo["collect"]["citations"]})
        self.assertIn("roman-missal:commune.doctors.lesson_1", {c["target"] for c in leo["lesson"]["citations"]})
        self.assertIn("roman-missal:commune.doctors.gradual_1", {c["target"] for c in leo["lesson"]["citations"]})
        self.assertIn("roman-missal:commune.doctors.alleluia", {c["target"] for c in leo["lesson"]["citations"]})
        self.assertIn("douay-rheims:Matt.16", {c["target"] for c in leo["gospel"]["citations"]})
        self.assertIn("roman-missal:commune.confessor_bishop_1.offertory", {c["target"] for c in leo["offertory"]["citations"]})
        self.assertIn("roman-missal:commune.confessor_bishop_2.communion", {c["target"] for c in leo["communion"]["citations"]})

        # Apr. 23 St. George
        george = {n["id"].split(".")[-1]: n for n in by_mass["sancti.04_23_st_george"]}
        for part in ("mass_reference", "collect", "epistle", "secret", "postcommunion"):
            self.assertIn(part, george, part)
        self.assertIn("roman-missal:commune.one_martyr_easter.introit", {c["target"] for c in george["mass_reference"]["citations"]})
        self.assertIn("roman-missal:commune.one_martyr_not_bishop_2.epistle", {c["target"] for c in george["epistle"]["citations"]})
        self.assertIn("Octave of St. George", " ".join(george["postcommunion"].get("rubrics", [])))

        # Apr. 25 St. Mark the Evangelist ('The Greater Litanies')
        mark = {n["id"].split(".")[-1]: n for n in by_mass["sancti.04_25_st_mark"]}
        for part in ("mass_reference", "collect", "lesson", "gospel", "secret", "preface", "postcommunion"):
            self.assertIn(part, mark, part)
        mark_ref_tgts = {c["target"] for c in mark["mass_reference"]["citations"]}
        self.assertIn("roman-missal:rogation_days.intro", mark_ref_tgts)
        self.assertIn("roman-missal:commune.one_martyr_easter.introit", mark_ref_tgts)
        self.assertIn("roman-missal:commune.apostles.introit", mark_ref_tgts)
        self.assertIn("douay-rheims:Ezek.1", {c["target"] for c in mark["lesson"]["citations"]})
        self.assertIn("roman-missal:commune.apostles.lesson", {c["target"] for c in mark["lesson"]["citations"]})
        self.assertIn("douay-rheims:Luke.10", {c["target"] for c in mark["gospel"]["citations"]})
        self.assertIn("roman-missal:commune.apostles.gospel", {c["target"] for c in mark["gospel"]["citations"]})
        self.assertIn("roman-missal:ordo.prefaces.11_apostles", {c["target"] for c in mark["preface"]["citations"]})

        # Apr. 28 St. Paul of the Cross non-contiguous 1 Cor. 1:17-25, 30 (omitting vv. 26-29)
        paul_ep = next(n for n in by_mass["sancti.04_28_st_paul_of_the_cross"] if n["id"].endswith(".epistle"))
        ep_targets = {t for c in paul_ep["citations"] for t in c.get("targets", [])}
        self.assertIn("douay-rheims:1Cor.1.17", ep_targets)
        self.assertIn("douay-rheims:1Cor.1.25", ep_targets)
        self.assertIn("douay-rheims:1Cor.1.30", ep_targets)
        self.assertNotIn("douay-rheims:1Cor.1.26", ep_targets)
        self.assertNotIn("For see your vocation", paul_ep["text"])
        self.assertIn("stumbling-block", paul_ep["text"])
        self.assertIn("Feast of St. Justin, April 14", paul_ep["text"])

        # Apr. 14 St. Justin forward ref to Apr. 28, Apr. 17 to Easter 3 Gospel, Apr. 22 to Apoc. 19, Apr. 30 to Apr. 23
        justin_ep = next(n for n in by_mass["sancti.04_14_st_justin"] if n["id"].endswith(".epistle"))
        self.assertIn("roman-missal:sancti.04_28_st_paul_of_the_cross.epistle", {c["target"] for c in justin_ep["citations"]})
        anicetus = next(n for n in by_mass["sancti.04_17_st_anicetus"] if n["id"].endswith(".mass_reference"))
        self.assertIn("roman-missal:easter_3.gospel", {c["target"] for c in anicetus["citations"]})
        soter = next(n for n in by_mass["sancti.04_22_sts_soter_and_caius"] if n["id"].endswith(".mass_reference"))
        self.assertIn("douay-rheims:Rev.19", {c["target"] for c in soter["citations"]})
        cath = next(n for n in by_mass["sancti.04_30_st_catherine_of_sienna"] if n["id"].endswith(".mass_reference"))
        self.assertIn("roman-missal:sancti.04_23_st_george.mass_reference", {c["target"] for c in cath["citations"]})
        self.assertIn("roman-missal:commune.virgin_not_martyr_1.introit", {c["target"] for c in cath["citations"]})

    def test_sancti_may_slice4a_complete_and_verified(self) -> None:
        may = [s.mass_id for s in missal_sancti_spec.specs_for_slice(4, ("05",))]
        self.assertEqual(len(may), 26)
        self.assertEqual(len(set(may)), 26)
        emitted_may = [m["mass_id"] for m in self.sancti["mass_index"] if m["feast_date"].startswith("05-")]
        self.assertEqual(emitted_may, may)

        by_mass: dict[str, list[dict]] = {}
        for node in self.sancti["nodes"]:
            by_mass.setdefault(node["mass_id"], []).append(node)
        for mass_id in may:
            self.assertIn(mass_id, by_mass, mass_id)
            self.assertTrue(all(n["text"] for n in by_mass[mass_id]), mass_id)
            self.assertFalse([n["id"] for n in by_mass[mass_id] if n["id"].endswith(".intro")])

        # May 1 Sts. Philip and James, Apostles
        philip = {n["id"].split(".")[-1]: n for n in by_mass["sancti.05_01_sts_philip_and_james"]}
        for part in ("introit", "collect", "lesson", "alleluia", "gospel", "offertory", "secret", "preface", "communion", "postcommunion"):
            self.assertIn(part, philip, part)
        self.assertTrue(philip["introit"]["latin_text"].startswith("CLAMAVERUNT ad te"))
        self.assertIn("which we deserve. Through &c.", philip["secret"]["text"])
        self.assertIn("even Thy truth in the Church of the Saints", philip["alleluia"]["text"])
        self.assertIn("douay-rheims:John.14.1", {t for c in philip["gospel"]["citations"] for t in c.get("targets", [])})
        self.assertIn("Lord, show us the Father", philip["gospel"]["text"])
        self.assertIn("roman-missal:commune.one_martyr_easter.lesson", {c["target"] for c in philip["lesson"]["citations"]})
        self.assertIn("roman-missal:commune.apostles.gradual_1", {c["target"] for c in philip["alleluia"]["citations"]})
        self.assertIn("roman-missal:ordo.prefaces.11_apostles", {c["target"] for c in philip["preface"]["citations"]})

        # May 2 St. Athanasius forward link from Mar. 18 St. Cyril
        cyril_g = next(n for n in by_mass["sancti.03_18_st_cyril_of_jerusalem"] if n["id"].endswith(".gospel"))
        self.assertIn("roman-missal:sancti.05_02_st_athanasius.gospel", {c["target"] for c in cyril_g["citations"]})
        ath = {n["id"].split(".")[-1]: n for n in by_mass["sancti.05_02_st_athanasius"]}
        self.assertIn("douay-rheims:2Cor.4.5", {t for c in ath["epistle"]["citations"] for t in c.get("targets", [])})
        self.assertIn("douay-rheims:Matt.10.23", {t for c in ath["gospel"]["citations"] for t in c.get("targets", [])})
        self.assertIn("house-tops", ath["gospel"]["text"])
        self.assertIn("housetops", ath["communion"]["text"])

        # May 3 Finding of the Holy Cross
        cross = {n["id"].split(".")[-1]: n for n in by_mass["sancti.05_03_finding_of_holy_cross"]}
        for part in (
            "introit", "collect", "commemoration_collect", "epistle", "alleluia", "gradual", "gospel",
            "offertory", "secret", "commemoration_secret", "preface", "communion", "postcommunion",
            "commemoration_postcommunion",
        ):
            self.assertIn(part, cross, part)
        self.assertTrue(cross["introit"]["latin_text"].startswith("NOS autem gloriari"))
        self.assertTrue(cross["introit"]["text"].endswith("have mercy on us."))
        self.assertIn("by Whom we are saved.", cross["introit"]["text"])
        self.assertIn("roman-missal:palm_sunday.epistle", {c["target"] for c in cross["epistle"]["citations"]})
        self.assertIn("douay-rheims:John.3.1", {t for c in cross["gospel"]["citations"] for t in c.get("targets", [])})
        self.assertIn("Marvel not, that I said to thee, Ye must be born again.", cross["gospel"]["text"])
        self.assertIn("if I speak to you heavenly things?", cross["gospel"]["text"])
        self.assertIn("Sacrifice which we offer", cross["secret"]["text"])
        self.assertIn("our sanctification, and gladden us", cross["commemoration_secret"]["text"])
        self.assertIn("roman-missal:ordo.prefaces.06_holy_cross", {c["target"] for c in cross["preface"]["citations"]})
        self.assertIn("roman-missal:commune.many_martyrs_easter.introit", {c["target"] for c in cross["commemoration_postcommunion"]["citations"]})
        self.assertIn("roman-missal:commune.many_martyrs_2.introit", {c["target"] for c in cross["commemoration_postcommunion"]["citations"]})

        # May 24 Our Lady, Help of Christians
        help_c = next(n for n in by_mass["sancti.05_24_our_lady_help_of_christians"] if n["id"].endswith(".mass_reference"))
        help_tgts = {c["target"] for c in help_c["citations"]}
        for expected_tgt in (
            "roman-missal:commune.bvm_pentecost_to_advent.introit",
            "roman-missal:commune.bvm_pentecost_to_advent.collect_help_of_christians",
            "roman-missal:commune.bvm_pentecost_to_advent.secret_help_of_christians",
            "roman-missal:commune.bvm_pentecost_to_advent.postcommunion_help_of_christians",
            "roman-missal:commune.bvm_easter_to_pentecost.alleluia",
        ):
            self.assertIn(expected_tgt, help_tgts)

        # Key May disambiguations and printed spellings
        john_lg = next(n for n in by_mass["sancti.05_06_st_john_before_latin_gate"] if n["id"].endswith(".mass_reference"))
        self.assertIn("roman-missal:st_john_evangelist.intro", {c["target"] for c in john_lg["citations"]})
        nereus_col = next(n for n in by_mass["sancti.05_12_sts_nereus_achilleus_domitilla_pancras"] if n["id"].endswith(".collect"))
        self.assertIn("Achilles", nereus_col["text"])
        nereus_pcom = next(n for n in by_mass["sancti.05_12_sts_nereus_achilleus_domitilla_pancras"] if n["id"].endswith(".postcommunion"))
        self.assertIn("roman-missal:pentecost_20.gospel", {c["target"] for c in nereus_pcom["citations"]})
        self.assertIn("roman-missal:commune.many_martyrs_supplements.offertory_1", {c["target"] for c in nereus_pcom["citations"]})
        self.assertIn("roman-missal:commune.many_martyrs_supplements.communion_2", {c["target"] for c in nereus_pcom["citations"]})
        bede_ccol = next(n for n in by_mass["sancti.05_27_st_bede"] if n["id"].endswith(".commemoration_collect"))
        self.assertFalse(any(c["target"].startswith("douay-rheims:") for c in bede_ccol.get("citations", [])))
        aug_col = next(n for n in by_mass["sancti.05_28_st_augustine_of_canterbury"] if n["id"].endswith(".collect"))
        self.assertIn("upon the people of England", aug_col["text"])
        self.assertIn("that the hearts of those", aug_col["text"])
        self.assertIn("that we may all be of one mind", aug_col["text"])
        aug_ep = next(n for n in by_mass["sancti.05_28_st_augustine_of_canterbury"] if n["id"].endswith(".epistle"))
        self.assertIn("douay-rheims:1Thess.2.2", {t for c in aug_ep["citations"] for t in c.get("targets", [])})
        self.assertIn("So being desirous of you", aug_ep["text"])
        self.assertIn("that the Gospel should be committed to us", aug_ep["text"])

    def test_sancti_june_slice4b_and_full_division_complete(self) -> None:
        jun = [s.mass_id for s in missal_sancti_spec.specs_for_slice(4, ("06",))]
        self.assertEqual(len(jun), 25)
        self.assertEqual(len(set(jun)), 25)
        emitted_jun = [m["mass_id"] for m in self.sancti["mass_index"] if m["feast_date"].startswith("06-")]
        self.assertEqual(emitted_jun, jun)

        # Full 04 division completeness: all 143 Winter-Spring Masses with unique mass_id (Jun 28 has two Masses).
        all_specs = [s.mass_id for s in missal_sancti_spec.SANCTI_WINTER_SPRING_SPECS]
        self.assertEqual(len(all_specs), 143)
        emitted_all = [m["mass_id"] for m in self.sancti["mass_index"]]
        self.assertEqual(emitted_all, all_specs)
        self.assertEqual(len(set(emitted_all)), 143)
        jun28 = [m["mass_id"] for m in self.sancti["mass_index"] if m["feast_date"] == "06-28"]
        self.assertEqual(jun28, ["sancti.06_28_st_leo_ii", "sancti.06_28_vigil_of_sts_peter_and_paul"])

        by_mass: dict[str, list[dict]] = {}
        for node in self.sancti["nodes"]:
            by_mass.setdefault(node["mass_id"], []).append(node)
        for mass_id in jun:
            self.assertIn(mass_id, by_mass, mass_id)
            self.assertTrue(all(n["text"] for n in by_mass[mass_id]), mass_id)
            self.assertFalse([n["id"] for n in by_mass[mass_id] if n["id"].endswith(".intro")])

        # Jun. 24 Nativity of St. John the Baptist
        nat_john = {n["id"].split(".")[-1]: n for n in by_mass["sancti.06_24_nativity_of_st_john_the_baptist"]}
        for part in ("introit", "collect", "lesson", "gradual", "gospel", "offertory", "secret", "communion", "postcommunion"):
            self.assertIn(part, nat_john, part)
        self.assertTrue(nat_john["introit"]["latin_text"].startswith("DE ventre matris meae"))
        nat_lesson_tgts = {t for c in nat_john["lesson"]["citations"] for t in c.get("targets", [])}
        self.assertIn("douay-rheims:Isa.49.1", nat_lesson_tgts)
        self.assertIn("douay-rheims:Isa.49.5", nat_lesson_tgts)
        self.assertNotIn("douay-rheims:Isa.49.4", nat_lesson_tgts)
        self.assertIn("LISTEN, O ye isles", nat_john["lesson"]["text"])
        self.assertIn("douay-rheims:Luke.1.57", {t for c in nat_john["gospel"]["citations"] for t in c.get("targets", [])})
        self.assertIn("Zacharias", nat_john["gospel"]["text"])
        self.assertIn("Tu, puer, Propheta Altissimi", nat_john["communion"]["latin_text"])

        # Jun. 29 Sts. Peter and Paul the Apostles
        pp = {n["id"].split(".")[-1]: n for n in by_mass["sancti.06_29_sts_peter_and_paul"]}
        for part in ("introit", "collect", "lesson", "gradual", "alleluia", "alleluia_02", "gospel", "offertory", "secret", "communion", "postcommunion"):
            self.assertIn(part, pp, part)
        self.assertTrue(pp["introit"]["latin_text"].startswith("NUNC scio vere"))
        self.assertIn("douay-rheims:Acts.12.1", {t for c in pp["lesson"]["citations"] for t in c.get("targets", [])})
        self.assertIn("unleavened bread", pp["lesson"]["text"])
        self.assertIn("But prayer without ceasing was made for him by the Church unto God.", pp["lesson"]["text"])
        self.assertIn("douay-rheims:Matt.16.13", {t for c in pp["gospel"]["citations"] for t in c.get("targets", [])})
        self.assertIn("Bar Jona", pp["gospel"]["text"])
        self.assertIn("Solve jubente Deo", pp["alleluia_02"]["latin_text"])
        self.assertIn("Tu es Petrus", pp["communion"]["latin_text"])

        # Key June disambiguations and forward links activated from Jan. 18 & Apr. 11 into June
        jan18_g = next(n for n in by_mass["sancti.01_18_st_peters_chair_at_rome"] if n["id"].endswith(".gospel"))
        self.assertIn("roman-missal:sancti.06_29_sts_peter_and_paul.gospel", {c["target"] for c in jan18_g["citations"]})
        apr11_g = next(n for n in by_mass["sancti.04_11_st_leo_i"] if n["id"].endswith(".gospel"))
        self.assertIn("roman-missal:sancti.06_29_sts_peter_and_paul.gospel", {c["target"] for c in apr11_g["citations"]})
        basil = next(n for n in by_mass["sancti.06_14_st_basil_the_great"] if n["id"].endswith(".mass_reference"))
        self.assertIn("roman-missal:commune.confessor_bishop_1.communion", {c["target"] for c in basil["citations"]})
        jp_comm = next(n for n in by_mass["sancti.06_26_sts_john_and_paul"] if n["id"].endswith(".communion"))
        self.assertIn("roman-missal:commune.many_martyrs_supplements.communion_8", {c["target"] for c in jp_comm["citations"]})
        paul_s = next(n for n in by_mass["sancti.06_30_commem_of_st_paul"] if n["id"].endswith(".secret"))
        paul_s_tgts = {c["target"] for c in paul_s["citations"]}
        self.assertIn("roman-missal:sancti.01_18_st_peters_chair_at_rome.secret", paul_s_tgts)
        self.assertIn("roman-missal:sancti.06_24_nativity_of_st_john_the_baptist.secret", paul_s_tgts)
        paul_p = next(n for n in by_mass["sancti.06_30_commem_of_st_paul"] if n["id"].endswith(".postcommunion"))
        paul_p_tgts = {c["target"] for c in paul_p["citations"]}
        self.assertIn("roman-missal:sancti.01_18_st_peters_chair_at_rome.postcommunion", paul_p_tgts)
        self.assertIn("roman-missal:sancti.06_24_nativity_of_st_john_the_baptist.postcommunion", paul_p_tgts)
        barnabas_l = next(n for n in by_mass["sancti.06_11_st_barnabas"] if n["id"].endswith(".lesson"))
        barnabas_tgts = {t for c in barnabas_l["citations"] for t in c.get("targets", [])}
        self.assertIn("douay-rheims:Acts.11.21", barnabas_tgts)
        self.assertIn("douay-rheims:Acts.13.1", barnabas_tgts)
        self.assertIn("And ye shall be brought before governors", next(n for n in by_mass["sancti.06_11_st_barnabas"] if n["id"].endswith(".gospel"))["text"])
        self.assertIn("For it is not ye that speak", next(n for n in by_mass["sancti.06_11_st_barnabas"] if n["id"].endswith(".gospel"))["text"])
        vigil_g = next(n for n in by_mass["sancti.06_28_vigil_of_sts_peter_and_paul"] if n["id"].endswith(".gospel"))
        self.assertNotIn("Follow me.", vigil_g["text"])

        # PR #73 review regression assertions (verified against leaf_0548.jpg through leaf_0569.jpg)
        francis_l = next(n for n in by_mass["sancti.06_04_st_francis_caracciolo"] if n["id"].endswith(".lesson"))
        self.assertIn("nor that counted by the number of years;", francis_l["text"])
        francis_c = next(n for n in by_mass["sancti.06_04_st_francis_caracciolo"] if n["id"].endswith(".communion"))
        self.assertEqual(
            francis_c["latin_text"],
            "Quam magna multitudo dulcedinis tuae, Domine, quam abscondisti timentibus te!",
        )
        bonif_i = next(n for n in by_mass["sancti.06_05_st_boniface_of_mainz"] if n["id"].endswith(".introit"))
        self.assertTrue(bonif_i["text"].startswith("I WILL exult in Jerusalem,"))
        self.assertIn("[Allel., allel.] Ps. O God, we have heard it with our ears:", bonif_i["text"])
        bonif_a = next(n for n in by_mass["sancti.06_05_st_boniface_of_mainz"] if n["id"].endswith(".alleluia"))
        self.assertIn("Alleluia. Ye shall see,", bonif_a["text"])
        self.assertIn("continue in the Lord: for he was a good man,", barnabas_l["text"])
        barnabas_p = next(n for n in by_mass["sancti.06_11_st_barnabas"] if n["id"].endswith(".postcommunion"))
        self.assertTrue(barnabas_p["text"].endswith("pleasing unto Thee. Through &c."))
        self.assertIn("Comm. Fidelis. p. 321.", basil["text"])
        marcus_p = next(n for n in by_mass["sancti.06_18_sts_marcus_and_marcellianus"] if n["id"].endswith(".postcommunion"))
        self.assertIn("whilst delighting in", marcus_p["text"])
        aloys_g = next(n for n in by_mass["sancti.06_21_st_aloysius_gonzaga"] if n["id"].endswith(".gradual"))
        self.assertIn("protector meus. Me autem", aloys_g["latin_text"])
        self.assertIn("for ever. Allel., all.", aloys_g["text"])
        vigil_jb_gr = next(n for n in by_mass["sancti.06_23_vigil_of_st_john_the_baptist"] if n["id"].endswith(".gradual"))
        self.assertTrue(vigil_jb_gr["text"].startswith("There was a man sent from God, whose name was John."))
        vigil_jb_go = next(n for n in by_mass["sancti.06_23_vigil_of_st_john_the_baptist"] if n["id"].endswith(".gospel"))
        self.assertTrue(vigil_jb_go["text"].startswith("THERE was, in the days of Herod,"))
        self.assertEqual(
            nat_john["offertory"]["text"],
            "The just man shall flourish like a palm-tree: as a cedar of Libanus shall he be multiplied.",
        )
        self.assertEqual(
            nat_john["offertory"]["latin_text"],
            "Justus ut palma florebit: sicut cedrus quae in Libano est, multiplicabitur.",
        )
        self.assertIn("misit Dominus Angelum suum", pp["introit"]["latin_text"])
        paul_col = next(n for n in by_mass["sancti.06_30_commem_of_st_paul"] if n["id"].endswith(".collect"))
        self.assertTrue(any("Commem. of St. Peter," in r for r in paul_col.get("rubrics", [])))
        paul_gr = next(n for n in by_mass["sancti.06_30_commem_of_st_paul"] if n["id"].endswith(".gradual"))
        self.assertIn("data est mihi. Gratia Dei", paul_gr["latin_text"])
        self.assertIn("me manet. Alleluia", paul_gr["latin_text"])
        self.assertIn("given to me. The grace", paul_gr["text"])
        self.assertIn("always in me. Allel., allel.", paul_gr["text"])

    def test_sancti_summer_july_and_august_complete_and_verified(self) -> None:
        import ingest_roman_missal as ingest

        mass_ids = [m["mass_id"] for m in self.sancti_summer["mass_index"]]
        self.assertEqual(len(mass_ids), 133)
        self.assertEqual(len(set(mass_ids)), 133)
        self.assertEqual(sum(1 for m in mass_ids if m.startswith("sancti.07_")), 29)
        self.assertEqual(sum(1 for m in mass_ids if m.startswith("sancti.08_")), 33)
        self.assertEqual(sum(1 for m in mass_ids if m.startswith("sancti.09_")), 24)
        self.assertEqual(sum(1 for m in mass_ids if m.startswith("sancti.10_")), 24)
        self.assertEqual(sum(1 for m in mass_ids if m.startswith("sancti.11_")), 23)

        by_id = {n["id"].split(":", 1)[1]: n for n in self.sancti_summer["nodes"]}
        # Jul. 1 Most Precious Blood
        self.assertIn("REDEMISTI nos, Domine", by_id["sancti.07_01_most_precious_blood.introit"]["latin_text"])
        self.assertIn("Tres sunt qui testimonium dant in coelo", by_id["sancti.07_01_most_precious_blood.gradual"]["latin_text"])
        self.assertIn("said up to the † only, and then:", by_id["sancti.07_01_most_precious_blood.gradual"]["rubrics"][0])
        # Jul. 2 Visitation (full Gradual, Postcommunion, Preface 10, Lesson, Nativity Gospel)
        self.assertIn("sancti.07_02_visitation_bvm.gospel_nativity", by_id)
        vis_grad = by_id["sancti.07_02_visitation_bvm.gradual"]
        self.assertIn("world cannot take: enclosed Himself in thy womb, being made man", vis_grad["text"])
        self.assertIn("totus non capit orbis: in tua se clausit viscera factus homo", vis_grad["latin_text"])
        self.assertNotIn("rubrics", vis_grad)
        self.assertIn("obtain for us the remedies both of this, and of everlasting life", by_id["sancti.07_02_visitation_bvm.postcommunion"]["text"])
        self.assertIn("For now is winter past", by_id["sancti.07_02_visitation_bvm.lesson"]["text"])
        self.assertIn("peering through the lattices", by_id["sancti.07_02_visitation_bvm.lesson"]["text"])
        self.assertIn("Manasses begot Amon", by_id["sancti.07_02_visitation_bvm.gospel_nativity"]["text"])
        vis_sec_tgts = {c["target"] for c in by_id["sancti.07_02_visitation_bvm.secret"].get("citations", [])}
        self.assertIn("roman-missal:ordo.prefaces.10_blessed_virgin", vis_sec_tgts)
        self.assertNotIn("roman-missal:ordo.prefaces.09_pentecost", vis_sec_tgts)
        self.assertIn("dico ego opera mea Regi.", by_id["sancti.07_02_visitation_bvm.introit"]["latin_text"])
        self.assertIn("Everlasting Father's Son", by_id["sancti.07_02_visitation_bvm.communion"]["text"])
        # Jul. 3 Preface 11 (not Common), Jul. 10 Offertory, Jul. 22, Jul. 25, Jul. 29
        self.assertIn("roman-missal:ordo.prefaces.11_apostles", {c["target"] for c in by_id["sancti.07_03_octave_of_sts_peter_and_paul.gospel"].get("citations", [])})
        self.assertEqual(by_id["sancti.07_10_seven_brothers.offertory"]["text"], "No. 1, page 322, Anima nostra.")
        self.assertTrue(by_id["sancti.07_22_st_mary_magdalen.collect"]["text"].startswith("WE beseech Thee, O Lord"))
        self.assertIn("when he was already", by_id["sancti.07_22_st_mary_magdalen.collect"]["text"])
        self.assertIn("rendered acceptable unto Thee", by_id["sancti.07_22_st_mary_magdalen.secret"]["text"])
        self.assertIn("prayers of blessed Mary Magdalen, we may be delivered from all evils", by_id["sancti.07_22_st_mary_magdalen.postcommunion"]["text"])
        self.assertIn("sancti.07_25_st_james.gospel", by_id)
        self.assertIn("came unto Jesus with her sons", by_id["sancti.07_25_st_james.gospel"]["text"])
        self.assertIn("Sanctifier and Defender:", by_id["sancti.07_25_st_james.collect"]["text"])
        self.assertIn("please Thee by their manner of life", by_id["sancti.07_25_st_james.collect"]["text"])
        self.assertIn("rendered pleasing unto Thee through his prayers", by_id["sancti.07_25_st_james.secret"]["text"])
        self.assertNotIn("gulf", by_id["sancti.07_25_st_james.postcommunion"]["text"].lower())
        self.assertIn("Mass, Dilexisti, page 344", by_id["sancti.07_29_st_martha.mass_reference"]["text"])
        # Jul. 31 St. Ignatius of Loyola
        self.assertIn("reinforce Thy Church militant", by_id["sancti.07_31_st_ignatius_of_loyola.collect"]["text"])
        self.assertIn("by following his example, and obtaining his help", by_id["sancti.07_31_st_ignatius_of_loyola.collect"]["text"])
        self.assertTrue(by_id["sancti.07_31_st_ignatius_of_loyola.introit"]["latin_text"].endswith("justo."))
        self.assertTrue(by_id["sancti.07_31_st_ignatius_of_loyola.offertory"]["text"].startswith("My truth"))
        # Aug. 2 St. Alphonsus full Gradual & St. Stephen I Sacerdotes ejus
        alph_gr = by_id["sancti.08_02_st_alphonsus_liguori.gradual"]
        self.assertIn("I have not hid Thy justice within my heart: I have declared Thy truth and Thy salvation.", alph_gr["text"])
        self.assertIn("strengthened godliness. Alleluia.", alph_gr["text"])
        self.assertIn("veritatem tuam et salutare tuum dixi.", alph_gr["latin_text"])
        self.assertIn("corroboravit pietatem. Alleluia.", alph_gr["latin_text"])
        self.assertIn("SACERDOTES ejus induam salutari", by_id["sancti.08_02_st_stephen_i.introit"]["latin_text"])
        # Aug. 4 St. Dominic restored Epistle & Gradual
        self.assertIn("sancti.08_04_st_dominic.epistle", by_id)
        self.assertIn("sancti.08_04_st_dominic.gradual", by_id)
        # Aug. 6 Transfiguration (Preface No. 3 Nativity, not No. 8 Ascension)
        self.assertIn("ILLUXERUNT coruscationes tuae", by_id["sancti.08_06_transfiguration.introit"]["latin_text"])
        self.assertIn("roman-missal:ordo.prefaces.03_nativity", {c["target"] for c in by_id["sancti.08_06_transfiguration.secret"].get("citations", [])})
        # Aug. 9 Vigil of St. Lawrence (3rd Secret -> Additional Secrets, Lesson -> p. 339)
        self.assertIn("roman-missal:ordo.offertory.06_additional_secrets", {c["target"] for c in by_id["sancti.08_09_vigil_of_st_lawrence.secret"].get("citations", [])})
        self.assertIn("page 339", by_id["sancti.08_09_vigil_of_st_lawrence.lesson"]["text"])
        # Aug. 10 St. Lawrence
        law_ep = by_id["sancti.08_10_st_lawrence.epistle"]
        law_tgts = {t for c in law_ep.get("citations", []) for t in (c.get("targets") or [c["target"]])}
        self.assertIn("douay-rheims:2Cor.9.6", law_tgts)
        self.assertTrue(by_id["sancti.08_10_st_lawrence.communion"]["text"].startswith("He that ministereth to me"))
        # Aug. 13 Sts. Hippolytus & Cassian, Aug. 14 Vigil Preface 2
        self.assertTrue(by_id["sancti.08_13_sts_hippolytus_and_cassian.collect"]["text"].startswith("GRANT, we beseech Thee, Almighty God, that the worshipful solemnity"))
        self.assertTrue(by_id["sancti.08_13_sts_hippolytus_and_cassian.postcommunion"]["text"].startswith("MAY the Communion of Thy Sacrament"))
        self.assertIn("roman-missal:ordo.prefaces.02_common", {c["target"] for c in by_id["sancti.08_14_vigil_of_the_assumption.secret"].get("citations", [])})
        # Aug. 15 Assumption (Sir. 24:11-13, 15-20 omits v. 14 and extra Sir. 24:11 opening)
        assump_l = by_id["sancti.08_15_assumption_bvm.lesson"]
        self.assertTrue(assump_l["text"].startswith("IN all things I sought rest, and I shall abide in the inheritance of the Lord."))
        self.assertIn("Like cinnamon and aromatic balm I gave a sweet smell; like choice myrrh I yielded the sweetness of a perfume.", assump_l["text"])
        assump_tgts = {t for c in assump_l.get("citations", []) for t in (c.get("targets") or [c["target"]])}
        self.assertIn("douay-rheims:Sir.24.11", assump_tgts)
        self.assertIn("douay-rheims:Sir.24.15", assump_tgts)
        self.assertNotIn("douay-rheims:Sir.24.14", assump_tgts)
        self.assertTrue(by_id["sancti.08_15_assumption_bvm.postcommunion"]["text"].startswith("WE who have been made partakers"))
        # Aug. 27, Aug. 28, Aug. 29 Offertory
        self.assertNotIn("rubrics", by_id["sancti.08_27_st_joseph_of_calasanz.communion"])
        self.assertIn("page 303", by_id["sancti.08_27_st_joseph_of_calasanz.lesson"]["text"])
        self.assertIn("strengthen blessed Hermes Thy Martyr with the virtue of constancy: grant that we,", by_id["sancti.08_28_st_augustine.commemoration_collect"]["text"])
        aug29_off = by_id["sancti.08_29_beheading_of_st_john_the_baptist.offertory"]
        self.assertNotIn("Alleluia", aug29_off["text"])
        self.assertNotIn("Alleluia", aug29_off["latin_text"])
        self.assertIn("just man delight, and in Thy salvation rejoice exceedingly", aug29_off["text"])

        # Zero scan noise characters and zero broken internal or Scripture targets
        valid_dr = ingest.load_douay_rheims_node_ids(REPO_ROOT)
        node_ids = self._all_node_ids()
        for node in self.sancti_summer["nodes"]:
            for fld in ("title", "text", "latin_text", "latin_incipit", "rubrics", "notes"):
                val = node.get(fld)
                for s in val if isinstance(val, list) else ([val] if isinstance(val, str) else []):
                    for ch in ("%", "@", "|", "^", "~", "*", "$", "#", "\u00b6"):
                        self.assertNotIn(ch, s, f"Scan noise {ch!r} in {node['id']} [{fld}]")
            for cit in node.get("citations", []):
                for target in cit.get("targets") or [cit["target"]]:
                    if target.startswith("roman-missal:"):
                        self.assertIn(target, node_ids, f"broken edge from {node['id']}")
                    else:
                        self.assertIn(target, valid_dr, f"unknown Scripture target from {node['id']}")

        # Newly activated forward links from 04_ Winter-Spring into 05_ July-August
        s04 = {n["id"].split(":", 1)[1]: n for n in self.sancti["nodes"]}
        for src, expected in (
            ("sancti.12_07_st_ambrose.postcommunion", "roman-missal:sancti.07_02_visitation_bvm.gospel_nativity"),
            ("sancti.01_23_espousal_bvm.mass_reference", "roman-missal:sancti.07_02_visitation_bvm.introit"),
            ("sancti.02_01_st_ignatius_of_antioch.gospel", "roman-missal:sancti.08_10_st_lawrence.gospel"),
            ("sancti.05_06_st_john_before_latin_gate.gospel", "roman-missal:sancti.07_25_st_james.gospel"),
        ):
            self.assertIn(expected, {c["target"] for c in s04[src].get("citations", [])})

    def test_sancti_september_slice7_complete_and_verified(self) -> None:
        by_id = {n["id"].split(":", 1)[1]: n for n in self.sancti_summer["nodes"]}
        s04 = {n["id"].split(":", 1)[1]: n for n in self.sancti["nodes"]}
        sep_masses = [m["mass_id"] for m in self.sancti_summer["mass_index"] if m["feast_date"].startswith("09-")]
        self.assertEqual(len(sep_masses), 24)

        # Sep. 2 drop-cap 'DO Thou' verified against leaf_0617.jpg
        self.assertTrue(by_id["sancti.09_02_st_stephen_of_hungary.secret"]["text"].startswith("DO Thou, Almighty God"))

        # Sep. 8 Nativity of the B.V.M.
        nat_ref = by_id["sancti.09_08_nativity_bvm.mass_reference"]
        nat_tgts = {c["target"] for c in nat_ref.get("citations", [])}
        self.assertIn("roman-missal:sancti.07_02_visitation_bvm.introit", nat_tgts)
        self.assertIn("roman-missal:commune.one_martyr_not_bishop_1.introit", nat_tgts)

        # Sep. 12 Most Holy Name of Mary
        hnm_ref = by_id["sancti.09_12_holy_name_of_mary.mass_reference"]
        hnm_tgts = {c["target"] for c in hnm_ref.get("citations", [])}
        self.assertIn("roman-missal:sancti.07_16_our_lady_of_mount_carmel.lesson", hnm_tgts)
        self.assertIn("roman-missal:commune.bvm_pentecost_to_advent.gradual", hnm_tgts)
        self.assertIn("roman-missal:commune.bvm_advent.gospel", hnm_tgts)
        self.assertIn("roman-missal:ordo.prefaces.10_blessed_virgin", hnm_tgts)

        # Sep. 14 Exaltation of the Holy Cross
        self.assertIn("page 135", by_id["sancti.09_14_exaltation_of_holy_cross.epistle"]["text"])
        self.assertIn("roman-missal:palm_sunday.epistle", {c["target"] for c in by_id["sancti.09_14_exaltation_of_holy_cross.epistle"].get("citations", [])})
        self.assertIn("douay-rheims:John.12.31", {t for c in by_id["sancti.09_14_exaltation_of_holy_cross.gospel"]["citations"] for t in c.get("targets", [])})
        self.assertNotIn("These things Jesus spoke", by_id["sancti.09_14_exaltation_of_holy_cross.gospel"]["text"])
        self.assertIn("Whilst ye have the light", by_id["sancti.09_14_exaltation_of_holy_cross.gospel"]["text"])
        self.assertNotIn("Whilst you have", by_id["sancti.09_14_exaltation_of_holy_cross.gospel"]["text"])
        self.assertIn("roman-missal:ordo.prefaces.06_holy_cross", {c["target"] for c in by_id["sancti.09_14_exaltation_of_holy_cross.secret"].get("citations", [])})
        self.assertTrue(
            by_id["sancti.09_14_exaltation_of_holy_cross.postcommunion"]["text"].endswith(
                "those whom Thou makest to rejoice in its honour. Through &c."
            )
        )
        self.assertNotIn("Through &c. to rejoice", by_id["sancti.09_14_exaltation_of_holy_cross.postcommunion"]["text"])

        # Sep. 15 Seven Sorrows of the B.V.M., full 10-stanza Stabat Mater, and post-Sequence parts
        for i in range(1, 11):
            st = by_id[f"sancti.09_15_seven_sorrows_bvm.sequence_{i:02d}"]
            self.assertIs(st.get("poetry"), True)
            self.assertIs(st.get("stanza_start"), True)
            self.assertEqual(len(st["latin_text"].splitlines()), 6)
            self.assertEqual(len(st["text"].splitlines()), 6)
            if i == 1:
                self.assertEqual(st.get("latin_incipit"), "Stabat Mater dolorosa")
                self.assertTrue(st["latin_text"].startswith("STABAT Mater dolorosa"))
            else:
                self.assertNotIn("latin_incipit", st)
        for part in ("gospel", "offertory", "secret", "communion", "postcommunion", "commemoration_collect", "commemoration_secret", "commemoration_postcommunion"):
            self.assertIn(f"sancti.09_15_seven_sorrows_bvm.{part}", by_id)
        self.assertIn("douay-rheims:Jdt.13.22", {t for c in by_id["sancti.09_15_seven_sorrows_bvm.lesson"]["citations"] for t in c.get("targets", [])})
        self.assertIn("douay-rheims:John.19.25", {t for c in by_id["sancti.09_15_seven_sorrows_bvm.gospel"]["citations"] for t in c.get("targets", [])})
        self.assertTrue(
            by_id["sancti.09_15_seven_sorrows_bvm.gospel"]["text"].startswith(
                "AT that time: There stood by the Cross of Jesus, His Mother, and His Mother's sister"
            )
        )

        # Sep. 18 St. Joseph of Cupertino
        self.assertIn("and my prayer shall be turned", by_id["sancti.09_18_st_joseph_of_cupertino.offertory"]["text"])
        self.assertNotIn("my my", by_id["sancti.09_18_st_joseph_of_cupertino.offertory"]["text"])

        # Sep. 21 St. Matthew
        self.assertIn("Evangelist that what", by_id["sancti.09_21_st_matthew.collect"]["text"])
        self.assertIn("douay-rheims:Matt.9.9", {t for c in by_id["sancti.09_21_st_matthew.gospel"]["citations"] for t in c.get("targets", [])})
        self.assertIn("named Matthew. And He saith to him, Follow me.", by_id["sancti.09_21_st_matthew.gospel"]["text"])
        self.assertIn("but the sinners.", by_id["sancti.09_21_st_matthew.gospel"]["text"])
        self.assertIn("roman-missal:ordo.prefaces.11_apostles", {c["target"] for c in by_id["sancti.09_21_st_matthew.secret"].get("citations", [])})
        self.assertIn("splendid teaching", by_id["sancti.09_21_st_matthew.secret"]["text"])

        # Sep. 23 St. Linus / St. Thecla & Sep. 24 Ransom & Sep. 26 Cyprian & Justina & Sep. 30 St. Jerome
        self.assertIn("roman-missal:commune.virgin_martyr_1.postcommunion", {c["target"] for c in by_id["sancti.09_23_st_linus.commemoration_secret"].get("citations", [])})
        self.assertIn("roman-missal:commune.bvm_pentecost_to_advent.collect_ransom", {c["target"] for c in by_id["sancti.09_24_our_lady_of_ransom.mass_reference"].get("citations", [])})
        self.assertIn("roman-missal:commune.many_martyrs_2.postcommunion", {c["target"] for c in by_id["sancti.09_26_sts_cyprian_and_justina.secret"].get("citations", [])})
        self.assertIn("Epistle, No. 3, and Gradual, No. 1", by_id["sancti.09_30_st_jerome.mass_reference"]["text"])
        self.assertIn("roman-missal:commune.doctors.epistle_3", {c["target"] for c in by_id["sancti.09_30_st_jerome.mass_reference"].get("citations", [])})

        # Sep. 29 St. Michael the Archangel
        self.assertIn("BENEDICITE Dominum", by_id["sancti.09_29_st_michael.introit"]["latin_text"])
        self.assertIn("douay-rheims:Rev.1.1", {t for c in by_id["sancti.09_29_st_michael.lesson"]["citations"] for t in c.get("targets", [])})
        self.assertTrue(
            by_id["sancti.09_29_st_michael.lesson"]["text"].endswith(
                "and hath washed us from our sins in His own Blood."
            )
        )
        self.assertIn("douay-rheims:Matt.18.1", {t for c in by_id["sancti.09_29_st_michael.gospel"]["citations"] for t in c.get("targets", [])})
        self.assertIn("scandalise", by_id["sancti.09_29_st_michael.gospel"]["text"])
        self.assertIn("mill-stone", by_id["sancti.09_29_st_michael.gospel"]["text"])
        self.assertIn("Stetit Angelus", by_id["sancti.09_29_st_michael.offertory"]["latin_text"])
        self.assertTrue(
            by_id["sancti.09_29_st_michael.offertory"]["latin_text"].endswith("in conspectu Dei. Alleluia.")
        )

        # Forward links activated from 04_ and 05_ August into September
        for src, expected in (
            ("sancti.03_18_st_gabriel.introit", "roman-missal:sancti.09_29_st_michael.introit"),
            ("sancti.03_18_st_gabriel.offertory", "roman-missal:sancti.09_29_st_michael.offertory"),
            ("sancti.03_18_st_gabriel.communion", "roman-missal:sancti.09_29_st_michael.communion"),
            ("sancti.05_03_finding_of_holy_cross.gradual", "roman-missal:sancti.09_14_exaltation_of_holy_cross.gradual"),
            ("sancti.05_08_apparition_of_st_michael.mass_reference", "roman-missal:sancti.09_29_st_michael.introit"),
        ):
            self.assertIn(expected, {c["target"] for c in s04[src].get("citations", [])})
        self.assertIn("roman-missal:sancti.09_29_st_michael.gospel", {c["target"] for c in by_id["sancti.08_27_st_joseph_of_calasanz.gospel"].get("citations", [])})

    def test_september_summer_errata_rules_all_match(self) -> None:
        import missal_aligner as aligner
        import missal_sancti_repairs as mr
        import missal_sancti_summer_repairs as sr
        from citations import CitationParser
        from versification import VersificationCatalog

        corpus = aligner.ReferenceCorpus(REPO_ROOT)
        parser = CitationParser(catalog=VersificationCatalog(REPO_ROOT / "corpus" / "versification"))
        raw_sections: dict[str, list[tuple[str, str]]] = {}
        cur = ""
        for raw_line in sr.SUMMER_ERRATA_TEXT.splitlines():
            s = raw_line.strip()
            if not s or s.startswith("#"):
                continue
            if s.startswith("[") and s.endswith("]"):
                cur = s[1:-1]
                raw_sections.setdefault(cur, [])
                continue
            if s.endswith(" =>"):
                s += " "
            bad, sep, good = s.partition(" => ")
            if sep:
                raw_sections[cur].append((bad.rstrip(), good))

        sep_oct_nov_sections = {
            k: v
            for k, v in raw_sections.items()
            if k.startswith(("sancti.09_", "sancti.10_", "sancti.11_"))
        }
        self.assertGreaterEqual(len(sep_oct_nov_sections), 21)
        dr_sources: dict[str, str] = {}
        for mid, parts in sr._MANUAL.items():
            if not mid.startswith(("sancti.09_", "sancti.10_", "sancti.11_")):
                continue
            for part in parts:
                if part[1] == "reading" and part[2].startswith("dr:"):
                    dr_sources[f"{mid}.{part[0]}"] = part[2][3:].strip()

        unmatched: list[str] = []
        for lid, rules in sorted(sep_oct_nov_sections.items()):
            self.assertIn(lid, dr_sources, f"Summer-Autumn errata section has no dr: reading: {lid}")
            cits = parser.parse_citations(dr_sources[lid], scheme="vulgate")
            tgts = [t for c in cits for t in (c.targets or (c.target,))]
            pieces: list[str] = []
            for tgt in tgts:
                parts_t = tgt.split(":", 1)[1].split(".")
                if len(parts_t) == 3 and parts_t[1].isdigit() and parts_t[2].isdigit():
                    vtxt = corpus.dr_verses.get((parts_t[0], int(parts_t[1]), int(parts_t[2])))
                    if vtxt:
                        pieces.append(vtxt)
            txt = " ".join(pieces)
            for bad, good in rules:
                pat, repl = mr._compile(bad, good)
                txt, count = pat.subn(repl, txt)
                if count == 0:
                    unmatched.append(f"{lid}: {bad!r} => {good!r}")
        self.assertEqual(unmatched, [], f"Dead Sep/Oct/Nov SUMMER_ERRATA_TEXT rules: {unmatched}")

    def test_sancti_oct_nov_and_full_8_file_corpus_complete(self) -> None:
        by_id = {n["id"].split(":", 1)[1]: n for n in self.sancti_summer["nodes"]}
        s04 = {n["id"].split(":", 1)[1]: n for n in self.sancti["nodes"]}
        oct_masses = [m["mass_id"] for m in self.sancti_summer["mass_index"] if m["feast_date"].startswith("10-")]
        nov_masses = [m["mass_id"] for m in self.sancti_summer["mass_index"] if m["feast_date"].startswith("11-")]
        self.assertEqual(len(oct_masses), 24)
        self.assertEqual(len(nov_masses), 23)
        self.assertEqual(self.manifest["mass_count"], 500)
        self.assertEqual(self.manifest["division_count"], 8)
        self.assertEqual(self.sancti_summer["division_title"], "Proper of the Saints (Summer-Autumn: July 1 to November 28)")

        # Oct. 2 Holy Guardian Angels
        angels_lesson = by_id["sancti.10_02_guardian_angels.lesson"]
        self.assertIn("douay-rheims:Exod.23.20", {t for c in angels_lesson["citations"] for t in c.get("targets", [])})
        self.assertTrue(angels_lesson["text"].endswith("and mine Angel shall go before thee."))

        # Oct. 7 Most Holy Rosary
        rosary_lesson = by_id["sancti.10_07_most_holy_rosary.lesson"]
        self.assertIn("douay-rheims:Prov.8.22", {t for c in rosary_lesson["citations"] for t in c.get("targets", [])})
        self.assertIn("roman-missal:ordo.prefaces.10_blessed_virgin", {c["target"] for c in by_id["sancti.10_07_most_holy_rosary.secret"].get("citations", [])})
        self.assertIn("ex semine Abrahae", by_id["sancti.10_07_most_holy_rosary.gradual"]["latin_text"])
        self.assertNotIn("shall]", by_id["sancti.10_07_most_holy_rosary.gradual"]["text"])

        # Oct. 18 St. Luke
        luke_ep = by_id["sancti.10_18_st_luke.epistle"]
        self.assertIn("douay-rheims:2Cor.8.16", {t for c in luke_ep["citations"] for t in c.get("targets", [])})
        self.assertIn("page 298.", " ".join(by_id["sancti.10_18_st_luke.secret"].get("rubrics", [])))

        # Oct. 23 Most Holy Redeemer (John 3:13-15, 17-18 omits v. 16)
        red_gospel = by_id["sancti.10_23_most_holy_redeemer.gospel"]
        red_tgts = {t for c in red_gospel["citations"] for t in c.get("targets", [])}
        self.assertIn("douay-rheims:John.3.15", red_tgts)
        self.assertNotIn("douay-rheims:John.3.16", red_tgts)
        self.assertIn("douay-rheims:John.3.17", red_tgts)
        self.assertIn("raiment of salvation, and covered me with the vesture of justice", by_id["sancti.10_23_most_holy_redeemer.introit"]["text"])

        # Oct. 28 Sts. Simon and Jude
        sj_gospel = by_id["sancti.10_28_sts_simon_and_jude.gospel"]
        self.assertIn("douay-rheims:John.15.17", {t for c in sj_gospel["citations"] for t in c.get("targets", [])})
        self.assertIn("roman-missal:ordo.prefaces.11_apostles", {c["target"] for c in by_id["sancti.10_28_sts_simon_and_jude.secret"].get("citations", [])})

        # Nov. 1 All Saints & Nov. 2 All Souls pointer
        as_lesson = by_id["sancti.11_01_all_saints.lesson"]
        as_gospel = by_id["sancti.11_01_all_saints.gospel"]
        self.assertIn("douay-rheims:Rev.7.2", {t for c in as_lesson["citations"] for t in c.get("targets", [])})
        self.assertIn("douay-rheims:Matt.5.1", {t for c in as_gospel["citations"] for t in c.get("targets", [])})
        self.assertTrue(as_gospel["text"].endswith("reward is very great in heaven."))
        self.assertIn("quoniam nihil deest", by_id["sancti.11_01_all_saints.gradual"]["latin_text"])
        self.assertIn("roman-missal:votive.all_souls_day.intro", {c["target"] for c in by_id["sancti.11_02_all_souls.mass_reference"].get("citations", [])})

        # Nov. 9 Dedication of Our Saviour & Nov. 22 St. Cecilia
        self.assertIn("St. John's Lateran", by_id["sancti.11_09_dedication_of_st_saviour.mass_reference"]["text"])
        self.assertTrue(by_id["sancti.11_09_dedication_of_st_saviour.commemoration_postcommunion"]["text"].endswith("Through."))
        self.assertIn("page 343", by_id["sancti.11_22_st_cecilia.lesson"]["text"])
        self.assertTrue(by_id["sancti.11_22_st_cecilia.gradual"]["text"].endswith("Lord. Alleluia."))

        # PR #76 primary-scan visual-audit regressions (Oct-Nov)
        self.assertEqual(
            by_id["sancti.10_21_st_hilarion.mass_reference"]["text"],
            "Mass, Os justi (for Abbots), page 337. Commemoration of Sts. Ursula and her Companions, Virgins and Martyrs. Prayers as for 'Many Virgins who are Martyrs,' page 343. 3rd Prayer, No. 6, page 6.",
        )
        self.assertEqual(
            by_id["sancti.11_21_presentation_bvm.mass_reference"]["text"],
            "Mass, Salve, No. V., page 290, but with the proper Collect there provided. In the Preface, No. 10, page 17, insert, 'on the Presentation.'",
        )
        self.assertEqual(
            by_id["sancti.11_18_dedication_of_sts_peter_and_paul.mass_reference"]["text"],
            "Mass, Terribilis, page 351.",
        )
        self.assertEqual(
            by_id["sancti.10_26_st_evaristus.mass_reference"]["text"],
            "Mass, Statuit, page 298.",
        )
        self.assertIn("JUDICANT Sancti gentes, et dominantur populis:", by_id["sancti.10_31_vigil_of_all_saints.introit"]["latin_text"])
        self.assertIn("Lord their God shall reign for ever.", by_id["sancti.10_31_vigil_of_all_saints.introit"]["text"])
        self.assertIn("see 'Vigils,' p. 5.", by_id["sancti.10_31_vigil_of_all_saints.collect"]["text"])
        self.assertIn("continue to be a protection unto Thy Church", by_id["sancti.11_04_st_charles_borromeo.collect"]["text"])
        self.assertIn("ortae de tribu Juda", by_id["sancti.10_07_most_holy_rosary.gradual"]["latin_text"])
        self.assertIn('substituting "on this solemnity" or "on this festival."', by_id["sancti.10_07_most_holy_rosary.secret"]["rubrics"][0])
        self.assertTrue(by_id["sancti.10_07_most_holy_rosary.secret"]["text"].startswith("DO Thou, we beseech Thee"))
        self.assertNotIn("3rd Prayer", " ".join(by_id["sancti.10_07_most_holy_rosary.commemoration_collect"].get("rubrics", [])))
        self.assertIn("St. Mark is Sacerdotes, p. 325", " ".join(by_id["sancti.10_07_most_holy_rosary.commemoration_postcommunion_02"].get("rubrics", [])))
        self.assertIn("I speak of my works", by_id["sancti.10_07_most_holy_rosary.introit"]["text"])
        self.assertIn("Filium Dei. Ps.", by_id["sancti.10_07_most_holy_rosary.introit"]["latin_text"])
        self.assertIn("page 313", by_id["sancti.10_05_sts_placid_and_companions.mass_reference"]["text"])
        self.assertIn("Gradual, No. 3, page 296", by_id["sancti.10_18_st_luke.gradual"]["text"])
        self.assertIn("from danger. Through &c.", by_id["sancti.10_18_st_luke.postcommunion"]["text"])
        self.assertIn("graciously accept this Sacrifice:", by_id["sancti.10_20_st_john_cantius.secret"]["text"])
        self.assertTrue(by_id["sancti.10_20_st_john_cantius.postcommunion"]["text"].startswith("WE, who have feasted"))
        self.assertIn("Oct. 13.", " ".join(by_id["sancti.10_20_st_john_cantius.introit"].get("rubrics", [])))
        self.assertIn("p. 525.", by_id["sancti.10_24_st_raphael.offertory"]["text"])
        self.assertIn("mystical Offerings and joys, beseech Thee", by_id["sancti.10_25_sts_chrysanthus_and_daria.postcommunion"]["text"])
        self.assertIn("page 313.", by_id["sancti.11_10_st_andrew_avellino.commemoration_secret"]["text"])
        self.assertNotIn("St. Justus", by_id["sancti.11_10_st_andrew_avellino.commemoration_secret"]["text"])
        self.assertIn("page 63.", by_id["sancti.11_14_st_josaphat.epistle"]["text"])
        self.assertIn("and mine know me.", by_id["sancti.11_14_st_josaphat.communion"]["text"])
        self.assertIn("page 298.", " ".join(by_id["sancti.11_19_st_elizabeth_of_hungary.collect"].get("rubrics", [])))
        self.assertIn("WE, who now reverently offer", by_id["sancti.11_26_st_silvester_abbot.secret"]["text"])

        # Option A skipped-spread pp. 552-552A archival notes and clean citations
        crys_sec = by_id["sancti.11_24_st_john_of_the_cross.commemoration_secret"]
        self.assertEqual(
            crys_sec.get("notes"),
            ["Transcribed from the 1910 Fifteenth Edition R. and T. Washbourne sibling scan (p. 552) for the single spread omitted by the Twenty-first Edition camera scan."],
        )
        self.assertIsNone(crys_sec.get("citations"))
        silv_ref = by_id["sancti.11_26_st_silvester_abbot.mass_reference"]
        self.assertEqual(
            silv_ref.get("notes"),
            ["Transcribed from the 1910 Fifteenth Edition R. and T. Washbourne sibling scan (p. 552) for the single spread omitted by the Twenty-first Edition camera scan."],
        )
        self.assertEqual(
            {c["target"] for c in silv_ref.get("citations", [])},
            {"roman-missal:commune.abbots.introit"},
        )
        silv_pc = by_id["sancti.11_26_st_silvester_abbot.postcommunion"]
        self.assertIn("p. 552A", silv_pc["notes"][0])
        self.assertIn("Nov. 27. In England", silv_pc["rubrics"][0])
        self.assertIn("Nov. 28. In England", silv_pc["rubrics"][0])

        # Active forward intra-Sanctoral links into Oct-Nov; no false 05_15 -> 11_26 link
        self.assertIn(
            "roman-missal:sancti.11_01_all_saints.gospel",
            {c["target"] for c in s04["sancti.06_05_st_boniface_of_mainz.gospel"].get("citations", [])},
        )
        self.assertNotIn(
            "roman-missal:sancti.11_26_st_silvester_abbot.mass_reference",
            {c["target"] for c in s04["sancti.05_15_st_john_baptist_de_la_salle.mass_reference"].get("citations", [])},
        )
        self.assertIn(
            "roman-missal:sancti.11_01_all_saints.gospel",
            {c["target"] for c in by_id["sancti.07_30_sts_abdon_and_sennen.gospel"].get("citations", [])},
        )
        self.assertIn(
            "roman-missal:sancti.10_04_st_francis_of_assisi.introit",
            {c["target"] for c in by_id["sancti.09_17_stigmata_of_st_francis.introit"].get("citations", [])},
        )
        self.assertIn(
            "roman-missal:sancti.10_04_st_francis_of_assisi.epistle",
            {c["target"] for c in by_id["sancti.09_17_stigmata_of_st_francis.mass_reference"].get("citations", [])},
        )
        self.assertIn(
            "roman-missal:sancti.10_04_st_francis_of_assisi.offertory",
            {c["target"] for c in by_id["sancti.09_17_stigmata_of_st_francis.mass_reference"].get("citations", [])},
        )
        self.assertIn(
            "roman-missal:sancti.10_01_st_remigius.mass_reference",
            {c["target"] for c in by_id["sancti.09_30_st_jerome.postcommunion"].get("citations", [])},
        )

    def test_sancti_manual_part_and_node_override_mechanism(self) -> None:
        import missal_sancti_repairs as repairs

        parts = repairs.manual_parts("sancti.01_21_st_agnes")
        self.assertEqual(parts[0][0], "introit")
        self.assertEqual({p[1] for p in parts} - {"ref", "text", "chant", "reading"}, set())
        self.assertEqual(repairs.manual_parts("sancti.12_08_immaculate_conception"), [])
        parsed = repairs._parse_manual("[x.y]\na | text | Hello |  | Rub one \u00b6 Rub two\nb | ref | Stub")
        self.assertEqual(parsed["x.y"][0], ("a", "text", "Hello", "", ("Rub one", "Rub two")))
        self.assertEqual(parsed["x.y"][1][4], ())
        with self.assertRaises(ValueError):
            repairs._parse_manual("[x.y]\na | bogus | Hello")
        self.assertEqual(
            [m.mass_id for m in missal_sancti_spec.specs_for_slice(2, ("02",))][0], "sancti.02_01_st_ignatius_of_antioch"
        )

    def test_sancti_scripture_readings_align_to_douay_rheims_targets(self) -> None:
        nodes = {n["id"].split(":", 1)[1]: n for n in self.sancti["nodes"]}

        def dr_targets(local_id: str) -> list[str]:
            targets: list[str] = []
            for cit in nodes[local_id].get("citations", []):
                targets.extend(cit.get("targets") or [cit["target"]])
            return [t for t in targets if t.startswith("douay-rheims:")]

        self.assertIn("douay-rheims:Luke.1.26", dr_targets("sancti.12_08_immaculate_conception.gospel"))
        self.assertIn("douay-rheims:Prov.8.22", dr_targets("sancti.12_08_immaculate_conception.lesson"))
        self.assertIn("douay-rheims:Rom.10.10", dr_targets("sancti.11_30_st_andrew.epistle"))
        self.assertIn("douay-rheims:Matt.4.18", dr_targets("sancti.11_30_st_andrew.gospel"))
        self.assertIn("douay-rheims:John.1.35", dr_targets("sancti.11_29_vigil_of_st_andrew.gospel"))
        self.assertIn("douay-rheims:Mark.16.15", dr_targets("sancti.12_03_st_francis_xavier.gospel"))
        self.assertIn("douay-rheims:Heb.13.7", dr_targets("sancti.12_06_st_nicholas.epistle"))
        # printed liturgical incipits and restored Douay-Rheims wording
        gospel = nodes["sancti.11_29_vigil_of_st_andrew.gospel"]["text"]
        self.assertTrue(gospel.startswith("AT that time: John stood"))
        self.assertIn("Behold the Lamb of God", gospel)
        self.assertIn("Nathanael", gospel)
        epistle = nodes["sancti.11_30_st_andrew.epistle"]["text"]
        self.assertIn("BRETHREN, With the heart we believe unto justice", epistle)
        self.assertIn("How beautiful are the feet of them that preach the gospel of peace", epistle)

    def test_sancti_text_has_no_residual_scan_noise_characters(self) -> None:
        for node in self.sancti["nodes"]:
            for fld in ("title", "text", "latin_text", "latin_incipit", "rubrics", "notes"):
                val = node.get(fld)
                for s in val if isinstance(val, list) else ([val] if isinstance(val, str) else []):
                    for ch in ("%", "@", "|", "^", "~", "*", "$", "#", "\u00b6"):
                        self.assertNotIn(ch, s, f"Scan noise {ch!r} in {node['id']} [{fld}]")

    def test_sancti_cross_references_target_emitted_nodes_only(self) -> None:
        import ingest_roman_missal as ingest

        valid_dr = ingest.load_douay_rheims_node_ids(REPO_ROOT)
        node_ids = self._all_node_ids()
        internal: list[str] = []
        for node in self.sancti["nodes"]:
            for cit in node.get("citations", []):
                for target in cit.get("targets") or [cit["target"]]:
                    if target.startswith("roman-missal:"):
                        self.assertIn(target, node_ids, f"broken edge from {node['id']}")
                        internal.append(target)
                    else:
                        self.assertIn(target, valid_dr, f"unknown Scripture target from {node['id']}")
        self.assertTrue(any(t.startswith("roman-missal:commune.") for t in internal))
        self.assertTrue(any(t.startswith("roman-missal:ordo.prefaces.") for t in internal))
        self.assertTrue(any(t.startswith("roman-missal:ordo.preparatory.") for t in internal))
        # forward links to later slices stay inactive until those Masses are emitted
        self.assertTrue([t for t in internal if t.startswith("roman-missal:sancti.03_")])
        self.assertTrue([t for t in internal if t.startswith("roman-missal:sancti.04_")])
        self.assertTrue([t for t in internal if t.startswith("roman-missal:sancti.05_")])
        self.assertTrue([t for t in internal if t.startswith("roman-missal:sancti.06_")])
        thomas = [n for n in self.sancti["nodes"] if n["id"] == "roman-missal:sancti.12_21_st_thomas.postcommunion"][0]
        targets = {c["target"] for c in thomas["citations"]}
        self.assertTrue(any(t.startswith("roman-missal:christmas_vigil.") for t in targets))

    def test_sancti_reference_stubs_and_commemorations_are_separate_nodes(self) -> None:
        titles = {n["id"].split(":", 1)[1]: n["title"] for n in self.sancti["nodes"]}
        self.assertEqual(titles["sancti.12_11_st_damasus.gradual"], "Gradual (Reference)")
        self.assertEqual(titles["sancti.12_11_st_damasus.collect"], "Collect")
        self.assertEqual(titles["sancti.11_29_vigil_of_st_andrew.commemoration_collect"], "Commemoration Collect")
        self.assertEqual(titles["sancti.12_09_octave_immaculate_conception_day2.mass_reference"], "Mass Reference")
        text = next(
            n["text"] for n in self.sancti["nodes"] if n["id"] == "roman-missal:sancti.12_11_st_damasus.gradual"
        )
        self.assertEqual(text, "Ecce sacerdos, page 324.")

    def test_zero_placeholder_or_unverified_notes_across_roman_missal(self) -> None:
        for payload in (
            self.intro,
            self.ordo,
            self.tempora_early,
            self.tempora_late,
            self.sancti,
            self.sancti_summer,
            self.commune,
            self.votive,
        ):
            for node in payload["nodes"]:
                for note in node.get("notes") or ():
                    low = note.lower()
                    self.assertNotIn("placeholder", low, f"Placeholder note left on {node['id']}")
                    self.assertNotIn(
                        "not a verified transcription",
                        low,
                        f"Unverified transcription note left on {node['id']}",
                    )

    def test_sancti_iiif_page_verified_regressions_dec_and_jan(self) -> None:
        nodes = {n["id"].split(":", 1)[1]: n for n in self.sancti["nodes"]}

        # Dec. 11 St. Damasus: verified printed page references (325 and 345)
        self.assertEqual(nodes["sancti.12_11_st_damasus.offertory"]["text"], "Inveni David, page 325.")
        self.assertEqual(
            {c["target"] for c in nodes["sancti.12_11_st_damasus.offertory"]["citations"]},
            {"roman-missal:commune.confessor_bishop_1.offertory"},
        )
        self.assertEqual(nodes["sancti.12_11_st_damasus.secret"]["text"], "May the offering &c., page 345.")
        self.assertEqual(
            {c["target"] for c in nodes["sancti.12_11_st_damasus.secret"]["citations"]},
            {"roman-missal:commune.virgin_not_martyr_1.secret"},
        )

        # Dec. 21 St. Thomas: verified Eph. 2 wording and calendar pointer ranges
        self.assertIn("fellow-citizens with the Saints", nodes["sancti.12_21_st_thomas.epistle"]["text"])
        self.assertNotIn("Alleluia", nodes["sancti.12_21_st_thomas.communion"]["text"])
        self.assertIn("Dec. 24 to 31. See pages 48 to 67.", nodes["sancti.12_21_st_thomas.postcommunion"]["rubrics"])
        self.assertIn("Jan. 1 to 10. See pages 68 to 72.", nodes["sancti.12_21_st_thomas.postcommunion"]["rubrics"])

        # Dec. 5 St. Birinus (not Eirinus) and Dec. 3 Communion Beatus servus
        self.assertIn("St. Birinus", nodes["sancti.12_05_commem_st_sabbas.mass_reference"]["text"])
        self.assertEqual(nodes["sancti.12_03_st_francis_xavier.communion"]["text"], "Beatus servus &c., page 333.")

        # Nov. 30 St. Andrew Post-Communion stays a single merged prayer
        self.assertNotIn("sancti.11_30_st_andrew.commemoration_postcommunion", nodes)
        self.assertIn(
            "rejoicing in the festival of blessed Andrew: and, we beseech Thee",
            nodes["sancti.11_30_st_andrew.postcommunion"]["text"],
        )

        # Jan. 15 St. Paul the First Hermit: Collect ref p. 332 and Commem. of St. Maurus
        self.assertEqual(
            nodes["sancti.01_15_st_paul_first_hermit.collect"]["text"],
            "Collect, O God, Who year by year &c., with the corresponding Secret and P. Com., page 332.",
        )
        maurus = nodes["sancti.01_15_st_paul_first_hermit.commemoration_collect"]
        self.assertEqual(maurus["text"], "From the Mass, page 337; but Secret, Grant us, page 336.")
        self.assertEqual(maurus["rubrics"], ["Commemoration of St. Maurus, Abbot."])
        self.assertEqual(
            {c["target"] for c in maurus["citations"]},
            {"roman-missal:commune.abbots.collect", "roman-missal:commune.confessor_not_bishop_2.secret"},
        )

        # Jan. 16 St. Marcellus: Matt. 16 p. 302 and exact Postcommunion wording
        marcellus_gospel = nodes["sancti.01_16_st_marcellus.gospel"]
        self.assertEqual(marcellus_gospel["text"], "Gospel, Matt. 16. If any man will come, page 302.")
        self.assertEqual(
            {c["target"] for c in marcellus_gospel["citations"]},
            {"douay-rheims:Matt.16", "roman-missal:commune.one_martyr_bishop_2.gospel"},
        )
        self.assertEqual(
            nodes["sancti.01_16_st_marcellus.postcommunion"]["text"],
            "HAVING satisfied Thy household, O Lord, with sacred Gifts, do Thou ever comfort us, we beseech Thee, by his intercession whose festival we celebrate. Through &c.",
        )

        # Jan. 17 St. Antony: printed rubric reference and resolved citations
        antony = nodes["sancti.01_17_st_antony.mass_reference"]
        self.assertEqual(antony["text"], "Mass, Os Justi, page 337; but with Gospel, Luke 12, page 331.")
        self.assertEqual(
            {c["target"] for c in antony["citations"]},
            {
                "douay-rheims:Luke.12",
                "roman-missal:commune.abbots.introit",
                "roman-missal:commune.confessor_not_bishop_1.gospel",
            },
        )

    @unittest.skipUnless(
        (REPO_ROOT / ".cache" / "roman-missal" / "romanmissaladapt00unknuoft_chocr.html.gz").is_file(),
        "scan cache not present",
    )
    def test_sancti_ingest_is_idempotent_against_the_committed_file(self) -> None:
        import missal_hocr as hocr
        from citations import CitationParser
        from versification import VersificationCatalog

        cache = REPO_ROOT / ".cache" / "roman-missal"
        raw_pages = hocr.parse_hocr_pages(cache / "romanmissaladapt00unknuoft_chocr.html.gz")
        parser = CitationParser(catalog=VersificationCatalog(REPO_ROOT / "corpus" / "versification"))
        valid_dr = ingest_roman_missal.load_douay_rheims_node_ids(REPO_ROOT)
        first = ingest_roman_missal.ingest_sancti_winter_spring(raw_pages, {}, parser, valid_dr)
        second = ingest_roman_missal.ingest_sancti_winter_spring(raw_pages, {}, parser, valid_dr)
        self.assertEqual(first, second)
        self.assertEqual([n["id"] for n in first["nodes"]], [n["id"] for n in self.sancti["nodes"]])
        for fresh, committed in zip(first["nodes"], self.sancti["nodes"]):
            self.assertEqual(fresh.get("text"), committed.get("text"))
            self.assertEqual(fresh.get("latin_text"), committed.get("latin_text"))

    def test_hardened_ocr_audit_zero_hits_and_negative_detection(self) -> None:
        clean_hits = ingest_roman_missal.run_ocr_audit(
            REPO_ROOT,
            [self.intro, self.ordo, self.tempora_early, self.tempora_late, self.sancti, self.sancti_summer, self.commune, self.votive],
        )
        self.assertEqual(clean_hits, [], f"Expected 0 OCR audit hits, got: {clean_hits[:10]}")

        synthetic_bad = {
            "division": "tempora",
            "nodes": [
                {
                    "id": "roman-missal:synthetic.ocr_test",
                    "title": "Synthetic Audit Check",
                    "text": (
                        "Sumrnarj HOD ore I'., Domine fallDuub O'er the Cross Giv'n to heav'n "
                        "price $5 item#1 test & also 1 delivered bad,, punct.. end;. next:. "
                        "word., in abjectio abluuntur absconderunt Collect. GOD grant no period"
                    ),
                    "latin_text": "0 Domine vobiscum",
                    "rubrics": ["Eanivr-l )a y *bad"],
                }
            ],
        }
        bad_hits = ingest_roman_missal.run_ocr_audit(REPO_ROOT, [synthetic_bad])
        joined = "\n".join(bad_hits)
        self.assertIn("Sumrnarj", joined)
        self.assertIn("HOD", joined)
        self.assertIn("fallDuub", joined)
        self.assertIn("apostrophe-punct", joined)
        self.assertIn("Eanivr", joined)
        self.assertIn("char-noise", joined)
        self.assertIn("stray-ampersand", joined)
        self.assertIn("stray-asterisk", joined)
        self.assertIn("malformed-punct", joined)
        self.assertIn("malformed-ellipsis", joined)
        self.assertIn("bad-period-comma", joined)
        self.assertIn("standalone-digit-letter", joined)
        self.assertIn("latin-bleed", joined)
        self.assertIn("embedded-part-header", joined)
        self.assertIn("truncated-ending", joined)
        # Strict drop-cap, inline-bleed, body page-8xx, and reconstruction-note checks run by default since #65.
        strict_synthetic = {
            "division": "commune",
            "nodes": [
                {
                    "id": "roman-missal:commune.synthetic.collect",
                    "title": "Collect",
                    "text": "GOD, Who on this day didst guide Thy Church, page 842.",
                    "notes": ["Transcription status: reconstructed from OCR."],
                }
            ],
        }
        strict_joined = "\n".join(ingest_roman_missal.run_ocr_audit(REPO_ROOT, [strict_synthetic]))
        self.assertIn("missing-dropcap", strict_joined)
        self.assertIn("body-page-8xx", strict_joined)
        self.assertIn("reconstruction-note", strict_joined)
        # Victorian poetic elisions must not trigger false unknown-english warnings.
        self.assertNotIn("'er'", joined)
        self.assertNotIn("'Giv'", joined)
        self.assertNotIn("'heav'", joined)

    def test_zero_em_dashes_or_unclean_ocr_characters_in_emitted_json(self) -> None:
        for payload in (
            self.intro,
            self.ordo,
            self.tempora_early,
            self.tempora_late,
            self.sancti,
            self.sancti_summer,
            self.commune,
            self.votive,
        ):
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
