"""R34: BEHIND becomes a health state, and the three-state choice is the whole argument.

R33 gave the probe a timer and a card on `/ops`. A card is visible to whoever is already looking; a health check
is visible to the patrol script that pages when something is wrong - and a source quietly falling behind is
exactly the failure nobody notices by reading a page each morning.

The tests pin the states, because the easy mistake here is a fourth state that pretends to be the first:

* **PASS** only when a recent probe says every source is level with its publisher;
* **FAIL (MAJOR)** when one is BEHIND - not CRITICAL (ledger and pipeline are healthy) but still a failure,
  because "we could not see what was published" is the product failing;
* **UNDETERMINED** - never PASS - when the probe has not run, is unreadable, undated, or older than the window.
  A check that did not run is not evidence that nothing is wrong; turning "I did not look" into "all clear" is the
  defect this repository keeps meeting, including R33's own card that silently never rendered and looked exactly
  like "no news".
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

from medradar.radar.health import FAIL, PASS, SEVERITY_MAJOR, UNDETERMINED, _upstream_lag


class _Ledger:
    """The check only needs `path` - it reads a file next to the ledger, never the ledger itself."""

    def __init__(self, path: Path) -> None:
        self.path = path


def _probe(root: Path, *, age_hours: float = 1.0, rows: list[dict] | None = None,
           checked_at: str | None = None) -> Path:
    stamp = checked_at or (datetime.now(timezone.utc) - timedelta(hours=age_hours)).isoformat(timespec="seconds")
    payload = {"checked_at": stamp, "rows": rows if rows is not None else [
        {"source": "openfda_510k", "upstream_newest": "2026-11-29", "ledger_newest": "2026-11-29",
         "upstream_ahead_days": 0, "verdict": "SAME"},
    ]}
    path = root / "upstream_lag.json"
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return path


def _ledger(root: Path) -> _Ledger:
    db = root / "radar.db"
    sqlite3.connect(db).close()
    return _Ledger(db)


def test_parity_from_a_fresh_probe_is_a_pass(tmp_path: Path):
    _probe(tmp_path)
    check = _upstream_lag(_ledger(tmp_path), datetime.now(timezone.utc))
    assert check["id"] == "upstream_lag"
    assert check["status"] == PASS
    assert "level with their publisher" in check["detail"]


def test_a_behind_source_fails_and_names_itself(tmp_path: Path):
    _probe(tmp_path, rows=[
        {"source": "openfda_510k", "upstream_newest": "2026-11-29", "ledger_newest": "2026-11-29",
         "upstream_ahead_days": 0, "verdict": "SAME"},
        {"source": "openfda_maude", "upstream_newest": "2026-10-30", "ledger_newest": "2026-10-12",
         "upstream_ahead_days": 18, "verdict": "BEHIND"},
    ])
    check = _upstream_lag(_ledger(tmp_path), datetime.now(timezone.utc))
    assert check["status"] == FAIL
    # A lagging feed is the product failing, but the ledger and pipeline are healthy - MAJOR, not CRITICAL.
    assert check["severity"] == SEVERITY_MAJOR
    assert "openfda_maude is 18 day(s) behind" in check["detail"]


def test_no_probe_has_run_is_unknown_not_pass(tmp_path: Path):
    check = _upstream_lag(_ledger(tmp_path), datetime.now(timezone.utc))
    assert check["status"] == UNDETERMINED, "never having looked must not read as all clear"
    assert "No upstream-lag probe has run" in check["detail"]


def test_a_stale_probe_is_unknown_and_says_the_timer_may_be_down(tmp_path: Path):
    _probe(tmp_path, age_hours=30)
    check = _upstream_lag(_ledger(tmp_path), datetime.now(timezone.utc))
    assert check["status"] == UNDETERMINED
    assert "may be down" in check["detail"]


def test_an_undated_probe_cannot_be_used(tmp_path: Path):
    _probe(tmp_path, checked_at="not-a-date")
    check = _upstream_lag(_ledger(tmp_path), datetime.now(timezone.utc))
    assert check["status"] == UNDETERMINED
    assert "cannot be dated" in check["detail"]


def test_an_unreadable_probe_is_unknown(tmp_path: Path):
    (tmp_path / "upstream_lag.json").write_text("{not json", encoding="utf-8")
    check = _upstream_lag(_ledger(tmp_path), datetime.now(timezone.utc))
    assert check["status"] == UNDETERMINED
    assert "cannot be read" in check["detail"]


def test_an_unaskable_source_is_mentioned_but_does_not_fail_the_check(tmp_path: Path):
    """A network hiccup on one source is not evidence that it is behind."""
    _probe(tmp_path, rows=[
        {"source": "openfda_510k", "upstream_newest": "2026-11-29", "ledger_newest": "2026-11-29",
         "upstream_ahead_days": 0, "verdict": "SAME"},
        {"source": "openfda_maude", "upstream_newest": None, "ledger_newest": "2026-10-12",
         "upstream_ahead_days": None, "verdict": "UNKNOWN"},
    ])
    check = _upstream_lag(_ledger(tmp_path), datetime.now(timezone.utc))
    assert check["status"] == PASS
    assert "could not be asked" in check["detail"]


def test_a_local_time_stamp_is_clamped_instead_of_reported_as_negative(tmp_path: Path):
    """Measured 2026-12-11: the tool wrote datetime.now() (local) and both readers said "Probe -7.9 h old".

    A negative age is a clock mismatch; clamping keeps it from looking like a finding. The writer now stamps UTC,
    so this only exercises an older file.
    """
    future = (datetime.now() + timedelta(hours=8)).isoformat(timespec="seconds")
    _probe(tmp_path, checked_at=future)
    check = _upstream_lag(_ledger(tmp_path), datetime.now(timezone.utc))
    assert check["status"] == PASS
    assert check["observed"]["age_hours"] == 0.0
    assert "-" not in check["detail"].split("Probe")[1]
