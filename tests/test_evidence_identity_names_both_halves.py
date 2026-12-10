"""Round 723: evidence identity is (observation, version), so the key must name both.

The graph is append-only by its own triggers — `nodes_no_delete`, `edges_no_delete`, `nodes_no_update`,
`idempotency_no_resubmit` — so an assertion that is recorded stays recorded. That makes the idempotency key the
only place where "is this the same assertion?" is decided.

It used to be `evidence:{version_id}`. A version id is *derived* from observation+digest, but round 721 moved 1,357
observations onto their canonical id and left the stored version ids alone (they are ids, not something to rewrite).
Their evidence attrs then carried the new observation_id while the key stayed the same, and the store did the only
thing an append-only store can: refused.

    TKG: idempotency key 'evidence:92c571e5…e50c0169…' already used for assertion sha256:6b9d65e6…
         (new content hashes to sha256:f6771ace…)

Measured on production 2026-12-11: 20 such errors per `materialize` pass, on a fixed set of records that could
never materialise. The tests below pin the key shape and the behaviour that matters: a record whose observation id
changed produces a second, distinct assertion instead of an error.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from medradar.radar.classify import RuleMapper
from medradar.radar.graph import NODE_EVIDENCE, TechnologyGraph
from medradar.radar.ledger import ObservationLedger
from medradar.radar.records import MAPPING_VERSION, RawRecord
from medradar.radar.taxonomy import load_taxonomy
from medradar.tkg import TKGStore

CONFIG_DIR = Path(__file__).resolve().parents[1] / "config" / "radar"


def _taxonomy():
    return load_taxonomy(str(CONFIG_DIR))


def _ledger(tmp_path: Path) -> ObservationLedger:
    handle = ObservationLedger(tmp_path / "radar.db")
    handle.ensure_source("openfda_device", label="FDA", adapter_version="a1", cadence_hours=24)
    return handle


def _record(ledger: ObservationLedger, k: str = "K240001"):
    record = RawRecord(
        source="openfda_device", source_record_id=f"510k:{k}", official_identifier=k,
        record_type="regulatory_record",
        title="INTELLIVUE MX800 PATIENT MONITOR",
        url=f"https://www.accessdata.fda.gov/scrts/cdrh/cfdocs/cfpmn/pmn.cfm?ID={k}",
        event_at="2026-01-05", event_at_precision="date",
        payload={"k_number": k, "applicant": "Philips Medical Systems", "device_name": "INTELLIVUE MX800"},
        text="patient monitor philips intellivue mx800",
        extra={"organization_hint": "Philips Medical Systems", "product_code": "MHX"},
    )
    return ledger.record_observation(record, RuleMapper(_taxonomy()).map(record),
                                     run_id="r", adapter_version="a1", mapping_version=MAPPING_VERSION)


def _graph(tmp_path: Path) -> TechnologyGraph:
    return TechnologyGraph(TKGStore(str(tmp_path / "graph.db")), _taxonomy())


def test_the_evidence_key_names_the_observation_and_the_version(tmp_path):
    ledger = _ledger(tmp_path)
    outcome = _record(ledger)
    graph = _graph(tmp_path)
    graph.materialize(ledger, limit=50, log=lambda _m: None)

    key = f"evidence:{outcome.observation_id}:{outcome.version_id}"
    row = graph.store.conn.execute(
        "SELECT count(*) FROM idempotency WHERE idempotency_key = ?", (key,)).fetchone()[0]
    assert row == 1, "the assertion is keyed by both halves of its identity"


def test_one_version_under_two_observation_ids_is_two_assertions_not_a_conflict(tmp_path):
    """The exact shape round 721 created: same version id, new observation id."""
    ledger = _ledger(tmp_path)
    outcome = _record(ledger)
    graph = _graph(tmp_path)
    row = ledger.one("SELECT * FROM observation WHERE observation_id=?", (outcome.observation_id,))

    first = graph._specs_for(ledger, row)          # noqa: SLF001 - the specs are the unit under test
    other = dict(row)
    other["observation_id"] = "0" * 32             # a different id, the same stored version
    other["latest_version_id"] = outcome.version_id
    second = graph._specs_for(ledger, other)       # noqa: SLF001

    def evidence_key(specs):
        return next(spec["idempotency_key"] for spec in specs if spec["node_type"] == NODE_EVIDENCE)

    assert evidence_key(first) != evidence_key(second)
    assert outcome.version_id in evidence_key(first) and outcome.version_id in evidence_key(second)


def test_materialising_the_same_record_twice_is_still_idempotent(tmp_path):
    ledger = _ledger(tmp_path)
    _record(ledger)
    graph = _graph(tmp_path)
    first = graph.materialize(ledger, limit=50, log=lambda _m: None)
    second = graph.materialize(ledger, limit=50, log=lambda _m: None)
    assert first["materialized"] == 1 and first["errors"] == []
    assert second["materialized"] == 0 and second["errors"] == []

