"""One identity for one record, and history that cannot attach to a row that does not exist.

Round 721. Two defects, one cause:

* six `tools/ops/scan_*.py` writers derived `observation_id` from `sha256(source|record_id|payload)`, while the
  ledger derives it from `sha256(source|record_id)`. Measured on production `radar.db` 2026-12-11: **1,357 of
  82,426 observations** carried an id the ledger could not compute.
* `record_observation()`'s `INSERT OR IGNORE` then discarded the insert against `UNIQUE(source, source_record_id)`
  and wrote a version, a change row and a status row under the phantom id anyway. The reclassifier re-processed the
  same 500 records every batch and appended 500 more orphan change rows each time: **542,605 orphan change rows,
  623,674 orphan status rows, 500 orphan versions**, `ledger_integrity = FAIL` that could never clear.

The defect is reproduced here the way the writers actually did it - `INSERT`, not `UPDATE` - because the ledger's
own `trg_obs_identity_immutable` trigger already refuses to let an identity be rewritten:

    observation identity and first_observed_at are immutable

That trigger is why the repair in `tools/ops/repair_observation_ids.py` has to suspend the guards inside one
transaction, and why the CLI refuses to run without `--allow-append-only-rewrite`.
"""

from __future__ import annotations

import sqlite3

import pytest

from medradar.radar.classify import RuleMapper
from medradar.radar.ledger import LedgerIdentityConflict, ObservationLedger
from medradar.radar.records import MAPPING_VERSION, RawRecord
from medradar.radar.records import observation_id as ledger_observation_id
from medradar.radar.taxonomy import load_taxonomy
from tools.ops.repair_observation_ids import canonical, measure, repair, verify
from tools.ops.version_row import canonical_observation_id

CONFIG_DIR = __import__("pathlib").Path(__file__).resolve().parents[1] / "config" / "radar"


def _record(source: str = "uspto_patents", record_id: str = "US1234567:Boston Scientific") -> RawRecord:
    return RawRecord(
        source=source,
        source_record_id=record_id,
        record_type="patent_grant",
        title="Electrode array for cardiac mapping",
        url="https://example.test/patent",
        payload={"patent_id": "US1234567", "owner": "Boston Scientific", "title": "Electrode array"},
        text="electrode cardiac mapping catheter",
    )


def _ledger(tmp_path) -> ObservationLedger:
    handle = ObservationLedger(tmp_path / "radar.db")
    handle.ensure_source("uspto_patents", label="USPTO", adapter_version="a1", cadence_hours=24)
    return handle


def _store(ledger: ObservationLedger, record: RawRecord) -> str:
    mapping = RuleMapper(load_taxonomy(str(CONFIG_DIR))).map(record)
    return ledger.record_observation(
        record, mapping, run_id="r1", adapter_version="a1", mapping_version=MAPPING_VERSION,
    ).observation_id


def _insert_as_a_direct_writer(ledger: ObservationLedger, record: RawRecord, obs_id: str) -> None:
    """The shape `scan_patents.py` used: its own id, a version row, a NEW change row, a status row."""
    con = ledger.con
    con.execute(
        "INSERT INTO observation (observation_id, source, source_record_id, record_type, official_identifier,"
        " title, source_url, first_observed_at, ingested_at, observation_origin, backfill_reason,"
        " discovery_phase, event_at, event_at_precision, published_at, published_at_precision,"
        " source_updated_at, source_updated_at_precision, last_checked_at, last_checked_run_id, content_hash,"
        " latest_version_id, version_count, observation_status, processing_state)"
        " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (obs_id, record.source, record.source_record_id, record.record_type, record.official_identifier,
         record.title, record.url, "2026-12-09T23:29:25+00:00", "2026-12-09T23:29:25+00:00", "BACKFILLED",
         "grants existed before we looked", "HISTORICAL_BACKFILL", None, "unknown", None, "unknown",
         None, "unknown", "2026-12-09T23:29:25+00:00", "r-writer", "digest", "version", 1, "ACTIVE",
         "PUBLISHED"),
    )
    con.execute(
        "INSERT INTO observation_version (version_id, observation_id, version_seq, captured_at, change_state,"
        " content_hash, payload, payload_bytes, adapter_version)"
        " VALUES (?,?,?,?,?,?,?,?,?)",
        ("v-" + obs_id, obs_id, 1, "2026-12-09T23:29:25+00:00", "NEW", "digest", "{}", 2, "scan-1"),
    )
    con.execute(
        "INSERT INTO observation_change (change_id, observation_id, source, change_state, observed_at,"
        " version_id, previous_version_id, changed_fields, first_observed_at, event_at, event_at_precision,"
        " published_at, published_at_precision, record_type, title, url, run_id, discovery_phase)"
        " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        ("c-" + obs_id, obs_id, record.source, "NEW", "2026-12-09T23:29:25+00:00", "v-" + obs_id, None, None,
         "2026-12-09T23:29:25+00:00", None, "unknown", None, "unknown", record.record_type, record.title,
         record.url, "r-writer", "HISTORICAL_BACKFILL"),
    )
    con.execute(
        "INSERT INTO observation_status_history (observation_id, changed_at, status, run_id, note)"
        " VALUES (?,?,?,?,?)",
        (obs_id, "2026-12-09T23:29:25+00:00", "ACTIVE", "r-writer", "first observation"),
    )
    con.commit()


