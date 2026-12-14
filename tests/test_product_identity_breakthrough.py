"""PRODUCT IDENTITY BREAKTHROUGH-001: real HTTP acceptance for search, identity and supplements."""
from __future__ import annotations

import json
from pathlib import Path
import sqlite3
import unittest

import pytest

try:
    from fastapi.testclient import TestClient
except ImportError as error:
    raise unittest.SkipTest("optional FastAPI web stack is not installed") from error

from medradar.product.api import create_app


RECORDS = {
    "K252739": {
        "device_name": "ETHICON 4000 45mm Compact Stapler (EC3DT45C); "
                       "ETHICON 4000 45mm Standard Stapler (EC3DT45S); "
                       "ETHICON 4000 45mm Long Stapler (EC3DT45L); "
                       "ETHICON 3D 45mm White Reload (ER45W)",
        "applicant": "Ethicon Endo-Surgery, LLC", "product_code": "GDW",
        "decision_date": "2025-12-17",
    },
    "K250835": {
        "device_name": "ETHICON 4000 60mm Compact Stapler (EC3D60C); "
                       "ETHICON 4000 60mm Standard Stapler (EC3D60S); "
                       "ETHICON 4000 60mm Long Stapler (EC3D60L)",
        "applicant": "Ethicon Endo-Surgery, LLC", "product_code": "GDW",
        "decision_date": "2025-05-14",
    },
    "K212301": {
        "device_name": "Sonicision 7 Curved Jaw Cordless Ultrasonic Dissection Device",
        "applicant": "Covidien, LLC", "product_code": "LFL", "decision_date": "2021-11-15",
    },
    "K200427": {
        "device_name": "Sonicision Cordless Ultrasonic Dissection Device",
        "applicant": "Covidien, LLC", "product_code": "LFL", "decision_date": "2020-11-10",
    },
    "K160176": {
        "device_name": "Signia Stapler", "applicant": "Covidien", "product_code": "GDW",
        "decision_date": "2016-04-26",
    },
    "K201672": {
        "device_name": "Signia Stapler (with new software)", "applicant": "Covidien",
        "product_code": "GDW", "decision_date": "2020-08-14",
    },
    "K170348": {
        "device_name": "Signia Four-Bay Smart Charger (to be used with Signia Stapler)",
        "applicant": "Covidien", "product_code": "GDW", "decision_date": "2017-07-14",
    },
    "K213799": {
        "device_name": "N Series Patient Monitors",
        "applicant": "Shenzhen Mindray Bio-Medical Electronics Co., Ltd.", "product_code": "MHX",
        "decision_date": "2021-06-18",
    },
    "K260098": {
        "device_name": "ePM Series Patient Monitor (ePM 10/ePM 12/ePM 15)",
        "applicant": "Shenzhen Mindray Bio-Medical Electronics Co., Ltd.", "product_code": "MHX",
        "decision_date": "2026-04-10",
    },
    "K253647": {
        "device_name": "Evita (V800); Evita (V600)",
        "applicant": "Draegerwerk AG & CO Kgaa", "product_code": "CBK",
        "decision_date": "2026-05-07",
    },
    "K223158": {
        "device_name": "LigaSure XP Maryland Jaw Sealer/Divider", "applicant": "Covidien, LLC",
        "product_code": "GEI", "decision_date": "2022-09-16",
    },
    "K031011": {
        "device_name": "LIGASURE 5MM LAPAROSCOPIC SEALER-DIVIDER, MODEL LS1500",
        "applicant": "Valleylab, Inc.", "product_code": "GEI", "decision_date": "2003-05-01",
    },
}


@pytest.fixture()
def client(tmp_path: Path):
    connection = sqlite3.connect(tmp_path / "reference.db")
    connection.executescript("""
        CREATE TABLE pma_approval(
            pma_number TEXT, supplement_number TEXT, applicant TEXT, trade_name TEXT,
            generic_name TEXT, product_code TEXT, decision_date TEXT
        );
        CREATE TABLE udi_device(
            device_key TEXT, di TEXT, brand_name TEXT, version_or_model TEXT,
            catalog_number TEXT, company_name TEXT, labeler_duns TEXT,
            product_codes TEXT, gmdn_name TEXT, publish_date TEXT
        );
        CREATE TABLE udi_premarket(submission_number TEXT, device_key TEXT);
        CREATE TABLE udi_company(company_name TEXT, labeler_duns TEXT, device_count INTEGER);
    """)
    connection.execute("INSERT INTO pma_approval VALUES "
                       "('P230035', '', 'Boston Scientific', 'AGENT Balloon', 'generic', 'OOB', '2024-03-01')")
    connection.execute("INSERT INTO pma_approval VALUES "
                       "('P230035', 'S008', 'Boston Scientific', 'AGENT 40 mm Balloon Length', "
                       "'generic', 'OOB', '2026-11-13')")
    connection.execute("INSERT INTO pma_approval VALUES "
                       "('P160054', 'S008', 'ABBOTT MEDICAL', 'HeartMate 3', "
                       "'generic', 'DSQ', '2018-10-18')")
    for model, variant in (("EC3DT45C", "Compact"), ("EC3DT45S", "Standard"),
                           ("EC3DT45L", "Long")):
        connection.execute(
            "INSERT INTO udi_device VALUES (?, ?, ?, ?, NULL, ?, '1', '[\"GDW\"]', NULL, '2026-01-01')",
            ("di:" + model, "1070503604355" + variant[0], "ETHICON 4000 45mm " + variant + " Stapler",
             model, "Ethicon Endo-Surgery, LLC"))
        connection.execute("INSERT INTO udi_premarket VALUES ('K252739', ?)", ("di:" + model,))
    connection.commit()
    connection.close()
    corpus = tmp_path / "corpus510k"
    corpus.mkdir()
    (tmp_path / "510k_index.json").write_text(json.dumps({"records": RECORDS}), encoding="utf-8")
    (corpus / "510k_summary_K212301.json").write_text(json.dumps({
        "identifier": "K212301", "status": "text", "text_chars": 500,
        "sections": {"applicant_identity": "located at https://www.accessdata.fda.gov identifies combination"},
    }), encoding="utf-8")
    (corpus / "510k_summary_K212301.txt").write_text(
        "Device Name\nSonicision 7 Curved Jaw Cordless Ultrasonic Dissection Device\n",
        encoding="utf-8")
    return TestClient(create_app(radar_dir=tmp_path))


