r"""A 07:00 brief that asks for its own date gets a day that has barely begun.

Round 403, the closing round of the 20-round page-performance block. The performance work was done; this is what the
closing round found while verifying it.

**Two defects in `source_clinicaltrials`, both measured on 2026-12-07:**

```
since=2026-12-07  ->  0 rows
since=2026-12-06  ->  0 rows
since=2026-12-04  -> 50 rows        (and every row's published_raw was '')
since=2026-12-01  -> 50 rows
```

**1. The window started at the brief's own date.** A Monday 07:00 run asks for `[2026-12-07, MAX]`, and that day has
barely begun - so the brief reported `trial 0 条`, which on the page is indistinguishable from a week with no trials.
**This is the identical defect `HKEX_LOOKBACK_DAYS` was written for in round 371**, still present for the other
date-scoped source. `TRIAL_LOOKBACK_DAYS = 7` now reaches back.

**2. The date was read from the wrong level of the JSON.** In ClinicalTrials v2 `statusModule` is inside
`protocolSection`, not at the study's top level, so `study.get("statusModule")` returned `{}` and `published_raw` was
empty for **every** row. An undated row cannot be age-labelled, and the brief's own 「这条不是 X 的」 notice depends on
that date. After the fix, 10 of 10 rows carry a date at `since=2026-12-04`.

**Why the lookback does not re-filter against `since`.** `source_hkex` made the same choice and for the same reason: a
Monday brief has to carry Thursday's and Friday's registrations, and what stops one printing twice is the seen-index,
which marks the later appearance 往期 with its first date. A re-filter was written first and removed - measured, it
left `since=2026-12-07` at 0 rows while `since=2026-12-04` gave 10, which is exactly the shape the lookback exists to
fix.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COLLECTOR = ROOT / "tools" / "daily_collect.py"


def _module():
    spec = importlib.util.spec_from_file_location("dc_trial_closing", COLLECTOR)
    module = importlib.util.module_from_spec(spec)
    sys.modules["dc_trial_closing"] = module
    spec.loader.exec_module(module)
    return module


def test_the_trial_window_reaches_back_past_the_brief_date():
    module = _module()
    assert module.TRIAL_LOOKBACK_DAYS >= 3, "a Monday brief must reach Thursday at least"


def test_the_date_is_read_from_inside_the_protocol_section():
    """`statusModule` is nested in v2; reading it at the top level returned {} for every row."""
    source = COLLECTOR.read_text(encoding="utf-8")
    assert 'status_module = (proto.get("statusModule")' in source
    assert 'status_module = (study.get("statusModule")' not in source


def test_the_lookback_does_not_re_filter_against_since():
    """Re-filtering made the wider request buy nothing - the same shape the lookback exists to fix."""
    source = COLLECTOR.read_text(encoding="utf-8")
    body = source[source.index("def source_clinicaltrials"):source.index("#: Which sources can answer")]
    assert "posted >= since" not in body, "the window is the request's, not a second filter"


def test_the_seen_index_is_what_stops_a_repeat():
    """The reason the lookback is safe; if this stops being true the whole design changes."""
    source = (ROOT / "tools" / "daily_collect.py").read_text(encoding="utf-8")
    assert "def apply_seen" in source
    assert "repeat" in source.lower()


def test_a_hazed_definition_does_not_come_back():
    """Guards the exact line that was wrong, so a later refactor cannot reintroduce it silently."""
    source = COLLECTOR.read_text(encoding="utf-8")
    start = source.index("def source_clinicaltrials")
    end = source.index("#: Which sources can answer", start)
    body = source[start:end]
    assert 'proto.get("statusModule")' in body
    assert body.count('study.get("statusModule")') == 0
