#!/usr/bin/env python3
"""Unit tests for the reusable OCR aligner and the Sanctoral parser helpers (Issue #42)."""

from __future__ import annotations

import sys
import unittest
from collections import Counter
from pathlib import Path

PIPELINE_DIR = Path(__file__).resolve().parent
REPO_ROOT = PIPELINE_DIR.parent
if str(PIPELINE_DIR) not in sys.path:
    sys.path.insert(0, str(PIPELINE_DIR))

import missal_aligner  # noqa: E402
import missal_sancti_parser  # noqa: E402
import missal_sancti_repairs  # noqa: E402
import missal_sancti_spec  # noqa: E402

_VOCAB = {
    "and", "the", "he", "him", "saith", "to", "them", "came", "saw", "where", "abode", "with", "that", "day",
    "they", "before", "philip", "called", "thee", "when", "thou", "wast", "under", "fig", "tree", "findeth",
    "his", "brother", "simon", "we", "have", "found", "messias", "which", "is", "christ", "of", "come", "see",
    "lord", "beseech", "almighty", "god", "grant", "us", "sport", "sported", "delighted", "day",
}

_DR_JOHN = (
    "He findeth first his brother Simon, and saith to him: We have found the Messias, which is, "
    "being interpreted, the Christ. Before that Philip called thee, when thou wast under the fig tree, I saw thee."
)


class TestWeightedEdit(unittest.TestCase):
    def test_ocr_confusion_pairs_are_cheap_and_unrelated_edits_are_not(self) -> None:
        self.assertEqual(missal_aligner.weighted_edit("him", "him"), 0.0)
        self.assertLess(missal_aligner.weighted_edit("tbe", "the"), 0.6)  # b/h confusion
        self.assertLess(missal_aligner.weighted_edit("bat", "but"), 0.6)  # a/u confusion
        self.assertGreater(missal_aligner.weighted_edit("saw", "delighted"), 3.0)
        self.assertGreater(missal_aligner.similarity("Nathauael", "Nathanael"), 0.8)
        self.assertLess(missal_aligner.similarity("sported", "delighted"), 0.5)

    def test_asterisk_acts_as_wildcard_letter(self) -> None:
        self.assertLess(missal_aligner.weighted_edit("mind*", "minds"), 0.5)


class TestReferenceAlignment(unittest.TestCase):
    def test_restores_scripture_from_reference_and_keeps_incipit(self) -> None:
        ocr = "AT that time: He ftndeth first his brother Simon, and saith to bun, We have found the Messias, which is"
        ref = "At that time: " + _DR_JOHN
        restored, replaced, matched = missal_aligner.restore_from_reference(ocr, ref, _VOCAB)
        self.assertTrue(restored.startswith("AT that time:"), restored)  # printed incipit preserved verbatim
        self.assertIn("findeth", restored)
        self.assertIn("saith to him,", restored)
        self.assertGreaterEqual(replaced, 2)
        self.assertGreater(matched, 8)

    def test_keeps_edition_specific_wording_and_valid_words(self) -> None:
        ocr = "and I sported day by day, and he saith to them"
        ref = "and I was delighted day by day, and he saith to them"
        restored, _, _ = missal_aligner.restore_from_reference(ocr, ref, _VOCAB)
        self.assertIn("sported", restored)
        self.assertNotIn("delighted", restored)

    def test_rejoins_words_split_by_a_lost_line_end_hyphen(self) -> None:
        restored, _, _ = missal_aligner.restore_from_reference(
            "Be fore that Philip called thee, when thou wast under the fig tree",
            "Before that Philip called thee, when thou wast under the fig tree",
            _VOCAB,
        )
        self.assertTrue(restored.startswith("Before that"), restored)

    def test_divine_pronoun_capitalisation_follows_the_scan(self) -> None:
        restored, _, _ = missal_aligner.restore_from_reference(
            "and saith to Hba, We have found the Messias, which is",
            "and saith to him, We have found the Messias, which is",
            _VOCAB,
        )
        self.assertIn("saith to Him,", restored)

    def test_dr_reference_text_collects_cited_verses_with_padding(self) -> None:
        corpus = missal_aligner.ReferenceCorpus.__new__(missal_aligner.ReferenceCorpus)
        corpus.dr_verses = {("John", 1, v): f"verse {v}" for v in range(1, 8)}
        text = missal_aligner.dr_reference_text(corpus, ["douay-rheims:John.1.4", "douay-rheims:John.1.5"], pad=1)
        self.assertEqual(text, "verse 3 verse 4 verse 5 verse 6")


