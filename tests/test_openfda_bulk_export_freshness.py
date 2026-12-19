"""openFDA bulk export freshness: a cached archive must prove *which* export it is.

Measured 2026-12-19: ``https://api.fda.gov/download.json`` reported ``export_date``
2026-12-16 with 176,954 records while the on-disk archive
(``device-510k-0001-of-0001.json.zip``) was still the 2026-11-20 export, and a re-run
made **0 network calls** because ``_download`` only tested ``target.exists()`` and the
ZIP CRC.  The partition filename is stable across exports, so the filename cannot
carry that identity; these tests pin the sidecar contract that does.

No network and no ``ijson``: only ``_download`` / ``_manifest`` are exercised here.
"""
from __future__ import annotations

import io
import json
import zipfile

import pytest

from medradar.intelligence.sources import openfda_bulk


def _zip_bytes(payload: dict) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("device-510k-0001-of-0001.json", json.dumps(payload))
    return buffer.getvalue()


OLD_ZIP = _zip_bytes({"results": [{"k_number": "K200001", "decision_date": "2020-01-02"}]})
NEW_ZIP = _zip_bytes({"results": [{"k_number": "K240001", "decision_date": "2024-01-02"}]})
URL = "https://api.fda.gov/download/device/510k/device-510k-0001-of-0001.json.zip"


class _FakeResponse:
    def __init__(self, payload: bytes, status: int = 200) -> None:
        self._payload = payload
        self.status = status

    def read(self, size: int = -1) -> bytes:
        if size < 0 or size > len(self._payload):
            size = len(self._payload)
        block, self._payload = self._payload[:size], self._payload[size:]
        return block

    def __enter__(self) -> "_FakeResponse":
        return self

    def __exit__(self, *exc) -> bool:
        return False


class _Server:
    """Records every request; serves ``payload`` and honours Range only if asked."""

    def __init__(self, monkeypatch, payload: bytes) -> None:
        self.payload = payload
        self.requests: list[tuple[str, dict]] = []
        server = self

        def fake_urlopen(request, timeout=None):
            server.requests.append((request.full_url, dict(request.header_items())))
            return _FakeResponse(server.payload)

        monkeypatch.setattr(openfda_bulk.urllib.request, "urlopen", fake_urlopen)


def _sidecar(path):
    return openfda_bulk._export_meta_path(path)


def test_a_legacy_archive_without_a_sidecar_is_refetched(tmp_path, monkeypatch):
    """The reported bug: CRC-valid bytes from an unknown export used to count as a cache hit."""
    target = tmp_path / "device-510k-0001-of-0001.json.zip"
    target.write_bytes(OLD_ZIP)                     # no .export.json next to it
    server = _Server(monkeypatch, NEW_ZIP)

    path, reused = openfda_bulk._download(
        URL, target, expected={"export_date": "2026-12-16", "records": 176954})

    assert reused is False
    assert len(server.requests) == 1, "an unprovable cache must not skip the download"
    assert path.read_bytes() == NEW_ZIP
    meta = json.loads(_sidecar(target).read_text(encoding="utf-8"))
    assert meta["export_date"] == "2026-12-16"
    assert meta["records"] == 176954
    assert meta["url"] == URL
    assert meta["complete"] is True


def test_the_same_export_is_reused_without_a_network_call(tmp_path, monkeypatch):
    target = tmp_path / "device-510k-0001-of-0001.json.zip"
    server = _Server(monkeypatch, NEW_ZIP)
    expected = {"export_date": "2026-12-16", "records": 176954}

    _path, first_reused = openfda_bulk._download(URL, target, expected=expected)
    _path, second_reused = openfda_bulk._download(URL, target, expected=expected)

    assert first_reused is False
    assert second_reused is True
    assert len(server.requests) == 1


def test_a_newer_export_date_replaces_the_cached_archive(tmp_path, monkeypatch):
    """The 2026-11-20 archive must be replaced when the manifest says 2026-12-16."""
    target = tmp_path / "device-510k-0001-of-0001.json.zip"
    old_server = _Server(monkeypatch, OLD_ZIP)
    openfda_bulk._download(URL, target, expected={"export_date": "2026-11-20", "records": 170000})
    assert len(old_server.requests) == 1

    new_server = _Server(monkeypatch, NEW_ZIP)
    path, reused = openfda_bulk._download(
        URL, target, expected={"export_date": "2026-12-16", "records": 176954})

    assert reused is False
    assert len(new_server.requests) == 1
    assert path.read_bytes() == NEW_ZIP
    meta = json.loads(_sidecar(target).read_text(encoding="utf-8"))
    assert meta["export_date"] == "2026-12-16"


def test_a_partial_from_another_export_is_discarded_not_appended(tmp_path, monkeypatch):
    """Resuming bytes of a different export would splice two files and fail CRC after 238 MB."""
    target = tmp_path / "device-510k-0001-of-0001.json.zip"
    partial = target.with_suffix(target.suffix + ".part")
    partial.write_bytes(b"stale-export-bytes")
    _sidecar(target).write_text(json.dumps({
        "url": URL, "export_date": "2026-11-20", "records": 170000, "complete": False,
    }), encoding="utf-8")
    server = _Server(monkeypatch, NEW_ZIP)

    path, reused = openfda_bulk._download(
        URL, target, expected={"export_date": "2026-12-16", "records": 176954})

    assert reused is False
    headers = {key.lower(): value for key, value in server.requests[0][1].items()}
    assert "range" not in headers, "a partial from a different export must not be resumed"
    assert path.read_bytes() == NEW_ZIP
    assert not partial.exists()


def test_a_corrupt_archive_is_refetched_even_when_the_sidecar_matches(tmp_path, monkeypatch):
    target = tmp_path / "device-510k-0001-of-0001.json.zip"
    expected = {"export_date": "2026-12-16", "records": 176954}
    _Server(monkeypatch, NEW_ZIP)
    openfda_bulk._download(URL, target, expected=expected)
    target.write_bytes(b"not a zip any more")

    server = _Server(monkeypatch, NEW_ZIP)
    path, reused = openfda_bulk._download(URL, target, expected=expected)

    assert reused is False
    assert len(server.requests) == 1
    assert path.read_bytes() == NEW_ZIP


def test_the_manifest_asks_for_a_fresh_copy():
    """A cached /download.json pins the run to the export it first saw (the 2026-11 bug)."""
    calls: list[tuple[str, dict]] = []

    class _Fetcher:
        def get_json(self, url, params=None, **kwargs):
            calls.append((url, dict(kwargs)))
            return {"results": {"device": {}}}

    openfda_bulk._manifest(_Fetcher())

    assert calls == [(openfda_bulk.MANIFEST, {"refresh": True})]


@pytest.mark.parametrize("recorded", [None, {"url": URL, "export_date": "2026-12-16",
                                             "records": 176954, "complete": True, "stale": True}])
def test_a_sidecar_marked_stale_or_missing_is_not_reused(tmp_path, monkeypatch, recorded):
    target = tmp_path / "device-510k-0001-of-0001.json.zip"
    target.write_bytes(NEW_ZIP)
    if recorded is not None:
        _sidecar(target).write_text(json.dumps(recorded), encoding="utf-8")
    server = _Server(monkeypatch, NEW_ZIP)

    _path, reused = openfda_bulk._download(
        URL, target, expected={"export_date": "2026-12-16", "records": 176954})

    assert reused is False
    assert len(server.requests) == 1
