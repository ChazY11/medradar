from __future__ import annotations

import importlib.util
import json
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("daily_collect_trials_under_test", ROOT / "tools" / "daily_collect.py")
daily = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(daily)


def _study(nct: str, day: str, title: str) -> dict:
    return {"protocolSection": {
        "identificationModule": {"nctId": nct, "briefTitle": title},
        "sponsorCollaboratorsModule": {"leadSponsor": {"name": "Sponsor"}},
        "statusModule": {"studyFirstPostDateStruct": {"date": day}},
    }}


def test_trial_lane_bounds_the_request_and_rejects_later_registrations(monkeypatch):
    seen = {}
    def fake_get(url):
        seen["url"] = urllib.parse.unquote(url)
        payload = {"studies": [
            _study("NCT-OLD", "2026-12-10", "Earlier device trial"),
            _study("NCT-FUTURE", "2026-12-16", "Later device trial"),
        ]}
        return 200, json.dumps(payload).encode()
    monkeypatch.setattr(daily, "_get", fake_get)
    items = daily.source_clinicaltrials("2026-12-13", "2026-12-13")
    assert "RANGE[2026-12-10,2026-12-13]" in seen["url"], seen["url"]
    titles = [i["title"] for i in items]
    assert "Earlier device trial" in titles
    assert "Later device trial" not in titles


def test_regulator_rows_are_bounded_by_the_brief_date():
    rows = [{"published_raw": "2026-12-12"}, {"published_raw": "2026-12-16"},
            {"published_raw": ""}]
    kept = daily._bounded_daily_items(rows, "2026-12-13")
    assert [r["published_raw"] for r in kept] == ["2026-12-12", ""]
