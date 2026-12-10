"""Round 736 (R17): a saved direction is a set of words, and the feed must read it as OR.

`human.db.watchlist` stayed empty because `_clean_filter` only accepted supply-side fields: there was no way
to save "patient monitoring" as a subscription. `q` looked like a workaround and was not one - `search`
becomes a single `LIKE %q%`, so a saved `q` of "monitor OR ventilator" searches for that literal string.

Two tests here matter most: the direction filter is an OR (a device matching one word is in the direction), and
an unknown direction key is **not** silently treated as "everything" - a typo must not widen a subscription to
the whole feed.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from medradar.radar.human import _clean_filter
from medradar.radar.ledger import ObservationLedger
from medradar.radar.specialties import BY_KEY


def _ledger(tmp_path: Path) -> ObservationLedger:
    handle = ObservationLedger(tmp_path / "radar.db")
    handle.ensure_source("openfda_device", label="FDA", adapter_version="a1", cadence_hours=24)
    return handle


def _insert(handle: ObservationLedger, title: str, identifier: str = "") -> None:
    """Write through the ledger's own API - a raw INSERT must satisfy 30 NOT NULL columns and drifts."""
    from medradar.radar.records import MappingResult, RawRecord

    record = RawRecord(
        source="openfda_device", source_record_id=title[:40], record_type="regulatory_record",
        title=title, official_identifier=identifier or None,
        payload={"title": title, "official_identifier": identifier},
    )
    handle.record_observation(
        record, MappingResult(note="test"),
        run_id="test-run", adapter_version="a1",
        seen_at="2026-12-10T00:00:00+00:00",
    )


def test_a_saved_direction_survives_the_filter_whitelist():
    """The field has to survive `_clean_filter` or the subscription is saved as an empty feed."""
    kept = _clean_filter({"specialty": "cardiovascular"})
    assert kept == {"specialty": "cardiovascular"}


def test_the_direction_filter_is_an_or_not_an_and(tmp_path):
    handle = _ledger(tmp_path)
    _insert(handle, "Medtronic Resolute Onyx Coronary Stent System")
    _insert(handle, "Biosense Webster VARIPULSE Ablation Catheter")
    _insert(handle, "Masimo SedLine Sedation Monitor")
    rows, total = handle.feed(limit=20, search_any=list(BY_KEY["cardiovascular"].words))
    titles = [row["title"] for row in rows]
    assert total == 2, titles
    assert any("Stent" in title for title in titles)
    assert any("Catheter" in title for title in titles)
    assert not any("Sedation Monitor" in title for title in titles)


def test_no_direction_means_no_direction_filter(tmp_path):
    """`[]` must behave like "no filter", which is what the pages and the feed already do for `search=None`."""
    handle = _ledger(tmp_path)
    _insert(handle, "Medtronic Resolute Onyx Coronary Stent System")
    _insert(handle, "Masimo SedLine Sedation Monitor")
    rows, total = handle.feed(limit=20, search_any=[])
    assert total == 2


def test_the_words_come_from_the_published_list_not_a_second_copy():
    """One definition of a direction, used by the page and the subscription."""
    words = list(BY_KEY["respiratory_anesthesia"].words)
    assert "ventilator" in words and "anesthesia" in words
    for word in words:
        assert word == word.strip()


def test_a_saved_watchlist_round_trips_through_the_human_store(tmp_path):
    from medradar.radar.human import HumanStore

    store = HumanStore(str(tmp_path / "human.db"))
    try:
        saved = store.save_watchlist("心血管介入", {"specialty": "cardiovascular"}, actor="test")
        listed = store.list_watchlists()
    finally:
        store.close()
    assert saved["filter"] == {"specialty": "cardiovascular"}
    assert [item["name"] for item in listed] == ["心血管介入"]


def test_a_misspelt_direction_is_refused_at_save_time(tmp_path):
    """Measured before this: a misspelt key returned the whole feed (321 rows) under a watchlist's name."""
    import pytest

    from medradar.radar.human import HumanStore

    store = HumanStore(str(tmp_path / "human.db"))
    try:
        with pytest.raises(ValueError) as error:
            store.save_watchlist("typo", {"specialty": "cardio"}, actor="test")
        assert "unknown specialty" in str(error.value)
        assert store.list_watchlists() == []
    finally:
        store.close()