def test_one_definition_of_identity_across_the_ledger_and_the_direct_writers():
    """`source|record_id`, never the payload. Two definitions is the whole defect."""
    source, record_id = "uspto_patents", "US1234567:Boston Scientific"
    assert canonical(source, record_id) == ledger_observation_id(source, record_id)
    assert canonical(source, record_id) == canonical_observation_id(source, record_id)
    # The payload is the content hash: the same record with different content keeps its identity.
    assert canonical(source, record_id) != canonical(source, record_id + " ")


def test_record_observation_refuses_a_row_stored_under_an_id_the_ledger_would_not_derive(tmp_path):
    """A silent `INSERT OR IGNORE` is indistinguishable from a successful insert, so it is no longer silent."""
    ledger = _ledger(tmp_path)
    record = _record()
    canonical_id = canonical(record.source, record.source_record_id)
    fake = "b" * 32
    assert fake != canonical_id
    _insert_as_a_direct_writer(ledger, record, fake)
    before = {
        table: ledger.con.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
        for table in ("observation_version", "observation_change", "observation_status_history")
    }

    with pytest.raises(LedgerIdentityConflict) as caught:
        _store(ledger, record)

    message = str(caught.value)
    assert fake in message and canonical_id in message, "the refusal must name both ids"
    assert "repair_observation_ids" in message, "the refusal must name the repair"

    after = {
        table: ledger.con.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
        for table in ("observation_version", "observation_change", "observation_status_history")
    }
    assert after == before, "the refusal must not leave history behind for a row it did not write"


def test_repair_moves_the_row_and_deletes_history_with_no_parent(tmp_path):
    """Order matters: delete the orphaned history first, or the migration makes it look legitimate."""
    ledger = _ledger(tmp_path)
    record = _record()
    canonical_id = canonical(record.source, record.source_record_id)
    fake = "c" * 32
    _insert_as_a_direct_writer(ledger, record, fake)

    # What the reclassifier left behind: history written under the canonical id no observation has.
    ledger.con.execute(
        "INSERT INTO observation_change (change_id, observation_id, source, change_state, observed_at,"
        " version_id, previous_version_id, changed_fields, first_observed_at, event_at, event_at_precision,"
        " published_at, published_at_precision, record_type, title, url, run_id, discovery_phase)"
        " SELECT 'phantom-change', ?, source, 'NEW', observed_at, version_id, previous_version_id,"
        " changed_fields, first_observed_at, event_at, event_at_precision, published_at,"
        " published_at_precision, record_type, title, url, 'reclassify:test', discovery_phase"
        " FROM observation_change WHERE observation_id = ? LIMIT 1",
        (canonical_id, fake),
    )
    ledger.con.execute(
        "INSERT INTO observation_status_history (observation_id, changed_at, status, run_id)"
        " VALUES (?, '2026-12-10T00:00:00+00:00', 'ACTIVE', 'reclassify:test')", (canonical_id,))
    ledger.con.execute(
        "INSERT INTO observation_version (version_id, observation_id, version_seq, captured_at,"
        " change_state, content_hash, payload, payload_bytes, adapter_version)"
        " VALUES ('phantom-version', ?, 1, '2026-12-10T00:00:00+00:00', 'NEW', 'deadbeef', '{}', 2,"
        " 'reclassify')",
        (canonical_id,),
    )
    ledger.con.commit()

    before = measure(ledger.con)
    assert before["mismatched_total"] == 1
    assert before["orphans_total"] == 3, "the phantom change, status and version row"
    assert before["orphans"]["observation_version"] == 1, "the phantom version row"

    repair(ledger.con, before)
    checked = verify(ledger.con)
    assert checked["ok"], checked["after"]
    assert checked["after"]["mismatched_total"] == 0
    assert checked["after"]["orphans_total"] == 0

    ids = {row[0] for row in ledger.con.execute("SELECT observation_id FROM observation")}
    assert ids == {canonical_id}, "the observation moved to the id the ledger derives"
    assert ledger.con.execute(
        "SELECT count(*) FROM observation_change WHERE change_id = 'phantom-change'"
    ).fetchone()[0] == 0, "history with no parent is deleted, not re-attached"
    assert ledger.con.execute(
        "SELECT count(*) FROM observation_change WHERE observation_id = ?", (canonical_id,)
    ).fetchone()[0] == 1, "the observation's own change row survives the move"


