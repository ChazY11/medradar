"""PROMETHEUS Round 18: transients (connection reset) in regulator listing fetch are retried twice."""
from __future__ import annotations

import urllib.error

from medradar.intelligence.events import field_notices


class _Response:
    def __init__(self, url: str, data: bytes):
        self.url = url
        self._data = data

    def read(self, limit: int) -> bytes:
        return self._data[:limit]

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def test_fetch_retries_connection_reset_then_succeeds(monkeypatch):
    calls = []
    sleeps = []

    def fake_urlopen(request, timeout=12):
        calls.append(request.full_url)
        if len(calls) == 1:
            raise urllib.error.URLError(ConnectionResetError(104, "Connection reset by peer"))
        return _Response(request.full_url, b"feed-bytes")

    monkeypatch.setattr(field_notices.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(field_notices.time, "sleep", sleeps.append)
    data = field_notices.fetch("https://www.bfarm.de/feed")
    assert data == b"feed-bytes"
    assert len(calls) == 2
    assert sleeps == [1.0]


def test_fetch_gives_up_after_three_transient_failures(monkeypatch):
    calls = []
    sleeps = []

    def fake_urlopen(request, timeout=12):
        calls.append(request.full_url)
        raise urllib.error.URLError(ConnectionResetError(104, "Connection reset by peer"))

    monkeypatch.setattr(field_notices.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(field_notices.time, "sleep", sleeps.append)
    try:
        field_notices.fetch("https://www.bfarm.de/feed")
        raise AssertionError("expected URLError")
    except urllib.error.URLError:
        pass
    assert len(calls) == 3
    assert sleeps == [1.0, 2.0]
