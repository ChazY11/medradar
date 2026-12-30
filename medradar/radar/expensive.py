"""A per-client budget for the queries that scan.

Round 23 of the programme, from a measurement rather than a theory. On 2026-12-04 the site was serving two scrapers **42% of all requests**; the
service process sat at **59-60% CPU on an idle site**, and every latency probe came back `busy`. The cause was not the code's shape: a query like
`/device?query=DCTclock` runs `version_or_model LIKE '%DCTclock%'`, which SQLite answers with **SCAN udi_device USING COVERING INDEX
idx_udi_model_nocase** - a full pass over 5,258,159 entries, **1.3-1.8 s of CPU per request**. The page cache cannot help because a scraper
walks a list of model names, so almost every request is a new key.

Two things follow, and this module is the second:

* the honest per-request cost of a substring search is ~1.5 s; a reader who types one query never notices;
* a client that sends hundreds of them is not reading, and the cost lands on everyone else.

So: a token bucket per client, applied only to the endpoints that scan. A reader with a burst of ten and a refill of one every six seconds will
never see it. A scraper gets a truthful `429` with `Retry-After`, which is a better answer than a page that takes four seconds for everyone.

Deliberately **not** a global rate limit: the site's own health checks, the warm-up, and a person clicking through ten pages in a row must be
untouched.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Mapping
from dataclasses import dataclass, field

#: How many expensive queries one client may make back to back.
CAPACITY = 12.0
#: How fast the bucket refills, in queries per second.
#:
#: Measured cost of one such query: **1.3-1.8 s of CPU** (`SCAN udi_device USING COVERING INDEX idx_udi_model_nocase` over 5,258,159 rows).
#: Burst 12 covers a person refining a search; one every 20 s caps a client that keeps going at **3 scans/min ~= 5 s CPU/min**, roughly a
#: quarter of one core. Tighter than this starts refusing a reader who is genuinely working, and the real fix is not a throttle - it is an
#: index that does not scan (see BACKLOG「型号子串检索用 trigram 索引」).
REFILL_PER_SECOND = 1.0 / 20.0
#: Forget a client after this long without an expensive query, so the table cannot grow without bound.
FORGET_AFTER = 600.0


@dataclass
class _Bucket:
    tokens: float
    updated: float


@dataclass
class Budget:
    """Per-client token buckets, keyed by whatever the caller considers a client."""

    capacity: float = CAPACITY
    refill: float = REFILL_PER_SECOND
    _buckets: dict[str, _Bucket] = field(default_factory=dict)
    _lock: threading.Lock = field(default_factory=threading.Lock)
    _blocked: int = 0
    _allowed: int = 0

    def take(self, client: str) -> tuple[bool, float]:
        """Consume one token. Returns `(allowed, retry_after_seconds)`."""
        now = time.monotonic()
        with self._lock:
            bucket = self._buckets.get(client)
            if bucket is None:
                bucket = _Bucket(tokens=self.capacity, updated=now)
                self._buckets[client] = bucket
            else:
                bucket.tokens = min(self.capacity, bucket.tokens + (now - bucket.updated) * self.refill)
                bucket.updated = now
            if len(self._buckets) > 4096:
                self._forget(now)
            if bucket.tokens >= 1.0:
                bucket.tokens -= 1.0
                self._allowed += 1
                return True, 0.0
            self._blocked += 1
            # A bucket with no refill has no computable wait; say "come back later" rather than divide by zero. A real deployment always
            # refills, and a test that switches refill off must still get a truthful answer instead of an exception.
            wait = (1.0 - bucket.tokens) / self.refill if self.refill > 0 else 60.0
            return False, max(1.0, wait)

    def reset(self) -> None:
        """Drop every bucket and the counters. For tests: the limiter is process-wide.

        第 323 轮实测（#837 与 #841 合并后）：`test_pma_route_guard.py` 花光 `/device` 的令牌后，
        下一个测试文件拿到的就是空桶，于是断言看到的是 429 而不是页面——
        **同一个测试单独跑通过、两个文件一起跑失败**。限流器是进程级状态，测试之间必须清。
        """
        with self._lock:
            self._buckets.clear()
            self._blocked = 0
            self._allowed = 0

    def _forget(self, now: float) -> None:
        stale = [key for key, bucket in self._buckets.items() if now - bucket.updated > FORGET_AFTER]
        for key in stale:
            self._buckets.pop(key, None)

    def stats(self) -> dict[str, float]:
        with self._lock:
            return {"allowed": float(self._allowed), "blocked": float(self._blocked),
                    "clients": float(len(self._buckets))}


#: The process-wide budget. One instance, because the cost it protects is the process's CPU.
SEARCH_BUDGET = Budget()


def is_device_scan_request(path: str, params: Mapping[str, object]) -> bool:
    """Whether this request names the full-registry device scan.

    Both spellings of the device page's query are the same scan: the
    documented ``query`` and the ``q`` alias used by its canonical links.
    The JSON router exposes the same synchronous work under
    ``/api/radar/device`` (and its plain ``/view`` projection), so those
    paths count too. Other routes and an empty /device landing stay free.
    """
    return path.startswith(("/device", "/api/radar/device")) and ("q" in params or "query" in params)


def is_scanning_request(path: str, params: Mapping[str, object]) -> bool:
    """Return whether a public request must spend a SEARCH_BUDGET token.

    Device scans use either spelling above; the export route keeps its own
    ``q`` budget.  This is the per-client token decision, not the per-worker
    concurrency gate: /download belongs to ExportBudget and is not a device scan.
    """
    if is_device_scan_request(path, params):
        return True
    return path == "/download" and "q" in params


#: Header an in-process checker may send to opt out of the budget.
#:
#: Round 39, from a selfcheck failure rather than from a theory: `export parity [paper] 导出返回 429`. The checker talks to loopback, so round 23's
#: bucket saw it as one client and refused it after twelve exports - **the operator's own verification was being rate limited by the site**. Sending
#: a distinct forwarded address per request would hide the problem rather than fix it: a checker should say who it is.
SELFCHECK_HEADER = "x-medradar-selfcheck"


def client_key(host: str | None, forwarded: str | None, *, selfcheck: str | None = None) -> str | None:
    """Who is asking, or None for a caller that must not be budgeted.

    Behind Caddy every request arrives from 127.0.0.1, so the forwarded header is the only thing that distinguishes clients; without it the
    whole internet shares one bucket, which would be worse than no limit at all.

    A request carrying the self-check header is exempt. It comes from this host, from a tool in this repository, and its whole purpose is to prove
    the site still answers - throttling it means an outage is masked as a "429" in the very report meant to catch the outage.
    """
    if str(selfcheck or "").strip():
        return None
    first = str(forwarded or "").split(",")[0].strip()
    return first or str(host or "unknown")
