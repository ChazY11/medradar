"""Canonical duplicate merge must not leave references to deleted event ids.

Covers intel_event.related_events_json (stage links and other observers), research_task
id/dedupe_key/payload/result, and research_report id/task/subject/title/sections,
including cross-group links and report-id collisions.
"""
from __future__ import annotations

import json
import sqlite3

from medradar.intelligence.events.dedupe import apply_plan, plan
from medradar.intelligence.events.schema import canonical_event_id

S_A = "ev_survivor_a"
L_A1 = "ev_loser_a1"
L_A2 = "ev_loser_a2"
S_B = "ev_survivor_b"
L_B1 = "ev_loser_b1"
OBSERVER = "ev_observer"
MANUAL_1 = "ev_manual_hk"
MANUAL_2 = "ev_manual_sec"


def _fixture(path):
    con = sqlite3.connect(path)
    con.executescript("""
      CREATE TABLE intel_event(event_id TEXT PRIMARY KEY, source_id TEXT, title TEXT,
        first_detected_at TEXT, last_verified_at TEXT, confidence REAL, importance REAL,
        extra_json TEXT, evidence_json TEXT, canonical_event_id TEXT, content_signature TEXT,
        related_events_json TEXT, updated_at TEXT);
      CREATE TABLE research_task(task_id TEXT PRIMARY KEY, dedupe_key TEXT UNIQUE, kind TEXT,
        subject TEXT, label TEXT, mode TEXT, payload TEXT, result TEXT, updated_at TEXT);
      CREATE TABLE research_report(report_id TEXT PRIMARY KEY, task_id TEXT, kind TEXT,
        subject TEXT, title TEXT, generated_at TEXT, sections TEXT, facts_count INTEGER,
        gaps_count INTEGER, evidence_count INTEGER);
    """)

    def event(eid, src, title, first, canonical, related, extra=""):
        con.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", (
            eid, src, title, first, first, 0.9, 0.5,
            json.dumps({"k_number": extra} if extra else {}, ensure_ascii=False),
            json.dumps([{"url": f"https://example.test/{eid}"}]), canonical,
            f"sig-{eid}", json.dumps(related), "old-updated-at",
        ))

    ck_a = canonical_event_id({"k_number": "K262831"})
    ck_b = canonical_event_id({"k_number": "K262832"})
    # Safe group A: stage links across its two losers and into safe group B.
    event(S_A, "openfda_510k", "K262831 title", "2026-12-10T00:00:00+00:00", ck_a, [L_A1, L_B1], "K262831")
    event(L_A1, "openfda_510k", "K262831 title", "2026-12-11T00:00:00+00:00", ck_a, [L_A2, "ev_external_stage"], "K262831")
    event(L_A2, "openfda_510k", "K262831 title", "2026-12-12T00:00:00+00:00", ck_a, [S_A, "ev_external_stage", "ev_shared"], "K262831")
    # Safe group B.
    event(S_B, "openfda_510k", "K262832 title", "2026-12-09T00:00:00+00:00", ck_b, [], "K262832")
    event(L_B1, "openfda_510k", "K262832 title", "2026-12-13T00:00:00+00:00", ck_b, ["ev_external_stage"], "K262832")
    # Another event referring to losers in both groups plus an unrelated/missing ref.
    event(OBSERVER, "news", "industry observer", "2026-12-14T00:00:00+00:00", None,
          [L_A1, L_B1, "ev_chain", "ev_already_missing"])
    # Ambiguous cross-source group must remain untouched for manual review.
    ck_m = canonical_event_id({"k_number": "K999999"})
    event(MANUAL_1, "hkex_news", "HK title", "2026-12-01T00:00:00+00:00", ck_m, [], "K999999")
    event(MANUAL_2, "sec_edgar", "SEC different title", "2026-12-01T01:00:00+00:00", ck_m, [], "K999999")

    def task(tid, dedupe, subject, payload, result):
        con.execute("INSERT INTO research_task VALUES (?,?,?,?,?,?,?,?,?)", (
            tid, dedupe, "event_research", subject, "label", "live",
            json.dumps(payload, ensure_ascii=False), json.dumps(result, ensure_ascii=False), "old",
        ))

    def report(rid, tid, subject, title, sections):
        con.execute("INSERT INTO research_report VALUES (?,?,?,?,?,?,?,?,?,?)", (
            rid, tid, "event", subject, title, "2026-12-14T00:00:00+00:00",
            json.dumps(sections, ensure_ascii=False), 1, 0, 1,
        ))

    t_a1 = f"event_research:{L_A1}:recheck"
    r_a1 = f"event:{L_A1}:2026-12-11T00:00:00+00:00"
    task(t_a1, f"event_research|{L_A1}|recheck", L_A1,
         {"event_id": L_A1, "nested": {"task": t_a1}}, {"report_id": r_a1, "facts": 1})
    report(r_a1, t_a1, L_A1, f"Research {L_A1}",
           [{"facts": [f"事件 {L_A1}；关联 ev_external_stage"], "evidence": [{"key": L_A1}]}])

    # Existing survivor task/report. The loser task collides with it.
    t_surv = f"event_research:{S_A}:live"
    r0 = f"event:{S_A}:2026-12-12T00:00:00+00:00"
    task(t_surv, f"event_research|{S_A}|live", S_A, {"event_id": S_A}, {"report_id": r0, "facts": 9})
    report(r0, t_surv, S_A, f"Existing survivor research {S_A}",
           [{"facts": ["already present survivor report"], "evidence": [{"key": S_A}]}])
    t_a2 = f"event_research:{L_A2}:live"
    r_a2 = f"event:{L_A2}:2026-12-12T00:00:00+00:00"  # preferred survivor id collides with r0
    task(t_a2, f"event_research|{L_A2}|live", L_A2, {"event_id": L_A2}, {"report_id": r_a2, "facts": 2})
    report(r_a2, t_a2, L_A2, f"Research {L_A2}",
           [{"facts": [f"事件 {L_A2}"], "evidence": [{"key": L_A2}]}])
    # Orphan report with loser subject but no matching task row still follows survivor.
    r_orphan = f"manual:{L_A1}:orphan"
    report(r_orphan, "manual-task", L_A1, f"Manual {L_A1}",
           [{"facts": [f"orphan note {L_A1}"], "evidence": [{"key": L_A1}]}])
    con.commit()
    con.close()


