"""#827：regulatory 节有函件事实、无原件链接时，页面必须写出提交号。

守卫的是 research_pages.detail_body 的 regulatory 分支：evidence 里只有
fda_letter_fact、没有 pdf_link_check 时，读者应看到可拿去 FDA 站内检索的编号，
而不是一句「本库未记录」。
"""

from __future__ import annotations

import json
import sqlite3

from medradar.radar import research_pages
from medradar.radar.research import ensure_research_tables


def _make_ledger(tmp_path, sections):
    db = tmp_path / "radar.db"
    ensure_research_tables(db)
    connection = sqlite3.connect(str(db))
    try:
        connection.execute(
            "INSERT INTO research_report (report_id, task_id, kind, subject, title,"
            " generated_at, sections, facts_count, gaps_count, evidence_count)"
            " VALUES (?,?,?,?,?,?,?,?,?,?)",
            ("r1", "t1", "regulatory_approval", "K263827", "TREO",
             "2026-12-13T00:00:00+00:00", json.dumps(sections), 1, 0, 1))
        connection.commit()
    finally:
        connection.close()
    return db


def test_regulatory_section_without_link_prints_submission_number(tmp_path):
    sections = [{
        "id": "regulatory",
        "title": "监管",
        "status": "present",
        "facts": ["FDA 函件：批准"],
        "evidence": [{"table": "fda_letter_fact", "key": "K263827"}],
        "gap": "",
    }]
    db = _make_ledger(tmp_path, sections)
    body = research_pages.detail_body(db, "K263827")
    assert body is not None
    assert "K263827" in body
    # 不能只写「本库未记录」而不给编号
    assert "本库未记录" not in body or "K263827" in body


def test_regulatory_section_without_evidence_says_so(tmp_path):
    sections = [{
        "id": "regulatory",
        "title": "监管",
        "status": "unknown",
        "facts": [],
        "evidence": [],
        "gap": "未找到函件",
    }]
    db = _make_ledger(tmp_path, sections)
    body = research_pages.detail_body(db, "K263827")
    assert body is not None
    assert "未找到函件" in body
