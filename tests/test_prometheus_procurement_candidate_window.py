"""PROMETHEUS Round 63: historical procurement awards discovered recently enter event research via discovery date."""
from __future__ import annotations

import json
import sqlite3

from medradar.radar.research_tasks import candidates, statistics


def _db(tmp_path):
    db = tmp_path / "radar.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE intel_event (event_id TEXT, event_type TEXT, title TEXT, summary TEXT, status TEXT,"
                " event_date TEXT, source_published_at TEXT, first_detected_at TEXT, importance REAL, confidence REAL,"
                " source_id TEXT, entities_json TEXT, evidence_json TEXT, extra_json TEXT, updated_at TEXT)")
    con.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("ev_proc", "procurement_award", "PHILIPS NORTH AMERICA LLC 获得 Department of Veterans Affairs 的采购合同 $548,807", "", "announced",
                 "2022-05-01", "2022-05-01", "2026-12-17T16:14:47+00:00", 0.5, 0.8, "usaspending_procurement",
                 json.dumps([{"name": "PHILIPS NORTH AMERICA LLC", "role": "supplier"}]), "[]",
                 json.dumps({"contract_value": 548807.35, "company_key": "philips"}), "2026-12-17"))
    con.commit()
    con.close()
    return db


def test_recently_discovered_historical_procurement_is_a_candidate(tmp_path):
    db = _db(tmp_path)
    rows = candidates(db, limit=20, since_days=90, include_strategic=True)
    assert [(r["subject"], r["kind"]) for r in rows] == [("ev_proc", "event_research")]


def test_recently_discovered_old_recall_is_a_candidate(tmp_path):
    db = _db(tmp_path)
    con = sqlite3.connect(db)
    con.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("ev_recall", "safety_event", "ALM ORTHO INC 召回 ALM Ortho 骨锚植入物（Z-0680-2027）", "", "announced",
                 "2026-08-03", "2026-08-03", "2026-12-18T12:13:46+00:00", 0.7, 0.8, "openfda_recall",
                 json.dumps([{"name": "ALM ORTHO INC", "role": "manufacturer"}]), "[]", "{}", "2026-12-18"))
    con.commit(); con.close()
    rows = candidates(db, limit=20, since_days=90, include_strategic=True)
    assert ("ev_recall", "event_research") in [(r["subject"], r["kind"]) for r in rows]


def test_old_investment_date_still_excluded(tmp_path):
    db = _db(tmp_path)
    con = sqlite3.connect(db)
    con.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("ev_old_inv", "investment", "UNIVERSITY 获 NIH 资助", "", "announced",
                 "2026-06-01", "2026-06-01", "2026-12-18T12:00:00+00:00", 0.5, 0.8, "nih_reporter",
                 json.dumps([{"name": "UNIVERSITY", "role": "recipient"}]), "[]", "{}", "2026-12-18"))
    con.commit(); con.close()
    rows = candidates(db, limit=20, since_days=90, include_strategic=True)
    assert "ev_old_inv" not in [r["subject"] for r in rows]


def test_recently_discovered_old_acquisition_is_a_candidate(tmp_path):
    db = _db(tmp_path)
    con = sqlite3.connect(db)
    con.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("ev_acq", "acquisition", "Boston Scientific 完成收购 100% Scivita Medical", "", "announced",
                 "2026-08-24", "2026-08-24", "2026-12-18T12:00:00+00:00", 0.75, 0.8, "sec_edgar",
                 json.dumps([{"name": "Boston Scientific", "role": "acquirer"}]), "[]", "{}", "2026-12-18"))
    con.commit(); con.close()
    rows = candidates(db, limit=20, since_days=90, include_strategic=True)
    assert ("ev_acq", "event_research") in [(r["subject"], r["kind"]) for r in rows]


def test_statistics_windows_like_candidates(tmp_path):
    """The queue's readout must not deny the population the queue itself consumes.

    A recall initiated in January and first detected on 2026-12-18 is a candidate in a 90-day
    window (discovery date). `statistics` used to window every kind on `event_date`, so it
    reported `events: 0` on the same fixture while `candidates` returned the subject.
    """
    db = _db(tmp_path)
    con = sqlite3.connect(db)
    con.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("ev_recall", "safety_event", "ALM ORTHO INC 召回 ALM Ortho 骨锚植入物（Z-0680-2027）", "", "announced",
                 "2026-01-15", "2026-01-15", "2026-12-18T12:13:46+00:00", 0.7, 0.8, "openfda_recall",
                 json.dumps([{"name": "ALM ORTHO INC", "role": "manufacturer"}]), "[]", "{}", "2026-12-18"))
    con.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("ev_old_inv", "investment", "UNIVERSITY 获 NIH 资助", "", "announced",
                 "2026-06-01", "2026-06-01", "2026-12-18T12:00:00+00:00", 0.5, 0.8, "nih_reporter",
                 json.dumps([{"name": "UNIVERSITY", "role": "recipient"}]), "[]", "{}", "2026-12-18"))
    con.commit(); con.close()
    rows = candidates(db, limit=20, since_days=90, include_strategic=True)
    stats = statistics(db, since_days=90)
    assert "ev_recall" in [r["subject"] for r in rows]
    # the recall (discovered 2026-12-18) and the procurement award from _db (discovered 2026-12-17)
    # are both in the 90-day window; the old NIH award (event_date 2026-06-01) is not, in either view
    assert "ev_old_inv" not in [r["subject"] for r in rows]
    assert stats["events"] == 2, stats
    assert stats["with_subject"] == 0, stats
