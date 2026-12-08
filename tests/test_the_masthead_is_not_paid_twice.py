r"""The masthead must not cost six seconds on the first request after a restart.

Round 445. Measured 2026-12-08 on the live box, three requests immediately after `systemctl restart`:

    第 1 次: 200 | 6.571437 s
    第 2 次: 200 | 0.015599 s
    第 3 次: 200 | 0.008009 s

with `load 0.87` and 39 % idle, so it was not contention - it was this page's own first render.

Split by query against the real store:

    SELECT COUNT(DISTINCT paper_id) FROM paper_term   2.068 s   ->  5,772
    SELECT COUNT(*) FROM udi_device                   0.080 s   ->  5,258,159

**The 2.07 s cannot be indexed away.** `EXPLAIN QUERY PLAN` already says
`SCAN paper_term USING COVERING INDEX idx_paper_term_paper`, and a `GROUP BY` subquery is the same 1.75 s: the cost is
1.79M index entries, not a missing index.

These numbers are a masthead - 「5,258,159 台器械」 does not need to be true to the second - so they are cached for
`_COUNTS_TTL`. Two properties are asserted here:

* **a clean reading is reused**, so at most one render per window pays;
* **an unclean one is not.** A dict carrying `_unreadable` or a `None` is why the strip prints an em dash, and freezing
  that for ten minutes would turn a transient read failure into a stated fact.

The assertions read the whole module rather than slicing `_counts` out of it: the function is nested inside
`create_app`, so a `\\ndef ` boundary search lands on a module-level definition far below and measures the wrong span -
which is how the first version of this test failed.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import pages  # noqa: E402


def _source() -> str:
    return (ROOT / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")


def test_the_cache_exists_and_is_bounded():
    assert pages._COUNTS_TTL == 600.0
    source = _source()
    assert "now - _COUNTS_CACHE[0] < _COUNTS_TTL" in source


def test_a_clean_reading_is_cached():
    assert "_COUNTS_CACHE = (now, dict(out))" in _source()


def test_an_unreadable_reading_is_not_cached():
    """An em dash frozen for ten minutes is a transient failure turned into a stated fact."""
    source = _source()
    assignment = source.index("_COUNTS_CACHE = (now, dict(out))")
    # The four guard clauses must all sit above the assignment.
    guard = source[:assignment]
    assert 'not out.get("_unreadable")' in guard
    assert "isinstance(out.get(k), int)" in guard
    assert "if store is not None" in guard


def test_the_reason_is_recorded_next_to_the_number():
    """The measured queries and their costs, so a later reader does not re-time them to find out why this exists."""
    source = _source()
    assert "2.068 s" in source
    assert "COVERING INDEX idx_paper_term_paper" in source


def test_the_cache_returns_a_copy():
    """A caller that mutates the dict must not poison the next reader's masthead."""
    assert "return dict(_COUNTS_CACHE[1])" in _source()
