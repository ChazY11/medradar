"""Phase III audit 009: safe canonical merge retargets research refs before deleting losers."""
from __future__ import annotations
import json, sqlite3
import sys
import pytest
from medradar.intelligence.events import dedupe
from medradar.intelligence.events.dedupe import apply_plan, plan
from medradar.intelligence.events.schema import canonical_event_id
from tools.ops.merge_canonical_event_duplicates import main as merge_main

def _fixture(path):
    con = sqlite3.connect(path)
    con.executescript("""
      CREATE TABLE intel_event(event_id TEXT PRIMARY KEY, source_id TEXT, title TEXT, first_detected_at TEXT, last_verified_at TEXT, confidence REAL, importance REAL, extra_json TEXT, evidence_json TEXT, canonical_event_id TEXT, content_signature TEXT);
      CREATE TABLE research_task(task_id TEXT PRIMARY KEY, dedupe_key TEXT UNIQUE, subject TEXT, updated_at TEXT);
      CREATE TABLE research_report(report_id TEXT PRIMARY KEY, task_id TEXT, subject TEXT);
    """)
    def event(eid, src, title, first, canonical, extra, evid):
        con.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?)", (eid,src,title,first,first,0.9,0.7,json.dumps(extra,ensure_ascii=False),json.dumps(evid),canonical,"sig"))
    # MHRA legacy duplicates: no stored canonical, same official notice id.
    event("ev_old","mhra_fsn","英国 MHRA · Alinity m","2026-12-15T10:00:00+00:00",None,{"notice_id":"41796131"},[{"url":"https://a/one"}])
    event("ev_new","mhra_fsn","英国 MHRA · Alinity m","2026-12-15T11:00:00+00:00",None,{"notice_id":"41796131"},[{"url":"https://a/two"}])
    # 510k duplicates: both already carry the same canonical key.
    ck=canonical_event_id({"k_number":"K262831"})
    event("ev_k0","openfda_510k","K262831 title","2026-12-14T21:00:00+00:00",ck,{"k_number":"K262831"},[{"url":"https://b/one"}])
    event("ev_k1","openfda_510k","K262831 title","2026-12-19T06:00:00+00:00",ck,{"k_number":"K262831"},[{"url":"https://b/two"}])
    # Ambiguous cross-source group must stay for manual review.
    cx=canonical_event_id({"k_number":"K999999"})
    event("ev_hk","hkex_news","HK title","2026-12-01T00:00:00+00:00",cx,{"k_number":"K999999"},[])
    event("ev_sec","sec_edgar","SEC different title","2026-12-01T01:00:00+00:00",cx,{"k_number":"K999999"},[])
    event("ev_other","news","No canonical","2026-12-01T00:00:00+00:00",None,{},[])
    # loser task collides with existing survivor task; its reports must follow the survivor.
    con.execute("INSERT INTO research_task VALUES (?,?,?,?)",("event_research:ev_old:live","event_research|ev_old|live","ev_old","old"))
    con.execute("INSERT INTO research_task VALUES (?,?,?,?)",("event_research:ev_new:live","event_research|ev_new|live","ev_new","old"))
    con.execute("INSERT INTO research_report VALUES (?,?,?)",("r1","event_research:ev_old:live","ev_old"))
    con.execute("INSERT INTO research_report VALUES (?,?,?)",("r2","event_research:ev_new:live","ev_new"))
    con.execute("INSERT INTO research_report VALUES (?,?,?)",("r3","event_research:ev_new:live","ev_new"))
    # loser task with no existing survivor task: it can be retargeted in place.
    con.execute("INSERT INTO research_task VALUES (?,?,?,?)",("event_research:ev_k1:live","event_research|ev_k1|live","ev_k1","old"))
    con.execute("INSERT INTO research_report VALUES (?,?,?)",("rk","event_research:ev_k1:live","ev_k1"))
    con.commit(); con.close()

def test_plan_is_read_only_and_separates_ambiguous_groups(tmp_path):
    p=tmp_path/"radar.db"; _fixture(p); con=sqlite3.connect(p)
    plan_data=plan(con)
    assert plan_data["safe_groups"]==2 and plan_data["safe_excess_rows"]==2
    assert len(plan_data["manual_review_groups"])==1
    assert con.execute("SELECT COUNT(*) FROM intel_event").fetchone()[0]==7
    with pytest.raises(ValueError): apply_plan(con,plan_data=plan_data)
    assert con.execute("SELECT COUNT(*) FROM intel_event").fetchone()[0]==7
    con.close()

