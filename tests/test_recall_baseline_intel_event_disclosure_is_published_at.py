"""An intel event's latency was occurrence -> discovery, not disclosure -> discovery.

`intel_event` carries three clocks: `event_date` (when the thing happened), `source_published_at` (when the source
published it) and `first_detected_at` (when we first saw it). `medradar/radar/latency.py` reads
`source_published_at or event_date` for the disclosure side; `medradar/radar/api.py` and `tools/ops/upstream_lag.py`
read the same pair. `tools/ops/recall_baseline.py` read `event_date` alone.

So the same ledger answered 「披露到发现的延迟」 two ways: an observation (`published_at` → `first_observed_at`,
disclosure first) and an intel event (`event_date` → `first_detected_at`, occurrence first). Where a source publishes
after the event - a recall initiated 2024-02-15 and posted 2024-02-20 - the intel-event number was inflated by the
gap, and it is the *disclosure* delay the founder measures.

Now: `source_published_at` → `first_detected_at`, falling back to `event_date` when `source_published_at` is absent
or not a date. `world_date` (which decides 「同一件事」) is still `event_date` — the world date is when the thing
happened, which is a different question from when it became public.

The production ledger is not on this machine, so no production latency median was recomputed here; the R20 numbers
(8/10 keyword coverage, 1/10 same event) never read the latency column and are unaffected.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from tools.ops.recall_baseline import run

_BASELINE_FILE = Path(__file__).resolve().parents[1] / "docs" / "radar" / "RECALL_BASELINE_V0.json"

_SCHEMA_WITH_PUBLISHED = """
CREATE TABLE observation (observation_id TEXT, source TEXT, title TEXT,
                          first_observed_at TEXT, event_at TEXT, published_at TEXT);
CREATE TABLE intel_event (event_id TEXT, event_type TEXT, title TEXT,
                          first_detected_at TEXT, event_date TEXT, source_published_at TEXT);
"""

# A slim fixture: the column does not exist at all, which is how the other recall-baseline tests build the table.
_SCHEMA_WITHOUT_PUBLISHED = """
CREATE TABLE observation (observation_id TEXT, source TEXT, title TEXT,
                          first_observed_at TEXT, event_at TEXT, published_at TEXT);
CREATE TABLE intel_event (event_id TEXT, event_type TEXT, title TEXT,
                          first_detected_at TEXT, event_date TEXT);
"""

_MASIMO = {"id": "masimo-rad97-2024", "date": "2024-05-01", "kind": "safety_event",
           "company_any": ["Masimo"], "product_any": ["Rad-97"],
           "what": "Masimo 脉搏血氧设备召回/安全通告"}


def _baseline(tmp_path: Path) -> Path:
    path = tmp_path / "baseline.json"
    path.write_text(json.dumps({"schema": "medradar.recall_baseline.v0",
                                "match_rule": {"scope": "corpus-wide", "same_event_days": 90},
                                "events": [_MASIMO]}, ensure_ascii=False), encoding="utf-8")
    return path


def _db(tmp_path: Path, schema: str, events: list[tuple]) -> Path:
    db = tmp_path / "radar.db"
    connection = sqlite3.connect(db)
    connection.executescript(schema)
    placeholders = ",".join("?" * len(events[0]))
    connection.executemany(f"INSERT INTO intel_event VALUES ({placeholders})", events)
    connection.commit()
    connection.close()
    return db


def test_an_intel_event_measures_source_published_at_to_first_detected_at(tmp_path: Path):
    """Occurred 2024-04-20, published 2024-04-21, first detected 2024-04-22 → **1.0 day**, not 2.0."""
    db = _db(tmp_path, _SCHEMA_WITH_PUBLISHED, [
        ("evt-1", "safety_event", "Masimo Rad-97 recall notice",
         "2024-04-22T00:00:00Z", "2024-04-20T00:00:00Z", "2024-04-21T00:00:00Z")])
    item = run(str(db), str(_baseline(tmp_path)))["results"][0]

    assert item["found"] is True
    assert item["same_event"] is True
    assert item["latency_days"] == 1.0, "disclosure is when the source published it, not when it happened"
    assert item["latency_basis"] == "source_published_at→first_detected_at"


def test_the_world_date_of_an_intel_event_is_still_the_event_date(tmp_path: Path):
    """「同一件事」 asks when it happened; the latency column asks when it became public. Two clocks, two jobs."""
    db = _db(tmp_path, _SCHEMA_WITH_PUBLISHED, [
        ("evt-1", "safety_event", "Masimo Rad-97 recall notice",
         "2024-04-22T00:00:00Z", "2024-04-20T00:00:00Z", "2024-04-21T00:00:00Z")])
    item = run(str(db), str(_baseline(tmp_path)))["results"][0]

    assert item["world_date"] == "2024-04-20", "the world date is unchanged by the latency fix"


def test_a_missing_source_published_at_falls_back_to_event_date(tmp_path: Path):
    db = _db(tmp_path, _SCHEMA_WITH_PUBLISHED, [
        ("evt-1", "pma_supplement", "Masimo Rad-97 PMA supplement",
         "2024-04-22T00:00:00Z", "2024-04-20T00:00:00Z", None)])
    item = run(str(db), str(_baseline(tmp_path)))["results"][0]

    assert item["latency_days"] == 2.0
    assert item["latency_basis"] == "event_date→first_detected_at"


def test_a_malformed_source_published_at_falls_back_to_event_date(tmp_path: Path):
    db = _db(tmp_path, _SCHEMA_WITH_PUBLISHED, [
        ("evt-1", "pma_supplement", "Masimo Rad-97 PMA supplement",
         "2024-04-22T00:00:00Z", "2024-04-20T00:00:00Z", "not-a-date")])
    item = run(str(db), str(_baseline(tmp_path)))["results"][0]

    assert item["latency_days"] == 2.0, "one unparseable clock must not blank a latency the row can still support"
    assert item["latency_basis"] == "event_date→first_detected_at"


def test_a_fixture_intel_event_table_without_the_column_still_runs(tmp_path: Path):
    """Production has `source_published_at` (store.py builds the table); slim fixtures do not - so ask the schema."""
    db = _db(tmp_path, _SCHEMA_WITHOUT_PUBLISHED, [
        ("evt-1", "pma_supplement", "Masimo Rad-97 PMA supplement",
         "2024-04-22T00:00:00Z", "2024-04-20T00:00:00Z")])
    item = run(str(db), str(_baseline(tmp_path)))["results"][0]

    assert item["found"] is True, "a table without the column must not be an OperationalError"
    assert item["latency_days"] == 2.0
    assert item["latency_basis"] == "event_date→first_detected_at"


def test_the_declared_latency_rule_names_source_published_at():
    """The sample file is what a reader checks the number against; it has to describe the pair the tool reads."""
    rule = json.loads(_BASELINE_FILE.read_text(encoding="utf-8"))["match_rule"]["latency"]
    assert "source_published_at" in rule, "the declared latency rule must name the intel-event disclosure clock"
    assert "event_date" in rule, "the fallback must be declared too"
    assert "first_detected_at" in rule
