"""refresh_fts.in_sync 的分支：rows==expected 为 True，任一表有 gap 为 False。

第 107 轮：in_sync 是账本判断「索引是否同步」的唯一闸门。若 gap≠0 时它仍为 True，
一张缺行的索引会被记成「已同步」，页面就可能对一条在册设备说「注册表里没有」。
这里用假连接喂 refresh()，不碰真实数据库。
"""

from __future__ import annotations

import tools.refresh_fts as refresh_fts


class _FakeCursor:
    def __init__(self, rowcount: int = 0):
        self.rowcount = rowcount


class _FakeConnection:
    """按 SQL 文本返回预设结果，模拟 udi_device 与两张 fts 表。"""

    def __init__(self, *, device_rows: int, non_null: int, fts_rows: int):
        self.device_rows = device_rows
        self.non_null = non_null
        self.fts_rows = fts_rows

    def execute(self, sql: str, params=None):
        text = " ".join(sql.split())
        if text.startswith("PRAGMA"):
            return _FakeCursor()
        if text.startswith("SELECT COUNT(*) FROM udi_device WHERE"):
            return _FakeCursor()  # 占位，下面 fetchone 覆盖
        return _FakeCursor()

    def fetchone(self):  # pragma: no cover - 由 execute 返回的游标调用
        return (0,)

    def commit(self):
        pass

    def close(self):
        pass


def test_in_sync_true_when_rows_equal_expected(monkeypatch):
    """rows == expected 且无 gap 时 in_sync 必须为 True。"""
    import sqlite3

    class _Conn:
        def __init__(self, *a, **k):
            pass

        def execute(self, sql, params=None):
            text = " ".join(sql.split())
            if text.startswith("PRAGMA"):
                return _Cur(0)
            if text.startswith("SELECT COUNT(*) FROM udi_device WHERE"):
                return _Cur(100)
            if text.startswith("SELECT COUNT(*) FROM udi_device"):
                return _Cur(100)
            if text.startswith("SELECT COALESCE(MAX(rowid)"):
                return _Cur(0)
            if text.startswith("SELECT COUNT(*) FROM udi_"):
                return _Cur(100)
            return _Cur(0)

        def commit(self):
            pass

        def close(self):
            pass

    class _Cur:
        def __init__(self, value):
            self.value = value
            self.rowcount = 0

        def fetchone(self):
            return (self.value,)

    monkeypatch.setattr(refresh_fts.sqlite3, "connect", lambda *a, **k: _Conn())
    result = refresh_fts.refresh("ignored.db")
    assert result["in_sync"] is True
    assert result["total_gap"] == 0


def test_in_sync_false_when_a_table_has_a_gap(monkeypatch):
    """任一表 rows != expected（gap≠0）时 in_sync 必须为 False。"""
    class _Cur:
        def __init__(self, value):
            self.value = value
            self.rowcount = 0

        def fetchone(self):
            return (self.value,)

    class _Conn:
        def __init__(self, *a, **k):
            pass

        def execute(self, sql, params=None):
            text = " ".join(sql.split())
            if text.startswith("PRAGMA"):
                return _Cur(0)
            if text.startswith("SELECT COUNT(*) FROM udi_device WHERE"):
                return _Cur(100)
            if text.startswith("SELECT COUNT(*) FROM udi_device"):
                return _Cur(100)
            if text.startswith("SELECT COALESCE(MAX(rowid)"):
                return _Cur(0)
            if text.startswith("SELECT COUNT(*) FROM udi_"):
                return _Cur(90)  # 少 10 行
            return _Cur(0)

        def commit(self):
            pass

        def close(self):
            pass

    monkeypatch.setattr(refresh_fts.sqlite3, "connect", lambda *a, **k: _Conn())
    result = refresh_fts.refresh("ignored.db")
    assert result["in_sync"] is False
    assert result["total_gap"] != 0
