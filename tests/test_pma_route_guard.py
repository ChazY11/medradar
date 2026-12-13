"""PRODUCT-QA #572: exact PMA route identity, with the wrong UDI model present."""
from __future__ import annotations

import sqlite3
from pathlib import Path
import unittest

import pytest

try:
    from fastapi.testclient import TestClient
except ImportError as error:
    raise unittest.SkipTest("optional FastAPI web stack is not installed") from error

from medradar.product.api import create_app
from medradar.radar.pma_identity import pma_parts


HEADERS = {"x-medradar-selfcheck": "product-defect-offensive-001"}
PMA_ROWS = {
    "P230035": ("Boston Scientific Corporation", "AGENT Paclitaxel-Coated Balloon Catheter", "OOB"),
    "P200029": ("Boston Scientific Corporation", "TheraSphere Y-90 Glass Microspheres System", "NAW"),
    "P160054": ("ABBOTT MEDICAL", "HeartMate 3 Left Ventricular Assist System", "DSQ"),
    "P250022": ("ABBOTT MEDICAL", "Volt PFA Catheter Sensor Enabled", "QZI"),
}


@pytest.fixture()
def app(tmp_path: Path):
    path = tmp_path / "reference.db"
    connection = sqlite3.connect(path)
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
        INSERT INTO udi_device VALUES (
            'di:wrong', '10652927426585', 'DemeGUT', 'CP230035B4P', NULL,
            'Demetech Corporation', '039436691', '[\"GAL\"]', NULL, '2019-07-12'
        );
        INSERT INTO udi_device VALUES (
            'di:unknown', '1', 'Wrong Unknown', 'CP999999B4P', NULL,
            'Wrong Manufacturer', '1', '[]', NULL, '2020-01-01'
        );
        CREATE VIRTUAL TABLE udi_model_fts USING fts5(
            version_or_model, content='udi_device', content_rowid='rowid', tokenize='trigram'
        );
        INSERT INTO udi_model_fts(rowid, version_or_model)
            SELECT rowid, version_or_model FROM udi_device;
    """)
    for number, (applicant, trade_name, code) in PMA_ROWS.items():
        connection.execute(
            "INSERT INTO pma_approval VALUES (?, '', ?, ?, 'generic', ?, '2024-01-01')",
            (number, applicant, trade_name, code),
        )
    connection.execute(
        "INSERT INTO pma_approval VALUES ('P230035', 'S001', ?, ?, 'generic', 'OOB', '2024-02-01')",
        PMA_ROWS["P230035"][:2],
    )
    connection.execute(
        "INSERT INTO pma_approval VALUES ('P790017', '', 'Medtronic', 'Legacy Device', 'generic', 'ABC', '2020-01-01')"
    )
    connection.commit()
    connection.close()
    return create_app(radar_dir=tmp_path)


@pytest.mark.parametrize("number", list(PMA_ROWS))
def test_real_pma_queries_show_their_own_approval(app, number: str):
    response = TestClient(app).get("/device", headers=HEADERS, params={"query": number})
    assert response.status_code == 200
    _, trade_name, _ = PMA_ROWS[number]
    assert trade_name in response.text
    assert "DemeGUT" not in response.text
    assert "Demetech" not in response.text
    assert "cfPMA/pma.cfm?id=" + number in response.text


def test_unknown_pma_fails_closed_even_when_its_digits_match_a_model(app):
    response = TestClient(app).get("/device", headers=HEADERS, params={"query": "P999999"})
    assert response.status_code == 200
    assert "本地 PMA 审批记录没有这个号码" in response.text
    assert "未使用型号、品牌或公司名包含回退" in response.text
    assert "Wrong Unknown" not in response.text
    assert "DemeGUT" not in response.text


@pytest.mark.parametrize("query", ["P230035/S001", "p230035:s001", "P230035:001"])
def test_supplement_versions_are_preserved(app, query: str):
    response = TestClient(app).get("/device", headers=HEADERS, params={"query": query})
    assert response.status_code == 200
    assert "AGENT" in response.text
    assert "S001" in response.text
    assert "DemeGUT" not in response.text


def test_unknown_supplement_does_not_show_the_parent(app):
    response = TestClient(app).get("/device", headers=HEADERS, params={"query": "P230035/S999"})
    assert "本地 PMA 审批记录没有这个号码" in response.text
    assert "AGENT" not in response.text


def test_unoptimised_real_pma_uses_the_same_path(app):
    response = TestClient(app).get("/device", headers=HEADERS, params={"query": "P790017"})
    assert "Legacy Device" in response.text
    assert "DemeGUT" not in response.text


def test_non_pma_queries_still_use_the_existing_device_router(app):
    response = TestClient(app).get("/device", headers=HEADERS, params={"query": "CP230035B4P"})
    assert response.status_code == 200
    assert "DemeGUT" in response.text


def test_identifier_parser_distinguishes_base_supplement_and_other_queries():
    assert pma_parts("P230035") == ("P230035", None)
    assert pma_parts("p230035/001") == ("P230035", "S001")
    assert pma_parts("K230035") is None
    assert pma_parts("CP230035B4P") is None
