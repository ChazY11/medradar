"""R59: the supply verdicts, falsified on real shapes - and one of them had no case to make.

R55-R58 proved the coverage indicator's branches. `source_throughput` had never been through the same treatment: its
four verdicts (`SILENT` -> FAIL, declared `SILENT` -> WARN, `UPSTREAM-QUIET` -> not a failure, enabled `NEVER-RAN` ->
FAIL) existed only as code plus fixtures I wrote. This drives each one against copies of the production ledger.

The cases age observations rather than flip configuration, because the question is not "does the rule read a field"
but "does aging a real source make the health check say the right thing".
"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tools.ops.source_throughput import prove_verdicts

NOW = datetime.now(timezone.utc)


def _ledger(path: Path) -> str:
    """A ledger shaped like the real one: two observing sources, one of them declared, plus a parked source."""
    connection = sqlite3.connect(path)
    connection.execute("CREATE TABLE observation (source TEXT, first_observed_at TEXT)")
    connection.execute("CREATE TABLE source_state (source_id TEXT, access_state TEXT, consecutive_failures INTEGER,"
                       " last_success_check_at TEXT, first_success_at TEXT, enabled INTEGER)")
    connection.execute("CREATE TABLE intel_event (source_id TEXT, event_id TEXT)")
    for source in ("fresh_a", "fresh_b"):
        connection.executemany("INSERT INTO observation VALUES (?,?)",
                               [(source, (NOW - timedelta(days=day)).isoformat()) for day in range(8)])
        connection.execute("INSERT INTO source_state VALUES (?,?,?,?,?,?)",
                           (source, "ENABLED", 0, NOW.isoformat(), (NOW - timedelta(days=30)).isoformat(), 1))
    # declared: KNOWN_SILENT holds draeger_official; give it observations so it can be aged
    connection.executemany("INSERT INTO observation VALUES (?,?)",
                           [("draeger_official", (NOW - timedelta(days=day)).isoformat()) for day in range(9)])
    connection.execute("INSERT INTO source_state VALUES (?,?,?,?,?,?)",
                       ("draeger_official", "BLOCKED", 12, (NOW - timedelta(days=20)).isoformat(),
                        (NOW - timedelta(days=40)).isoformat(), 1))
    # parked: never succeeded, disabled, no observations - the R38 "停放" shape
    connection.execute("INSERT INTO source_state VALUES (?,?,?,?,?,?)",
                       ("gehealthcare_official", "BLOCKED", 0, None, None, 0))
    connection.commit()
    connection.close()
    return str(path)


def test_every_supply_verdict_can_fire(tmp_path: Path):
    results = prove_verdicts(_ledger(tmp_path / "radar.db"))
    branches = {item["branch"]: item for item in results}
    # 第四条的形状取决于台账里有什么：有 enabled 的从未运行源就是 FAIL，只有「停放」的源就是 WARN。
    assert set(branches) == {"SILENT->FAIL", "DECLARED->WARN",
                             "QUIET-UPSTREAM->not FAIL", "PARKED->WARN"}
    for branch, item in branches.items():
        assert item["ok"], f"{branch} did not fire: {item}"


def test_aging_an_undeclared_source_makes_the_check_fail(tmp_path: Path):
    results = prove_verdicts(_ledger(tmp_path / "radar.db"))
    silent = next(item for item in results if item["branch"] == "SILENT->FAIL")
    assert silent["got"] == "FAIL"
    assert "aged 400d" in silent["note"]


def test_an_undeclared_silence_outranks_a_parked_source(tmp_path: Path):
    """R59's first live run: a parked source made the check return WARN while another source had gone silent.

    The check must report the worst condition, not the first one it happens to match. The fixture now has both a
    parked source and, after aging, a silent one - and the silence must win.
    """
    results = prove_verdicts(_ledger(tmp_path / "radar.db"))
    silent = next(item for item in results if item["branch"] == "SILENT->FAIL")
    assert silent["got"] == "FAIL", "a parked source must not mask an undeclared silence"


def test_a_declared_source_warns_rather_than_failing(tmp_path: Path):
    """The exemption is the whole point of the declaration: silence is a WARN with a reason, not a page."""
    results = prove_verdicts(_ledger(tmp_path / "radar.db"))
    declared = next(item for item in results if item["branch"] == "DECLARED->WARN")
    assert declared["got"] == "WARN"
    assert "draeger_official" in declared["note"]


def test_the_proof_never_ages_the_source_ledger(tmp_path: Path):
    db = _ledger(tmp_path / "radar.db")
    before = sqlite3.connect(db).execute(
        "SELECT COUNT(*) FROM observation WHERE first_observed_at < datetime('now','-100 days')").fetchone()[0]
    prove_verdicts(db)
    after = sqlite3.connect(db).execute(
        "SELECT COUNT(*) FROM observation WHERE first_observed_at < datetime('now','-100 days')").fetchone()[0]
    assert before == after == 0


def test_the_plain_report_prints_a_never_run_source_without_crashing(tmp_path: Path):
    """A never-run source has days_since_new = None; a format spec on None raises.

    Measured 2026-12-11: --prove-verdicts passed while the plain report crashed on the box, because the fixture had
    no never-run row. The report must render — for an unknown recency, and this test keeps it that way.
    """
    import sqlite3

    from tools.ops.source_throughput import main

    db = _ledger(tmp_path / "radar.db")
    connection = sqlite3.connect(db)
    connection.execute("DELETE FROM observation WHERE source = 'fresh_a'")
    connection.execute("UPDATE source_state SET enabled = 0 WHERE source_id = 'fresh_a'")
    connection.commit()
    connection.close()
    assert main(["--db", db]) == 0


def _real_shaped_masked_ledger(path: Path) -> str:
    """Live-shaped ledger where louder unrelated conditions used to hide the WARN branches."""
    _ledger(path)
    connection = sqlite3.connect(path)
    old = (NOW - timedelta(days=60)).isoformat()
    recent = (NOW - timedelta(days=1)).isoformat()
    # Undeclared silent source (real news_medcity shape): must be neutralised when proving other branches.
    connection.execute("INSERT INTO observation VALUES (?,?)", ("news_medcity", old))
    connection.execute("INSERT INTO source_state VALUES (?,?,?,?,?,?)",
                       ("news_medcity", "ENABLED", 12, (NOW - timedelta(days=20)).isoformat(), old, 1))
    # Untracked observer (real epo_publication_server shape): observation with no source_state row.
    connection.execute("INSERT INTO observation VALUES (?,?)", ("epo_publication_server", recent))
    # Accepted events-only source (real hkex_news shape): PASS must never mask declared-silent WARN.
    connection.execute("INSERT INTO intel_event VALUES (?,?)", ("hkex_news", "ev_hkex"))
    connection.execute("INSERT INTO source_state VALUES (?,?,?,?,?,?)",
                       ("hkex_news", "ENABLED", 0, NOW.isoformat(), (NOW - timedelta(days=30)).isoformat(), 1))
    connection.commit()
    connection.close()
    return str(path)


def test_each_warn_branch_is_proved_alone_and_names_its_own_reason(tmp_path: Path):
    results = prove_verdicts(_real_shaped_masked_ledger(tmp_path / "radar.db"))
    branches = {item["branch"]: item for item in results}
    assert all(item["ok"] for item in results), results
    declared = branches["DECLARED->WARN"]
    assert declared["got"] == "WARN" and "draeger_official" in declared["detail"]
    assert "silent and declared" in declared["detail"]
    parked = branches["PARKED->WARN"]
    assert parked["got"] == "WARN" and "gehealthcare_official" in parked["detail"]
    assert "are parked" in parked["detail"]
    silent = branches["SILENT->FAIL"]
    assert "went silent without a declared reason" in silent["detail"]
    assert branches["QUIET-UPSTREAM->not FAIL"]["got"] in ("PASS", "WARN")
