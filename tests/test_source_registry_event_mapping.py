"""适配器名与事件名不同——覆盖率必须走映射，否则会去补一条根本不缺的车道。

2026-12-10 在生产的 radar.db 上实测：
    observation(source=openfda_device) 6,945
    intel_event(source_id=openfda_510k) 310 + openfda_pma 221
直接拿名字对比会得出「6,945 条观测、0 条事件」的假缺口。
"""

from __future__ import annotations

import sqlite3

from tools.ops import source_registry


def _db(path):
    con = sqlite3.connect(path)
    con.executescript("""
        CREATE TABLE observation (observation_id TEXT, source TEXT);
        CREATE TABLE intel_event (event_id TEXT, source_id TEXT);
    """)
    return con


def test_the_adapter_name_maps_to_the_extractor_names():
    assert source_registry.event_sources_for("openfda_device") == ("openfda_510k", "openfda_pma")
    assert source_registry.event_sources_for("uspto_patents") == ("uspto_patents",)


def test_coverage_does_not_report_a_phantom_gap(tmp_path):
    path = tmp_path / "radar.db"
    con = _db(path)
    con.executemany("INSERT INTO observation VALUES (?, ?)",
                    [("o1", "openfda_device"), ("o2", "openfda_device"), ("o3", "openfda_device")])
    con.executemany("INSERT INTO intel_event VALUES (?, ?)",
                    [("e1", "openfda_510k"), ("e2", "openfda_510k"), ("e3", "openfda_pma")])
    con.commit(); con.close()

    rows = {row["observation_source"]: row for row in source_registry.observation_event_coverage(str(path))}
    device = rows["openfda_device"]
    assert device["observations"] == 3 and device["events"] == 3
    assert device["phantom_gap"] is False and device["mapped"] is True


def test_a_real_gap_still_reports(tmp_path):
    path = tmp_path / "radar.db"
    con = _db(path)
    con.executemany("INSERT INTO observation VALUES (?, ?)",
                    [("o1", "some_new_source"), ("o2", "some_new_source")])
    con.commit(); con.close()

    rows = {row["observation_source"]: row for row in source_registry.observation_event_coverage(str(path))}
    assert rows["some_new_source"]["phantom_gap"] is True