"""PRODUCT-QA #576: Getinge discovery, product identity and admission in one replay."""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

from medradar.radar.adapters import build_adapters
from medradar.radar.adapters.getinge import (
    GetingeAdapter, _record_from_entry, _sitemap_entries,
)
from medradar.radar.assessment import assess_observation
from medradar.radar.records import Scope
from medradar.radar.taxonomy import clear_cache, load_taxonomy


CARDIOSAVE_URL = (
    "https://www.getinge.com/uk/company/news/press-releases/2026/"
    "5475364-Getinge-advances-cardiovascular-support-portfolio-in-the-U.S"
)
SITEMAP = f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <url><loc>{CARDIOSAVE_URL}</loc><lastmod>2026-12-08T13:00:02+00:00</lastmod></url>
  <url><loc>https://www.getinge.com/uk/insights/academy/cardiosave/how-to/</loc>
    <lastmod>2026-11-01T00:00:00+00:00</lastmod></url>
  <url><loc>https://www.getinge.com/uk/company/news/press-releases/2026/not-a-numeric-id</loc></url>
</urlset>
"""
CARDIOSAVE_HTML = """
<html><head>
<title>Getinge advances cardiovascular support portfolio in the U.S. market with Cardiosave II Intra-aortic Balloon PumpPress release</title>
<meta name="description" content="Getinge announces FDA 510(k) clearance for Cardiosave II.">
</head><body><main>
<p>Getinge today announces that the U.S. Food and Drug Administration (FDA) has granted 510(k)
clearance in the U.S. market for the Cardiosave II Intra-aortic Balloon Pump (IABP) system.</p>
<p>Cardiosave II retains the established Cardiosave therapy platform while incorporating hardware,
software, usability, cybersecurity, transport, and safety related design updates. These include
upgraded software, enhanced fluid-ingress protection, system thermal management enhancements,
blood containment and detection, battery maintenance software, power-management and solenoid-board
updates, electromagnetic compatibility upgrades, and transport-related design changes.</p>
<p>Cardiosave II is expected to become commercially available in the U.S. by mid-2027.</p>
</main></body></html>
"""


def _entry():
    return {
        "url": CARDIOSAVE_URL, "record_id": "getinge:5475364",
        "lastmod": "2026-12-08T13:00:02+00:00", "year": "2026", "slug": "5475364-example",
    }


def _record():
    return _record_from_entry(_entry(), CARDIOSAVE_HTML)


def _mapping(record):
    clear_cache()
    adapter = GetingeAdapter(load_taxonomy())
    return adapter.map_record(record, SimpleNamespace())


def test_sitemap_keeps_only_press_releases_with_stable_numeric_ids():
    entries = _sitemap_entries(SITEMAP)
    assert len(entries) == 1
    assert entries[0]["record_id"] == "getinge:5475364"
    assert entries[0]["lastmod"] == "2026-12-08T13:00:02+00:00"


def test_replay_preserves_new_model_and_supported_design_changes():
    record = _record()
    assert record.source == "getinge_official"
    assert record.published_at == "2026-12-08T13:00:02+00:00"
    assert record.extra["product_hint"] == "Cardiosave II"
    assert "Cardiosave Hybrid" not in record.extra["product_hint"]
    assert "k_number" not in record.extra, "the announcement gives no K number; do not borrow one"
    excerpt = record.payload["article_excerpt"]
    assert "fluid-ingress protection" in excerpt
    assert "thermal management" in excerpt
    assert "blood containment and detection" in excerpt
    assert "mid-2027" in excerpt, "clearance and future commercial availability are different facts"


def test_cardiosave_ii_is_admitted_as_high_value_monitoring_intelligence():
    record = _record()
    mapping = _mapping(record)
    assert mapping.organization_candidates[0]["organization_id"] == "getinge"
    assert mapping.product_candidates[0]["name"] == "Cardiosave II"
    assert mapping.technology_topics[0]["topic_id"] == "circulatory_support"
    admission = assess_observation(
        {"record_type": record.record_type, "title": record.title,
         "payload": record.payload, "published_at": record.published_at},
        mapped_products=[row["product_key"] for row in mapping.product_candidates],
        mapped_topics=[row["topic_id"] for row in mapping.technology_topics],
    )
    assert admission.tier == "HIGH_RELEVANCE"
    assert admission.decision == "FEED"


def test_fetch_page_replays_history_without_marking_it_a_live_discovery():
    class Fetcher:
        def get_xml(self, url):
            return SITEMAP

        def get_text(self, url):
            return SimpleNamespace(body=CARDIOSAVE_HTML)

    class Ledger:
        def known_source_records(self, source):
            return {}

    clear_cache()
    adapter = GetingeAdapter(load_taxonomy(), max_new_pages=1)
    ctx = SimpleNamespace(fetcher=Fetcher(), ledger=Ledger(), watermark=None)
    page = adapter.fetch_page(ctx, Scope("sitemap"), None)
    assert len(page.records) == 1
    assert page.records[0].source_record_id == "getinge:5475364"
    assert page.watermark == "2026-12-08T13:00:02+00:00"
    # The adapter reports the source timestamp. It never claims that a historical replay happened now.
    assert page.records[0].published_at < "2026-12-12"


def test_source_and_taxonomy_are_registered():
    root = Path(__file__).resolve().parents[1]
    sources = json.loads((root / "config/radar/sources.json").read_text(encoding="utf-8"))
    assert any(row["id"] == "getinge_official" and row["enabled"]
               for row in sources["sources"])
    adapters = build_adapters(load_taxonomy(), ["getinge_official"])
    assert isinstance(adapters[0], GetingeAdapter)
    topics = json.loads((root / "config/radar/topics.json").read_text(encoding="utf-8"))
    topic = next(row for row in topics["topics"] if row["id"] == "circulatory_support")
    assert topic["product_codes"] == [{
        "code": "DSP", "device_name": "System, Balloon, Intra-Aortic And Control",
        "regulation": "870.3535",
    }]