def test_the_repair_reinstates_the_guards_it_suspended(tmp_path):
    """A database that comes out of the repair without `trg_no_delete` is a different database."""
    ledger = _ledger(tmp_path)
    record = _record()
    _insert_as_a_direct_writer(ledger, record, "e" * 32)
    guards_before = {row[0] for row in ledger.con.execute(
        "SELECT name FROM sqlite_master WHERE type='trigger'")}
    repair(ledger.con, measure(ledger.con))
    guards_after = {row[0] for row in ledger.con.execute(
        "SELECT name FROM sqlite_master WHERE type='trigger'")}
    assert guards_after == guards_before
    with pytest.raises(sqlite3.IntegrityError):
        ledger.con.execute("DELETE FROM observation_change")


def test_repair_is_a_no_op_on_a_consistent_ledger(tmp_path):
    ledger = _ledger(tmp_path)
    _store(ledger, _record())
    before = measure(ledger.con)
    assert before["mismatched_total"] == 0 and before["orphans_total"] == 0
    result = repair(ledger.con, before)
    assert result["moved"]["observations"] == 0
    assert all(count == 0 for count in result["deleted"].values())
    assert verify(ledger.con)["ok"]


def test_the_repair_refuses_to_overwrite_an_existing_canonical_row(tmp_path):
    """Two rows for one (source, record_id) would be a worse state than the one being repaired."""
    ledger = _ledger(tmp_path)
    record = _record()
    canonical_id = canonical(record.source, record.source_record_id)
    _insert_as_a_direct_writer(ledger, record, "d" * 32)
    # An unrelated row that already occupies the id the repair would move to.
    ledger.con.execute(
        "INSERT INTO observation (observation_id, source, source_record_id, record_type, title,"
        " first_observed_at, ingested_at, observation_origin, discovery_phase, last_checked_at,"
        " content_hash, latest_version_id, version_count, observation_status, processing_state)"
        " VALUES (?, 'other_source', 'x', 'patent_grant', 't', '2026-12-01T00:00:00+00:00',"
        " '2026-12-01T00:00:00+00:00', 'LIVE', 'INITIAL', '2026-12-01T00:00:00+00:00', 'h', 'v', 1,"
        " 'ACTIVE', 'PUBLISHED')",
        (canonical_id,),
    )
    ledger.con.commit()
    with pytest.raises(SystemExit) as caught:
        repair(ledger.con, measure(ledger.con))
    assert "already exists" in str(caught.value)
    # Nothing was committed: the mis-keyed row is still there and so is the occupied id.
    assert ledger.con.execute("SELECT count(*) FROM observation").fetchone()[0] == 2


def test_a_writer_that_agrees_with_the_ledger_can_still_be_replayed(tmp_path):
    """The fix must not make a second identical collection an error - only a contradictory id is one."""
    ledger = _ledger(tmp_path)
    record = _record()
    first = _store(ledger, record)
    second = _store(ledger, record)
    assert first == second
    assert sqlite3.connect(str(tmp_path / "radar.db")).execute(
        "SELECT count(*) FROM observation").fetchone()[0] == 1
