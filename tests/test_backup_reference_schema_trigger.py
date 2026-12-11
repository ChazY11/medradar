"""时间新鲜 ≠ 能恢复：备份该由 **schema 变化** 触发，而不是由"过了一周"触发。

第 270 轮实测（tc）：`medradar-reference-backup.timer` 正常跑过（周日 02:53），
但那一周里库新增了 9 张表（`fda_510k_page`、`fda_document` …），
于是最新备份"时间很近、读得出来、却恢复不出当前 schema"，selfcheck 直接 FAIL。
"""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools import backup_reference as br  # noqa: E402


def _make(path: Path, tables: tuple[str, ...]) -> None:
    con = sqlite3.connect(path)
    for name in tables:
        con.execute(f"CREATE TABLE {name} (id INTEGER PRIMARY KEY, v TEXT)")
    con.commit()
    con.close()


def test_schema_digest_notices_a_new_table(tmp_path):
    live = tmp_path / "live.db"
    _make(live, ("a", "b"))
    before = br.schema_digest(str(live))
    con = sqlite3.connect(live)
    con.execute("CREATE TABLE c (id INTEGER PRIMARY KEY)")
    con.commit(); con.close()
    assert br.schema_digest(str(live)) != before, "新增表必须改变指纹"


def test_if_schema_changed_skips_when_identical_and_backs_up_when_not(tmp_path):
    live = tmp_path / "live.db"
    dest = tmp_path / "backups"
    dest.mkdir()
    _make(live, ("a", "b"))

    needed, why = br.newest_schema_differs(str(live), str(dest))
    assert needed and "没有任何备份" in why

    _make(dest / "reference-20260101T000000Z.db", ("a", "b"))
    needed, why = br.newest_schema_differs(str(live), str(dest))
    assert not needed and "一致" in why

    con = sqlite3.connect(live)
    con.execute("CREATE TABLE c (id INTEGER PRIMARY KEY)")
    con.commit(); con.close()
    needed, why = br.newest_schema_differs(str(live), str(dest))
    assert needed and "schema 变了" in why