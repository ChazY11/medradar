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


def test_answer_trials_and_patents_use_scholar_expansion_groups():
    con = sqlite3.connect(":memory:")
    con.executescript("""
        CREATE TABLE trial (query_key TEXT, nct_id TEXT, lead_sponsor TEXT, title TEXT, status TEXT,
            phase TEXT, study_type TEXT, start_date TEXT, completion_date TEXT, enrollment INTEGER,
            interventions TEXT, countries TEXT, condition TEXT);
        CREATE TABLE bulk_patent (patent_id TEXT, title TEXT, patent_date TEXT);
        CREATE TABLE bulk_patent_assignee (patent_id TEXT, organization_norm TEXT, assignee_type TEXT);
    """)
    con.executemany("INSERT INTO trial VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", [
        ("pulsed field ablation", "NCT101", "Farapulse Inc", "Pulsed Field Ablation for Atrial Fibrillation", "RECRUITING", "NA", "INTERVENTIONAL", "2026-01-01", "", 100, "pulsed field ablation catheter", "US", "AF"),
        ("PFA", "NCT102", "Acme", "PFA catheter safety study", "RECRUITING", "NA", "INTERVENTIONAL", "2026-02-01", "", 50, "PFA", "US", "AF"),
        ("medtronic stapler", "NCT201", "Medtronic Inc", "Medtronic stapler trial", "RECRUITING", "NA", "INTERVENTIONAL", "2026-03-01", "", 80, "surgical stapler", "US", "surgery"),
        ("stapling", "NCT202", "Medtronic Inc", "Stapler study in lung resection", "RECRUITING", "NA", "INTERVENTIONAL", "2026-04-01", "", 60, "stapler", "US", "lung"),
        ("medtronic stapler", "NCT201", "Medtronic Inc", "Medtronic stapler trial", "RECRUITING", "NA", "INTERVENTIONAL", "2026-03-01", "", 80, "surgical stapler", "US", "surgery"),
    ])
    con.executemany("INSERT INTO bulk_patent VALUES (?,?,?)", [
        ("PAT1", "Pulsed field ablation catheter with electrodes", "2025-01-01"),
        ("PAT2", "Medtronic stapler device", "2025-02-01"),
        ("PAT3", "Stapler query artifact", "2025-03-01"),
    ])
    con.executemany("INSERT INTO bulk_patent_assignee VALUES (?,?,?)", [
        ("PAT1", "ACME MEDICAL", "applicant"),
        ("PAT2", "MEDTRONIC INC", "applicant"),
        ("PAT3", "QUERY MATCHED", "query_matched"),
    ])
    con.commit()
    store = SimpleNamespace(conn=con)
    pfa = answer_search(store, "脉冲电场消融")
    tri = _lane(pfa, "trials")
    assert tri["total"] == 2 and any("Pulsed Field Ablation" in str(r["title"]) for r in tri["rows"])
    assert "Scholar 查询扩展" in tri["note"]
    pat = _lane(pfa, "patents")
    assert pat["total"] == 1 and any("Pulsed field ablation" in str(r["title"]) for r in pat["rows"])
    assert "申请人（受让人）与标题" in pat["note"]

    med = answer_search(store, "美敦力吻合器")
    mtri = _lane(med, "trials")
    assert mtri["total"] == 2
    mpat = _lane(med, "patents")
    assert mpat["total"] == 1 and any("Medtronic stapler" in str(r["title"]) for r in mpat["rows"])
