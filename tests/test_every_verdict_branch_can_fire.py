"""R56: prove every verdict branch, not just the loud one.

R55 proved `STALE-HEAD` fires on a copy of the live ledger. The other three branches - `QUIET-UPSTREAM`,
`feed-hit-rate`, `RETIRED` - were covered only by unit tests with synthetic fixtures. A branch that has never fired on
real data shapes is a branch nobody can trust, and "everything is OK" is indistinguishable from "this verdict cannot
happen".
"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tools.ops import verification_coverage

NOW = datetime.now(timezone.utc)


def _ledger(path: Path) -> str:
    """A small ledger shaped like the real one: one busy source, one thin source, one retired source."""
    connection = sqlite3.connect(path)
    connection.execute("CREATE TABLE intel_event (event_id TEXT, source_id TEXT, source_published_at TEXT,"
                       " event_date TEXT, first_detected_at TEXT, last_verified_at TEXT)")
    # busy: 6 publication days one apart, verified an hour ago
    for index in range(6):
        day = (NOW - timedelta(days=index + 1)).isoformat()
        connection.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?)",
                           (f"b{index}", "busy", day, day, day, (NOW - timedelta(hours=1)).isoformat()))
    # thin: 2 events, no rhythm
    for index in range(2):
        day = (NOW - timedelta(days=90 - index)).isoformat()
        connection.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?)",
                           (f"t{index}", "news_mdo", day, day, day, (NOW - timedelta(hours=1)).isoformat()))
    # retired: one old event
    connection.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?)",
                       ("r0", "news_medcity", "2026-12-03", "2026-12-03", "2026-12-03",
                        (NOW - timedelta(hours=2)).isoformat()))
    connection.commit()
    connection.close()
    return str(path)


def test_every_verdict_branch_fires_on_a_real_shaped_ledger(tmp_path: Path):
    db = _ledger(tmp_path / "radar.db")
    results = verification_coverage.prove_verdicts(db)
    branches = {item["branch"]: item for item in results}
    assert set(branches) == {"STALE-HEAD", "QUIET-UPSTREAM", "feed-hit-rate", "RETIRED"}
    for branch, item in branches.items():
        assert item["ok"], f"{branch} did not fire: {item}"
        assert item["got"] == item["expected"]


def test_the_retired_branch_survives_extreme_aging(tmp_path: Path):
    """A retired source has no producer, so its head is naturally old - it must never become STALE-HEAD."""
    db = _ledger(tmp_path / "radar.db")
    results = verification_coverage.prove_verdicts(db)
    retired = next(item for item in results if item["branch"] == "RETIRED")
    assert retired["got"] == "RETIRED"
    assert "400d" in retired["note"]


def test_the_proof_runs_on_copies(tmp_path: Path):
    db = _ledger(tmp_path / "radar.db")
    before = sqlite3.connect(db).execute(
        "SELECT COUNT(*) FROM intel_event WHERE last_verified_at < datetime('now','-30 days')").fetchone()[0]
    verification_coverage.prove_verdicts(db)
    after = sqlite3.connect(db).execute(
        "SELECT COUNT(*) FROM intel_event WHERE last_verified_at < datetime('now','-30 days')").fetchone()[0]
    assert before == after == 0, "the proof must never age the source ledger"