def _rows(con, sql, params=()):
    return [dict(r) for r in con.execute(sql, params).fetchall()]


def test_merge_retargets_related_events_tasks_and_reports_including_collisions(tmp_path):
    db = tmp_path / "radar.db"
    _fixture(db)
    backup = tmp_path / "before.sqlite"
    con = sqlite3.connect(db)
    con.row_factory = sqlite3.Row
    out = apply_plan(con, plan_data=plan(con), backup_path=backup)
    assert out["merged_groups"] == 2 and out["deleted_excess_events"] == 3
    assert out["tasks_retargeted"] == 1 and out["tasks_collapsed_into_existing"] == 1
    assert out["reports_remapped"] == 3 and out["report_ids_remapped"] == 3
    assert out["task_payloads_remapped"] == 1 and out["task_results_remapped"] == 1
    assert out["related_rows_remapped"] == 3
    assert out["manual_resolved_groups"] == 0 and out["skipped_groups"] == 1

    events = {r["event_id"]: r for r in _rows(con, "SELECT * FROM intel_event")}
    assert set(events) == {S_A, S_B, OBSERVER, MANUAL_1, MANUAL_2}
    # Survivor stage union: loser/self ids collapse to survivor; external/duplicate links keep order.
    assert json.loads(events[S_A]["related_events_json"]) == [S_B, "ev_external_stage", "ev_shared"]
    assert json.loads(events[S_B]["related_events_json"]) == ["ev_external_stage"]
    assert events[S_A]["canonical_event_id"] == canonical_event_id({"k_number": "K262831"})
    assert events[S_A]["first_detected_at"] == "2026-12-10T00:00:00+00:00"
    assert events[S_A]["last_verified_at"] == "2026-12-12T00:00:00+00:00"
    # Other events retarget both groups, keep unrelated links, and do not invent missing targets.
    assert json.loads(events[OBSERVER]["related_events_json"]) == [S_A, S_B, "ev_chain", "ev_already_missing"]
    assert events[OBSERVER]["content_signature"] is None and events[OBSERVER]["updated_at"] != "old-updated-at"
    # Manual review rows remain byte-for-byte content-identical.
    assert events[MANUAL_1]["related_events_json"] == "[]" and events[MANUAL_2]["related_events_json"] == "[]"

    tasks = {r["task_id"]: r for r in _rows(con, "SELECT * FROM research_task")}
    t_a1_new = f"event_research:{S_A}:recheck"
    t_surv = f"event_research:{S_A}:live"
    r_a1_new = f"event:{S_A}:2026-12-11T00:00:00+00:00"
    assert set(tasks) == {t_a1_new, t_surv}  # both old loser tasks no longer keyed by loser id
    # The no-collision task was retargeted and its payload/result rewritten to real survivor refs.
    retargeted = next(t for t in tasks.values() if t["dedupe_key"] == f"event_research|{S_A}|recheck"
                      and json.loads(t["payload"])["nested"]["task"] == t_a1_new)
    assert retargeted["subject"] == S_A
    assert json.loads(retargeted["payload"]) == {"event_id": S_A, "nested": {"task": t_a1_new}}
    assert json.loads(retargeted["result"]) == {"report_id": r_a1_new, "facts": 1}
    # Existing survivor task remains the single winner for the colliding event-research key.
    assert sum(1 for t in tasks.values() if t["dedupe_key"] == f"event_research|{S_A}|live") == 1
    assert json.loads(tasks[t_surv]["result"])["facts"] == 9
    assert L_A1 not in json.dumps(tasks) and L_A2 not in json.dumps(tasks)

    reports = _rows(con, "SELECT * FROM research_report")
    by_rid = {r["report_id"]: r for r in reports}
    assert len(reports) == 4
    # Report with no task collision: id, task, subject, title and nested sections all follow survivor.
    assert r_a1_new in by_rid
    assert f"event:{L_A1}:2026-12-11T00:00:00+00:00" not in by_rid
    r1 = by_rid[r_a1_new]
    assert (r1["task_id"], r1["subject"]) == (t_a1_new, S_A)
    assert r1["title"] == f"Research {S_A}"
    sections1 = json.loads(r1["sections"])
    assert L_A1 not in json.dumps(sections1) and S_A in json.dumps(sections1)
    assert "ev_external_stage" in json.dumps(sections1)
    # Orphan report follows survivor task and subject, with its title/sections rewritten too.
    r3 = by_rid[f"manual:{S_A}:orphan"]
    assert (r3["task_id"], r3["subject"]) == (t_a1_new, S_A)
    assert L_A1 not in json.dumps(r3) and S_A in r3["title"] and S_A in r3["sections"]
    # Existing survivor report remains untouched.
    r0row = by_rid[f"event:{S_A}:2026-12-12T00:00:00+00:00"]
    assert json.loads(r0row["sections"])[0]["facts"] == ["already present survivor report"]
    # Colliding loser report moves to survivor task and gets a unique deterministic report id.
    losers_mentions = [r for r in reports if L_A2 in json.dumps(r) or L_A1 in json.dumps(r)]
    assert losers_mentions == []
    r2 = next(r for r in reports if r["report_id"].startswith(f"event:{S_A}:2026-12-12T00:00:00+00:00:merged-"))
    assert (r2["task_id"], r2["subject"], r2["title"]) == (t_surv, S_A, f"Research {S_A}")
    assert S_A in r2["sections"] and L_A2 not in r2["sections"]
    # Backup really is the before-state for every affected structure.
    bcon = sqlite3.connect(backup)
    assert bcon.execute("SELECT COUNT(*) FROM intel_event").fetchone()[0] == 8
    assert bcon.execute("SELECT COUNT(*) FROM research_task").fetchone()[0] == 3
    assert bcon.execute("SELECT COUNT(*) FROM research_report").fetchone()[0] == 4
    assert bcon.execute("SELECT related_events_json FROM intel_event WHERE event_id=?", (OBSERVER,)).fetchone()[0] == json.dumps([L_A1, L_B1, "ev_chain", "ev_already_missing"])
    bcon.close()

    # A second pass has no safe groups and does not rewrite ambiguous rows.
    again = apply_plan(con, backup_path=tmp_path / "before2.sqlite")
    assert again["safe_groups"] == 0 and again["merged_groups"] == 0 and again["deleted_excess_events"] == 0
    assert again["reports_remapped"] == 0 and again["related_rows_remapped"] == 0 and again["skipped_groups"] == 1
    con.close()
