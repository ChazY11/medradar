"""Unified query understanding increments: company aliases + device models + technical routing."""
from __future__ import annotations

import sqlite3
import unittest
from types import SimpleNamespace

try:
    from fastapi.testclient import TestClient
    from medradar.radar.answer import search as answer_search
    from medradar.radar.api import RadarService
    from medradar.radar.pages import pages_router
    from medradar.radar.scholar_terms import expand_query, fts_groups
except ModuleNotFoundError:  # pragma: no cover
    raise unittest.SkipTest("fastapi is not installed (optional product extra)")


def _store():
    con = sqlite3.connect(":memory:")
    con.executescript("""
        CREATE TABLE udi_company (company_name TEXT, device_count INTEGER);
        CREATE TABLE udi_device (di TEXT, brand_name TEXT, company_name TEXT, version_or_model TEXT, labeler_duns TEXT);
        CREATE TABLE udi_premarket (submission_number TEXT);
    """)
    con.executemany("INSERT INTO udi_company VALUES (?, ?)", [
        ("Philips Medical Systems Nederland B.V.", 619),
        ("PHILIPS MEDIZIN SYSTEME BOBLINGEN GMBH", 1200),
        ("Medtronic Core Valves LLC", 45),
    ])
    con.executemany("INSERT INTO udi_device VALUES (?, ?, ?, ?, ?)", [
        ("00884838070790", "IntelliVue Patient Monitor MX850", "Philips Medizin Systeme Boblingen GmbH", "MX850", "314101143"),
        ("00880000000001", "External Pacemaker", "Medtronic Inc", "PACE-1", "1234"),
    ])
    con.commit()
    return SimpleNamespace(conn=con)


def _lane(result, key):
    return next(x for x in result["lanes"] if x["key"] == key)


def test_mixed_company_and_stapler_expands_with_medtronic():
    e = expand_query("美敦力吻合器")
    assert set(e["concepts"]) >= {"medtronic", "stapler"}
    assert any("Medtronic" in g for g in e["groups"])
    assert any("stapler" in " ".join(g) for g in e["groups"])
    expr = fts_groups(e)
    assert "Medtronic" in expr and "stapler" in expr and " AND " in expr


def test_answer_devices_lane_uses_company_alias_and_model_match():
    store = _store()
    ph = answer_search(store, "飞利浦")
    dev = _lane(ph, "devices")
    assert dev["total"] >= 1
    assert any("Philips" in str(r["title"]) for r in dev["rows"])
    assert "企业别名表" in dev["note"] and "Philips" in dev["note"]

    mx = answer_search(store, "MX850")
    mdev = _lane(mx, "devices")
    assert mdev["total"] >= 1
    assert any("IntelliVue Patient Monitor MX850" in str(r["title"]) for r in mdev["rows"])

    mixed = answer_search(store, "美敦力吻合器")
    mdev2 = _lane(mixed, "devices")
    assert any("Medtronic" in str(r["title"]) for r in mdev2["rows"])
    assert "Medtronic" in mdev2["note"]


def test_search_routes_technical_terms_to_multilane_answer(tmp_path):
    client = TestClient(pages_router(RadarService(str(tmp_path))), follow_redirects=False)
    for q in ("脉冲电场消融", "PFA", "pulsed field ablation", "血氧运动伪影", "超声刀热损伤", "飞利浦 监护仪"):
        r = client.get("/search", params={"q": q})
        assert r.status_code == 303, q
        assert r.headers["location"].startswith("/answer?q="), (q, r.headers.get("location"))
    for q in ("吻合器", "超声刀", "飞利浦", "美敦力吻合器"):
        r = client.get("/search", params={"q": q})
        assert r.status_code == 303, q
        assert not r.headers["location"].startswith("/answer?q="), (q, r.headers.get("location"))


if __name__ == "__main__":
    unittest.main()
