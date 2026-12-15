#!/usr/bin/env python3
"""Unit tests for pipeline/verify_corpus.py."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_corpus import verify_corpus


class VerifyCorpusTests(unittest.TestCase):
    def _create_temp_repo(self) -> Path:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        (root / "corpus" / "works").mkdir(parents=True)
        (root / "documents").mkdir(parents=True)
        (root / "corpus" / "catalog.json").write_text(
            json.dumps(
                {
                    "schema_version": "1.0.0",
                    "project": "Canon Contextus",
                    "website": "https://canoncontextus.org",
                    "license": "The Unlicense (Public Domain)",
                    "works": [],
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        (root / "documents" / "references.md").write_text(
            "# Canonical References Ledger\n\nVerified primary sources.\n",
            encoding="utf-8",
        )
        return root

    def test_bootstrap_repo_passes_verification(self) -> None:
        repo_root = Path(__file__).resolve().parent.parent
        errors = verify_corpus(repo_root)
        self.assertEqual(errors, [])

    def test_rejects_cryptic_short_work_slugs(self) -> None:
        root = self._create_temp_repo()
        catalog_path = root / "corpus" / "catalog.json"
        catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
        catalog["works"].append(
            {
                "work": "dra",
                "work_title": "Douay-Rheims Catholic Bible (1899)",
                "text_status": "public_domain",
            }
        )
        catalog_path.write_text(json.dumps(catalog, indent=2), encoding="utf-8")
        (root / "documents" / "references.md").write_text("# Ledger\n`dra`\n", encoding="utf-8")

        errors = verify_corpus(root)
        self.assertTrue(any("Invalid work slug 'dra'" in err for err in errors))

    def test_rejects_prose_inside_external_copyrighted_work(self) -> None:
        root = self._create_temp_repo()
        work_dir = root / "corpus" / "works" / "catechism-ccc"
        work_dir.mkdir(parents=True)

        catalog_path = root / "corpus" / "catalog.json"
        catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
        catalog["works"].append(
            {
                "work": "catechism-ccc",
                "work_title": "Catechism of the Catholic Church (1992 Citation Index)",
                "text_status": "external_copyrighted",
            }
        )
        catalog_path.write_text(json.dumps(catalog, indent=2), encoding="utf-8")

        (work_dir / "manifest.json").write_text(
            json.dumps(
                {
                    "work": "catechism-ccc",
                    "work_title": "Catechism of the Catholic Church (1992 Citation Index)",
                    "text_status": "external_copyrighted",
                    "files": ["part-2.json"],
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        (work_dir / "part-2.json").write_text(
            json.dumps(
                {
                    "work": "catechism-ccc",
                    "work_title": "Catechism of the Catholic Church (1992 Citation Index)",
                    "text_status": "external_copyrighted",
                    "nodes": [
                        {
                            "id": "catechism-ccc:1384",
                            "external_url": "https://www.vatican.va/archive/ENG0015/__P42.HTM",
                            "text": "Forbidden copyrighted text",
                            "notes": ["Forbidden note"],
                            "citations": [{"target": "catechism-ccc:9999"}],
                        },
                        {
                            "id": "catechism-ccc:1384",
                            "external_url": "https://www.vatican.va/archive/ENG0015/__P42.HTM",
                            "quote": "",
                        },
                    ],
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        (root / "documents" / "references.md").write_text(
            "# Ledger\n- `catechism-ccc`: [Vatican](https://www.vatican.va/archive/ENG0015/_INDEX.HTM)\n",
            encoding="utf-8",
        )

        errors = verify_corpus(root)
        self.assertTrue(any("Copyright guardrail violation" in err and "'text'" in err for err in errors))
        self.assertTrue(any("Copyright guardrail violation" in err and "'notes'" in err for err in errors))
        self.assertTrue(any("Copyright guardrail violation" in err and "'quote'" in err for err in errors))
        self.assertTrue(any("duplicate canonical node ID" in err for err in errors))
        self.assertTrue(any("catechism-ccc:9999" in err and "does not exist" in err for err in errors))

    def test_valid_public_domain_and_external_works_pass(self) -> None:
        root = self._create_temp_repo()
        pd_dir = root / "corpus" / "works" / "douay-rheims"
        pd_dir.mkdir(parents=True)
        ext_dir = root / "corpus" / "works" / "catechism-ccc"
        ext_dir.mkdir(parents=True)

        catalog_path = root / "corpus" / "catalog.json"
        catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
        catalog["works"] = [
            {
                "work": "douay-rheims",
                "work_title": "Douay-Rheims Catholic Bible (1899)",
                "text_status": "public_domain",
            },
            {
                "work": "catechism-ccc",
                "work_title": "Catechism of the Catholic Church (1992 Citation Index)",
                "text_status": "external_copyrighted",
            },
        ]
        catalog_path.write_text(json.dumps(catalog, indent=2), encoding="utf-8")

        (pd_dir / "manifest.json").write_text(
            json.dumps(
                {
                    "work": "douay-rheims",
                    "work_title": "Douay-Rheims Catholic Bible (1899)",
                    "text_status": "public_domain",
                    "files": ["NT-04_John.json"],
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        (pd_dir / "NT-04_John.json").write_text(
            json.dumps(
                {
                    "work": "douay-rheims",
                    "work_title": "Douay-Rheims Catholic Bible (1899)",
                    "book": "John",
                    "chapters": {"6": {"54": {"text": "Then Jesus said to them..."}}},
                },
                indent=2,
            ),
            encoding="utf-8",
        )

        (ext_dir / "manifest.json").write_text(
            json.dumps(
                {
                    "work": "catechism-ccc",
                    "work_title": "Catechism of the Catholic Church (1992 Citation Index)",
                    "text_status": "external_copyrighted",
                    "files": ["part-2.json"],
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        (ext_dir / "part-2.json").write_text(
            json.dumps(
                {
                    "work": "catechism-ccc",
                    "work_title": "Catechism of the Catholic Church (1992 Citation Index)",
                    "text_status": "external_copyrighted",
                    "nodes": [
                        {
                            "id": "catechism-ccc:1384",
                            "label": "CCC 1384",
                            "external_url": "https://www.vatican.va/archive/ENG0015/__P42.HTM",
                            "citations": [],
                        }
                    ],
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        (root / "documents" / "references.md").write_text(
            "# Ledger\n"
            "- `douay-rheims`: [eBible](https://ebible.org/find/details.php?id=engDRA)\n"
            "- `catechism-ccc`: [Vatican](https://www.vatican.va/archive/ENG0015/_INDEX.HTM)\n",
            encoding="utf-8",
        )

        errors = verify_corpus(root)
        self.assertEqual(errors, [])

    def test_rejects_insecure_http_and_unencoded_parens_in_references(self) -> None:
        root = self._create_temp_repo()
        (root / "documents" / "references.md").write_text(
            "# Ledger\n"
            "- Insecure: [Link](http://example.com/text)\n"
            "- Unencoded: [Wiki](https://en.wikipedia.org/wiki/Bible_(Catholic))\n",
            encoding="utf-8",
        )
        errors = verify_corpus(root)
        self.assertEqual(len(errors), 2)

    def _copy_real_versification(self, root: Path) -> Path:
        real_vers = Path(__file__).resolve().parent.parent / "corpus" / "versification"
        target_vers = root / "corpus" / "versification"
        target_vers.mkdir(parents=True, exist_ok=True)
        for name in ("books.json", "vulgate_modern_map.json"):
            (target_vers / name).write_text(
                (real_vers / name).read_text(encoding="utf-8"),
                encoding="utf-8",
            )
        return target_vers

    def test_require_versification_rejects_missing_versification_dir(self) -> None:
        root = self._create_temp_repo()
        errors = verify_corpus(root, require_versification=True)
        self.assertTrue(any("Missing versification directory" in err for err in errors))

    def test_rejects_incomplete_books_catalog_and_duplicate_codes(self) -> None:
        root = self._create_temp_repo()
        vers_dir = self._copy_real_versification(root)
        books_path = vers_dir / "books.json"
        data = json.loads(books_path.read_text(encoding="utf-8"))
        data["books"].pop()
        books_path.write_text(json.dumps(data, indent=2), encoding="utf-8")

        errors = verify_corpus(root)
        self.assertTrue(any("expected exactly 73 books" in err for err in errors))

        # Duplicate OSIS and USFM
        data = json.loads((Path(__file__).resolve().parent.parent / "corpus" / "versification" / "books.json").read_text(encoding="utf-8"))
        data["books"][1]["osis"] = "Gen"
        data["books"][1]["usfm"] = "GEN"
        books_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        errors = verify_corpus(root)
        self.assertTrue(any("duplicate OSIS ID 'Gen'" in err for err in errors))
        self.assertTrue(any("duplicate USFM ID 'GEN'" in err for err in errors))

    def test_rejects_malformed_or_overlapping_versification_map(self) -> None:
        root = self._create_temp_repo()
        vers_dir = self._copy_real_versification(root)
        map_path = vers_dir / "vulgate_modern_map.json"
        data = json.loads(map_path.read_text(encoding="utf-8"))
        # Introduce overlapping segment in John
        for rule in data["book_rules"]:
            if rule["osis"] == "John":
                rule["segments"].append(
                    {"v_chapter": 6, "v_start": 53, "v_end": 54, "m_chapter": 6, "m_start": 52, "m_end": 53}
                )
        data["psalms"]["entries"].pop()
        map_path.write_text(json.dumps(data, indent=2), encoding="utf-8")

        errors = verify_corpus(root)
        self.assertTrue(any("expected 150 Psalm entries" in err for err in errors))
        self.assertTrue(any("overlapping Vulgate coordinate" in err for err in errors))

    def test_valid_and_malformed_standalone_links(self) -> None:
        root = self._create_temp_repo()
        links_dir = root / "corpus" / "links"
        links_dir.mkdir(parents=True)

        valid_link = {
            "schema_version": "1.0.0",
            "title": "Sample Eucharist Citations",
            "links": [
                {
                    "source": "catechism-ccc:1384",
                    "target": "douay-rheims:John.6.54",
                    "relationship": "cites",
                    "external_url": "https://www.vatican.va/archive/ENG0015/__P42.HTM",
                    "note": "Modern John 6:53 resolves to Douay-Rheims John 6:54",
                }
            ],
        }
        (links_dir / "sample.json").write_text(json.dumps(valid_link, indent=2), encoding="utf-8")
        self.assertEqual(verify_corpus(root), [])

        bad_link = {
            "schema_version": "1.0.0",
            "title": "Malformed Link Set",
            "links": [
                {
                    "source": "ccc:1384",
                    "target": "douay-rheims:John.6.54",
                    "text": "Forbidden prose",
                    "external_url": "http://insecure.example.com",
                    "note": "<b>No HTML allowed</b>",
                }
            ],
        }
        (links_dir / "bad.json").write_text(json.dumps(bad_link, indent=2), encoding="utf-8")
        errors = verify_corpus(root)
        self.assertTrue(any("invalid canonical node ID 'ccc:1384'" in err for err in errors))
        self.assertTrue(any("must not contain prose field 'text'" in err for err in errors))
        self.assertTrue(any("must start with https://" in err for err in errors))
        self.assertTrue(any("must not contain raw HTML tags" in err for err in errors))

    def test_rejects_cpdv_prose_markers(self) -> None:
        root = self._create_temp_repo()
        vers_dir = self._copy_real_versification(root)
        books_path = vers_dir / "books.json"
        data = json.loads(books_path.read_text(encoding="utf-8"))
        data["title"] = "Catholic Public Domain Version import"
        books_path.write_text(json.dumps(data, indent=2), encoding="utf-8")

        errors = verify_corpus(root)
        self.assertTrue(any("Prohibited source marker" in err for err in errors))

    def test_rejects_broken_link_targets_and_raw_markup_in_public_domain_work(self) -> None:
        root = self._create_temp_repo()
        pd_dir = root / "corpus" / "works" / "douay-rheims"
        pd_dir.mkdir(parents=True)
        links_dir = root / "corpus" / "links"
        links_dir.mkdir(parents=True)

        catalog_path = root / "corpus" / "catalog.json"
        catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
        catalog["works"] = [
            {
                "work": "douay-rheims",
                "work_title": "Douay-Rheims Catholic Bible (1899)",
                "text_status": "public_domain",
            }
        ]
        catalog_path.write_text(json.dumps(catalog, indent=2), encoding="utf-8")
        (pd_dir / "manifest.json").write_text(
            json.dumps(
                {
                    "work": "douay-rheims",
                    "work_title": "Douay-Rheims Catholic Bible (1899)",
                    "text_status": "public_domain",
                    "files": ["NT-04_John.json"],
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        (pd_dir / "NT-04_John.json").write_text(
            json.dumps(
                {
                    "work": "douay-rheims",
                    "work_title": "Douay-Rheims Catholic Bible (1899)",
                    "osis": "John",
                    "chapters": {
                        "6": {
                            "54": {
                                "text": "<p>Raw HTML</p> \\v 54 marker",
                                "footnotes": [],
                                "citations": [
                                    {"target": "douay-rheims:John.6.999"}
                                ],
                            }
                        }
                    },
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        (links_dir / "broken.json").write_text(
            json.dumps(
                {
                    "schema_version": "1.0.0",
                    "title": "Broken Edge Test",
                    "provenance_url": "http://insecure.example.com",
                    "links": [
                        {
                            "source": "douay-rheims:John.6.54",
                            "target": "douay-rheims:John.99.99",
                        }
                    ],
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        (root / "documents" / "references.md").write_text(
            "# Ledger\n- `douay-rheims`: [eBible](https://ebible.org/find/details.php?id=engDRA)\n",
            encoding="utf-8",
        )

        errors = verify_corpus(root)
        self.assertTrue(any("must not contain HTML tags" in err for err in errors))
        self.assertTrue(any("must not contain raw USFM markers" in err for err in errors))
        self.assertTrue(any("'footnotes' must be omitted if empty" in err for err in errors))
        self.assertTrue(any("douay-rheims:John.6.999" in err and "does not exist" in err for err in errors))
        self.assertTrue(any("'provenance_url' must start with https://" in err for err in errors))
        self.assertTrue(any("douay-rheims:John.99.99" in err and "does not exist" in err for err in errors))

    def test_valid_and_invalid_public_domain_node_works(self) -> None:
        root = self._create_temp_repo()
        dr_dir = root / "corpus" / "works" / "douay-rheims"
        bc_dir = root / "corpus" / "works" / "baltimore-catechism"
        dr_dir.mkdir(parents=True)
        bc_dir.mkdir(parents=True)

        catalog_path = root / "corpus" / "catalog.json"
        catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
        catalog["works"] = [
            {
                "work": "douay-rheims",
                "work_title": "Douay-Rheims Catholic Bible (1899)",
                "text_status": "public_domain",
            },
            {
                "work": "baltimore-catechism",
                "work_title": "Baltimore Catechism No. 3 (1885)",
                "text_status": "public_domain",
            },
        ]
        catalog_path.write_text(json.dumps(catalog, indent=2), encoding="utf-8")

        (dr_dir / "manifest.json").write_text(
            json.dumps(
                {
                    "work": "douay-rheims",
                    "work_title": "Douay-Rheims Catholic Bible (1899)",
                    "text_status": "public_domain",
                    "files": ["NT-04_John.json"],
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        (dr_dir / "NT-04_John.json").write_text(
            json.dumps(
                {
                    "work": "douay-rheims",
                    "work_title": "Douay-Rheims Catholic Bible (1899)",
                    "osis": "John",
                    "chapters": {"2": {"1": {"text": "And the third day, there was a marriage in Cana."}}},
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        (bc_dir / "manifest.json").write_text(
            json.dumps(
                {
                    "work": "baltimore-catechism",
                    "work_title": "Baltimore Catechism No. 3 (1885)",
                    "text_status": "public_domain",
                    "files": ["22_Holy-Eucharist.json"],
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        (bc_dir / "22_Holy-Eucharist.json").write_text(
            json.dumps(
                {
                    "work": "baltimore-catechism",
                    "work_title": "Baltimore Catechism No. 3 (1885)",
                    "text_status": "public_domain",
                    "nodes": [
                        {
                            "id": "baltimore-catechism:L22.Q876",
                            "question": "What happened when our Lord said, \"This is my body\"?",
                            "text": "The substance of the bread was changed into the substance of His body.",
                            "notes": ["Once at Cana (John 2) Our Lord changed water into wine."],
                            "citations": [
                                {"target": "douay-rheims:John.2", "targets": ["douay-rheims:John.2"]}
                            ],
                        }
                    ],
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        (root / "documents" / "references.md").write_text(
            "# Ledger\n"
            "- `douay-rheims`: [eBible](https://ebible.org/find/details.php?id=engDRA)\n"
            "- `baltimore-catechism`: [PG 14553](https://www.gutenberg.org/ebooks/14553)\n",
            encoding="utf-8",
        )
        self.assertEqual(verify_corpus(root), [])

        # Inject duplicate node ID, HTML in question, empty notes, and broken citation target
        bad_lesson = {
            "work": "baltimore-catechism",
            "work_title": "Baltimore Catechism No. 3 (1885)",
            "text_status": "public_domain",
            "nodes": [
                {
                    "id": "baltimore-catechism:L22.Q876",
                    "question": "<b>Bad</b> question?",
                    "text": "Valid answer.",
                    "notes": [],
                    "citations": [{"target": "douay-rheims:John.99.99"}],
                },
                {
                    "id": "baltimore-catechism:L22.Q876",
                    "question": "Duplicate?",
                    "text": "Duplicate text.",
                },
            ],
        }
        (bc_dir / "22_Holy-Eucharist.json").write_text(json.dumps(bad_lesson, indent=2), encoding="utf-8")
        errors = verify_corpus(root)
        self.assertTrue(any("'question' must not contain HTML tags" in err for err in errors))
        self.assertTrue(any("'notes' must be omitted if empty" in err for err in errors))
        self.assertTrue(any("duplicate canonical node ID" in err for err in errors))
        self.assertTrue(any("douay-rheims:John.99.99" in err and "does not exist" in err for err in errors))

    def test_validates_and_rejects_invalid_douay_rheims_flow_flags(self) -> None:
        root = self._create_temp_repo()
        dr_dir = root / "corpus" / "works" / "douay-rheims"
        dr_dir.mkdir(parents=True)

        catalog_path = root / "corpus" / "catalog.json"
        catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
        catalog["works"] = [
            {
                "work": "douay-rheims",
                "work_title": "Douay-Rheims Catholic Bible (1899)",
                "text_status": "public_domain",
            }
        ]
        catalog_path.write_text(json.dumps(catalog, indent=2), encoding="utf-8")
        (root / "documents" / "references.md").write_text(
            "# Ledger\n- `douay-rheims`: [eBible](https://ebible.org/find/details.php?id=engDRA)\n",
            encoding="utf-8",
        )
        (dr_dir / "manifest.json").write_text(
            json.dumps(
                {
                    "work": "douay-rheims",
                    "work_title": "Douay-Rheims Catholic Bible (1899)",
                    "text_status": "public_domain",
                    "files": ["OT-21_Psalms.json"],
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        (dr_dir / "OT-21_Psalms.json").write_text(
            json.dumps(
                {
                    "work": "douay-rheims",
                    "work_title": "Douay-Rheims Catholic Bible (1899)",
                    "osis": "Ps",
                    "chapters": {
                        "22": {
                            "1": {"text": "The Lord ruleth me.", "poetry": True, "stanza_start": True},
                            "2": {"text": "He hath set me in a place of pasture.", "poetry": True},
                        }
                    },
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        self.assertEqual(verify_corpus(root), [])

        # Inject un-omitted False, non-boolean int/str, mutually exclusive flags, and orphan stanza_start
        (dr_dir / "OT-21_Psalms.json").write_text(
            json.dumps(
                {
                    "work": "douay-rheims",
                    "work_title": "Douay-Rheims Catholic Bible (1899)",
                    "osis": "Ps",
                    "chapters": {
                        "22": {
                            "1": {"text": "Verse one.", "paragraph_start": False, "poetry": "yes"},
                            "2": {"text": "Verse two.", "stanza_start": 1},
                            "3": {"text": "Verse three.", "paragraph_start": True, "poetry": True},
                            "4": {"text": "Verse four.", "stanza_start": True},
                        }
                    },
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        errors = verify_corpus(root)
        self.assertTrue(any("'paragraph_start' must be strictly boolean true" in err for err in errors))
        self.assertTrue(any("'poetry' must be strictly boolean true" in err for err in errors))
        self.assertTrue(any("'stanza_start' must be strictly boolean true" in err for err in errors))
        self.assertTrue(any("cannot simultaneously set 'paragraph_start' and 'poetry'" in err for err in errors))
        self.assertTrue(any("'stanza_start' requires 'poetry': true" in err for err in errors))

    def test_validates_and_rejects_bilingual_liturgical_node_fields(self) -> None:
        root = self._create_temp_repo()
        missal_dir = root / "corpus" / "works" / "roman-missal"
        missal_dir.mkdir(parents=True)

        catalog_path = root / "corpus" / "catalog.json"
        catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
        catalog["works"] = [
            {
                "work": "roman-missal",
                "work_title": "The Roman Missal (Pre-1931 Latin-English)",
                "text_status": "public_domain",
            }
        ]
        catalog_path.write_text(json.dumps(catalog, indent=2), encoding="utf-8")
        (root / "documents" / "references.md").write_text(
            "# Ledger\n- `roman-missal`: [IA](https://archive.org/details/romanmissaladapt00unknuoft)\n",
            encoding="utf-8",
        )
        (missal_dir / "manifest.json").write_text(
            json.dumps(
                {
                    "work": "roman-missal",
                    "work_title": "The Roman Missal (Pre-1931 Latin-English)",
                    "text_status": "public_domain",
                    "files": ["02_Proper-of-the-Season.json"],
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        valid_payload = {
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
                    "latin_text": "Resurrexi, et adhuc tecum sum, alleluia.",
                    "text": "I arose, and am still with Thee, alleluia.",
                    "rubrics": ["Said kneeling or standing according to the Choir rubric."],
                },
                {
                    "id": "roman-missal:tempora.easter-sunday.sequence.1",
                    "mass_id": "tempora.easter-sunday",
                    "mass_title": "Easter Sunday",
                    "title": "Sequence",
                    "latin_text": "Victimae paschali laudes immolent Christiani.",
                    "text": "To the Paschal Victim Christians offer a sacrifice of praise.",
                    "poetry": True,
                    "stanza_start": True,
                },
                {
                    "id": "roman-missal:tempora.easter-sunday.sequence.2",
                    "mass_id": "tempora.easter-sunday",
                    "mass_title": "Easter Sunday",
                    "title": "Sequence",
                    "latin_text": "Agnus redemit oves.",
                    "text": "The Lamb hath redeemed the sheep.",
                    "poetry": True,
                },
            ],
        }
        (missal_dir / "02_Proper-of-the-Season.json").write_text(
            json.dumps(valid_payload, indent=2),
            encoding="utf-8",
        )
        self.assertEqual(verify_corpus(root), [])

        invalid_payload = {
            "work": "roman-missal",
            "work_title": "The Roman Missal (Pre-1931 Latin-English)",
            "text_status": "public_domain",
            "nodes": [
                {
                    "id": "roman-missal:tempora.easter-sunday.bad1",
                    "title": "Introit",
                    "latin_incipit": "   ",
                    "latin_text": "",
                    "text": "Valid English text.",
                    "rubrics": [],
                    "poetry": False,
                },
                {
                    "id": "roman-missal:tempora.easter-sunday.bad2",
                    "title": "Collect",
                    "latin_incipit": "\\v 1 Resurrexi",
                    "latin_text": "<p>Dominus vobiscum</p>",
                    "text": "Valid English text.",
                    "rubrics": ["<b>Stand</b>", "\\p Kneel", "   "],
                    "stanza_start": 1,
                },
                {
                    "id": "roman-missal:tempora.easter-sunday.bad3",
                    "title": "Sequence",
                    "latin_text": "Dies irae, dies illa.",
                    "text": "Day of wrath and doom impending.",
                    "poetry": "yes",
                },
                {
                    "id": "roman-missal:tempora.easter-sunday.bad4",
                    "title": "Sequence",
                    "latin_text": "Solvet saeclum in favilla.",
                    "text": "David's word with Sibyl's blending.",
                    "stanza_start": True,
                },
            ],
        }
        (missal_dir / "02_Proper-of-the-Season.json").write_text(
            json.dumps(invalid_payload, indent=2),
            encoding="utf-8",
        )
        errors = verify_corpus(root)
        self.assertTrue(any("missing non-empty 'latin_incipit'" in err for err in errors))
        self.assertTrue(any("missing non-empty 'latin_text'" in err for err in errors))
        self.assertTrue(any("'rubrics' must be omitted if empty" in err for err in errors))
        self.assertTrue(any("'latin_incipit' must not contain raw USFM markers" in err for err in errors))
        self.assertTrue(any("'latin_text' must not contain HTML tags" in err for err in errors))
        self.assertTrue(any("rubrics[0]: must not contain HTML tags" in err for err in errors))
        self.assertTrue(any("rubrics[1]: must not contain raw USFM markers" in err for err in errors))
        self.assertTrue(any("rubrics[2]: must be a non-empty string" in err for err in errors))
        self.assertTrue(any("'poetry' must be strictly boolean true" in err for err in errors))
        self.assertTrue(any("'stanza_start' must be strictly boolean true" in err for err in errors))
        self.assertTrue(any("'stanza_start' requires 'poetry': true" in err for err in errors))


if __name__ == "__main__":
    unittest.main()
