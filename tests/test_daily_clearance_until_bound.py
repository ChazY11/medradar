from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("daily_collect_clearance_under_test", ROOT / "tools" / "daily_collect.py")
daily = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(daily)


def test_clearance_lane_rejects_decisions_after_the_brief_date(monkeypatch):
    payload = {"meta": {"last_updated": "2026-12-13"}, "results": [
        {"k_number": "K1", "decision_date": "2026-12-12", "applicant": "Old Co", "device_name": "Old Device", "product_code": "QFG"},
        {"k_number": "K2", "decision_date": "2026-12-16", "applicant": "Future Co", "device_name": "Future Device", "product_code": "QFG"},
    ]}
    monkeypatch.setattr(daily, "_get", lambda url: (200, json.dumps(payload).encode()))
    items = daily.source_openfda_510k("2026-12-13", "2026-12-13")
    titles = [i["title"] for i in items]
    assert any("Old Device" in t for t in titles), titles
    assert not any("Future Device" in t for t in titles), titles
