"""refresh_fts 的顶层 in_sync：只有 ok 且 total_gap==0 才算同步。

stall_audit 用 `gap` 判断「已同步」而不是「停了」。若 in_sync 退化成只看 ok，
一张有缺口的半索引会被报成已同步，下游就会把「没干活」读成「没活干」。
"""

from __future__ import annotations

import sqlite3

import tools.refresh_fts as refresh_fts


def _make_db(path, *, extra_row: bool = False):
    connection = sqlite3.connect(path)
    connection.execute("CREATE TABLE udi_device (rowid INTEGER PRIMARY KEY, version_or_model TEXT, brand_name TEXT)")
    connection.execute("CREATE VIRTUAL TABLE udi_model_fts USING fts5(version_or_model)")
    connection.execute("CREATE VIRTUAL TABLE udi_brand_fts USING fts5(brand_name)")
    connection.execute("INSERT INTO udi_device(rowid, version_or_model, brand_name) VALUES (1, 'M1', 'B1')")
    connection.execute("INSERT INTO udi_device(rowid, version_or_model, brand_name) VALUES (2, 'M2', 'B2')")
    if extra_row:
        # 索引里多出一行：udi_device 里没有 rowid 3，模拟被删/重建后的陈旧条目。
        connection.execute("INSERT INTO udi_model_fts(rowid, version_or_model) VALUES (3, 'GHOST')")
    connection.commit()
    connection.close()


def test_in_sync_true_when_no_gap(tmp_path):
    db = tmp_path / "ok.db"
    _make_db(db)
    result = refresh_fts.refresh(str(db))
    assert result["ok"] is True
    assert result["total_gap"] == 0
    assert result["in_sync"] is True


def test_in_sync_false_when_gap(tmp_path):
    db = tmp_path / "gap.db"
    _make_db(db, extra_row=True)
    result = refresh_fts.refresh(str(db))
    assert result["ok"] is False
    assert result["total_gap"] != 0
    assert result["in_sync"] is False
