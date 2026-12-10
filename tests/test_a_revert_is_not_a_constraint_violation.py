"""Round 722: a source that returns to an earlier payload must not lose the record.

`observation_version` is keyed by (observation_id, content_hash) and `make_version_id` derives the id from the
same pair, so A -> B -> A asks for a version row that already exists. Before this change the plain INSERT raised

    IntegrityError: UNIQUE constraint failed: observation_version.observation_id,
                    observation_version.content_hash

and the exception left the record unrecorded. Measured on the production cycle of 2026-12-10T17:24Z: europepmc
reported 3 such RECORD_ERRORs and preprints 4, while `records_failed` stayed 0 - the source looked healthy and
the records were gone. That is the failure shape this file exists to prevent: a counter that is true about the
wrong question.

The tests pin the three behaviours that matter: the revert is recorded, the version row is reused rather than
duplicated, and the observation's pointer moves back to the stored version.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from medradar.radar.classify import RuleMapper
from medradar.radar.ledger import ObservationLedger
from medradar.radar.records import MAPPING_VERSION, RawRecord
from medradar.radar.taxonomy import load_taxonomy

CONFIG_DIR = Path(__file__).resolve().parents[1] / "config" / "radar"


def _record(title: str, abstract: str) -> RawRecord:
    return RawRecord(
        source="europepmc",
        source_record_id="epmc:MED:43134071",
        record_type="publication",
        official_identifier="43134071",
        title=title,
        url="https://example.test/epmc/43134071",
        published_at="2026-12-01",
        published_at_precision="date",
        payload={"title": title, "abstract": abstract},
        text=f"{title} {abstract}",
    )


def _ledger(tmp_path) -> ObservationLedger:
    handle = ObservationLedger(tmp_path / "radar.db")
    handle.ensure_source("europepmc", label="Europe PMC", adapter_version="a1", cadence_hours=24)
    return handle


def _record_it(ledger: ObservationLedger, record: RawRecord, run: str, second: str = "00"):
    mapping = RuleMapper(load_taxonomy(str(CONFIG_DIR))).map(record)
    return ledger.record_observation(
        record, mapping, run_id=run, adapter_version="a1", mapping_version=MAPPING_VERSION,
        # Change identity is (observation, state, second), so two transitions of the same state inside one second
        # would share an id. The tests space them the way a real cycle does; the granularity itself is K-70.
        seen_at=f"2026-12-10T00:00:{second}+00:00",
    )


def test_a_payload_that_returns_to_an_earlier_content_is_recorded_not_rejected(tmp_path):
    """A -> B -> A. The third write used to raise, and the record it carried was lost."""
    ledger = _ledger(tmp_path)
    first = _record_it(ledger, _record("A title", "first abstract"), "run-a", "01")
    second = _record_it(ledger, _record("B title", "second abstract"), "run-b", "02")
    third = _record_it(ledger, _record("A title", "first abstract"), "run-c", "03")

    assert first.version_id != second.version_id
    assert third.version_id == first.version_id, "the content is the version: A's row is reused"
    assert third.previous_version_id == second.version_id, "the change row still says what it moved from"
    assert third.state == "UPDATED"

    row = ledger.one("SELECT content_hash, latest_version_id, version_count FROM observation WHERE observation_id=?",
                     (first.observation_id,))
    assert row["latest_version_id"] == first.version_id, "the observation points at the content it now holds"
    assert row["version_count"] == 2, "two stored payloads, three transitions"


def test_the_revert_does_not_duplicate_the_version_row(tmp_path):
    ledger = _ledger(tmp_path)
    first = _record_it(ledger, _record("A title", "first abstract"), "run-a", "01")
    _record_it(ledger, _record("B title", "second abstract"), "run-b", "02")
    _record_it(ledger, _record("A title", "first abstract"), "run-c", "03")

    versions = ledger.con.execute(
        "SELECT content_hash, count(*) FROM observation_version WHERE observation_id=? GROUP BY 1",
        (first.observation_id,),
    ).fetchall()
    assert len(versions) == 2
    assert all(count == 1 for _hash, count in versions), "one row per content hash, which the schema requires"


def test_three_transitions_produce_three_change_rows(tmp_path):
    """History is transitions; the version table is content. They are allowed to differ in length."""
    ledger = _ledger(tmp_path)
    first = _record_it(ledger, _record("A title", "first abstract"), "run-a", "01")
    _record_it(ledger, _record("B title", "second abstract"), "run-b", "02")
    _record_it(ledger, _record("A title", "first abstract"), "run-c", "03")

    states = ledger.con.execute(
        "SELECT change_state, count(*) FROM observation_change WHERE observation_id=? GROUP BY 1",
        (first.observation_id,),
    ).fetchall()
    assert dict(states) == {"NEW": 1, "UPDATED": 2}
    assert sum(count for _state, count in states) == 3


def test_a_genuinely_new_payload_still_appends_a_version(tmp_path):
    """The fix must not collapse B into A: different content is a different version, still."""
    ledger = _ledger(tmp_path)
    first = _record_it(ledger, _record("A title", "first abstract"), "run-a", "01")
    second = _record_it(ledger, _record("B title", "second abstract"), "run-b", "02")
    assert second.version_id != first.version_id
    assert ledger.one("SELECT version_count FROM observation WHERE observation_id=?",
                      (first.observation_id,))["version_count"] == 2



