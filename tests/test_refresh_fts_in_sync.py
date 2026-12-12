"""守 refresh_fts.refresh() 的 in_sync：ok 与 total_gap==0 缺一不可。

为什么需要这条：in_sync 是 stall_audit 判断「索引是否同步」的唯一输入。
代码里 in_sync = ok and total_gap == 0。若只看 total_gap，一张表多、一张表少
会互相抵消成 0，于是「索引完好」是假话——正是本项目反复踩的「数字对、标签错」。
这里用假连接直接喂 refresh()，不碰真库。
"""

from __future__ import annotations

import sqlite3

import tools.refresh_fts as refresh_fts


class _FakeCursor:
    def __init__(self, rowcount: int = 0) -> None:
        self.rowcount = rowcount


class _FakeConnection:
    """按 SQL 文本返回预设结果；只覆盖 refresh() 真正发出的那几条。"""

    def __init__(self, answers: dict[str, list[tuple]]) -> None:
        self._answers = answers
        self.closed = False

    def execute(self, sql: str, params=()):  # noqa: ANN001 - 测试替身
        for needle, rows in self._answers.items():
            if needle in sql:
                cur = _FakeCursor(rowcount=rows[0][0] if rows else 0)
                cur._rows = rows
                return cur
        cur = _FakeCursor()
        cur._rows = [(0,)]
        return cur

    def commit(self) -> None:
        return None

    def close(self) -> None:
        self.closed = True


class _FakeCursorWithRows(_FakeCursor):
    def fetchone(self):  # noqa: ANN201 - 测试替身
        return self._rows[0] if self._rows else (0,)


# 让 execute 返回的游标带 fetchone
_FakeConnection.execute.__annotations__ = {}


def _patch(monkeypatch, answers):  # noqa: ANN001
    def fake_execute(self, sql, params=()):  # noqa: ANN001
        for needle, rows in answers.items():
            if needle in sql:
                cur = _FakeCursorWithRows(rowcount=rows[0][0] if rows else 0)
                cur._rows = rows
                return cur
        cur = _FakeCursorWithRows()
        cur._rows = [(0,)]
        return cur

    monkeypatch.setattr(sqlite3, "connect", lambda *a, **k: _FakeConnection(answers))
    monkeypatch.setattr(_FakeConnection, "execute", fake_execute)


def test_in_sync_true_when_no_gap(monkeypatch):
    # 两张表 rows == expected，udi_device 有行
    answers = {
        "SELECT COUNT(*) FROM udi_device WHERE": [(5,)],
        "SELECT COUNT(*) FROM udi_device": [(5,)],
        "SELECT COUNT(*) FROM udi_model_fts": [(5,)],
        "SELECT COUNT(*) FROM udi_brand_fts": [(5,)],
        "SELECT COALESCE(MAX(rowid), 0) FROM udi_model_fts": [(5,)],
        "SELECT COALESCE(MAX(rowid), 0) FROM udi_brand_fts": [(5,)],
    }
    _patch(monkeypatch, answers)
    out = refresh_fts.refresh(":memory:")
    assert out["total_gap"] == 0
    assert out["in_sync"] is True


def test_in_sync_false_when_gap_cancels(monkeypatch):
    # 一张表多 2 行（gap=-2），另一张少 2 行（gap=+2）：total_gap==0，但索引并不完好
    answers = {
        "SELECT COUNT(*) FROM udi_device WHERE": [(5,)],
        "SELECT COUNT(*) FROM udi_device": [(5,)],
        "SELECT COUNT(*) FROM udi_model_fts": [(7,)],   # rows 7 > expected 5 -> gap -2
        "SELECT COUNT(*) FROM udi_brand_fts": [(3,)],   # rows 3 < expected 5 -> gap +2
        "SELECT COALESCE(MAX(rowid), 0) FROM udi_model_fts": [(7,)],
        "SELECT COALESCE(MAX(rowid), 0) FROM udi_brand_fts": [(3,)],
    }
    _patch(monkeypatch, answers)
    out = refresh_fts.refresh(":memory:")
    assert out["total_gap"] == 0
    # 抵消后 total_gap 为 0，但 ok 必须为 False，in_sync 必须为 False
    assert out["ok"] is False
    assert out["in_sync"] is False
