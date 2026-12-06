"""The depth table arrives as a snapshot - and says so when the snapshot is missing.

Round 311. Round 310 measured that 208 of the 279 shared product codes carry two groups with ≥10 devices each and
96 carry two with ≥100. That scan is **21.8 s**, so it cannot be in a request; it goes the way `/map` goes.

    tools/build_overlap_snapshot.py --db … --out <root>/overlap_depth.json     (15-22 s, nightly)
    /groups reads it, prints the age, and links every code to its /code page

Verified on the box: the file is **5,084 bytes**, carries the per-code device counts for the twenty widest codes,
and the page renders 5 threshold rows (279/246/208/122/96), 8 widest codes with per-group device counts, and a
`/code?code=…` link on each - which is the hop from 「shared」 to the FDA classification itself.

**An absent snapshot is a state the page states.** Measured both branches:

    with snapshot     30,203 bytes · 208 shown · /code links present
    without snapshot  28,611 bytes · 「还没算过」 · 「不是「没有重叠」」

A page that silently dropped the section would leave a reader unable to tell 「nothing overlaps」 from 「nobody ran
the tool」 - the distinction rounds 296 and 306 were both about.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for candidate in (ROOT, ROOT / "tools"):
    if str(candidate) not in sys.path:
        sys.path.insert(0, str(candidate))

import build_overlap_snapshot  # noqa: E402
from medradar.radar.groups_chart import depth_section  # noqa: E402

TOOL = ROOT / "tools" / "build_overlap_snapshot.py"

SNAPSHOT = {
    "multi_party": 279,
    "thresholds": [{"threshold": 1, "codes": 279}, {"threshold": 10, "codes": 208},
                   {"threshold": 100, "codes": 96}],
    "widest": [{"code": "GCJ", "groups": 8, "devices": {"碧迪": 830, "美敦力": 336}}],
    "snapshot_at": "2026-12-05T16:25:53+00:00",
}


def test_an_absent_snapshot_is_not_an_empty_section():
    html = depth_section(None)
    assert "还没算过" in html
    assert "不是「没有重叠」" in html


def test_an_absent_snapshot_names_the_tool_to_run():
    """A gap note that does not say what to run is a mood."""
    assert "build_overlap_snapshot.py" in depth_section(None)


def test_the_threshold_table_carries_every_layer():
    html = depth_section(SNAPSHOT)
    for number in ("279", "208", "96"):
        assert number in html, number


def test_each_code_links_to_its_own_page():
    """The hop from 「shared」 to the FDA classification itself."""
    html = depth_section(SNAPSHOT)
    assert "/code?code=GCJ" in html


def test_the_per_group_device_counts_are_printed():
    html = depth_section(SNAPSHOT)
    assert "830" in html and "336" in html


def test_the_section_says_the_absolute_numbers_are_small():
    """A reader who sees 830 and stops would conclude 碧迪 dominates a category it holds 3.4% of."""
    html = depth_section(SNAPSHOT)
    assert "绝对量都不大" in html
    assert "专业厂商" in html


def test_the_snapshot_write_is_atomic():
    """A half-written snapshot is worse than a stale one."""
    source = TOOL.read_text(encoding="utf-8")
    assert "os.replace" in source
    assert ".tmp" in source


def test_the_snapshot_carries_its_own_timestamp():
    source = TOOL.read_text(encoding="utf-8")
    assert "snapshot_at" in source
    assert "datetime.now(timezone.utc)" in source


def test_the_tool_reports_cannot_say_rather_than_writing_a_zero():
    source = TOOL.read_text(encoding="utf-8")
    assert "cannot say" in source
    assert "return 3" in source


def test_the_tool_reuses_the_measurement_instead_of_reimplementing_it():
    """One measurement, two consumers - a second copy would drift."""
    source = TOOL.read_text(encoding="utf-8")
    assert "from tools.overlap_depth import measure" in source


def test_the_route_reads_the_snapshot_and_tolerates_its_absence():
    source = (ROOT / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")
    block = source[source.index("def groups_chart_view"):]
    block = block[:block.index("# Canonical requests")]
    assert "overlap_depth.json" in block
    assert "depth = None" in block, "an unreadable snapshot must fall back to the gap note"
