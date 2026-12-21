"""Several corpus rows can be the same event; the latency is the **first** time the corpus met it.

`search` ranks matching candidates for the hit it reports. It used to pick the row whose **world date** sat
nearest the sample date (`_rank`). When a later duplicate of the same recall was also inside ±90 days - e.g. a
reissue whose `event_at` falls a day closer to the sample date - that duplicate won, and the report printed the
latency of the duplicate's observation instead of the discovery:

    measured on a synthetic ledger (sample date 2024-02-05): a 2024-02-04 disclosure first observed 2024-02-07
    (3.0 天) beside a later duplicate of the same recall first observed 2026-01-01 → the HEAD ranking printed
    **696.0 天**

`时延` is disclosure → discovery, so among same-event rows the earliest observation (`first_observed_at` /
`first_detected_at`) wins. A same-event row without an observation clock cannot be the discovery while another
same-event row carries one; ties break on world-date distance, then id, so the choice is deterministic. Rows for
**another** event (world date outside ±`SAME_EVENT_DAYS`) never compete, even when they were observed earlier.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from tools.ops.recall_baseline import run

_SCHEMA = """
CREATE TABLE observation (observation_id TEXT, source TEXT, title TEXT,
                          first_observed_at TEXT, event_at TEXT, published_at TEXT);
CREATE TABLE intel_event (event_id TEXT, event_type TEXT, title TEXT,
                          first_detected_at TEXT, event_date TEXT);
"""


def _ledger(tmp_path: Path, observations: list[tuple], events: list[tuple] | None = None) -> Path:
    db = tmp_path / "radar.db"
    connection = sqlite3.connect(db)
    connection.executescript(_SCHEMA)
    connection.executemany("INSERT INTO observation VALUES (?,?,?,?,?,?)", observations)
    connection.executemany("INSERT INTO intel_event VALUES (?,?,?,?,?)", events or [])
    connection.commit()
    connection.close()
    return db


def _baseline(tmp_path: Path, events: list[dict]) -> Path:
    path = tmp_path / "baseline.json"
    path.write_text(json.dumps({"schema": "medradar.recall_baseline.v0",
                                "match_rule": {"scope": "corpus-wide", "same_event_days": 90},
                                "events": events}, ensure_ascii=False), encoding="utf-8")
    return path


# Sample date 2024-02-05; both the original recall and its duplicate are inside ±90 days of it.
_MASIMO = {"id": "masimo-rad97-2024", "date": "2024-02-05", "kind": "safety_event",
           "company_any": ["Masimo"], "product_any": ["Rad-97"],
           "what": "Masimo 脉搏血氧设备召回/安全通告"}


def test_a_later_duplicate_of_the_same_event_does_not_replace_the_first_observation(tmp_path: Path):
    """Disclosed 2024-02-04, first observed 2024-02-07 → 3.0 天, not the duplicate's 696.0 天."""
    db = _ledger(tmp_path, [
        # The discovery: disclosed 2024-02-04, first observed 2024-02-07 → 3.0 days.
        ("obs-early", "openfda_recall", "Masimo Rad-97 recall",
         "2024-02-07T00:00:00Z", "2024-02-04T00:00:00Z", "2024-02-04T00:00:00Z"),
        # A later duplicate of the same recall; its world date (2024-02-05) sits **closer** to the sample
        # date, so the old world-date-nearest ranking picked it and reported its 2026 observation.
        ("obs-dup", "openfda_recall", "Masimo Rad-97 recall reissue",
         "2026-01-01T00:00:00Z", "2024-02-05T00:00:00Z", "2024-02-05T00:00:00Z"),
    ])
    report = run(str(db), str(_baseline(tmp_path, [_MASIMO])))
    item = report["results"][0]

    assert item["found"] is True
    assert item["same_event"] is True
    assert item["best"]["id"] == "obs-early", "the earliest observed same-event row is the discovery"
    assert item["latency_days"] == 3.0
    assert item["latency_basis"] == "published_at→first_observed_at"
    assert report["latency_n"] == 1
    assert report["latency_median_days"] == 3.0
    # What the old ranking printed, recorded so the regression is recognisable if it comes back.
    wrong = (datetime(2026, 1, 1, tzinfo=timezone.utc)
             - datetime(2024, 2, 5, tzinfo=timezone.utc)).total_seconds() / 86400
    # Pinned to the number measured against the HEAD ranking (`git show HEAD:tools/ops/recall_baseline.py`
    # on this same ledger printed 696.0), so a future reader can see exactly what was wrong, not "over 600".
    assert wrong == 696.0, "the duplicate sits 696.0 days after its own disclosure"


