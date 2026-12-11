"""R61: one command, one file, three indicators.

Three proofs existed (`verification_coverage`, `source_throughput`, `upstream_lag`) and each was a separate tool with its
own output. Nothing answered 「are all three still able to fire today」 — which is the premise of every other number on
the box. `prove_indicators.py` runs all three and writes one file; health prefers that file over the coverage-only one.

These tests use a tiny ledger so they exercise the **wiring** (which indicators ran, what the combined verdict says,
how health reads it) rather than re-proving branches that R55-R60 already falsified.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

from medradar.radar.health import COVERAGE_PROOF_STALE_HOURS, FAIL, PASS, UNDETERMINED, _coverage_trust
from tools.ops import prove_indicators

NOW = datetime(2026, 12, 11, 9, 0, tzinfo=timezone.utc)


def _ledger(path: Path) -> str:
    connection = sqlite3.connect(path)
    connection.execute("CREATE TABLE intel_event (event_id TEXT, source_id TEXT, source_published_at TEXT,"
                       " event_date TEXT, first_detected_at TEXT, last_verified_at TEXT)")
    connection.execute("CREATE TABLE observation (source TEXT, first_observed_at TEXT)")
    connection.execute("CREATE TABLE source_state (source_id TEXT, access_state TEXT, consecutive_failures INTEGER,"
                       " last_success_check_at TEXT, first_success_at TEXT, enabled INTEGER)")
    for index in range(6):
        day = (NOW - timedelta(days=index + 1)).isoformat()
        connection.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?)",
                           (f"b{index}", "busy", day, day, day, (NOW - timedelta(hours=1)).isoformat()))
        connection.execute("INSERT INTO observation VALUES (?,?)", ("busy", day))
    connection.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?)",
                       ("r0", "news_medcity", "2026-12-03", "2026-12-03", "2026-12-03",
                        (NOW - timedelta(hours=2)).isoformat()))
    connection.commit()
    connection.close()
    return str(path)


def _probe(path: Path) -> str:
    path.write_text(json.dumps({
        "checked_at": NOW.isoformat(timespec="seconds"),
        "rows": [{"source": "busy", "upstream_newest": "2026-12-11", "ledger_newest": "2026-12-11",
                  "verdict": "SAME", "upstream_ahead_days": 0, "error": None}],
    }, ensure_ascii=False) + "\n", encoding="utf-8")
    return str(path)


def test_one_command_runs_all_three_indicators(tmp_path: Path):
    report = prove_indicators.run(db=_ledger(tmp_path / "radar.db"), probe=_probe(tmp_path / "probe.json"))
    assert set(report["indicators"]) == {"coverage", "supply", "upstream"}
    assert report["checked_at"].endswith("+00:00")
    for name, item in report["indicators"].items():
        assert item["branches"], f"{name} ran no case"
        assert "all_fired" in item


def test_a_single_command_limits_the_run(tmp_path: Path):
    report = prove_indicators.run(db=_ledger(tmp_path / "radar.db"),
                                 probe=_probe(tmp_path / "probe.json"), only="upstream")
    assert set(report["indicators"]) == {"upstream"}


def test_the_combined_file_is_a_fail_when_one_indicator_did_not_fire(tmp_path: Path):
    """The whole point: a healthy coverage proof must not vouch for a supply indicator that cannot fire."""
    combined = tmp_path / "indicators_proof.json"
    combined.write_text(json.dumps({
        "checked_at": NOW.isoformat(timespec="seconds"),
        "all_fired": False,
        "indicators": {
            "coverage": {"all_fired": True, "branches": [{"branch": "a", "ok": True}]},
            "supply": {"all_fired": False, "branches": [{"branch": "b", "ok": False}], "missing": ["b"]},
        },
        "failed": ["supply"],
    }, ensure_ascii=False) + "\n", encoding="utf-8")
    check = _coverage_trust(None, NOW, combined=combined)
    assert check["status"] == FAIL
    assert "supply" in check["detail"]


def test_the_combined_file_passes_only_when_every_indicator_fired(tmp_path: Path):
    combined = tmp_path / "indicators_proof.json"
    combined.write_text(json.dumps({
        "checked_at": NOW.isoformat(timespec="seconds"),
        "all_fired": True,
        "indicators": {
            "coverage": {"all_fired": True, "branches": [{"branch": "a", "ok": True}, {"branch": "b", "ok": True}]},
            "supply": {"all_fired": True, "branches": [{"branch": "c", "ok": True}]},
            "upstream": {"all_fired": True, "branches": [{"branch": "d", "ok": True}]},
        },
        "failed": [],
    }, ensure_ascii=False) + "\n", encoding="utf-8")
    check = _coverage_trust(None, NOW, combined=combined)
    assert check["status"] == PASS
    assert "coverage 2/2" in check["detail"]


def test_a_stale_combined_file_is_unknown(tmp_path: Path):
    combined = tmp_path / "indicators_proof.json"
    combined.write_text(json.dumps({
        "checked_at": (NOW - timedelta(hours=COVERAGE_PROOF_STALE_HOURS + 2)).isoformat(timespec="seconds"),
        "all_fired": True, "indicators": {"coverage": {"all_fired": True, "branches": []}}, "failed": [],
    }, ensure_ascii=False) + "\n", encoding="utf-8")
    assert _coverage_trust(None, NOW, combined=combined)["status"] == UNDETERMINED
