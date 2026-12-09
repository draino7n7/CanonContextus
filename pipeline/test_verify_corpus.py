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
                        }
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
        self.assertTrue(any("Copyright guardrail violation" in err for err in errors))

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


if __name__ == "__main__":
    unittest.main()
