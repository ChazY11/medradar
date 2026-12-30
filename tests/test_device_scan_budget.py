"""Distributed /device scans must not occupy every blocking worker token."""
from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from medradar.product.device_scan_budget import (
    DeviceScanBudget,
    configured_device_scan_limit,
    is_device_scan_scope,
)


async def _call(budget: DeviceScanBudget, path: str, query: bytes = b""):
    messages: list[dict] = []

    async def receive() -> dict:
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message: dict) -> None:
        messages.append(message)

    scope = {"type": "http", "method": "GET", "path": path, "query_string": query, "headers": [], "client": ("203.0.113.7", 1)}
    await budget(scope, receive, send)
    start = next(message for message in messages if message["type"] == "http.response.start")
    headers = {bytes(name).lower(): bytes(value) for name, value in start.get("headers", [])}
    body = b"".join(message.get("body", b"") for message in messages if message["type"] == "http.response.body")
    return int(start["status"]), headers, body


def test_configured_limit_reserves_capacity_and_rejects_bad_values(monkeypatch):
    monkeypatch.delenv("MEDRADAR_BLOCKING_THREADS", raising=False)
    monkeypatch.delenv("MEDRADAR_DEVICE_ROUTE_CONCURRENCY", raising=False)
    assert configured_device_scan_limit() == 2
    assert configured_device_scan_limit(8) == 2
    assert configured_device_scan_limit(6) == 2
    assert configured_device_scan_limit(4) == 2
    assert configured_device_scan_limit(3) == 2
    assert configured_device_scan_limit(2) == 1
    assert configured_device_scan_limit(1) == 1

    monkeypatch.setenv("MEDRADAR_BLOCKING_THREADS", "6")
    assert configured_device_scan_limit() == 2
    monkeypatch.setenv("MEDRADAR_DEVICE_ROUTE_CONCURRENCY", "99")
    assert configured_device_scan_limit() == 5
    monkeypatch.setenv("MEDRADAR_DEVICE_ROUTE_CONCURRENCY", "1")
    assert configured_device_scan_limit() == 1
    monkeypatch.setenv("MEDRADAR_DEVICE_ROUTE_CONCURRENCY", "bogus")
    assert configured_device_scan_limit() == 2
    monkeypatch.setenv("MEDRADAR_DEVICE_ROUTE_CONCURRENCY", "0")
    assert configured_device_scan_limit() == 2


@pytest.mark.parametrize("path,query,expected", [
    ("/device", b"query=K250854", True),
    ("/device", b"q=K250854", True),
    ("/device/", b"q=", True),
    ("/device", b"q=%4B250854", True),
    ("/api/radar/device", b"query=K250854", True),
    ("/api/radar/device/view", b"query=K250854", True),
    ("/device", b"", False),
    ("/device", b"limit=10", False),
    ("/healthz", b"q=ignored", False),
    ("/ops", b"query=ignored", False),
    ("/company", b"q=Medtronic", False),
    ("/paper", b"query=ignored", False),
    ("/download", b"q=K250854", False),
])
def test_only_device_scan_scopes_are_admitted_through_this_gate(path, query, expected):
    scope = {"type": "http", "path": path, "query_string": query}
    assert is_device_scan_scope(scope) is expected
    assert is_device_scan_scope({"type": "lifespan", "path": path}) is False


def test_excess_scans_refused_before_dispatch_while_other_pages_pass():
    entered: list[str] = []
    state = {"scan_active": 0, "scan_peak": 0}

    async def slow_page(scope, receive, send):
        path = str(scope["path"])
        entered.append(path)
        scan = is_device_scan_scope(scope)
        if scan:
            state["scan_active"] += 1
            state["scan_peak"] = max(state["scan_peak"], state["scan_active"])
        try:
            await asyncio.sleep(0.12)
            await send({"type": "http.response.start", "status": 200, "headers": []})
            await send({"type": "http.response.body", "body": path.encode()})
        finally:
            if scan:
                state["scan_active"] -= 1

    budget = DeviceScanBudget(slow_page, limit=2, retry_after=3)

    async def scenario():
        scans = [asyncio.create_task(_call(budget, "/device", b"q=K250854")) for _ in range(5)]
        await asyncio.sleep(0.02)
        health = await _call(budget, "/healthz")
        ops = await _call(budget, "/ops")
        landing = await _call(budget, "/device")
        paper = await _call(budget, "/paper", b"query=ignored")
        replies = await asyncio.gather(*scans)
        return health, ops, landing, paper, replies

    health, ops, landing, paper, replies = asyncio.run(scenario())
    assert health[0] == 200 and ops[0] == 200 and landing[0] == 200 and paper[0] == 200
    assert state["scan_peak"] == 2
    assert entered.count("/device") == 3  # two admitted scans plus the free landing
    assert entered.count("/healthz") == 1 and entered.count("/ops") == 1 and entered.count("/paper") == 1
    assert [response[0] for response in replies].count(200) == 2
    refused = [response for response in replies if response[0] == 429]
    assert len(refused) == 3
    for _, headers, body in refused:
        assert headers[b"retry-after"] == b"3" and headers[b"cache-control"] == b"no-store"
        assert "其他页面与 /healthz".encode() in body
    assert budget.stats() == {"limit": 2, "active": 0, "served": 2, "refused": 3}


