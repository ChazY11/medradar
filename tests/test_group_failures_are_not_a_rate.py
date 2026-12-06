"""The group page shows ten failure counts side by side and never said they are not a rate.

Round 293. The company page has carried this caveat since before this branch existed:

    「这是名称匹配，不是法定主体归属：MAUDE 的品牌字段是上报人手写的自由文本……而且上报是自愿的，
     数字大小取决于有多少人在报，不是故障率。」

The **group** page - where the numbers sit in a comparison and a reader will rank them - carried the basis
(「按物化表里这些法人的记录合计」) and the missing key (「点不开单条记录」) and neither of those two
sentences. Measured on the rendered group page before the fix: `名称匹配` present only as part of a different
paragraph, `不是故障率` absent, `自愿` absent, `上报` absent.

**The concrete evidence, measured on the production store 2026-12-05** - the top rows of `maude_code_scope`
beside what the same companies register in `udi_company`:

    MEDLINE INDUSTRIES, INC.   100,489 failures    252,243 devices    0.40 per device
    CARDINAL HEALTH 200, LLC    57,390 failures    383,755 devices    0.15 per device
    MEDTRONIC, INC.             59,695 failures     29,841 devices    2.00 per device

**Round 340 re-measured this and two of the three rows had moved**: the top three by events are now MEDLINE,
STRYKER CORPORATION (82,905 / 7,457 = 11.12) and TELEFLEX INCORPORATED (80,899 / 30,094 = 2.69), and the spread is
27.9x rather than 13x. The table above is kept as the round-293 reading; the page no longer quotes it, because the
paragraph reads `failure_rows` at render time.

The largest failure count in our table belongs to a distributor with 8.5x Medtronic's registered catalogue,
because a distributor registers everything it ships. Per device the spread is **13x** - which is the number
that makes 「不是故障率」 a measurement rather than an apology.

The caveat renders only when the count is non-zero, because a page explaining why 0 is not a rate is a page
adding noise.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar.pages import group_page  # noqa: E402

GROUP = SimpleNamespace(label="美敦力", english="M", note="", key="美敦力", ir_url="")


def _text(failures: int = 277123) -> str:
    html = group_page(data={
        "group": GROUP, "available": True,
        "entities": [{"name": "M", "devices": 1}], "queries": [], "timeline": [],
        "devices": 1, "studies": 0, "reported": 0, "complete_keys": 0, "clearances": 0,
        "clearance_coverage": {}, "failures": {"total": failures},
        # Round 340: the paragraph reads these instead of quoting typed figures.
        "failure_rows": [
            {"name": "MEDLINE INDUSTRIES, INC.", "events": 100489, "devices": 252243, "per_device": 0.3985},
            {"name": "STRYKER CORPORATION", "events": 82905, "devices": 7457, "per_device": 11.1178},
            {"name": "TELEFLEX INCORPORATED", "events": 80899, "devices": 30094, "per_device": 2.6882},
        ],
        "patents": {"held": 0, "sample": 980},
        "pma": {"numbers": 0, "available": True, "latest": []},
    })
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


def test_the_group_page_says_it_is_not_a_rate():
    text = _text()
    assert "这不是故障率" in text
    assert "比谁更安全" in text


def test_it_names_the_two_reasons():
    text = _text()
    assert "自由文本" in text
    assert "自愿" in text


def test_it_carries_the_measured_spread():
    """「不是故障率」 is an apology without a number; the computed spread is the measurement.

    Round 340: the figures come from `failure_rows` now, and the spread from those same rates - measured
    11.1178 / 0.3985 = 27.9, not the 13 that was typed in before the store moved.
    """
    text = _text()
    assert "MEDLINE" in text
    assert "100,489" in text
    assert "252,243" in text
    assert "27.9 倍" in text


def test_a_zero_count_does_not_get_the_caveat():
    assert "这不是故障率" not in _text(0)


def test_it_points_at_where_a_device_can_be_judged():
    """A caveat that removes a number has to leave a route to a better one."""
    text = _text()
    assert "产品码" in text
    assert "设备档案" in text
