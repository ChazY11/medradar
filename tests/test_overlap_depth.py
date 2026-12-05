"""How much of the overlap matrix is substance - and the answer corrected the suspicion that wrote the warning.

Round 310. Round 309 shipped a 10×10 grid of shared product codes and wrote on the page that a code shared
1-device-to-5,000 scores the same as one shared 200-to-180. That was argued from principle. This measures it.

`tools/overlap_depth.py` scans `udi_device` once (5,258,159 rows, **21.8 s**), keeps the rows whose `labeler_duns`
belongs to one of the ten, parses `product_codes`, and counts devices per (code, group):

    十家碰到的产品码          1,828
    其中三家以上                279    <- what the grid counts

      ≥2 家各有 ≥1    台      279  (100%)
      ≥2 家各有 ≥5    台      246  ( 88%)
      ≥2 家各有 ≥10   台      208  ( 75%)
      ≥2 家各有 ≥50   台      122  ( 44%)
      ≥2 家各有 ≥100  台       96  ( 34%)

**That corrects me.** I expected 279 to be mostly noise - eight groups each holding one device in a category they
do not compete in. In fact 208 of the 279 codes carry two groups with at least ten devices each, and 96 carry two
groups with a hundred each. The matrix measures something real, and its shape is: **breadth everywhere, substance
in about a third.**

**It is still not a competition measure, and that part of the warning survives.** Measured on LLZ, which eight of
the ten stand on - 5,635 devices in the whole table: 捷迈邦美 310 (5.5%), GE 医疗 203 (3.6%), 西门子医疗 198
(3.5%), 美敦力 64 (1.1%), 波士顿科学 1 (0.02%). The category belongs to MAZOR ROBOTICS (532) and BIOMET
MICROFIXATION (297).

The threshold table is what belongs beside the grid, because it turns 「共享 279」 into 「96 值得再看一眼」. It does
not belong in the request path: 21.8 s is not servable, so it goes into a snapshot the way `/map` uses
`map_page.json`.
"""

from __future__ import annotations

import re
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for candidate in (ROOT, ROOT / "tools"):
    if str(candidate) not in sys.path:
        sys.path.insert(0, str(candidate))

import overlap_depth  # noqa: E402

TOOL = ROOT / "tools" / "overlap_depth.py"
DOC = ROOT / "docs" / "radar" / "OVERLAP_NETWORK.md"


def test_the_tool_uses_the_patterns_from_groups_not_a_copy():
    """Round 262's rule: a copy of a definition cannot detect a wrong definition."""
    source = TOOL.read_text(encoding="utf-8")
    assert "entity_patterns" in source
    assert "entity_excludes" in source
    assert "MEDTRONIC" not in source, "a pattern was retyped into the tool"


def test_the_thresholds_are_declared_once():
    assert overlap_depth.THRESHOLDS == (1, 5, 10, 50, 100)


def test_it_counts_only_codes_with_three_or_more_groups():
    source = TOOL.read_text(encoding="utf-8")
    assert "len(counts) >= 3" in source


def test_it_reports_cannot_say_rather_than_zero():
    """A missing table must not read as 「nothing overlaps」."""
    source = TOOL.read_text(encoding="utf-8")
    assert "cannot say" in source
    assert "return 3" in source


def test_the_document_carries_the_threshold_table():
    text = DOC.read_text(encoding="utf-8")
    for number in ("1,828", "279", "208", "96"):
        assert number in text, number


def test_the_document_records_that_the_measurement_corrected_the_suspicion():
    """The warning was written from principle; the numbers disagreed with it, and that stays in the record."""
    text = DOC.read_text(encoding="utf-8")
    assert "纠正了写那条警告时我的怀疑" in text
    assert "不是一个空数字" in text


def test_the_document_says_the_tool_is_not_in_the_request_path():
    text = DOC.read_text(encoding="utf-8")
    assert "21.8 秒" in text or "21.8" in text
    assert "快照" in text


def test_it_can_be_reproduced_with_the_documented_command():
    text = DOC.read_text(encoding="utf-8")
    assert "tools/overlap_depth.py" in text
    assert "--json" in text
