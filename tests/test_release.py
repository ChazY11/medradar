"""Release-consistency checks: version, packaging metadata, and no placeholders."""

from __future__ import annotations

import re
import tempfile
import unittest
from pathlib import Path

try:  # Python 3.11+
    import tomllib
except ModuleNotFoundError:  # Python 3.10: the project still supports it
    tomllib = None  # type: ignore[assignment]

import medradar

ROOT = Path(__file__).resolve().parents[1]


class VersionTests(unittest.TestCase):
    def test_package_version_matches_pyproject(self) -> None:
        text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        if tomllib is not None:
            version = tomllib.loads(text)["project"]["version"]
        else:  # Python 3.10 fallback: parse the [project] version line
            version = re.search(r'^version\s*=\s*"([^"]+)"', text, re.M).group(1)
        self.assertEqual(version, medradar.__version__)

    def test_changelog_has_current_release(self) -> None:
        changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertIn(f"[{medradar.__version__}]", changelog)

    def test_readme_has_no_placeholder_clone_url(self) -> None:
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertNotIn("<your-username>", readme)
        self.assertNotIn("<REPO_URL>", readme)

    def test_readme_test_count_is_true_and_agrees_across_languages(self) -> None:
        """A hand-written test count is a drift site, so wherever one exists it must be true.

        Measured failure that forced this rewrite (2026-12-06): README.md advertised
        "1,160 offline tests" in three separate places while its own generated status
        region said 2,329 passed / 2,331 collected, and the tree collected 2,383. The
        Chinese README advertised the same 1,160 but against a *different* baseline commit
        (`b2a14c0`), so the two primary pages disagreed with each other as well. The
        previous guard accepted any value in 400..5000, which is why a 2x error survived
        it: it was designed for "402 vs 427" drift and could not see a factor of two.

        The rule now has two independent axes:

        1. any advertised count must agree between README.md and README.zh-CN.md;
        2. it must stay within 10% of the collected count recorded in PROJECT_STATE.yaml.

        The 10% tolerance exists because the state file is itself hand-updated and can lag
        a commit; equality would turn every test addition into a two-file edit and get
        switched off. A factor-of-two error cannot pass either axis. If a README carries no
        hard-coded count at all that is fine - there is nothing to drift.
        """
        pattern = re.compile(r"([\d,]{3,})\s*(?:offline tests|项离线测试)")
        claimed: dict[str, int | None] = {}
        for name in ("README.md", "README.zh-CN.md"):
            text = (ROOT / name).read_text(encoding="utf-8")
            values = {int(match.replace(",", "")) for match in pattern.findall(text)}
            self.assertLessEqual(
                len(values), 1,
                f"{name} advertises conflicting offline test counts: {sorted(values)}",
            )
            claimed[name] = values.pop() if values else None

        if claimed["README.md"] is None and claimed["README.zh-CN.md"] is None:
            self.skipTest("neither README hard-codes a test count; nothing can drift")

        self.assertIsNotNone(
            claimed["README.md"],
            "README.zh-CN.md advertises a test count but README.md does not",
        )
        self.assertIsNotNone(
            claimed["README.zh-CN.md"],
            "README.md advertises a test count but README.zh-CN.md does not",
        )
        self.assertEqual(
            claimed["README.md"], claimed["README.zh-CN.md"],
            "the two READMEs advertise different offline test counts",
        )

        # The badge is a picture with the number baked into its <text> node, so it can lie while
        # every sentence around it stays true - which is exactly what happened: tests.svg rendered
        # "1,157 passing" while the generated region said 2,329. It is kept as a hand-designed SVG
        # for visual consistency with the other four badges, so it needs its own assertion.
        badge = (ROOT / "docs" / "assets" / "badges" / "tests.svg").read_text(encoding="utf-8")
        baked = {int(value.replace(",", "")) for value in re.findall(r"tests:\s*([\d,]+)\s+passing", badge)}
        self.assertEqual(len(baked), 1, f"tests.svg carries conflicting counts: {sorted(baked)}")
        self.assertEqual(
            sorted(baked)[0], claimed["README.md"],
            "the tests badge renders a different number from the README",
        )

        state = (ROOT / "PROJECT_STATE.yaml").read_text(encoding="utf-8")
        recorded = re.findall(r"(?m)^\s*collected:\s*(\d+)\s*$", state)
        self.assertEqual(
            len(recorded), 1,
            f"expected exactly one tests.collected in PROJECT_STATE.yaml, found {recorded}",
        )
        measured = int(recorded[0])
        drift = abs(claimed["README.md"] - measured) / measured
        self.assertLessEqual(
            drift, 0.10,
            f"README advertises {claimed['README.md']} offline tests but PROJECT_STATE.yaml "
            f"records {measured} collected ({drift:.0%} drift)",
        )

    def test_docs_do_not_link_missing_local_pages(self) -> None:
        index = ROOT / "docs" / "index.html"
        if not index.is_file():
            self.skipTest("docs/index.html not built")
        html = index.read_text(encoding="utf-8", errors="replace")
        for href in re.findall(r'href="([^"]+)"', html):
            if href.startswith(("http://", "https://", "#", "mailto:", "data:")):
                continue
            # A fragment or query is a client-side modifier, not part of the file
            # path: docs/research/index.html#method must resolve against
            # docs/research/index.html. The site tests check the anchors.
            local = href.split("#", 1)[0].split("?", 1)[0]
            if not local:
                continue
            if local.endswith(".html") or "/" in local:
                self.assertTrue(
                    (ROOT / "docs" / local).exists(),
                    f"dead local link in docs/index.html: {href}",
                )


class PublishLinkTests(unittest.TestCase):
    """No docs/docs/ASSUMPTIONS.md duplicate: publish rewrites the link instead."""

    def test_published_assumptions_link_points_to_sibling(self) -> None:
        from medradar.__main__ import _rewrite_published_links

        with tempfile.TemporaryDirectory() as tmp:
            page = Path(tmp) / "index.html"
            page.write_text('<a href="docs/ASSUMPTIONS.md">docs/ASSUMPTIONS.md</a>', encoding="utf-8")
            _rewrite_published_links(page)
            text = page.read_text(encoding="utf-8")
            self.assertIn('href="ASSUMPTIONS.md"', text)
            self.assertNotIn("docs/ASSUMPTIONS.md", text)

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
