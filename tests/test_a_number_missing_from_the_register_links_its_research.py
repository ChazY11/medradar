"""R42: 注册表里没有这个号码 ≠ 没有研究记录 —— 设备页给出 /research?q= 链接.

实测（生产）：`/device?q=K260372` 与 `/device?q=K260417` 都说「注册表里没有这个号码」，
但 `/research?q=K260372` 有 1 条。读者在设备页看到「没有数据」就走了。
"""
from __future__ import annotations

import sqlite3
import sys

sys.path.insert(0, ".")
from medradar.radar.device_view import DeviceTimeline  # noqa: E402
from medradar.radar.pages import device_dossier  # noqa: E402


def _ledger(root, subject):
    connection = sqlite3.connect(root / "radar.db")
    connection.executescript(
        "CREATE TABLE research_report (report_id INTEGER PRIMARY KEY, subject TEXT, title TEXT,"
        " facts_count INTEGER, gaps_count INTEGER, evidence_count INTEGER, generated_at TEXT);")
    connection.execute("INSERT INTO research_report VALUES (1, ?, 'x', 8, 4, 6, '2026-12-14T00:00:00+00:00')",
                       (subject,))
    connection.commit()
    connection.close()


def test_a_number_missing_from_the_register_still_links_its_research_record(tmp_path, monkeypatch):
    _ledger(tmp_path, "K260372")
    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    page = device_dossier(DeviceTimeline(query="K260372"), query="K260372")
    assert "没有找到" in page
    assert "研究记录里有" in page
    assert "/research?q=K260372" in page


def test_without_research_records_the_page_stays_as_it_was(tmp_path, monkeypatch):
    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    page = device_dossier(DeviceTimeline(query="K999999"), query="K999999")
    assert "研究记录里有" not in page
