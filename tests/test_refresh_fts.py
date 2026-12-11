"""refresh_fts 的 in_sync 必须双向为真：缺行与陈旧行都算不同步。

`gap` 是带符号的（负=索引里还有已删的行，正=有行没进索引）。
两种都是「页面会说错话」的状态，in_sync 都必须是 False。
这里用假连接驱动 refresh()，不碰真库。
"""

from __future__ import annotations

import tools.refresh_fts as refresh_fts


class _Cursor:
    def __init__(self, rowcount: int = 0):
        self.rowcount = rowcount


class _FakeConnection:
    """按 SQL 文本返回预设结果，模拟 udi_device 与两张 fts 表。"""

    def __init__(self, *, device_rows: int, non_null: int, fts_rows: int):
        self.device_rows = device_rows
        self.non_null = non_null
        self.fts_rows = fts_rows
        self.closed = False

    def execute(self, sql: str, params=()):
        text = " ".join(sql.split())
        if text.startswith("PRAGMA"):
            return _Cursor()
        if text.startswith("SELECT COUNT(*) FROM udi_device WHERE"):
            return _Cursor() if False else _One(self.non_null)
        if text.startswith("SELECT COUNT(*) FROM udi_device"):
            return _One(self.device_rows)
        if text.startswith("SELECT COUNT(*) FROM udi_"):
            return _One(self.fts_rows)
        if text.startswith("SELECT COALESCE(MAX(rowid)"):
            return _One(0)
        if text.startswith("INSERT INTO"):
            return _Cursor(rowcount=0)
        if text.startswith("DELETE FROM"):
            return _Cursor()
        raise AssertionError(f"unexpected SQL: {text}")

    def commit(self):
        pass

    def close(self):
        self.closed = True


class _One:
    def __init__(self, value):
        self.value = value

    def fetchone(self):
        return (self.value,)


def _run(monkeypatch, **kwargs):
    fake = _FakeConnection(**kwargs)
    monkeypatch.setattr(refresh_fts.sqlite3, "connect", lambda *a, **k: fake)
    return refresh_fts.refresh("ignored.db")


def test_in_sync_when_rows_match_expected(monkeypatch):
    result = _run(monkeypatch, device_rows=100, non_null=100, fts_rows=100)
    assert result["total_gap"] == 0
    assert result["in_sync"] is True


def test_missing_rows_are_not_in_sync(monkeypatch):
    # 索引里 90 行，列里有 100 行：10 行没进索引，页面会说「注册表里没有」。
    result = _run(monkeypatch, device_rows=100, non_null=100, fts_rows=90)
    assert result["total_gap"] > 0
    assert result["in_sync"] is False


def test_stale_rows_are_not_in_sync(monkeypatch):
    # 索引里 110 行，列里只有 100 行：10 行是已删设备的陈旧条目，仍可被搜到。
    result = _run(monkeypatch, device_rows=100, non_null=100, fts_rows=110)
    assert result["total_gap"] < 0
    assert result["in_sync"] is False
