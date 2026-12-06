"""The live site describes a graph with 16 topics and 108,778 relations while drawing none.

Round 304, on the brief's third point: 「比较各家的图谱也不太行」.

Measured on the production service 2026-12-05 - every page, every shape:

    /                       svg 0  canvas 0  table 1
    /map                    svg 0  canvas 0  table 16
    /areas                  svg 0  canvas 0  table 1
    /compare?q=…            svg 0  canvas 0  table 6
    /company?q=Medtronic    svg 0  canvas 0  table 3
    /lineage                svg 0  canvas 0  table 1
    /device?query=K213506   svg 0  canvas 0  table 6

**Zero graphs on the whole site.** And `/map`'s own prose says:

    「这份地图有 16 个技术主题、138,327 个图谱节点、108,778 条关联」

**Why**: the deployed release has no `map_svg.py` at all, and `render_technology_map` appears **0 times** in its
`pages.py`. The branch does have it - fed the 20 real `field_trend` rows it produces **10,070 characters of
`<svg>`** - so this is a deployed-vs-branch gap, and the prose was written as if the graph were there.

**And the branch's graph is not a comparison.** `render_technology_map` draws relations *between topics*; node
size is document count, edge weight is relation strength. Nothing anywhere compares companies side by side on one
scale, which is what the user asked for and what the document specifies.

The specification also forbids the obvious next step: **no composite score**. Five quantities with three
different bases, three different samples and three different meanings cannot be compressed into one number - the
three notes from rounds 293, 294 and 295 exist precisely because that compression is the failure mode this
programme keeps finding.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "radar" / "GRAPHS.md"


def _text() -> str:
    return DOC.read_text(encoding="utf-8")


def test_the_document_carries_the_zero_svg_measurement():
    """The table is column-aligned, so the assertion reads it row by row rather than as one string."""
    text = _text()
    assert "全站没有一个图" in text
    rows = [line for line in text.splitlines() if re.search(r"\d\s+0\s+0\s+\d", line)]
    assert rows, "no page row reports zero svg and zero canvas"
    for line in rows:
        assert re.search(r"\b0\s+0\b", line), line


def test_it_quotes_the_prose_that_describes_the_missing_graph():
    """The page claiming a graph it cannot draw is the finding, not a side note."""
    text = _text()
    assert "16 个技术主题" in text
    assert "108,778" in text


def test_it_says_which_side_has_the_renderer():
    text = _text()
    assert "map_svg.py" in text
    assert "10,070" in text
    assert "0 次" in text


def test_it_separates_a_topic_graph_from_a_comparison():
    text = _text()
    assert "不比较公司" in text
    assert "比较各家" in text


def test_it_forbids_a_composite_score():
    """Five quantities on three bases cannot become one number - that is the programme's whole subject."""
    text = _text()
    assert "综合分" in text
    assert "不那么做" in text


def test_it_carries_the_three_notes_that_must_travel_with_the_chart():
    text = _text()
    assert "不是故障率" in text
    assert "980 件样本" in text or "样本内" in text
    assert "不可相加" in text


def test_it_says_where_not_to_put_it():
    """`/compare` is another line's page as of 21:22 - putting the chart there collides."""
    text = _text()
    assert "不放进 `/compare`" in text
    assert "21:22" in text


def test_the_reproduction_command_is_present():
    text = _text()
    assert "grep -c '<svg'" in text
    assert "127.0.0.1:8791" in text
