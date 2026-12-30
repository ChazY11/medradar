"""Async per-worker admission budget for full-registry ``/device`` scans.

The public reader page and its ``/api/radar/device`` JSON projection are
synchronous handlers.  Each substring lookup walks millions of UDI rows and
can hold a blocking worker token for seconds.  On 2026-12-30 distributed
clients rotated source addresses, stayed under the per-address gate, and kept
both workers' blocking pools busy while memory reclaim was high.

This gate bounds admitted device scans per worker on the event loop before
sync dispatch.  Excess scans get an immediate 429; health, landing, exports
and unrelated pages bypass the gate.  The per-client SEARCH_BUDGET still
runs as before, and this gate is deliberately not a global accuracy claim.
"""
from __future__ import annotations

import os
from typing import Any, Callable
from urllib.parse import parse_qs

from ..radar.expensive import is_device_scan_request

ENV_BLOCKING_THREADS = "MEDRADAR_BLOCKING_THREADS"
ENV_DEVICE_ROUTE_CONCURRENCY = "MEDRADAR_DEVICE_ROUTE_CONCURRENCY"
DEFAULT_BLOCKING_THREADS = 8
DEFAULT_DEVICE_ROUTE_CONCURRENCY = 2


def _positive_env_int(name: str, default: int) -> int:
    raw = os.environ.get(name, str(default))
    try:
        value = int(raw)
    except (TypeError, ValueError):
        return default
    return value if value > 0 else default


def configured_device_scan_limit(blocking_threads: int | None = None) -> int:
    """Return the per-worker concurrent device-scan limit.

    Two scans of an eight-token default pool leaves six tokens for other
    synchronous routes.  A configured override is clamped to leave at least
    one blocking token outside this gate whenever the pool has more than one.
    """
    pool = _positive_env_int(ENV_BLOCKING_THREADS, DEFAULT_BLOCKING_THREADS) if blocking_threads is None else int(blocking_threads)
    if pool < 1:
        pool = DEFAULT_BLOCKING_THREADS
    reserve_pool = max(1, pool - 1) if pool > 1 else 1
    default = max(1, min(DEFAULT_DEVICE_ROUTE_CONCURRENCY, reserve_pool))
    requested = _positive_env_int(ENV_DEVICE_ROUTE_CONCURRENCY, default)
    return max(1, min(requested, reserve_pool))


def is_device_scan_scope(scope: dict[str, Any]) -> bool:
    """Whether an HTTP scope names a device scan rather than another page."""
    if scope.get("type") != "http":
        return False
    path = str(scope.get("path") or "")
    raw = scope.get("query_string") or b""
    if isinstance(raw, str):
        raw = raw.encode("latin-1", "ignore")
    try:
        params = parse_qs(bytes(raw).decode("latin-1"), keep_blank_values=True)
    except (UnicodeError, ValueError, TypeError):
        # A malformed scan query on a device path must not become an open door.
        return path.startswith(("/device", "/api/radar/device"))
    return is_device_scan_request(path, params)


class DeviceScanBudget:
    """ASGI middleware limiting concurrently admitted device scans per worker."""

    def __init__(self, app: Callable, *, limit: int | None = None, retry_after: int = 1) -> None:
        self.app = app
        self._limit = configured_device_scan_limit() if limit is None else max(1, int(limit))
        self._retry_after = max(1, int(retry_after))
        self._active = 0
        self._served = 0
        self._refused = 0

    async def __call__(self, scope: dict[str, Any], receive: Callable, send: Callable) -> None:
        if not is_device_scan_scope(scope):
            await self.app(scope, receive, send)
            return
        # No await occurs between the check and increment: one worker event loop
        # makes this a race-free admission decision before sync dispatch.
        if self._active >= self._limit:
            self._refused += 1
            await self._refuse(send)
            return
        self._active += 1
        try:
            await self.app(scope, receive, send)
        finally:
            self._active -= 1
            self._served += 1

    async def _refuse(self, send: Callable) -> None:
        body = (
            f"设备全库扫描并发已满（每个worker最多 {self._limit} 个）。"
            f"请 {self._retry_after} 秒后重试；其他页面与 /healthz 不经过此闸门。\n"
        ).encode("utf-8")
        await send({
            "type": "http.response.start",
            "status": 429,
            "headers": [
                (b"content-type", b"text/plain; charset=utf-8"),
                (b"retry-after", str(self._retry_after).encode("ascii")),
                (b"cache-control", b"no-store"),
            ],
        })
        await send({"type": "http.response.body", "body": body})

    def stats(self) -> dict[str, int]:
        return {
            "limit": self._limit,
            "active": self._active,
            "served": self._served,
            "refused": self._refused,
        }
