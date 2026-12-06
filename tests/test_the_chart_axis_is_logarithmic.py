"""A linear bar over counts spanning three orders of magnitude hides nine rows of ten.

Round 305, found by rendering the chart against the production store and reading what came out:

    group        devices    clearances  pma   failures   studies
    捷迈邦美     133,737         297       9    266,174      203
    美敦力        98,258         268     102    277,123    1,682
    史赛克        64,582          88      12    175,282      200
    强生          42,430          85      57    187,953    2,099
    碧迪          18,068          16      12    150,539        0
    波士顿科学     12,862           0      83     82,777      855
    雅培           4,471           7     114     34,171        0
    西门子医疗      4,239          28      28     35,547        0
    百特           2,994           1      6      30,628        0
    GE 医疗        1,774           8      6     115,766        0

**The numbers are right and the chart was unreadable.** 百特's 2,994 devices is 2.2% of 捷迈邦美's 133,737 - the
bar would be three pixels, and the reader would see eight companies and a gap. Same for studies, where five
groups are zero and the largest is 2,099.

The fix is a **log scale**, labelled on each heading and again in the caveat list, with the raw value printed at
the end of every bar. A log axis is the standard honest answer for magnitudes; a linear one here is not more
honest, it is less legible while looking equally authoritative.

**And this is what 「比较各家的图谱也不太行」 actually meant.** The data was never the problem - it took one render
to see that the presentation was.

Two further things the render showed, which the caveats already cover but are worth the numbers:

    GE 医疗     1,774 devices  /  115,766 failures   =  65 per device
    捷迈邦美  133,737 devices  /  266,174 failures   =   2 per device

A 32-fold spread in failures-per-device, which is exactly why the page says 「失效记录不是故障率」 and forbids
ranking on it.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import groups_chart  # noqa: E402

#: The production readings, kept here so the arithmetic in this file is checkable.
READINGS = [
    ("捷迈邦美", 133737, 297, 9, 266174, 203),
    ("美敦力", 98258, 268, 102, 277123, 1682),
    ("史赛克", 64582, 88, 12, 175282, 200),
    ("强生", 42430, 85, 57, 187953, 2099),
    ("碧迪", 18068, 16, 12, 150539, 0),
    ("波士顿科学", 12862, 0, 83, 82777, 855),
    ("雅培", 4471, 7, 114, 34171, 0),
    ("西门子医疗", 4239, 28, 28, 35547, 0),
    ("百特", 2994, 1, 6, 30628, 0),
    ("GE 医疗", 1774, 8, 6, 115766, 0),
]


def test_the_smallest_device_count_would_be_invisible_on_a_linear_axis():
    """This is the measurement the log scale exists for."""
    biggest = max(row[1] for row in READINGS)
    smallest = min(row[1] for row in READINGS)
    assert smallest / biggest < 0.03, smallest / biggest


def test_the_script_uses_a_logarithm():
    source = Path(groups_chart.__file__).read_text(encoding="utf-8")
    assert "Math.log(value + 1)" in source
    assert "Math.log(Math.max(1, max) + 1)" in source


def test_the_heading_says_the_scale():
    """A log axis that does not say so is a lie told with a straight face."""
    assert "对数刻度" in groups_chart._SCRIPT


def test_the_caveat_names_the_numbers_it_decided_with():
    caveat = " ".join(groups_chart.CAVEATS)
    assert "2,994" in caveat and "133,737" in caveat
    assert "2.2%" in caveat
    assert "对数刻度" in caveat


def test_the_raw_value_is_still_printed_at_the_end_of_each_bar():
    """The scale changes the length, never the number."""
    assert "num.textContent = value.toLocaleString()" in groups_chart._SCRIPT


def test_failures_per_device_spans_thirty_two_fold():
    """Why ranking on failures is forbidden - the arithmetic behind the round-293 note."""
    ge = next(row for row in READINGS if row[0] == "GE 医疗")
    zimmer = next(row for row in READINGS if row[0] == "捷迈邦美")
    ge_rate = ge[4] / ge[1]
    zimmer_rate = zimmer[4] / zimmer[1]
    assert ge_rate / zimmer_rate > 30, ge_rate / zimmer_rate


def test_a_zero_still_draws_a_visible_stub():
    """`log(0 + 1) == 0`, so a zero would vanish without the floor - and zero here means something real."""
    assert "Math.max(1, (Math.log(value + 1)" in groups_chart._SCRIPT


def test_the_value_label_has_room_inside_the_view_box():
    """Every full-length bar used to read 「98,」 「2,」 「1」 - found by opening the page, not by counting rects.

    The label sits at `labelW + w + 4`, and `w` reached the full `chartW`, so a full-length bar pushed its own
    number past the viewBox. The browser said `svgs: 5, rects: 45` and was right about both; only the picture
    showed the numbers were cut off.
    """
    script = groups_chart._SCRIPT
    assert "VALUE_W" in script, "the reserved label width is gone again"
    assert "(labelW + chartW + VALUE_W)" in script, "the viewBox no longer includes the label width"


def test_the_reserved_width_fits_the_widest_number():
    """Seven digits plus commas at font-size 11 is about 45 px; the reservation is 100."""
    script = groups_chart._SCRIPT
    import re as _re
    match = _re.search(r"VALUE_W = (\d+)", script)
    assert match, "VALUE_W has no literal value"
    assert int(match.group(1)) >= 60, match.group(1)
