"""守住 tools/refresh_fts.py 的 in_sync：gap 双向都算不同步。

第 283 轮注释说 `indexed: 0` 在同步完成时是正确答案，靠的就是 `in_sync` 与带符号的 `total_gap`。
这里用假连接注入 rows/expected 差异，验证：
* rows == expected 两表 -> in_sync True, total_gap 0；
* 索引缺行（rows < expected）-> gap 为正, in_sync False；
* 索引有陈旧行（rows > expected）-> gap 为负, in_sync False。
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import refresh_fts  # noqa: E402


class _FakeCursor:
    def __init__(self, rowcount: int = 0) -> None:
        self.rowcount = rowcount


class _FakeConnection:
    """只回答 refresh() 会问的那几条 SQL，其余按表名给固定数。"""

    def __init__(self, *, device_rows: int, per_table: dict[str, dict[str, int]]) -> None:
        self._device_rows = device_rows
        self._per_table = per_table
        self._last_table = ""

    def execute(self, sql: str, params=None):  # noqa: ANN001 - 模拟 sqlite3.Connection.execute
        text = " ".join(sql.split())
        if text.startswith("PRAGMA"):
            return _FakeCursor()
        if text.startswith("SELECT COUNT(*) FROM udi_device"):
            return _Row((self._device_rows,))
        for table, spec in self._per_table.items():
            if table in text:
                self._last_table = table
                if text.startswith("SELECT COALESCE(MAX(rowid)"):
                    return _Row((spec.get("max_rowid", 0),))
                if text.startswith("SELECT COUNT(*) FROM"):
                    return _Row((spec["rows"],))
                if text.startswith("SELECT COUNT(*) FROM udi_device WHERE"):
                    return _Row((spec["expected"],))
                if text.startswith("INSERT INTO"):
                    return _FakeCursor(rowcount=0)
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


def _run(monkeypatch, per_table):  # noqa: ANN001
    fake = _FakeConnection(device_rows=100, per_table=per_table)
    monkeypatch.setattr(refresh_fts.sqlite3, "connect", lambda *a, **k: fake)
    return refresh_fts.refresh("ignored.db")


def test_in_sync_when_rows_equal_expected(monkeypatch):
    out = _run(monkeypatch, {
        "udi_model_fts": {"rows": 72, "expected": 72, "max_rowid": 100},
        "udi_brand_fts": {"rows": 100, "expected": 100, "max_rowid": 100},
    })
    assert out["ok"] is True
    assert out["total_gap"] == 0
    assert out["in_sync"] is True


def test_missing_rows_is_not_in_sync(monkeypatch):
    out = _run(monkeypatch, {
        "udi_model_fts": {"rows": 70, "expected": 72, "max_rowid": 100},
        "udi_brand_fts": {"rows": 100, "expected": 100, "max_rowid": 100},
    })
    assert out["tables"]["udi_model_fts"]["gap"] == 2
    assert out["total_gap"] == 2
    assert out["in_sync"] is False


def test_stale_rows_is_not_in_sync(monkeypatch):
    out = _run(monkeypatch, {
        "udi_model_fts": {"rows": 72, "expected": 72, "max_rowid": 100},
        "udi_brand_fts": {"rows": 103, "expected": 100, "max_rowid": 100},
    })
    assert out["tables"]["udi_brand_fts"]["gap"] == -3
    assert out["total_gap"] == -3
    assert out["in_sync"] is False
