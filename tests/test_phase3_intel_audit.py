# -*- coding: utf-8 -*-
"""PHASE III (Round 12): internal intelligence audit centre - per-source state machine and protected route."""
from __future__ import annotations

import base64
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

import pytest

from medradar.radar import intel_audit as IA

NOW = datetime(2026, 12, 29, 13, 30, 0, tzinfo=timezone.utc)


def _db(root: Path) -> Path:
    p = root / "radar.db"
    con = sqlite3.connect(p)
    con.executescript("""
    CREATE TABLE source_state (source_id TEXT, label TEXT, cadence_hours REAL, access_state TEXT, enabled INTEGER,
        last_checked_at TEXT, last_success_check_at TEXT, last_failure_at TEXT, last_failure_message TEXT,
        consecutive_failures INTEGER, last_run_outcome TEXT);
    CREATE TABLE sync_run (source TEXT, status TEXT, started_at TEXT, finished_at TEXT, counters_json TEXT, errors_json TEXT);
    CREATE TABLE observation (source TEXT, first_observed_at TEXT);
    CREATE TABLE source_failure (source TEXT, occurred_at TEXT);
    """)

    def src(sid, *, cadence=2.0, access="ENABLED", enabled=1, checked="2026-12-29T12:30:00+00:00",
            success="2026-12-29T12:30:00+00:00", fail_at=None, msg="", consec=0, outcome="OK"):
        con.execute("INSERT INTO source_state VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                    (sid, sid.upper(), cadence, access, enabled, checked, success, fail_at, msg, consec, outcome))

    def run(sid, status="OK", counters=None, errors=None):
        con.execute("INSERT INTO sync_run VALUES (?,?,?,?,?,?)",
                    (sid, status, "2026-12-29T12:00:00+00:00", "2026-12-29T12:01:00+00:00",
                     json.dumps(counters if counters is not None else {"records_new": 0}), json.dumps(errors or [])))

    src("new_ok"); run("new_ok", counters={"records_new": 5})
    src("idle_ok"); run("idle_ok", counters={"records_new": 0})
    src("new_obs_s", checked="2026-12-29T12:30:00+00:00", success="2026-12-29T12:30:00+00:00", outcome=None)
    con.execute("INSERT INTO observation VALUES (?,?)", ("new_obs_s", "2026-12-29T11:00:00+00:00"))
    src("delayed_s", checked="2026-12-29T12:30:00+00:00", success="2026-12-29T07:30:00+00:00", outcome=None)
    src("net_s", checked="2026-12-29T13:00:00+00:00", success="2026-12-28T07:00:00+00:00", consec=2, outcome="FAILED",
        fail_at="2026-12-29T13:00:00+00:00", msg="URLError: <urlopen error [Errno 104] Connection reset by peer>")
    run("net_s", status="FAILED", counters={"records_new": 0})
    con.execute("INSERT INTO source_failure VALUES (?,?)", ("net_s", "2026-12-29T13:00:00+00:00"))
    con.execute("INSERT INTO source_failure VALUES (?,?)", ("net_s", "2026-12-29T12:00:00+00:00"))
    src("api_s", cadence=24, checked="2026-12-29T05:52:00+00:00", success="2026-12-06T03:47:00+00:00", consec=991, outcome="PARTIAL",
        fail_at="2026-12-29T05:52:00+00:00", msg="query:wearable_sensing: RateLimited: 429 Too Many Requests")
    run("api_s", status="PARTIAL", counters={"records_new": 0})
    src("parse_s", consec=3, outcome="FAILED", msg="server:biorxiv: ParseFailure: invalid JSON from https://api.example")
    run("parse_s", status="FAILED")
    src("db_s", consec=1, outcome="FAILED", msg="sqlite3.OperationalError: database is locked")
    run("db_s", status="FAILED")
    # state message says rate limit, but the newest run's own errors say the DB refused writes: DB error wins and
    # the reason must cite the run error (OpenAlex production case 2026-12-29).
    src("db_from_run_s", consec=5, outcome="PARTIAL", msg="query:wearable_sensing: RateLimited: 429 Too Many Requests")
    run("db_from_run_s", status="PARTIAL", errors=[{"kind": "RECORD_ERROR", "message": "OperationalError: database or disk is full"}])
    src("blocked_s", access="BLOCKED", consec=1998, outcome="FAILED", msg="Refused: 403 Forbidden")
    src("disabled_s", enabled=0, checked=None, success=None, outcome=None)
    src("stale_s", cadence=3, checked="2026-12-26T12:00:00+00:00", success="2026-12-26T12:00:00+00:00", outcome=None)
    src("unknown_s", checked=None, success=None, outcome=None)
    src("review_s", consec=1, outcome="FAILED", msg="something odd happened without a known keyword")
    run("review_s", status="FAILED", errors=[{"kind": "WEIRD", "message": "opaque"}])
    con.commit(); con.close()
    return p


def test_state_machine_covers_all_ten_states(tmp_path):
    snap = IA.snapshot(_db(tmp_path), now=NOW)
    assert snap["error"] == "" and snap["total"] == 14
    got = {s["source_id"]: s["state"] for s in snap["sources"]}
    assert got == {
        "new_ok": "healthy_new", "idle_ok": "healthy_idle", "new_obs_s": "healthy_new",
        "delayed_s": "delayed", "net_s": "network_error", "api_s": "api_error", "parse_s": "parse_error",
        "db_s": "db_error", "db_from_run_s": "db_error", "blocked_s": "stopped", "disabled_s": "stopped", "stale_s": "stopped",
        "unknown_s": "coverage_unknown", "review_s": "needs_review",
    }
    assert set(IA.STATE_LABELS) == set(snap["summary"]) and len(IA.STATE_LABELS) == 10
    assert sum(snap["summary"].values()) == 14 and snap["summary"]["db_error"] == 2
    assert snap["summary"]["healthy_new"] == 2 and snap["summary"]["stopped"] == 3
    by = {s["source_id"]: s for s in snap["sources"]}
    assert by["net_s"]["failures_24h"] == 2 and "Connection reset" in by["net_s"]["reason"]
    assert by["new_obs_s"]["new_obs_24h"] == 1 and by["new_obs_s"]["records_new"] is None
    assert by["blocked_s"]["reason"].startswith("access_state=BLOCKED")
    assert "database or disk is full" in by["db_from_run_s"]["reason"] and "最近运行错误" in by["db_from_run_s"]["reason"]
    # problems are listed before healthy sources
    states = [s["state"] for s in snap["sources"]]
    assert states.index("db_error") < states.index("stopped") < states.index("healthy_new")


def test_snapshot_reports_missing_database_instead_of_zero_sources(tmp_path):
    snap = IA.snapshot(tmp_path / "absent.db", now=NOW)
    assert snap["total"] == 0 and snap["error"]
    html = IA.render(snap)
    assert "读不出审计数据" in html and "不等于各来源正常" in html


def test_authorized_accepts_bearer_x_token_and_basic_only_with_the_configured_token():
    tok = "s3cret-audit-token-2026"
    assert IA.authorized({"Authorization": "Bearer " + tok}, tok)
    assert IA.authorized({"X-MedRadar-Audit-Token": tok}, tok)
    basic = base64.b64encode(("ops:" + tok).encode()).decode()
    assert IA.authorized({"Authorization": "Basic " + basic}, tok)
    assert not IA.authorized({"Authorization": "Bearer wrong"}, tok)
    assert not IA.authorized({}, tok)
    assert not IA.authorized({"Authorization": "Bearer " + tok}, "")
    bad = base64.b64encode(b"ops:wrong").decode()
    assert not IA.authorized({"Authorization": "Basic " + bad}, tok)


def test_protected_route_fails_closed_and_never_puts_the_token_in_html(tmp_path, monkeypatch):
    fastapi = pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    snap = IA.snapshot(_db(tmp_path), now=NOW)
    monkeypatch.setattr(IA, "snapshot", lambda *a, **k: snap)
    app = fastapi.FastAPI()
    router = fastapi.APIRouter()
    IA.register(router)
    app.include_router(router)
    client = TestClient(app)

    monkeypatch.delenv("MEDRADAR_AUDIT_TOKEN", raising=False)
    assert client.get("/ops/intel-audit").status_code == 404          # unconfigured -> hidden

    tok = "s3cret-audit-token-2026"
    monkeypatch.setenv("MEDRADAR_AUDIT_TOKEN", tok)
    r0 = client.get("/ops/intel-audit")
    assert r0.status_code == 401 and "Basic" in r0.headers.get("www-authenticate", "")
    assert client.get("/ops/intel-audit", headers={"Authorization": "Bearer wrong"}).status_code == 401
    ok = client.get("/ops/intel-audit", headers={"Authorization": "Bearer " + tok})
    assert ok.status_code == 200
    assert "内部情报审计中心" in ok.text and "无连接数据库的人工结论" not in ok.text
    assert "net_s" in ok.text and "网络错误" in ok.text and "待复核" in ok.text
    assert tok not in ok.text
    assert ok.headers.get("cache-control") == "no-store"
    assert "noindex" in ok.headers.get("x-robots-tag", "")


def test_alpha_gate_lets_the_route_reach_its_own_token_check():
    from medradar.radar import alpha_gate

    assert "/ops/intel-audit" in alpha_gate.PUBLIC_PAGES
    assert alpha_gate.path_allowed("/ops/intel-audit")
