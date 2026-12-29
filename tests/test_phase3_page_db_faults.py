"""PHASE III round 48: page-level database read failure simulation.

Inject a reference store whose connection raises sqlite3.OperationalError("database disk image is malformed")
while the routes are being registered, then call the pages through FastAPI TestClient. Before this fix:
  * /company?q=<individual> returned 200 「没有这家公司」 (a claim about the register built from a failed read)
  * /compare?q=<individual> returned 200 「没有可比的公司」
After the fix all three surfaces say 「…读不出来 / 读库失败：OperationalError: database disk image is malformed」,
name the store path, and never turn a failed read into "not found". A healthy-store control still renders normally.
"""
from __future__ import annotations

import sqlite3
import unittest

import pytest

try:
    from fastapi.testclient import TestClient
except ImportError as error:  # pragma: no cover - optional web stack (CI offline suites have no FastAPI)
    # Same module-level skip form as tests/test_company_route_identity.py: pytest treats a bare pytest.skip at
    # import time as a collection error, while unittest.SkipTest makes the whole module skippable.
    raise unittest.SkipTest("optional FastAPI web stack is not installed") from error

from medradar.product.api import create_app
from medradar.radar import reference

ACME = "Acme Medical Inc."
MALFORMED = "database disk image is malformed"


def _tiny_reference(tmp_path):
    con = sqlite3.connect(tmp_path / "reference.db")
    con.executescript("""
        CREATE TABLE udi_company(company_name TEXT, labeler_duns TEXT, device_count INTEGER);
        CREATE TABLE udi_device(device_key TEXT, company_name TEXT);
        CREATE TABLE pma_approval(pma_number TEXT);
    """)
    con.execute("INSERT INTO udi_company VALUES (?, '1', 1)", (ACME,))
    con.execute("INSERT INTO udi_device VALUES ('k1', ?)", (ACME,))
    con.commit()
    con.close()


class _BrokenConn:
    def execute(self, *args, **kwargs):
        raise sqlite3.OperationalError(MALFORMED)

    def executescript(self, *args, **kwargs):
        raise sqlite3.OperationalError(MALFORMED)


class _BrokenStore:
    conn = _BrokenConn()

    def close(self):
        pass


def _broken_client(tmp_path, monkeypatch):
    _tiny_reference(tmp_path)
    # pages.register does `from .reference import UdiReference` while routes are registered, so patch BEFORE create_app.
    monkeypatch.setattr(reference, "UdiReference", lambda path: _BrokenStore())
    return TestClient(create_app(radar_dir=tmp_path), raise_server_exceptions=False)


def test_company_individual_read_failure_is_reported_not_turned_into_not_found(tmp_path, monkeypatch):
    client = _broken_client(tmp_path, monkeypatch)
    response = client.get("/company", params={"q": ACME})
    assert response.status_code == 200
    body = response.text
    assert "公司页读不出来" in body and "读库失败" in body and "OperationalError" in body and MALFORMED in body
    assert "reference.db" in body and "← 回到查询" in body
    assert "没有找到" not in body and "没有这家公司" not in body


def test_company_group_read_failure_stays_an_honest_error_page(tmp_path, monkeypatch):
    client = _broken_client(tmp_path, monkeypatch)
    body = client.get("/company", params={"q": "强生"}).text
    assert "集团页读不出来" in body and "读库失败" in body and "OperationalError" in body
    assert "0 个注册名" not in body and "没有找到" not in body


@pytest.mark.parametrize("query", [ACME, "强生"])
def test_compare_read_failure_is_reported_not_turned_into_no_comparable_companies(tmp_path, monkeypatch, query):
    client = _broken_client(tmp_path, monkeypatch)
    response = client.get("/compare", params={"q": query})
    assert response.status_code == 200
    body = response.text
    assert "公司对比读不出来" in body and "读库失败" in body and "OperationalError" in body and MALFORMED in body
    assert "没有可比的公司" not in body and "没有找到" not in body


