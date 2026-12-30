"""Derived open questions must not be presented or counted as evidence coverage."""
from __future__ import annotations

import json
import sqlite3

from medradar.radar.research_pages import detail_body, index_body, quality_summary


def _db(tmp_path):
    path = tmp_path / "radar.db"
    con = sqlite3.connect(path)
    con.execute(
        "CREATE TABLE research_report (report_id TEXT PRIMARY KEY, task_id TEXT, kind TEXT, subject TEXT,"
        " title TEXT, generated_at TEXT, sections TEXT, facts_count INTEGER, gaps_count INTEGER, evidence_count INTEGER)")
    sections = [
        {"id": "event", "title": "事件事实", "status": "present",
         "facts": ["监管方记录了该事件"], "evidence": [{"table": "intel_event", "key": "ev_1"}]},
        {"id": "patents", "title": "专利", "status": "absent", "facts": ["专利语料不覆盖该企业"],
         "gap": "专利语料不覆盖该企业", "evidence": []},
        {"id": "open_questions", "title": "待答问题", "status": "present",
         "facts": ["1. 专利：专利语料不覆盖该企业"], "evidence": []},
    ]
    con.execute(
        "INSERT INTO research_report VALUES (?,?,?,?,?,?,?,?,?,?)",
        ("event:ev_1:2026-12-31T00:00:00+00:00", None, "event", "ev_1", "测试事件研究",
         "2026-12-31T00:00:00+00:00", json.dumps(sections, ensure_ascii=False), 1, 1, 1))
    con.commit()
    con.close()
    return path


def test_event_detail_does_not_label_derived_questions_as_evidence(tmp_path):
    html = detail_body(_db(tmp_path), "ev_1")
    assert html is not None
    assert '<h2>待答问题 <span class="tag">仍需回答</span></h2>' in html
    assert '<h2>待答问题 <span class="tag">有证据</span></h2>' not in html
    assert '<h2>事件事实 <span class="tag">有证据</span></h2>' in html


def test_quality_coverage_excludes_derived_questions(tmp_path):
    db = _db(tmp_path)
    summary = quality_summary(db)
    assert summary["records"] == 1
    assert [section["id"] for section in summary["sections"]] == ["event", "patents"]
    assert summary["evidence_total"] == 1
    html = index_body(db, kind="event")
    coverage_line = html[html.index("各节有证据比例"):html.index("平均每份事实")]
    assert "事件事实 100%" in coverage_line
    assert "专利 0%" in coverage_line
    assert "待答问题" not in coverage_line
