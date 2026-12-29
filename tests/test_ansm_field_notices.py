"""Phase III multi-source monitoring: ANSM category 94 first-party device/IVD decisions.

Measured on the live ANSM listing 2026-12-29: 47 notices over 4 pages (2017-03-14..2026-04-30),
14 per page for the first three pages and 5 on page 4. Every card is an ``a.news-item`` with
``/actualites/<slug>`` and a ``PUBLIÉ LE dd/mm/yyyy`` line; some also show a separate
``MIS À JOUR LE`` date. The publication date is the listing date, never the update date.
"""
from __future__ import annotations

import json
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import pytest

from medradar.intelligence.events.field_notices import ANSM_LIST, ansm, collect
from medradar.intelligence.events.scan_notices import scan
from medradar.radar.ledger import ObservationLedger

NOW = datetime(2026, 12, 29, 12, tzinfo=timezone.utc)
SLUG = "decision-de-police-sanitaire-du-28-01-2026-medtrum-technologies-inc"
TITLE = "Décision de police sanitaire du 28/01/2026 - Medtrum Technologies Inc &amp; Co"


def card(slug: str, title: str, date_line: str) -> str:
    return (
        f'<a href="/actualites/{slug}" class="news-item" title="{title}">'
        f'<div class="ni-date"> {date_line} </div>'
        f'<span class="ni-text">{title}</span>'
        f'<span class="ni-footer">Mesures administratives · Décisions de police sanitaire</span>'
        f'</a>'
    )


def listing(*cards: str) -> bytes:
    return ("<html><body><section>" + "".join(cards) + "</section></body></html>").encode("utf-8")


def test_parser_keeps_publication_date_not_update_date_and_unescapes_title():
    notice, = ansm(listing(card(SLUG, TITLE, "PUBLIÉ LE 05/02/2026 - MIS À JOUR LE 10/03/2026")))
    assert notice.source == "ansm_alerts"
    assert notice.reference == SLUG
    assert notice.published == "2026-02-05"
    assert notice.product == "Décision de police sanitaire du 28/01/2026 - Medtrum Technologies Inc & Co"
    assert notice.language == "fr"
    assert notice.issuer == ""
    assert notice.url == "https://ansm.sante.fr/actualites/" + SLUG
    assert notice.quote == notice.product
    event = notice.event(now=NOW)
    assert event.regions == ["FR"]
    assert "法国 ANSM · 医疗器械监管决定" in event.title
    assert event.source_published_at == "2026-02-05"
    assert event.event_date is None


@pytest.mark.parametrize("body", [
    b"<html>no cards</html>",
    listing(card("bad", TITLE, "PUBLIÉ LE 31/02/2026")),
    listing(card("bad", TITLE, "no date here")),
    listing('<a href="https://evil.example/actualites/x" class="news-item" title="x">PUBLIÉ LE 05/02/2026</a>'),
])
def test_page_one_shape_or_date_errors_are_visible_not_silent_zero(body):
    with pytest.raises(ValueError):
        ansm(body)


def test_later_empty_page_is_allowed_but_first_page_empty_is_not():
    assert ansm(b"<html>end of pagination</html>", allow_empty=True) == []
    with pytest.raises(ValueError):
        ansm(b"<html>end of pagination</html>")


def test_collect_walks_pages_until_empty_and_filters_by_listing_date():
    old = card("decision-2017", "Décision 2017", "PUBLIÉ LE 14/03/2017")
    recent = card(SLUG, TITLE, "PUBLIÉ LE 05/02/2026")
    files = {
        ANSM_LIST: listing(recent),
        ANSM_LIST + "&page=2": listing(old),
        ANSM_LIST + "&page=3": listing(),
    }
    requested = []

    def get(url):
        requested.append(url)
        return files[url]

    items = collect("ansm_alerts", now=NOW, days=3650, get=get)
    assert [item.reference for item in items] == [SLUG, "decision-2017"]  # sorted newest first
    assert requested == [ANSM_LIST, ANSM_LIST + "&page=2", ANSM_LIST + "&page=3"]

    requested.clear()
    # The sparse archive has nothing in the default 21-day window; it must stop after page 1
    # instead of crawling the whole archive and must return no notices.
    assert collect("ansm_alerts", now=NOW, days=21, get=get) == []
    assert requested == [ANSM_LIST]


def test_scan_writes_ansm_observation_event_and_reuses_ansm_slug_key():
    from tools.ops.event_keys import record_key

    with tempfile.TemporaryDirectory() as directory:
        db = Path(directory) / "radar.db"
        files = {
            ANSM_LIST: listing(card(SLUG, TITLE, "PUBLIÉ LE 20/12/2026")),
            ANSM_LIST + "&page=2": listing(),
        }
        first = scan("ansm_alerts", now=NOW, days=21, get=files.__getitem__, db=db)
        assert first["found"] == 1 and first["inserted"] == 1
        again = scan("ansm_alerts", now=NOW, days=21, get=files.__getitem__, db=db)
        assert again["verified"] == 1 and again["inserted"] == 0
        with ObservationLedger(db) as ledger:
            assert len(ledger.raw("SELECT * FROM observation_version")) == 1
            obs = ledger.one("SELECT source_record_id,official_identifier,record_type,published_at FROM observation WHERE source='ansm_alerts'")
            assert obs["source_record_id"] == SLUG and obs["official_identifier"] == SLUG
            assert obs["record_type"] == "medical_safety_alert" and obs["published_at"] == "2026-12-20"
            event = ledger.one("SELECT source_id,title,evidence_json,regions_json FROM intel_event WHERE source_id='ansm_alerts'")
            assert "法国 ANSM" in event["title"] and "医疗器械监管决定" in event["title"]
            scheme, key = record_key(event["evidence_json"], event["title"], event["source_id"])
            assert (scheme, key) == ("ANSM", SLUG)
            assert "FR" in str(event["regions_json"])


def test_timer_and_health_network_reach_ansm_alerts():
    from medradar.radar.source_health import NETWORKS
    assert "ansm_alerts" in NETWORKS["C 监管"]
    script = (Path(__file__).resolve().parents[1] / "deploy/intel/scan_events.sh").read_text(encoding="utf-8")
    assert 'step ansm_alerts "$PY" -m medradar.intelligence.events.scan_notices ansm_alerts --days 3650 --store "$DB"' in script
