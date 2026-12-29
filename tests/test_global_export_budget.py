"""A rotating-IP crawler must not occupy an export slot in both uvicorn workers."""

from __future__ import annotations

import asyncio

import pytest

import medradar.radar.export_budget as export_budget


pytestmark = pytest.mark.skipif(export_budget.fcntl is None, reason="POSIX flock cross-process gate")


def test_global_export_lock_is_shared_by_independent_budget_instances(tmp_path):
    entered: list[str] = []
    lock = tmp_path / "export-budget.lock"

    async def slow_app(scope, receive, send):
        entered.append(str(scope.get("path")))
        await asyncio.sleep(0.25)
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"rows"})

    worker_a = export_budget.ExportBudget(slow_app, lock_path=lock)
    worker_b = export_budget.ExportBudget(slow_app, lock_path=lock)

    async def call(budget, path: str):
        messages: list[dict] = []

        async def receive():
            return {"type": "http.request", "body": b"", "more_body": False}

        async def send(message):
            messages.append(message)

        scope = {"type": "http", "method": "GET", "path": path, "headers": [], "client": ("203.0.113.7", 1)}
        await budget(scope, receive, send)
        status = next((m["status"] for m in messages if m["type"] == "http.response.start"), None)
        body = b"".join(m.get("body", b"") for m in messages if m["type"] == "http.response.body")
        return status, body

    async def scenario():
        first = asyncio.create_task(call(worker_a, "/download"))
        await asyncio.sleep(0.05)
        second_status, second_body = await call(worker_b, "/download")
        page_status, _ = await call(worker_b, "/healthz")
        first_status, _ = await first
        after_status, _ = await call(worker_b, "/download")
        return first_status, second_status, second_body, page_status, after_status

    first_status, second_status, second_body, page_status, after_status = asyncio.run(scenario())
    assert first_status == 200
    assert second_status == 429 and b"\xe4\xb8\x8a\xe4\xb8\x80\xe6\xac\xa1" in second_body
    assert page_status == 200
    assert entered.count("/download") == 2  # first request + the later request after release
    assert after_status == 200
