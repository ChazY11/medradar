"""Per-phase timings for one request, carried on a context variable.

Round 21 of the programme. Round 20 found that `/compare` on an uncached pair reports `x-response-time-ms: 3000.4` inside the service while the
same work in a script costs 0.03-0.31 s per company - a ~10x gap I could not explain, and my first hypothesis (serial fetching) measured neutral.
Guessing again would waste another round, so the instrument moves inside the request: every phase the compare route runs records its own
duration, and the response carries them.

`x-render-phases: store=0.1|names=0.0|company:Zimmer=1204.3|company:Stryker=980.1|recency=0.0|page=0.4`

Cost when nobody looks: a handful of `perf_counter()` calls and one list append per phase. It is always on, because an instrument that has to be
switched on before the slow request happens is off when it matters.
"""

from __future__ import annotations

import time
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Iterator

#: The current request's phases, in the order they finished. A fresh list per request; `ContextVar` keeps it from leaking between threads.
_PHASES: ContextVar[list[tuple[str, float]] | None] = ContextVar("medradar_phases", default=None)

#: Above this, a phase is worth naming even when the header is truncated.
NOTABLE_MS = 50.0


def start() -> None:
    """Begin collecting for this request."""
    _PHASES.set([])


@contextmanager
def phase(name: str) -> Iterator[None]:
    """Time a block and record it under `name`."""
    bucket = _PHASES.get()
    began = time.perf_counter()
    try:
        yield
    finally:
        if bucket is not None:
            bucket.append((name, (time.perf_counter() - began) * 1000.0))


def timed(name: str, fn, *args, **kwargs):
    """Call `fn` inside a phase. Keeps the call site a single expression when re-indenting a multi-line call would be riskier than this."""
    with phase(name):
        return fn(*args, **kwargs)


def record(name: str, milliseconds: float) -> None:
    bucket = _PHASES.get()
    if bucket is not None:
        bucket.append((name, milliseconds))


def snapshot() -> list[tuple[str, float]]:
    return list(_PHASES.get() or [])


def header(limit: int = 2000) -> str:
    """`name=ms|name=ms`, truncated to the phases that matter most.

    A 5 ms phase and a 1200 ms phase do not deserve the same number of characters; the largest few are kept, and the rest are summed into
    `other` so the total still adds up.
    """
    items = snapshot()
    if not items:
        return ""
    total = sum(value for _name, value in items)
    big = [(name, value) for name, value in items if value >= max(1.0, total * 0.02)][:6]
    shown = {name for name, _value in big}
    rest = sum(value for name, value in items if name not in shown)
    parts = [f"{name}={value:.0f}" for name, value in big]
    if rest >= 1.0:
        parts.append(f"other={rest:.0f}")
    return "|".join(parts)[:limit]
