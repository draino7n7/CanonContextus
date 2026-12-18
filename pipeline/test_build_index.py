#!/usr/bin/env python3
"""Unit and full Wave 1 integration tests for pipeline/build_index.py."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from typing import Any, Dict, List

PIPELINE_DIR = Path(__file__).resolve().parent
REPO_ROOT = PIPELINE_DIR.parent
if str(PIPELINE_DIR) not in sys.path:
    sys.path.insert(0, str(PIPELINE_DIR))

from build_index import (
    BuildIndexError,
    FORBIDDEN_EXTERNAL_PROSE_FIELDS,
    _build_node_search_text,
    _format_node_label,
    _format_node_snippet,
    build_index,
)


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def _build_synthetic_repo(root: Path) -> None:
    """Create a minimal multi-work synthetic corpus with dual versification and links."""
    corpus = root / "corpus"
    vers_dir = corpus / "versification"
    works_dir = corpus / "works"
    links_dir = corpus / "links"
    (root / "documents").mkdir(parents=True, exist_ok=True)

    # Copy real versification files so 73-book canon and Vulgate-Modern rules are authentic.
    src_vers = REPO_ROOT / "corpus" / "versification"
    vers_dir.mkdir(parents=True, exist_ok=True)
    for fname in ("books.json", "vulgate_modern_map.json"):
        (vers_dir / fname).write_text(
            (src_vers / fname).read_text(encoding="utf-8"),
            encoding="utf-8",
            newline="\n",
        )

    _write_json(
        corpus / "catalog.json",
        {
            "schema_version": "1.0.0",
            "project": "Canon Contextus Test",
            "website": "https://canoncontextus.org",
            "license": "The Unlicense (Public Domain)",
            "works": [
                {
                    "work": "douay-rheims",
                    "work_title": "Douay-Rheims Catholic Bible (1899)",
                    "text_status": "public_domain",
                    "language": "en",
                    "versification_scheme": "vulgate",
                    "manifest": "works/douay-rheims/manifest.json",
                },
                {
                    "work": "baltimore-catechism",
                    "work_title": "Baltimore Catechism No. 3 (1885)",
                    "text_status": "public_domain",
                    "language": "en",
                    "citation_scheme": "vulgate",
                    "manifest": "works/baltimore-catechism/manifest.json",
                },
                {
                    "work": "catechism-of-trent",
                    "work_title": "Catechism of the Council of Trent (1923)",
                    "text_status": "public_domain",
                    "language": "en",
                    "citation_scheme": "vulgate",
                    "manifest": "works/catechism-of-trent/manifest.json",
                },
                {
                    "work": "catechism-ccc",
                    "work_title": "Catechism of the Catholic Church (1992 Citation Index)",
                    "text_status": "external_copyrighted",
                    "language": "en",
                    "citation_scheme": "modern",
                    "manifest": "works/catechism-ccc/manifest.json",
                },
            ],
        },
    )

    # 1. Synthetic Douay-Rheims (Psalms 22, 1 Samuel 16, John 6, Sirach Prologue)
    _write_json(
        works_dir / "douay-rheims" / "manifest.json",
        {
            "schema_version": "1.0.0",
            "work": "douay-rheims",
            "work_title": "Douay-Rheims Catholic Bible (1899)",
            "text_status": "public_domain",
            "language": "en",
            "versification_scheme": "vulgate",
            "files": [
                "OT-09_1-Samuel.json",
                "OT-21_Psalms.json",
                "OT-26_Sirach.json",
                "NT-04_John.json",
            ],
        },
    )
    _write_json(
        works_dir / "douay-rheims" / "OT-09_1-Samuel.json",
        {
            "schema_version": "1.0.0",
            "work": "douay-rheims",
            "work_title": "Douay-Rheims Catholic Bible (1899)",
            "text_status": "public_domain",
            "order": 9,
            "testament": "OT",
            "testament_order": 9,
            "code": "OT-09_1-Samuel",
            "book": "1Sam",
            "osis": "1Sam",
            "usfm": "1SA",
            "vulgate_title": "1 Kings",
            "modern_title": "1 Samuel",
            "deuterocanonical": False,
            "has_prologue": False,
            "chapters": {
                "16": {
                    "1": {
                        "text": "And the Lord said to Samuel: How long wilt thou mourn for Saul?",
                    }
                }
            },
        },
    )
    _write_json(
        works_dir / "douay-rheims" / "OT-21_Psalms.json",
        {
            "schema_version": "1.0.0",
            "work": "douay-rheims",
            "work_title": "Douay-Rheims Catholic Bible (1899)",
            "text_status": "public_domain",
            "order": 21,
            "testament": "OT",
            "testament_order": 21,
            "code": "OT-21_Psalms",
            "book": "Ps",
            "osis": "Ps",
            "usfm": "PSA",
            "vulgate_title": "Psalms",
            "modern_title": "Psalms",
            "deuterocanonical": False,
            "has_prologue": False,
            "chapters": {
                "22": {
                    "1": {
                        "text": "A psalm for David. The Lord ruleth me: and I shall want nothing.",
                    }
                }
            },
        },
    )
    _write_json(
        works_dir / "douay-rheims" / "OT-26_Sirach.json",
        {
            "schema_version": "1.0.0",
            "work": "douay-rheims",
            "work_title": "Douay-Rheims Catholic Bible (1899)",
            "text_status": "public_domain",
            "order": 26,
            "testament": "OT",
            "testament_order": 26,
            "code": "OT-26_Sirach",
            "book": "Sir",
            "osis": "Sir",
            "usfm": "SIR",
            "vulgate_title": "Ecclesiasticus",
            "modern_title": "Sirach",
            "deuterocanonical": True,
            "has_prologue": True,
            "chapters": {
                "P": {
                    "1": {
                        "text": "The knowledge of many and great things hath been shewn us by the law.",
                    }
                }
            },
        },
    )
    _write_json(
        works_dir / "douay-rheims" / "NT-04_John.json",
        {
            "schema_version": "1.0.0",
            "work": "douay-rheims",
            "work_title": "Douay-Rheims Catholic Bible (1899)",
            "text_status": "public_domain",
            "order": 50,
            "testament": "NT",
            "testament_order": 4,
            "code": "NT-04_John",
            "book": "John",
            "osis": "John",
            "usfm": "JHN",
            "vulgate_title": "John",
            "modern_title": "John",
            "deuterocanonical": False,
            "has_prologue": False,
            "chapters": {
                "6": {
                    "54": {
                        "text": "Then Jesus said to them: Amen, amen I say unto you: Except you eat the flesh of the Son of man...",
                        "footnotes": ["See Psalm 22:1 and 1 Kings 16:1."],
                        "citations": [
                            {
                                "raw": "Ps. 22:1",
                                "label": "Psalm 22:1",
                                "scheme": "vulgate",
                                "osis": "Ps",
                                "chapter": 22,
                                "verse": 1,
                                "target": "douay-rheims:Ps.22.1",
                                "targets": ["douay-rheims:Ps.22.1"],
                            },
                            {
                                "raw": "John 6:54",
                                "label": "John 6:54",
                                "scheme": "vulgate",
                                "osis": "John",
                                "chapter": 6,
                                "verse": 54,
                                "target": "douay-rheims:John.6.54",
                                "targets": ["douay-rheims:John.6.54"],
                            },
                        ],
                    }
                }
            },
        },
    )

    # 2. Synthetic Baltimore Catechism (prayers + L0 + L23)
    _write_json(
        works_dir / "baltimore-catechism" / "manifest.json",
        {
            "schema_version": "1.0.0",
            "work": "baltimore-catechism",
            "work_title": "Baltimore Catechism No. 3 (1885)",
            "text_status": "public_domain",
            "language": "en",
            "citation_scheme": "vulgate",
            "files": ["00_Prayers.json", "23_Eucharist.json"],
        },
    )
    _write_json(
        works_dir / "baltimore-catechism" / "00_Prayers.json",
        {
            "schema_version": "1.0.0",
            "work": "baltimore-catechism",
            "work_title": "Baltimore Catechism No. 3 (1885)",
            "text_status": "public_domain",
            "lesson": 0,
            "lesson_title": "Prayers and Introductory Catechism",
            "question_range": [1, 1],
            "node_count": 2,
            "nodes": [
                {
                    "id": "baltimore-catechism:P.1",
                    "type": "prayer",
                    "lesson": 0,
                    "prayer_number": 1,
                    "title": "The Lord's Prayer",
                    "text": "Our Father, who art in heaven, hallowed be Thy name.",
                    "citations": [
                        {
                            "raw": "Ps. 22",
                            "label": "Psalm 22",
                            "scheme": "vulgate",
                            "osis": "Ps",
                            "chapter": 22,
                            "granularity": "chapter",
                            "target": "douay-rheims:Ps.22",
                            "targets": ["douay-rheims:Ps.22"],
                        }
                    ],
                },
                {
                    "id": "baltimore-catechism:L0.Q1",
                    "type": "qa",
                    "lesson": 0,
                    "question_number": 1,
                    "question": "Who made the world?",
                    "text": "God made the world.",
                },
            ],
        },
    )
    _write_json(
        works_dir / "baltimore-catechism" / "23_Eucharist.json",
        {
            "schema_version": "1.0.0",
            "work": "baltimore-catechism",
            "work_title": "Baltimore Catechism No. 3 (1885)",
            "text_status": "public_domain",
            "lesson": 23,
            "lesson_title": "On the Ends for which the Holy Eucharist was Instituted",
            "question_range": [905, 905],
            "node_count": 1,
            "nodes": [
                {
                    "id": "baltimore-catechism:L23.Q905",
                    "type": "qa",
                    "lesson": 23,
                    "question_number": 905,
                    "council_question": 256,
                    "question": "Is it a sin to receive Holy Communion after breaking fast?",
                    "text": "It is a great sin to receive Holy Communion knowingly after breaking fast.",
                    "notes": ["Explanation from Kinkead 1891."],
                }
            ],
        },
    )

    # 3. Synthetic Catechism of Trent
    _write_json(
        works_dir / "catechism-of-trent" / "manifest.json",
        {
            "schema_version": "1.0.0",
            "work": "catechism-of-trent",
            "work_title": "Catechism of the Council of Trent (1923)",
            "text_status": "public_domain",
            "language": "en",
            "citation_scheme": "vulgate",
            "files": ["02_Part-2_The-Sacraments.json"],
        },
    )
    _write_json(
        works_dir / "catechism-of-trent" / "02_Part-2_The-Sacraments.json",
        {
            "schema_version": "1.0.0",
            "work": "catechism-of-trent",
            "work_title": "Catechism of the Council of Trent (1923)",
            "text_status": "public_domain",
            "part": 2,
            "part_title": "Part II: The Sacraments",
            "chapter_index": [
                {"chapter": 4, "chapter_title": "The Sacrament of the Eucharist"}
            ],
            "node_count": 1,
            "nodes": [
                {
                    "id": "catechism-of-trent:2.4.25",
                    "part": 2,
                    "chapter": 4,
                    "paragraph": 25,
                    "part_title": "Part II: The Sacraments",
                    "chapter_title": "The Sacrament of the Eucharist",
                    "section_title": "The Eucharist Signifies Three Things",
                    "breadcrumb": "Part II: The Sacraments > The Sacrament of the Eucharist > The Eucharist Signifies Three Things",
                    "text": "The Eucharist is the most august Sacrament of the New Law.",
                    "footnotes": ["John vi. 54."],
                    "citations": [
                        {
                            "raw": "John vi. 54",
                            "label": "John 6:54",
                            "scheme": "vulgate",
                            "osis": "John",
                            "chapter": 6,
                            "verse": 54,
                            "target": "douay-rheims:John.6.54",
                            "targets": ["douay-rheims:John.6.54"],
                        }
                    ],
                }
            ],
        },
    )

    # 4. Synthetic Catechism CCC (external_copyrighted)
    _write_json(
        works_dir / "catechism-ccc" / "manifest.json",
        {
            "schema_version": "1.0.0",
            "work": "catechism-ccc",
            "work_title": "Catechism of the Catholic Church (1992 Citation Index)",
            "text_status": "external_copyrighted",
            "language": "en",
            "citation_scheme": "modern",
            "official_external_url": "https://www.vatican.va/archive/ENG0015/_INDEX.HTM",
            "files": ["part-2.json"],
        },
    )
    _write_json(
        works_dir / "catechism-ccc" / "part-2.json",
        {
            "schema_version": "1.0.0",
            "work": "catechism-ccc",
            "work_title": "Catechism of the Catholic Church (1992 Citation Index)",
            "text_status": "external_copyrighted",
            "part": 2,
            "part_title": "Part II: The Celebration of the Christian Mystery",
            "paragraph_range": [1384, 1385],
            "node_count": 2,
            "nodes": [
                {
                    "id": "catechism-ccc:1384",
                    "paragraph": 1384,
                    "label": "CCC 1384",
                    "part": 2,
                    "part_title": "Part II: The Celebration of the Christian Mystery",
                    "section_title": "Section Two: The Seven Sacraments of the Church",
                    "chapter_title": "Chapter One: The Sacraments of Christian Initiation",
                    "article_title": "Article 3: The Sacrament of the Eucharist",
                    "subsection_title": "VI. The Paschal Banquet",
                    "breadcrumb": "Part II: The Celebration of the Christian Mystery > VI. The Paschal Banquet",
                    "external_url": "https://www.vatican.va/archive/ENG0015/__P42.HTM",
                    "citations": [
                        {
                            "raw": "Jn 6:53",
                            "label": "John 6:53",
                            "scheme": "modern",
                            "osis": "John",
                            "chapter": 6,
                            "verse": 53,
                            "target": "douay-rheims:John.6.54",
                            "targets": ["douay-rheims:John.6.54"],
                        },
                        {
                            "label": "CCC 1385",
                            "target_work": "catechism-ccc",
                            "paragraph": 1385,
                            "relationship": "cross_reference",
                            "target": "catechism-ccc:1385",
                            "targets": ["catechism-ccc:1385"],
                        },
                    ],
                },
                {
                    "id": "catechism-ccc:1385",
                    "paragraph": 1385,
                    "label": "CCC 1385",
                    "part": 2,
                    "part_title": "Part II: The Celebration of the Christian Mystery",
                    "section_title": "Section Two: The Seven Sacraments of the Church",
                    "chapter_title": "Chapter One: The Sacraments of Christian Initiation",
                    "article_title": "Article 3: The Sacrament of the Eucharist",
                    "subsection_title": "VI. The Paschal Banquet",
                    "breadcrumb": "Part II: The Celebration of the Christian Mystery > VI. The Paschal Banquet",
                    "external_url": "https://www.vatican.va/archive/ENG0015/__P42.HTM",
                },
            ],
        },
    )

    # 5. Standalone link set with duplicate edge (should deduplicate cleanly) + cross-ref
    _write_json(
        links_dir / "scripture_cross_references_test.json",
        {
            "schema_version": "1.0.0",
            "link_set": "scripture_cross_references_test",
            "title": "Test Cross References",
            "links": [
                {
                    "source": "douay-rheims:1Sam.16.1",
                    "target": "douay-rheims:John.6.54",
                    "relationship": "cross_reference",
                    "label": "John 6:54",
                },
                {
                    "source": "douay-rheims:John.6.54",
                    "target": "douay-rheims:Ps.22.1",
                    "relationship": "cross_reference",
                },
            ],
        },
    )


class TestBuildIndexUnit(unittest.TestCase):
    def _make_temp_repo(self) -> Path:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        _build_synthetic_repo(root)
        return root

    def test_routing_dual_versification_dedup_and_copyright_guardrail(self) -> None:
        root = self._make_temp_repo()
        out = root / "compiled"
        pagefind_out = root / "pagefind_html"

        stats = build_index(
            repo_root=root,
            output_dir=out,
            write_search_records=True,
            pagefind_dir=pagefind_out,
        )
        # Edges:
        #   John.6.54 -> Ps.22.1 (deduplicated from inline + TSK!)
        #   P.1 -> Ps.22 (chapter granularity)
        #   2.4.25 -> John.6.54
        #   1384 -> John.6.54
        #   1384 -> 1385
        #   1Sam.16.1 -> John.6.54
        # Self-loop John.6.54 -> John.6.54 is skipped.
        self.assertEqual(stats["outgoing_edge_count"], 6)
        self.assertEqual(stats["reverse_backlink_count"], 6)
        self.assertEqual(stats["work_count"], 4)

        # Verify O(1) routing across all 4 works
        dr_john_route = json.loads(
            (out / "routes" / "douay-rheims" / "John.json").read_text(encoding="utf-8")
        )
        self.assertEqual(dr_john_route["nodes"]["douay-rheims:John.6.54"], "John.6")
        dr_index_route = json.loads(
            (out / "routes" / "douay-rheims.json").read_text(encoding="utf-8")
        )
        self.assertEqual(dr_index_route["chapters"]["douay-rheims:Ps.22"], "Ps.22")

        trent_route = json.loads(
            (out / "routes" / "catechism-of-trent.json").read_text(encoding="utf-8")
        )
        self.assertEqual(trent_route["nodes"]["catechism-of-trent:2.4.25"], "2.4")

        bc_route = json.loads(
            (out / "routes" / "baltimore-catechism.json").read_text(encoding="utf-8")
        )
        self.assertEqual(bc_route["nodes"]["baltimore-catechism:P.1"], "P")
        self.assertEqual(bc_route["nodes"]["baltimore-catechism:L0.Q1"], "L0")
        self.assertEqual(bc_route["nodes"]["baltimore-catechism:L23.Q905"], "L23")

        ccc_route = json.loads(
            (out / "routes" / "catechism-ccc.json").read_text(encoding="utf-8")
        )
        self.assertEqual(ccc_route["nodes"]["catechism-ccc:1384"], "1384-1385")
        self.assertEqual(ccc_route["nodes"]["catechism-ccc:1385"], "1384-1385")

        # Verify dual versification bundle and chunk labels
        vers_bundle = json.loads((out / "versification.json").read_text(encoding="utf-8"))
        self.assertEqual(vers_bundle["lookup"]["vulgate"]["1 kings"], "1Sam")
        self.assertEqual(vers_bundle["lookup"]["modern"]["1 kings"], "1Kgs")
        self.assertEqual(vers_bundle["lookup"]["modern"]["1 sam"], "1Sam")
        self.assertEqual(vers_bundle["lookup"]["vulgate"]["psalm"], "Ps")

        ps22_chunk = json.loads(
            (out / "chunks" / "douay-rheims" / "Ps.22.json").read_text(encoding="utf-8")
        )
        self.assertEqual(ps22_chunk["dual_label"], "Psalm 22 (Modern Ps 23)")
        self.assertEqual(ps22_chunk["chapter_backlink_count"], 1)
        self.assertEqual(
            ps22_chunk["nodes"][0]["dual_label"], "Psalm 22:1 (Modern Ps 23:1)"
        )

        sam16_chunk = json.loads(
            (out / "chunks" / "douay-rheims" / "1Sam.16.json").read_text(encoding="utf-8")
        )
        self.assertEqual(sam16_chunk["dual_label"], "1 Kings 16 (Modern 1 Samuel 16)")
        self.assertEqual(
            sam16_chunk["nodes"][0]["dual_label"], "1 Kings 16:1 (Modern 1 Sm 16:1)"
        )

        # Verify backlinks on John.6.54: Trent, CCC (zero prose), and 1Sam (with dual label)
        j6_links = json.loads(
            (out / "links" / "douay-rheims" / "John.6.json").read_text(encoding="utf-8")
        )
        j54_backlinks = j6_links["backlinks"]["douay-rheims:John.6.54"]
        self.assertEqual(len(j54_backlinks), 3)
        self.assertEqual(
            [b["source"] for b in j54_backlinks],
            [
                "catechism-of-trent:2.4.25",
                "catechism-ccc:1384",
                "douay-rheims:1Sam.16.1",
            ],
        )
        # Public-domain source has snippet; external_copyrighted has zero prose + external_url
        self.assertIn("snippet", j54_backlinks[0])
        for forbidden in FORBIDDEN_EXTERNAL_PROSE_FIELDS:
            self.assertNotIn(forbidden, j54_backlinks[1])
        self.assertEqual(
            j54_backlinks[1]["external_url"],
            "https://www.vatican.va/archive/ENG0015/__P42.HTM",
        )
        self.assertEqual(
            j54_backlinks[2]["source_dual_label"], "1 Kings 16:1 (Modern 1 Sm 16:1)"
        )

        # Verify chapter-level backlink on Ps.22
        ps22_links = json.loads(
            (out / "links" / "douay-rheims" / "Ps.22.json").read_text(encoding="utf-8")
        )
        self.assertEqual(
            [b["source"] for b in ps22_links["backlinks"]["douay-rheims:Ps.22"]],
            ["baltimore-catechism:P.1"],
        )

        # Verify outgoing CCC -> CCC link has zero prose
        ccc_links = json.loads(
            (out / "links" / "catechism-ccc" / "1384-1385.json").read_text(encoding="utf-8")
        )
        ccc_1384_out = ccc_links["outgoing"]["catechism-ccc:1384"]
        ccc_to_ccc = [e for e in ccc_1384_out if e["target"] == "catechism-ccc:1385"][0]
        for forbidden in FORBIDDEN_EXTERNAL_PROSE_FIELDS:
            self.assertNotIn(forbidden, ccc_to_ccc)
        self.assertTrue(ccc_to_ccc["external_url"].startswith("https://"))

        # Verify search_records.json and pagefind HTML strictly exclude external_copyrighted
        search_payload = json.loads((out / "search_records.json").read_text(encoding="utf-8"))
        search_works = {r["work"] for r in search_payload["records"]}
        self.assertEqual(
            search_works,
            {"douay-rheims", "baltimore-catechism", "catechism-of-trent"},
        )
        self.assertFalse((pagefind_out / "catechism-ccc").exists())
        j6_html_path = pagefind_out / "douay-rheims" / "John.6.html"
        self.assertTrue(j6_html_path.exists())
        j6_html = j6_html_path.read_text(encoding="utf-8")
        self.assertIn('data-pagefind-filter="work:douay-rheims"', j6_html)
        self.assertIn('data-pagefind-meta="work:douay-rheims"', j6_html)
        self.assertIn('data-pagefind-meta="chunk:John.6"', j6_html)
        self.assertIn('<h2 id="douay-rheims:John.6.54">', j6_html)

    def test_deterministic_byte_identical_rebuilds_and_stale_cleanup(self) -> None:
        root = self._make_temp_repo()
        out_a = root / "out_a"
        out_b = root / "out_b"

        build_index(repo_root=root, output_dir=out_a, write_search_records=True)
        # Seed a stale file inside out_b/chunks to verify stale artifact cleanup
        stale = out_b / "chunks" / "douay-rheims" / "STALE.json"
        stale.parent.mkdir(parents=True, exist_ok=True)
        stale.write_text("{}", encoding="utf-8")

        build_index(repo_root=root, output_dir=out_b, write_search_records=True)
        self.assertFalse(stale.exists())

        files_a = {
            p.relative_to(out_a): p.read_bytes() for p in sorted(out_a.rglob("*")) if p.is_file()
        }
        files_b = {
            p.relative_to(out_b): p.read_bytes() for p in sorted(out_b.rglob("*")) if p.is_file()
        }
        self.assertEqual(set(files_a.keys()), set(files_b.keys()))
        for rel, raw_bytes in files_a.items():
            self.assertFalse(raw_bytes.startswith(b"\xef\xbb\xbf"), f"UTF-8 BOM in {rel}")
            self.assertNotIn(b"\r\n", raw_bytes, f"CRLF detected in {rel}")
            self.assertEqual(raw_bytes, files_b[rel], f"Non-deterministic output in {rel}")

    def test_broken_inline_and_standalone_links_fail_compilation(self) -> None:
        root = self._make_temp_repo()
        bad_link_file = root / "corpus" / "links" / "broken.json"
        _write_json(
            bad_link_file,
            {
                "schema_version": "1.0.0",
                "link_set": "broken",
                "title": "Broken",
                "links": [
                    {
                        "source": "douay-rheims:John.6.54",
                        "target": "douay-rheims:John.99.99",
                    }
                ],
            },
        )
        out = root / "out"
        with self.assertRaises(BuildIndexError) as ctx:
            build_index(repo_root=root, output_dir=out)
        self.assertIn("douay-rheims:John.99.99", str(ctx.exception))

        # Verify CLI exits non-zero on broken references
        proc = subprocess.run(
            [
                sys.executable,
                str(PIPELINE_DIR / "build_index.py"),
                "--repo-root",
                str(root),
                "--output-dir",
                str(out),
            ],
            capture_output=True,
            text=True,
        )
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("INDEX BUILD FAILED", proc.stderr)

    def test_external_copyrighted_prose_rejection(self) -> None:
        root = self._make_temp_repo()
        ccc_part2 = root / "corpus" / "works" / "catechism-ccc" / "part-2.json"
        payload = json.loads(ccc_part2.read_text(encoding="utf-8"))
        payload["nodes"][0]["text"] = "Copyrighted prose leak"
        _write_json(ccc_part2, payload)

        with self.assertRaises(BuildIndexError) as ctx:
            build_index(repo_root=root, output_dir=root / "out")
        self.assertIn("Copyright guardrail violation", str(ctx.exception))

    def test_forwards_optional_douay_rheims_flow_flags_into_chunks(self) -> None:
        root = self._make_temp_repo()
        ps_path = root / "corpus" / "works" / "douay-rheims" / "OT-21_Psalms.json"
        ps_payload = json.loads(ps_path.read_text(encoding="utf-8"))
        ps_payload["chapters"]["22"]["1"]["poetry"] = True
        ps_payload["chapters"]["22"]["1"]["stanza_start"] = True
        ps_payload["chapters"]["22"]["2"] = {
            "text": "He hath set me in a place of pasture.",
            "poetry": True,
        }
        _write_json(ps_path, ps_payload)

        john_path = root / "corpus" / "works" / "douay-rheims" / "NT-04_John.json"
        john_payload = json.loads(john_path.read_text(encoding="utf-8"))
        john_payload["chapters"]["6"]["54"]["paragraph_start"] = True
        _write_json(john_path, john_payload)

        out = root / "out"
        build_index(repo_root=root, output_dir=out)

        ps22_chunk = json.loads(
            (out / "chunks" / "douay-rheims" / "Ps.22.json").read_text(encoding="utf-8")
        )
        self.assertIs(ps22_chunk["nodes"][0]["poetry"], True)
        self.assertIs(ps22_chunk["nodes"][0]["stanza_start"], True)
        self.assertNotIn("paragraph_start", ps22_chunk["nodes"][0])
        self.assertIs(ps22_chunk["nodes"][1]["poetry"], True)
        self.assertNotIn("stanza_start", ps22_chunk["nodes"][1])

        j6_chunk = json.loads(
            (out / "chunks" / "douay-rheims" / "John.6.json").read_text(encoding="utf-8")
        )
        self.assertIs(j6_chunk["nodes"][0]["paragraph_start"], True)
        self.assertNotIn("poetry", j6_chunk["nodes"][0])

    def test_liturgical_mass_id_chunking_metadata_search_and_backlinks(self) -> None:
        root = self._make_temp_repo()
        works_dir = root / "corpus" / "works"
        catalog_path = root / "corpus" / "catalog.json"
        catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
        catalog["works"].append(
            {
                "work": "roman-missal",
                "work_title": "The Roman Missal (Pre-1931 Latin-English)",
                "text_status": "public_domain",
                "language": "la-en",
                "citation_scheme": "vulgate",
                "manifest": "works/roman-missal/manifest.json",
            }
        )
        _write_json(catalog_path, catalog)

        _write_json(
            works_dir / "roman-missal" / "manifest.json",
            {
                "schema_version": "1.0.0",
                "work": "roman-missal",
                "work_title": "The Roman Missal (Pre-1931 Latin-English)",
                "text_status": "public_domain",
                "language": "la-en",
                "citation_scheme": "vulgate",
                "files": [
                    "00_Ordinary.json",
                    "02_Proper-of-the-Season.json",
                ],
            },
        )
        _write_json(
            works_dir / "roman-missal" / "00_Ordinary.json",
            {
                "schema_version": "1.0.0",
                "work": "roman-missal",
                "work_title": "The Roman Missal (Pre-1931 Latin-English)",
                "text_status": "public_domain",
                "division": 0,
                "division_title": "Ordinary of the Mass",
                "nodes": [
                    {
                        "id": "roman-missal:ordo.canon.te-igitur",
                        "mass_id": "ordo.canon",
                        "mass_title": "Canon of the Mass",
                        "title": "Te igitur",
                        "type": "prayer",
                        "latin_incipit": "Te igitur",
                        "latin_text": "Te igitur, clementissime Pater, per Jesum Christum...",
                        "text": "We therefore humbly pray and beseech Thee, most merciful Father...",
                        "rubrics": ["Extending and joining his hands, the Priest begins the Canon."],
                    }
                ],
            },
        )
        _write_json(
            works_dir / "roman-missal" / "02_Proper-of-the-Season.json",
            {
                "schema_version": "1.0.0",
                "work": "roman-missal",
                "work_title": "The Roman Missal (Pre-1931 Latin-English)",
                "text_status": "public_domain",
                "division": 1,
                "division_title": "Proper of the Season",
                "nodes": [
                    {
                        "id": "roman-missal:tempora.easter-sunday.introit",
                        "mass_id": "tempora.easter-sunday",
                        "mass_title": "Easter Sunday",
                        "title": "Introit",
                        "latin_incipit": "Resurrexi",
                        "liturgical_rank": "Double of the First Class",
                        "liturgical_color": "White",
                        "roman_station": "St. Mary Major",
                        "feast_date": "Movable (Easter)",
                        "season": "Eastertide",
                        "latin_text": "Resurrexi, et adhuc tecum sum, alleluia.",
                        "text": "I arose, and am still with Thee, alleluia.",
                        "rubrics": ["Station at St. Mary Major."],
                    },
                    {
                        "id": "roman-missal:tempora.easter-sunday.sequence",
                        "mass_id": "tempora.easter-sunday",
                        "mass_title": "Easter Sunday",
                        "title": "Sequence",
                        "latin_text": "Victimae paschali laudes immolent Christiani.",
                        "text": "Forth to the Paschal Victim Christians bring their sacrifice of praise.",
                        "poetry": True,
                        "stanza_start": True,
                    },
                    {
                        "id": "roman-missal:tempora.corpus-christi.introit",
                        "mass_id": "tempora.corpus-christi",
                        "mass_title": "Feast of Corpus Christi",
                        "title": "Introit",
                        "latin_incipit": "Cibavit eos",
                        "liturgical_rank": "Double of the First Class",
                        "liturgical_color": "White",
                        "season": "After Pentecost",
                        "latin_text": "Cibavit eos ex adipe frumenti, alleluia.",
                        "text": "He fed them with the fat of wheat, alleluia.",
                        "citations": [
                            {
                                "raw": "Ps. 22:1",
                                "label": "Psalm 22:1",
                                "scheme": "vulgate",
                                "osis": "Ps",
                                "chapter": 22,
                                "verse": 1,
                                "target": "douay-rheims:Ps.22.1",
                                "targets": ["douay-rheims:Ps.22.1"],
                            }
                        ],
                    },
                    {
                        "id": "roman-missal:tempora.corpus-christi.gospel",
                        "mass_id": "tempora.corpus-christi",
                        "mass_title": "Feast of Corpus Christi",
                        "title": "Gospel",
                        "type": "prayer",
                        "latin_text": "Caro enim mea vere est cibus, et sanguis meus vere est potus.",
                        "text": "For my flesh is meat indeed: and my blood is drink indeed.",
                        "rubrics": ["Gospel of St. John 6:56-59 (Vulgate 6:54-57)."],
                        "citations": [
                            {
                                "raw": "John 6:54",
                                "label": "John 6:54",
                                "scheme": "vulgate",
                                "osis": "John",
                                "chapter": 6,
                                "verse": 54,
                                "target": "douay-rheims:John.6.54",
                                "targets": ["douay-rheims:John.6.54"],
                            }
                        ],
                    },
                ],
            },
        )

        # Direct helper checks
        sample_gospel = {
            "id": "roman-missal:tempora.corpus-christi.gospel",
            "mass_id": "tempora.corpus-christi",
            "mass_title": "Feast of Corpus Christi",
            "title": "Gospel",
            "type": "prayer",
            "latin_incipit": "Caro enim mea",
            "latin_text": "Caro enim mea vere est cibus.",
            "text": "For my flesh is meat indeed: and my blood is drink indeed.",
            "rubrics": ["Read at the Gospel side of the altar."],
        }
        self.assertEqual(
            _format_node_label("roman-missal", sample_gospel),
            "Feast of Corpus Christi: Gospel",
        )
        self.assertEqual(
            _format_node_snippet("roman-missal", sample_gospel),
            "For my flesh is meat indeed: and my blood is drink indeed.",
        )
        helper_search = _build_node_search_text(sample_gospel)
        for token in (
            "Gospel",
            "Caro enim mea",
            "Caro enim mea vere est cibus.",
            "For my flesh is meat indeed: and my blood is drink indeed.",
            "Read at the Gospel side of the altar.",
        ):
            self.assertIn(token, helper_search)

        out = root / "compiled"
        pagefind_out = root / "pagefind_html"
        stats = build_index(
            repo_root=root,
            output_dir=out,
            write_search_records=True,
            pagefind_dir=pagefind_out,
        )
        self.assertEqual(stats["work_count"], 5)

        # Verify 3 individual Mass chunks across 2 division files and prev/next linkage
        canon_chunk = json.loads(
            (out / "chunks" / "roman-missal" / "ordo.canon.json").read_text(encoding="utf-8")
        )
        easter_chunk = json.loads(
            (out / "chunks" / "roman-missal" / "tempora.easter-sunday.json").read_text(
                encoding="utf-8"
            )
        )
        corpus_chunk = json.loads(
            (out / "chunks" / "roman-missal" / "tempora.corpus-christi.json").read_text(
                encoding="utf-8"
            )
        )

        self.assertEqual(canon_chunk["division"], 0)
        self.assertEqual(canon_chunk["division_title"], "Ordinary of the Mass")
        self.assertEqual(canon_chunk["mass_id"], "ordo.canon")
        self.assertEqual(canon_chunk["mass_title"], "Canon of the Mass")
        self.assertEqual(canon_chunk["latin_incipit"], "Te igitur")
        self.assertIsNone(canon_chunk["prev_chunk_id"])
        self.assertEqual(canon_chunk["next_chunk_id"], "tempora.easter-sunday")
        self.assertNotIn("season", canon_chunk)

        self.assertEqual(easter_chunk["division"], 1)
        self.assertEqual(easter_chunk["division_title"], "Proper of the Season")
        self.assertEqual(easter_chunk["mass_id"], "tempora.easter-sunday")
        self.assertEqual(easter_chunk["mass_title"], "Easter Sunday")
        self.assertEqual(easter_chunk["latin_incipit"], "Resurrexi")
        self.assertEqual(easter_chunk["liturgical_rank"], "Double of the First Class")
        self.assertEqual(easter_chunk["liturgical_color"], "White")
        self.assertEqual(easter_chunk["roman_station"], "St. Mary Major")
        self.assertEqual(easter_chunk["feast_date"], "Movable (Easter)")
        self.assertEqual(easter_chunk["season"], "Eastertide")
        self.assertEqual(easter_chunk["prev_chunk_id"], "ordo.canon")
        self.assertEqual(easter_chunk["next_chunk_id"], "tempora.corpus-christi")
        self.assertIs(easter_chunk["nodes"][1]["poetry"], True)
        self.assertIs(easter_chunk["nodes"][1]["stanza_start"], True)

        self.assertEqual(corpus_chunk["prev_chunk_id"], "tempora.easter-sunday")
        self.assertIsNone(corpus_chunk["next_chunk_id"])
        self.assertEqual(corpus_chunk["latin_incipit"], "Cibavit eos")
        self.assertEqual(corpus_chunk["nodes"][1]["label"], "Feast of Corpus Christi: Gospel")
        self.assertNotIn("roman_station", corpus_chunk)

        # Verify TOC sections metadata forwarding
        missal_toc = json.loads(
            (out / "toc" / "roman-missal.json").read_text(encoding="utf-8")
        )
        self.assertEqual(missal_toc["chunk_count"], 3)
        self.assertEqual(
            [s["chunk_id"] for s in missal_toc["sections"]],
            ["ordo.canon", "tempora.easter-sunday", "tempora.corpus-christi"],
        )
        easter_toc = missal_toc["sections"][1]
        self.assertEqual(easter_toc["division"], 1)
        self.assertEqual(easter_toc["division_title"], "Proper of the Season")
        self.assertEqual(easter_toc["mass_id"], "tempora.easter-sunday")
        self.assertEqual(easter_toc["mass_title"], "Easter Sunday")
        self.assertEqual(easter_toc["latin_incipit"], "Resurrexi")
        self.assertEqual(easter_toc["liturgical_rank"], "Double of the First Class")
        self.assertEqual(easter_toc["liturgical_color"], "White")
        self.assertEqual(easter_toc["roman_station"], "St. Mary Major")
        self.assertEqual(easter_toc["feast_date"], "Movable (Easter)")
        self.assertEqual(easter_toc["season"], "Eastertide")
        self.assertEqual(missal_toc["sections"][0]["division"], 0)

        # Verify O(1) routing
        missal_routes = json.loads(
            (out / "routes" / "roman-missal.json").read_text(encoding="utf-8")
        )
        self.assertEqual(
            missal_routes["nodes"]["roman-missal:tempora.corpus-christi.gospel"],
            "tempora.corpus-christi",
        )

        # Verify backlinks on John 6:54 carry clean liturgical label and English snippet
        j6_links = json.loads(
            (out / "links" / "douay-rheims" / "John.6.json").read_text(encoding="utf-8")
        )
        j54_backlinks = j6_links["backlinks"]["douay-rheims:John.6.54"]
        missal_bl = [
            b
            for b in j54_backlinks
            if b["source"] == "roman-missal:tempora.corpus-christi.gospel"
        ][0]
        self.assertEqual(missal_bl["source_label"], "Feast of Corpus Christi: Gospel")
        self.assertEqual(
            missal_bl["snippet"],
            "For my flesh is meat indeed: and my blood is drink indeed.",
        )

        # Verify search_records.json and Pagefind HTML index both Latin and English fields
        search_payload = json.loads((out / "search_records.json").read_text(encoding="utf-8"))
        missal_records = {
            r["id"]: r for r in search_payload["records"] if r["work"] == "roman-missal"
        }
        self.assertEqual(len(missal_records), 5)
        easter_rec = missal_records["roman-missal:tempora.easter-sunday.introit"]
        self.assertIn("Resurrexi", easter_rec["text"])
        self.assertIn("Resurrexi, et adhuc tecum sum", easter_rec["text"])
        self.assertIn("I arose, and am still with Thee", easter_rec["text"])
        self.assertIn("Station at St. Mary Major.", easter_rec["text"])

        corpus_html = (
            pagefind_out / "roman-missal" / "tempora.corpus-christi.html"
        ).read_text(encoding="utf-8")
        self.assertIn('data-pagefind-filter="work:roman-missal"', corpus_html)
        self.assertIn('data-pagefind-meta="chunk:tempora.corpus-christi"', corpus_html)
        self.assertIn("Feast of Corpus Christi: Gospel", corpus_html)
        self.assertIn("Caro enim mea vere est cibus", corpus_html)
        self.assertIn("For my flesh is meat indeed", corpus_html)
        self.assertIn("Cibavit eos", corpus_html)

    def test_liturgical_mass_id_validation_rejects_missing_or_unsafe_ids(self) -> None:
        root = self._make_temp_repo()
        works_dir = root / "corpus" / "works"
        catalog_path = root / "corpus" / "catalog.json"
        catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
        catalog["works"].append(
            {
                "work": "roman-missal",
                "work_title": "The Roman Missal (Pre-1931 Latin-English)",
                "text_status": "public_domain",
                "manifest": "works/roman-missal/manifest.json",
            }
        )
        _write_json(catalog_path, catalog)
        _write_json(
            works_dir / "roman-missal" / "manifest.json",
            {
                "schema_version": "1.0.0",
                "work": "roman-missal",
                "work_title": "The Roman Missal (Pre-1931 Latin-English)",
                "text_status": "public_domain",
                "files": ["01_Bad.json"],
            },
        )

        # Case 1: Unsafe chunk_id in mass_id
        _write_json(
            works_dir / "roman-missal" / "01_Bad.json",
            {
                "schema_version": "1.0.0",
                "work": "roman-missal",
                "work_title": "The Roman Missal (Pre-1931 Latin-English)",
                "text_status": "public_domain",
                "nodes": [
                    {
                        "id": "roman-missal:bad.1",
                        "mass_id": "../escape",
                        "text": "Bad mass ID.",
                    }
                ],
            },
        )
        with self.assertRaises(BuildIndexError):
            build_index(repo_root=root, output_dir=root / "out_bad1")

        # Case 2: Mixed nodes where one node lacks mass_id
        _write_json(
            works_dir / "roman-missal" / "01_Bad.json",
            {
                "schema_version": "1.0.0",
                "work": "roman-missal",
                "work_title": "The Roman Missal (Pre-1931 Latin-English)",
                "text_status": "public_domain",
                "nodes": [
                    {
                        "id": "roman-missal:good.1",
                        "mass_id": "ordo.canon",
                        "text": "First node.",
                    },
                    {
                        "id": "roman-missal:missing.2",
                        "text": "Missing mass_id.",
                    },
                ],
            },
        )
        with self.assertRaises(BuildIndexError) as ctx:
            build_index(repo_root=root, output_dir=root / "out_bad2")
        self.assertIn("mass_id", str(ctx.exception))


class TestBuildIndexWave1Integration(unittest.TestCase):
    """Full Wave 1 corpus compilation & verification test suite."""

    _tmp_dir: tempfile.TemporaryDirectory[str]
    _out_dir: Path
    _stats: Dict[str, Any]

    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp_dir = tempfile.TemporaryDirectory(prefix="cc_wave1_index_")
        cls._out_dir = Path(cls._tmp_dir.name)
        cls._stats = build_index(
            repo_root=REPO_ROOT,
            output_dir=cls._out_dir,
            write_search_records=True,
        )

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmp_dir.cleanup()

    def test_wave1_build_statistics_and_zero_broken_links(self) -> None:
        self.assertEqual(self._stats["work_count"], 5)
        self.assertEqual(self._stats["chunk_count"], 2030)
        self.assertEqual(self._stats["node_count"], 45987)
        self.assertEqual(self._stats["link_set_count"], 6)
        self.assertGreater(self._stats["outgoing_edge_count"], 395000)
        self.assertEqual(
            self._stats["outgoing_edge_count"],
            self._stats["reverse_backlink_count"],
        )

        catalog = json.loads((self._out_dir / "catalog.json").read_text(encoding="utf-8"))
        work_map = {w["work"]: w for w in catalog["works"]}
        self.assertEqual(work_map["douay-rheims"]["chunk_count"], 1336)
        self.assertEqual(work_map["baltimore-catechism"]["chunk_count"], 39)
        self.assertEqual(work_map["catechism-of-trent"]["chunk_count"], 42)
        self.assertEqual(work_map["catechism-ccc"]["chunk_count"], 368)
        self.assertEqual(work_map["roman-missal"]["chunk_count"], 245)

    def test_wave1_study_chain_routing_and_prev_next_links(self) -> None:
        # Resolve full study chain:
        # #douay-rheims:John.6.54|catechism-of-trent:2.4.25|baltimore-catechism:L23.Q905|catechism-ccc:1384
        dr_john = json.loads(
            (self._out_dir / "routes" / "douay-rheims" / "John.json").read_text(encoding="utf-8")
        )
        trent_routes = json.loads(
            (self._out_dir / "routes" / "catechism-of-trent.json").read_text(encoding="utf-8")
        )
        bc_routes = json.loads(
            (self._out_dir / "routes" / "baltimore-catechism.json").read_text(encoding="utf-8")
        )
        ccc_routes = json.loads(
            (self._out_dir / "routes" / "catechism-ccc.json").read_text(encoding="utf-8")
        )

        self.assertEqual(dr_john["nodes"]["douay-rheims:John.6.54"], "John.6")
        self.assertEqual(trent_routes["nodes"]["catechism-of-trent:2.4.25"], "2.4")
        self.assertEqual(bc_routes["nodes"]["baltimore-catechism:L23.Q905"], "L23")
        ccc_1384_chunk = ccc_routes["nodes"]["catechism-ccc:1384"]
        self.assertTrue(
            (self._out_dir / "chunks" / "catechism-ccc" / f"{ccc_1384_chunk}.json").exists()
        )

        # Verify Sirach prologue and Psalms routing
        dr_sir = json.loads(
            (self._out_dir / "routes" / "douay-rheims" / "Sir.json").read_text(encoding="utf-8")
        )
        self.assertEqual(dr_sir["nodes"]["douay-rheims:Sir.P.1"], "Sir.P")

        # Verify contiguous prev_chunk_id / next_chunk_id chain on baltimore-catechism
        bc_toc = json.loads(
            (self._out_dir / "toc" / "baltimore-catechism.json").read_text(encoding="utf-8")
        )
        ordered_ids = [s["chunk_id"] for s in bc_toc["sections"]]
        self.assertEqual(ordered_ids[0], "P")
        self.assertEqual(ordered_ids[1], "L0")
        self.assertEqual(ordered_ids[-1], "L37")
        for idx, cid in enumerate(ordered_ids):
            chunk = json.loads(
                (self._out_dir / "chunks" / "baltimore-catechism" / f"{cid}.json").read_text(
                    encoding="utf-8"
                )
            )
            expected_prev = ordered_ids[idx - 1] if idx > 0 else None
            expected_next = ordered_ids[idx + 1] if idx + 1 < len(ordered_ids) else None
            self.assertEqual(chunk["prev_chunk_id"], expected_prev)
            self.assertEqual(chunk["next_chunk_id"], expected_next)

    def test_wave1_john6_54_backlinks_and_dual_versification(self) -> None:
        j6_links = json.loads(
            (self._out_dir / "links" / "douay-rheims" / "John.6.json").read_text(encoding="utf-8")
        )
        j54_back = j6_links["backlinks"]["douay-rheims:John.6.54"]
        sources = {b["source"]: b for b in j54_back}
        self.assertIn("catechism-of-trent:2.4.97", sources)
        self.assertIn("catechism-ccc:1384", sources)
        self.assertIn("douay-rheims:Matt.5.18", sources)

        # Dual versification labels
        j6_chunk = json.loads(
            (self._out_dir / "chunks" / "douay-rheims" / "John.6.json").read_text(encoding="utf-8")
        )
        j54_node = [n for n in j6_chunk["nodes"] if n["id"] == "douay-rheims:John.6.54"][0]
        self.assertEqual(j54_node["dual_label"], "John 6:54 (Modern Jn 6:53)")

        ps22_chunk = json.loads(
            (self._out_dir / "chunks" / "douay-rheims" / "Ps.22.json").read_text(encoding="utf-8")
        )
        self.assertEqual(ps22_chunk["dual_label"], "Psalm 22 (Modern Ps 23)")
        self.assertEqual(ps22_chunk["nodes"][0]["dual_label"], "Psalm 22:1 (Modern Ps 23:1)")

        sam16_chunk = json.loads(
            (self._out_dir / "chunks" / "douay-rheims" / "1Sam.16.json").read_text(encoding="utf-8")
        )
        self.assertEqual(sam16_chunk["dual_label"], "1 Kings 16 (Modern 1 Samuel 16)")
        self.assertEqual(
            sam16_chunk["nodes"][0]["dual_label"], "1 Kings 16:1 (Modern 1 Sm 16:1)"
        )

    def test_wave1_strict_zero_prose_copyright_guardrail_across_all_ccc_outputs(self) -> None:
        ccc_chunks_dir = self._out_dir / "chunks" / "catechism-ccc"
        ccc_chunk_files = sorted(ccc_chunks_dir.glob("*.json"))
        self.assertEqual(len(ccc_chunk_files), 368)

        for chunk_path in ccc_chunk_files:
            payload = json.loads(chunk_path.read_text(encoding="utf-8"))
            self.assertEqual(payload["text_status"], "external_copyrighted")
            for forbidden in FORBIDDEN_EXTERNAL_PROSE_FIELDS:
                self.assertNotIn(forbidden, payload, f"Top-level leak in {chunk_path.name}")
            for node in payload["nodes"]:
                self.assertTrue(node["external_url"].startswith("https://"))
                for forbidden in FORBIDDEN_EXTERNAL_PROSE_FIELDS:
                    self.assertNotIn(forbidden, node, f"Node leak in {node['id']}")

        # Scan ALL compiled link files to verify zero prose on any external_copyrighted edge
        for link_path in (self._out_dir / "links").rglob("*.json"):
            l_payload = json.loads(link_path.read_text(encoding="utf-8"))
            for edge_list in l_payload.get("backlinks", {}).values():
                for edge in edge_list:
                    if edge.get("source_text_status") == "external_copyrighted":
                        self.assertTrue(edge["external_url"].startswith("https://"))
                        for forbidden in FORBIDDEN_EXTERNAL_PROSE_FIELDS:
                            self.assertNotIn(forbidden, edge)
            for edge_list in l_payload.get("outgoing", {}).values():
                for edge in edge_list:
                    if edge.get("target_text_status") == "external_copyrighted":
                        self.assertTrue(edge["external_url"].startswith("https://"))
                        for forbidden in FORBIDDEN_EXTERNAL_PROSE_FIELDS:
                            self.assertNotIn(forbidden, edge)

        # Verify search_records.json contains zero catechism-ccc records
        # (35,813 Douay-Rheims verses + 1,423 Baltimore + 2,143 Trent + 2,307 Roman Missal = 41,686)
        search_payload = json.loads(
            (self._out_dir / "search_records.json").read_text(encoding="utf-8")
        )
        self.assertEqual(search_payload["record_count"], 41786)
        self.assertTrue(
            all(r["work"] != "catechism-ccc" for r in search_payload["records"])
        )
        missal_records = [r for r in search_payload["records"] if r["work"] == "roman-missal"]
        self.assertEqual(len(missal_records), 2407)

        # Verify every compiled chunk has valid links_path and UTF-8 without BOM / LF endings
        toc_master = json.loads((self._out_dir / "toc.json").read_text(encoding="utf-8"))
        self.assertEqual(len(toc_master["works"]), 5)
        missal_canon = json.loads((self._out_dir / "chunks" / "roman-missal" / "ordo.canon.json").read_text(encoding="utf-8"))
        self.assertTrue(any(nd.get("latin_text") for nd in missal_canon["nodes"]))
        missal_easter = json.loads((self._out_dir / "chunks" / "roman-missal" / "easter_sunday.json").read_text(encoding="utf-8"))
        self.assertTrue(any(nd.get("poetry") for nd in missal_easter["nodes"]))
        routes_master = json.loads((self._out_dir / "routes.json").read_text(encoding="utf-8"))
        self.assertEqual(routes_master["works"]["douay-rheims"]["strategy"], "book_shard")
        self.assertEqual(routes_master["works"]["catechism-ccc"]["strategy"], "work_map")

        for chunk_path in (self._out_dir / "chunks").rglob("*.json"):
            raw = chunk_path.read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"))
            self.assertNotIn(b"\r\n", raw)
            c_obj = json.loads(raw.decode("utf-8"))
            self.assertTrue((self._out_dir / c_obj["links_path"]).exists())

    def test_wave1_douay_rheims_chunks_preserve_flow_metadata(self) -> None:
        dr_chunks = self._out_dir / "chunks" / "douay-rheims"

        ps22 = json.loads((dr_chunks / "Ps.22.json").read_text(encoding="utf-8"))
        self.assertTrue(all(n.get("poetry") is True for n in ps22["nodes"]))
        self.assertIs(ps22["nodes"][0].get("stanza_start"), True)
        self.assertNotIn("stanza_start", ps22["nodes"][1])
        self.assertNotIn("paragraph_start", ps22["nodes"][0])

        ps118 = json.loads((dr_chunks / "Ps.118.json").read_text(encoding="utf-8"))
        self.assertEqual(
            [n["verse_number"] for n in ps118["nodes"] if n.get("stanza_start") is True],
            [1 + 8 * i for i in range(22)],
        )

        job42 = json.loads((dr_chunks / "Job.42.json").read_text(encoding="utf-8"))
        for idx in range(6):
            self.assertIs(job42["nodes"][idx].get("poetry"), True)
            self.assertNotIn("paragraph_start", job42["nodes"][idx])
        self.assertIs(job42["nodes"][0].get("stanza_start"), True)
        self.assertIs(job42["nodes"][6].get("paragraph_start"), True)
        for idx in range(6, len(job42["nodes"])):
            self.assertNotIn("poetry", job42["nodes"][idx])

        sir_p = json.loads((dr_chunks / "Sir.P.json").read_text(encoding="utf-8"))
        self.assertIs(sir_p["nodes"][0].get("paragraph_start"), True)
        self.assertNotIn("poetry", sir_p["nodes"][0])

        for cid in ("Gen.1", "John.6", "Tob.1", "1Macc.1"):
            chunk = json.loads((dr_chunks / f"{cid}.json").read_text(encoding="utf-8"))
            self.assertIs(chunk["nodes"][0].get("paragraph_start"), True)
            self.assertGreaterEqual(
                sum(1 for n in chunk["nodes"] if n.get("paragraph_start") is True),
                3,
                f"Expected multiple paragraphs in compiled chunk {cid}",
            )


if __name__ == "__main__":
    unittest.main()
