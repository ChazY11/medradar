"""SHOWCASE-001: structural completeness for all 36 published library reports."""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "medradar" / "radar" / "library_data"


def test_all_reports_have_complete_structural_assets():
    manifest = json.loads((BASE / "manifest.json").read_text(encoding="utf-8"))
    assert len(manifest["reports"]) == 36
    seen_ids = set()
    for report in manifest["reports"]:
        rid = report["id"]
        html_path = BASE / report["html"]
        assert html_path.is_file(), rid
        html = html_path.read_text(encoding="utf-8")
        html_ids = set(re.findall(r'id="([^"]+)"', html))
        toc_ids = [item["id"] for item in report.get("toc", [])]
        assert toc_ids, rid
        assert set(toc_ids) <= html_ids, f"{rid}: TOC ids missing from HTML: {set(toc_ids) - html_ids}"
        assert (BASE / report["pdf"]).is_file(), rid
        for figure in report.get("figures", []):
            assert (BASE / figure["src"]).is_file(), f"{rid}: missing figure {figure['src']}"
        for source in report.get("sources", []):
            sid = str(source.get("source_id") or "").strip()
            assert sid and sid not in seen_ids, f"{rid}: missing/duplicate source_id {sid!r}"
            seen_ids.add(sid)
    assert len(seen_ids) == 920
