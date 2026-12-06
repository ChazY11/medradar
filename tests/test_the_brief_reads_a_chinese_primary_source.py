r"""The brief reads a Chinese-language primary source, and 关键技术授权 has a tier.

Round 375, two gaps the founder's own words name.

**「全球」 had four American sources.** MedTech Dive, EDGAR, openFDA, ClinicalTrials - and a Chinese R&D director
reading a brief with no Chinese filing in it is reading about somebody else's market. `source_hkex` reuses
`medradar.intelligence.events.hkex`, which carries the measured boundaries rather than working around them:
`www.nmpa.gov.cn` 412, `www.szse.cn` connection reset, `www1.hkexnews.hk` 200. So it covers Hong Kong listed device
makers - 微創、威高、啟明、沛嘉、歸創通橋、心通、康基、愛康、春立、時代天使 - and A-share names have no channel yet. That
boundary belongs on the page, not in a comment.

**关键技术授权 had no tier.** The founder list is 并购 > 关键技术授权 > 新型医疗器械审批 > 重大临床结果 > 重要监管变化,
and `KIND_ORDER` did not contain `licensing` at all - so a licence or a strategic collaboration from the exchange
filings fell into `other` and ranked last, at position 7 of a 5-item list whose second item it is.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for entry in (str(ROOT), str(ROOT / "tools")):
    if entry not in sys.path:
        sys.path.insert(0, entry)

import daily_collect  # noqa: E402
from medradar.radar import daily as renderer  # noqa: E402


def test_the_exchange_source_is_registered():
    assert "hkex" in daily_collect.SOURCES


def test_the_exchange_source_is_date_aware():
    """`collect(start=, end=)` is a real window, so a backfilled day is really that day - the strongest history here."""
    assert daily_collect.DATE_AWARE["hkex"] is True


def test_the_source_table_and_the_date_table_agree():
    assert set(daily_collect.DATE_AWARE) == set(daily_collect.SOURCES)


def test_licensing_has_its_own_tier_between_mergers_and_approvals():
    order = daily_collect.KIND_ORDER
    assert "licensing" in order
    assert order["merger"] < order["licensing"] < order["approval"], (
        "关键技术授权 is the founder list's second item, between 并购 and 审批")


def test_the_renderer_knows_the_word():
    assert renderer.KIND_LABEL.get("licensing") == "技术授权"
    assert renderer.KIND_ORDER == daily_collect.KIND_ORDER


def test_their_event_kinds_map_onto_this_brief():
    """A licence or a collaboration must not land in `other`, which is where an unmapped kind would go."""
    assert daily_collect._hkex_kind("licensing") == "licensing"
    assert daily_collect._hkex_kind("acquisition") == "merger"
    assert daily_collect._hkex_kind("regulatory_approval") == "approval"
    assert daily_collect._hkex_kind("corporate_change") == "other"
    for kind in ("licensing", "merger", "approval", "other"):
        assert kind in daily_collect.KIND_ORDER


def test_the_dispatch_reads_the_same_table_it_declares():
    """Round 375: the call site hardcoded ("clearance", "trial") and called everything else with no arguments.

    A newly registered date-aware source then answered TypeError: source_hkex() missing 1 required positional
    argument, the brief logged ok=False items=0, and it kept rendering - a source that never runs looks exactly
    like a source with nothing to say. The call site now asks DATE_AWARE, so the two cannot disagree.
    """
    source = (ROOT / "tools" / "daily_collect.py").read_text(encoding="utf-8")
    assert 'label in ("clearance", "trial")' not in source
    assert "elif DATE_AWARE.get(label, False):" in source


def test_the_window_is_passed_in_the_format_the_exchange_documents():
    """nnouncements documents start/end 用 YYYYMMDD and forwards them as romDate/	oDate.

    Round 375: ISO dates with dashes made the exchange ignore the window. Measured 2026-12-06, a request for
    2026-11-22..2026-12-06 answered with a filing from **2025-11-02**. A window that is silently not applied is worse
    than no window - the brief would print a year-old notice as today's news.
    """
    source = (ROOT / "tools" / "daily_collect.py").read_text(encoding="utf-8")
    # Round 375: the window starts from the lookback date, not the brief date, because a 07:00 brief asks for a
    # day that has barely started. Both are stripped of dashes for the exchange.
    assert 'start_arg = back.replace("-", "")' in source
    assert 'end_arg = end.replace("-", "")' in source


def test_a_row_outside_the_window_is_dropped():
    """Belt and braces: even with the right format, anything outside the window is filtered here."""
    source = (ROOT / "tools" / "daily_collect.py").read_text(encoding="utf-8")
    body = source[source.index("def source_hkex"):source.index("def _hkex_kind")]
    # Round 375: the guard compares against the lookback start, not the brief date - comparing against the brief
    # date dropped every row the lookback had just fetched.
    assert "back <= published[:10] <= end" in body
