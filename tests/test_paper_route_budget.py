"""The blocking /paper route must not take every worker thread from /ops."""
from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from medradar.product.paper_lookup_budget import (
    PaperLookupBudget,
    configured_paper_lookup_limit,
)


async def _call(budget: PaperLookupBudget, path: str) -> tuple[int, dict[bytes, bytes], bytes]:
    messages: list[dict] = []

    async def receive() -> dict:
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message: dict) -> None:
        messages.append(message)

    scope = {"type": "http", "method": "GET", "path": path, "headers": [], "client": ("203.0.113.7", 1)}
    await budget(scope, receive, send)
    start = next(message for message in messages if message["type"] == "http.response.start")
    headers = {bytes(name).lower(): bytes(value) for name, value in start.get("headers", [])}
    body = b"".join(message.get("body", b"") for message in messages if message["type"] == "http.response.body")
    return int(start["status"]), headers, body


def test_configured_limit_reserves_capacity_and_rejects_bad_values(monkeypatch):
    monkeypatch.delenv("MEDRADAR_BLOCKING_THREADS", raising=False)
    monkeypatch.delenv("MEDRADAR_PAPER_ROUTE_CONCURRENCY", raising=False)
    assert configured_paper_lookup_limit() == 4
    assert configured_paper_lookup_limit(8) == 4
    assert configured_paper_lookup_limit(6) == 4
    assert configured_paper_lookup_limit(5) == 4
    assert configured_paper_lookup_limit(4) == 3
    assert configured_paper_lookup_limit(3) == 2
    assert configured_paper_lookup_limit(2) == 1
    assert configured_paper_lookup_limit(1) == 1

    monkeypatch.setenv("MEDRADAR_BLOCKING_THREADS", "6")
    assert configured_paper_lookup_limit() == 4
    monkeypatch.setenv("MEDRADAR_PAPER_ROUTE_CONCURRENCY", "99")
    assert configured_paper_lookup_limit() == 5
    monkeypatch.setenv("MEDRADAR_PAPER_ROUTE_CONCURRENCY", "2")
    assert configured_paper_lookup_limit() == 2
    monkeypatch.setenv("MEDRADAR_PAPER_ROUTE_CONCURRENCY", "bogus")
    assert configured_paper_lookup_limit() == 4
    monkeypatch.setenv("MEDRADAR_PAPER_ROUTE_CONCURRENCY", "0")
    assert configured_paper_lookup_limit() == 4


def test_excess_paper_requests_refused_before_dispatch_while_other_pages_pass():
    entered: list[str] = []
    state = {"paper_active": 0, "paper_peak": 0}

    async def slow_page(scope, receive, send):
        path = str(scope["path"])
        entered.append(path)
        if path == "/paper":
            state["paper_active"] += 1
            state["paper_peak"] = max(state["paper_peak"], state["paper_active"])
        try:
            await asyncio.sleep(0.12)
            await send({"type": "http.response.start", "status": 200, "headers": []})
            await send({"type": "http.response.body", "body": path.encode()})
        finally:
            if path == "/paper":
                state["paper_active"] -= 1

    budget = PaperLookupBudget(slow_page, limit=2, retry_after=3)

    async def scenario():
        papers = [asyncio.create_task(_call(budget, "/paper")) for _ in range(5)]
        await asyncio.sleep(0.02)
        health = await _call(budget, "/healthz")
        ops = await _call(budget, "/ops")
        replies = await asyncio.gather(*papers)
        return health, ops, replies

    health, ops, replies = asyncio.run(scenario())
    assert health[0] == 200 and ops[0] == 200
    assert state["paper_peak"] == 2
    assert entered.count("/paper") == 2
    assert entered.count("/healthz") == 1 and entered.count("/ops") == 1
    assert [response[0] for response in replies].count(200) == 2
    refused = [response for response in replies if response[0] == 429]
    assert len(refused) == 3
    for _, headers, body in refused:
        assert headers[b"retry-after"] == b"3" and headers[b"cache-control"] == b"no-store"
        assert "其他页面与 /healthz".encode() in body
    assert budget.stats() == {"limit": 2, "active": 0, "served": 2, "refused": 3}


