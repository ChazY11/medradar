"""R42: a single ingestion median blends "we caught up on old records" with "we saw this fast".

Measured 2026-12-11 on the 111 exact-timestamp observations:

    published within the last 7 days   18 samples   median    29.16 h   (min 0.16 h)
    published earlier (catch-up)       93 samples   median   941 h      (~39 days)

The single number R40 put on the page was 611 h - an artefact of mixing them. Neither half is the other, and the
question "how fast does a new record reach us?" is answered only by the first: **29.16 h**, not 611 and not 941.

The split also exposes a cause worth chasing rather than a vague lag: cninfo declares a 6-hour cadence and still
shows a 29.16 h median, with observations arriving in bursts (61 on the first pass, then one or two per run). So 29 h
is not the scanner's rhythm - something between publication and the source's own index is slower than the rhythm we
pay for. That is the next round's measurement, not this round's claim.

Two rules encoded: the two halves are reported separately (never averaged), and a half with no samples says so
instead of printing zero.
"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from statistics import median

from medradar.radar.latency import ingestion


def _ledger(path: Path, rows: list[tuple[str, str]]) -> str:
    """rows: (published_at, first_observed_at), all with a time component."""
    connection = sqlite3.connect(path)
    connection.execute("CREATE TABLE observation (source TEXT, published_at TEXT,"
                       " published_at_precision TEXT, first_observed_at TEXT, discovery_phase TEXT)")
    connection.executemany("INSERT INTO observation VALUES ('s', ?, 'date', ?, 'live')",
                           [(published, observed) for published, observed in rows])
    connection.commit()
    connection.close()
    return str(path)


def test_recent_publications_and_catch_up_are_reported_separately(tmp_path: Path):
    now = datetime.now(timezone.utc)
    recent = (now - timedelta(hours=2)).isoformat(timespec="seconds")
    four_hours_ago = (now - timedelta(hours=4)).isoformat(timespec="seconds")
    older = (now - timedelta(days=40)).isoformat(timespec="seconds")
    db = _ledger(tmp_path / "radar.db", [
        (recent, (now - timedelta(hours=1)).isoformat(timespec="seconds")),        # 1 h, live
        (four_hours_ago, (now - timedelta(hours=2)).isoformat(timespec="seconds")),  # 2 h, live
        (older, (now - timedelta(days=1)).isoformat(timespec="seconds")),          # ~959 h, catch-up
    ])
    data = ingestion(db)
    assert data["available"] is True
    assert data["live"]["samples"] == 2
    assert data["live"]["median_hours"] == 1.5
    assert data["catch_up"]["samples"] == 1
    assert data["catch_up"]["median_hours"] > 900
    # The headline number must not be the blend.
    assert data["exact_median_hours"] != data["live"]["median_hours"]


def test_no_recent_samples_says_so_instead_of_printing_zero(tmp_path: Path):
    now = datetime.now(timezone.utc)
    older = (now - timedelta(days=40)).isoformat(timespec="seconds")
    db = _ledger(tmp_path / "radar.db", [
        (older, (now - timedelta(days=1)).isoformat(timespec="seconds")),
    ])
    data = ingestion(db)
    assert data["live"]["samples"] == 0
    assert data["live"]["median_hours"] is None


def test_the_window_is_a_parameter_so_it_can_be_argued_about(tmp_path: Path):
    now = datetime.now(timezone.utc)
    ten_days = (now - timedelta(days=10)).isoformat(timespec="seconds")
    db = _ledger(tmp_path / "radar.db", [
        (ten_days, (now - timedelta(days=9)).isoformat(timespec="seconds")),
    ])
    assert ingestion(db, live_days=7)["live"]["samples"] == 0
    assert ingestion(db, live_days=14)["live"]["samples"] == 1
