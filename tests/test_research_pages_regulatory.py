"""#790：regulatory 节无原件链接时，页面须写明函件 submission_no 并标明来源表。

第513轮修了「有 url 时主机名可核验」，但无 url 的分支只写 submission_no、
不写它来自 fda_letter_fact——读者无法判断这个编号能不能拿去 FDA 站内检索。
本测试用假 sqlite 库构造一条只有 fda_letter_fact、没有 pdf_link_check 的记录。
"""
from __future__ import annotations

import json
import sqlite3

from medradar.radar import research_pages


def _make_ledger(tmp_path):
    db = tmp_path / "radar.db"
    conn = sqlite3.connect(str(db))
    conn.executescript(
        "CREATE TABLE research_report ("
        " report_id TEXT PRIMARY KEY, task_id TEXT, kind TEXT NOT NULL,"
        " subject TEXT NOT NULL, title TEXT, generated_at TEXT NOT NULL,"
        " sections TEXT NOT NULL, facts_count INTEGER NOT NULL,"
        " gaps_count INTEGER NOT NULL, evidence_count INTEGER NOT NULL);"
    )
    sections = [{
        "id": "regulatory",
        "title": "凭什么批准",
        "status": "present",
        "facts": ["FDA 决定函 K263827 · 2024-04-17"],
        "evidence": [{"table": "fda_letter_fact", "key": "K263827"}],
        "gap": "",
    }]
    conn.execute(
        "INSERT INTO research_report VALUES (?,?,?,?,?,?,?,?,?,?)",
        ("r1", "t1", "regulatory_approval", "K263827", "某器械",
         "2026-12-13T00:00:00+00:00", json.dumps(sections), 1, 0, 1),
    )
    conn.commit()
    conn.close()
    return db


def test_regulatory_without_link_names_submission_no(tmp_path):
    db = _make_ledger(tmp_path)
    body = research_pages.detail_body(db, "K263827")
    assert body is not None
    # 无 pdf_link_check 时，页面必须写出函件 submission_no，而不是只说「本库未记录」。
    assert "K263827" in body
    # 且必须标明这个编号来自 fda_letter_fact，读者才知道它是可核验的官方陈述。
    assert "fda_letter_fact" in body or "函件" in body
    # 不得声称「原件链接见上方证据来源」——那是在指一个不存在的链接。
    assert "原件链接见上方证据来源" not in body
