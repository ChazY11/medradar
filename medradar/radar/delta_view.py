"""How a step's numbers are read: moved, flat, or not measured.

Why this is a module and not two `if` blocks
--------------------------------------------
Round 46 added counts to the nightly ledger and two pages started rendering them: `/ops` (「每一步产出了什么」) and
`/sources` (「每条数据源最近一次的产出」). Each decided for itself what a zero change and a missing count meant. That is
the shape that bit this project twice already - the duplicated bucket list (round 35) and the three cooldown defaults
(round 55) - so the decision lives here and both pages only choose wording.

The three answers are deliberately distinct:

* `moved`      - the number changed; carry the signed delta.
* `flat`       - the number did not change. It may mean the source had nothing new, or that the source stopped. This module
                 does not decide which; it refuses to.
* `unmeasured` - there is no number at all. Not measured is not zero, and it must never render as `flat`.
"""

from __future__ import annotations

from typing import Any, Iterable, Mapping

MOVED = "moved"
FLAT = "flat"
UNMEASURED = "unmeasured"
#: A number exists but the previous run did not report it, so the direction is unknown. Called out rather than dressed as
#: `moved`: "7, but there is no baseline" is a different statement from "7, up from 5".
UNCOMPARABLE = "uncomparable"


def classify(counts: Mapping[str, Any] | None,
             change: Mapping[str, Any] | None = None) -> list[dict[str, Any]]:
    """One record per key, in the order the counts arrive.

    `change` missing a key means the previous run did not report it, so the direction is unknown - `delta` stays None
    rather than being invented as 0.
    """
    out: list[dict[str, Any]] = []
    for key, value in (counts or {}).items():
        delta = (change or {}).get(key)
        if delta is None:
            kind = UNMEASURED if value is None else UNCOMPARABLE
            out.append({"key": str(key), "value": value, "delta": None, "kind": kind,
                        "comparable": False})
            continue
        try:
            delta_int = int(delta)
        except (TypeError, ValueError):
            delta_int = None
        if delta_int is None:
            out.append({"key": str(key), "value": value, "delta": None, "kind": UNCOMPARABLE,
                        "comparable": False})
        elif delta_int == 0:
            out.append({"key": str(key), "value": value, "delta": 0, "kind": FLAT, "comparable": True})
        else:
            out.append({"key": str(key), "value": value, "delta": delta_int, "kind": MOVED,
                        "comparable": True})
    return out


def flat_keys(rows: Iterable[Mapping[str, Any]]) -> set[str]:
    return {str(row["key"]) for row in rows if row.get("kind") == FLAT}


def has_any_count(rows: Iterable[Mapping[str, Any]]) -> bool:
    return any(row.get("value") is not None for row in rows)


__all__ = ["FLAT", "MOVED", "UNCOMPARABLE", "UNMEASURED", "classify", "flat_keys", "has_any_count"]
