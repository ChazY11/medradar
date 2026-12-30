"""Unknown /paper ids must not exhaust every worker on slow external lookups."""
from __future__ import annotations

import importlib
import threading
import time

from medradar.radar import scholar


class _NeverAvailable:
    def __init__(self) -> None:
        self.timeout: float | None = None

    def acquire(self, timeout: float | None = None) -> bool:
        self.timeout = timeout
        return False

    def release(self) -> None:  # pragma: no cover - must not be reached
        raise AssertionError("a busy slot must not be released")


def _paper_row() -> dict:
    return {
        "source": "pubmed", "pmid": "40412875",
        "title": "Catheters and Tools with Pulsed Field Ablation",
        "abstract": "External abstract.", "authors": ["Oates CP"],
        "journal": "Cardiac Electrophysiology Clinics", "published_at": "2025/06/01",
        "url": "https://pubmed.ncbi.nlm.nih.gov/40412875/", "origin": "pubmed",
    }


def test_busy_external_lookup_degrades_before_any_upstream_call(monkeypatch):
    slots = _NeverAvailable()
    monkeypatch.setattr(scholar, "_EXTERNAL_LOOKUP_SLOTS", slots)
    monkeypatch.setattr(scholar, "EXTERNAL_LOOKUP_BUSY_WAIT_SECONDS", 0.012)
    monkeypatch.setattr(scholar, "paper_detail", lambda identifier, db_path=None: None)

    def should_not_call(*args, **kwargs):
        raise AssertionError("external request attempted without a capacity slot")

    monkeypatch.setattr(scholar, "search_external", should_not_call)
    out = scholar.external_paper("PMID 40412875")
    assert out["status"] == "busy"
    assert out["paper"] is None
    assert out["sources"] == {"external": "busy"}
    assert "busy" in out["error"]
    assert slots.timeout == 0.012


def test_external_lookup_cap_bounds_concurrency_and_releases_slot(monkeypatch):
    slots = threading.BoundedSemaphore(1)
    monkeypatch.setattr(scholar, "_EXTERNAL_LOOKUP_SLOTS", slots)
    monkeypatch.setattr(scholar, "EXTERNAL_LOOKUP_BUSY_WAIT_SECONDS", 0.01)
    monkeypatch.setattr(scholar, "paper_detail", lambda identifier, db_path=None: None)
    entered = threading.Event()
    finish = threading.Event()

    def slow_external(expanded, limit=3, sources=()):
        entered.set()
        assert finish.wait(2.0)
        return {
            "pubmed": {"status": "ok", "total": 1, "results": [_paper_row()]},
            "europepmc": {"status": "ok", "total": 0, "results": []},
            "crossref": {"status": "ok", "total": 0, "results": []},
        }

    monkeypatch.setattr(scholar, "search_external", slow_external)
    first: dict = {}
    thread = threading.Thread(target=lambda: first.setdefault("result", scholar.external_paper("PMID 40412875")))
    thread.start()
    assert entered.wait(1.0)
    started = time.perf_counter()
    second = scholar.external_paper("PMID 99999999")
    elapsed = time.perf_counter() - started
    assert second["status"] == "busy" and second["paper"] is None
    assert elapsed < 0.5, elapsed
    finish.set()
    thread.join(2.0)
    assert not thread.is_alive()
    assert first["result"]["status"] == "ok"
    assert first["result"]["paper"]["pmid"] == "40412875"
    assert slots.acquire(blocking=False), "slot leaked after completed external lookup"
    slots.release()


def test_external_lookup_releases_slot_when_upstream_raises(monkeypatch):
    slots = threading.BoundedSemaphore(1)
    monkeypatch.setattr(scholar, "_EXTERNAL_LOOKUP_SLOTS", slots)
    monkeypatch.setattr(scholar, "EXTERNAL_LOOKUP_BUSY_WAIT_SECONDS", 0.01)
    monkeypatch.setattr(scholar, "paper_detail", lambda identifier, db_path=None: None)

    def broken_external(*args, **kwargs):
        raise RuntimeError("upstream exploded")

    monkeypatch.setattr(scholar, "search_external", broken_external)
    out = scholar.external_paper("PMID 40412875")
    assert out["status"] == "error" and out["paper"] is None
    assert slots.acquire(blocking=False), "slot leaked after failed external lookup"
    slots.release()


def test_resolve_paper_detail_preserves_busy_state(monkeypatch):
    monkeypatch.setattr(scholar, "paper_detail", lambda identifier, db_path=None: None)
    monkeypatch.setattr(scholar, "external_paper", lambda identifier: {
        "status": "busy", "paper": None, "sources": {"external": "busy"},
    })
    out = scholar.resolve_paper_detail("PMID 40412875")
    assert out["status"] == "busy" and out["origin"] == "external"
    assert out["source_error"] == "busy" and out["paper"] is None


def test_unified_paper_html_reports_busy_without_claiming_not_found(monkeypatch):
    try:
        scholar_pages = importlib.import_module("medradar.radar.scholar_pages")
    except ModuleNotFoundError:
        return  # offline base environment has no FastAPI; deploy/workbench job covers renderer
    monkeypatch.setattr(scholar, "resolve_paper_detail", lambda identifier: {
        "status": "busy", "paper": None, "origin": "external", "source_error": "busy",
    })
    html = scholar_pages.unified_paper_html("PMID 40412875")
    assert "外部查询正忙，请稍后重试" in html
    assert "尚未完成核对" in html
    assert "尚未找到该论文" not in html
    assert "pubmed.ncbi.nlm.nih.gov/40412875" in html


def test_single_flight_does_not_cache_busy_page_but_caches_success(monkeypatch):
    from medradar.radar import pages

    cache: dict = {}
    calls: list[str] = []
    answers = iter(["<p>外部查询正忙，请稍后重试</p>", "<h1>real paper</h1>", "unused"])

    def render() -> str:
        value = next(answers)
        calls.append(value)
        return value

    cache_if = lambda html: "外部查询正忙，请稍后重试" not in html
    key = "paper:test-busy-not-cached"
    first = pages.single_flight(cache, key, 300.0, render, cache_if=cache_if)
    assert "外部查询正忙" in first
    assert key not in cache, "busy degradation page must not occupy the page cache"

    second = pages.single_flight(cache, key, 300.0, render, cache_if=cache_if)
    assert "real paper" in second and key in cache
    third = pages.single_flight(cache, key, 300.0, render, cache_if=cache_if)
    assert third == second and len(calls) == 2, "successful render should still be cached"