def test_chinese_company_spec_and_category_survive_as_one_query(client):
    response = client.get("/device", params={"query": "强生 45mm 电动吻合器"})
    assert response.status_code == 200
    assert "查询理解" in response.text
    assert "45 mm" in response.text and "强生" in response.text and "吻合器" in response.text
    assert "K252739" in response.text
    for model in ("EC3DT45C", "EC3DT45S", "EC3DT45L"):
        assert model in response.text
    assert "K250835" not in response.text and "EC3D60" not in response.text
    assert "ER45W" not in response.text, "钉仓不得充当 45 mm 整机候选"


def test_natural_query_connects_to_the_existing_exact_model_route(client):
    candidates = client.get("/device", params={"query": "强生 45mm 电动吻合器"})
    assert 'href="/device?query=EC3DT45L"' in candidates.text
    exact = client.get("/device", params={"query": "EC3DT45L"})
    assert exact.status_code == 200
    assert "EC3DT45L" in exact.text and "K252739" in exact.text
    assert "没有找到" not in exact.text


def test_english_family_returns_evidence_backed_choices_not_one_arbitrary_model(client):
    response = client.get("/device", params={"query": "ETHICON 4000"})
    assert response.status_code == 200 and "没有找到" not in response.text
    assert "K252739" in response.text and "K250835" in response.text
    assert "45 mm" in response.text and "60 mm" in response.text
    assert "cfPMN/pmn.cfm?ID=K252739" in response.text


def test_generation_and_manufacturer_do_not_fall_back_to_the_old_platform(client):
    response = client.get("/device", params={"query": "美敦力 Sonicision 7 无线超声刀"})
    assert response.status_code == 200
    assert "K212301" in response.text and "Covidien" in response.text
    assert "K200427" not in response.text
    assert "Sonicision" in response.text and "7" in response.text


def test_platform_candidates_exclude_accessories(client):
    response = client.get("/device", params={"query": "Signia 吻合平台"})
    assert "K160176" in response.text and "K201672" in response.text
    assert "K170348" not in response.text, "充电器不是 Signia 吻合平台"


def test_an_unproven_spec_is_stated_and_a_conflicting_spec_is_excluded(client):
    response = client.get("/device", params={"query": "LigaSure 7mm 血管闭合器"})
    assert "K223158" in response.text
    assert "K031011" not in response.text, "5 mm 不得冒充 7 mm"
    assert "7 mm" in response.text and "未证实" in response.text


def test_untargeted_monitor_query_keeps_both_company_and_category(client):
    response = client.get("/device", params={"query": "迈瑞患者监护仪"})
    assert "K213799" in response.text and "K260098" in response.text
    assert "Mindray" in response.text and "DC-32" not in response.text


def test_untargeted_respiratory_model_does_not_pull_in_its_sibling(client):
    response = client.get("/device", params={"query": "Evita V800 呼吸机"})
    assert "K253647" in response.text and "Evita (V800)" in response.text
    assert "Evita (V600)" not in response.text


def test_an_unknown_product_still_fails_closed(client):
    response = client.get("/device", params={"query": "不存在的型号"})
    assert response.status_code == 200
    assert "没有找到" in response.text and "查询理解" not in response.text


def test_exact_clearance_applicant_prefers_the_fda_index_over_ocr_prose(client):
    response = client.get("/device", params={"query": "K212301"})
    assert response.status_code == 200
    assert "Covidien, LLC" in response.text
    assert "located at https://www.accessdata.fda.gov" not in response.text


@pytest.mark.parametrize("number,day", [("P230035S008", "2026-11-13"),
                                        ("P160054S008", "2018-10-18")])
def test_supplement_has_its_own_original_and_decision_timeline(client, number, day):
    response = client.get("/device", params={"query": number})
    assert response.status_code == 200
    assert "cfPMA/pma.cfm?id=" + number in response.text
    assert "FDA 补充批准" in response.text and day in response.text
    assert "进入 UDI 注册表" not in response.text
    assert "主批文正文不是这次补充" in response.text


def test_base_pma_link_stays_on_the_base_record(client):
    response = client.get("/device", params={"query": "P230035"})
    assert response.status_code == 200
    assert "cfPMA/pma.cfm?id=P230035" in response.text
    assert "cfPMA/pma.cfm?id=P230035S008" not in response.text
