"""R41: /research 列表说清「一共有多少份」并支持分页.

生产 research_report 有 1,720 行 / 402 个 subject（按提交号去重后 402 份），
但列表永远只渲染最新 50 条、一句也不说还有 352 份 —— 读者会以为库里就这 50 份。
"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, ".")
from medradar.radar.research_pages import count, index_body, reports  # noqa: E402


def _ledger(root: Path, subjects: list[str]) -> None:
    connection = sqlite3.connect(root / "radar.db")
    connection.executescript(
        """
        CREATE TABLE research_report (
            report_id INTEGER PRIMARY KEY, subject TEXT, title TEXT,
            facts_count INTEGER, gaps_count INTEGER, evidence_count INTEGER,
            generated_at TEXT);
        """
    )
    for index, subject in enumerate(subjects, start=1):
        connection.execute("INSERT INTO research_report VALUES (?,?,?,?,?,?,?)",
                           (index, subject, f"title {index}", 8, 4, 6,
                            f"2026-12-11T21:56:{index:02d}+00:00"))
    connection.commit()
    connection.close()


def test_the_list_says_how_many_records_there_are_in_total(tmp_path):
    _ledger(tmp_path, ["P010015", "P030036", "P040099"])
    html = index_body(tmp_path / "radar.db", limit=2)
    assert "共有 <b>3</b> 份研究记录" in html
    assert "第 1–2 条，共 3 份" in html
    assert "下一页" in html


def test_the_second_page_walks_forward_and_never_repeats_the_first(tmp_path):
    _ledger(tmp_path, ["A1", "B2", "C3"])
    first = reports(tmp_path / "radar.db", limit=2, offset=0)
    second = reports(tmp_path / "radar.db", limit=2, offset=2)
    assert len(first) == 2 and len(second) == 1
    assert not ({row["subject"] for row in first} & {row["subject"] for row in second})
    html = index_body(tmp_path / "radar.db", limit=2, offset=2)
    assert "上一页" in html
    assert "第 3–3 条，共 3 份" in html


def test_count_follows_the_same_filter_as_the_list(tmp_path):
    _ledger(tmp_path, ["P010015", "P030036"])
    assert count(tmp_path / "radar.db") == 2
    assert count(tmp_path / "radar.db", needle="P010015") == 1
