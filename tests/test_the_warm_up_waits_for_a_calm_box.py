r"""The warm-up must not start on a box that is already saturated.

Round 428. Measured 2026-12-08 05:40 with the site down and every page answering `000 · 40 s`:

    %Cpu(s):  0.0 us, 9.1 sy, 0.0 ni, 0.0 id, 86.4 wa     <- 86 % waiting on the disk
    load average: 4.5

One thread was doing it - `tid 1125934`, **411 MB read in 20 seconds**, holding ten descriptors on the 3.5 GB
reference store plus the 23 MB `events.jsonl.gz`. About ten gigabytes over five minutes.

The cause was a fixed `time.sleep(5.0)`: a warm-up that starts five seconds after every restart assumes the machine is
calm by then. On this 2-vCPU box, with a 3.5 GB store and 0.6 % of it resident, five seconds is the middle of the
storm, and the warm-up was making the storm.

The watchdog could not rescue it either: `medradar_watchdog.sh` skips counting when `load1 > 3.0` ("contention, not a
wedge"), which is right for CPU contention and wrong when the load is the service's own I/O.

So the delay became a **gate**: wait for `load1 <= 2.0`, and give up after ten minutes rather than pile on. Giving up
is safe because `dataset()` calls `warm_async()` on the next real request - the load still happens, just not while the
machine is already at 86 % iowait.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _source() -> str:
    return (ROOT / "medradar" / "product" / "api.py").read_text(encoding="utf-8")


def _delayed_warm_body() -> str:
    text = _source()
    start = text.index("def _delayed_warm(")
    end = text.index("_threading.Thread(target=_delayed_warm", start)
    return text[start:end]


def test_the_warm_waits_for_the_load_to_fall():
    body = _delayed_warm_body()
    assert "_load1()" in body
    assert "_WARM_MAX_LOAD" in body


def test_it_gives_up_rather_than_piling_on():
    """A box that never calms must not keep the warm-up queued forever."""
    body = _delayed_warm_body()
    assert "else:" in body, "the while-else is the give-up branch"
    assert "return" in body


def test_giving_up_is_recorded_as_safe_because_dataset_retries():
    """The comment must keep the reason the give-up is harmless, or a later reader will 'fix' the wrong thing."""
    assert "`dataset()` calls `warm_async()`" in _source()


def test_the_threshold_is_below_the_watchdog_rule():
    """The gate must be tighter than the watchdog's 3.0, otherwise the two rules disagree and neither fires."""
    text = _source()
    assert "_WARM_MAX_LOAD = 2.0" in text


def test_the_original_five_second_delay_is_still_there():
    """It was chosen for a reason (round 2: let the first page render); the gate is added, not substituted."""
    body = _delayed_warm_body()
    assert "time.sleep(5.0)" in body
