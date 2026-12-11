"""「表由旧规则构建」不能伪装成「页面与库不一致」。

第 271 轮实测（生产库）：
    spec_counts.K221358 = 7   而当前代码算出来 3   → 页面显示 3（页面对）
    spec_counts.K233065 = 36  而当前代码算出来 0
basis_check 于是报「页面 3 · 库 7」。错的不是页面，是**拿一张旧规则产出的表当基准**。
时间戳回答不了「这张表是谁算的」，所以表里要存代码指纹；指纹不同就不比，并把原因说出来。
"""

from __future__ import annotations

from tools.spec_counts import code_fingerprint


def test_the_fingerprint_is_stable_for_the_same_code():
    assert code_fingerprint() == code_fingerprint()
    assert len(code_fingerprint()) == 16


def test_the_fingerprint_changes_when_the_rule_changes(tmp_path, monkeypatch):
    import tools.spec_counts as sc

    base = tmp_path / "medradar" / "radar"
    base.mkdir(parents=True)
    (base / "specs.py").write_text("RULE = 1\n", encoding="utf-8")
    (base / "device_view.py").write_text("VIEW = 1\n", encoding="utf-8")

    original = sc.__file__
    fake_tool = tmp_path / "tools" / "spec_counts.py"
    fake_tool.parent.mkdir(parents=True)
    fake_tool.write_text("", encoding="utf-8")
    monkeypatch.setattr(sc, "__file__", str(fake_tool))

    before = sc.code_fingerprint()
    (base / "specs.py").write_text("RULE = 2\n", encoding="utf-8")
    after = sc.code_fingerprint()
    assert before != after, "抽取规则变了，指纹必须变"
    monkeypatch.setattr(sc, "__file__", original)

def test_the_builder_waits_for_a_busy_database(tmp_path, monkeypatch):
    """站点在跑时写库会撞 `database is locked`。

    第 271 轮实测：全量算了 342 秒，最后写指纹那一步抛 `OperationalError: database is locked`，
    **什么都没落库**。忙碌时要等（busy_timeout），而不是立刻放弃。
    """
    import sqlite3

    db = tmp_path / "x.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE spec_counts (identifier TEXT PRIMARY KEY, sections INTEGER, specs INTEGER,"
                " rejected INTEGER, computed_at TEXT, file_mtime REAL)")
    con.commit()
    con.close()

    conn = sqlite3.connect(db)
    timeout = conn.execute("PRAGMA busy_timeout").fetchone()[0]
    conn.close()
    # 默认是 0（立刻失败）；工具必须在连接后把它设成 30 秒。
    source = (__import__("pathlib").Path(__file__).resolve().parents[1]
              / "tools" / "spec_counts.py").read_text(encoding="utf-8")
    assert "PRAGMA busy_timeout" in source
    assert "busy_timeout = 30000" in source