class TestTokenCorrectorAndFinder(unittest.TestCase):
    def setUp(self) -> None:
        words = "we beseech thee almighty god that the blessed apostle andrew may implore thy help for us".split()
        self.vocab = set(words)
        freq = Counter(words * 3)
        bigrams = Counter(zip(words, words[1:]))
        self.corrector = missal_aligner.TokenCorrector(self.vocab, freq, bigrams)

    def test_repairs_unknown_tokens_and_leaves_known_words_alone(self) -> None:
        fixed, unresolved = self.corrector.correct_text("we beseecb thee almighty god")
        self.assertEqual(fixed, "we beseech thee almighty god")
        self.assertEqual(unresolved, [])

    def test_wildcard_asterisk_and_possessive_are_handled(self) -> None:
        fixed, _ = self.corrector.correct_text("that the blessed apostle may implore thy hel* for us")
        self.assertIn("help", fixed)
        self.assertTrue(missal_aligner._is_known("god's", self.vocab))

    def test_leaves_ambiguous_garbage_unresolved_for_errata(self) -> None:
        fixed, unresolved = self.corrector.correct_text("xqzvwk")
        self.assertEqual(fixed, "xqzvwk")
        self.assertEqual(unresolved, ["xqzvwk"])

    def test_merges_words_split_by_a_lost_hyphen(self) -> None:
        vocab = self.vocab | {"strengthened"}
        corrector = missal_aligner.TokenCorrector(vocab, Counter(), Counter())
        fixed, _ = corrector.correct_text("that strength ened by her")
        self.assertIn("strengthened", fixed)

    def test_passage_finder_selects_matching_prayer(self) -> None:
        passages = [
            ("a", "We beseech Thee, Almighty God, that the blessed Apostle Andrew may implore Thy help for us always"),
            ("b", "Grant unto Thy faithful people, we beseech Thee, O Lord, ever to rejoice in the veneration of Thy Saints"),
        ]
        finder = missal_aligner.PassageFinder(passages, self.vocab)
        hit = finder.best("beseech Almighty blessed Apostle Andrew implore help always, Thee thaq", min_words=4)
        self.assertIsNotNone(hit)
        assert hit is not None
        self.assertEqual(hit[0], "a")


class TestSanctiParserHelpers(unittest.TestCase):
    def test_fuzzy_label_detection(self) -> None:
        self.assertEqual(missal_sancti_parser.detect_label("Collect. WE beseech Thee")[0], "collect")
        self.assertEqual(missal_sancti_parser.detect_label("Oollect. WE beseech Thee")[0], "collect")
        self.assertEqual(missal_sancti_parser.detect_label("Gradual, Nimis honorati &c., page 295.")[0], "gradual")
        self.assertEqual(missal_sancti_parser.detect_label("Offert., No. 1, page 297")[0], "offertory")
        self.assertEqual(missal_sancti_parser.detect_label("P. Com. HAVING received")[0], "postcommunion")
        self.assertEqual(missal_sancti_parser.detect_label("Oomm., Semel juravi, page 300.")[0], "communion")
        # ordinary prose that merely resembles a label must not split a paragraph
        self.assertIsNone(missal_sancti_parser.detect_label("offences, may likewise be delivered from all dangers."))
        self.assertIsNone(missal_sancti_parser.detect_label("Comm. of Advent."))

    def test_closing_formula_variants_are_normalised(self) -> None:
        norm = missal_sancti_parser._normalize_closers
        self.assertEqual(norm("our minds. Through Jrc."), "our minds. Through &c.")
        self.assertEqual(norm("Through i-c."), "Through &c.")
        self.assertEqual(norm("Who with Thee liveth f-c."), "Who with Thee liveth &c.")
        self.assertEqual(norm("Through our Lord, Jesus Christ"), "Through our Lord, Jesus Christ")

    def test_inline_run_in_labels_are_split(self) -> None:
        pieces = missal_sancti_parser._split_inline_labels("upon the Son of Man. \u2014 0/ert. Gloria et honore &c., page 294.")
        self.assertEqual(pieces[0], "upon the Son of Man.")
        self.assertTrue(pieces[1].startswith("Offert."), pieces)

    def test_prayer_slots_follow_liturgical_order(self) -> None:
        state = missal_sancti_parser._State()
        self.assertEqual(missal_sancti_parser._prayer_slot(state), "collect")
        state.begin("collect")
        self.assertEqual(missal_sancti_parser._prayer_slot(state), "commemoration_collect")
        state.begin("gospel", reading=True)
        self.assertEqual(missal_sancti_parser._prayer_slot(state), "secret")
        state.begin("secret")
        state.begin("communion", chant=True)
        self.assertEqual(missal_sancti_parser._prayer_slot(state), "postcommunion")

    def test_reference_detection_does_not_swallow_prayers(self) -> None:
        self.assertTrue(missal_sancti_parser._is_reference_text("Constitues &c., page 295, with special 3rd verse."))
        self.assertFalse(
            missal_sancti_parser._is_reference_text("GRANT us, we beseech Thee, O Lord, to glory. Through &c.")
        )


