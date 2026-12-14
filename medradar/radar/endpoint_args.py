"""Resolve FastAPI parameter declarations without importing FastAPI.

Why this module exists on its own: `lineage_display.py` imports `fastapi`, and the offline CI suite
deliberately runs without fastapi — so a helper that lives there cannot be tested in the suite that would
catch this bug. The helper only needs the *shape* of a declaration (`.default` + `.alias`), never the class.

The bug it fixes (production, 2026-12-14, reference 0ef5de79c783): `_endpoint` branched on
`path == "/device"`; the `else` branch called `original(q=q)` only, so `original`'s own `query` parameter kept
its default — a `Query(None)` declaration object — and `pages.py` then formatted it into a cache key:

    TypeError: 'Query' object is not iterable

`/device` and `/lineage` answered 500 while every other page answered 200.
"""
from __future__ import annotations

import inspect
from typing import Any, Callable


def _plain(value: Any) -> Any:
    """A FastAPI declaration object carries the real default on `.default`."""
    return value.default if (hasattr(value, "default") and hasattr(value, "alias")) else value


def call_endpoint(original: Callable[..., Any], **kwargs: Any) -> Any:
    """Call `original` with only the arguments it declares, and never with a declaration object.

    * a value the caller passed is forwarded, resolved through `_plain`;
    * a parameter the caller did not pass is filled with its declared default, resolved the same way;
    * a parameter with no default is left alone, so the callee raises its own error instead of this
      helper inventing a value;
    * unknown keyword arguments are dropped rather than forced onto the callee.
    """
    try:
        accepted = inspect.signature(original).parameters
    except (TypeError, ValueError):
        return original(**kwargs)

    forwarded: dict[str, Any] = {}
    for name, parameter in accepted.items():
        if name in kwargs:
            forwarded[name] = _plain(kwargs[name])
            continue
        if parameter.default is not inspect.Parameter.empty:
            forwarded[name] = _plain(parameter.default)
    return original(**forwarded)
