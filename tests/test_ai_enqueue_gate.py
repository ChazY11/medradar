"""The enqueue gate and the backlog metric must both be about the queue, not about "published".

Measured 2026-12-10 on production, before the fix:

    runtime_state.ai_state  = {"state": "unavailable", "reason": "no local model directory was found...",
                               "queue": {"backlog": 74144, "by_state": {"DEFERRED": 10, "PENDING": 74134}}}
    runtime_state.last_cycle.advanced.backlog.ai_queue = 81991

74,134 rows sat PENDING with no worker that could drain them, and the number the page showed (81,991) was
the count of published observations, not the length of the queue. PR #405 repaired the data once; every
later `advance(enqueue_ai=True)` rebuilt the same backlog because the enqueue step never asked whether a
model existed.
"""

from __future__ import annotations

import pytest

from medradar.radar import engine


@pytest.fixture()
def ledger(tmp_path):
    from medradar.radar.ledger import ObservationLedger

    instance = ObservationLedger(tmp_path / "radar.db")
    yield instance
    instance.close()


def _publish_one(ledger, observation_id: str = "obs-1") -> None:
    """A published, active observation — the rows dvance() treats as AI work.

    Every NOT NULL column without a default is supplied: the schema is the authority, so a test that
    inserts a row should fail loudly here rather than borrow a helper that guesses.
    """
    ledger.con.execute(
        "INSERT INTO observation(observation_id, source, source_record_id, record_type, title,"
        " first_observed_at, ingested_at, observation_origin, discovery_phase, last_checked_at,"
        " content_hash, latest_version_id, version_count, observation_status, processing_state)"
        " VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (observation_id, "fixture", observation_id, "paper", "t",
         "2026-12-10T00:00:00Z", "2026-12-10T00:00:00Z", "discovery", "daily",
         "2026-12-10T00:00:00Z", "h" * 64, f"{observation_id}-v1", 1, "ACTIVE", "PUBLISHED"),
    )
    ledger.con.commit()


def test_no_model_means_nothing_is_queued(ledger, monkeypatch):
    """The gate: with no model directory, `advance()` must not create queue entries."""
    monkeypatch.setattr(engine, "ai_model_path", lambda: None)
    _publish_one(ledger)

    result = engine.advance(ledger, _StubGraph(), _StubTaxonomy(),
                            enqueue_ai=True, max_batches=1, limit=10, log=lambda _m: None)

    assert result["ai_queued"] == 0, "no model, so nothing may be queued"
    assert result["ai_ready"] is False
    assert "no local model" in result["ai_refused"]
    assert ledger.queue_summary()["backlog"] == 0, "the queue must stay empty"


def test_a_model_means_the_rows_are_queued(ledger, monkeypatch):
    """The other side of the gate, so the first test cannot pass by never queueing at all."""
    monkeypatch.setattr(engine, "ai_model_path", lambda: "/models/declared-for-this-test")
    _publish_one(ledger)

    result = engine.advance(ledger, _StubGraph(), _StubTaxonomy(),
                            enqueue_ai=True, max_batches=1, limit=10, log=lambda _m: None)

    assert result["ai_ready"] is True
    assert result["ai_queued"] == 1
    assert ledger.queue_summary()["backlog"] == 1


def test_the_backlog_counts_the_queue_not_the_published_corpus(ledger, monkeypatch):
    """`ai_queue` is the length of the queue. Counting published rows made CONVERGED unreachable."""
    monkeypatch.setattr(engine, "ai_model_path", lambda: None)
    for index in range(3):
        _publish_one(ledger, f"obs-{index}")

    backlog = engine.pipeline_backlog(ledger, enqueue_ai=True)

    assert backlog["ai_queue"] == 0, "three published observations are not a queue"
    assert backlog["ai_ready"] is False
    # And they are not owed work either, so discovery can report that it has finished.
    assert backlog["total"] == backlog["mapping"] + backlog["publish"] + backlog["admission"]


def test_the_backlog_counts_the_queue_when_one_exists(ledger, monkeypatch):
    monkeypatch.setattr(engine, "ai_model_path", lambda: "/models/declared-for-this-test")
    _publish_one(ledger)
    ledger.enqueue_task("obs-1", version_id=None, kind="ai_enrichment")

    backlog = engine.pipeline_backlog(ledger, enqueue_ai=True)

    assert backlog["ai_queue"] == 1
    assert backlog["ai_ready"] is True
    assert backlog["total"] == backlog["mapping"] + backlog["publish"] + backlog["admission"] + 1


class _StubGraph:
    """Just enough graph for `advance`: it reports no work and records no assertions."""

    def materialize(self, *_args, **_kwargs):
        return {"pending": 0, "materialized": 0, "assertions_created": 0,
                "assertions_duplicate": 0, "errors": []}


class _StubTaxonomy:
    """`RuleMapper` only needs topics and organizations to build its vocabularies."""

    topics: list = []
    organizations: list = []
