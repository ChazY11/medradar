r"""The masthead cache helped the second reader and not the first.

Round 449. Round 445 added a 600-second cache around the front page's headline numbers and measured the deploy-time
first request at **0.645 s**. That reading was wrong about its subject: the cache was already filled by an earlier
request in the same process.

Re-measured 2026-12-08 across two restarts:

    第 1 次: 200 | 6.811600 s
    第 2 次: 200 | 0.007057 s
    第 3 次: 200 | 0.004088 s

So the first reader after every restart still paid 6.8 s - `COUNT(DISTINCT paper_id) FROM paper_term` alone is 2.07 s,
and it cannot be indexed away because the cost is 1.79M index entries, not a missing index.

The fix is not a shorter TTL or a faster query; it is filling the cache **before** anyone arrives. A daemon thread
waits 8 s for the start-up work to settle, opens the store the way a request would, and calls `_counts` once. A failure
is silent by design - `_counts` caches only clean readings, so a warm-up that cannot read leaves the cache empty and
the first request behaves exactly as it does today.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import pages  # noqa: E402


def _pages_src() -> str:
    return (ROOT / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")


def _api_src() -> str:
    return (ROOT / "medradar" / "product" / "api.py").read_text(encoding="utf-8")


def test_the_two_hooks_exist_at_module_level():
    """They are closures over `service`, so nothing outside `create_app` could reach them - hence the warm-up had
    no way to fill the cache."""
    assert hasattr(pages, "_store_for_warmup")
    assert hasattr(pages, "_counts_for_warmup")


def test_the_hooks_are_published_from_inside_create_app():
    source = _pages_src()
    assert "global _store_for_warmup, _counts_for_warmup" in source
    assert "_store_for_warmup = _store" in source


def test_a_start_up_thread_fills_the_cache():
    source = _api_src()
    assert "masthead-warm" in source
    # Round 450b: two seconds, not eight - the warm-up runs five COUNTs (0.119 s each once warm), not a 1-2 GB
    # dataset load, and waiting eight seconds left the deploy's own probe paying 4.8 s.
    assert "time.sleep(2.0)" in source
    assert "_counts_for_warmup(store)" in source


def test_the_warm_up_cannot_stop_the_app_from_starting():
    """The measured failure mode of every start-up hook in this repository: an exception that aborts the boot."""
    source = _api_src()
    start = source.index("def _warm_masthead()")
    end = source.index("_threading_warm.Thread(", start)
    body = source[start:end]
    assert "except Exception:" in body
    assert "daemon=True" in source[start:end + 120]


def test_the_corrected_measurement_is_recorded():
    """The wrong number was published in round 445's docstring; the correction belongs next to the fix."""
    source = _api_src()
    assert "6.81 s" in source or "6.811600" in source
    assert "helped the second reader and not the first" in source
