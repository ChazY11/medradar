r"""The front door answers 「今天发生了什么」 before it asks for a keyword.

Founder directive 002: 「MedRadar 当前最大的失败……是它要求用户已经知道自己要寻找什么。这是一座图书馆，而不是一部
雷达。」 The front page was a hero, a search box and six inventory counts; a reader who did not already know what to
ask got nothing.

Measured before and after on the rendered page:

    before   19,466 bytes: the landing body opened with `<section class="hero">`, i.e. a hero, then a search box
    after    `_landing_intel()` sits at byte 11,850; `class="hero"` at 12,365 - **the intelligence block precedes the
             search box**, and `情报台` is the first link in the nav rather than the last

**And the empty desk is stated as such.** With no records the block says 「这一栏现在是空的——因为还没有可发布的记录，
不是「今天没有新情报」」 and names the file it reads. That distinction is the whole point of the directive's 「如果某
一时段没有获得重大新增事件，应如实说明监测范围与更新状态，而不是制造新闻」 - silence must not be ambiguous between
「we wrote nothing」 and 「we looked and found nothing」.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import intel, pages  # noqa: E402


def _home() -> str:
    return pages.landing(stats={"设备注册": 5258159, "批文语料": 40731},
                         examples=[("K213506", "按 K 号"), ("Medtronic", "按公司")])


def test_the_intelligence_block_comes_before_the_search_box():
    page = _home()
    block = page.find("intel-front")
    hero = page.find('class="hero"')
    assert block > 0 and hero > 0
    assert block < hero, "the reader must meet intelligence before an input box"


def test_the_nav_leads_with_the_desk():
    """Round 359 renamed this: the daily brief is the front door now, the deeper reports are second.

    Founder directive: 「用户不进行任何搜索，也能够在五分钟内了解值得关注的行业动态」 — so `/daily` is the first
    link, and `/intel` (the long-form record) sits behind it.
    """
    page = _home()
    nav = page[page.find("<nav>"):page.find("</nav>")]
    assert nav.index('href="/daily"') < nav.index('href="/intel"') < nav.index('href="/"')
    assert "每日情报" in nav and "深度报道" in nav


def test_a_reader_needs_no_query_to_get_value():
    page = _home()
    block = page[page.find("intel-front"):page.find('class="hero"')]
    assert "不需要你输入任何关键词" in block
    events, _ = intel.load_events()
    if events:
        assert events[0]["headline"][:12] in block


def test_each_record_on_the_front_names_its_status_counts():
    page = _home()
    block = page[page.find("intel-front"):page.find('class="hero"')]
    assert "已完成交割" in block and "已签约未交割" in block and "仅公告" in block


def test_the_front_links_to_the_record_and_to_the_desk():
    page = _home()
    block = page[page.find("intel-front"):page.find('class="hero"')]
    events, _ = intel.load_events()
    if events:
        assert f'/intel/{events[0]["id"]}' in block
    assert 'href="/intel"' in block


def test_an_empty_desk_is_not_reported_as_a_quiet_day(monkeypatch):
    """Two different facts: we wrote nothing, versus we looked and found nothing."""
    monkeypatch.setattr(intel, "load_events", lambda path=None: ([], ""))
    block = pages._landing_intel()
    assert "现在是空的" in block
    assert "不是「今天没有新情报」" in block
    assert "events.json" in block


def test_a_broken_record_file_does_not_take_the_front_page_down(monkeypatch):
    def boom(path=None):
        raise RuntimeError("record file unreadable")

    monkeypatch.setattr(intel, "load_events", boom)
    block = pages._landing_intel()
    assert "现在是空的" in block


def test_the_block_caps_how_many_records_it_prints(monkeypatch):
    many = [{"id": f"e{i}", "headline": f"标题{i}", "one_line": "一句话",
             "discovered_at": "2026-12-06", "status_summary": {}} for i in range(6)]
    monkeypatch.setattr(intel, "load_events", lambda path=None: (many, "2026-12-06T00:00:00Z"))
    block = pages._landing_intel(limit=3)
    assert block.count("<article") == 3
    assert "标题0" in block and "标题2" in block and "标题3" not in block


def test_the_front_page_shows_the_days_headlines_without_a_search():
    """Founder acceptance criterion: 「打开 MedRadar，不进行任何搜索，就能够了解昨天……发生了哪些重要变化」.

    Measured 2026-12-06: / carried one deep record and a search box and none of the day's twelve items, so a reader
    who opened the front door could not see that three FDA approvals had been published that day.
    """
    from medradar.radar import daily, pages

    payload = {
        "date": "2026-12-06", "generated_at": "x", "method": "m",
        "sources": [{"source": "news", "ok": True, "items": 10, "error": "", "date_aware": False}],
        "backfilled": False, "run_date": "2026-12-06",
        "counts": {"items": 12, "linked_to_register": 3, "with_archive_reading": 3, "repeats": 0},
        "items": [
            {"kind": "merger", "importance": 4, "title": "Labcorp buys Mako assets",
             "summary": "Labcorp收购Mako部分资产",
             "sources": [{"name": "MedTech Dive", "url": "https://x/1"}],
             "published_raw": "d", "also_reported_by": []},
            {"kind": "approval", "importance": 5, "title": "Abbott LAA occluder approved",
             "summary": "雅培封堵器获批",
             "sources": [{"name": "MedTech Dive", "url": "https://x/2"}],
             "published_raw": "d", "also_reported_by": []},
        ],
    }
    original_dates, original_load = daily.available_dates, daily.load
    daily.available_dates = lambda root=None: ["2026-12-06"]
    daily.load = lambda date, root=None: payload
    try:
        html = pages._landing_daily()
    finally:
        daily.available_dates, daily.load = original_dates, original_load

    assert "昨天发生了什么" in html
    assert "Abbott LAA occluder approved" in html
    assert "Labcorp buys Mako assets" in html
    # Round 370: the founder's ranking list is ordered, so the merger leads even though the approval scores higher.
    assert html.index("Labcorp") < html.index("Abbott LAA"), (
        "a merger outranks an approval regardless of the model's importance")
    assert "/daily" in html


def test_no_brief_means_no_empty_card():
    from medradar.radar import daily, pages

    original = daily.available_dates
    daily.available_dates = lambda root=None: []
    try:
        assert pages._landing_daily() == ""
    finally:
        daily.available_dates = original


def test_the_front_page_orders_by_kind_before_importance():
    """Founder ranking rule: 「优先呈现大型并购、关键技术授权、新型医疗器械审批、重大临床结果和重要监管变化」.

    That is an **ordered** list, so a merger outranks an approval even when the model scores the approval higher.
    Measured 2026-12-06 on the live bundle: sorting by importance first put two 4/5 approvals above a 3/5 merger.
    """
    from medradar.radar import daily, pages

    def item(kind, importance, title):
        return {"kind": kind, "importance": importance, "title": title, "summary": "",
                "sources": [{"name": "S", "url": "u"}], "published_raw": "d", "also_reported_by": []}

    payload = {
        "date": "2026-12-06", "generated_at": "x", "method": "m", "sources": [],
        "backfilled": False, "run_date": "2026-12-06",
        "counts": {"items": 5, "linked_to_register": 0, "with_archive_reading": 0, "repeats": 0},
        "items": [
            item("approval", 5, "APPROVAL-HIGH"),
            item("merger", 1, "MERGER-LOW"),
            item("regulatory", 5, "REGULATORY-HIGH"),
            item("other", 5, "OTHER-HIGH"),
        ],
    }
    od, ol = daily.available_dates, daily.load
    daily.available_dates = lambda root=None: ["2026-12-06"]
    daily.load = lambda date, root=None: payload
    try:
        html = pages._landing_daily(limit=5)
    finally:
        daily.available_dates, daily.load = od, ol

    assert html.index("MERGER-LOW") < html.index("APPROVAL-HIGH"), "a merger outranks an approval"
    assert html.index("APPROVAL-HIGH") < html.index("REGULATORY-HIGH")
    assert html.index("REGULATORY-HIGH") < html.index("OTHER-HIGH"), "other always last"


def test_importance_breaks_ties_within_a_kind():
    from medradar.radar import daily, pages

    def item(importance, title):
        return {"kind": "approval", "importance": importance, "title": title, "summary": "",
                "sources": [{"name": "S", "url": "u"}], "published_raw": "d", "also_reported_by": []}

    payload = {"date": "2026-12-06", "generated_at": "x", "method": "m", "sources": [],
               "backfilled": False, "run_date": "2026-12-06",
               "counts": {"items": 2, "linked_to_register": 0, "with_archive_reading": 0, "repeats": 0},
               "items": [item(2, "LOW"), item(5, "HIGH")]}
    od, ol = daily.available_dates, daily.load
    daily.available_dates = lambda root=None: ["2026-12-06"]
    daily.load = lambda date, root=None: payload
    try:
        html = pages._landing_daily(limit=5)
    finally:
        daily.available_dates, daily.load = od, ol
    assert html.index("HIGH") < html.index("LOW")


def test_the_front_page_carries_the_judgement_with_the_headline():
    """Round 378. The front page had the title, the summary and the score, and not the analysis.

    The founder's reader is the one who opens / with ten minutes - the judgement is the part that makes a list
    readable in that time, so it has to travel with the headline rather than live one click away.
    """
    from medradar.radar import daily, pages

    payload = {
        "date": "2026-12-06", "generated_at": "x", "method": "m", "sources": [],
        "backfilled": False, "run_date": "2026-12-06",
        "counts": {"items": 1, "linked_to_register": 0, "with_archive_reading": 0, "repeats": 0},
        "items": [{"kind": "merger", "importance": 4, "title": "T", "summary": "S",
                    "analysis": "A-REASON", "unknown": "U-GAP",
                    "sources": [{"name": "S", "url": "https://x"}],
                    "published_raw": "d", "also_reported_by": []}],
    }
    od, ol = daily.available_dates, daily.load
    daily.available_dates = lambda root=None: ["2026-12-06"]
    daily.load = lambda date, root=None: payload
    try:
        html = pages._landing_daily()
    finally:
        daily.available_dates, daily.load = od, ol

    assert "分析判断" in html and "A-REASON" in html
    assert "还不知道的" in html and "U-GAP" in html


def test_the_front_page_omits_a_judgement_it_does_not_have():
    from medradar.radar import daily, pages

    payload = {"date": "2026-12-06", "generated_at": "x", "method": "m", "sources": [],
               "backfilled": False, "run_date": "2026-12-06",
               "counts": {"items": 1, "linked_to_register": 0, "with_archive_reading": 0, "repeats": 0},
               "items": [{"kind": "merger", "importance": 4, "title": "T", "summary": "S",
                           "sources": [{"name": "S", "url": "https://x"}],
                           "published_raw": "d", "also_reported_by": []}]}
    od, ol = daily.available_dates, daily.load
    daily.available_dates = lambda root=None: ["2026-12-06"]
    daily.load = lambda date, root=None: payload
    try:
        html = pages._landing_daily()
    finally:
        daily.available_dates, daily.load = od, ol
    assert "分析判断" not in html
    assert "还不知道的" not in html
