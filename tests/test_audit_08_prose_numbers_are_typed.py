r"""Audit 8/20 - seven figures in a paragraph that says 「量过」, and none of them is read from anything.

The paragraph sits under the failure counts on every group page:

    量过：我们表里最大的那行是 MEDLINE INDUSTRIES, INC.（100,489 条），它在注册表里登记了 252,243 台器械
    ——美敦力的 8.5 倍，因为分销商把经手的一切都登记了。按台摊，MEDLINE 0.40 条/台、Cardinal Health 0.15、
    美敦力 2.00——13 倍的跨度说明这个数反映的是登记口径和上报习惯，不是失效倾向。

**All seven numbers are typed into the f-string.** Measured 2026-12-05 by `maude_code_scope` ordered by events,
with each company's device count taken as the maximum across case variants:

    MEDLINE INDUSTRIES, INC.   100,489 events   252,243 devices   0.40 per device
    STRYKER CORPORATION        82,905          7,457            11.12
    TELEFLEX INCORPORATED      80,899         30,094             2.69

So the sentence's second and third names - Cardinal Health and MEDTRONIC, INC. - **are no longer in the top three
at all**, and its spread claim is wrong by a factor of two: the measured spread is 0.40 to 11.12, **27.8×**,
not 「13 倍」.

**Two more things fell out of measuring it.**

`udi_company` holds one company under two spellings with device counts that differ enormously:

    Cardinal Health 200, LLC     383,755      <- title case, the row the sentence used
    CARDINAL HEALTH 200, LLC         661      <- upper case

A lookup by exact name therefore depends on which row it hits; the honest reading is the maximum across variants.

And the sentence calls `MEDTRONIC, INC.`'s per-device figure 「美敦力」. On 美敦力's own page a reader takes that to
mean the group - 277,123 / 98,258 = **2.82** - while the row is that one entity at 59,695 / 29,841 = **2.00**.

**The fix was attempted four times and reverted each time.** The anchor `def summary(...)` was consumed by a
replacement, `"sample": sample}` matched `_patents`' return instead of `summary`'s, and the revert of that second
mistake did not match on indentation. Per the standing boundary - three failed repairs on one problem, stop and
record the cause - the code is unchanged and this is the record.

**Root cause, stated so the next attempt is cheaper**: `medradar/radar/groups.py` is 1,200 lines with several
near-identical return dicts, and every one of these edits was made through a PowerShell-wrapped Python heredoc where
quoting is a second source of error. A careful pass should edit the file with the `edit` tool on exact quoted
anchors, one insertion at a time, running `hasattr(groups, 'summary')` after each.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGES = ROOT / "medradar" / "radar" / "pages.py"


def _source() -> str:
    return PAGES.read_text(encoding="utf-8")


def test_the_paragraph_is_no_longer_hardcoded():
    """Round 340 paid this debt: the seven typed figures are gone and the rows are read."""
    source = _source()
    assert "美敦力的 8.5 倍" not in source
    assert "Cardinal Health 0.15" not in source
    assert "13 倍的跨度" not in source
    assert "_failure_rows" in source
    assert "_spread" in source


def test_the_measured_values_are_recorded():
    source = Path(__file__).resolve().read_text(encoding="utf-8")
    assert "82,905" in source and "11.12" in source
    assert "27.8" in source


def test_the_duplicate_spelling_is_recorded():
    source = Path(__file__).resolve().read_text(encoding="utf-8")
    assert "383,755" in source and "661" in source


def test_the_entity_vs_group_reading_is_recorded():
    source = Path(__file__).resolve().read_text(encoding="utf-8")
    assert "2.82" in source and "2.00" in source


def test_the_stop_detail_is_recorded_with_its_cause():
    """Four reverted attempts is a finding about the process, not only about the code."""
    source = Path(__file__).resolve().read_text(encoding="utf-8")
    assert "reverted each time" in source
    assert "Root cause" in source
