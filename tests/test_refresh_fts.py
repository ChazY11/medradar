"""refresh_fts 的 in_sync 是 stall_audit 判断「已同步 vs 停了」的唯一依据。

第 283 轮实测：udi_model_fts rows == expected == 5,258,131，索引完好，
`indexed: 0` 是正确答案。stall_audit 靠 counts 里的 `gap` 为 0 才不把它判成停摆。
若 in_sync 被改成只看 ok、或 gap 符号被弄反，停摆误报会静默回归。
"""

from __future__ import annotations

import sqlite3

from tools.refresh_fts import refresh


def _make_db(path, *, model_rows: int, brand_rows: int) -> None:
    connection = sqlite3.connect(path)
    try:
        connection.execute("CREATE TABLE udi_device (rowid INTEGER PRIMARY KEY, version_or_model TEXT, brand_name TEXT)")
        connection.execute("CREATE VIRTUAL TABLE udi_model_fts USING fts5(version_or_model)")
        connection.execute("CREATE VIRTUAL TABLE udi_brand_fts USING fts5(brand_name)")
        for i in range(1, model_rows + 1):
            connection.execute(
                "INSERT INTO udi_device(rowid, version_or_model, brand_name) VALUES (?, ?, ?)",
                (i, f"MODEL-{i}", f"BRAND-{i}"),
            )
        connection.commit()
    finally:
        connection.close()


def test_in_sync_true_when_rows_equal_expected(tmp_path):
    """rows == expected 时 in_sync 必须为 True，total_gap 为 0。

    这是「已同步」的正确答案：stall_audit 读到 gap 0 就不判停摆。
    若 in_sync 被改成只看 ok，或 gap 计算被改，这里会红。"""
    db = tmp_path / "ref.db"
    _make_db(db, model_rows=3, brand_rows=3)

    result = refresh(str(db))

    assert result["ok"] is True
    assert result["total_gap"] == 0
    assert result["in_sync"] is True
    for entry in result["tables"].values():
        assert entry["rows"] == entry["expected"]
        assert "gap" not in entry


def test_in_sync_false_when_a_table_has_a_gap(tmp_path):
    """任一表 rows != expected 时 in_sync 必须为 False，且 gap 非 0。

    索引缺行意味着页面会对一条在册的器械说「注册表里没有」——
    这正是本产品要避免的假话。in_sync 必须把这种状态报成不同步。"""
    db = tmp_path / "ref.db"
    _make_db(db, model_rows=3, brand_rows=3)
    # 先建好索引，再往 udi_device 里加一行——索引就落后了。
    refresh(str(db))
    connection = sqlite3.connect(db)
    try:
        connection.execute(
            "INSERT INTO udi_device(rowid, version_or_model, brand_name) VALUES (?, ?, ?)",
            (99, "MODEL-99", "BRAND-99"),
        )
        connection.commit()
    finally:
        connection.close()

    result = refresh(str(db))

    # 这次 refresh 会把新行补进去，所以同步后仍应 in_sync。
    assert result["in_sync"] is True

    # 人为制造 gap：删掉索引里的一行，再跑一次（refresh 只补 rowid 更大的，不会补回被删的）。
    connection = sqlite3.connect(db)
    try:
        connection.execute("DELETE FROM udi_model_fts WHERE rowid = 1")
        connection.commit()
    finally:
        connection.close()

    result = refresh(str(db))

    assert result["ok"] is False
    assert result["total_gap"] != 0
    assert result["in_sync"] is False
    assert result["tables"]["udi_model_fts"]["gap"] == 1
