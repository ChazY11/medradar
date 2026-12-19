"""Offline contract tests for the SHOWCASE-001 read-only browser auditor."""
from __future__ import annotations

import importlib.util
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "tests/showcase001/browser_regression.py"
EXPECTED_QUERIES = {
    "美敦力", "美敦力 吻合器", "美敦力 超声刀", "强生 吻合器", "强生 超声刀",
    "迈瑞 监护仪", "飞利浦 监护仪", "GE 超声", "Medtronic", "Johnson & Johnson",
    "Ethicon", "Harmonic", "LigaSure", "Voluson", "Infinity", "K213799", "P200029",
}


def load_audit():
    spec = importlib.util.spec_from_file_location("showcase001_browser_regression", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class AuditContractTests(unittest.TestCase):
    def test_founder_query_and_viewport_sets_are_exact(self):
        audit = load_audit()
        self.assertEqual(set(audit.QUERIES), EXPECTED_QUERIES)
        self.assertEqual(len(audit.QUERIES), 17)
        self.assertEqual(audit.WIDTHS, [320, 375, 390, 393, 430, 768, 1440])

    def test_audit_is_read_only_and_covers_required_surfaces(self):
        audit = load_audit()
        source = SCRIPT.read_text(encoding="utf-8")
        for forbidden in ["request.post", "request.put", "request.delete", "page.post", "page.put", "page.delete"]:
            self.assertNotIn(forbidden, source)
        paths = {path for _, path in audit.CORE_PAGES}
        for required in ["/", "/daily", "/intel", "/research", "/library", "/map", "/lineage?q=K213799",
                         "/trials", "/paper", "/sources", "/research/P200029", "/directory"]:
            self.assertIn(required, paths)
        self.assertTrue(any(path.startswith("/discover?") for path in paths))

    def test_result_schema_keeps_evidence_and_business_scope(self):
        audit = load_audit()
        with tempfile.TemporaryDirectory() as directory:
            instance = audit.Audit(Path(directory), "core")
        self.assertEqual(instance.data["business_files_modified"], [])
        self.assertEqual(instance.data["schema"], "medradar.showcase-001.browser-audit.v1")
        for group in ["pages", "queries", "mobile", "navigation", "entries", "downloads", "limitations"]:
            self.assertIn(group, instance.data)


if __name__ == "__main__":
    unittest.main()