def test_device_read_failure_is_reported_not_turned_into_unknown_clearance(tmp_path, monkeypatch):
    client = _broken_client(tmp_path, monkeypatch)
    response = client.get("/device", params={"query": "K250854"})
    assert response.status_code == 200
    body = response.text
    assert "设备页读不出来" in body and "读库失败" in body and "OperationalError" in body and MALFORMED in body
    assert "reference.db" in body and "← 回到查询" in body
    assert "没有找到" not in body and "注册表里没有这个号码" not in body


def test_trials_read_failure_is_an_honest_page_not_a_json_500(tmp_path, monkeypatch):
    client = _broken_client(tmp_path, monkeypatch)
    response = client.get("/trials")
    assert response.status_code == 200
    body = response.text
    assert "在研试验读不出来" in body and "读库失败" in body and "OperationalError" in body and MALFORMED in body
    assert "internal_error" not in body and "没有找到" not in body


def test_areas_malformed_db_is_not_diagnosed_as_a_moved_column_or_rebuild(tmp_path, monkeypatch):
    client = _broken_client(tmp_path, monkeypatch)
    response = client.get("/areas")
    assert response.status_code == 200
    body = response.text
    assert "技术领域读不出来" in body and "读库失败" in body and MALFORMED in body and "reference.db" in body
    assert "通常是表结构变了" not in body and "重建一次可修好" not in body


def test_answer_read_failure_is_not_turned_into_four_empty_lanes(tmp_path, monkeypatch):
    client = _broken_client(tmp_path, monkeypatch)
    response = client.get("/answer", params={"q": "K250854"})
    assert response.status_code == 200
    body = response.text
    assert "检索读不出来" in body and "读库失败" in body and "OperationalError" in body and MALFORMED in body
    assert "reference.db" in body
    assert "四条线都没有命中" not in body and "没有命中" not in body


def test_product_code_read_failure_is_not_reported_as_an_unknown_code_or_missed_snapshot(tmp_path, monkeypatch):
    client = _broken_client(tmp_path, monkeypatch)
    response = client.get("/code", params={"code": "FPA"})
    assert response.status_code == 200
    body = response.text
    assert "产品码读不出来" in body and "读库失败" in body and "OperationalError" in body and MALFORMED in body
    assert "在分类库里没有记录" not in body and "按这个码也数不到注册器械" not in body


def test_compare_export_refuses_with_503_instead_of_emitting_a_header_only_csv(tmp_path, monkeypatch):
    client = _broken_client(tmp_path, monkeypatch)
    response = client.get("/download", params={"kind": "compare", "format": "csv", "q": ACME})
    assert response.status_code == 503
    body = response.text
    assert "导出失败：读库失败" in body and "OperationalError" in body and MALFORMED in body
    assert "company,duns,devices" not in body  # no empty-looking artefact left behind


def test_paper_read_failure_is_a_named_page_not_a_json_500(tmp_path, monkeypatch):
    client = _broken_client(tmp_path, monkeypatch)
    response = client.get("/paper", params={"id": "PMC10002348"})
    assert response.status_code == 200
    body = response.text
    assert "论文页读不出来" in body and "读库失败" in body and "OperationalError" in body and MALFORMED in body
    assert "internal_error" not in body


def test_watch_missing_or_corrupt_ledger_is_a_named_page_not_a_json_500(tmp_path, monkeypatch):
    client = _broken_client(tmp_path, monkeypatch)
    response = client.get("/watch")
    assert response.status_code == 200
    body = response.text
    assert "研发方向简报读不出来" in body and "读库失败" in body and "台账路径" in body
    assert "internal_error" not in body


def test_healthy_store_control_renders_the_company_normally(tmp_path, monkeypatch):
    _tiny_reference(tmp_path)
    client = TestClient(create_app(radar_dir=tmp_path), raise_server_exceptions=False)
    response = client.get("/company", params={"q": ACME})
    assert response.status_code == 200
    body = response.text
    # The tiny fixture has only three tables, so the dossier legitimately names missing tables; what matters is that
    # the page itself rendered normally and did not hit the injected store failure page.
    assert ACME in body and "公司页读不出来" not in body and "database disk image is malformed" not in body
