"""SHOWCASE-001 isolated renderer, truthfulness and preview contracts."""
from __future__ import annotations

import json
import re
import threading
import unittest
import urllib.error
import urllib.request
from html.parser import HTMLParser

from medradar.radar.library_pages import load_manifest
from medradar.radar.showcase_landing import (
    LandingLinks,
    asset_path,
    case_payload,
    library_snapshot,
    render_page,
)
from medradar.radar.showcase_landing.page import safe_href
from medradar.radar.showcase_landing.preview import create_server


class _Document(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.ids: set[str] = set()
        self.hrefs: list[str] = []
        self.scripts: list[str] = []
        self.buttons: list[dict[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {key: value or "" for key, value in attrs}
        if values.get("id"):
            self.ids.add(values["id"])
        if tag == "a":
            self.hrefs.append(values.get("href", ""))
        if tag == "script" and values.get("src"):
            self.scripts.append(values["src"])
        if tag == "button":
            self.buttons.append(values)


class ShowcaseLandingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.html = render_page()
        cls.doc = _Document()
        cls.doc.feed(cls.html)
        cls.manifest = load_manifest()
        cls.published = [r for r in cls.manifest["reports"] if r.get("status") != "draft"]
        cls.case = case_payload()

    def test_complete_local_document(self) -> None:
        self.assertTrue(self.html.startswith("<!doctype html>"))
        self.assertIn('lang="zh-CN"', self.html)
        self.assertIn('class="sc-page"', self.html)
        self.assertIn('<meta name="viewport" content="width=device-width,initial-scale=1">', self.html)
        self.assertEqual(len(self.doc.scripts), 1)
        self.assertTrue(self.doc.scripts[0].startswith("/showcase/assets/showcase.js?v="))
        self.assertNotRegex(self.html, r"(?:cdn|fonts\.googleapis|unpkg|jsdelivr|cdnjs)")

    def test_counts_come_from_current_manifest(self) -> None:
        self.assertIn(f'data-report-count="{len(self.published)}"', self.html)
        self.assertEqual(library_snapshot()["report_count"], len(self.published))
        tracks = {r["track"] for r in self.published}
        self.assertEqual(library_snapshot()["track_count"], len(tracks))

    def test_case_is_real_and_preserves_qc(self) -> None:
        report = next(r for r in self.published if r["id"] == "B01")
        self.assertTrue(self.case["available"])
        self.assertEqual(self.case["source_count"], len(report["sources"]))
        self.assertEqual(self.case["report"]["evidence_cutoff"], report["evidence_cutoff"])
        self.assertEqual(self.case["report"]["qc"], report["qc"])
        self.assertIn("证据待核验", self.case["report"]["qc_label"])
        self.assertEqual(len(self.case["steps"]), 4)

    def test_every_case_source_belongs_to_b01(self) -> None:
        report = next(r for r in self.published if r["id"] == "B01")
        allowed = {source["url"] for source in report["sources"]}
        used = [source["url"] for step in self.case["steps"] for source in step["sources"]]
        self.assertTrue(used)
        self.assertTrue(set(used).issubset(allowed))
        self.assertIn("https://pubmed.ncbi.nlm.nih.gov/37634148/", used)
        self.assertTrue(any("P230030B.pdf" in url for url in used))

    def test_all_links_and_anchors_resolve(self) -> None:
        self.assertTrue(self.doc.hrefs)
        self.assertTrue(all(self.doc.hrefs))
        self.assertNotIn("#", self.doc.hrefs)
        for href in self.doc.hrefs:
            if href.startswith("#"):
                self.assertIn(href[1:], self.doc.ids)
        self.assertTrue(any(href == "/library/B01" for href in self.doc.hrefs))
        self.assertTrue(any(href == "/showcase/api/case" for href in self.doc.hrefs))

    def test_buttons_are_real_progressive_tabs(self) -> None:
        self.assertEqual(len(self.doc.buttons), 6)
        for button in self.doc.buttons:
            self.assertEqual(button.get("type"), "button")
            self.assertEqual(button.get("role"), "tab")
            self.assertIn(button.get("aria-controls", ""), self.doc.ids)
        # No hidden attributes in SSR: no-JS readers receive every panel.
        self.assertNotRegex(self.html, r'role="tabpanel"[^>]* hidden')

    def test_no_unsubstantiated_commercial_claims(self) -> None:
        for phrase in ("客户案例", "付费用户", "合作医院", "合作伙伴", "用户评价", "融资", "营收"):
            self.assertNotIn(phrase, self.html)
        self.assertIn("公开研究对象，不构成合作、背书或商业关系声明", self.html)
        self.assertIn("不是实时资讯流", self.html)
        self.assertIn("尚未取到的数据写成不存在", self.html)

    def test_asset_lookup_is_confined(self) -> None:
        self.assertIsNotNone(asset_path("showcase.css"))
        self.assertIsNotNone(asset_path("assets/mark.svg"))
        for path in ("../theme.py", "/etc/passwd", "assets/../showcase.css", "missing.svg", "showcase.css/extra"):
            with self.subTest(path=path):
                self.assertIsNone(asset_path(path))

    def test_real_captures_are_self_contained_and_safe(self) -> None:
        for name in ("production-research.svg", "production-device.svg"):
            content = asset_path("assets/" + name).read_text(encoding="utf-8")
            self.assertIn("data:image/webp;base64,", content)
            self.assertIn("captured 2026-12-19", content)
            self.assertNotIn("<script", content)

    def test_unsafe_configured_links_fail_closed(self) -> None:
        for href in ("", "javascript:alert(1)", "//evil.example", "data:text/html,x"):
            with self.subTest(href=href), self.assertRaises(ValueError):
                safe_href(href)
        with self.assertRaises(ValueError):
            render_page(links=LandingLinks(workbench="javascript:alert(1)"))

    def test_preview_serves_html_assets_case_and_404(self) -> None:
        server = create_server(port=0)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base = f"http://127.0.0.1:{server.server_port}"
        try:
            with urllib.request.urlopen(base + "/", timeout=5) as response:
                self.assertEqual(response.status, 200)
                self.assertIn("MedRadar", response.read().decode())
            with urllib.request.urlopen(base + "/assets/showcase.css", timeout=5) as response:
                self.assertEqual(response.status, 200)
                self.assertIn("text/css", response.headers["Content-Type"])
            with urllib.request.urlopen(base + "/api/case", timeout=5) as response:
                payload = json.loads(response.read())
                self.assertEqual(payload["report"]["id"], "B01")
            with self.assertRaises(urllib.error.HTTPError) as caught:
                urllib.request.urlopen(base + "/not-a-page", timeout=5)
            self.assertEqual(caught.exception.code, 404)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)


if __name__ == "__main__":
    unittest.main()
