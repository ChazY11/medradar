"""Phase III multi-source monitoring: MedWatch device-unique safety communications/provider letters.

Measured on the live MedWatch RSS 2026-12-29: 20 items, 15 overlapping the existing
fda_device_alerts source, 3 general food/drug/consumer recalls, 2 unique device items
(one safety communication, one provider letter). medwatch_alerts intentionally ingests only
those two device-unique paths so the C network gains information rather than duplicates.
"""
from __future__ import annotations

import tempfile
from datetime import datetime, timezone
from pathlib import Path

import pytest

from medradar.intelligence.events.field_notices import MEDWATCH_RSS, collect, medwatch
from medradar.intelligence.events.scan_notices import scan
from medradar.radar.ledger import ObservationLedger

NOW = datetime(2026, 12, 29, 12, tzinfo=timezone.utc)
COMM = "evaluation-safety-concerns-shark-cryoglow-and-shark-cryoglow-plus-led-face-masks"
LETTER = "potential-for-over-infusion-under-infusion-and-missed-or-delayed-treatment"


def item(title: str, link: str, date: str) -> str:
    return f"<item><title>{title}</title><link>{link}</link><pubDate>{date}</pubDate></item>"


def feed(*items: str) -> bytes:
    return ("<?xml version='1.0'?><rss version='2.0'><channel><title>MedWatch Safety Alerts</title>"
            + "".join(items) + "</channel></rss>").encode("utf-8")


def full_feed() -> bytes:
    return feed(
        item("Early Alert: Galt Medical Corporation Removes VTI Valved Tearaway Introducer",
             "http://www.fda.gov/medical-devices/medical-device-recalls-and-early-alerts/early-alert-galt-medical-corporation-removes-vti",
             "Mon, 28 Dec 2026 00:00:00 EST"),
        item("Evaluation of Safety Concerns with Shark CryoGlow LED Face Masks: FDA Safety Communication",
             "http://www.fda.gov/medical-devices/safety-communications/" + COMM,
             "Tue, 22 Dec 2026 00:00:00 EST"),
        item("Potential for Over-Infusion when using Certain Infusion Sets with Large Volume Infusion Pumps - Letter to Health Care Providers",
             "http://www.fda.gov/medical-devices/letters-health-care-providers/" + LETTER,
             "Thu, 17 Dec 2026 00:00:00 EST"),
        item("Anker Eufy Initiates Global Voluntary Recall for Select Batches of Smart Sock",
             "http://www.fda.gov/safety/recalls-market-withdrawals-safety-alerts/anker-eufy-initiates-global-voluntary-recall",
             "Mon, 21 Dec 2026 00:00:00 EST"),
    )


def test_only_unique_device_channels_are_kept_and_dates_are_real_utc_instants():
    comm, letter = medwatch(full_feed())
    assert comm.reference == COMM and comm.kind == "安全通讯"
    assert letter.reference == LETTER and letter.kind == "医护人员信件"
    assert comm.source == letter.source == "medwatch_alerts"
    assert comm.language == letter.language == "en"
    assert comm.url == "https://www.fda.gov/medical-devices/safety-communications/" + COMM
    assert letter.url == "https://www.fda.gov/medical-devices/letters-health-care-providers/" + LETTER
    assert comm.published == "2026-12-22T05:00:00+00:00"  # EST -> UTC
    assert letter.published == "2026-12-17T05:00:00+00:00"
    event = comm.event(now=NOW)
    assert event.regions == ["US"]
    assert "FDA MedWatch · 安全通讯" in event.title
    assert event.source_published_at == "2026-12-22T05:00:00+00:00"
    assert event.event_date is None
    # The early-alert and general-recall entries are absent by policy (already covered / non-device mix).
    assert all("early-alert" not in notice.url and "/safety/recalls" not in notice.url for notice in (comm, letter))


def test_valid_feed_without_unique_device_items_is_quiet_but_shape_errors_raise():
    only_covered = feed(item("Early Alert: X", "http://www.fda.gov/medical-devices/medical-device-recalls-and-early-alerts/early-alert-x",
                             "Mon, 28 Dec 2026 00:00:00 EST"))
    assert medwatch(only_covered) == []
    with pytest.raises(ValueError):
        medwatch(b"<rss><channel><title>empty</title></channel></rss>")
    with pytest.raises(ValueError):
        medwatch(feed("<item><title>no link or date</title></item>"))
    with pytest.raises(ValueError):
        medwatch(feed(item("X", "https://evil.example/medical-devices/safety-communications/x",
                           "Mon, 28 Dec 2026 00:00:00 EST")))


def test_collect_window_filters_on_real_published_instant():
    files = {MEDWATCH_RSS: full_feed()}
    both = collect("medwatch_alerts", now=NOW, days=60, get=files.__getitem__)
    assert [n.reference for n in both] == [COMM, LETTER]
    recent_only = collect("medwatch_alerts", now=NOW, days=10, get=files.__getitem__)
    assert [n.reference for n in recent_only] == [COMM]


def test_scan_writes_observation_event_and_reuses_medwatch_slug_key():
    from medradar.radar.event_library import _SOURCE_LABEL
    from medradar.radar.source_health import NETWORKS
    from tools.ops.event_keys import record_key

    with tempfile.TemporaryDirectory() as directory:
        db = Path(directory) / "radar.db"
        files = {MEDWATCH_RSS: full_feed()}
        first = scan("medwatch_alerts", now=NOW, days=60, get=files.__getitem__, db=db)
        assert first["found"] == 2 and first["inserted"] == 2
        again = scan("medwatch_alerts", now=NOW, days=60, get=files.__getitem__, db=db)
        assert again["verified"] == 2 and again["inserted"] == 0
        with ObservationLedger(db) as ledger:
            assert len(ledger.raw("SELECT * FROM observation_version")) == 2
            events = ledger.raw("SELECT source_id,title,evidence_json,regions_json FROM intel_event WHERE source_id='medwatch_alerts' ORDER BY source_published_at DESC")
            assert len(events) == 2
            schemes = set()
            for event in events:
                scheme, key = record_key(event["evidence_json"], event["title"], event["source_id"])
                assert scheme == "MedWatch" and key in {COMM, LETTER}
                schemes.add(key)
                assert "US" in str(event["regions_json"])
            assert schemes == {COMM, LETTER}

    assert "medwatch_alerts" in NETWORKS["C 监管"]
    assert _SOURCE_LABEL["medwatch_alerts"] == "FDA MedWatch 器械安全通讯"
    script = (Path(__file__).resolve().parents[1] / "deploy/intel/scan_events.sh").read_text(encoding="utf-8")
    assert 'step medwatch_alerts "$PY" -m medradar.intelligence.events.scan_notices medwatch_alerts --days 60 --store "$DB"' in script
