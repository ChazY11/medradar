"""PHASE III round 54: radar ledger (radar.db) corrupt-file fault simulation for the event library.

sqlite3.connect() is lazy, so a garbage radar.db passed event_library._connect() and raised only at the first SELECT.
Before this fix /event-library, /event-library/trace and /event-library/<id> answered a JSON 500; the trace helpers
additionally swallowed sqlite errors and would otherwise have claimed 「库内未发现」. Now all three say
「radar.db 读不出来 / 读库失败：DatabaseError: file is not a database」 and explicitly keep the distinction from absence.
"""
from __future__ import annotations

import unittest

import pytest

try:
    from fastapi.testclient import TestClient
except ImportError as error:  # pragma: no cover - optional web stack in CI offline suites
    raise unittest.SkipTest("optional FastAPI web stack is not installed") from error

from medradar.product.api import create_app


def _corrupt_ledger_client(tmp_path, monkeypatch):
    (tmp_path / "radar.db").write_bytes(b"not a sqlite database at all " * 20)
    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    return TestClient(create_app(radar_dir=tmp_path), raise_server_exceptions=False)


def test_event_library_corrupt_ledger_is_a_named_error_not_json_500(tmp_path, monkeypatch):
    client = _corrupt_ledger_client(tmp_path, monkeypatch)
    response = client.get("/event-library")
    assert response.status_code == 200
    body = response.text
    assert "radar.db 读不出来" in body and "读库失败" in body and "DatabaseError" in body and "not a database" in body
    assert "不表示没有事件" in body
    assert "internal_error" not in body and "没有匹配的事件" not in body


def test_event_trace_corrupt_ledger_is_a_read_failure_not_out_of_library(tmp_path, monkeypatch):
    client = _corrupt_ledger_client(tmp_path, monkeypatch)
    response = client.get("/event-library/trace", params={"q": "Z-0739-2027"})
    assert response.status_code == 200
    body = response.text
    assert "radar.db 读不出来" in body and "读库失败" in body and "DatabaseError" in body and "not a database" in body
    assert "不代表该编号不存在" in body
    assert "库内未发现" not in body and "internal_error" not in body


def test_radar_page_corrupt_ledger_names_the_failure_instead_of_no_changes(tmp_path, monkeypatch):
    client = _corrupt_ledger_client(tmp_path, monkeypatch)
    response = client.get("/radar")
    assert response.status_code == 200
    body = response.text
    assert "雷达台账读不出来" in body and "读不到雷达台账：DatabaseError" in body
    assert "不代表没有变化记录" in body and "也不是在产出的源为 0" in body
    assert "还没有任何变化记录" not in body and "internal_error" not in body


def test_event_detail_corrupt_ledger_is_a_read_failure_not_404_unknown_event(tmp_path, monkeypatch):
    client = _corrupt_ledger_client(tmp_path, monkeypatch)
    response = client.get("/event-library/ev_test123")
    assert response.status_code == 200
    body = response.text
    assert "事件库读不出来" in body and "radar.db 读不出来" in body and "读库失败" in body and "DatabaseError" in body
    assert "不代表该事件不存在" in body
    assert "事件未找到" not in body and "internal_error" not in body
