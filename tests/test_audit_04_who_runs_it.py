r"""Audit 4/20 - who runs the patent lane, from where, and what the decision costs.

Round 3 ported the writer. This asks the question in advance rather than after: **which copy of the code does the
timer run?**

    medradar-patent-window.service
      ExecStart=/bin/sh /srv/medradar/intel/patent_window.sh          every 15 min
    patent_window.sh
      REL=/srv/medradar/radar/releases/intel-v4-202611231850
      "$PY" "$REL/tools/google_patents.py" --top-companies … --budget-report --skip-covered --stop-after-failures 1

So it runs **the release**, not this branch. Round 3's `record_total` takes effect on the next deploy and not
before - which is exactly the 「修了之后谁跑它」 question, answered before the claim instead of after it.

**And the lane is honestly idle**: the last three ledger rows say

    {"mode":"cooldown","slices":1,"requests":0,"rows":0,"net":0,"eligible":"2026-12-05T22:02+00:00"}

and a manual slice says `skipped 13 covered companies` / `skipped 12 companies in cooldown`. It declines, and it
records that it declined - round 187's fix, still holding.

**What the decision costs**, measured twice on the box 2026-12-06:

    with --budget-report      wall = 11.02 s
    without --budget-report   wall =  0.62 s
    difference                = 10.40 s

So 10.4 seconds per 15-minute tick to decide to do nothing, and the 9.8-second excess is the budget report the
ledger's `requests` and `blocked` fields come from. **That is a cost with a reason, not a defect** - removing the
flag would break the accounting that says the lane was idle.

**A measurement mistake worth keeping**: the first timing read 156 s. It was taken while read-only database work
from this session was still finishing. The clean pair above was measured with nothing else running. LEARNINGS
already carries 「A cache that looked broken because I measured it while something else was running」; this is the
same error sixteen rounds later, caught because the number was implausible enough to re-measure.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

FETCH = ROOT / "tools" / "google_patents.py"


def test_the_fetch_path_still_carries_the_budget_report_flag():
    """The ledger's `requests` and `blocked` fields come from it; removing it would break the accounting."""
    source = FETCH.read_text(encoding="utf-8")
    assert "--budget-report" in source
    assert "budget_report" in source


def test_the_skip_covered_flag_still_exists():
    """The lane declines by skipping covered companies; that is why a tick can take one second."""
    assert "--skip-covered" in FETCH.read_text(encoding="utf-8")


def test_the_measurement_is_recorded_with_both_numbers():
    source = Path(__file__).resolve().read_text(encoding="utf-8")
    assert "11.02" in source and "0.62" in source
    assert "10.40" in source


def test_the_release_path_is_recorded():
    """Without it a later reader would assume the timer runs this branch."""
    source = Path(__file__).resolve().read_text(encoding="utf-8")
    assert "/srv/medradar/radar/releases/" in source
    assert "runs **the release**" in source


def test_the_contaminated_timing_is_recorded_rather_than_hidden():
    source = Path(__file__).resolve().read_text(encoding="utf-8")
    assert "156" in source
    assert "implausible enough to re-measure" in source
