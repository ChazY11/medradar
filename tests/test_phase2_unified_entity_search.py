"""PHASE II P0: unified entity registry feeds /search, /company, /compare, /device, /discover.

Measured on production 2026-12-23:
    /search?q=科曼            → 没有找到「科曼」 (redirected to /device)
    /search?q=德尔格          → 没有找到
    /search?q=GE医疗          → 没有找到
    /search?q=Evita V800      → 没有找到 (旗舰档案已在 /flagship/evita-v800)
    result form on the miss page used action="/search" + name="query" → resubmitting landed on /
"""
from __future__ import annotations

import os
import sqlite3
import tempfile

import pytest

from medradar.radar import aliases
from medradar.radar import entity_registry as registry


@pytest.mark.parametrize("query,expected", [
    ("科曼", "Comen"), ("深圳科曼", "Comen"), ("科曼医疗", "Comen"),
    ("Comen", "Comen"), ("Comen Medical", "Comen"), ("Shenzhen Comen", "Comen"),
    ("keman", "Comen"), ("迈瑞", "Mindray"), ("mairui", "Mindray"),
    ("美敦力", "Medtronic"), ("meidunli", "Medtronic"),
    ("强生", "Johnson"), ("爱惜康", "Ethicon"), ("Ethicon", "Ethicon"),
    ("飞利浦", "Philips"), ("波士顿科学", "Boston Scientific"),
    ("德尔格", "Dräger"), ("Drager", "Dräger"), ("deerge", "Dräger"),
    ("GE医疗", "GE HealthCare"), ("GE 医疗", "GE HealthCare"),
    ("联影", "United Imaging"), ("奥林巴斯", "Olympus"),
])
def test_chinese_english_pinyin_and_variants_resolve_to_the_same_company(query, expected):
    hits = aliases.lookup(query)
    assert hits, f"{query} resolves nothing"
    assert hits[0]["search_as"] == expected, (query, hits[0])
    assert hits[0]["matched_by"]


def test_every_entity_has_both_names_and_a_search_term():
    ids = [r["id"] for r in registry.entities()]
    assert len(ids) == len(set(ids))
    for record in registry.entities():
        assert record["zh"] and record["en"] and record["search_as"]


@pytest.mark.parametrize("query,href", [
    ("Evita V800", "/flagship/evita-v800"),
    ("MX850", "/flagship/intellivue-mx850"),
    ("FARAWAVE", None),  # existing rule keeps /flagship?q=farawave-31mm
    ("Hugo RAS", "/flagship/hugo-ras"),
])
def test_model_names_reach_the_curated_product_page(query, href):
    from medradar.radar.flagship_pages import redirect_for_device_query
    target = redirect_for_device_query(query)
    if href is None:
        assert target == "/flagship?q=farawave-31mm"
    else:
        assert target == href


def _client(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from medradar.radar.api import RadarService
    from medradar.radar.pages import pages_router

    db = tmp_path / "reference_slim.db"
    con = sqlite3.connect(db)
    con.executescript("""
        CREATE TABLE udi_company (company_name TEXT, device_count INTEGER, labeler_duns TEXT);
        CREATE TABLE udi_device (di TEXT, brand_name TEXT, company_name TEXT, version_or_model TEXT, labeler_duns TEXT);
    """)
    con.execute("INSERT INTO udi_company VALUES ('Shenzhen Comen Medical Instruments Co., Ltd.', 6, '123')")
    con.execute("INSERT INTO udi_company VALUES ('Drägerwerk AG & Co. KGaA', 720, '456')")
    con.commit()
    con.close()
    monkeypatch.setenv("MEDRADAR_REFERENCE_DB", str(db))
    return TestClient(pages_router(RadarService(str(tmp_path))), follow_redirects=False)


def test_search_routes_keman_to_the_company_page(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    for q in ("科曼", "深圳科曼", "keman"):
        r = client.get("/search", params={"q": q})
        assert r.status_code == 303, q
        assert r.headers["location"].startswith("/company?q=Comen"), (q, r.headers["location"])
    # a registered single-legal-name company goes to the company dossier, not a brand page
    r = client.get("/search", params={"q": "德尔格"})
    assert r.headers["location"].startswith("/company?q=Dr"), r.headers["location"]


def test_search_routes_model_to_flagship(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    r = client.get("/search", params={"q": "Evita V800"})
    assert r.status_code == 303
    assert r.headers["location"] == "/flagship/evita-v800"


def test_miss_page_resubmit_form_uses_the_parameter_the_search_route_reads(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    r = client.get("/device", params={"query": "zzz-no-such-device-xyz"})
    assert r.status_code == 200
    html = r.text
    assert 'action="/search"' in html
    assert 'name="q"' in html
    assert 'name="query"' not in html
