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

import os
import threading
from typing import Any, Callable


class DbMemo:
    """One memo per function name, keyed on (path, mtime_ns, size)."""

    __slots__ = ("_store", "_lock", "_misses", "_hits", "_name")

    def __init__(self, name: str) -> None:
        self._store: dict[tuple[Any, ...], Any] = {}
        self._lock = threading.Lock()
        self._misses = 0
        self._hits = 0
        self._name = name

    def key(self, reference: Any, args: tuple[Any, ...] = (), kwargs: tuple[Any, ...] = ()) -> tuple[Any, ...] | None:
        try:
            path = str(reference.path)
            stat = os.stat(path)
        except Exception:  # noqa: BLE001 - an unreadable path means "do not cache", not "fail"
            return None
        return (path, stat.st_mtime_ns, stat.st_size, args, kwargs)

    def get(self, reference: Any, args: tuple[Any, ...] = (), kwargs: tuple[Any, ...] = ()) -> Any | None:
        key = self.key(reference, args, kwargs)
        if key is None:
            return None
        with self._lock:
            if key in self._store:
                self._hits += 1
                return self._store[key]
        return None

    def put(self, reference: Any, value: Any, args: tuple[Any, ...] = (), kwargs: tuple[Any, ...] = ()) -> Any:
        key = self.key(reference, args, kwargs)
        if key is not None:
            with self._lock:
                # A rebuilt database produces a new key; drop the old entries so the dict cannot accumulate one per rebuild.
                if len(self._store) >= 4:
                    self._store.clear()
                self._store[key] = value
                self._misses += 1
        return value

    def stats(self) -> dict[str, int]:
        with self._lock:
            return {"name_id": id(self._name), "entries": len(self._store),
                    "hits": self._hits, "misses": self._misses}


def aggregate(name: str, fn: Callable[[Any], Any]) -> Callable[[Any], Any]:
    """Wrap a whole-database aggregate so it is computed once per database version.

    The wrapper keeps the original signature (one argument: the reference) and returns the same value type. `fn` must be a pure function of the
    database contents - if it reads the clock or a file outside the reference, it does not belong here.
    """

    memo = DbMemo(name)

    def wrapper(reference: Any, *args: Any, **kwargs: Any) -> Any:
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
    wrapper.__name__ = getattr(fn, "__name__", name)
    wrapper.__doc__ = getattr(fn, "__doc__", "")
    return wrapper
