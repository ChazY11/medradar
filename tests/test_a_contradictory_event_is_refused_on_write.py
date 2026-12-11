"""R28: the write path refuses a contradiction, and the id rewriter refuses to launder one.

R27 measured 8 of 1,956 events whose title names one company and whose entities name another. Fixing those eight
rows would leave the mechanism: `event_id` is derived from (type, date, parties), tools rewrite `entities_json` in
place, and the title stays behind. So the guard goes where rows are written, not where they are read.

Three claims, each one a way this could have been done wrong:

1. **The store refuses** a contradictory row. Readers can only hide it; every consumer added later - company
   comparison, recall baselines, cross-source correlation - would have to remember to hide it too, and the first
   one that forgets reports a number about a company the row is not about.
2. **The escape hatch is explicit.** `allow_title_mismatch=True` exists for a deliberate exception; it is a
   parameter, so a caller says out loud that it means it.
3. **The id rewriter does not touch such rows.** It deletes what it calls real duplicates (keeping the earliest)
   and rewrites ids - on a contradictory row that changes the identity to match the entities while the title
   stays, which is how the eight rows became permanent.

The predicate itself is tested separately (tests/test_an_event_title_names_its_subject.py); these tests are about
where it is enforced.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from medradar.intelligence.events.integrity import (
    EventTitleSubjectMismatch, require_title_names_subject, title_names_a_subject)
from medradar.intelligence.events.schema import Event, Entity
from medradar.intelligence.events.store import EventStore


def _event(title: str, subject: str, *, event_id_hint: str = "K261022") -> Event:
    return Event(
        event_type="regulatory_approval",
        title=title,
        summary="",
        event_date="2026-12-10",
        first_detected_at="2026-12-10T00:00:00+00:00",
        source_published_at="2026-12-10T00:00:00+00:00",
        last_verified_at="2026-12-10T00:00:00+00:00",
        confidence=0.8,
        importance=0.6,
        entities=(Entity(name=subject, role="subject", raw=subject),),
        evidence=(),
        extra={"k_number": event_id_hint},
    )


@pytest.fixture()
def store(tmp_path: Path) -> EventStore:
    return EventStore(tmp_path / "events.db")


def test_a_contradictory_row_is_refused_with_names(store: EventStore):
    event = _event("UNIVERSITY OF PITTSBURGH 获 NIH 资助", "AxoGen")
    with pytest.raises(EventTitleSubjectMismatch) as error:
        store.upsert(event, source_id="sec_edgar")
    message = str(error.value)
    assert "AxoGen" in message and "PITTSBURGH" in message
    assert store.counts_by_source() == {}, "a refused row must not be half-written"


def test_a_consistent_row_is_written(store: EventStore):
    event = _event("Masimo 获 510(k) 清关 K261022", "Masimo")
    assert store.upsert(event, source_id="openfda_510k") == "inserted"
    assert store.counts_by_source() == {"openfda_510k": 1}


def test_the_exception_is_opt_in_and_says_so(store: EventStore):
    event = _event("UNIVERSITY OF PITTSBURGH 获 NIH 资助", "AxoGen")
    assert store.upsert(event, source_id="sec_edgar", allow_title_mismatch=True) == "inserted"


def test_a_row_without_a_subject_is_not_refused(store: EventStore):
    """No subject means nothing to contradict - other rules own that case."""
    event = Event(
        event_type="corporate_change", title="Tactile Systems 完成收购 LymphaTech", summary="",
        event_date="2026-12-10", first_detected_at="2026-12-10T00:00:00+00:00",
        source_published_at="2026-12-10T00:00:00+00:00", last_verified_at="2026-12-10T00:00:00+00:00",
        confidence=0.7, importance=0.5, entities=(), evidence=(), extra={})
    assert store.upsert(event, source_id="sec_edgar") == "inserted"


def test_the_predicate_accepts_a_legal_suffix_and_a_short_name():
    assert title_names_a_subject("Boston Scientific · 8-K item 2.02",
                                 [Entity(name="BOSTON SCIENTIFIC CORP", role="subject", raw="x")])
    assert title_names_a_subject("Medtronic MiniMed 获批",
                                 [Entity(name="Medtronic", role="subject", raw="x")])


def test_a_batch_counts_the_refusal_instead_of_dying(tmp_path: Path):
    """A timer-driven scanner must not stop forever on one bad row - but the refusal has to be visible."""
    store = EventStore(tmp_path / "events.db")
    bad = _event("UNIVERSITY OF PITTSBURGH 获 NIH 资助", "Becton Dickinson")
    good = _event("Masimo 获 510(k) 清关 K261022", "Masimo")
    counts = store.upsert_many([bad, good], source_id="openfda_510k")
    # R45 splits "written" into inserted / updated / verified (the same content twice is a verification).
    assert counts == {"inserted": 1, "updated": 0, "verified": 0, "refused": 1}
    assert store.counts_by_source() == {"openfda_510k": 1}


def test_require_names_the_subjects_it_expected():
    with pytest.raises(EventTitleSubjectMismatch):
        require_title_names_subject("ev_x", "some title", [{"role": "subject", "name": "Sensus Healthcare"}])
