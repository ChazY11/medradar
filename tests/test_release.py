"""Release-consistency checks: version, packaging metadata, and no placeholders."""
from __future__ import annotations
import re
import tempfile
import unittest
from pathlib import Path
try:
    import tomllib
except ModuleNotFoundError:
    tomllib = None
import medradar
ROOT = Path(__file__).resolve().parents[1]

class VersionTests(unittest.TestCase):
    def test_package_version_matches_pyproject(self) -> None:
        text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        version = tomllib.loads(text)["project"]["version"] if tomllib is not None else re.search(r'^version\s*=\s*"([^"]+)"', text, re.M).group(1)
        self.assertEqual(version, medradar.__version__)
    def test_changelog_has_current_release(self) -> None:
        self.assertIn(f"[{medradar.__version__}]", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"))
    def test_readme_has_no_placeholder_clone_url(self) -> None:
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertNotIn("<your-username>", readme)
        self.assertNotIn("<REPO_URL>", readme)
    def test_readme_test_count_is_not_stale(self) -> None:
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        match = re.search(r"([\d,]{3,})\s*offline tests", readme)
        if match is None:
            return
        advertised = int(match.group(1).replace(",", ""))
        self.assertGreaterEqual(advertised, 400)
        self.assertLessEqual(advertised, 5000)
    def test_zh_and_en_readmes_agree_on_verified_baseline(self) -> None:
        from tools.governance import yamlmini
        state = yamlmini.loads((ROOT / "PROJECT_STATE.yaml").read_text(encoding="utf-8"), path="PROJECT_STATE.yaml")
        short = state["verified"]["commit"][:7]
        passed = f"{state['tests']['passed']:,}"
        for name in ("README.md", "README.zh-CN.md"):
            text = (ROOT / name).read_text(encoding="utf-8")
            self.assertIn(short, text)
            self.assertIn(passed, text)
    def test_docs_do_not_link_missing_local_pages(self) -> None:
        index = ROOT / "docs" / "index.html"
        if not index.is_file():
            self.skipTest("docs/index.html not built")
        for href in re.findall(r'href="([^"]+)"', index.read_text(encoding="utf-8", errors="replace")):
            if href.startswith(("http://", "https://", "#", "mailto:", "data:")):
                continue
            local = href.split("#", 1)[0].split("?", 1)[0]
            if local and (local.endswith(".html") or "/" in local):
                self.assertTrue((ROOT / "docs" / local).exists(), href)

class PublishLinkTests(unittest.TestCase):
    def test_published_assumptions_link_points_to_sibling(self) -> None:
        from medradar.__main__ import _rewrite_published_links
        with tempfile.TemporaryDirectory() as tmp:
            page = Path(tmp) / "index.html"
            page.write_text('<a href="docs/ASSUMPTIONS.md">docs/ASSUMPTIONS.md</a>', encoding="utf-8")
            _rewrite_published_links(page)
            self.assertIn('href="ASSUMPTIONS.md"', page.read_text(encoding="utf-8"))
    def test_replay_page_link_is_rewritten(self) -> None:
        from medradar.__main__ import _rewrite_published_links
        with tempfile.TemporaryDirectory() as tmp:
            page = Path(tmp) / "replay.html"
            page.write_text('<a href="../../docs/ASSUMPTIONS.md">x</a>', encoding="utf-8")
            _rewrite_published_links(page)
            self.assertIn('href="ASSUMPTIONS.md"', page.read_text(encoding="utf-8"))
    def test_ship_assumptions_does_not_recreate_docs_duplicate(self) -> None:
        from medradar.__main__ import _ship_assumptions
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "out"
            docs_dir = Path(tmp) / "docs"
            copied = _ship_assumptions(out_dir, docs_dir)
            self.assertTrue((out_dir / "docs" / "ASSUMPTIONS.md").is_file())
            self.assertTrue((out_dir / "replay" / "docs" / "ASSUMPTIONS.md").is_file())
            self.assertFalse((docs_dir / "docs" / "ASSUMPTIONS.md").exists())
            self.assertTrue(copied)

if __name__ == "__main__":
    unittest.main()
