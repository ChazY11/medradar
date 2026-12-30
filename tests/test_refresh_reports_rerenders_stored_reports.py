"""Round 357 — a stored research report keeps its old section (counts only) until it is re-rendered.

Round 356 changed research._specs_section to show 示例值 and 第一条原句, but the 908 stored reports are
pre-rendered; 243 of them have specs=present and still say 「提取到 N 条规格」 alone. `research-enqueue`
dedupes on device_research|<subject>|live and returns already_queued for every done subject, so there was
no way to re-render a report that already existed. research.refresh_reports walks the latest report per
subject, rebuilds it with research_subject and writes a new report row (the page picks the latest by
generated_at; old rows stay for traceability).
"""

from __future__ import annotations

import sqlite3
import sys
import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

research = pytest.importorskip("medradar.radar.research")


def _seed(db):
    research.ensure_research_tables(db)
    conn = sqlite3.connect(db)
    rows = [
        ("device:K212301:old1", "device", "K212301", "K212301 研究记录", "2026-12-01T00:00:00+00:00", "[]", 0, 0, 0),
        ("device:K212301:old2", "device", "K212301", "K212301（人工重排）", "2026-12-10T00:00:00+00:00", "[]", 0, 0, 0),
        ("device:K000001:old1", "device", "K000001", "K000001 研究记录", "2026-12-09T00:00:00+00:00", "[]", 0, 0, 0),
    ]
    conn.executemany(
        "INSERT INTO research_report(report_id, kind, subject, title, generated_at, sections,"
        " facts_count, gaps_count, evidence_count) VALUES (?,?,?,?,?,?,?,?,?)", rows)
    conn.commit()
    conn.close()


def test_refresh_reports_rerenders_the_latest_per_subject(tmp_path, monkeypatch):
    db = tmp_path / "radar.db"
    _seed(db)
    called: list[str] = []

    def fake_subject(radar_db, reference_db, subject, *, title=""):
        called.append(subject)
        return research.ResearchRecord(
            subject=subject, title=title,
            sections=[research.Section("specs", "技术参数", "present",
                                       ["示例值：7 mm（indications）"], [], "")],
        )

    monkeypatch.setattr(research, "research_subject", fake_subject)
    stats = research.refresh_reports(db, "unused.db", limit=10)

    assert stats["candidates"] == 2
    assert stats["regenerated"] == 2
    assert sorted(called) == ["K000001", "K212301"]

    conn = sqlite3.connect(db)
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        "SELECT report_id, title, sections, facts_count FROM research_report"
        " WHERE subject='K212301' ORDER BY generated_at DESC").fetchall()
    conn.close()
    assert len(rows) == 3, "旧的两条保留，新生成一条"
    newest = rows[0]
    assert newest["title"] == "K212301（人工重排）", "沿用最新一条的标题"
    assert "示例值" in newest["sections"]
    assert newest["facts_count"] == 1


def test_refresh_reports_with_one_subject_only(tmp_path, monkeypatch):
    db = tmp_path / "radar.db"
    _seed(db)
    monkeypatch.setattr(research, "research_subject", lambda *a, **k: research.ResearchRecord(
        subject="K000001", title="t",
        sections=[research.Section("specs", "技术参数", "present", ["示例值：1 mm"], [], "")]))
    stats = research.refresh_reports(db, "unused.db", subject="K000001")
    assert stats["candidates"] == 1 and stats["regenerated"] == 1
    assert stats["items"][0]["subject"] == "K000001"


def test_refresh_reports_keeps_going_and_retains_each_failure(tmp_path, monkeypatch):
    db = tmp_path / "radar.db"
    _seed(db)

    def sometimes_fails(radar_db, reference_db, subject, *, title=""):
        if subject == "K212301":
            raise RuntimeError("simulated write failure")
        return research.ResearchRecord(
            subject=subject, title=title,
            sections=[research.Section("specs", "技术参数", "present", ["ok"], [], "")])

    monkeypatch.setattr(research, "research_subject", sometimes_fails)
    stats = research.refresh_reports(db, "unused.db", limit=10, oldest_first=True)
    assert stats["candidates"] == 2 and stats["regenerated"] == 1 and stats["failed"] == 1
    failed = [item for item in stats["items"] if item.get("error")]
    assert failed == [{"subject": "K212301", "error": "RuntimeError: simulated write failure"}]

    conn = sqlite3.connect(db)
    subjects = {row[0] for row in conn.execute("SELECT subject FROM research_report")}
    conn.close()
    assert subjects == {"K000001", "K212301"}, "成功项写入，失败项保留原始旧报告"
