#!/usr/bin/env python3
"""
Unit tests for `pipeline/missal_page_helper.py` and `--strict-dropcaps` integration
in `pipeline/ingest_roman_missal.py`.

Runs strictly offline using local temporary fixtures and `unittest.mock`:
zero live HTTP calls and zero requirement for the `tesseract` binary in CI.
"""

from __future__ import annotations

import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

PIPELINE_DIR = Path(__file__).resolve().parent
if str(PIPELINE_DIR) not in sys.path:
    sys.path.insert(0, str(PIPELINE_DIR))

import ingest_roman_missal  # noqa: E402
import missal_page_helper  # noqa: E402
import missal_sancti_spec  # noqa: E402


class TestIiifAndSanctiLeafMapping(unittest.TestCase):
    """Test 0-based chOCR leaf to 1-based IIIF URL mapping and Sanctoral slice/month lookup."""

    def test_iiif_url_mapping_converts_0based_to_1based(self) -> None:
        self.assertEqual(
            missal_page_helper.iiif_url_for_leaf(483),
            "https://iiif.archive.org/iiif/romanmissaladapt00unknuoft$484/full/full/0/default.jpg",
        )
        self.assertEqual(
            missal_page_helper.iiif_url_for_leaf(486),
            "https://iiif.archive.org/iiif/romanmissaladapt00unknuoft$487/full/full/0/default.jpg",
        )
        self.assertEqual(
            missal_page_helper.iiif_url_for_leaf(0),
            "https://iiif.archive.org/iiif/romanmissaladapt00unknuoft$1/full/full/0/default.jpg",
        )
        with self.assertRaises(ValueError):
            missal_page_helper.iiif_url_for_leaf(-1)
        with self.assertRaises(ValueError):
            missal_page_helper.iiif_url_for_leaf(True)  # type: ignore[arg-type]

    def test_parse_leaf_spec_ranges_and_deduplication(self) -> None:
        self.assertEqual(missal_page_helper.parse_leaf_spec("486,475-477,476"), [475, 476, 477, 486])
        for bad in ("", "480-475", "abc", "-1"):
            with self.assertRaises(ValueError):
                missal_page_helper.parse_leaf_spec(bad)

    def test_resolve_sancti_leaves_by_slice_and_month(self) -> None:
        slice1_leaves, slice1_specs = missal_page_helper.resolve_sancti_leaves(slice_no=1)
        expected_slice1 = missal_sancti_spec.specs_for_slice(1)
        self.assertEqual(len(slice1_specs), len(expected_slice1))
        self.assertEqual(slice1_leaves, list(range(475, 486)))

        jan_leaves, jan_specs = missal_page_helper.resolve_sancti_leaves(slice_no=2, month="1")
        self.assertTrue(all(s.feast_date.startswith("01-") for s in jan_specs))
        self.assertEqual(jan_leaves[0], 485)
        self.assertEqual(jan_leaves[-1], 497)

        feb_leaves, feb_specs = missal_page_helper.resolve_sancti_leaves(month="02")
        self.assertTrue(all(s.feast_date.startswith("02-") for s in feb_specs))
        self.assertEqual(feb_leaves[0], 497)
        self.assertEqual(feb_leaves[-1], 511)

        jul_leaves, jul_specs = missal_page_helper.resolve_sancti_leaves(month="07")
        self.assertTrue(all(s.feast_date.startswith("07-") for s in jul_specs))
        self.assertEqual(jul_leaves[0], 570)
        self.assertEqual(jul_leaves[-1], 594)

        slice5_leaves, slice5_specs = missal_page_helper.resolve_sancti_leaves(slice_no=5)
        self.assertEqual(len(slice5_specs), len(jul_specs))
        self.assertEqual(slice5_leaves, jul_leaves)

        aug_leaves, aug_specs = missal_page_helper.resolve_sancti_leaves(slice_no=6, month="8")
        self.assertTrue(all(s.feast_date.startswith("08-") for s in aug_specs))
        self.assertEqual(aug_leaves[0], 594)
        self.assertEqual(aug_leaves[-1], 617)

        sep_leaves, sep_specs = missal_page_helper.resolve_sancti_leaves(slice_no=7, month="9")
        self.assertTrue(all(s.feast_date.startswith("09-") for s in sep_specs))
        self.assertEqual(len(sep_specs), 24)
        self.assertEqual(sep_leaves[0], 617)
        self.assertEqual(sep_leaves[-1], 633)

        oct_leaves, oct_specs = missal_page_helper.resolve_sancti_leaves(slice_no=8, month="10")
        self.assertTrue(all(s.feast_date.startswith("10-") for s in oct_specs))
        self.assertEqual(len(oct_specs), 24)
        self.assertEqual(oct_leaves[0], 633)
        self.assertEqual(oct_leaves[-1], 650)

        nov_leaves, nov_specs = missal_page_helper.resolve_sancti_leaves(slice_no=9, month="11")
        self.assertTrue(all(s.feast_date.startswith("11-") for s in nov_specs))
        self.assertEqual(len(nov_specs), 23)
        self.assertEqual(nov_leaves[0], 650)
        self.assertEqual(nov_leaves[-1], 660)

        with self.assertRaises(ValueError):
            missal_page_helper.resolve_sancti_leaves(month="13")
        with self.assertRaises(ValueError):
            missal_page_helper.resolve_sancti_leaves(slice_no=10)
        with self.assertRaises(ValueError):
            missal_page_helper.resolve_sancti_leaves()


