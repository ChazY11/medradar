"""refresh_fts 的 in_sync 是 stall_audit 判断「已同步而非停摆」的依据。

第 283 轮实测：udi_model_fts rows == expected == 5,258,131，0 新增是正确答案，
stall_audit 靠 gap==0 把它从停摆名单里摘出来。若 in_sync 的判据被改
（漏掉 ok、或把 gap 符号弄反），完好的索引会被报成停摆。
"""

from __future__ import annotations

import sqlite3

from tools.refresh_fts import refresh


def _make_db(path, *, extra_index_row: bool = False) -> None:
    connection = sqlite3.connect(path)
    try:
        connection.execute("CREATE TABLE udi_device (rowid INTEGER PRIMARY KEY, version_or_model TEXT, brand_name TEXT)")
        connection.execute("CREATE VIRTUAL TABLE udi_model_fts USING fts5(version_or_model)")
        connection.execute("CREATE VIRTUAL TABLE udi_brand_fts USING fts5(brand_name)")
        connection.execute("INSERT INTO udi_device(rowid, version_or_model, brand_name) VALUES (1, 'M1', 'B1')")
        connection.execute("INSERT INTO udi_device(rowid, version_or_model, brand_name) VALUES (2, 'M2', 'B2')")
        if extra_index_row:
            # 索引里多出一条设备已不存在的行：rows > expected，gap 为负。
            connection.execute("INSERT INTO udi_model_fts(rowid, version_or_model) VALUES (99, 'GHOST')")
        connection.commit()
    finally:
        connection.close()


def test_in_sync_true_when_rows_match_expected(tmp_path):
    db = tmp_path / "ok.db"
    _make_db(db)
    result = refresh(str(db))
    assert result["ok"] is True
    assert result["total_gap"] == 0
    assert result["in_sync"] is True


def test_in_sync_false_when_index_holds_a_ghost_row(tmp_path):
    db = tmp_path / "ghost.db"
    _make_db(db, extra_index_row=True)
    result = refresh(str(db))
    # 索引里多出一条已不存在的设备：rows > expected，gap 为负，ok 必须为 False。
    assert result["ok"] is False
    assert result["total_gap"] != 0
    assert result["in_sync"] is False
