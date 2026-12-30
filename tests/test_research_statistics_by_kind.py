"""research-audit: the two research paths carry separate `by_kind` breakdowns, labelled.

`statistics` reports two researchable paths — `device_research` keyed by a submission number
(`with_subject`) and `event_research` keyed by the event id (`strategic`). `by_kind` only ever
covered the first. Printing that one dict directly below the combined-total line let a reader
take it for the whole researchable population and wonder where the strategic kinds went, on the
exact rows `event_research` is draining. The readout now keeps `by_kind` unchanged (submission
path) and adds `strategic_by_kind`, and the CLI labels both.
"""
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
    rows = [
        # submission-number path: a 510(k) title carries K123456
        ("ev_k", "regulatory_approval", "FDA 510(k) K123456 clearance for PHILIPS monitor", "", "announced",
         "2026-12-17", "2026-12-17", "2026-12-17T12:00:00+00:00", 0.8, 0.8, "openfda_510k",
         json.dumps([{"name": "PHILIPS", "role": "company"}]), "[]", "{}", "2026-12-17"),
        # event_research path: strategic, no submission number
        ("ev_proc", "procurement_award", "PHILIPS NORTH AMERICA LLC 获得 VA 采购合同 $548,807", "", "announced",
         "2026-12-16", "2026-12-16", "2026-12-17T16:14:47+00:00", 0.7, 0.8, "usaspending_procurement",
         json.dumps([{"name": "PHILIPS NORTH AMERICA LLC", "role": "supplier"}]), "[]",
         json.dumps({"contract_value": 548807.35, "company_key": "philips"}), "2026-12-17"),
        ("ev_acq", "acquisition", "Boston Scientific 完成收购 Scivita Medical", "", "announced",
         "2026-12-16", "2026-12-16", "2026-12-17T12:00:00+00:00", 0.75, 0.8, "sec_edgar",
         json.dumps([{"name": "Boston Scientific", "role": "acquirer"}]), "[]", "{}", "2026-12-17"),
        # routine 8-K below the strategic importance gate: no_subject
        ("ev_8k", "corporate_change", "PHILIPS 8-K 例行申报", "", "announced",
         "2026-12-16", "2026-12-16", "2026-12-17T12:00:00+00:00", 0.45, 0.8, "sec_edgar",
         json.dumps([{"name": "PHILIPS", "role": "company"}]), "[]", "{}", "2026-12-17"),
    ]
    con.executemany("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
    con.commit()
    con.close()
    return db


def test_by_kind_and_strategic_by_kind_cover_their_own_paths(tmp_path):
    db = _db(tmp_path)
    stats = statistics(db, since_days=30)
    assert stats["events"] == 4, stats
    assert stats["with_subject"] == 1, stats
    assert stats["strategic"] == 2, stats
    assert stats["no_subject"] == 1, stats
    # by_kind keeps its old meaning: the submission-number path only
    assert stats["by_kind"] == {"regulatory_approval": 1}, stats
    # the event_research path has its own breakdown, disjoint from by_kind
    assert stats["strategic_by_kind"] == {"procurement_award": 1, "acquisition": 1}, stats
    assert sum(stats["by_kind"].values()) == stats["with_subject"]
    assert sum(stats["strategic_by_kind"].values()) == stats["strategic"]


def test_the_breakdowns_match_the_candidates_the_queue_takes(tmp_path):
    """The fixture the audit describes is the population `candidates` returns."""
    db = _db(tmp_path)
    found = candidates(db, limit=50, since_days=30, include_strategic=True)
    kinds = {row["kind"] for row in found}
    stats = statistics(db, since_days=30)
    assert kinds == {"device_research", "event_research"}, found
    assert stats["strategic"] == sum(1 for r in found if r["kind"] == "event_research")
    assert stats["with_subject"] == sum(1 for r in found if r["kind"] == "device_research")


def test_research_audit_labels_each_breakdown(tmp_path, capsys):
    from types import SimpleNamespace

    from medradar.radar.cli import cmd_research_audit

    _db(tmp_path)
    code = cmd_research_audit(SimpleNamespace(data_dir=str(tmp_path), days=30, json=False))
    out = capsys.readouterr().out
    assert code == 0, out
    assert "提交号路径按类型（1 条）" in out, out
    assert "事件研究路径按类型（2 条）" in out, out
    # each kind is listed under its own header, not one unlabelled list under the combined total
    assert out.index("提交号路径按类型") < out.index("regulatory_approval") < out.index("事件研究路径按类型")
    assert out.index("事件研究路径按类型") < out.index("procurement_award")
    assert out.index("事件研究路径按类型") < out.index("acquisition")


def test_research_audit_json_carries_the_strategic_breakdown(tmp_path, capsys):
    from types import SimpleNamespace

    from medradar.radar.cli import cmd_research_audit

    _db(tmp_path)
    code = cmd_research_audit(SimpleNamespace(data_dir=str(tmp_path), days=30, json=True))
    out = capsys.readouterr().out
    assert code == 0, out
    payload = json.loads(out)
    assert payload["by_kind"] == {"regulatory_approval": 1}, payload
    assert payload["strategic_by_kind"] == {"procurement_award": 1, "acquisition": 1}, payload
