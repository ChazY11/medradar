"""R20: 设备页「有安全信号吗」还要穿雷达流（intel_event），不只穿参考库的失效索引.

2026-12-14。上一轮把 128 条 MAUDE 观测补进了账本，但 `/device` 的「有没有安全信号」只看参考库的
`maude_failure_index`（按型号/品牌回填），**读者在设备页看不到这些事件**，就会读成「这台没有安全信号」。

匹配是整词组：品牌名 ≥6 字符、公司名取第一个逗号前那一段、公司名第一个词 ≥6 字符 —— 太短的词不猜。
"""
from __future__ import annotations

import sqlite3
import sys

import pytest

sys.path.insert(0, ".")
from medradar.radar.pages import _safety_events_in_ledger  # noqa: E402


def _ledger(root, titles):
    connection = sqlite3.connect(root / "radar.db")
    connection.executescript(
        "CREATE TABLE intel_event (event_type TEXT, title TEXT);")
    for title in titles:
        connection.execute("INSERT INTO intel_event VALUES ('safety_event', ?)", (title,))
    connection.execute("INSERT INTO intel_event VALUES ('regulatory_approval', 'Medtronic approval')")
    connection.commit()
    connection.close()


def test_it_counts_only_safety_events_by_company_name(tmp_path, monkeypatch):
    _ledger(tmp_path, ["Medtronic · pacemaker recall", "Respironics, Inc. MDR 50641741",
                       "Philips · CPAP"])
    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    assert _safety_events_in_ledger("SomeBrand", "Medtronic, Inc.") == 1
    assert _safety_events_in_ledger("Respironics", "") == 1
    assert _safety_events_in_ledger("Philips CPAP", "Philips") == 1


def test_a_short_name_is_not_guessed(tmp_path, monkeypatch):
    """两三个字母的品牌会匹配到一大堆别的。"""
    _ledger(tmp_path, ["GE · something"])
    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    assert _safety_events_in_ledger("GE", "GE") == 0


def test_a_missing_ledger_returns_zero_rather_than_failing_the_page(tmp_path, monkeypatch):
    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    assert _safety_events_in_ledger("Medtronic, Inc.", "Medtronic, Inc.") == 0
