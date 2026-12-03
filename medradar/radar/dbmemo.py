"""A memo keyed on the database file's identity, for whole-database aggregates.

Round 3 of the programme. Profile of `_company_data("Medtronic")` on the live store: 4.24 s cold, 1.00 s warm, and the cumulative timings were
`term_field_spread` 2.92 s, `failure_index.coverage` 1.46 s, `product_code_census` 1.34 s — three aggregates that do not depend on the company
being rendered, recomputed inside every company that is rendered. `/compare` renders two or three companies, so it paid them in sequence and
took 6.6 s.

The key is the database file itself: path, mtime and size. A rebuilt reference is a different key, so nothing has to be invalidated by hand and
nothing goes stale silently — the worst case is one extra recomputation per rebuild.

Deliberately not an unbounded dict: each entry is one dict of numbers, and the set of callers is small and known. If that stops being true the
counter below makes it visible instead of growing quietly.
"""

from __future__ import annotations

import json
import os
import threading
import time
from typing import Any, Callable


class DbMemo:
    """One memo per function name, keyed on (path, mtime_ns, size)."""

    __slots__ = ("_store", "_lock", "_misses", "_hits", "_name", "ttl_seconds")

    def __init__(self, name: str) -> None:
        self._store: dict[tuple[Any, ...], Any] = {}
        self._lock = threading.Lock()
        self._misses = 0
        self._hits = 0
        self._name = name
        self.ttl_seconds = DbMemo.TTL_SECONDS

    #: Round 4: the file mtime turned out to be the wrong invalidation signal. Anything that writes *any* table - the nightly job, a
    #: `store_stats` refresh, an operator probe - bumps it, so every aggregate was recomputed and a warmed `/compare` fell from 0.16 s back to
    #: 7.8 s for no data change. The key is now the path plus the arguments, and the entry expires on a clock instead. Ten minutes is chosen
    #: against the nightly write at 04:34: the numbers these aggregates hold (code census, failure coverage, term spread) change at most once a
    #: night, and the pages that print them carry their own build timestamps.
    TTL_SECONDS = 600.0

    def key(self, reference: Any, args: tuple[Any, ...] = (), kwargs: tuple[Any, ...] = ()) -> tuple[Any, ...] | None:
        try:
            path = str(reference.path)
        except Exception:  # noqa: BLE001 - an unreadable path means "do not cache", not "fail"
            return None
        return (path, args, kwargs)

    def get(self, reference: Any, args: tuple[Any, ...] = (), kwargs: tuple[Any, ...] = ()) -> Any | None:
        key = self.key(reference, args, kwargs)
        if key is None:
            return None
        with self._lock:
            entry = self._store.get(key)
            if entry is not None and (time.monotonic() - entry[1]) < self.ttl_seconds:
                self._hits += 1
                return entry[0]
        return None

    def put(self, reference: Any, value: Any, args: tuple[Any, ...] = (), kwargs: tuple[Any, ...] = ()) -> Any:
        key = self.key(reference, args, kwargs)
        if key is not None:
            with self._lock:
                # A rebuilt database produces a new key; drop the old entries so the dict cannot accumulate one per rebuild.
                if len(self._store) >= 64:
                    self._store.clear()
                self._store[key] = (value, time.monotonic())
                self._misses += 1
        return value

    def stats(self) -> dict[str, int]:
        with self._lock:
            return {"name_id": id(self._name), "entries": len(self._store),
                    "hits": self._hits, "misses": self._misses}


def _materialised(reference: Any, name: str) -> Any | None:
    """The offline-built payload for `name`, when the table and row exist (round 5)."""
    try:
        row = reference.conn.execute(
            "SELECT payload FROM agg_cache WHERE name = ?", (name,)).fetchone()
    except Exception:  # noqa: BLE001 - a deployment without the table still works, just slower
        return None
    if not row:
        return None
    try:
        return json.loads(row[0])
    except ValueError:
        return None


def aggregate(name: str, fn: Callable[[Any], Any], *, materialised: bool = False) -> Callable[[Any], Any]:
    """Wrap a whole-database aggregate so it is computed once per database version.

    The wrapper keeps the original signature (one argument: the reference) and returns the same value type. `fn` must be a pure function of the
    database contents - if it reads the clock or a file outside the reference, it does not belong here.
    """

    memo = DbMemo(name)

    def wrapper(reference: Any, *args: Any, **kwargs: Any) -> Any:
        # Round 5: read the offline payload first. Only no-argument aggregates are materialised, because their payload is a single row;
        # `field_topics(store, specialty)` is derived from `term_field_spread` and stays on the in-memory path.
        if materialised and not args and not kwargs:
            stored = _materialised(reference, name)
            if stored is not None:
                return stored
        # Positional and keyword arguments are part of the key: `field_topics(store, "Orthopedic", limit=12)` must not collide with another
        # specialty. Values must be hashable; the callers here pass strings and ints.
        try:
            kw = tuple(sorted(kwargs.items()))
        except TypeError:  # noqa: BLE001 - uncacheable arguments simply go uncached
            return fn(reference, *args, **kwargs)
        cached = memo.get(reference, args, kw)
        if cached is not None:
            return cached
        return memo.put(reference, fn(reference, *args, **kwargs), args, kw)

    wrapper.memo = memo  # type: ignore[attr-defined]
    # Round 5: the builder must always compute, never read back what it is about to replace. `__wrapped__` gives it the raw function.
    wrapper.__wrapped__ = fn  # type: ignore[attr-defined]
    wrapper.__name__ = getattr(fn, "__name__", name)
    wrapper.__doc__ = getattr(fn, "__doc__", "")
    return wrapper
