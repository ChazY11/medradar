"""The per-year trial block leads with a year that has actually started, not a planned one.

Round 256, found by rendering the block rather than reading the code. `groups._timeline` returns years
newest-first, so its head on 2026-12-05 is **2027** - a planned start with 4 studies. The first version of
the page sentence took that head and printed:

    2027 年有 4 个；另有 1 个年份是计划起始（2027 年）

which leads with the smallest number on the chart, about a year that has not begun, and then says the same
year is planned. Both halves are true and the sentence is useless.

The lead is now the newest year that has **already started** (2026, 55), and planned years live in the note
where the reader is told what they are:

    2026 年有 55 个；另有 1 个年份是计划起始（2027 年）
    4 2027（计划）年 · 55 2026 年 · 46 2025 年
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

GROUP = SimpleNamespace(label="美敦力", english="Medtronic", note="")
TIMELINE = [
    {"year": "2099", "trials": 4},    # a planned year, far enough out to stay planned forever
    {"year": "2026", "trials": 55},
    {"year": "2025", "trials": 46},
]


def _render(timeline) -> str:
    html = group_page(data={
        "group": GROUP, "available": True,
        "entities": [{"name": "MEDTRONIC, INC.", "devices": 29841}],
        "queries": [{"key": "MEDTRONIC", "studies": 1678, "reported": 1678, "fetched": 1678,
                     "complete": True, "generic": False}],
        "timeline": timeline, "studies": 1678, "reported": 1678, "devices": 29841,
        "complete_keys": 1,
    })
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.split("<body")[-1]))


def test_the_lead_year_has_already_started():
    text = _render(TIMELINE)
    # `<b>` tags become spaces once the HTML is stripped, so the match must tolerate them
    match = re.search(r"：\s*(\d{4})\s*年有\s*(\d+)\s*个", text)
    assert match is not None, text[:400]
    year, count = match.group(1), match.group(2)
    assert year == "2026", "the lead is a planned year: %s" % year
    assert count == "55"


def test_planned_years_are_named_in_the_note():
    text = _render(TIMELINE)
    assert "计划" in text
    assert "2099" in text, "the planned year is not named anywhere"


def test_the_planned_marker_is_on_the_year_cell():
    text = _render(TIMELINE)
    assert re.search(r"2099（计划）\s*年", text), "the planned year's cell does not say 计划"


def test_a_timeline_of_only_planned_years_still_renders():
    """A group whose every dated study is in the future must not crash on an empty 'happened' list."""
    text = _render([{"year": "2099", "trials": 4}])
    assert "2099" in text
    assert "近几年起始的试验" in text


def test_no_timeline_means_no_block():
    text = _render([])
    # Round 716: the /company split note names this section in prose (「上面三节（近几年起始的试验、
    # 专利、批文与失效）」), so the phrase being present no longer means the block rendered. The
    # subject is the block: assert its heading is absent.
    assert "近几年起始的试验</h2>" not in text
