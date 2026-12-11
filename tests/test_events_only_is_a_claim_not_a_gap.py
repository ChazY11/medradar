"""R39: `EVENTS-ONLY` is a design choice for immutable facts and a gap for everything else.

Measured 2026-12-11 on the production ledger:

    ledger sources        85,911 observation_version rows · 85,942 observation_change rows
    events-only sources           0 version rows · 0 change rows

Seven of nineteen event-producing sources write only `intel_event`: 510(k), PMA, recalls, MAUDE, SEC filings, HKEX
and cninfo announcements. For those, "what changed about this record?" has no answer - there is no history at all.

For most of them that is correct rather than missing: a clearance is a clearance, a recall is a recall, a filing is
filed. A new fact arrives as a new record; nothing is edited into something else. Recording versions for them would
store the same bytes twice and call it history.

The tests pin the two halves of that judgement, because the same verdict must mean different things:

* a source on `IMMUTABLE_FACT_SOURCES` -> reported, not warned. `EVENTS-ONLY` here is an explained design.
* an events-only source nobody explained -> still WARN. That is the case where a missing history might be a bug.
* and the claim itself is falsifiable: if a source's records turn out to be editable (an upstream correction we
  would miss), it belongs out of that set, and the doc says what the loss would be.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

from medradar.radar.health import PASS, WARN, _source_throughput
from medradar.radar.throughput import IMMUTABLE_FACT_SOURCES, measure

NOW = datetime(2026, 12, 11, 3, 0, tzinfo=timezone.utc)


class _Ledger:
    def __init__(self, path: Path) -> None:
        self.path = path


def _db(path: Path, *, events_for: str | None = None, events: int = 3) -> str:
    connection = sqlite3.connect(path)
    connection.execute("CREATE TABLE observation (source TEXT, first_observed_at TEXT)")
    connection.execute("CREATE TABLE source_state (source_id TEXT, access_state TEXT,"
                       " consecutive_failures INTEGER, last_success_check_at TEXT, first_success_at TEXT)")
    connection.execute("CREATE TABLE intel_event (source_id TEXT, event_id TEXT)")
    connection.execute("INSERT INTO observation VALUES (?,?)", ("observer", NOW.isoformat()))
    connection.execute("INSERT INTO source_state VALUES (?,?,?,?,?)",
                       ("observer", "ENABLED", 0, NOW.isoformat(), NOW.isoformat()))
    if events_for:
        connection.execute("INSERT INTO source_state VALUES (?,?,?,?,?)",
                           (events_for, "ENABLED", 0, NOW.isoformat(), NOW.isoformat()))
        connection.executemany("INSERT INTO intel_event VALUES (?,?)",
                               [(events_for, f"e{i}") for i in range(events)])
    connection.commit()
    connection.close()
    return str(path)


def test_the_registry_names_a_reason_for_every_accepted_source():
    """An accepted source without a written reason is an exemption, not a judgement."""
    assert IMMUTABLE_FACT_SOURCES, "the registry must not be empty"
    for source, reason in IMMUTABLE_FACT_SOURCES.items():
        assert reason.strip(), source
        assert len(reason) > 12, f"{source}: the reason is too short to be checkable"


def test_an_accepted_events_only_source_is_reported_not_warned(tmp_path: Path):
    accepted = sorted(IMMUTABLE_FACT_SOURCES)[0]
    db = _db(tmp_path / "r.db", events_for=accepted)
    report = measure(db, now=NOW)
    assert accepted in report["events_only_accepted"]
    check = _source_throughput(_Ledger(Path(db)), NOW)
    assert check["status"] == PASS
    assert accepted in check["detail"]
    assert "immutable facts" in check["detail"]


def test_an_unexplained_events_only_source_still_warns(tmp_path: Path):
    db = _db(tmp_path / "r.db", events_for="mystery_feed")
    report = measure(db, now=NOW)
    assert report["events_only_unexplained"] == ["mystery_feed"]
    check = _source_throughput(_Ledger(Path(db)), NOW)
    assert check["status"] == WARN
    assert "unexplained" in check["detail"]


def test_the_two_groups_do_not_overlap(tmp_path: Path):
    accepted = sorted(IMMUTABLE_FACT_SOURCES)[0]
    connection = sqlite3.connect(tmp_path / "r.db")
    connection.close()
    db = _db(tmp_path / "r2.db", events_for=accepted)
    # add an unexplained one to the same ledger
    connection = sqlite3.connect(db)
    connection.execute("INSERT INTO source_state VALUES (?,?,?,?,?)",
                       ("mystery_feed", "ENABLED", 0, NOW.isoformat(), NOW.isoformat()))
    connection.execute("INSERT INTO intel_event VALUES (?,?)", ("mystery_feed", "e1"))
    connection.commit()
    connection.close()
    report = measure(db, now=NOW)
    assert set(report["events_only_accepted"]).isdisjoint(report["events_only_unexplained"])


def test_a_row_carries_the_semantics_that_justify_it(tmp_path: Path):
    accepted = sorted(IMMUTABLE_FACT_SOURCES)[0]
    report = measure(_db(tmp_path / "r.db", events_for=accepted), now=NOW)
    row = next(item for item in report["rows"] if item["source"] == accepted)
    assert row["accepted_events_only"] is True
    assert row["record_semantics"] == IMMUTABLE_FACT_SOURCES[accepted]