class TestSanctiErrata(unittest.TestCase):
    def test_ellipsis_anchor_rule_and_override_syntax(self) -> None:
        rules = missal_sancti_repairs._parse("[x]\nSecret. WE\u2026tk. => \u00b6Done.\n[x.node]\nALL => Verified text.\n")
        self.assertEqual(missal_sancti_repairs._apply(rules["x"], "foo Secret. WE garbled OCR tk. bar"), "foo \u00b6Done. bar")
        self.assertEqual(rules["x.node"][0][1], "Verified text.")

    def test_empty_replacement_deletes_and_single_words_use_word_boundaries(self) -> None:
        rules = missal_sancti_repairs._parse("[x]\nJunk heading =>\nonto => unto\n")
        self.assertEqual(missal_sancti_repairs._apply(rules["x"], "Junk heading"), "")
        self.assertEqual(missal_sancti_repairs._apply(rules["x"], "onto Thee, not tonto"), "unto Thee, not tonto")

    def test_malformed_line_fails_loudly(self) -> None:
        with self.assertRaises(ValueError):
            missal_sancti_repairs._parse("[x]\nno arrow here\n")

    def test_errata_stay_compact(self) -> None:
        self.assertLess(len(missal_sancti_repairs.ERRATA_TEXT.splitlines()), 600)


class TestSanctiSpec(unittest.TestCase):
    def test_all_143_masses_have_exactly_one_slice_assignment(self) -> None:
        specs = missal_sancti_spec.SANCTI_WINTER_SPRING_SPECS
        self.assertEqual(len(specs), 143)
        self.assertEqual(len({s.mass_id for s in specs}), 143)
        self.assertTrue(all(s.slice in {1, 2, 3, 4} for s in specs))
        from_slices = [m.mass_id for n in (1, 2, 3, 4) for m in missal_sancti_spec.specs_for_slice(n)]
        self.assertEqual(sorted(from_slices), sorted(s.mass_id for s in specs))
        self.assertEqual(len(from_slices), len(set(from_slices)))

    def test_slice_boundaries_follow_the_fixed_calendar_windows(self) -> None:
        expected = {11: 1, 12: 1, 1: 2, 2: 2, 3: 3, 4: 3, 5: 4, 6: 4}
        for spec in missal_sancti_spec.SANCTI_WINTER_SPRING_SPECS:
            month = int(spec.feast_date[:2])
            self.assertEqual(spec.slice, expected[month], spec.mass_id)
            self.assertRegex(spec.feast_date, r"^\d{2}-\d{2}$")
        self.assertEqual(len(missal_sancti_spec.specs_for_slice(1)), 21)
        counts = [len(missal_sancti_spec.specs_for_slice(n)) for n in (1, 2, 3, 4)]
        self.assertEqual(sum(counts), 143)
        self.assertTrue(all(c > 0 for c in counts))

    def test_leaf_ranges_cover_the_book_pages_without_overlap(self) -> None:
        taken: dict[int, list[tuple[int, int, str]]] = {}
        for spec in missal_sancti_spec.SANCTI_WINTER_SPRING_SPECS:
            for sl in spec.slices:
                taken.setdefault(sl.leaf, []).append((sl.y_min, 10**6 if sl.y_max is None else sl.y_max, spec.mass_id))
        for leaf, spans in taken.items():
            spans.sort()
            for (a0, a1, aid), (b0, b1, bid) in zip(spans, spans[1:]):
                self.assertLessEqual(a1, b0 + 1, f"leaf {leaf}: {aid} overlaps {bid}")
        self.assertEqual(min(taken), 475)
        self.assertEqual(max(taken), 569)
        self.assertEqual(missal_sancti_spec.SANCTI_WS_PAGE_TO_LEAF["378"], 475)
        self.assertEqual(missal_sancti_spec.SANCTI_WS_PAGE_TO_LEAF["410a"], 508)
        self.assertEqual(missal_sancti_spec.SANCTI_WS_PAGE_TO_LEAF["420d"], 525)
        self.assertEqual(missal_sancti_spec.SANCTI_WS_PAGE_TO_LEAF["464"], 569)

    def test_immaculate_conception_is_in_slice_one_with_dec_8_date(self) -> None:
        ic = [s for s in missal_sancti_spec.specs_for_slice(1) if s.mass_id == "sancti.12_08_immaculate_conception"]
        self.assertEqual(len(ic), 1)
        self.assertEqual(ic[0].feast_date, "12-08")


if __name__ == "__main__":
    unittest.main()
