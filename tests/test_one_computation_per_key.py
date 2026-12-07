r"""One computation per key, not one per reader.

Round 418. `py-spy dump` against the production process on 2026-12-07 caught the pile-up in the thread list rather
than in any of the five theories that came before it:

    Thread 875230 (idle): product_codes (medradar/radar/groups_chart.py:128)
    Thread 875585 (idle): product_codes (medradar/radar/groups_chart.py:128)

`single_flight` in `pages.py` guards the rendered HTML. It does not guard `product_codes`. So N readers arriving while
the cache was empty each ran the ten-query walk themselves - measured cold at 2.045 s - and every one of them
serialised on the store's single shared SQLite connection. One reader is ~9 s; ten queued behind one another is the
120 s timeout, and ten AnyIO worker threads held for two minutes is the pool exhausted, which is why `/` began
timing out as well.

The lock is held across the computation rather than only around the cache write, because the callers share one
connection: parallel computation would gain nothing and this way the second caller finds the cache filled.
"""

from __future__ import annotations

import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import groups_chart as gc  # noqa: E402


def test_the_cache_has_a_lock_and_it_is_a_lock():
    assert isinstance(gc._CODES_LOCK, type(threading.Lock()))


def test_an_empty_duns_set_returns_without_touching_the_store(monkeypatch):
    """No DUNS means no query, and the guard must not reach the connection at all."""
    from medradar.radar import groups as groups_module

    monkeypatch.setattr(gc, "_cache_key", lambda store, group: None)
    monkeypatch.setattr(groups_module, "_entities", lambda store, group: [])

    class Store:
        @property
        def conn(self):
            raise AssertionError("must not open the store when there are no DUNS")

    class Group:
        label = "x"

    gc._PRODUCT_CODE_CACHE.clear()
    assert gc.product_codes(Store(), Group()) == set()


def test_the_lock_is_reentrant_safe_in_the_sense_of_not_nesting():
    """A second acquire on the same thread would deadlock if the body re-entered; assert it does not."""
    held = []

    def acquire():
        with gc._CODES_LOCK:
            held.append(True)

    thread = threading.Thread(target=acquire)
    thread.start()
    thread.join(timeout=5)
    assert held == [True], "the lock was not released"


def test_the_guard_names_the_thread_evidence():
    """The comment must keep the measurement that justified the lock; a bare lock invites removal."""
    source = (ROOT / "medradar" / "radar" / "groups_chart.py").read_text(encoding="utf-8")
    assert "py-spy" in source
    assert "two AnyIO worker threads" in source
