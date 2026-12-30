from __future__ import annotations

import importlib.util
import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("daily_collect_under_test", ROOT / "tools" / "daily_collect.py")
daily = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(daily)


def _db(root: Path):
    conn = sqlite3.connect(root / "radar.db")
    conn.execute("CREATE TABLE observation (observation_id TEXT, source TEXT, official_identifier TEXT, source_url TEXT, published_at TEXT, first_observed_at TEXT, latest_version_id TEXT)")
    conn.execute("CREATE TABLE observation_version (version_id TEXT, payload TEXT)")
    early = {"editions": [{"kind": "早期警示", "product": "Early Alert: Edwards Lifesciences Removes ECLIPTIS", "area": "Left Atrial Appendage"}]}
    confirmed = {"editions": [{"kind": "召回确认通告", "product": "Recall Confirmed: Something Else", "area": "X"}]}
    rows = [
        ("o1", "fda_device_alerts", "u1", "https://www.fda.gov/early-alert", "2026-12-15", "2026-12-15T21:13:25+00:00", "v1", json.dumps(early)),
        ("o2", "fda_device_alerts", "u2", "https://www.fda.gov/confirmed", "2026-12-15", "2026-12-15T21:13:25+00:00", "v2", json.dumps(confirmed)),
        ("o3", "fda_device_alerts", "u3", "https://www.fda.gov/old", "2026-12-01", "2026-12-01T00:00:00+00:00", "v3", json.dumps(early)),
    ]
    conn.executemany("INSERT INTO observation VALUES (?,?,?,?,?,?,?)", [r[:7] for r in rows])
    conn.executemany("INSERT INTO observation_version VALUES (?,?)", [(r[6], r[7]) for r in rows])
    conn.commit()
    conn.close()


def test_fda_early_alerts_lane_reads_early_alerts_only(tmp_path: Path, monkeypatch):
    _db(tmp_path)
    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    items = daily.source_fda_alerts("2026-12-16")
    assert len(items) == 1
    assert "ECLIPTIS" in items[0]["title"]
    assert items[0]["source"] == "FDA 早期警示" and items[0]["kind"] == "regulatory"
    assert items[0]["published_raw"] == "2026-12-15"


def test_fda_early_alerts_lane_is_registered_date_aware():
    assert daily.SOURCES["fda_alerts"] is daily.source_fda_alerts
    assert daily.DATE_AWARE["fda_alerts"] is True


def test_fda_early_alerts_backfill_does_not_leak_later_observations(tmp_path: Path, monkeypatch):
    _db(tmp_path)
    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    # The ECLIPTIS alert was first observed 2026-12-15 21:13 UTC; a brief for 12-14 must not see it.
    before = daily.source_fda_alerts("2026-12-14")
    assert not any("ECLIPTIS" in i["title"] for i in before), before
    after = daily.source_fda_alerts("2026-12-15")
    assert any("ECLIPTIS" in i["title"] for i in after), after


def test_fda_alerts_lane_has_a_reader_facing_label_and_never_prints_unnamed_source():
    from medradar.radar import daily as rendered_daily

    assert rendered_daily.SOURCE_LABEL["fda_alerts"] == "FDA 早期警示"
    # Every collector lane must have a reader-facing label; a newly registered source may not leak
    # its internal key into the daily brief.
    assert set(daily.SOURCES) <= set(rendered_daily.SOURCE_LABEL)
    html = rendered_daily._sources_block({"sources": [
        {"source": "fda_alerts", "ok": True, "items": 4, "newest": "2026-12-29"}
    ]}, "2026-12-30")
    assert "FDA 早期警示" in html
    assert "未命名的源" not in html and "<code>fda_alerts</code>" not in html
