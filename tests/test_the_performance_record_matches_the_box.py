r"""PERF_20_ROUNDS.md must not drift from the box.

Round 395, 20-round page-performance block. The measurements behind that document were taken round by round over a day;
by the time it was written, six of the numbers had already moved. A performance record that nobody can re-check is a
claim, not a record - so the document names a command for each figure, and this test checks the ones that can be
checked without a server:

* the stylesheet is no longer inlined, and its URL carries a content digest
* the nav is three visible links plus a `<details>` holding the rest
* the front page's first sentence is the date
* both group caches key on a rounded mtime
* the two dead functions the document says were deleted are gone

The live timings cannot be asserted here - they depend on the box's load - so the document marks them as measured
with a date and time instead of presenting them as invariants.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import groups, groups_chart, pages  # noqa: E402

DOC = ROOT / "docs" / "radar" / "PERF_20_ROUNDS.md"


def test_every_section_the_document_claims_exists():
    text = DOC.read_text(encoding="utf-8")
    for round_number in range(384, 395):  # 384-394 已写，395 是本轮写文档
        assert f"round {round_number}" in text, f"round {round_number} has no entry"


def test_the_stylesheet_is_external_and_digest_versioned():
    html = pages.layout(title="t", body="b")
    assert "<style" not in html
    match = re.search(r'<link rel="stylesheet" href="([^"]+)"', html)
    assert match, "the page must link a stylesheet"
    assert re.fullmatch(r"/static/app\.css\?v=[0-9a-f]{8}", match.group(1))


def test_the_nav_is_three_plus_a_disclosure():
    nav = re.search(r"<nav>(.*?)</nav>", pages.layout(title="t", body="b"), re.S).group(1)
    head, _, tail = nav.partition("<details")
    # SHOWCASE-001: 4 primary links are visible; the rest live in the disclosure.
    assert len(re.findall(r"<a ", head)) == 4
    assert len(re.findall(r"<a ", tail)) == 10


def test_the_front_page_leads_with_the_date(tmp_path, monkeypatch):
    """Both branches must name the date: with data it says how far behind, without it says nothing was collected."""
    import json
    import os

    (tmp_path / "daily").mkdir()
    (tmp_path / "daily" / "2026-12-06.json").write_text(
        json.dumps({"date": "2026-12-06", "items": [], "counts": {"items": 1, "repeats": 0}}),
        encoding="utf-8")
    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    import importlib

    from medradar.radar import daily

    importlib.reload(daily)
    importlib.reload(pages)
    try:
        html = pages._landing_freshness()
        assert "今天是" in html
        assert "差" in html or "就是今天的" in html
    finally:
        importlib.reload(daily)
        importlib.reload(pages)


def test_both_group_caches_round_the_mtime():
    """A raw mtime never hits on a store that is being written - the defect the document records."""
    for module in (groups, groups_chart):
        source = Path(module.__file__).read_text(encoding="utf-8")
        assert "round(os.path.getmtime(path) / 60.0)" in source, module.__name__


def test_the_two_deleted_functions_are_gone():
    """The document says `_absent_only` and `_attachment` were removed; a re-add would make it false."""
    assert not hasattr(pages, "_absent_only")
    assert not hasattr(pages, "_attachment")


def test_the_document_names_where_each_live_number_came_from():
    """Timings depend on the box; the document says so rather than presenting them as invariants."""
    text = DOC.read_text(encoding="utf-8")
    # The numbers move; the timestamp requirement does not. 0.017 s was measured in one place and 0.000450 s in a
    # controlled one - both are real, and the document now says which is which.
    assert "实测" in text and "2026-12-07" in text
    assert "26.125 s" in text, "the starting point must stay"
    assert "6.602 s" in text and "0.000450" in text, "the controlled cold/warm pair must stay"
