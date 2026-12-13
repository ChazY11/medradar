"""The search limiter is process-wide, so a test must not inherit another test's empty bucket.

Measured 2026-12-12 while rebasing #837 onto #841:

    $ pytest tests/test_lineage_display.py                     → 4 passed
    $ pytest tests/test_pma_route_guard.py tests/test_lineage_display.py
      → 2 failed: <Response [429 Too Many Requests]>  请 16 秒后再试

`SEARCH_BUDGET` keys token buckets by client and lives for the process. The pma tests spend the
budget on `/device?query=…`; the lineage tests then read 429 instead of a page. `tests/conftest.py`
already clears `taxonomy` and the counts cache between tests for exactly this reason — the limiter
was the one process-wide cache nobody had added.
"""

from __future__ import annotations

import sys
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from medradar.radar.expensive import Budget  # noqa: E402


def test_reset_gives_every_client_a_full_bucket_again():
    budget = Budget(capacity=2, refill=0.0)
    assert budget.take("tester")[0] is True
    assert budget.take("tester")[0] is True
    allowed, retry_after = budget.take("tester")
    assert allowed is False and retry_after >= 1.0        # 花光了

    budget.reset()

    assert budget.take("tester")[0] is True                # 又是一个满桶
    assert budget.stats()["blocked"] == 0.0
    assert budget.stats()["allowed"] == 1.0


def test_reset_does_not_change_the_configured_shape():
    """重置的是状态，不是参数：容量与补充速率属于配置，测试不该顺手改掉它们。"""
    budget = Budget(capacity=7, refill=0.5)
    budget.reset()
    assert budget.capacity == 7
    assert budget.refill == 0.5


def test_the_conftest_clears_the_shared_limiter():
    text = (ROOT / "tests" / "conftest.py").read_text(encoding="utf-8")
    assert "SEARCH_BUDGET.reset()" in text
