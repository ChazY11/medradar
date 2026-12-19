"""Offline contract for the current gateway and frozen historical Pages."""
from __future__ import annotations
import re
import unittest
from html.parser import HTMLParser
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
PAGES = tuple(DOCS / p for p in ("index.html", "research/index.html", "platform/index.html", "explore/index.html", "documentation/index.html"))
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}

class Page(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.refs = []
        self.images = []
        self.errors = []
        self.stack = []
        self.h1 = 0
        self.viewport = False
        self.skip = False
        self.nav_button = False
    def handle_starttag(self, tag, attrs_list) -> None:
        attrs = dict(attrs_list)
        if tag not in VOID:
            self.stack.append(tag)
        if tag == "meta" and attrs.get("name") == "viewport":
            self.viewport = "width=device-width" in attrs.get("content", "")
        if tag == "h1":
            self.h1 += 1
        if tag == "img":
            self.images.append(attrs)
        if tag == "a" and "skip" in attrs.get("class", "").split() and attrs.get("href") == "#main":
            self.skip = True
        if tag == "button" and attrs.get("aria-controls") == "site-nav" and "aria-expanded" in attrs:
            self.nav_button = True
        for key in ("href", "src"):
            if attrs.get(key):
                self.refs.append((key, attrs[key]))
        if attrs.get("srcset"):
            self.refs.append(("srcset", attrs["srcset"].split(",")[0].strip().split(" ")[0]))
    def handle_endtag(self, tag) -> None:
        if tag in VOID:
            return
        if not self.stack:
            self.errors.append(f"unexpected {tag}")
        elif self.stack[-1] == tag:
            self.stack.pop()
        elif tag in self.stack:
            while self.stack and self.stack[-1] != tag:
                self.errors.append(f"unclosed {self.stack.pop()}")
            self.stack.pop()
        else:
            self.errors.append(f"unmatched {tag}")

def parse(path: Path) -> Page:
    page = Page()
    page.feed(path.read_text(encoding="utf-8"))
    page.errors.extend(f"unclosed {tag}" for tag in page.stack)
    return page

class SiteTest(unittest.TestCase):
    def test_documents_are_present_and_accessible(self) -> None:
        for path in PAGES:
            page = parse(path)
            with self.subTest(page=path):
                self.assertGreater(path.stat().st_size, 3000)
                self.assertLess(path.stat().st_size, 150_000)
                self.assertEqual(page.errors, [])
                self.assertEqual(page.h1, 1)
                self.assertTrue(page.viewport)
                self.assertTrue(page.skip)
                self.assertTrue(page.nav_button)
    def test_local_references_resolve(self) -> None:
        for path in PAGES:
            for kind, raw in parse(path).refs:
                if re.match(r"^[a-z]+:", raw, re.I) or raw.startswith(("#", "//")):
                    if kind in {"src", "srcset"} or raw.startswith("//"):
                        self.fail(f"external asset reference: {path}: {raw}")
                    continue
                target = raw.split("#", 1)[0].split("?", 1)[0]
                if not target:
                    continue
                self.assertFalse(target.startswith("/"), target)
                if target.endswith("/"):
                    target += "index.html"
                self.assertTrue((path.parent / target).resolve().exists(), f"{path}: {raw}")
    def test_images_have_alt_and_dimensions(self) -> None:
        for path in PAGES:
            for image in parse(path).images:
                self.assertIn("alt", image)
                self.assertTrue(image.get("width") and image.get("height"))
    def test_gateway_redirects_and_preserves_stable_research_paths(self) -> None:
        text = (DOCS / "index.html").read_text(encoding="utf-8")
        self.assertIn('<meta http-equiv="refresh" content="0; url=https://medradar.icu/">', text)
        self.assertIn("Medical Device Intelligence", text)
        self.assertIn('href="https://medradar.icu/library"', text)
        for rel in ("research/index.html", "platform/index.html", "explore/index.html", "documentation/index.html", "dashboard.html", "report.html", "metrics.json"):
            self.assertIn(f'href="{rel}"', text)
            self.assertTrue((DOCS / rel).is_file())
        self.assertNotIn("375,378 events", text)
        self.assertNotIn("assets/screenshots/dashboard-desktop.png", text)
        self.assertNotIn("RADAR-001", text)
    def test_historical_pages_remain_frozen(self) -> None:
        for rel in ("research/index.html", "platform/index.html", "explore/index.html", "documentation/index.html"):
            text = (DOCS / rel).read_text(encoding="utf-8")
            self.assertIn("Data snapshot", text)
            self.assertIn("2026-10-31", text)
    def test_asset_budgets(self) -> None:
        css = (DOCS / "assets/css/site.css").read_text(encoding="utf-8")
        js = (DOCS / "assets/js/site.js").read_text(encoding="utf-8")
        self.assertLess(len(css.encode()), 150_000)
        self.assertIn(":focus-visible", css)
        self.assertIn("prefers-reduced-motion", css)
        self.assertNotIn("@import", css)
        self.assertLess(len(js.encode()), 6 * 1024)
        self.assertNotRegex(js, r"https?://")

if __name__ == "__main__":
    unittest.main()
