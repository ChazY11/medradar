r"""Round 490. **K-57 was not a flake, and it was not the taxonomy cache either.**

The issue carried for twenty rounds said: `test_a_second_run_with_no_changes_reports_no_change_and_writes_nothing_new`
failed once in two full runs and passed eight of eight alone, and the recorded hypotheses were 「a process-wide cache」
(round 458 cleared the taxonomy cache for it, and a later run still failed) and 「a flake」 (round 463 updated the entry
to say so).

**Reproduced in one process by running the same pipeline twice, in a loop, thirty times:**

    30 attempts -> attempt 4 of 30
    sqlite3.IntegrityError  at  INSERT INTO sync_run(…)

`ObservationLedger.start_run` builds the run id as

    f"{source}:{now:%Y%m%dT%H%M%S%f}:{os.getpid()}"

and microsecond **resolution is a property of the clock, not a guarantee**. Two runs started inside one tick get the
same id, the INSERT violates the primary key, and the run dies. A slow machine hits it; a fast one does not - which is
what 「flaky」 meant. The comment above that line already said *「two runs started inside the same second … must not
collide」*, so the intent was right and the mechanism was the clock.

The fix is a process-wide counter appended to the id. Measured after: **30 of 30 pass**, and the full suite green at
**3724 passed**.

The lesson is narrower than 「measure more」. Two rounds of work went into the *test's environment* - a cache that was
genuinely wrong and genuinely not the cause - while the collision was in the code the test exercises. A flake that
survives an isolation fix should be read as **「the code is not deterministic」** before **「the test is not isolated」**.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / "medradar" / "radar" / "ledger.py"


def test_run_ids_do_not_depend_on_clock_resolution():
    """Measured: `source:microseconds:pid` repeated inside one tick and the INSERT failed."""
    source = LEDGER.read_text(encoding="utf-8")
    body = source[source.index("def start_run("):]
    body = body[:body.index("\n    def ")]
    assert "_RUN_SEQUENCE += 1" in body
    assert "_RUN_SEQUENCE}" in body, "the counter must be part of the id"


def test_the_counter_exists_once_and_is_module_level():
    source = LEDGER.read_text(encoding="utf-8")
    assert source.count("_RUN_SEQUENCE = 0") == 1
    assert source.count("global _RUN_SEQUENCE") == 1


def test_the_reason_is_recorded_where_the_id_is_built():
    body = LEDGER.read_text(encoding="utf-8")
    start = body.index("def start_run(")
    assert "Round 490" in body[start:start + 2000]
    assert "clock is not a counter" in body[start:start + 2000]


def test_the_probe_that_reproduced_it_is_part_of_the_suite():
    """Thirty in one process: without the fix, attempt 4 failed."""
    probe = (ROOT / "tests" / "test_radar_pipeline.py").read_text(encoding="utf-8")
    assert "test_the_second_run_is_stable_across_thirty_attempts" in probe
    assert "range(30)" in probe