class TestCacheAndTesseractRunner(unittest.TestCase):
    """Test offline IIIF image caching, Washbourne download mocking, and Tesseract graceful failure."""

    def test_fetch_iiif_page_image_uses_mocked_http_and_reuses_cache(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cache_dir = Path(tmp) / "cache"
            fake_bytes = b"\xff\xd8\xff\xe0FAKEJPEG"
            resp_ctx = mock.MagicMock()
            resp_ctx.__enter__.return_value = io.BytesIO(fake_bytes)
            resp_ctx.__exit__.return_value = False

            with mock.patch("missal_page_helper.urllib.request.urlopen", return_value=resp_ctx) as mock_open:
                path1 = missal_page_helper.fetch_iiif_page_image(483, cache_dir)
                self.assertEqual(path1, cache_dir / "pages" / "leaf_0483.jpg")
                self.assertEqual(path1.read_bytes(), fake_bytes)
                req_arg = mock_open.call_args.args[0]
                self.assertEqual(
                    req_arg.full_url,
                    "https://iiif.archive.org/iiif/romanmissaladapt00unknuoft$484/full/full/0/default.jpg",
                )
                # Second call must reuse cache without calling urlopen again.
                path2 = missal_page_helper.fetch_iiif_page_image(483, cache_dir)
                self.assertEqual(path1, path2)
                self.assertEqual(mock_open.call_count, 1)

            with self.assertRaises(FileNotFoundError):
                missal_page_helper.fetch_iiif_page_image(486, cache_dir, skip_download=True)

    def test_download_washbourne_1910_caches_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cache_dir = Path(tmp) / "cache"
            sample = b"Sample Washbourne 1910 OCR text.\n"
            resp_ctx = mock.MagicMock()
            resp_ctx.__enter__.return_value = io.BytesIO(sample)
            resp_ctx.__exit__.return_value = False

            with mock.patch("missal_page_helper.urllib.request.urlopen", return_value=resp_ctx) as mock_open:
                out = missal_page_helper.download_washbourne_1910(cache_dir)
                self.assertEqual(out, cache_dir / "bwb_T5-CWQ-190_djvu.txt")
                self.assertEqual(out.read_bytes(), sample)
                req_arg = mock_open.call_args.args[0]
                self.assertEqual(
                    req_arg.full_url,
                    "https://archive.org/download/bwb_T5-CWQ-190/bwb_T5-CWQ-190_djvu.txt",
                )
                # Cached call skips network.
                missal_page_helper.download_washbourne_1910(cache_dir)
                self.assertEqual(mock_open.call_count, 1)

    def test_run_tesseract_missing_binary_fails_gracefully(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cache_dir = Path(tmp) / "cache"
            img = cache_dir / "pages" / "leaf_0483.jpg"
            img.parent.mkdir(parents=True, exist_ok=True)
            img.write_bytes(b"FAKEJPEG")

            with mock.patch("missal_page_helper.shutil.which", return_value=None):
                with self.assertRaises(RuntimeError) as ctx:
                    missal_page_helper.run_tesseract_on_image(img, cache_dir, 483)
                msg = str(ctx.exception)
                self.assertIn("tesseract", msg.lower())
                self.assertIn("eng+lat", msg)

            # CLI also exits cleanly with code 1 and clear stderr message.
            stderr_buf = io.StringIO()
            with (
                mock.patch("missal_page_helper.shutil.which", return_value=None),
                mock.patch("sys.stderr", stderr_buf),
            ):
                rc = missal_page_helper.main(
                    [
                        "--cache-dir",
                        str(cache_dir),
                        "--leaves",
                        "483",
                        "--skip-download",
                        "--ocr",
                        "--no-chocr",
                    ]
                )
            self.assertEqual(rc, 1)
            self.assertIn("tesseract", stderr_buf.getvalue().lower())

    def test_run_tesseract_invokes_eng_lat_and_caches_txt_and_hocr(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cache_dir = Path(tmp) / "cache"
            img = cache_dir / "pages" / "leaf_0483.jpg"
            img.parent.mkdir(parents=True, exist_ok=True)
            img.write_bytes(b"FAKEJPEG")

            def fake_run(cmd: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
                if "hocr" in cmd:
                    return subprocess.CompletedProcess(cmd, 0, stdout='<div class="ocr_page">OK</div>', stderr="")
                return subprocess.CompletedProcess(cmd, 0, stdout="O GOD, who on this day", stderr="")

            with (
                mock.patch("missal_page_helper.shutil.which", return_value="/usr/bin/tesseract"),
                mock.patch("missal_page_helper.subprocess.run", side_effect=fake_run) as mock_run,
            ):
                txt_path, txt = missal_page_helper.run_tesseract_on_image(
                    img, cache_dir, 483, output_hocr=True
                )
                self.assertEqual(txt, "O GOD, who on this day")
                self.assertTrue(txt_path.is_file())
                self.assertTrue((cache_dir / "tesseract" / "leaf_0483.hocr").is_file())
                self.assertEqual(mock_run.call_count, 2)
                self.assertEqual(mock_run.call_args_list[0].args[0], ["/usr/bin/tesseract", str(img), "stdout", "-l", "eng+lat"])
                self.assertEqual(
                    mock_run.call_args_list[1].args[0],
                    ["/usr/bin/tesseract", str(img), "stdout", "-l", "eng+lat", "hocr"],
                )

                # Cached second call does not re-invoke subprocess.run.
                _, cached_txt = missal_page_helper.run_tesseract_on_image(
                    img, cache_dir, 483, output_hocr=True
                )
                self.assertEqual(cached_txt, "O GOD, who on this day")
                self.assertEqual(mock_run.call_count, 2)


class TestStrictAuditorsAndWashbourneDiff(unittest.TestCase):
    """Test missing drop-cap, inline bleed, body page-8xx, reconstruction-note, and diff checks."""

    def test_find_missing_dropcaps_english_and_latin(self) -> None:
        bad_en = [
            "GOD, Who on this day didst teach the hearts.",
            "GOD, who to the Three Children didst render harmless the flames.",
            "LORD, Thou hast been made our refuge.",
            "LMIGHTY and everlasting God.",
            "RAISE the Lord, all ye nations.",
            "ERCIFULLY hear our prayers.",
            "RANT, we beseech Thee, O Lord.",
            "ECEIVE, O Lord, our offerings.",
            "WILL exult in Jerusalem, and rejoice in my people.",
        ]
        for sample in bad_en:
            hits = missal_page_helper.find_missing_dropcaps("roman-missal:test.collect", "text", sample)
            self.assertEqual(len(hits), 1, f"Expected missing-dropcap hit for {sample!r}")

        bad_la = [
            "EUS, qui hodierna die.",
            "OMINE, Deus noster.",
            "ONCEDE, quaesumus.",
            "RAESTA, quaesumus, omnipotens Deus.",
        ]
        for sample in bad_la:
            hits = missal_page_helper.find_missing_dropcaps("roman-missal:test.collect", "latin_text", sample)
            self.assertEqual(len(hits), 1, f"Expected Latin missing-dropcap hit for {sample!r}")

        # Legitimate openings must not false-positive.
        good_en = [
            "O GOD, Who on this day didst teach the hearts.",
            "O LORD, Thou hast been made our refuge.",
            "GOD, who at sundry times and in many ways, spoke to the fathers.",
            "GOD in His holy place; God Who maketh men of one mind.",
            "ALMIGHTY and everlasting God.",
            "I WILL exult in Jerusalem, and rejoice in my people.",
            "WILL.",
        ]
        for sample in good_en:
            self.assertEqual(
                missal_page_helper.find_missing_dropcaps("roman-missal:test.epistle", "text", sample),
                [],
                f"Unexpected missing-dropcap hit for {sample!r}",
            )

    def test_find_inline_dropcap_bleed_and_false_positive_guards(self) -> None:
        bad_cases = [
            "With this yearly V/ expectation of our salvation.",
            "Look graciously I/ hear our prayers.",
            "We have received Thy i V mercy, O God.",
            "Appeased, O Lord, by tin D prayers and offerings.",
            "In the humility of Thy Son hast V raised up a fallen world.",
            "People of Sion, behold A the Lord shall come.",
            "All things were in f quiet silence.",
        ]
        for sample in bad_cases:
            hits = missal_page_helper.find_inline_dropcap_bleed("roman-missal:test.collect", "text", sample)
            self.assertGreaterEqual(len(hits), 1, f"Expected bleed hit for {sample!r}")

        # Valid prose, Table of Clashing Feasts column labels, and intro clause ranges must pass cleanly.
        self.assertEqual(
            missal_page_helper.find_inline_dropcap_bleed(
                "roman-missal:test.collect", "text", "When I was a child, O Lord, I spoke as a child."
            ),
            [],
        )
        self.assertEqual(
            missal_page_helper.find_inline_dropcap_bleed(
                "roman-missal:intro.precedence.clashing_table_and_key",
                "text",
                "But suppression of B during Lent and Mass of A.",
            ),
            [],
        )
        self.assertEqual(
            missal_page_helper.find_inline_dropcap_bleed(
                "roman-missal:intro.notes.note_10_masses_for_the_dead",
                "text",
                "See directions in clauses a to g of the Table.",
            ),
            [],
        )

    def test_find_body_page_8xx_skips_intro_and_appendix_refs(self) -> None:
        self.assertEqual(
            len(
                missal_page_helper.find_body_page_8xx(
                    "roman-missal:commune.virgin_not_martyr_2.gospel",
                    "text",
                    "Gospel: Matt. 13, page 842.",
                    division="commune",
                )
            ),
            1,
        )
        self.assertEqual(
            len(
                missal_page_helper.find_body_page_8xx(
                    "roman-missal:sancti.02_03_st_blase.collect",
                    "rubrics",
                    "See p. 812 for the remainder.",
                    division="sancti",
                )
            ),
            1,
        )
        self.assertEqual(
            missal_page_helper.find_body_page_8xx(
                "roman-missal:intro.calendar.13_regional_and_clergy_appendices",
                "text",
                "United States of America (p. 821), Canada (p. 833).",
                division="intro",
            ),
            [],
        )
        self.assertEqual(
            missal_page_helper.find_body_page_8xx(
                "roman-missal:sancti.02_26_st_ethelbert.mass_reference",
                "notes",
                "In England, see Appendix, p. 821.",
                division="sancti",
            ),
            [],
        )

    def test_find_reconstruction_notes(self) -> None:
        notes = [
            "Transcription status: reconstructed. Rebuilt from surviving OCR.",
            "Transcription status: placeholder for St. Antony.",
            "Warning: this passage is not a verified transcription.",
            "Verified directly against page image L0483.",
        ]
        hits = missal_page_helper.find_reconstruction_notes("roman-missal:sancti.01_17_st_antony.introit", notes)
        self.assertEqual(len(hits), 3)

    def test_find_repeated_words_and_prefix_duplications(self) -> None:
        nid = "roman-missal:sancti.02_12_seven_holy_founders.gradual"
        self.assertEqual(
            len(
                missal_page_helper.find_repeated_words(
                    nid, "text", "Alleluia, alleluia. Their Their wisdom let the people tell forth:"
                )
            ),
            1,
        )
        self.assertEqual(
            len(
                missal_page_helper.find_repeated_words(
                    nid, "latin_text", "Alleluia, alleluia. Alleluia, alleluia. Sapientiam ipsorum"
                )
            ),
            1,
        )
        self.assertEqual(
            len(
                missal_page_helper.find_repeated_words(
                    "roman-missal:sancti.02_02_purification_bvm.collect",
                    "text",
                    "in the sub substance of our flesh, under the ap appearance of a dove",
                )
            ),
            2,
        )
        self.assertEqual(
            len(
                missal_page_helper.find_repeated_words(
                    "roman-missal:sancti.02_02_purification_bvm.collect",
                    "text",
                    "to de destroy all flesh",
                )
            ),
            1,
        )
        # Adjacent duplicated 2-letter English function words (case-insensitive) must be flagged.
        self.assertEqual(
            len(
                missal_page_helper.find_repeated_words(
                    "roman-missal:sancti.09_18_st_joseph_of_cupertino.offertory",
                    "text",
                    "and my my prayer shall be turned into my bosom.",
                )
            ),
            1,
        )
        self.assertEqual(
            len(
                missal_page_helper.find_repeated_words(
                    "roman-missal:advent_2.gospel",
                    "text",
                    "when John had heard in In prison the works",
                )
            ),
            1,
        )
        # 2-letter English duplicate rule must not fire on Latin fields.
        self.assertEqual(
            missal_page_helper.find_repeated_words(
                nid, "latin_text", "in in nomine Domini"
            ),
            [],
        )
        # Legitimate repetitions and short function words must not false-positive.
        for clean in (
            "He that hath said that that disciple should not die.",
            "Deus Deus meus, respice in me.",
            "Domine Domine virtus salutis meae.",
            "Shall be betrayed, an answer, he heard, in iniquity.",
            "Alleluia, alleluia. Their wisdom let the people tell forth:",
        ):
            self.assertEqual(
                missal_page_helper.find_repeated_words(nid, "text", clean),
                [],
                f"Unexpected repeat/prefix hit for {clean!r}",
            )
        self.assertEqual(
            missal_page_helper.find_repeated_words(nid, "latin_text", "Domine de descendendo"),
            [],
        )

    def test_find_period_lowercase_comma_nospace_80_and_invalid_hyphen(self) -> None:
        nid = "roman-missal:sancti.02_12_seven_holy_founders.collect"
        for bad in (
            "as like. wise to share",
            "restored nature. both a remedy",
            "redemption. that, as",
            "named Matthew. and he saith to him:",
        ):
            hits = missal_page_helper.find_period_lowercase(nid, "text", bad)
            self.assertEqual(len(hits), 1, f"Expected period-lowercase hit for {bad!r}")
        for good in (
            "See viz. page 12.",
            "i.e. on Sundays.",
            "e.g. during Lent.",
            "Commem. of St. Paul.",
            "St. John Bapt. de la Salle.",
        ):
            self.assertEqual(missal_page_helper.find_period_lowercase(nid, "text", good), [], good)

        # Mid-sentence "Through &c." followed by lowercase text.
        self.assertEqual(
            len(
                missal_page_helper.find_mid_sentence_through_etc(
                    "roman-missal:sancti.09_14_exaltation_of_holy_cross.postcommunion",
                    "text",
                    "those whom Thou makest Through &c. to rejoice in its honour.",
                )
            ),
            1,
        )
        for clean_through in (
            "those whom Thou makest to rejoice in its honour. Through &c.",
            "Through &c. Preface, No. 6, page 16.",
        ):
            self.assertEqual(
                missal_page_helper.find_mid_sentence_through_etc(nid, "text", clean_through),
                [],
                clean_through,
            )

        self.assertEqual(
            len(
                missal_page_helper.find_comma_missing_space(
                    "roman-missal:sancti.02_02_purification_bvm.introit",
                    "latin_text",
                    "in civitate Dei nostri,in monte sancto ejus.",
                )
            ),
            1,
        )
        self.assertEqual(
            len(
                missal_page_helper.find_mid_sentence_80(
                    "roman-missal:sancti.02_04_st_andrew_corsini.collect",
                    "text",
                    "grant unto Thy people 80 to follow the footsteps",
                )
            ),
            1,
        )
        self.assertEqual(
            missal_page_helper.find_mid_sentence_80(nid, "text", "On page 80, see the rubric."),
            [],
        )

        en_vocab = {"order", "ransom", "captives", "only", "begotten", "cap", "the"}
        la_vocab = {"es", "domine", "sanctus"}
        self.assertEqual(
            len(
                missal_page_helper.find_invalid_hyphenated_tokens(
                    "roman-missal:sancti.02_08_st_john_of_matha.collect",
                    "text",
                    "for the ransom of cap-es from the power",
                    en_vocab=en_vocab,
                    la_vocab=la_vocab,
                )
            ),
            1,
        )
        self.assertEqual(
            missal_page_helper.find_invalid_hyphenated_tokens(
                nid,
                "text",
                "Thine only-begotten Son (pp. xviif-xviig).",
                en_vocab=en_vocab,
                la_vocab=la_vocab,
            ),
            [],
        )

    def test_audit_strict_findings_scopes_punct_glitches_to_sancti_unless_opted_in(self) -> None:
        payloads = [
            {
                "division": "tempora",
                "nodes": [
                    {
                        "id": "roman-missal:sample_temp.collect",
                        "text": "The The priest,went out. and prayed 80 to live. Through &c. to live.",
                    }
                ],
            },
            {
                "division": "sancti",
                "nodes": [
                    {
                        "id": "roman-missal:sancti.02_12_test.collect",
                        "text": "As like. wise,nostri,in Their Their cap-es. Through &c. to rejoice.",
                    }
                ],
            },
        ]
        en_vocab = {"like", "wise", "their", "cap", "as", "the", "priest", "went", "out", "and", "prayed", "to", "live", "rejoice"}
        la_vocab = {"es", "nostri", "in"}

        default_hits = missal_page_helper.audit_strict_findings(
            payloads, en_vocab=en_vocab, la_vocab=la_vocab
        )
        default_cats = {(h.node_id, h.category) for h in default_hits}
        self.assertIn(("roman-missal:sample_temp.collect", "mid-sentence-80"), default_cats)
        self.assertNotIn(("roman-missal:sample_temp.collect", "period-lowercase"), default_cats)
        self.assertNotIn(("roman-missal:sample_temp.collect", "mid-sentence-through-etc"), default_cats)
        self.assertIn(("roman-missal:sancti.02_12_test.collect", "period-lowercase"), default_cats)
        self.assertIn(("roman-missal:sancti.02_12_test.collect", "mid-sentence-through-etc"), default_cats)
        self.assertIn(("roman-missal:sancti.02_12_test.collect", "comma-missing-space"), default_cats)
        self.assertIn(("roman-missal:sancti.02_12_test.collect", "repeated-word"), default_cats)
        self.assertIn(("roman-missal:sancti.02_12_test.collect", "invalid-hyphen"), default_cats)

        opted_in = missal_page_helper.audit_strict_findings(
            payloads,
            include_earlier_ocr_glitches=True,
            en_vocab=en_vocab,
            la_vocab=la_vocab,
        )
        opted_cats = {(h.node_id, h.category) for h in opted_in}
        self.assertIn(("roman-missal:sample_temp.collect", "period-lowercase"), opted_cats)
        self.assertIn(("roman-missal:sample_temp.collect", "mid-sentence-through-etc"), opted_cats)
        self.assertIn(("roman-missal:sample_temp.collect", "comma-missing-space"), opted_cats)
        self.assertIn(("roman-missal:sample_temp.collect", "repeated-word"), opted_cats)

    def test_find_hyphen_space_period_cap_and_boundary_duplications(self) -> None:
        en_vocab = {"delighting", "ever", "virgin", "only", "begotten", "whilst", "in"}
        la_vocab = {"dominus", "misit", "quia"}
        self.assertEqual(
            len(
                missal_page_helper.find_hyphen_space_breaks(
                    "roman-missal:sancti.06_18_sts_marcus_and_marcellianus.postcommunion",
                    "text",
                    "whilst de- lighting in the taste",
                    en_vocab=en_vocab,
                    la_vocab=la_vocab,
                )
            ),
            1,
        )
        self.assertEqual(
            len(
                missal_page_helper.find_hyphen_space_breaks(
                    "roman-missal:sancti.06_29_sts_peter_and_paul.introit",
                    "latin_text",
                    "quia misit Do- minus Angelum suum",
                    en_vocab=en_vocab,
                    la_vocab=la_vocab,
                )
            ),
            1,
        )
        self.assertEqual(
            missal_page_helper.find_hyphen_space_breaks(
                "roman-missal:test.collect",
                "text",
                "glorious ever- virgin Mother and only-begotten Son",
                en_vocab=en_vocab,
                la_vocab=la_vocab,
            ),
            [],
        )

        for bad in (
            "Alleluia.Ye shall see, and your heart shall rejoice",
            "protector meus.Me autem propter innocentiam",
            "established me in Thy sight for ever.Allel., all.",
        ):
            self.assertEqual(
                len(
                    missal_page_helper.find_period_capital_missing_space(
                        "roman-missal:sancti.06_21_st_aloysius_gonzaga.gradual",
                        "text",
                        bad,
                    )
                ),
                1,
                bad,
            )
        for clean in (
            "Alleluia. Ye shall see, and your heart shall rejoice",
            "Comm. Fidelis. p. 321.",
            "i.e. on Sundays.",
        ):
            self.assertEqual(
                missal_page_helper.find_period_capital_missing_space(
                    "roman-missal:test.gradual",
                    "text",
                    clean,
                ),
                [],
                clean,
            )

        dup_nodes = [
            {
                "id": "roman-missal:sancti.06_23.lesson",
                "mass_id": "sancti.06_23",
                "text": "to root up, and to pull down, and to waste, saith the Lord Almighty.",
            },
            {
                "id": "roman-missal:sancti.06_23.gradual",
                "mass_id": "sancti.06_23",
                "text": "to root up, and to pull down, and to waste, saith the Lord Almighty. There was a man sent from God.",
            },
            {
                "id": "roman-missal:sancti.06_24.introit",
                "mass_id": "sancti.06_24",
                "text": "There was a man sent from God, and his name was John.",
            },
        ]
        dup_hits = missal_page_helper.find_adjacent_boundary_duplications(dup_nodes)
        self.assertEqual(len(dup_hits), 1)
        self.assertEqual(dup_hits[0].node_id, "roman-missal:sancti.06_23.gradual")
        self.assertEqual(dup_hits[0].category, "boundary-duplication")

        # Short overlap (< 6 words) must not flag.
        short_nodes = [
            {"id": "roman-missal:m1.a", "mass_id": "m1", "text": "one two three four five"},
            {"id": "roman-missal:m1.b", "mass_id": "m1", "text": "one two three four five six"},
        ]
        self.assertEqual(missal_page_helper.find_adjacent_boundary_duplications(short_nodes), [])

        # Confirm audit_strict_findings scopes these checks to sancti by default and enables them with opt-in.
        payloads = [
            {
                "division": "tempora",
                "nodes": [
                    {
                        "id": "roman-missal:temp.lesson",
                        "mass_id": "temp",
                        "text": "alpha beta gamma delta epsilon zeta.",
                    },
                    {
                        "id": "roman-missal:temp.gradual",
                        "mass_id": "temp",
                        "text": "alpha beta gamma delta epsilon zeta. Whilst de- lighting.Alleluia.Ye",
                    },
                ],
            },
            {
                "division": "sancti",
                "nodes": [
                    {
                        "id": "roman-missal:sancti.06_05.introit",
                        "mass_id": "sancti.06_05",
                        "text": "WILL exult in Jerusalem. Whilst de- lighting.Alleluia.Ye",
                    },
                ],
            },
        ]
        default_cats = {
            (h.node_id, h.category)
            for h in missal_page_helper.audit_strict_findings(payloads, en_vocab=en_vocab, la_vocab=la_vocab)
        }
        self.assertIn(("roman-missal:sancti.06_05.introit", "missing-dropcap"), default_cats)
        self.assertIn(("roman-missal:sancti.06_05.introit", "broken-hyphen-space"), default_cats)
        self.assertIn(("roman-missal:sancti.06_05.introit", "period-capital-missing-space"), default_cats)
        self.assertNotIn(("roman-missal:temp.gradual", "boundary-duplication"), default_cats)
        self.assertNotIn(("roman-missal:temp.gradual", "broken-hyphen-space"), default_cats)
        self.assertNotIn(("roman-missal:temp.gradual", "period-capital-missing-space"), default_cats)

        opt_in_cats = {
            (h.node_id, h.category)
            for h in missal_page_helper.audit_strict_findings(
                payloads,
                include_earlier_ocr_glitches=True,
                en_vocab=en_vocab,
                la_vocab=la_vocab,
            )
        }
        self.assertIn(("roman-missal:temp.gradual", "boundary-duplication"), opt_in_cats)
        self.assertIn(("roman-missal:temp.gradual", "broken-hyphen-space"), opt_in_cats)
        self.assertIn(("roman-missal:temp.gradual", "period-capital-missing-space"), opt_in_cats)

    def test_sancti_blind_spot_audit_rules_catch_pr74_defect_classes(self) -> None:
        en_vocab, la_vocab, _, _ = missal_page_helper.load_missal_audit_vocabs(PIPELINE_DIR.parent)
        bad_payload = [
            {
                "division": "sancti",
                "nodes": [
                    {
                        "id": "roman-missal:sancti.07_25_sample.collect",
                        "mass_id": "sancti.07_25_sample",
                        "title": "Collect",
                        "text": "beseech Thee, their Sanctifier BE and Defender.",
                        "rubrics": ["On the feast, is said the", "Epistle, No. 1. e 316."],
                    },
                    {
                        "id": "roman-missal:sancti.07_31_sample.introit",
                        "mass_id": "sancti.07_31_sample",
                        "title": "Introit",
                        "text": '"My truth and my mercy are with him.',
                        "latin_text": "Tu benedices justo.!",
                        "rubrics": ["'Sacrament, beseech Thee, O by the"],
                    },
                    {
                        "id": "roman-missal:sancti.08_19_sample.mass_reference",
                        "mass_id": "sancti.08_19_sample",
                        "title": "Mass Reference",
                        "text": "2nd and 8rd Prayers. Through the same éc. gulf 26. St. Anne, füother.",
                        "rubrics": ["In private Masses,"],
                    },
                    {
                        "id": "roman-missal:sancti.08_11_sample.secret",
                        "mass_id": "sancti.08_11_sample",
                        "title": "Secret",
                        "text": "Gifts of Thy people: R that what is offered be pleasing.",
                    },
                ],
            }
        ]
        cats = {
            (h.node_id, h.field, h.category)
            for h in missal_page_helper.audit_strict_findings(bad_payload, en_vocab=en_vocab, la_vocab=la_vocab)
        }
        self.assertIn(("roman-missal:sancti.07_25_sample.collect", "text", "lowercase-start"), cats)
        self.assertIn(("roman-missal:sancti.07_25_sample.collect", "text", "mid-allcaps-bleed"), cats)
        self.assertIn(("roman-missal:sancti.07_25_sample.collect", "rubrics", "dangling-ending"), cats)
        self.assertIn(("roman-missal:sancti.07_25_sample.collect", "rubrics", "stray-page-letter"), cats)
        self.assertIn(("roman-missal:sancti.07_31_sample.introit", "text", "unmatched-leading-quote"), cats)
        self.assertIn(("roman-missal:sancti.07_31_sample.introit", "latin_text", "double-terminal-punct"), cats)
        self.assertIn(("roman-missal:sancti.07_31_sample.introit", "rubrics", "leaked-prayer-rubric"), cats)
        self.assertIn(("roman-missal:sancti.08_19_sample.mass_reference", "text", "bad-ordinal"), cats)
        self.assertIn(("roman-missal:sancti.08_19_sample.mass_reference", "text", "ocr-diacritic-garbage"), cats)
        self.assertIn(("roman-missal:sancti.08_19_sample.mass_reference", "text", "ocr-gulf-date"), cats)
        self.assertIn(("roman-missal:sancti.08_19_sample.mass_reference", "rubrics", "missing-terminal-punct"), cats)
        self.assertIn(("roman-missal:sancti.08_11_sample.secret", "text", "mid-allcaps-bleed"), cats)

        # Clean Winter-Spring / Summer-Autumn prose and valid ordinals/quotes must pass cleanly.
        clean_payload = [
            {
                "division": "sancti",
                "nodes": [
                    {
                        "id": "roman-missal:sancti.08_19_clean.mass_reference",
                        "mass_id": "sancti.08_19_clean",
                        "title": "Mass Reference",
                        "text": "2nd and 3rd Prayers, see page 5 'Octaves.'",
                        "rubrics": ["On the 8th Sept., of St. Adrian, Martyr: page 302."],
                    },
                    {
                        "id": "roman-missal:sancti.07_24_clean.gospel",
                        "mass_id": "sancti.07_24_clean",
                        "title": "Gospel (Reference)",
                        "text": "page 298, Vos qui secuti.",
                    },
                ],
            }
        ]
        self.assertEqual(
            missal_page_helper.audit_strict_findings(clean_payload, en_vocab=en_vocab, la_vocab=la_vocab),
            [],
        )

    def test_pr76_hardened_audit_rules_catch_oct_nov_defect_classes(self) -> None:
        bad_payload = [
            {
                "division": "sancti",
                "nodes": [
                    {
                        "id": "roman-missal:sancti.10_07_sample.secret",
                        "mass_id": "sancti.10_07_sample",
                        "title": "Secret",
                        "text": "O Thou, we beseech Thee, O Lord, render us fit.",
                        "rubrics": ["substituting 'on this solemnity\" or ''on this festival.\""],
                    },
                    {
                        "id": "roman-missal:sancti.10_09_sample.postcommunion",
                        "mass_id": "sancti.10_09_sample",
                        "title": "Post-Communion",
                        "text": "E, who have received Thy Sacraments, for ihe love of Thee.",
                    },
                    {
                        "id": "roman-missal:sancti.10_08_sample.collect",
                        "mass_id": "sancti.10_08_sample",
                        "title": "Collect",
                        "text": "() LORD our God, I I speak of my works, Ghost c. ' blessed Francis'.",
                    },
                    {
                        "id": "roman-missal:sancti.11_21_sample.mass_reference",
                        "mass_id": "sancti.11_21_sample",
                        "title": "Mass Reference",
                        "text": "provided. In the Preface, No. 10, page 17, insert, 'on the Presentation.'",
                        "rubrics": ["im Votive Masses"],
                    },
                    {
                        "id": "roman-missal:sancti.11_14_sample.communion",
                        "mass_id": "sancti.11_14_sample",
                        "title": "Communion",
                        "text": "I know mine, and mine know ie.",
                    },
                    {
                        "id": "roman-missal:sancti.10_04_sample.gradual",
                        "mass_id": "sancti.10_04_sample",
                        "title": "Gradual",
                        "text": "'\"he law of his God is in his heart.",
                    },
                ],
            }
        ]
        cats = {
            (h.node_id, h.field, h.category)
            for h in missal_page_helper.audit_strict_findings(bad_payload)
        }
        self.assertIn(("roman-missal:sancti.10_07_sample.secret", "text", "missing-dropcap"), cats)
        self.assertIn(("roman-missal:sancti.10_07_sample.secret", "rubrics", "stray-double-quote"), cats)
        self.assertIn(("roman-missal:sancti.10_09_sample.postcommunion", "text", "missing-dropcap"), cats)
        self.assertIn(("roman-missal:sancti.10_09_sample.postcommunion", "text", "ocr-typo-word"), cats)
        self.assertIn(("roman-missal:sancti.10_08_sample.collect", "text", "empty-parens-dropcap"), cats)
        self.assertIn(("roman-missal:sancti.10_08_sample.collect", "text", "repeated-word"), cats)
        self.assertIn(("roman-missal:sancti.10_08_sample.collect", "text", "missing-ampersand-etc"), cats)
        self.assertIn(("roman-missal:sancti.10_08_sample.collect", "text", "space-after-open-quote"), cats)
        self.assertIn(("roman-missal:sancti.11_21_sample.mass_reference", "text", "lowercase-start"), cats)
        self.assertIn(("roman-missal:sancti.11_21_sample.mass_reference", "rubrics", "ocr-typo-word"), cats)
        self.assertIn(("roman-missal:sancti.11_14_sample.communion", "text", "ocr-typo-word"), cats)
        self.assertIn(("roman-missal:sancti.10_04_sample.gradual", "text", "stray-double-quote"), cats)

        # Clean mass_reference and valid apostrophe forms must pass cleanly.
        clean_payload = [
            {
                "division": "sancti",
                "nodes": [
                    {
                        "id": "roman-missal:sancti.11_21_clean.mass_reference",
                        "mass_id": "sancti.11_21_clean",
                        "title": "Mass Reference",
                        "text": "Mass, Salve, No. V., page 290. See 'Notes,' and the Apostles' prayer.",
                    },
                    {
                        "id": "roman-missal:sancti.10_20_clean.secret",
                        "mass_id": "sancti.10_20_clean",
                        "title": "Secret",
                        "text": "DO Thou, we beseech Thee, O Lord, graciously accept this Sacrifice. Through &c.",
                        "rubrics": ['Preface No. 10, page 17; substituting "on this solemnity" or "on this festival."'],
                    },
                    {
                        "id": "roman-missal:sancti.07_24_clean.gospel",
                        "mass_id": "sancti.07_24_clean",
                        "title": "Gospel (Reference)",
                        "text": "page 298, Vos qui secuti.",
                    },
                ],
            }
        ]
        self.assertEqual(missal_page_helper.audit_strict_findings(clean_payload), [])

    def test_diff_against_washbourne_text_flags_ocr_word_and_digit_swaps(self) -> None:
        washbourne = (
            "O God, who to the Three Children didst render harmless the flames of fire graciously grant. "
            "Appeased, O Lord, by the prayers and offerings we bring. "
            "Therefore, but we beseech Thee to hear our cry. "
            "Gospel: Matt. 13, page 342."
        )
        payloads = [
            {
                "division": "tempora",
                "nodes": [
                    {
                        "id": "roman-missal:test.swap",
                        "text": (
                            "O God, who to the Three Children didst render harmless the flames of lire graciously grant. "
                            "Appeased, O Lord, by tin prayers and offerings we bring. "
                            "Therefore, hut we beseech Thee to hear our cry. "
                            "Gospel: Matt. 13, page 842."
                        ),
                    }
                ],
            }
        ]
        diffs = missal_page_helper.diff_against_washbourne_text(payloads, washbourne)
        pairs = {(d.corpus_word, d.washbourne_word) for d in diffs}
        self.assertIn(("lire", "fire"), pairs)
        self.assertIn(("tin", "the"), pairs)
        self.assertIn(("hut", "but"), pairs)
        self.assertIn(("842", "342"), pairs)

    def test_ingest_run_ocr_audit_enforces_strict_checks_by_default(self) -> None:
        payloads = [
            {
                "division": "commune",
                "nodes": [
                    {
                        "id": "roman-missal:commune.sample.collect",
                        "mass_id": "commune.sample",
                        "title": "Collect",
                        "text": "GOD, Who on this day didst guide Thy Church, page 842.",
                        "notes": ["Transcription status: reconstructed from surviving tokens."],
                    }
                ],
            }
        ]
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            default_hits = ingest_roman_missal.run_ocr_audit(tmp_root, payloads)
            opt_out_hits = ingest_roman_missal.run_ocr_audit(tmp_root, payloads, strict_dropcaps=False)
            self.assertTrue(any("missing-dropcap" in h for h in default_hits))
            self.assertTrue(any("body-page-8xx" in h for h in default_hits))
            self.assertTrue(any("reconstruction-note" in h for h in default_hits))

            self.assertFalse(any("missing-dropcap" in h for h in opt_out_hits))
            self.assertFalse(any("body-page-8xx" in h for h in opt_out_hits))
            self.assertFalse(any("reconstruction-note" in h for h in opt_out_hits))

    def test_cli_audit_divisions_json_with_local_washbourne_fixture(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            work_dir = tmp_root / "corpus" / "works" / "roman-missal"
            work_dir.mkdir(parents=True, exist_ok=True)
            (work_dir / "06_Common-of-the-Saints.json").write_text(
                json.dumps(
                    {
                        "division": "commune",
                        "nodes": [
                            {
                                "id": "roman-missal:commune.test.collect",
                                "text": "GOD, Who hast caused the flames of lire graciously to cool. Matt. 13, page 842.",
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            wash_file = tmp_root / "bwb_T5-CWQ-190_djvu.txt"
            wash_file.write_text(
                "O God, Who hast caused the flames of fire graciously to cool. Matt. 13, page 342.",
                encoding="utf-8",
            )
            stdout_buf = io.StringIO()
            with mock.patch("sys.stdout", stdout_buf):
                rc = missal_page_helper.main(
                    [
                        "--repo-root",
                        str(tmp_root),
                        "--audit-divisions",
                        "commune",
                        "--washbourne-path",
                        str(wash_file),
                        "--json",
                    ]
                )
            self.assertEqual(rc, 0)
            report = json.loads(stdout_buf.getvalue())
            self.assertEqual(report["strict_hit_count"], 2)
            self.assertEqual(report["washbourne_diff_count"], 2)


if __name__ == "__main__":
    unittest.main()
