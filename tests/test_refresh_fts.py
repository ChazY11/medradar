"""refresh_fts 的 in_sync 必须双向守住：缺行与陈旧行都算不同步。

`gap` 是带符号的：负 = 索引里有已删除的行（可搜到不存在的器械），
正 = 索引缺行（对存在的行说「注册表里没有」）。两种都是假话，
所以 in_sync 只在 total_gap == 0 且 ok 时为真。
"""

from __future__ import annotations

import sqlite3

import tools.refresh_fts as refresh_fts


class _FakeCursor:
    def __init__(self, rowcount: int = 0) -> None:
        self.rowcount = rowcount


class _FakeConnection:
    """只回答 refresh() 会问的那几个 COUNT/MAX 查询。"""

    def __init__(self, counts: dict[str, int]) -> None:
        self.counts = counts

    def execute(self, sql: str, params=()):  # noqa: ANN001 - 模拟 sqlite3.Connection
        text = " ".join(sql.split())
        if text.startswith("PRAGMA"):
            return _FakeCursor()
        if text.startswith("INSERT"):
            return _FakeCursor(0)
        if text.startswith("DELETE"):
            return _FakeCursor()
        if "MAX(rowid)" in text:
            return _FakeCursor()
        if text.startswith("SELECT COUNT(*) FROM udi_device WHERE"):
            # expected：非空列的行数
            return _Row((self.counts["expected"],))
        if text.startswith("SELECT COUNT(*) FROM udi_device"):
            return _Row((self.counts["udi_device"],))
        if text.startswith("SELECT COUNT(*) FROM"):
            # 索引表自身的行数
            return _Row((self.counts["rows"],))
        raise AssertionError(f"unexpected SQL: {text}")

    def commit(self) -> None:
        pass

    def close(self) -> None:
        pass


class _Row:
    def __init__(self, values) -> None:  # noqa: ANN001
        self._values = values

    def fetchone(self):
        return self._values


def _run(monkeypatch, *, rows: int, expected: int) -> dict:
    counts = {"rows": rows, "expected": expected, "udi_device": expected}
    monkeypatch.setattr(refresh_fts.sqlite3, "connect", lambda *a, **k: _FakeConnection(counts))
    return refresh_fts.refresh("ignored.db")


def test_in_sync_when_rows_match_expected(monkeypatch):
    out = _run(monkeypatch, rows=100, expected=100)
    assert out["ok"] is True
    assert out["total_gap"] == 0
    assert out["in_sync"] is True


def test_missing_rows_are_not_in_sync(monkeypatch):
    # 索引缺行：正 gap，页面会对存在的行说「注册表里没有」
    out = _run(monkeypatch, rows=90, expected=100)
    assert out["total_gap"] == 10
    assert out["in_sync"] is False


def test_stale_rows_are_not_in_sync(monkeypatch):
    # 索引有陈旧行：负 gap，可搜到已删除的器械
    out = _run(monkeypatch, rows=110, expected=100)
    assert out["total_gap"] == -10
    assert out["in_sync"] is False
