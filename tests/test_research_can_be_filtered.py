"""R9: `/research` 可以按提交号或器械名筛了 —— 402 条不用再翻.

2026-12-14。反馈是「用起来像数据库」。`/research` 是一张 50 行的表，没有搜索：「我想看 P010015 那份」只能一行行找。
`research_report` 有 402 条、`/research` 只显示最新的 50 条，其余等于不存在。

筛选用 `LIKE` 打在读者真会输入的两个字段上（提交号、器械名），不引入全文索引。空结果区分「没有匹配」与
「表里没有记录」——两者要说不同的话。
"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, ".")
from medradar.radar.research_pages import index_body, reports  # noqa: E402


def _ledger(root: Path, rows: list[tuple[str, str]]) -> None:
    connection = sqlite3.connect(root / "radar.db")
    connection.executescript(
        """
        CREATE TABLE research_report (
            report_id INTEGER PRIMARY KEY, subject TEXT, title TEXT,
            facts_count INTEGER, gaps_count INTEGER, evidence_count INTEGER,
            generated_at TEXT);
        """
    )
    for index, (subject, title) in enumerate(rows, start=1):
        connection.execute("INSERT INTO research_report VALUES (?,?,?,?,?,?,?)",
                           (index, subject, title, 8, 4, 6, "2026-12-11T21:56:48+00:00"))
    connection.commit()
    connection.close()


def test_the_needle_filters_on_the_submission_number(tmp_path):
    _ledger(tmp_path, [("P010015", "Medtronic INSYNC"), ("P030036", "Abbott")])
    rows = reports(tmp_path / "radar.db", needle="P010015")
    assert [row["subject"] for row in rows] == ["P010015"]


def test_the_needle_filters_on_a_word_from_the_title(tmp_path):
    _ledger(tmp_path, [("P010015", "Medtronic INSYNC"), ("P030036", "Abbott")])
    assert [row["subject"] for row in reports(tmp_path / "radar.db", needle="abbott")] == ["P030036"]


def test_an_empty_needle_returns_everything(tmp_path):
    _ledger(tmp_path, [("P010015", "a"), ("P030036", "b")])
    assert len(reports(tmp_path / "radar.db", needle="   ")) == 2


def test_the_page_shows_a_filter_box_and_says_what_it_filtered(tmp_path):
    _ledger(tmp_path, [("P010015", "Medtronic INSYNC"), ("P030036", "Abbott")])
    html = index_body(tmp_path / "radar.db", needle="P010015")
    assert 'action="/research"' in html
    assert 'name="q"' in html
    assert "筛「P010015」" in html
    assert "P010015" in html and "Abbott" not in html


def test_a_filter_with_no_match_says_there_is_no_match_not_that_the_table_is_empty(tmp_path):
    """「表里没有记录」和「你这个词没匹配」是两句话，不能说成同一句。"""
    _ledger(tmp_path, [("P010015", "Medtronic")])
    html = index_body(tmp_path / "radar.db", needle="ZZZZ")
    assert "没有匹配的研究记录" in html
    assert "表为空" not in html
