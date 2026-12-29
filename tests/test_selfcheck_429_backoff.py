"""Self-check clients must back off from ExportBudget's honest HTTP 429."""

from __future__ import annotations

import email.message
import io
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for entry in (str(ROOT), str(ROOT / "tools")):
    if entry not in sys.path:
        sys.path.insert(0, entry)

import basis_check  # noqa: E402
from tools import export_parity  # noqa: E402


def test_export_parity_retries_429_and_honours_retry_after(monkeypatch):
    replies = iter([
        (429, {"Retry-After": "1"}, b"busy"),
        (429, {"retry-after": "2"}, b"busy"),
        (200, {"X-Medradar-Rows": "0", "X-Medradar-Kind": "map"}, b"{}"),
    ])
    calls, sleeps = [], []
    monkeypatch.setattr(export_parity, "_request", lambda url, auth, timeout: next(replies))
    monkeypatch.setattr(export_parity.time, "sleep", lambda seconds: sleeps.append(seconds))
    status, headers, body = export_parity._request_with_retry("http://example.test/x", "", 2.0)
    assert status == 200 and body == b"{}"
    assert headers["X-Medradar-Kind"] == "map"
    assert sleeps == [1.0, 2.0]


def test_export_parity_stops_after_bounded_429_retries(monkeypatch):
    calls, sleeps = [], []
    monkeypatch.setattr(export_parity, "_request", lambda url, auth, timeout: (calls.append(url) or (429, {}, b"busy")))
    monkeypatch.setattr(export_parity.time, "sleep", lambda seconds: sleeps.append(seconds))
    status, _headers, _body = export_parity._request_with_retry("http://example.test/x", "", 2.0)
    assert status == 429
    assert len(calls) == export_parity.MAX_429_RETRIES + 1
    assert len(sleeps) == export_parity.MAX_429_RETRIES


class _Response:
    def __init__(self, body: str):
        self.body = body.encode("utf-8")

    def read(self):
        return self.body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def test_basis_check_retries_429_then_reads_body(monkeypatch):
    calls, sleeps = [], []

    def fake_urlopen(request, timeout=None):
        calls.append(request.full_url)
        if len(calls) < 3:
            headers = email.message.Message()
            headers["Retry-After"] = "1"
            raise urllib.error.HTTPError(request.full_url, 429, "Too Many Requests", headers, io.BytesIO(b"busy"))
        return _Response("ok")

    monkeypatch.setattr(basis_check.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(basis_check.time, "sleep", lambda seconds: sleeps.append(seconds))
    assert basis_check._fetch("http://example.test", "/p") == "ok"
    assert len(calls) == 3 and sleeps == [1.0, 1.0]


def test_basis_check_does_not_retry_non_429(monkeypatch):
    calls, sleeps = [], []

    def fake_urlopen(request, timeout=None):
        calls.append(request.full_url)
        raise urllib.error.HTTPError(request.full_url, 404, "Not Found", email.message.Message(), io.BytesIO(b"no"))

    monkeypatch.setattr(basis_check.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(basis_check.time, "sleep", lambda seconds: sleeps.append(seconds))
    assert basis_check._fetch("http://example.test", "/missing") is None
    assert len(calls) == 1 and sleeps == []
