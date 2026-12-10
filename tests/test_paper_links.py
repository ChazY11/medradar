"""标题级论文链接：只有 title 一级、0 就是 0、级别不许合并计数。

ENG-237 的教训写在这里：这个能力本来想直接塞进 1,400 行的 `device_view.py`，两次都把
`paper_history` 改坏（一次把模块级函数插进函数体，一次挤掉 `if` 分支，直接 SyntaxError）。
做成独立模块后，它能单独测、单独上线，再由 `device_view` 引用——顺序反过来就是在脆弱文件上做实验。
"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from medradar.radar import device_view, paper_links  # noqa: E402

SCHEMA = """
CREATE TABLE paper_device_link (
    brand TEXT, company TEXT, paper_id TEXT, pmid TEXT, title TEXT, year TEXT,
    match_level TEXT, source TEXT, query TEXT, fetched_at TEXT,
    PRIMARY KEY (brand, paper_id, match_level)
);
"""


def _seed(path: Path) -> None:
    connection = sqlite3.connect(path)
    connection.executescript(SCHEMA)
    rows = [
        ("WATCHMAN", "Boston Scientific", "43050804", "43050804",
         "Outcomes Among Patients Receiving Watchman LAAO vs Antiplatelet Therapy", "2026", "title"),
        ("WATCHMAN", "Boston Scientific", "42582805", "42582805",
         "Early device-related thrombosis after WATCHMAN FLX Pro implantation", "2026", "title"),
        ("WATCHMAN", "Boston Scientific", "11111111", "11111111",
         "Left atrial appendage occlusion in general", "2025", "abstract"),
    ]
    for brand, company, paper_id, pmid, title, year, level in rows:
        connection.execute(
            "INSERT INTO paper_device_link VALUES (?,?,?,?,?,?,?,'europepmc','q','now')",
            (brand, company, paper_id, pmid, title, year, level))
    connection.commit()
    connection.close()


def test_only_title_level_comes_back(tmp_path):
    db = tmp_path / "ref.db"
    _seed(db)
    rows = paper_links.links_for(str(db), "WATCHMAN")
    assert len(rows) == 2, rows
    assert {row["match_level"] for row in rows} == {"title"}, "摘要级不许混进来"


def test_a_brand_with_no_links_returns_empty_not_a_placeholder(tmp_path):
    db = tmp_path / "ref.db"
    _seed(db)
    assert paper_links.links_for(str(db), "VIVID") == []


def test_an_empty_brand_short_circuits(tmp_path):
    db = tmp_path / "ref.db"
    _seed(db)
    assert paper_links.links_for(str(db), "  ") == []


def test_counts_keep_levels_apart(tmp_path):
    db = tmp_path / "ref.db"
    _seed(db)
    counts = paper_links.counts_by_level(str(db))
    assert counts == {"title": 2, "abstract": 1}, "级别必须分开计数，不能合并成一个总数"


def test_titles_and_years_are_real_fields(tmp_path):
    db = tmp_path / "ref.db"
    _seed(db)
    row = paper_links.links_for(str(db), "watchman", limit=1)[0]
    assert row["year"] and row["title"].startswith("Early") or "Watchman" in row["title"]
    assert row["pmid"], "没有 PMID 的条目读者打不开原文"


def test_paper_history_carries_title_level_direct_research(tmp_path):
    """ENG-238：标题级直接研究要出现在 paper_history 里，且与全文提及分开。

    这条测试是**先写、后接线**的：接线前 `direct` 字段不存在，测试失败；
    接线后能拿到 `paper_device_link` 里 match_level='title' 的条目。
    """
    db = tmp_path / "ref.db"
    connection = sqlite3.connect(db)
    connection.executescript(
        "CREATE TABLE paper_device_link (brand TEXT, company TEXT, paper_id TEXT, pmid TEXT,"
        " title TEXT, year TEXT, match_level TEXT, source TEXT, query TEXT, fetched_at TEXT);"
        "INSERT INTO paper_device_link VALUES"
        " ('WATCHMAN','Boston Scientific','43050804','43050804',"
        "  'Watchman LAAO outcomes','2026','title','europepmc','q','now'),"
        " ('WATCHMAN','Boston Scientific','99999999','99999999',"
        "  'Left atrial appendage occlusion','2025','abstract','europepmc','q','now');")
    connection.commit()
    connection.close()

    class _Ref:
        brand_name = "WATCHMAN"

    class _Reference:
        path = str(db)

    rows = device_view._title_paper_links(_Reference(), _Ref(), limit=5)
    assert len(rows) == 1, rows
    assert rows[0]["match_level"] == "title", "摘要级不许混进来"
    assert rows[0]["year"] == "2026"


def test_paper_history_survives_a_reference_without_a_path():
    class _Ref:
        brand_name = "WATCHMAN"

    class _Opaque:
        pass

    assert device_view._title_paper_links(_Opaque(), _Ref()) == []


def test_to_dict_exposes_direct_separately_from_mentions():
    """页面要分开显示：direct（标题级）与 recent（全文提及）不能合并成一个数。"""
    history = device_view.PaperHistory(
        available=True, papers=12, direct=[{"year": "2026", "paper_id": "1", "title": "t"}])
    payload = history.to_dict()
    assert payload["direct"] and payload["direct_level"] == "title"
    assert payload["papers"] == 12, "全文提及的计数不能被 direct 覆盖"