def test_a_same_event_row_with_no_observation_clock_cannot_win(tmp_path: Path):
    """The undated-clock row is nearer the sample date, but it has no discovery time to report."""
    db = _ledger(tmp_path, [
        ("obs-with-clock", "openfda_recall", "Masimo Rad-97 recall",
         "2024-02-07T00:00:00Z", "2024-02-04T00:00:00Z", "2024-02-04T00:00:00Z"),
        # World date 2024-02-05 is distance 0 from the sample date; `first_observed_at` is NULL.
        ("obs-no-clock", "openfda_recall", "Masimo Rad-97 recall notice",
         None, "2024-02-05T00:00:00Z", "2024-02-05T00:00:00Z"),
    ])
    report = run(str(db), str(_baseline(tmp_path, [_MASIMO])))
    item = report["results"][0]

    assert item["best"]["id"] == "obs-with-clock"
    assert item["latency_days"] == 3.0
    assert item["latency_missing"] is None
    assert report["latency_median_days"] == 3.0


def test_an_earlier_observation_of_another_event_is_not_this_event(tmp_path: Path):
    """A 2026 row observed before the 2024 discovery is another event, not a faster discovery of this one."""
    db = _ledger(tmp_path, [
        ("obs-same-event", "openfda_recall", "Masimo Rad-97 recall",
         "2024-02-07T00:00:00Z", "2024-02-04T00:00:00Z", "2024-02-04T00:00:00Z"),
        # Observed 2024-02-01 (earlier than the real discovery) but world date 2026-01-01 → outside ±90 days.
        ("obs-other-event", "openfda_recall", "Masimo Rad-97 recall",
         "2024-02-01T00:00:00Z", "2026-01-01T00:00:00Z", "2026-01-01T00:00:00Z"),
    ])
    report = run(str(db), str(_baseline(tmp_path, [_MASIMO])))
    item = report["results"][0]

    assert item["same_event"] is True
    assert item["best"]["id"] == "obs-same-event"
    assert item["latency_days"] == 3.0
    assert report["other_event"] == 0


def test_ties_on_observation_time_break_on_world_date_distance(tmp_path: Path):
    """Two same-event rows seen at the same instant: the one nearer the sample date is reported."""
    db = _ledger(tmp_path, [
        ("obs-far", "openfda_recall", "Masimo Rad-97 recall",
         "2024-02-10T00:00:00Z", "2024-02-01T00:00:00Z", "2024-02-01T00:00:00Z"),
        ("obs-near", "openfda_recall", "Masimo Rad-97 recall",
         "2024-02-10T00:00:00Z", "2024-02-05T00:00:00Z", "2024-02-05T00:00:00Z"),
    ])
    report = run(str(db), str(_baseline(tmp_path, [_MASIMO])))
    item = report["results"][0]

    assert item["best"]["id"] == "obs-near", "same clock; world date distance 0 beats 4"
    assert item["latency_days"] == 5.0


def test_an_intel_event_duplicate_observed_later_does_not_win(tmp_path: Path):
    """The rule spans both tables: an observation's discovery beats a later intel_event duplicate."""
    db = _ledger(
        tmp_path,
        [("obs-early", "openfda_recall", "Masimo Rad-97 recall",
          "2024-02-07T00:00:00Z", "2024-02-04T00:00:00Z", "2024-02-04T00:00:00Z")],
        [("evt-dup", "safety_notice", "Masimo Rad-97 recall notice",
          "2026-01-01T00:00:00Z", "2024-02-05T00:00:00Z")],
    )
    report = run(str(db), str(_baseline(tmp_path, [_MASIMO])))
    item = report["results"][0]

    assert item["best"]["kind"] == "observation"
    assert item["best"]["id"] == "obs-early"
    assert item["latency_days"] == 3.0
