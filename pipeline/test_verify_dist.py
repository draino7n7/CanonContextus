#!/usr/bin/env python3
"""Unit tests for pipeline/verify_dist.py and GitHub Pages deployment invariants."""

from __future__ import annotations

import json
from pathlib import Path
import re
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_dist import verify_dist  # noqa: E402


class VerifyDistTests(unittest.TestCase):
    def _create_valid_dist_fixture(self) -> tuple[Path, Path]:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        dist_dir = root / "dist"
        pagefind_src = root / ".pagefind-src"

        (dist_dir / "data" / "toc").mkdir(parents=True)
        (dist_dir / "data" / "routes").mkdir(parents=True)
        (dist_dir / "data" / "chunks" / "douay-rheims").mkdir(parents=True)
        (dist_dir / "data" / "chunks" / "catechism-ccc").mkdir(parents=True)
        (dist_dir / "data" / "links" / "catechism-ccc").mkdir(parents=True)
        (dist_dir / "pagefind").mkdir(parents=True)
        (pagefind_src / "douay-rheims").mkdir(parents=True)

        (dist_dir / "CNAME").write_text("canoncontextus.org\n", encoding="utf-8", newline="\n")
        (dist_dir / ".nojekyll").write_text("", encoding="utf-8")
        (dist_dir / "favicon.svg").write_text("<svg></svg>\n", encoding="utf-8")
        (dist_dir / "index.html").write_text(
            "<!DOCTYPE html>\n<html><head>"
            "<title>Canon Contextus</title>"
            '<link rel="canonical" href="https://canoncontextus.org/" />'
            '<meta property="og:url" content="https://canoncontextus.org/" />'
            "</head><body></body></html>\n",
            encoding="utf-8",
            newline="\n",
        )

        (dist_dir / "pagefind" / "pagefind.js").write_text("export async function search() {}\n", encoding="utf-8")
        (dist_dir / "pagefind" / "pagefind-entry.json").write_text('{"version":"1.0"}\n', encoding="utf-8")

        (dist_dir / "data" / "catalog.json").write_text(
            json.dumps(
                {
                    "schema_version": "1.0.0",
                    "website": "https://canoncontextus.org",
                    "works": [
                        {
                            "work": "douay-rheims",
                            "text_status": "public_domain",
                            "toc_path": "toc/douay-rheims.json",
                            "routing_path": "routes/douay-rheims.json",
                        },
                        {
                            "work": "catechism-ccc",
                            "text_status": "external_copyrighted",
                            "toc_path": "toc/catechism-ccc.json",
                            "routing_path": "routes/catechism-ccc.json",
                        },
                    ],
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        for rel in (
            "toc.json",
            "routes.json",
            "versification.json",
            "toc/douay-rheims.json",
            "toc/catechism-ccc.json",
            "routes/douay-rheims.json",
            "routes/catechism-ccc.json",
        ):
            (dist_dir / "data" / rel).write_text("{}\n", encoding="utf-8")

        (dist_dir / "data" / "chunks" / "catechism-ccc" / "1382-1390.json").write_text(
            json.dumps(
                {
                    "schema_version": "1.0.0",
                    "work": "catechism-ccc",
                    "text_status": "external_copyrighted",
                    "chunk_id": "1382-1390",
                    "nodes": [
                        {
                            "id": "catechism-ccc:1384",
                            "external_url": "https://www.vatican.va/archive/ENG0015/__P42.HTM",
                        }
                    ],
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        (dist_dir / "data" / "links" / "catechism-ccc" / "1382-1390.json").write_text(
            json.dumps(
                {
                    "outgoing": {
                        "catechism-ccc:1384": [
                            {
                                "target": "douay-rheims:John.6.54",
                                "target_text_status": "public_domain",
                            }
                        ]
                    },
                    "backlinks": {
                        "catechism-ccc:1384": [
                            {
                                "source": "catechism-ccc:1382",
                                "source_text_status": "external_copyrighted",
                                "external_url": "https://www.vatican.va/archive/ENG0015/__P42.HTM",
                            }
                        ]
                    },
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )

        (pagefind_src / "index.html").write_text(
            "<html><body><a href='douay-rheims/John.6.html'>John 6</a></body></html>\n",
            encoding="utf-8",
        )
        (pagefind_src / "douay-rheims" / "John.6.html").write_text(
            "<html><body><p>Amen, amen I say unto you.</p></body></html>\n",
            encoding="utf-8",
        )
        return dist_dir, pagefind_src

    def test_valid_dist_and_pagefind_src_pass(self) -> None:
        dist_dir, pagefind_src = self._create_valid_dist_fixture()
        errors = verify_dist(dist_dir, pagefind_dir=pagefind_src)
        self.assertEqual(errors, [])

    def test_detects_missing_cname_nojekyll_and_pagefind_src_leakage(self) -> None:
        dist_dir, pagefind_src = self._create_valid_dist_fixture()
        (dist_dir / "CNAME").unlink()
        (dist_dir / ".nojekyll").unlink()
        (dist_dir / "pagefind" / "pagefind.js").unlink()
        leaked_dir = dist_dir / ".pagefind-src"
        leaked_dir.mkdir()
        (leaked_dir / "index.html").write_text("leaked\n", encoding="utf-8")

        errors = verify_dist(dist_dir, pagefind_dir=pagefind_src)
        self.assertTrue(any("Missing custom domain file" in e for e in errors))
        self.assertTrue(any("Missing GitHub Pages marker file" in e for e in errors))
        self.assertTrue(any("pagefind.js" in e for e in errors))
        self.assertTrue(any("leaked into dist" in e for e in errors))

    def test_rejects_utf8_bom_in_cname_and_wrong_domain(self) -> None:
        dist_dir, _ = self._create_valid_dist_fixture()
        (dist_dir / "CNAME").write_bytes(b"\xef\xbb\xbfexample.org\n")
        errors = verify_dist(dist_dir)
        self.assertTrue(any("UTF-8 without BOM" in e for e in errors))
        self.assertTrue(any("dist/CNAME expected" in e for e in errors))

    def test_rejects_req_arch_03_copyright_leakage_across_dist_and_pagefind(self) -> None:
        dist_dir, pagefind_src = self._create_valid_dist_fixture()

        ccc_chunk = dist_dir / "data" / "chunks" / "catechism-ccc" / "1382-1390.json"
        chunk_data = json.loads(ccc_chunk.read_text(encoding="utf-8"))
        chunk_data["nodes"][0]["text"] = "Forbidden copyrighted text"
        ccc_chunk.write_text(json.dumps(chunk_data, indent=2) + "\n", encoding="utf-8")

        ccc_links = dist_dir / "data" / "links" / "catechism-ccc" / "1382-1390.json"
        link_data = json.loads(ccc_links.read_text(encoding="utf-8"))
        link_data["backlinks"]["catechism-ccc:1384"][0]["snippet"] = "Forbidden snippet"
        ccc_links.write_text(json.dumps(link_data, indent=2) + "\n", encoding="utf-8")

        (dist_dir / "data" / "search_records.json").write_text(
            json.dumps({"records": [{"id": "catechism-ccc:1384", "work": "catechism-ccc"}]}) + "\n",
            encoding="utf-8",
        )

        (pagefind_src / "catechism-ccc").mkdir()
        (pagefind_src / "catechism-ccc" / "1382-1390.html").write_text("<html/>", encoding="utf-8")
        (pagefind_src / "index.html").write_text("<a href='catechism-ccc/1382-1390.html'>CCC</a>", encoding="utf-8")

        errors = verify_dist(dist_dir, pagefind_dir=pagefind_src)
        self.assertTrue(any("forbidden key 'text'" in e for e in errors))
        self.assertTrue(any("forbidden key 'snippet'" in e for e in errors))
        self.assertTrue(any("data/search_records.json" in e for e in errors))
        self.assertTrue(any("external work 'catechism-ccc' referenced" in e for e in errors))
        self.assertTrue(any("catechism-ccc/1382-1390.html" in e for e in errors))


class DeploymentAssetsAndWorkflowTests(unittest.TestCase):
    REPO_ROOT = Path(__file__).resolve().parent.parent

    def test_web_public_custom_domain_assets_and_metadata(self) -> None:
        cname_path = self.REPO_ROOT / "web" / "public" / "CNAME"
        nojekyll_path = self.REPO_ROOT / "web" / "public" / ".nojekyll"
        favicon_path = self.REPO_ROOT / "web" / "public" / "favicon.svg"
        index_path = self.REPO_ROOT / "web" / "index.html"
        vite_config_path = self.REPO_ROOT / "web" / "vite.config.ts"

        self.assertTrue(cname_path.is_file())
        cname_bytes = cname_path.read_bytes()
        self.assertFalse(cname_bytes.startswith(b"\xef\xbb\xbf"))
        self.assertEqual(cname_bytes.decode("utf-8").strip(), "canoncontextus.org")

        self.assertTrue(nojekyll_path.is_file())
        self.assertEqual(nojekyll_path.read_bytes(), b"")
        self.assertTrue(favicon_path.is_file())

        index_html = index_path.read_text(encoding="utf-8")
        self.assertIn('<link rel="canonical" href="https://canoncontextus.org/" />', index_html)
        self.assertIn('<meta property="og:url" content="https://canoncontextus.org/" />', index_html)
        self.assertIn('property="og:title"', index_html)
        self.assertIn('property="og:description"', index_html)
        self.assertIn('href="/favicon.svg"', index_html)
        self.assertNotIn("http://", index_html.lower())
        self.assertNotIn("\u2014", index_html)
        self.assertNotIn("\u2013", index_html)

        vite_config = vite_config_path.read_text(encoding="utf-8")
        self.assertIn('"/"', vite_config)
        self.assertIn("base", vite_config)

    def test_github_workflows_deploy_and_verify_invariants(self) -> None:
        deploy_path = self.REPO_ROOT / ".github" / "workflows" / "deploy.yml"
        verify_path = self.REPO_ROOT / ".github" / "workflows" / "verify.yml"

        self.assertTrue(deploy_path.is_file())
        self.assertTrue(verify_path.is_file())

        deploy_text = deploy_path.read_text(encoding="utf-8")
        verify_text = verify_path.read_text(encoding="utf-8")

        sha1_assumption_re = re.compile(r"\{40\}|1-40|0:40|\[:40\]")
        for label, text in (("deploy.yml", deploy_text), ("verify.yml", verify_text)):
            self.assertIn("actions/checkout@v6", text, f"{label} must use actions/checkout@v6 for SHA-256")
            self.assertIn("fetch-tags: true", text, f"{label} must fetch tags so release tags at HEAD are detected")
            self.assertIn("actions/setup-python@v5", text)
            self.assertIn('python-version: "3.12"', text)
            self.assertIn("actions/setup-node@v4", text)
            self.assertIn('node-version: "22"', text)
            self.assertIn("cache-dependency-path: web/package-lock.json", text)
            self.assertIn("python pipeline/verify_corpus.py", text)
            self.assertIn("npm --prefix web ci", text)
            self.assertIn("npm --prefix web run build:search", text)
            self.assertIn("npm --prefix web test", text)
            self.assertIn("npm --prefix web run build", text)
            self.assertIn("python pipeline/verify_dist.py --dist-dir web/dist --pagefind-dir web/.pagefind-src", text)
            build_search_match = re.search(
                r"run:\s+npm --prefix web run build:search\s*$", text, re.MULTILINE
            )
            build_match = re.search(
                r"run:\s+npm --prefix web run build\s*$", text, re.MULTILINE
            )
            verify_dist_match = re.search(
                r"run:\s+python pipeline/verify_dist\.py", text, re.MULTILINE
            )
            self.assertIsNotNone(build_search_match, f"{label} missing build:search step")
            self.assertIsNotNone(build_match, f"{label} missing build step")
            self.assertIsNotNone(verify_dist_match, f"{label} missing verify_dist.py step")
            assert build_search_match is not None and build_match is not None and verify_dist_match is not None
            self.assertLess(
                build_search_match.start(),
                build_match.start(),
                f"{label} must run build:search before vite build",
            )
            self.assertLess(
                build_match.start(),
                verify_dist_match.start(),
                f"{label} must verify web/dist after build",
            )
            self.assertIsNone(sha1_assumption_re.search(text), f"{label} contains SHA-1 40-char assumption")
            self.assertNotIn("\u2014", text)
            self.assertNotIn("\u2013", text)

        # deploy.yml specific Pages invariants
        self.assertIn("pages: write", deploy_text)
        self.assertIn("id-token: write", deploy_text)
        self.assertIn('group: "pages"', deploy_text)
        self.assertIn("cancel-in-progress: false", deploy_text)
        self.assertIn("actions/configure-pages@v5", deploy_text)
        self.assertIn("actions/upload-pages-artifact@v3", deploy_text)
        self.assertIn("path: web/dist", deploy_text)
        self.assertIn("actions/deploy-pages@v4", deploy_text)
        self.assertIn("name: github-pages", deploy_text)

        # verify.yml specific CI invariants
        self.assertIn("pull_request:", verify_text)
        self.assertIn("contents: read", verify_text)
        self.assertIn('python -m unittest discover -s pipeline -p "test_*.py" -v', verify_text)


if __name__ == "__main__":
    unittest.main()
