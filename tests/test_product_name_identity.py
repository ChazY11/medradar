"""PRODUCT-QA #572: product-name fallbacks must not replace the requested device."""
from __future__ import annotations

import json
from pathlib import Path
import unittest

import pytest

try:
    from fastapi.testclient import TestClient
except ImportError as error:
    raise unittest.SkipTest("optional FastAPI web stack is not installed") from error

from fastapi.responses import HTMLResponse

from medradar.product.api import create_app
from medradar.radar.pma_identity import _identity_matches, _unknown_product


HEADERS = {"x-medradar-selfcheck": "product-defect-offensive-001"}


@pytest.fixture()
def app(tmp_path: Path):
    (tmp_path / "reference.db").write_bytes(b"")
    (tmp_path / "corpus510k").mkdir()
    (tmp_path / "510k_index.json").write_text(json.dumps({
        "records": {
            "K230931": {"device_name": "Atlan A350 Anaesthesia Workstation"},
            "K253647": {"device_name": "Evita V800 Ventilator"},
            "K263682": {"device_name": "BioCharge"},
            "K260001": {"device_name": "Evolut FX+"},
            "K260002": {"device_name": "Aisys CS2"},
            "K260003": {"device_name": "Evolut FX"},
            "K260004": {"device_name": "Evolut FX+ Pro"},
        }
    }), encoding="utf-8")
    return create_app(radar_dir=tmp_path)


@pytest.mark.parametrize("query, expected", [
    ("Atlan A350", "K230931"),
    ("Evita V800", "K253647"),
    ("BioCharge", "K263682"),
    ("Evolut FX+", "K260001"),
    ("Aisys CS2", "K260002"),
])
def test_exact_product_names_map_to_their_fda_clearance(app, query: str, expected: str):
    response = TestClient(app).get("/device", headers=HEADERS, params={"query": query}, follow_redirects=False)
    assert response.status_code == 307
    assert response.headers["location"] == "/device?query=" + expected


def test_a_missing_product_is_not_replaced_by_xia_evolution():
    response = HTMLResponse("<h1>XIA 4.5 EVOLUTION</h1>")
    assert not _identity_matches(response, "Evolut FX+")
    unknown = _unknown_product("Evolut FX+")
    assert "没有可靠匹配" in unknown
    assert "XIA 4.5 EVOLUTION" not in unknown
