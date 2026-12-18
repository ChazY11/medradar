"""PROMETHEUS Round 19: duplicate SEC-accession events are researched once, keeping the earliest row."""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

from medradar.radar.research_tasks import candidates

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "ops"))
from retire_duplicate_event_research import duplicate_losers, retire  # noqa: E402


def _seed_events(con):
    con.execute("CREATE TABLE intel_event (event_id TEXT, event_type TEXT, title TEXT, summary TEXT, event_date TEXT,"
                " first_detected_at TEXT, importance REAL, confidence REAL, entities_json TEXT, evidence_json TEXT,"
                " source_id TEXT, extra_json TEXT)")
    rows = [
        ("ev_early", "investment", "Zimmer Biomet early", "", "2026-11-12", "2026-12-06T06:57:53+00:00", 0.7, 0.8,
         json.dumps([{"name": "Zimmer Biomet", "role": "subject"}]), "[]", "sec_edgar",
         json.dumps({"accession": "ACC-1", "counterparty": "Barclays Bank PLC"})),
        ("ev_late", "investment", "Zimmer Biomet late", "", "2026-11-12", "2026-12-11T22:52:46+00:00", 0.7, 0.8,
         json.dumps([{"name": "Zimmer Biomet", "role": "subject"}]), "[]", "sec_edgar",
         json.dumps({"accession": "ACC-1", "counterparty": "Barclays"})),
    ]
    con.executemany("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", rows)


def _db(tmp_path):
    path = tmp_path / "radar.db"
    con = sqlite3.connect(path)
    _seed_events(con)
    con.execute("CREATE TABLE research_report (report_id TEXT, kind TEXT, subject TEXT, title TEXT, generated_at TEXT,"
                " sections TEXT, facts_count INTEGER, gaps_count INTEGER, evidence_count INTEGER)")
    con.execute("CREATE TABLE research_task (task_id TEXT, kind TEXT, subject TEXT, state TEXT)")
    con.executemany("INSERT INTO research_report VALUES (?,?,?,?,?,?,?,?,?)", [
        ("r1", "event", "ev_early", "early", "2026-12-17T00:00:00+00:00", "[]", 1, 0, 1),
        ("r2", "event", "ev_late", "late", "2026-12-17T00:00:00+00:00", "[]", 1, 0, 1),
    ])
    con.executemany("INSERT INTO research_task VALUES (?,?,?,?)", [
        ("t1", "event_research", "ev_early", "DONE"),
        ("t2", "event_research", "ev_late", "DONE"),
    ])
    con.commit()
    con.close()
    return path


def test_candidates_keep_earliest_event_for_duplicate_accession(tmp_path):
    db = _db(tmp_path)
    found = candidates(db, limit=50, since_days=90, include_strategic=True)
    subjects = [c["subject"] for c in found]
    assert "ev_early" in subjects and "ev_late" not in subjects


def test_retire_duplicate_research_keeps_intel_event_and_backs_up_deleted_rows(tmp_path):
    db = _db(tmp_path)
    losers = duplicate_losers(str(db))
    assert [row["subject"] for row in losers] == ["ev_late"]
    assert losers[0]["canonical"] == "ev_early"
    stats = retire(str(db), str(tmp_path / "backups"), apply=True)
    assert stats["applied"] is True and stats["reports_deleted"] == 1 and stats["tasks_deleted"] == 1
    assert Path(stats["backup"]).is_file() and "ev_late" in Path(stats["backup"]).read_text(encoding="utf-8")
    con = sqlite3.connect(db)
    assert con.execute("SELECT count(*) FROM intel_event WHERE event_id IN ('ev_early','ev_late')").fetchone()[0] == 2
    assert con.execute("SELECT count(*) FROM research_report WHERE subject='ev_late'").fetchone()[0] == 0
    assert con.execute("SELECT count(*) FROM research_task WHERE subject='ev_late'").fetchone()[0] == 0
    con.close()



def test_statistics_counts_a_duplicate_accession_row_apart(tmp_path):
    """The audit readout must count the same population the queue takes.

    `candidates(include_strategic=True)` researches only the earliest event per
    `(source_id, accession)`. On the two-row fixture that is one candidate, so `statistics`
    must report `strategic: 1` and put the second extraction in `duplicate_accession` rather
    than claiming research work the queue will never take.
    """
    from medradar.radar.research_tasks import statistics

    db = _db(tmp_path)
    found = candidates(db, limit=50, since_days=90, include_strategic=True)
    stats = statistics(db, since_days=90)
    assert [c["subject"] for c in found] == ["ev_early"]
    assert stats["events"] == 2, stats
    assert stats["with_subject"] == 0, stats
    assert stats["strategic"] == 1, stats
    assert stats["duplicate_accession"] == 1, stats
    assert stats["no_subject"] == 1, stats
    assert stats["researchable_rate"] == 0.5, stats


def test_research_audit_names_the_duplicate_extraction_rows(tmp_path, capsys):
    from types import SimpleNamespace

    from medradar.radar.cli import cmd_research_audit

    from medradar.radar import research_queue

    path = tmp_path / "radar.db"
    research_queue.connect(str(path)).close()  # the real queue schema, which has `priority`
    con = sqlite3.connect(path)
    _seed_events(con)
    con.commit()
    con.close()
    code = cmd_research_audit(SimpleNamespace(data_dir=str(tmp_path), days=90, json=False))
    out = capsys.readouterr().out
    assert code == 0
    assert "1 条是同一份披露的重复抽取行" in out, out
    assert "可研究合计 1 条" in out, out
