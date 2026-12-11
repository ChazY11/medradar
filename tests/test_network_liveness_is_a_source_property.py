"""Live capability is a property of the source, not of our polling rate.

Measured 2026-12-11/12 (round 305):

    openFDA 510(k) 上游最新 decision_date = 2026-11-29，当天是 2026-12-12
    → 这个接口的任何记录被我们看到时都已经 ≥13 天旧
    → `discovery_phase` 要求「披露后 48 小时内看见」，所以 openfda_* 永远出不了 live

That is a boundary, not a bug, and it changes what the next move should be: to get live
regulatory events we need a source that speaks **on the day of the decision** (press release
RSS, weekly clearance listing), not a faster poll of the bulk API.

The tool distinguishes the two explanations with one number per source: the median
`first_detected_at - published` over its backfill events, i.e. the floor imposed by the source
itself. Above 48 h ⇒ the source cannot produce live; below 48 h with zero live ⇒ our scanner
is not reaching it.
"""

from __future__ import annotations

import sqlite3

from tools.ops.network_liveness import analyse, verdict


def _db(tmp_path) -> str:
    path = tmp_path / "radar.db"
    conn = sqlite3.connect(path)
    conn.execute(
        "CREATE TABLE intel_event (source_id TEXT, source_published_at TEXT, event_date TEXT,"
        " first_detected_at TEXT, discovery_phase TEXT)")
    conn.executemany("INSERT INTO intel_event VALUES (?,?,?,?,?)", [
        # 上游滞后 12 天：披露 11-29，我们 12-11 才看见 → 出不了 live
        ("slow_api", "2026-11-29", "2026-11-29", "2026-12-11T02:00:00+00:00", "backfill"),
        # 上游只滞后 2 小时：本该有 live 却没有（扫描没排到）
        ("fast_feed", "2026-12-11T10:00:00+00:00", "2026-12-11", "2026-12-11T12:00:00+00:00", "backfill"),
        # 确实有 live 的源
        ("news", "2026-12-11T10:00:00+00:00", "2026-12-11", "2026-12-11T10:30:00+00:00", "live"),
    ])
    conn.commit()
    conn.close()
    return str(path)


def test_a_slow_source_is_explained_by_its_own_lag(tmp_path):
    rows = {row["source"]: row for row in analyse(_db(tmp_path))}
    assert rows["slow_api"]["live"] == 0
    assert rows["slow_api"]["self_lag_hours"] > 48
    assert "源自身滞后" in verdict(rows["slow_api"])


def test_a_fast_source_with_no_live_points_at_our_scanner(tmp_path):
    rows = {row["source"]: row for row in analyse(_db(tmp_path))}
    assert rows["fast_feed"]["live"] == 0
    assert rows["fast_feed"]["self_lag_hours"] <= 48
    assert "我们的扫描没排到它" in verdict(rows["fast_feed"])


def test_a_source_with_live_is_not_explained_away(tmp_path):
    rows = {row["source"]: row for row in analyse(_db(tmp_path))}
    assert rows["news"]["live"] == 1
    assert verdict(rows["news"]) == "有 live 样本"
