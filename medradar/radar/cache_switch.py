"""Per-request switch for the page cache.

Round 106. The page cache exists because a 5.2M-row count and a 40,731-file glob take seconds. But `basis_check` compares **a page** with **the
database**, and a cached page can be older than the data - measured after the nightly wrote new observations: `/radar` showed 页面 61,690 ·
库 61,797, which was the cache's age, not a page defect.

A request that declares itself the operator\'s checker sets this flag; `pages.cached()` then renders fresh for that request only. It lives in its own
module because `freshness.py` already exists and means something else (how old a precomputed table is).
"""
from __future__ import annotations

from contextvars import ContextVar

CACHE_BYPASS: ContextVar[bool] = ContextVar("medradar_cache_bypass", default=False)
