"""The first graph on this site that actually exists, drawn by the browser.

Round 305, on the brief's third point: 「比较各家的图谱也不太行」. Round 304 measured the state it starts from -
**zero `<svg>` and zero `<canvas>` on every page**, and `/map`'s own prose advertising a graph the deployed
release cannot draw because it has no `map_svg.py`.

Three decisions, each with a measurement behind it:

**The browser draws.** `/compare` is the only live-computed page on the site - 0.52 s for four companies, about
0.15 s per uncached company. Layout is presentation, not query work, and the numbers are already in the payload.

**Five metrics, five axes.** Devices run to six figures and PMA approvals to three; one axis makes the PMA bar
invisible. Ranking them together would assert a trade-off nobody measured.

**The table stays.** With JavaScript disabled, or a crawler, or a text browser, the table is the page and it
carries every number the chart does.

**And there is no composite score.** Five quantities on three bases, three samples and three meanings - rounds
293, 294 and 295 each added a page note because compressing them into one number is the failure this programme
keeps finding. A bar at full length means *largest of these ten*, not *best*, and the page says so above the chart
and again in the caveat list.

**A `None` is not a `0`.** A group whose trial keys were never harvested (round 296) gets no bar and the text
「— 未采集」, which is a different picture from a bar of length zero.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pytest  # noqa: E402

from medradar.radar import groups_chart  # noqa: E402

ROWS = [
    {"key": "美敦力", "label": "美敦力", "devices": 98258, "clearances": 268,
     "pma": 102, "failures": 277123, "studies": 1682},
    {"key": "雅培", "label": "雅培", "devices": 4471, "clearances": 7,
     "pma": 114, "failures": 34171, "studies": 0},
    {"key": "碧迪", "label": "碧迪", "devices": 18068, "clearances": 16,
     "pma": 12, "failures": 150539, "studies": None},
]


def _page(rows=None) -> str:
    return groups_chart.chart_page(rows=rows or ROWS, snapshot_at="2026-12-05")


def test_each_metric_has_its_own_maximum():
    """One shared axis would make the PMA bar invisible beside devices."""
    data = groups_chart.payload(ROWS)
    assert data["maxima"]["devices"] == 98258
    assert data["maxima"]["pma"] == 114
    assert data["maxima"]["studies"] == 1682


def test_a_none_is_not_a_zero():
    data = groups_chart.payload(ROWS)
    assert data["series"][2]["studies"] is None, "a never-harvested key must not become 0"
    assert data["series"][1]["studies"] == 0


def test_the_page_carries_the_data_as_json_not_as_drawn_svg():
    """The browser draws; the server ships numbers. Zero `<svg>` in the HTML is correct, not a defect."""
    html = _page()
    assert "<svg" not in html
    assert "groups-chart-data" in html
    assert 'type="application/json"' in html


def test_the_table_survives_without_script():
    html = _page()
    assert "<table" in html
    assert "<noscript>" in html
    for row in ROWS:
        assert row["label"] in html


def test_every_number_appears_in_the_table():
    html = _page()
    for row in ROWS:
        for metric in ("devices", "clearances", "pma", "failures"):
            assert f"{row[metric]:,}" in html, (row["label"], metric)


def test_there_is_no_composite_score():
    """Five quantities on three bases cannot become one number."""
    html = _page()
    for forbidden in ("综合分", "总分", "排名分", "score"):
        assert forbidden not in html, forbidden


def test_the_four_caveats_travel_with_the_chart():
    html = _page()
    assert "不是故障率" in html
    assert "980 件这个样本之内" in html
    assert "不可相加" in html
    assert "十家之内的相对大小" in html


def test_the_page_says_bars_are_not_better_or_worse():
    html = _page()
    assert "不是「更好」或「更差」" in html


def test_the_json_block_cannot_break_out_of_its_tag():
    html = _page([dict(ROWS[0], label="</script><b>x</b>")])
    assert "</script><b>" not in html
    assert "<\\/script>" in html


def test_an_all_none_metric_does_not_divide_by_zero():
    rows = [dict(ROWS[0], studies=None), dict(ROWS[1], studies=None)]
    data = groups_chart.payload(rows)
    assert data["maxima"]["studies"] == 0


def test_the_route_is_registered():
    source = (ROOT / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")
    assert '@router.get("/groups"' in source
    assert "groups_chart_view" in source


def test_the_route_ships_the_five_quantities():
    source = (ROOT / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")
    block = source[source.index("def groups_chart_view"):]
    block = block[:block.index("# Canonical requests")]
    for key in ("devices", "clearances", "pma", "failures", "studies"):
        assert f'"{key}"' in block, key