def test_paper_slot_is_released_when_handler_raises():
    state = {"fail": True}

    async def sometimes_fails(scope, receive, send):
        if state["fail"]:
            state["fail"] = False
            raise RuntimeError("simulated handler failure")
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"ok"})

    budget = PaperLookupBudget(sometimes_fails, limit=1)
    with pytest.raises(RuntimeError, match="simulated handler failure"):
        asyncio.run(_call(budget, "/paper"))
    assert budget.stats() == {"limit": 1, "active": 0, "served": 1, "refused": 0}
    status, _, body = asyncio.run(_call(budget, "/paper"))
    assert status == 200 and body == b"ok"
    assert budget.stats() == {"limit": 1, "active": 0, "served": 2, "refused": 0}


def test_trailing_slash_is_gated_and_non_http_scope_bypasses(monkeypatch):
    monkeypatch.delenv("MEDRADAR_PAPER_ROUTE_CONCURRENCY", raising=False)
    seen: list[str] = []

    async def inner(scope, receive, send):
        seen.append(str(scope.get("type")))
        if scope.get("type") == "http":
            await send({"type": "http.response.start", "status": 200, "headers": []})
            await send({"type": "http.response.body", "body": b"ok"})

    budget = PaperLookupBudget(inner, limit=1)
    assert asyncio.run(_call(budget, "/paper/"))[0] == 200
    asyncio.run(budget({"type": "lifespan", "messages": []}, None, None))
    assert seen == ["http", "lifespan"]
    assert budget.stats()["served"] == 1


def test_sync_fastapi_paper_handlers_cannot_occupy_all_tokens_before_ops():
    """Real sync endpoints: two admitted /paper threads block; /ops still dispatches."""
    import threading
    import anyio.to_thread
    from fastapi import FastAPI
    from fastapi.responses import PlainTextResponse

    release = threading.Event()
    state = {"entered": 0, "active": 0, "peak": 0}
    app = FastAPI()
    app.add_middleware(PaperLookupBudget, limit=2, retry_after=2)

    @app.get("/paper")
    def blocking_paper():
        state["entered"] += 1
        state["active"] += 1
        state["peak"] = max(state["peak"], state["active"])
        try:
            release.wait(timeout=3)
            return PlainTextResponse("paper")
        finally:
            state["active"] -= 1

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
            "query_string": b"", "headers": [], "client": ("127.0.0.1", 1),
            "server": ("testserver", 80), "root_path": "",
        }
        await app(scope, receive, send)
        start = next(message for message in messages if message["type"] == "http.response.start")
        body = b"".join(message.get("body", b"") for message in messages if message["type"] == "http.response.body")
        return int(start["status"]), body

    async def scenario():
        anyio.to_thread.current_default_thread_limiter().total_tokens = 6
        papers = [asyncio.create_task(raw_get("/paper")) for _ in range(6)]
        await asyncio.sleep(0.05)
        try:
            ops = await asyncio.wait_for(raw_get("/ops"), timeout=1.0)
        finally:
            release.set()
        replies = await asyncio.gather(*papers)
        return ops, replies

    ops, replies = asyncio.run(scenario())
    assert ops == (200, b"ops")
    assert state == {"entered": 2, "active": 0, "peak": 2}
    assert [response[0] for response in replies].count(200) == 2
    assert [response[0] for response in replies].count(429) == 4


def test_create_app_installs_budget_with_environment_limit(monkeypatch, tmp_path: Path):
    from medradar.product.api import create_app

    monkeypatch.setenv("MEDRADAR_PAPER_ROUTE_CONCURRENCY", "3")
    app = create_app(radar_dir=tmp_path)
    entry = next(m for m in app.user_middleware if m.cls.__name__ == "PaperLookupBudget")
    assert entry.kwargs["limit"] == 3
