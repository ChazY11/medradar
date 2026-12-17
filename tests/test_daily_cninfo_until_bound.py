from __future__ import annotations

import importlib.util
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("daily_collect_cninfo_under_test", ROOT / "tools" / "daily_collect.py")
daily = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(daily)


def test_cninfo_lane_does_not_leak_later_observations_or_lose_the_posting_date(tmp_path: Path, monkeypatch):
    conn = sqlite3.connect(tmp_path / "radar.db")
    conn.execute("CREATE TABLE observation (official_identifier TEXT, source TEXT, first_observed_at TEXT, published_at TEXT, source_url TEXT, title TEXT)")
    rows = [
        ("c1", "cninfo_announcements", "2026-12-12T08:00:00+00:00", "2026-12-11T18:00:00+00:00", "https://example.test/1", "某公司：关于取得医疗器械注册证的公告"),
        ("c2", "cninfo_announcements", "2026-12-16T08:00:00+00:00", "2026-12-16T07:00:00+00:00", "https://example.test/2", "另一公司：关于取得医疗器械注册证的公告"),
        ("c3", "cninfo_announcements", "2026-12-12T09:00:00+00:00", "2026-12-12T08:00:00+00:00", "https://example.test/3", "*ST明德（002932）：新疆明德医疗器械有限公司-信会师报字[2026]第ZE10769号"),
        ("c4", "cninfo_announcements", "2026-12-12T10:00:00+00:00", "2026-12-11T09:00:00+00:00", "https://example.test/4", "阳普医疗（300030）：关于全资子公司医疗器械产品完成延续注册的公告"),
        ("c5", "cninfo_announcements", "2026-12-12T11:00:00+00:00", "2026-12-12T10:00:00+00:00", "https://example.test/5", "某公司：关于变更注册资本的公告"),
    ]
    conn.executemany("INSERT INTO observation VALUES (?,?,?,?,?,?)", rows)
    conn.commit(); conn.close()
    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    items = daily.source_cninfo("2026-12-13")
    titles = [i["title"] for i in items]
    assert any("某公司" in t for t in titles), titles
    assert not any("另一公司" in t for t in titles), titles
    assert not any("信会师" in t for t in titles), titles
    assert any("延续注册" in t for t in titles), titles
    assert not any("注册资本" in t for t in titles), titles
    by_title = {i["title"]: i for i in items}
    assert by_title["某公司：关于取得医疗器械注册证的公告"]["published_raw"] == "2026-12-11"
    assert by_title["阳普医疗（300030）：关于全资子公司医疗器械产品完成延续注册的公告"]["published_raw"] == "2026-12-11"
