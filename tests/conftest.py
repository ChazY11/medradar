"""Process-wide state that outlives a test, cleared between tests.

Round 458. **One cache, eighteen files, no invalidation.**

`medradar.radar.taxonomy.load_taxonomy` is `@lru_cache(maxsize=4)` - a process-wide cache keyed by configuration
directory - and its `clear_cache()` was defined and called by **nobody** in the repository, measured 2026-12-08 with a
grep over `tests/`, `medradar/`, `tools/`. Roughly **70 call sites across 18 test files** read it.

So whichever test asks first decides what every later test in the same process sees. That is the shape of the
intermittent failure recorded in K-57: `test_a_second_run_with_no_changes_reports_no_change_and_writes_nothing_new`
failed **once in two full runs** and passed **8 of 8** on its own, with a function-scoped `tmp_path` fixture and no
clock-dependent data.

The fix is here rather than in that one test, because the cache is shared by all eighteen. An autouse fixture that
clears it after every test makes each file independent of its neighbours; the cost is re-reading four small config
files per test.

The two other process-wide caches this repository keeps are listed below and cleared on the same principle. If a third
appears, its reset belongs here too - a cache with no invalidation path is a test that depends on test order.
"""

from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def _clear_process_wide_caches():
    """Clear caches that survive a test, so no test can be decided by which one ran first."""
    from medradar.radar import taxonomy
    from medradar.radar.expensive import SEARCH_BUDGET

    taxonomy.clear_cache()
    # 第 323 轮：限流器与 taxonomy 一样是进程级状态。不清它，一个测试文件花光的令牌
    # 会让下一个文件断言在 429 上——单独跑绿、一起跑红。
    SEARCH_BUDGET.reset()
    try:
        yield
    finally:
        taxonomy.clear_cache()
        SEARCH_BUDGET.reset()
        # Round 445/449 put a ten-minute cache on the front page's masthead numbers. A test that asserts a count must
        # not read a value another test's fixture produced, so it is dropped after every test as well.
        try:
            from medradar.radar import pages as _pages

            _pages._COUNTS_CACHE = None
        except Exception:  # noqa: BLE001 - the module not importing is one cache fewer, not a failure
            pass