def test_apply_backs_up_then_merges_evidence_and_retargets_refs(tmp_path):
    p=tmp_path/"radar.db"; _fixture(p); con=sqlite3.connect(p); con.row_factory=sqlite3.Row
    backup=tmp_path/"before.sqlite"
    out=apply_plan(con,plan_data=plan(con),backup_path=backup)
    assert backup.exists() and sqlite3.connect(backup).execute("SELECT COUNT(*) FROM intel_event").fetchone()[0]==7
    assert out["merged_groups"]==2 and out["deleted_excess_events"]==2 and out["skipped_groups"]==1
    assert out["backup_quick_check"]=="ok"
    assert sqlite3.connect(backup).execute("PRAGMA quick_check").fetchone()[0]=="ok"
    assert out["tasks_collapsed_into_existing"]==1 and out["tasks_retargeted"]==1 and out["reports_remapped"]==3
    assert {r[0] for r in con.execute("SELECT event_id FROM intel_event")} == {"ev_old","ev_k0","ev_hk","ev_sec","ev_other"}
    survivor=dict(con.execute("SELECT * FROM intel_event WHERE event_id=?",("ev_old",)).fetchone())
    assert survivor["canonical_event_id"]==canonical_event_id({"notice_id":"41796131"})
    assert len(json.loads(survivor["evidence_json"]))==2 and survivor["content_signature"] is None
    # Collision: loser task deleted, both its reports now point at existing survivor task.
    assert con.execute("SELECT COUNT(*) FROM research_task WHERE task_id LIKE ?",("event_research:ev_new:%",)).fetchone()[0]==0
    assert [tuple(r) for r in con.execute("SELECT task_id,subject FROM research_report WHERE report_id IN (?,?) ORDER BY report_id",("r2","r3"))] == [("event_research:ev_old:live","ev_old")]*2
    # No collision: task identity and dedupe key rewritten to survivor id, report follows.
    assert tuple(con.execute("SELECT task_id,dedupe_key,subject FROM research_task WHERE subject=?",("ev_k0",)).fetchone()) == ("event_research:ev_k0:live","event_research|ev_k0|live","ev_k0")
    assert tuple(con.execute("SELECT task_id,subject FROM research_report WHERE report_id=?",("rk",)).fetchone()) == ("event_research:ev_k0:live","ev_k0")
    # Ambiguous group remains exactly as before.
    assert con.execute("SELECT COUNT(*) FROM intel_event WHERE event_id IN (?,?)",("ev_hk","ev_sec")).fetchone()[0]==2
    # Second apply cannot find the merged groups and does not delete ambiguous rows.
    again=apply_plan(con,backup_path=tmp_path/"before2.sqlite")
    assert again["safe_groups"]==0 and again["deleted_excess_events"]==0 and again["skipped_groups"]==1
    con.close()

def test_human_resolution_chooses_authoritative_row_but_keeps_earliest_discovery(tmp_path):
    p=tmp_path/"radar.db"; _fixture(p); con=sqlite3.connect(p); con.row_factory=sqlite3.Row
    key=canonical_event_id({"k_number":"K999999"})
    decisions={key:"ev_sec"}  # reviewed: SEC record is authoritative, HKEX row was misrouted
    pdata=plan(con,manual_resolutions=decisions)
    assert pdata["manual_resolved_groups"]==1 and len(pdata["manual_review_groups"])==0 and pdata["safe_groups"]==3
    out=apply_plan(con,plan_data=pdata,backup_path=tmp_path/"manual-before.sqlite")
    assert out["manual_resolved_groups"]==1 and out["deleted_excess_events"]==3
    row=con.execute("SELECT * FROM intel_event WHERE canonical_event_id=?",(key,)).fetchone()
    assert row["event_id"]=="ev_sec" and row["source_id"]=="sec_edgar" and row["title"]=="SEC different title"
    assert row["first_detected_at"]=="2026-12-01T00:00:00+00:00"  # discovery history from the other row is preserved
    con.close()


def test_failed_backup_integrity_check_blocks_every_write(tmp_path, monkeypatch):
    p=tmp_path/"radar.db"; _fixture(p); con=sqlite3.connect(p)
    plan_data=plan(con)
    backup=tmp_path/"bad-check.sqlite"
    monkeypatch.setattr(dedupe, "_sqlite_quick_check", lambda _path: "*** in database main ***")
    with pytest.raises(RuntimeError, match="backup quick_check failed"):
        apply_plan(con, plan_data=plan_data, backup_path=backup)
    assert backup.exists(), "the raw backup is kept for inspection"
    assert con.execute("SELECT COUNT(*) FROM intel_event").fetchone()[0]==7
    assert not con.in_transaction
    con.close()


def test_active_transaction_is_rejected_before_backup_or_delete(tmp_path):
    p=tmp_path/"radar.db"; _fixture(p); con=sqlite3.connect(p)
    con.execute("BEGIN")
    backup=tmp_path/"must-not-exist.sqlite"
    with pytest.raises(RuntimeError, match="no active transaction"):
        apply_plan(con, backup_path=backup)
    assert not backup.exists()
    assert con.execute("SELECT COUNT(*) FROM intel_event").fetchone()[0]==7
    con.rollback()
    con.close()


def test_cli_rejects_backup_without_apply(tmp_path, monkeypatch):
    p=tmp_path/"radar.db"; _fixture(p)
    backup=tmp_path/"must-not-be-created.sqlite"
    monkeypatch.setattr(sys, "argv", ["merge_canonical_event_duplicates.py",
                                      "--store", str(p), "--backup", str(backup)])
    with pytest.raises(SystemExit) as exc:
        merge_main()
    assert exc.value.code==2 and not backup.exists()
    assert sqlite3.connect(p).execute("SELECT COUNT(*) FROM intel_event").fetchone()[0]==7
