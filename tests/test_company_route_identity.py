"""PRODUCT-QA #577: device-to-company links survive FDA OCR fragments safely."""
from __future__ import annotations

import sqlite3
from pathlib import Path
from urllib.parse import unquote_plus
import unittest

import pytest

try:
    from fastapi.testclient import TestClient
except ImportError as error:
    raise unittest.SkipTest("optional FastAPI web stack is not installed") from error

from medradar.product.api import create_app
from medradar.radar.company_identity import canonical_company
from medradar.radar.reference import UdiReference


MINDRAY = "Shenzhen Mindray Bio-Medical Electronics Co., Ltd."
ABBOTT = "Abbott Molecular, Inc."
ZIMMER = "Zimmer Biomet, Inc."


@pytest.fixture()
def app(tmp_path: Path):
    connection = sqlite3.connect(tmp_path / "reference.db")
    connection.executescript("""
        CREATE TABLE udi_company(company_name TEXT, labeler_duns TEXT, device_count INTEGER);
        CREATE TABLE udi_device(device_key TEXT, company_name TEXT);
        CREATE TABLE pma_approval(pma_number TEXT);
    """)
    for name in (MINDRAY, ABBOTT, ZIMMER):
        connection.execute("INSERT INTO udi_company VALUES (?, '1', 1)", (name,))
    connection.execute("INSERT INTO udi_device VALUES ('k1', ?)", (MINDRAY,))
    connection.execute("INSERT INTO udi_device VALUES ('k2', ?)", (ABBOTT,))
    connection.commit()
    connection.close()
    return create_app(radar_dir=tmp_path)


def test_mindray_ocr_fragment_redirects_to_legal_company(app):
    response = TestClient(app).get(
        "/company", params={"q": "Shenzhen Mindray Bio -medical Electronics Co., L td ."},
        follow_redirects=False,
    )
    assert response.status_code == 307
    assert MINDRAY in unquote_plus(response.headers["location"])


def test_abbott_address_fragment_redirects_to_legal_company(app):
    response = TestClient(app).get(
        "/company", params={"q": "s Name and Address: Abbott Molecular , Inc."},
        follow_redirects=False,
    )
    assert response.status_code == 307
    assert ABBOTT in unquote_plus(response.headers["location"])


def test_non_demo_ocr_fragment_uses_the_same_rule(app):
    response = TestClient(app).get(
        "/company", params={"q": "s Name and Address: Zimmer Biomet , Inc."},
        follow_redirects=False,
    )
    assert response.status_code == 307
    assert ZIMMER in unquote_plus(response.headers["location"])


def test_redirect_reaches_a_real_company_profile(app):
    client = TestClient(app)
    response = client.get(
        "/company", params={"q": "Shenzhen Mindray Bio -medical Electronics Co., L td ."},
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert MINDRAY in response.text
    assert "没有找到" not in response.text


def test_exact_legal_name_does_not_redirect(app):
    response = TestClient(app).get("/company", params={"q": ABBOTT}, follow_redirects=False)
    assert response.status_code == 200


def test_unknown_fragment_is_not_guessed(app):
    response = TestClient(app).get(
        "/company", params={"q": "s Name and Address: Unknown Manufacturer , Inc."},
        follow_redirects=False,
    )
    assert response.status_code == 200
    assert "location" not in response.headers


def test_duplicate_compact_names_are_not_merged(tmp_path: Path):
    connection = sqlite3.connect(tmp_path / "reference.db")
    connection.execute("CREATE TABLE udi_company(company_name TEXT)")
    connection.execute("INSERT INTO udi_company VALUES ('A B Medical')")
    connection.execute("INSERT INTO udi_company VALUES ('AB Medical')")
    connection.commit()
    connection.close()
    reference = UdiReference(str(tmp_path / "reference.db"))
    try:
        # Both legal rows share one compact key. No unique answer means no redirect/merge.
        assert canonical_company(reference, "A B Medical") == ""
    finally:
        reference.close()
