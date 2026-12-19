"""Regression contract for the SHOWCASE-001 public GitHub presentation."""
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET
from tools.homepage import build_showcase_assets
ROOT = Path(__file__).resolve().parents[1]

class ShowcaseBrandTest(unittest.TestCase):
    def test_all_readmes_use_current_product_destinations(self) -> None:
        for name in ("README.md", "README.zh-CN.md", "README.tr.md"):
            text = (ROOT / name).read_text(encoding="utf-8")
            with self.subTest(readme=name):
                self.assertIn("Medical Device Intelligence", text)
                self.assertIn("https://medradar.icu/", text)
                self.assertIn("https://medradar.icu/library", text)
                self.assertIn("showcase-banner-light.svg", text)
                self.assertNotIn("docs/assets/brand/banner-dark.png", text)
                self.assertNotIn("RADAR-001", text)
                self.assertNotIn("PRODUCT-001", text)
    def test_showcase_assets_are_fresh(self) -> None:
        for path, expected in build_showcase_assets.outputs().items():
            self.assertTrue(path.is_file())
            self.assertEqual(path.read_text(encoding="utf-8"), expected)
    def test_original_svgs_are_accessible_xml(self) -> None:
        for path in build_showcase_assets.outputs():
            root = ET.parse(path).getroot()
            self.assertIsNotNone(root.find("{http://www.w3.org/2000/svg}title"))
            self.assertIsNotNone(root.find("{http://www.w3.org/2000/svg}desc"))
    def test_pages_gateway_keeps_research_paths(self) -> None:
        text = (ROOT / "docs/index.html").read_text(encoding="utf-8")
        self.assertIn('content="0; url=https://medradar.icu/"', text)
        self.assertIn('href="https://medradar.icu/library"', text)
        for path in ("research/index.html", "platform/index.html", "explore/index.html", "documentation/index.html", "dashboard.html", "report.html"):
            self.assertIn(f'href="{path}"', text)
            self.assertTrue((ROOT / "docs" / path).is_file())
    def test_real_product_capture_provenance_is_documented(self) -> None:
        assets = (ROOT / "docs/assets/ASSETS.md").read_text(encoding="utf-8")
        self.assertIn("real production Research Center capture", assets)
        self.assertIn("showcase-capture-manifest.json", assets)
        self.assertIn("no content edits or compositing", assets)

if __name__ == "__main__":
    unittest.main()
