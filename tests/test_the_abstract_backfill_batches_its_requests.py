"""Batching is what makes the abstract backfill finish at all.

Measured from the production server (2026-12-13):

    single PMCID query    http=000 after 25.0 s   ← times out
    OR query, 4 PMCID     http=200 after 23.1 s   4/4 abstractText

The cost is per request, so one-at-a-time ≈ 23 s per paper (5,943 papers ≈ 38 h) while batches of 50 cost
~23 s per 50 (~45 min for the corpus). The first production run did prove the mechanism — 25 real
abstracts landed — but at a rate that would never cover the corpus.
"""

from __future__ import annotations

import importlib.util
import json
import pathlib
from urllib.parse import parse_qs, urlparse

ROOT = pathlib.Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "backfill_paper_abstracts", ROOT / "tools" / "ops" / "backfill_paper_abstracts.py")
assert SPEC and SPEC.loader
backfill = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(backfill)


class _FakeResponse:
    def __init__(self, payload: dict) -> None:
        self._payload = json.dumps(payload).encode()

    def read(self) -> bytes:
        return self._payload

    def __enter__(self) -> "_FakeResponse":
        return self

    def __exit__(self, *exc: object) -> None:
        return None


def test_an_empty_batch_makes_no_request(monkeypatch):
    def _boom(*args, **kwargs):
        raise AssertionError("空批次不该发请求")

    monkeypatch.setattr(backfill.urllib.request, "urlopen", _boom)
    assert backfill.fetch_batch([]) == {}


def test_one_request_carries_the_whole_batch(monkeypatch):
    seen: list[str] = []

    def _open(request, timeout=0):
        seen.append(request.full_url)
        return _FakeResponse({"resultList": {"result": [
            {"pmcid": "PMC1", "abstractText": "burst pressure 1470 mmHg"},
            {"pmcid": "PMC2", "abstractText": ""},
            {"pmcid": "PMC3"},
        ]}})

    monkeypatch.setattr(backfill.urllib.request, "urlopen", _open)
    got = backfill.fetch_batch(["PMC1", "PMC2", "PMC3"])

    assert len(seen) == 1, "一批只应发一次请求"
    # URL 会被百分号编码（PMCID%3APMC1+OR+…），所以解码后再断言
    query = parse_qs(urlparse(seen[0]).query)["query"][0]
    assert "PMCID:PMC1" in query and "PMCID:PMC3" in query
    assert " OR " in query
    assert got == {"PMC1": "burst pressure 1470 mmHg"}, "空摘要不能写入——不编造"


def test_a_failed_request_returns_empty_rather_than_raising(monkeypatch):
    def _fail(request, timeout=0):
        raise TimeoutError("measured: http=000 after 25 s")

    monkeypatch.setattr(backfill.urllib.request, "urlopen", _fail)
    monkeypatch.setattr(backfill.time, "sleep", lambda *_: None)
    assert backfill.fetch_batch(["PMC1"], retries=0) == {}


def test_the_cli_offers_batching():
    """`--batch` 不是可选项：没有它，5,943 篇要跑 38 小时。"""
    source = (ROOT / "tools" / "ops" / "backfill_paper_abstracts.py").read_text(encoding="utf-8")
    assert '"--batch"' in source
    assert "def fetch_batch(" in source
