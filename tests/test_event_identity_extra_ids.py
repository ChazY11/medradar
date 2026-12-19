"""SHOWCASE-001: explicit regulatory identifiers are part of Event.event_id."""
from medradar.intelligence.events.schema import Entity, Event


def _ev(**extra):
    return Event(event_type="regulatory_approval", title="Covalon 获 510(k) 清关", summary="",
                 entities=[Entity(name="Covalon Technologies, Ltd.", role="manufacturer", raw="Covalon")],
                 evidence=[], event_date="2026-11-16", status="completed", extra=extra)


def test_same_applicant_same_day_different_k_numbers_are_distinct_events():
    a = _ev(k_number="K260651")
    b = _ev(k_number="K262916")
    assert a.event_id != b.event_id
    assert _ev(k_number="K260651").event_id == a.event_id


def test_pma_supplements_and_announcement_ids_are_distinct():
    assert _ev(pma_number="P210032", supplement_number="S001").event_id != _ev(pma_number="P210032", supplement_number="S002").event_id
    assert _ev(announcement_id="1225705229").event_id != _ev(announcement_id="1225664702").event_id
    assert _ev(accession="0001193125-26-467272").event_id != _ev(accession="0001193125-26-458323").event_id


def test_events_without_explicit_identifier_keep_legacy_identity():
    a = Event(event_type="acquisition", title="X acquires Y", summary="",
              entities=[Entity(name="X", role="acquirer", raw="X"), Entity(name="Y", role="target", raw="Y")],
              evidence=[], event_date="2026-12-08")
    b = Event(event_type="acquisition", title="X acquires Y", summary="",
              entities=[Entity(name="X", role="acquirer", raw="X"), Entity(name="Y", role="target", raw="Y")],
              evidence=[], event_date="2026-12-08")
    assert a.event_id == b.event_id
