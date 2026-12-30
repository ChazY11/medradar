"""Async admission budget for the blocking ``/paper`` route.

The paper page performs local reads and may wait on scarce outbound enrichment.
Its route handler is synchronous, so each admitted request occupies one of the
per-worker AnyIO blocking-thread tokens.  Under a burst of unknown-paper
requests, waiting handlers can occupy every token even though the outbound
semaphore only lets a couple of network calls run; synchronous pages such as
``/ops`` then queue before they can render.

This middleware bounds how many ``/paper`` requests are admitted per worker.
Excess requests are refused *on the event loop*, before FastAPI dispatches the
sync handler into the shared blocking pool.  Other paths, including
``/healthz`` and ``/ops``, pass straight through and keep the remaining pool
capacity.

The default is four of the default eight blocking tokens.  The limit is always
clamped to leave at least one token outside ``/paper`` when the pool has more
than one token.  This is a per-worker admission limit, not a global cache or
an accuracy claim.
"""
from __future__ import annotations

import os
from typing import Any, Callable

ENV_BLOCKING_THREADS = "MEDRADAR_BLOCKING_THREADS"
ENV_PAPER_ROUTE_CONCURRENCY = "MEDRADAR_PAPER_ROUTE_CONCURRENCY"
DEFAULT_BLOCKING_THREADS = 8
DEFAULT_PAPER_ROUTE_CONCURRENCY = 4
PAPER_LOOKUP_PATHS = frozenset({"/paper", "/paper/"})


def _positive_env_int(name: str, default: int) -> int:
    raw = os.environ.get(name, str(default))
    try:
        value = int(raw)
    except (TypeError, ValueError):
        return default
    return value if value > 0 else default


def configured_paper_lookup_limit(blocking_threads: int | None = None) -> int:
    """Return the per-worker ``/paper`` admission limit.

    The default reserves half of an eight-token pool for other routes.  A
    deployment may request another positive limit, but it is clamped to leave
    at least one blocking token outside ``/paper`` whenever the pool has more
    than one token.
    """
    pool = _positive_env_int(ENV_BLOCKING_THREADS, DEFAULT_BLOCKING_THREADS) if blocking_threads is None else int(blocking_threads)
    if pool < 1:
        pool = DEFAULT_BLOCKING_THREADS
    reserve_pool = max(1, pool - 1) if pool > 1 else 1
    default = max(1, min(DEFAULT_PAPER_ROUTE_CONCURRENCY, reserve_pool))
    requested = _positive_env_int(ENV_PAPER_ROUTE_CONCURRENCY, default)
    return max(1, min(requested, reserve_pool))


class PaperLookupBudget:
    """ASGI middleware limiting admitted ``/paper`` requests per worker."""

    def __init__(self, app: Callable, *, limit: int | None = None, retry_after: int = 1) -> None:
        self.app = app
        self._limit = configured_paper_lookup_limit() if limit is None else max(1, int(limit))
        self._retry_after = max(1, int(retry_after))
        self._active = 0
        self._served = 0
        self._refused = 0

    @staticmethod
    def _is_paper(path: str) -> bool:
        return path in PAPER_LOOKUP_PATHS

    async def __call__(self, scope: dict[str, Any], receive: Callable, send: Callable) -> None:
        if scope.get("type") != "http" or not self._is_paper(str(scope.get("path") or "")):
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
            f"论文详情查询并发已满（每个worker最多 {self._limit} 个）。"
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
