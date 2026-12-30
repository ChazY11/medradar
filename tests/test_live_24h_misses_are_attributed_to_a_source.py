"""The 24h misses must name their source, not just their count.

`/ops` states the target result (live 265/280 = 94.64%, target false) and stops there: a reader learns that
15 live records arrived more than 24h after disclosure but not which feed produced them, so the metric cannot
be acted on. The module already refuses an unattributed *median* ("a median with no source is not actionable");
the same holds for the misses. This locks the attribution: same live bucket as the gate, same conservative
treatment of date-only rows, snapshot backfill lanes excluded, and an unambiguous ordering.
"""
from __future__ import annotations

import sqlite3

from medradar.radar.latency import block, summary


def _ledger(path, rows):
    con = sqlite3.connect(path)
    con.execute("""CREATE TABLE intel_event(
        event_id TEXT PRIMARY KEY, source_id TEXT, source_published_at TEXT, event_date TEXT,
        first_detected_at TEXT, discovery_phase TEXT, title TEXT, extra_json TEXT)""")
    con.executemany("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?)", rows)
    con.commit()
    con.close()
    return str(path)


def _row(event_id, source, published, detected, phase="live"):
    return (event_id, source, published, "2026-12-10", detected, phase, event_id, "{}")


def _within(index, source="openfda_recall"):
    return _row(f"w{index}", source, "2026-12-10T08:00:00+00:00", "2026-12-10T09:00:00+00:00")


def test_over_24h_rows_are_attributed_per_source_ordered_by_rows_then_worst(tmp_path):
    rows = [_within(i) for i in range(17)]
    rows += [
        _row("o1", "openfda_recall", "2026-12-10T08:00:00+00:00", "2026-12-11T14:00:00+00:00"),  # 30.0h
        _row("o2", "fda_device_alerts", "2026-12-10T08:00:00+00:00", "2026-12-11T10:00:00+00:00"),  # 26.0h
        _row("o3", "fda_device_alerts", "2026-12-10T08:00:00+00:00", "2026-12-12T00:00:00+00:00"),  # 40.0h
    ]
    db = _ledger(tmp_path / "radar.db", rows)
    data = summary(db)
    assert data["live"] == 20 and data["live_within_24h"] == 17 and data["live_over_24h"] == 3
    assert data["live_24h_target_met"] is False
    attributed = data["live_over_24h_by_source"]
    assert attributed == [
        {"source": "fda_device_alerts", "rows": 2, "worst_hours": 40.0},
        {"source": "openfda_recall", "rows": 1, "worst_hours": 30.0},
    ], "count desc, then worst hours desc"
    assert data["live_over_24h_source_count"] == 2
    assert sum(item["rows"] for item in attributed) == data["live_over_24h"], "no miss may be dropped"
    rendered = block(db)
    assert "超24h的 live 记录来自：fda_device_alerts 2条（最差40.0h） · openfda_recall 1条（最差30.0h）" in rendered


def test_date_only_rows_stay_in_the_attribution_instead_of_being_dropped(tmp_path):
    rows = [_within(i) for i in range(18)]
    rows.append(_row("o_exact", "openfda_recall", "2026-12-10T08:00:00+00:00", "2026-12-11T14:00:00+00:00"))
    rows.append(("o_date", "fda_device_alerts", "2026-12-10", "2026-12-10",
                 "2026-12-11T10:00:00+00:00", "live", "date only", "{}"))
    db = _ledger(tmp_path / "radar.db", rows)
    data = summary(db)
    assert data["live"] == 20 and data["live_over_24h"] == 2
    assert data["live_date_only_rows"] == 1 and data["live_date_only_over_24h_conservative"] == 1
    sources = {item["source"]: item["rows"] for item in data["live_over_24h_by_source"]}
    assert sources == {"openfda_recall": 1, "fda_device_alerts": 1}
    assert sum(sources.values()) == data["live_over_24h"]
    assert "fda_device_alerts 1条" in block(db)


def test_snapshot_backfill_lanes_are_neither_denominator_nor_attributed(tmp_path):
    rows = [_within(i) for i in range(19)]
    rows.append(_row("o1", "openfda_recall", "2026-12-10T08:00:00+00:00", "2026-12-11T14:00:00+00:00"))
    rows.append(_row("p1", "usaspending_procurement", "2026-12-10T08:00:00+00:00",
                     "2026-12-11T18:00:00+00:00"))  # 34h, but a snapshot lane
    rows.append(_row("p2", "uspto_patents", "2026-12-10T08:00:00+00:00", "2026-12-10T10:00:00+00:00"))
    db = _ledger(tmp_path / "radar.db", rows)
    data = summary(db)
    assert data["live"] == 20 and data["backfill"] == 2
    assert [item["source"] for item in data["live_over_24h_by_source"]] == ["openfda_recall"]
    assert sum(item["rows"] for item in data["live_over_24h_by_source"]) == data["live_over_24h"] == 1


def test_no_misses_means_no_attribution_line(tmp_path):
    rows = [_within(i) for i in range(20)]
    db = _ledger(tmp_path / "radar.db", rows)
    data = summary(db)
    assert data["live_over_24h"] == 0
    assert data["live_over_24h_by_source"] == [] and data["live_over_24h_source_count"] == 0
    rendered = block(db)
    assert "24h内 20/20（100.00%，达到95%目标）" in rendered
    assert "超24h的 live 记录来自" not in rendered


def test_many_offending_sources_cap_the_line_but_never_the_count(tmp_path):
    rows = [_within(i) for i in range(12)]
    rows += [_row(f"o{index}", f"source_{index}", "2026-12-10T08:00:00+00:00",
                  "2026-12-11T14:00:00+00:00") for index in range(6)]
    db = _ledger(tmp_path / "radar.db", rows)
    data = summary(db)
    assert data["live_over_24h"] == 6 and data["live_over_24h_source_count"] == 6
    assert sum(item["rows"] for item in data["live_over_24h_by_source"]) == 6
    rendered = block(db)
    assert rendered.count("（最差30.0h）") == 4, "four named sources"
    assert "其他 2 个来源共 2 条" in rendered
