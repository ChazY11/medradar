import sqlite3

from tools.refresh_fts import refresh


def _make_db(path, *, model_rows, brand_rows, model_null=0):
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE udi_device (rowid INTEGER PRIMARY KEY, version_or_model TEXT, brand_name TEXT)")
    for i in range(1, model_rows + 1):
        model = None if i <= model_null else f"M{i}"
        brand = f"B{i}" if i <= brand_rows else None
        conn.execute("INSERT INTO udi_device(rowid, version_or_model, brand_name) VALUES (?,?,?)", (i, model, brand))
    for table, column in (("udi_model_fts", "version_or_model"), ("udi_brand_fts", "brand_name")):
        conn.execute(f"CREATE VIRTUAL TABLE {table} USING fts5({column}, tokenize='trigram')")
    conn.commit()
    conn.close()


def test_in_sync_true_when_rows_match_expected(tmp_path):
    db = tmp_path / "ok.db"
    _make_db(db, model_rows=5, brand_rows=5, model_null=1)
    result = refresh(str(db))
    assert result["ok"] is True
    assert result["total_gap"] == 0
    assert result["in_sync"] is True


def test_in_sync_false_when_a_table_has_gap(tmp_path):
    db = tmp_path / "gap.db"
    _make_db(db, model_rows=5, brand_rows=5)
    # 先建好索引，再删掉索引里的一行，制造 rows < expected 的缺口。
    refresh(str(db))
    conn = sqlite3.connect(db)
    conn.execute("DELETE FROM udi_model_fts WHERE rowid = 3")
    conn.commit()
    conn.close()
    result = refresh(str(db))
    assert result["ok"] is False
    assert result["total_gap"] > 0
    assert result["in_sync"] is False
