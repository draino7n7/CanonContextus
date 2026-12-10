#!/usr/bin/env python3
"""Unit tests for pipeline/versification.py and corpus/versification/*.json."""

import json
from pathlib import Path
import subprocess
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import versification as v


class VersificationCatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        repo_root = Path(__file__).resolve().parent.parent
        cls.catalog = v.VersificationCatalog(repo_root / "corpus" / "versification")

    def test_73_book_catholic_canon_counts_and_order(self) -> None:
        books = self.catalog.all_books()
        self.assertEqual(len(books), 73)
        self.assertEqual(len(self.catalog.old_testament_books()), 46)
        self.assertEqual(len(self.catalog.new_testament_books()), 27)
        self.assertEqual(books[0].code, "OT-01_Genesis")
        self.assertEqual(books[45].code, "OT-46_2-Maccabees")
        self.assertEqual(books[46].code, "NT-01_Matthew")
        self.assertEqual(books[-1].code, "NT-27_Revelation")

        deuterocanon = [b.osis for b in books if b.deuterocanonical]
        self.assertEqual(
            deuterocanon, ["Tob", "Jdt", "Wis", "Sir", "Bar", "1Macc", "2Macc"]
        )
        self.assertTrue(self.catalog.get_book("Sir").has_prologue)
        self.assertTrue(self.catalog.get_book("Lam").has_prologue)
        self.assertFalse(self.catalog.get_book("Gen").has_prologue)

    def test_book_lookup_by_osis_usfm_vulgate_and_modern_names(self) -> None:
        # Canonical OSIS & USFM lookup
        self.assertEqual(self.catalog.get_book("1Sam").usfm, "1SA")
        self.assertEqual(self.catalog.get_book("1KI").osis, "1Kgs")
        self.assertEqual(self.catalog.get_book("SIR").vulgate_title, "Ecclesiasticus")
        self.assertEqual(self.catalog.get_book("REV").vulgate_title, "Apocalypse")

        # Scheme-sensitive Kings / Samuel disambiguation
        self.assertEqual(self.catalog.get_book("1 Kings", scheme="vulgate").osis, "1Sam")
        self.assertEqual(self.catalog.get_book("1 Kgs.", scheme="vulgate").osis, "1Sam")
        self.assertEqual(self.catalog.get_book("2 Kings", scheme="vulgate").osis, "2Sam")
        self.assertEqual(self.catalog.get_book("3 Kings", scheme="vulgate").osis, "1Kgs")
        self.assertEqual(self.catalog.get_book("4 Kings", scheme="vulgate").osis, "2Kgs")
        self.assertEqual(self.catalog.get_book("III Kings", scheme="vulgate").osis, "1Kgs")
        self.assertEqual(self.catalog.get_book("1 Kings", scheme="modern").osis, "1Kgs")
        self.assertEqual(self.catalog.get_book("1 Samuel", scheme="modern").osis, "1Sam")

        # Vulgate-specific names & abbreviations
        self.assertEqual(self.catalog.get_book("1 Esdras", scheme="vulgate").osis, "Ezra")
        self.assertEqual(self.catalog.get_book("2 Esdras", scheme="vulgate").osis, "Neh")
        self.assertEqual(self.catalog.get_book("Tobias").osis, "Tob")
        self.assertEqual(self.catalog.get_book("Josue").osis, "Josh")
        self.assertEqual(self.catalog.get_book("Canticle of Canticles").osis, "Song")
        self.assertEqual(self.catalog.get_book("Ecclesiasticus").osis, "Sir")
        self.assertEqual(self.catalog.get_book("Ecclus.").osis, "Sir")
        self.assertEqual(self.catalog.get_book("Isaias").osis, "Isa")
        self.assertEqual(self.catalog.get_book("Jeremias").osis, "Jer")
        self.assertEqual(self.catalog.get_book("Ezechiel").osis, "Ezek")
        self.assertEqual(self.catalog.get_book("Osee").osis, "Hos")
        self.assertEqual(self.catalog.get_book("Abdias").osis, "Obad")
        self.assertEqual(self.catalog.get_book("Jonas").osis, "Jonah")
        self.assertEqual(self.catalog.get_book("Micheas").osis, "Mic")
        self.assertEqual(self.catalog.get_book("Habacuc").osis, "Hab")
        self.assertEqual(self.catalog.get_book("Sophonias").osis, "Zeph")
        self.assertEqual(self.catalog.get_book("Aggeus").osis, "Hag")
        self.assertEqual(self.catalog.get_book("Zacharias").osis, "Zech")
        self.assertEqual(self.catalog.get_book("Malachias").osis, "Mal")
        self.assertEqual(self.catalog.get_book("1 Machabees").osis, "1Macc")
        self.assertEqual(self.catalog.get_book("2 Mach.").osis, "2Macc")
        self.assertEqual(self.catalog.get_book("Apocalypse").osis, "Rev")
        self.assertEqual(self.catalog.get_book("Apoc.").osis, "Rev")

        with self.assertRaises(KeyError):
            self.catalog.get_book("3 Maccabees")

    def test_psalms_splits_merges_and_superscription_offsets(self) -> None:
        # Psalm 23:1 (Modern) <-> Psalm 22:1 (Vulgate inline superscription)
        res = self.catalog.resolve_reference("Ps 23:1", from_scheme="modern", to_scheme="vulgate")
        self.assertEqual((res.chapter, res.verse), (22, 1))
        self.assertEqual(res.canonical_node_id, "douay-rheims:Ps.22.1")

        rev = self.catalog.resolve_reference("Ps 22:1", from_scheme="vulgate", to_scheme="modern")
        self.assertEqual((rev.chapter, rev.verse), (23, 1))
        self.assertEqual(rev.canonical_node_id, "douay-rheims:Ps.22.1")

        # Psalm 9 / 10 split
        self.assertEqual(
            self.catalog.to_canonical_node_id("Ps 9:1", scheme="modern"),
            "douay-rheims:Ps.9.2",
        )
        self.assertEqual(
            self.catalog.to_canonical_node_id("Ps 10:1", scheme="modern"),
            "douay-rheims:Ps.9.22",
        )
        self.assertEqual(
            self.catalog.to_canonical_node_id("Ps 10:18", scheme="modern"),
            "douay-rheims:Ps.9.39",
        )
        p9_sup = self.catalog.convert("Ps", 9, 1, from_scheme="vulgate", to_scheme="modern")
        self.assertTrue(p9_sup.is_superscription)
        self.assertEqual((p9_sup.chapter, p9_sup.verse), (9, 0))

        # Two-verse superscription: Psalm 50 (Vulgate) <-> Psalm 51 (Modern)
        p51 = self.catalog.convert("Ps", 51, 1, from_scheme="modern", to_scheme="vulgate")
        self.assertEqual((p51.chapter, p51.verse), (50, 3))
        self.assertEqual(p51.canonical_node_id, "douay-rheims:Ps.50.3")
        p50_sup = self.catalog.convert("Ps", 50, 2, from_scheme="vulgate", to_scheme="modern")
        self.assertTrue(p50_sup.is_superscription)
        self.assertEqual((p50_sup.chapter, p50_sup.verse), (51, 0))

        # Psalm 113 (Vulgate) <-> Psalms 114 & 115 (Modern)
        self.assertEqual(
            self.catalog.to_canonical_node_id("Ps 114:1", scheme="modern"),
            "douay-rheims:Ps.113.1",
        )
        self.assertEqual(
            self.catalog.to_canonical_node_id("Ps 115:1", scheme="modern"),
            "douay-rheims:Ps.113.9",
        )

        # Psalms 114 & 115 (Vulgate) <-> Psalm 116 (Modern)
        self.assertEqual(
            self.catalog.to_canonical_node_id("Ps 116:1", scheme="modern"),
            "douay-rheims:Ps.114.1",
        )
        self.assertEqual(
            self.catalog.to_canonical_node_id("Ps 116:10", scheme="modern"),
            "douay-rheims:Ps.115.1",
        )
        self.assertEqual(
            self.catalog.to_canonical_node_id("Ps 116:19", scheme="modern"),
            "douay-rheims:Ps.115.10",
        )

        # Psalms 146 & 147 (Vulgate) <-> Psalm 147 (Modern)
        self.assertEqual(
            self.catalog.to_canonical_node_id("Ps 147:1", scheme="modern"),
            "douay-rheims:Ps.146.1",
        )
        self.assertEqual(
            self.catalog.to_canonical_node_id("Ps 147:12", scheme="modern"),
            "douay-rheims:Ps.147.1",
        )
        self.assertEqual(
            self.catalog.to_canonical_node_id("Ps 147:20", scheme="modern"),
            "douay-rheims:Ps.147.9",
        )

        # Tail alignment: Psalms 148-150
        self.assertEqual(
            self.catalog.to_canonical_node_id("Ps 150:6", scheme="modern"),
            "douay-rheims:Ps.150.6",
        )

    def test_all_150_psalms_round_trip_consistency(self) -> None:
        ps_book = self.catalog.get_book("Ps")
        for v_ch in range(1, 151):
            max_vv = ps_book.vulgate_chapter_verses[str(v_ch)]
            for v_vs in range(1, max_vv + 1):
                to_mod = self.catalog.convert("Ps", v_ch, v_vs, from_scheme="vulgate", to_scheme="modern")
                self.assertEqual(to_mod.canonical_node_id, f"douay-rheims:Ps.{v_ch}.{v_vs}")
                if to_mod.is_superscription:
                    self.assertEqual(to_mod.verse, 0)
                    continue
                back = self.catalog.convert(
                    "Ps", to_mod.chapter, to_mod.verse, from_scheme="modern", to_scheme="vulgate"
                )
                if to_mod.exact:
                    self.assertEqual((back.chapter, back.verse), (v_ch, v_vs))
                else:
                    self.assertEqual(back.chapter, v_ch)
                    if back.verse_end is not None:
                        self.assertTrue(back.verse <= v_vs <= back.verse_end)

    def test_classic_chapter_and_verse_offsets_across_ot_and_nt(self) -> None:
        cases = [
            # (book, mod_ch, mod_v, vulg_ch, vulg_v)
            ("John", 6, 53, 6, 54),
            ("John", 6, 71, 6, 72),
            ("Gen", 32, 1, 31, 55),
            ("Gen", 32, 2, 32, 1),
            ("Exod", 7, 26, 8, 1),
            ("Exod", 8, 1, 8, 5),
            ("Exod", 21, 37, 22, 1),
            ("Exod", 22, 1, 22, 2),
            ("Exod", 40, 36, 40, 34),
            ("Exod", 40, 38, 40, 36),
            ("Zech", 2, 1, 1, 18),
            ("Zech", 2, 14, 2, 10),
            ("Lev", 5, 20, 6, 1),
            ("Lev", 6, 1, 6, 8),
            ("Num", 12, 16, 13, 1),
            ("Num", 17, 1, 16, 36),
            ("Num", 17, 16, 17, 1),
            ("Num", 29, 40, 30, 1),
            ("Deut", 13, 1, 12, 32),
            ("Deut", 23, 1, 22, 30),
            ("Deut", 28, 69, 29, 1),
            ("1Sam", 23, 29, 24, 1),
            ("1Kgs", 5, 1, 4, 21),
            ("Neh", 3, 33, 4, 1),
            ("Neh", 10, 1, 9, 38),
            ("Job", 40, 1, 39, 31),
            ("Job", 41, 1, 40, 20),
            ("Job", 41, 10, 41, 1),
            ("Eccl", 5, 1, 4, 17),
            ("Eccl", 6, 12, 7, 1),
            ("Song", 6, 1, 5, 17),
            ("Isa", 8, 23, 9, 1),
            ("Jer", 8, 23, 9, 1),
            ("Joel", 3, 1, 2, 28),
            ("Joel", 3, 5, 2, 32),
            ("Joel", 4, 1, 3, 1),
            ("Joel", 4, 21, 3, 21),
            ("Hag", 1, 15, 2, 1),
            ("Mal", 3, 19, 4, 1),
            ("Mal", 3, 24, 4, 6),
            ("Matt", 17, 16, 17, 15),
            ("Mark", 9, 1, 8, 39),
            ("Mark", 9, 2, 9, 1),
            ("Acts", 7, 57, 7, 56),
            ("Acts", 14, 8, 14, 7),
            ("2Cor", 13, 14, 13, 13),
            ("1Thess", 4, 13, 4, 12),
            ("2Thess", 2, 12, 2, 11),
        ]
        for book, m_ch, m_v, v_ch, v_v in cases:
            with self.subTest(book=book, modern=(m_ch, m_v), vulgate=(v_ch, v_v)):
                to_v = self.catalog.convert(book, m_ch, m_v, from_scheme="modern", to_scheme="vulgate")
                self.assertEqual((to_v.chapter, to_v.verse), (v_ch, v_v))
                self.assertEqual(to_v.canonical_node_id, f"douay-rheims:{book}.{v_ch}.{v_v}")

                to_m = self.catalog.convert(book, v_ch, v_v, from_scheme="vulgate", to_scheme="modern")
                self.assertEqual((to_m.chapter, to_m.verse), (m_ch, m_v))

        # Split verse: Modern John 6:51 <-> Vulgate John 6:51-52
        j51 = self.catalog.convert("John", 6, 51, from_scheme="modern", to_scheme="vulgate")
        self.assertEqual((j51.chapter, j51.verse, j51.verse_end), (6, 51, 52))
        self.assertEqual(
            self.catalog.convert("John", 6, 52, from_scheme="vulgate", to_scheme="modern").verse,
            51,
        )

    def test_daniel_and_esther_greek_sections(self) -> None:
        # Esther Additions A-F
        esth_cases = [
            ("Esth", "A", 1, 11, 2),
            ("Esth", "A", 12, 12, 1),
            ("Esth", "B", 1, 13, 1),
            ("Esth", "C", 1, 13, 8),
            ("Esth", "C", 12, 14, 1),
            ("Esth", "D", 1, 15, 4),
            ("Esth", "E", 1, 16, 1),
            ("Esth", "F", 1, 10, 4),
            ("Esth", "F", 11, 11, 1),
        ]
        for book, m_ch, m_v, v_ch, v_v in esth_cases:
            to_v = self.catalog.convert(book, m_ch, m_v, from_scheme="modern", to_scheme="vulgate")
            self.assertEqual((to_v.chapter, to_v.verse), (v_ch, v_v))
            to_m = self.catalog.convert(book, v_ch, v_v, from_scheme="vulgate", to_scheme="modern")
            self.assertEqual((to_m.chapter, to_m.verse), (m_ch, m_v))

        # Daniel Greek additions (3:24-90, 13, 14) + Aramaic offsets (4:1-3, 6:1)
        self.assertEqual(
            self.catalog.to_canonical_node_id("Dan 3:24", scheme="modern"),
            "douay-rheims:Dan.3.24",
        )
        self.assertEqual(
            self.catalog.to_canonical_node_id("Dan 4:1", scheme="modern"),
            "douay-rheims:Dan.3.98",
        )
        self.assertEqual(
            self.catalog.to_canonical_node_id("Dan 4:4", scheme="modern"),
            "douay-rheims:Dan.4.1",
        )
        self.assertEqual(
            self.catalog.to_canonical_node_id("Dan 6:1", scheme="modern"),
            "douay-rheims:Dan.5.31",
        )
        self.assertEqual(
            self.catalog.to_canonical_node_id("Dan 13:1", scheme="modern"),
            "douay-rheims:Dan.13.1",
        )
        self.assertEqual(
            self.catalog.to_canonical_node_id("Dan 14:42", scheme="modern"),
            "douay-rheims:Dan.14.42",
        )

    def test_citation_parsing_prologues_bounds_and_dual_labels(self) -> None:
        self.assertEqual(
            self.catalog.to_canonical_node_id("1 Kings 16:1", scheme="vulgate"),
            "douay-rheims:1Sam.16.1",
        )
        self.assertEqual(
            self.catalog.to_canonical_node_id("Ps. 22, 1", scheme="vulgate"),
            "douay-rheims:Ps.22.1",
        )
        self.assertEqual(
            self.catalog.to_canonical_node_id("Sir P:1", scheme="vulgate"),
            "douay-rheims:Sir.P.1",
        )
        self.assertEqual(
            self.catalog.to_canonical_node_id("douay-rheims:Sir.P.1", scheme="vulgate"),
            "douay-rheims:Sir.P.1",
        )
        self.assertEqual(
            self.catalog.to_canonical_node_id("Jude 9", scheme="modern"),
            "douay-rheims:Jude.1.9",
        )

        # Dual labels
        self.assertEqual(
            self.catalog.format_dual_label("Ps", 22, 1),
            "Psalm 22:1 (Modern Ps 23:1)",
        )
        self.assertEqual(
            self.catalog.format_dual_label("1Sam", 16, 1),
            "1 Kings 16:1 (Modern 1 Sm 16:1)",
        )
        self.assertEqual(
            self.catalog.format_dual_label("John", 6, 54),
            "John 6:54 (Modern Jn 6:53)",
        )
        self.assertEqual(self.catalog.format_dual_label("John", 6, 1), "John 6:1")

        # Bounds checks
        with self.assertRaises(ValueError):
            self.catalog.convert("Gen", 31, 55, from_scheme="modern", to_scheme="vulgate")
        with self.assertRaises(ValueError):
            self.catalog.convert("Mal", 4, 1, from_scheme="modern", to_scheme="vulgate")
        with self.assertRaises(ValueError):
            self.catalog.convert("Ps", 151, 1, from_scheme="modern", to_scheme="vulgate")

    def test_cli_entry_point(self) -> None:
        script_path = Path(__file__).resolve().parent / "versification.py"
        proc = subprocess.run(
            [sys.executable, str(script_path), "John 6:53", "--from-scheme", "modern", "--to-scheme", "vulgate"],
            capture_output=True,
            text=True,
            check=True,
        )
        data = json.loads(proc.stdout)
        self.assertEqual(data["canonical_node_id"], "douay-rheims:John.6.54")
        self.assertEqual(data["output"]["chapter"], 6)
        self.assertEqual(data["output"]["verse"], 54)


if __name__ == "__main__":
    unittest.main()
