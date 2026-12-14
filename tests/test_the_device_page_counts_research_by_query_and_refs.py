"""R52: 设备页在 K 号批文下也能给出研究记录链接（query 也参与计数，按 report_id 去重）."""
from __future__ import annotations

import sqlite3
import sys
from types import SimpleNamespace

sys.path.insert(0, ".")
from medradar.radar.pages import _research_hits_for_device  # noqa: E402


def _ledger(root, rows):
    connection = sqlite3.connect(root / "radar.db")
    connection.executescript(
        "CREATE TABLE research_report (report_id INTEGER PRIMARY KEY, subject TEXT, title TEXT,"
        " facts_count INTEGER, gaps_count INTEGER, evidence_count INTEGER, generated_at TEXT);")
    for index, subject in enumerate(rows, start=1):
        connection.execute(
            "INSERT INTO research_report VALUES (?, ?, ?, 7, 4, 4, '2026-12-14T00:00:00+00:00')",
            (index, subject, subject))
    connection.commit()
    connection.close()


def test_the_query_and_the_ref_keys_both_count_without_doubling(tmp_path):
    _ledger(tmp_path, ["K263333", "DI12345"])
    refs = [SimpleNamespace(device_key="udi:DI12345")]
    assert _research_hits_for_device(str(tmp_path / "radar.db"), "K263333", refs) == 2
    # 同一个 subject 同时被 query 与 ref 命中时只算一次
    assert _research_hits_for_device(str(tmp_path / "radar.db"), "DI12345", refs) == 1


def test_a_query_that_matches_nothing_counts_zero(tmp_path):
    _ledger(tmp_path, ["K263333"])
    assert _research_hits_for_device(str(tmp_path / "radar.db"), "K999999", []) == 0
