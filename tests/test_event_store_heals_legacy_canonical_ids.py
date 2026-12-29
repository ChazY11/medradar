"""Legacy rows with official ids but empty canonical keys learn the canonical id on upsert."""
from __future__ import annotations

import json

from medradar.intelligence.events.schema import Entity, Event, Evidence, canonical_event_id
from medradar.intelligence.events.store import EventStore


def _event(*, event_type="regulatory_approval", title="康泰医学 获得医疗器械注册证", announcement_id="1225713475"):
    return Event(
        event_type=event_type,
        title=title,
        summary="官方公告测试",
        entities=[Entity(name="康泰医学", role="subject")],
        evidence=[Evidence(url="http://static.cninfo.com.cn/test.pdf", source_type="cninfo",
                           published_at="2026-12-08T08:42:09+00:00", quote=title)],
        event_date="2026-12-08",
        event_date_precision="day",
        source_published_at="2026-12-08T08:42:09+00:00",
        confidence=0.9,
        importance=0.55,
        extra={"announcement_id": announcement_id},
    )


def test_verified_existing_row_records_missing_canonical_id(tmp_path):
    store = EventStore(tmp_path / "radar.db")
    try:
        event = _event()
        assert store.upsert(event, source_id="cninfo_announcements") == "inserted"
        store.connection.execute("UPDATE intel_event SET canonical_event_id=NULL")
        store.connection.commit()

        assert store.upsert(event, source_id="cninfo_announcements") == "verified"
        row = store.connection.execute(
            "SELECT canonical_event_id FROM intel_event WHERE event_id=?", (event.event_id,)
        ).fetchone()
        assert row["canonical_event_id"] == canonical_event_id({"announcement_id": "1225713475"})
        assert store.connection.execute("SELECT COUNT(*) FROM intel_event").fetchone()[0] == 1
    finally:
        store.connection.close()


def test_legacy_event_id_from_old_scheme_is_healed_not_duplicated(tmp_path):
    store = EventStore(tmp_path / "radar.db")
    try:
        old = _event()
        assert store.upsert(old, source_id="cninfo_announcements") == "inserted"
        # Simulate an old-schema row: different event_id, NULL canonical, earlier discovery,
        # and no comparison signature from the current writer.
        store.connection.execute(
            "UPDATE intel_event SET event_id='ev_legacy_old', canonical_event_id=NULL, "
            "first_detected_at='2026-12-08T21:09:34+00:00', content_signature=NULL",
        )
        store.connection.commit()

        # The next scan computes the current-schema event_id, which differs from the
        # renamed legacy row. The official announcement_id still identifies one event.
        scanned = _event()
        assert scanned.event_id != "ev_legacy_old"
        assert store.upsert(scanned, source_id="cninfo_announcements") == "updated"

        rows = store.connection.execute("SELECT * FROM intel_event").fetchall()
        assert len(rows) == 1
        row = rows[0]
        assert row["event_id"] == "ev_legacy_old"
        assert row["first_detected_at"] == "2026-12-08T21:09:34+00:00"
        assert row["event_type"] == "regulatory_approval"
        assert row["title"] == scanned.title
        assert row["canonical_event_id"] == canonical_event_id({"announcement_id": "1225713475"})
        assert json.loads(row["extra_json"])["announcement_id"] == "1225713475"
    finally:
        store.connection.close()


def test_legacy_lookup_does_not_merge_a_different_official_id(tmp_path):
    store = EventStore(tmp_path / "radar.db")
    try:
        assert store.upsert(_event(announcement_id="1225713475"), source_id="cninfo_announcements") == "inserted"
        store.connection.execute("UPDATE intel_event SET canonical_event_id=NULL")
        store.connection.commit()
        assert store.upsert(_event(announcement_id="1225713476"), source_id="cninfo_announcements") == "inserted"
        assert store.connection.execute("SELECT COUNT(*) FROM intel_event").fetchone()[0] == 2
    finally:
        store.connection.close()
