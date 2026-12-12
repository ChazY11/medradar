"""PRODUCT-QA #574: visible lineage scopes on the real application routes."""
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
from medradar.radar import lineage


@pytest.fixture()
def app(tmp_path: Path):
    connection = lineage.connect(str(tmp_path / "reference.db"))
    rows = [
        ("K251702", "K231671", "predicate_device", "Philips monitor predicate",
         "corpus510k", lineage.REGULATORY_PREDICATE),
        ("K251702", "K180881", "applicant_identity", "Edwards external measurement",
         "corpus510k", lineage.EXTERNAL_MEASUREMENT_PREDICATE),
        ("K213799", "K202405", "predicate_device", "Mindray predicate",
         "corpus510k", lineage.REGULATORY_PREDICATE),
        ("K213799", "K043103", "nightly", None, "nightly_json", lineage.INDEXED_ASSOCIATION),
    ]
    for subject, predicate, section, evidence, source, relation in rows:
        connection.execute(
            "INSERT INTO k510_lineage(subject_k, predicate_k, section_name, evidence,"
            " extracted_at, source, relation_type) VALUES (?,?,?,?,?,?,?)",
            (subject, predicate, section, evidence, "2026-12-12", source, relation),
        )
    connection.commit()
    connection.close()
    return create_app(radar_dir=tmp_path)


def test_philips_body_and_external_measurement_are_separate_on_device(app):
    response = TestClient(app).get("/device", params={"query": "K251702"})
    assert response.status_code == 200
    assert "监管等同性对照（不自动等于技术前代）" in response.text
    assert "外接测量对照（不等于整机前代）" in response.text
    assert "K231671" in response.text and "K180881" in response.text


def test_the_same_scopes_appear_on_the_lineage_page(app):
    response = TestClient(app).get("/lineage", params={"q": "K251702"})
    assert response.status_code == 200
    assert "监管关系（不是技术前代）" in response.text
    assert "K231671" in response.text and "K180881" in response.text


def test_mindray_indexed_association_is_not_a_document_claim(app):
    response = TestClient(app).get("/device", params={"query": "K213799"})
    assert "K202405" in response.text
    assert "K043103" in response.text
    assert "仅索引关联（未经正文确认）" in response.text


def test_missing_text_does_not_invent_a_faradrive_predicate(app):
    response = TestClient(app).get("/device", params={"query": "K263827"})
    assert response.status_code == 200
    assert "K262165" not in response.text
    assert "监管关系（不是技术前代）" not in response.text
