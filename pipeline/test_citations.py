#!/usr/bin/env python3
"""Unit tests for pipeline/citations/ (Catholic Scripture citation parser)."""

import json
from pathlib import Path
import subprocess
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import citations as cit


class CitationParserTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        repo_root = Path(__file__).resolve().parent.parent
        cls.parser = cit.CitationParser(repo_root / "corpus" / "versification")

    def test_roman_numeral_parsing_1_to_150_and_invalid_tokens(self) -> None:
        ones = ["", "i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix"]
        tens = ["", "x", "xx", "xxx", "xl", "l", "lx", "lxx", "lxxx", "xc"]
        hundreds = ["", "c"]
        for n in range(1, 151):
            roman = hundreds[n // 100] + tens[(n % 100) // 10] + ones[n % 10]
            self.assertEqual(cit.parse_roman_numeral(roman), n)
            self.assertEqual(cit.parse_roman_numeral(roman.upper() + "."), n)

        for bad in ("", "in", "id", "vv", "mix", "iiii", "0", "12"):
            self.assertIsNone(cit.parse_roman_numeral(bad))

    def test_vulgate_traditional_books_and_roman_chapters(self) -> None:
        cases = [
            ("John vi. 54", "John", 6, 54, "douay-rheims:John.6.54"),
            ("Ps. xxii. 1", "Ps", 22, 1, "douay-rheims:Ps.22.1"),
            ("Gen. iii. 15", "Gen", 3, 15, "douay-rheims:Gen.3.15"),
            ("1 Kings xvi. 1", "1Sam", 16, 1, "douay-rheims:1Sam.16.1"),
            ("I Kings xvi. 1", "1Sam", 16, 1, "douay-rheims:1Sam.16.1"),
            ("II Kings vii. 12", "2Sam", 7, 12, "douay-rheims:2Sam.7.12"),
            ("III Kings xviii. 21", "1Kgs", 18, 21, "douay-rheims:1Kgs.18.21"),
            ("IV Kings ii. 11", "2Kgs", 2, 11, "douay-rheims:2Kgs.2.11"),
            ("1 Paralip. xxix. 11", "1Chr", 29, 11, "douay-rheims:1Chr.29.11"),
            ("1 Par. xvi. 8", "1Chr", 16, 8, "douay-rheims:1Chr.16.8"),
            ("2 Paralip. vii. 14", "2Chr", 7, 14, "douay-rheims:2Chr.7.14"),
            ("1 Esd. i. 1", "Ezra", 1, 1, "douay-rheims:Ezra.1.1"),
            ("2 Esd. ii. 1", "Neh", 2, 1, "douay-rheims:Neh.2.1"),
            ("Tob. iv. 6", "Tob", 4, 6, "douay-rheims:Tob.4.6"),
            ("Tobias xii. 8", "Tob", 12, 8, "douay-rheims:Tob.12.8"),
            ("Judith viii. 1", "Jdt", 8, 1, "douay-rheims:Jdt.8.1"),
            ("Cant. ii. 1", "Song", 2, 1, "douay-rheims:Song.2.1"),
            ("Cant. of Cant. i. 1", "Song", 1, 1, "douay-rheims:Song.1.1"),
            ("Wis. iii. 1", "Wis", 3, 1, "douay-rheims:Wis.3.1"),
            ("Wisd. vii. 26", "Wis", 7, 26, "douay-rheims:Wis.7.26"),
            ("Eccles. i. 2", "Eccl", 1, 2, "douay-rheims:Eccl.1.2"),
            ("Eccli. ii. 1", "Sir", 2, 1, "douay-rheims:Sir.2.1"),
            ("Ecclus. xv. 14", "Sir", 15, 14, "douay-rheims:Sir.15.14"),
            ("Ecclesiasticus xxiv. 1", "Sir", 24, 1, "douay-rheims:Sir.24.1"),
            ("Isaias liii. 5", "Isa", 53, 5, "douay-rheims:Isa.53.5"),
            ("Jeremias xxxi. 31", "Jer", 31, 31, "douay-rheims:Jer.31.31"),
            ("Ezech. xxxvi. 25", "Ezek", 36, 25, "douay-rheims:Ezek.36.25"),
            ("Osee vi. 6", "Hos", 6, 6, "douay-rheims:Hos.6.6"),
            ("Abdias 3", "Obad", 1, 3, "douay-rheims:Obad.1.3"),
            ("Jonas ii. 1", "Jonah", 2, 1, "douay-rheims:Jonah.2.1"),
            ("Micheas v. 2", "Mic", 5, 2, "douay-rheims:Mic.5.2"),
            ("Habacuc ii. 4", "Hab", 2, 4, "douay-rheims:Hab.2.4"),
            ("Sophonias iii. 14", "Zeph", 3, 14, "douay-rheims:Zeph.3.14"),
            ("Aggeus ii. 7", "Hag", 2, 7, "douay-rheims:Hag.2.7"),
            ("Zacharias ix. 9", "Zech", 9, 9, "douay-rheims:Zech.9.9"),
            ("Malachias i. 11", "Mal", 1, 11, "douay-rheims:Mal.1.11"),
            ("1 Mach. ii. 20", "1Macc", 2, 20, "douay-rheims:1Macc.2.20"),
            ("2 Mach. xii. 46", "2Macc", 12, 46, "douay-rheims:2Macc.12.46"),
            ("St. Matt. xxvi. 26", "Matt", 26, 26, "douay-rheims:Matt.26.26"),
            ("St. Luke xxii. 19", "Luke", 22, 19, "douay-rheims:Luke.22.19"),
            ("St. John vi. 54", "John", 6, 54, "douay-rheims:John.6.54"),
            ("1 St. Pet. ii. 9", "1Pet", 2, 9, "douay-rheims:1Pet.2.9"),
            ("1 St. John iv. 8", "1John", 4, 8, "douay-rheims:1John.4.8"),
            ("Matt. V, 3", "Matt", 5, 3, "douay-rheims:Matt.5.3"),
            ("Ps. l. 3", "Ps", 50, 3, "douay-rheims:Ps.50.3"),
            ("Ps. c. 1", "Ps", 100, 1, "douay-rheims:Ps.100.1"),
            ("Ps. cl. 6", "Ps", 150, 6, "douay-rheims:Ps.150.6"),
            ("Apoc. xxi. 1", "Rev", 21, 1, "douay-rheims:Rev.21.1"),
            ("john vi. 54", "John", 6, 54, "douay-rheims:John.6.54"),
        ]
        for raw, osis, ch, v, expected_id in cases:
            with self.subTest(raw=raw):
                parsed = self.parser.parse_citation(raw, scheme="vulgate")
                self.assertEqual(parsed.osis, osis)
                self.assertEqual(parsed.chapter, ch)
                self.assertEqual(parsed.verse, v)
                self.assertEqual(parsed.target, expected_id)
                self.assertEqual(parsed.scheme, "vulgate")

    def test_vulgate_keywords_dashes_lists_following_and_carryover(self) -> None:
        # Multi-citation chain with range expansion
        chain = self.parser.parse_citations("John vi. 54; 1 Cor. xi. 23-29", scheme="vulgate")
        self.assertEqual(len(chain), 2)
        self.assertEqual(chain[0].target, "douay-rheims:John.6.54")
        self.assertEqual(chain[1].osis, "1Cor")
        self.assertEqual(chain[1].verse, 23)
        self.assertEqual(chain[1].verse_end, 29)
        self.assertEqual(
            chain[1].targets,
            tuple(f"douay-rheims:1Cor.11.{v}" for v in range(23, 30)),
        )

        # Unicode en-dash, em-dash, and 'to' connectors
        for dash in ("-", "\u2013", "\u2014", " to "):
            r = self.parser.parse_citation(f"I Cor. xi. 23{dash}29", scheme="vulgate")
            self.assertEqual(len(r.targets), 7)
            self.assertEqual(r.targets[-1], "douay-rheims:1Cor.11.29")

        # chap., ch., c., ver., v., vv., cf., ff., sq., sqq.
        kw_cases = [
            ("cf. Matt. chap. v., ver. 3", "douay-rheims:Matt.5.3", "cf"),
            ("Luke, ch. ii., v. 14", "douay-rheims:Luke.2.14", None),
            ("Gen. c. 3, v. 15", "douay-rheims:Gen.3.15", None),
            ("1 Cor. xi. vv. 23-25", "douay-rheims:1Cor.11.23", None),
        ]
        for txt, target, qual in kw_cases:
            res = self.parser.parse_citation(txt, scheme="vulgate")
            self.assertEqual(res.target, target)
            self.assertEqual(res.qualifier, qual)

        fol1 = self.parser.parse_citation("John vi. 54 ff.", scheme="vulgate")
        self.assertTrue(fol1.following)
        self.assertEqual(fol1.target, "douay-rheims:John.6.54")
        fol2 = self.parser.parse_citation("Ps. xxii. 1 sqq.", scheme="vulgate")
        self.assertTrue(fol2.following)
        self.assertEqual(fol2.target, "douay-rheims:Ps.22.1")

        # Contextual carry-over across semicolons, commas, ibid., ver., and new chapters
        carry = self.parser.parse_citations(
            "John vi. 54, 56; ibid., ver. 58; vii. 4; chap. viii. ver. 12",
            scheme="vulgate",
        )
        self.assertEqual(
            [c.target for c in carry],
            [
                "douay-rheims:John.6.54",
                "douay-rheims:John.6.56",
                "douay-rheims:John.6.58",
                "douay-rheims:John.7.4",
                "douay-rheims:John.8.12",
            ],
        )
        self.assertEqual(carry[2].raw, "ibid., ver. 58")
        self.assertEqual(carry[2].label, "John 6:58")
        self.assertTrue(carry[2].carried_over)

        # Roman 'v.' vs Arabic 'v.' after semicolon
        rom_ch5 = self.parser.parse_citations("Gen. iii. 15; v. 17", scheme="vulgate")
        self.assertEqual([c.target for c in rom_ch5], ["douay-rheims:Gen.3.15", "douay-rheims:Gen.5.17"])

        ibid_v = self.parser.parse_citations("Gen. iii. 15; ibid., v. 17", scheme="vulgate")
        self.assertEqual([c.target for c in ibid_v], ["douay-rheims:Gen.3.15", "douay-rheims:Gen.3.17"])

        arab_v = self.parser.parse_citations("Gen. 3:15; v. 17", scheme="vulgate")
        self.assertEqual([c.target for c in arab_v], ["douay-rheims:Gen.3.15", "douay-rheims:Gen.3.17"])

        # Chapter-only lists & book transitions after comma
        ch_only = self.parser.parse_citations(
            "Matt. v., vi., vii.; John vi., 1 Cor. xi. 23",
            scheme="vulgate",
        )
        self.assertEqual(
            [c.target for c in ch_only],
            [
                "douay-rheims:Matt.5",
                "douay-rheims:Matt.6",
                "douay-rheims:Matt.7",
                "douay-rheims:John.6",
                "douay-rheims:1Cor.11.23",
            ],
        )
        self.assertEqual(ch_only[0].granularity, "chapter")

    def test_modern_ccc_osis_prologues_subverses_and_cross_scheme_equivalence(self) -> None:
        # Cross-scheme equivalence checks required by Issue #2
        self.assertEqual(
            self.parser.parse_citation("Ps. xxii. 1", scheme="vulgate").target,
            "douay-rheims:Ps.22.1",
        )
        self.assertEqual(
            self.parser.parse_citation("Ps 23:1", scheme="modern").target,
            "douay-rheims:Ps.22.1",
        )
        self.assertEqual(
            self.parser.parse_citation("Jn 6:53", scheme="modern").target,
            "douay-rheims:John.6.54",
        )
        self.assertEqual(
            self.parser.parse_citation("John vi. 54", scheme="vulgate").target,
            "douay-rheims:John.6.54",
        )

        # Scheme-sensitive 1 Kings vs 1 Samuel
        self.assertEqual(
            self.parser.parse_citation("1 Kings 16:1", scheme="vulgate").target,
            "douay-rheims:1Sam.16.1",
        )
        self.assertEqual(
            self.parser.parse_citation("1 Kings 16:1", scheme="modern").target,
            "douay-rheims:1Kgs.16.1",
        )
        self.assertEqual(
            self.parser.parse_citation("1 Sam 16:1", scheme="modern").target,
            "douay-rheims:1Sam.16.1",
        )
        self.assertEqual(
            self.parser.parse_citation("1 Sm 16:1", scheme="modern").target,
            "douay-rheims:1Sam.16.1",
        )

        # Modern abbreviations, Prologues, Esther Additions, Daniel Greek sections
        mod_cases = [
            ("Sir 1:1", "douay-rheims:Sir.1.1"),
            ("Sir P:1", "douay-rheims:Sir.P.1"),
            ("Sir. Prol. 1", "douay-rheims:Sir.P.1"),
            ("Sirach Prologue 2", "douay-rheims:Sir.P.2"),
            ("Lam P:1", "douay-rheims:Lam.P.1"),
            ("Rv 21:1", "douay-rheims:Rev.21.1"),
            ("Esth A:1", "douay-rheims:Esth.11.2"),
            ("Esth C:12", "douay-rheims:Esth.14.1"),
            ("Esth F:11", "douay-rheims:Esth.11.1"),
            ("Dan 13:1", "douay-rheims:Dan.13.1"),
            ("Dan 4:1", "douay-rheims:Dan.3.98"),
            ("Jude 9", "douay-rheims:Jude.1.9"),
            ("Phlm 10", "douay-rheims:Phlm.1.10"),
            ("2 Jn 5", "douay-rheims:2John.1.5"),
        ]
        for raw, expected in mod_cases:
            with self.subTest(raw=raw):
                self.assertEqual(self.parser.parse_citation(raw, scheme="modern").target, expected)

        # Verse sub-letters preserve display label and resolve base verse
        sub1 = self.parser.parse_citation("Rom 8:13a", scheme="modern")
        self.assertEqual(sub1.verse, 13)
        self.assertEqual(sub1.subverse, "a")
        self.assertEqual(sub1.label, "Romans 8:13a")
        self.assertEqual(sub1.target, "douay-rheims:Rom.8.13")

        sub2 = self.parser.parse_citation("Jn 6:53a-b", scheme="modern")
        self.assertEqual(sub2.verse, 53)
        self.assertEqual(sub2.subverse, "a")
        self.assertEqual(sub2.subverse_end, "b")
        self.assertEqual(sub2.label, "John 6:53a-b")
        self.assertEqual(sub2.targets, ("douay-rheims:John.6.54",))

        # Ranges crossing versification splits/merges and chapter boundaries
        ps116 = self.parser.parse_citation("Ps 116:1-19", scheme="modern")
        self.assertEqual(len(ps116.targets), 19)
        self.assertEqual(ps116.targets[0], "douay-rheims:Ps.114.1")
        self.assertEqual(ps116.targets[8], "douay-rheims:Ps.114.9")
        self.assertEqual(ps116.targets[9], "douay-rheims:Ps.115.1")
        self.assertEqual(ps116.targets[-1], "douay-rheims:Ps.115.10")

        jn51 = self.parser.parse_citation("Jn 6:51", scheme="modern")
        self.assertEqual(jn51.targets, ("douay-rheims:John.6.51", "douay-rheims:John.6.52"))
        self.assertFalse(jn51.exact)

        cross_ch = self.parser.parse_citation("Gen 1:26-2:3", scheme="modern")
        self.assertEqual(len(cross_ch.targets), 9)
        self.assertEqual(cross_ch.targets[0], "douay-rheims:Gen.1.26")
        self.assertEqual(cross_ch.targets[-1], "douay-rheims:Gen.2.3")

    def test_english_modern_chapter_boundary_graceful_fallback(self) -> None:
        # Mal 4:5 in English RSVCE/KJV corresponds to Mal 3:23 in Hebrew/NABRE
        mal_heb = self.parser.parse_citation("Mal 3:23", scheme="modern")
        mal_eng = self.parser.parse_citation("Mal 4:5", scheme="modern")
        self.assertEqual(mal_heb.target, "douay-rheims:Mal.4.5")
        self.assertTrue(mal_heb.exact)
        self.assertEqual(mal_eng.target, "douay-rheims:Mal.4.5")
        self.assertFalse(mal_eng.exact)
        self.assertIsNotNone(mal_eng.note)

        # Joel 2:28-32 and Gen 31:55 English modern boundaries
        joel_eng = self.parser.parse_citation("Joel 2:28-32", scheme="modern")
        self.assertEqual(joel_eng.targets[0], "douay-rheims:Joel.2.28")
        self.assertEqual(joel_eng.targets[-1], "douay-rheims:Joel.2.32")
        self.assertEqual(self.parser.parse_citation("Gen 31:55", scheme="modern").target, "douay-rheims:Gen.31.55")

        # Truly invalid verses still fail even in fallback-enabled books
        with self.assertRaises(cit.CitationParseError):
            self.parser.parse_citation("Mal 4:9", scheme="modern")
        with self.assertRaises(cit.CitationParseError):
            self.parser.parse_citation("Ps 151:1", scheme="modern")
        with self.assertRaises(cit.CitationParseError):
            self.parser.parse_citation("John 6:72", scheme="modern")

    def test_prose_and_footnote_extraction_with_false_positive_avoidance(self) -> None:
        challoner_note = (
            "Ver. 54. *Except you eat*, &c. To receive the true Body and Blood "
            "(John vi. 54; 1 Cor. xi. 23-29; cf. Ps. xxii. 1-6; ibid., ver. 5)."
        )
        extracted_v = self.parser.extract_citations(challoner_note, scheme="vulgate")
        self.assertEqual(
            [c.target for c in extracted_v],
            [
                "douay-rheims:John.6.54",
                "douay-rheims:1Cor.11.23",
                "douay-rheims:Ps.22.1",
                "douay-rheims:Ps.22.5",
            ],
        )
        for item in extracted_v:
            assert item.span is not None
            self.assertEqual(challoner_note[item.span[0] : item.span[1]], item.raw)

        trent_prose = (
            "As St. Paul teaches (1 Cor. xi. 23-29), and our Lord declares in the "
            "Gospel of St. John, chap. vi., ver. 54. Compare also ver. 58."
        )
        extracted_t = self.parser.extract_citations(trent_prose, scheme="vulgate")
        self.assertEqual(
            [c.target for c in extracted_t],
            [
                "douay-rheims:1Cor.11.23",
                "douay-rheims:John.6.54",
                "douay-rheims:John.6.58",
            ],
        )

        baltimore_qa = (
            "Q. 845. A. From Christ's own words "
            "(St. Matt. xxvi. 26-28; St. Mark xiv. 22-24; St. Luke xxii. 19, 20; Eccli. ii. 1)."
        )
        extracted_b = self.parser.extract_citations(baltimore_qa, scheme="vulgate")
        self.assertEqual(
            [c.target for c in extracted_b],
            [
                "douay-rheims:Matt.26.26",
                "douay-rheims:Mark.14.22",
                "douay-rheims:Luke.22.19",
                "douay-rheims:Luke.22.20",
                "douay-rheims:Sir.2.1",
            ],
        )

        ccc_note = "Cf. Jn 6:53-58; 1 Cor 11:23-26; Ps 23:1-6; Sir P:1; Rv 21:1; Mal 4:5."
        extracted_m = self.parser.extract_citations(ccc_note, scheme="modern")
        self.assertEqual(
            [c.target for c in extracted_m],
            [
                "douay-rheims:John.6.54",
                "douay-rheims:1Cor.11.23",
                "douay-rheims:Ps.22.1",
                "douay-rheims:Sir.P.1",
                "douay-rheims:Rev.21.1",
                "douay-rheims:Mal.4.5",
            ],
        )

        # Comma-separated Arabic ranges and trailing ff./f. tokens must not be misparsed
        ccc_ranges = self.parser.parse_citations(
            "Cf. Rom 11:17-18, 24; Mt 5:23-24, 44-45; Lk 15:11-32, 18:13; Mk 7:33ff.; Gen 15:2 f.",
            scheme="modern",
        )
        self.assertEqual(
            [c.target for c in ccc_ranges],
            [
                "douay-rheims:Rom.11.17",
                "douay-rheims:Rom.11.24",
                "douay-rheims:Matt.5.23",
                "douay-rheims:Matt.5.44",
                "douay-rheims:Luke.15.11",
                "douay-rheims:Luke.18.13",
                "douay-rheims:Mark.7.33",
                "douay-rheims:Gen.15.2",
            ],
        )
        self.assertEqual(ccc_ranges[2].targets, ("douay-rheims:Matt.5.23", "douay-rheims:Matt.5.24"))
        self.assertTrue(ccc_ranges[-2].following)
        self.assertTrue(ccc_ranges[-1].following)

        # False-positive traps in English and theological prose
        traps = (
            "Pope John XXIII, King James I, and St. John Chrysostom (Hom. 46) commented "
            "on Council of Trent, Sess. XIII, cap. 4; ibid., cap. 8. "
            "St. Augustine (Tract. xxvi., n. 13; ibid., n. 15) wrote on p. 12 and pp. 14-16, "
            "q. 75, art. 3, can. 4. Mark 5 items, Luke 2 miles, Job 3 times, Acts 2 was long, "
            'Is 10 large? Am I 2 late? "Sir, I did no harm." Eccli. p. 12 is a page number. '
            "In 1 John iv. 8 we learn that God is charity.\n\n"
            "Ver. 12. Commentary on an unrelated line without Scripture context."
        )
        trap_hits = self.parser.extract_citations(traps, scheme="vulgate")
        self.assertEqual([c.target for c in trap_hits], ["douay-rheims:1John.4.8"])
        trap_hits_mod = self.parser.extract_citations(traps, scheme="modern")
        self.assertEqual([c.target for c in trap_hits_mod], ["douay-rheims:1John.4.8"])

        # Contextual chapter + verse carry-overs inside Challoner-style footnotes
        gen_book = self.parser.catalog.get_book("Gen")
        fn_ctx = cit.CitationContext(scheme="vulgate", book=gen_book, chapter=42)
        fn_hits = self.parser.extract_citations(
            "As above, chapter 37. ver. 35; see also chap. 9, 7, and in the following chapter, ver. 5.",
            scheme="vulgate",
            context=fn_ctx,
        )
        self.assertEqual(
            [c.target for c in fn_hits],
            ["douay-rheims:Gen.37.35", "douay-rheims:Gen.9.7"],
        )

    def test_serialization_superscriptions_canonical_ids_and_errors(self) -> None:
        # Psalm superscription flag
        sup = self.parser.parse_citation("Ps. l. 1", scheme="vulgate")
        self.assertTrue(sup.is_superscription)
        self.assertEqual(sup.target, "douay-rheims:Ps.50.1")
        self.assertIn("Title", sup.dual_label)

        # Canonical node ID input
        cid = self.parser.parse_citation("douay-rheims:Sir.P.1", scheme="vulgate")
        self.assertEqual(cid.target, "douay-rheims:Sir.P.1")
        self.assertEqual(cid.chapter, "P")
        self.assertEqual(cid.verse, 1)

        # Compact dictionary serialization & JSON round-trip
        parsed = cit.parse_citations("Jn 6:53-54; Rom 8:13a", scheme="modern")
        dicts = cit.serialize_citations(parsed, include_dual_label=True)
        encoded = json.dumps(dicts, indent=2, ensure_ascii=False)
        decoded = json.loads(encoded)
        self.assertEqual(decoded[0]["target"], "douay-rheims:John.6.54")
        self.assertEqual(decoded[0]["targets"], ["douay-rheims:John.6.54", "douay-rheims:John.6.55"])
        self.assertEqual(decoded[0]["dual_label"], "John 6:54-55 (Modern Jn 6:53-54)")
        self.assertEqual(decoded[1]["subverse"], "a")
        self.assertNotIn("following", decoded[0])

        # Error handling
        with self.assertRaises(ValueError):
            self.parser.parse_citations("John 6:54", scheme="invalid")
        with self.assertRaises(cit.CitationParseError):
            self.parser.parse_citation("John vi. 54; 1 Cor. xi. 23", scheme="vulgate")
        with self.assertRaises(cit.CitationParseError):
            self.parser.parse_citations("John 6:58-53", scheme="vulgate")
        with self.assertRaises(cit.CitationParseError):
            self.parser.parse_citations("ver. 12", scheme="vulgate")
        with self.assertRaises(cit.CitationParseError):
            self.parser.parse_citations("Not a Bible verse", scheme="vulgate")

    def test_cli_entry_points(self) -> None:
        repo_root = Path(__file__).resolve().parent.parent
        env = dict(**__import__("os").environ)
        env["PYTHONPATH"] = str(repo_root)

        proc_mod = subprocess.run(
            [
                sys.executable,
                "-m",
                "pipeline.citations",
                "John vi. 54; 1 Cor. xi. 23-29",
                "--scheme",
                "vulgate",
            ],
            capture_output=True,
            text=True,
            env=env,
            check=True,
        )
        data_mod = json.loads(proc_mod.stdout)
        self.assertEqual(len(data_mod), 2)
        self.assertEqual(data_mod[0]["target"], "douay-rheims:John.6.54")
        self.assertEqual(len(data_mod[1]["targets"]), 7)

        script_path = Path(__file__).resolve().parent / "citations" / "parser.py"
        proc_script = subprocess.run(
            [
                sys.executable,
                str(script_path),
                "Cf. Ps 23:1-6; Mal 4:5.",
                "--scheme",
                "modern",
                "--mode",
                "extract",
                "--dual-label",
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        data_script = json.loads(proc_script.stdout)
        self.assertEqual([item["target"] for item in data_script], ["douay-rheims:Ps.22.1", "douay-rheims:Mal.4.5"])

        proc_err = subprocess.run(
            [sys.executable, str(script_path), "Not a citation", "--scheme", "vulgate"],
            capture_output=True,
            text=True,
        )
        self.assertNotEqual(proc_err.returncode, 0)


if __name__ == "__main__":
    unittest.main()