def test_scan_slot_is_released_when_handler_raises():
    state = {"fail": True}

    async def sometimes_fails(scope, receive, send):
        if state["fail"]:
            state["fail"] = False
            raise RuntimeError("simulated scan failure")
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"ok"})

    budget = DeviceScanBudget(sometimes_fails, limit=1)
    with pytest.raises(RuntimeError, match="simulated scan failure"):
        asyncio.run(_call(budget, "/device", b"query=K250854"))
    assert budget.stats() == {"limit": 1, "active": 0, "served": 1, "refused": 0}
    status, _, body = asyncio.run(_call(budget, "/api/radar/device", b"query=K250854"))
    assert status == 200 and body == b"ok"
    assert budget.stats() == {"limit": 1, "active": 0, "served": 2, "refused": 0}


def test_sync_fastapi_device_scans_cannot_occupy_all_tokens_before_ops():
    """Real sync endpoints: two admitted scans block; a sync /ops still dispatches."""
    import threading
    import anyio.to_thread
    from fastapi import FastAPI
    from fastapi.responses import PlainTextResponse

    release = threading.Event()
    state = {"entered": 0, "active": 0, "peak": 0}
    app = FastAPI()
    app.add_middleware(DeviceScanBudget, limit=2, retry_after=2)

    @app.get("/device")
    def blocking_device():
        state["entered"] += 1
        state["active"] += 1
        state["peak"] = max(state["peak"], state["active"])
        try:
            release.wait(timeout=3)
            return PlainTextResponse("device")
        finally:
            state["active"] -= 1

    @app.get("/api/radar/device")
    def api_device():
        return blocking_device()

    @app.get("/ops")
    def quick_ops():
        return PlainTextResponse("ops")

    async def raw_get(path: str):
        messages: list[dict] = []

        async def receive():
            return {"type": "http.request", "body": b"", "more_body": False}

        async def send(message):
            messages.append(message)

        scope = {
            "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
            "method": "GET", "scheme": "http", "path": path, "raw_path": path.encode(),
            "query_string": b"query=K250854", "headers": [], "client": ("127.0.0.1", 1),
            "server": ("testserver", 80), "root_path": "",
        }
        await app(scope, receive, send)
        start = next(message for message in messages if message["type"] == "http.response.start")
        body = b"".join(message.get("body", b"") for message in messages if message["type"] == "http.response.body")
        return int(start["status"]), body

    async def scenario():
        anyio.to_thread.current_default_thread_limiter().total_tokens = 6
        scans = [asyncio.create_task(raw_get("/device")) for _ in range(3)]
        scans += [asyncio.create_task(raw_get("/api/radar/device")) for _ in range(3)]
        await asyncio.sleep(0.05)
        try:
            ops = await asyncio.wait_for(raw_get("/ops"), timeout=1.0)
        finally:
            release.set()
        replies = await asyncio.gather(*scans)
        return ops, replies

    ops, replies = asyncio.run(scenario())
    assert ops == (200, b"ops")
    assert state == {"entered": 2, "active": 0, "peak": 2}
    assert [response[0] for response in replies].count(200) == 2
    assert [response[0] for response in replies].count(429) == 4


def test_create_app_installs_device_budget_with_environment_limit(monkeypatch, tmp_path: Path):
    from medradar.product.api import create_app

    monkeypatch.setenv("MEDRADAR_DEVICE_ROUTE_CONCURRENCY", "3")
    app = create_app(radar_dir=tmp_path)
    entry = next(m for m in app.user_middleware if m.cls.__name__ == "DeviceScanBudget")
    assert entry.kwargs["limit"] == 3
