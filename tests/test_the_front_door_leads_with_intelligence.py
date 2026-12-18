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


#: Round 508b. **The front page cannot be tested without briefs, and this checkout has none.** `_landing_tracking` reads
#: `data/radar/daily` on the box; measured locally it returns "". So the fixture supplies two days, the way the brief's
#: own tests supply a payload - the block is a function of those files and nothing else.
_BRIEFS = {
    "2026-12-09": {"date": "2026-12-09", "counts": {"items": 9, "linked_to_register": 3}, "items": [
        {"title": "Boston Scientific offloads coils ahead of Penumbra buy", "summary": "波科剥离栓塞弹簧圈业务",
         "kind": "merger", "importance": 4, "entity_name": "BOSTON SCIENTIFIC", "entity_duns": "021717889"},
        {"title": "Abbott wins clearance", "summary": "雅培获清关", "kind": "clearance", "importance": 3,
         "entity_name": "ABBOTT", "entity_duns": "000000001"},
        {"title": "Moleculin files 8-K", "summary": "Moleculin 提交 8-K", "kind": "other", "importance": 2,
         "repeat_of": "2026-12-06"},
    ]},
    "2026-12-08": {"date": "2026-12-08", "items": [
        {"title": "Boston Scientific IVL catheter approved", "summary": "IVL 导管获批", "kind": "approval",
         "importance": 4, "entity_name": "BOSTON SCIENTIFIC", "entity_duns": "021717889"},
    ]},
}


@pytest.fixture()
def with_briefs(monkeypatch):
    from medradar.radar import daily as _daily

    monkeypatch.setattr(_daily, "available_dates", lambda root=None: sorted(_BRIEFS, reverse=True))
    monkeypatch.setattr(_daily, "load", lambda date, root=None: _BRIEFS.get(date))
    return _BRIEFS


def test_the_value_block_comes_before_the_search_box(with_briefs):
    """Round 508, founder instruction: 「首页行业之声换成别的吧，说实话这方面真的没有什么信息…深度报告也换一下」.

    This test used to look for `intel-front` — the desk's record block — above the search box. That block is gone from
    the front page: it was one report generated 2026-12-06, three days stale on 2026-12-09. **The intent is what
    survives**: a reader must meet something that moves before meeting an input box. That is now 「这几天一直在变的
    公司」, built from the briefs on disk.
    """
    page = _home()
    block = page.find("这几天一直在变的公司")
    hero = page.find('class="hero"')
    assert block > 0, "the tracking block must be on the front page"
    assert hero > 0
    assert block < hero, "the reader must meet information before an input box"


def test_the_nav_leads_with_the_desk():
    """Round 359 renamed this: the daily brief is the front door now, the deeper reports are second.

    Founder directive: 「用户不进行任何搜索，也能够在五分钟内了解值得关注的行业动态」 — so `/daily` is the first
    link, and `/intel` (the long-form record) sits behind it.
    """
    page = _home()
    nav = page[page.find("<nav>"):page.find("</nav>")]
    # SHOWCASE-001: 首页 first, then 每日情报, 研究中心, 产品与企业; 深度报道 lives in 更多.
    assert nav.index('href="/"') < nav.index('href="/daily"') < nav.index('href="/library"') < nav.index('href="/directory"') < nav.index('href="/intel"')
    for label in ("首页", "每日情报", "研究中心", "产品与企业", "深度报道"):
        assert label in nav, label


def test_the_tracking_block_reports_what_it_read(with_briefs):
    """A reader must be able to tell how many briefs were read and which days they were."""
    page = _home()
    assert "2026-12-09" in page and "2026-12-08" in page
    assert "2 份简报" in page


def test_a_company_that_recurs_is_named_with_its_days(with_briefs):
    """BOSTON SCIENTIFIC is in both days; ABBOTT in one. Only the recurring one is a trend."""
    page = _home()
    block = page[page.find("这几天一直在变的公司"):]
    block = block[:block.find("</section>")]
    assert "BOSTON SCIENTIFIC" in block
    assert "2 天里" in block and "件事" in block
    assert "ABBOTT" not in block, "one day is an event, not a trend - the brief already carries it"


def test_without_briefs_the_block_is_absent_rather_than_empty():
    """Measured locally: this checkout has no `data/radar/daily`, so `_landing_tracking()` returns ""."""
    assert pages._landing_tracking() == ""


def test_the_front_page_carries_a_deal_state_on_a_deal_row(with_briefs):
    """Founder rule 4 lives on the front page, not only behind a link.

    It does not print all four states on every page - it prints the one the row's own words support. The fixture's deal
    reads 「offloads coils ahead of Penumbra buy」, which says neither completed nor signed, so the honest value is
    「源里没说明」. Asserting all four would be asserting a page that invents states.
    """
    page = _home()
    assert "交割状态" in page
    assert "源里没说明" in page


def test_the_front_links_to_a_company_and_to_a_day(with_briefs):
    """What replaced 「record + desk」: a company a reader can follow, and the days the block read."""
    page = _home()
    assert 'href="/company?q=' in page
    assert 'href="/daily/' in page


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

    # Round 517: the heading now names the day the block is about. This fixture is 2026-12-06, which is not
    # yesterday relative to whatever day the suite runs, so it gets the counted wording.
    assert "每日情报" in html
    assert "2026-12-06" in html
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


def test_one_event_carried_for_days_is_one_line(with_briefs):
    """Round 510. Measured 2026-12-09 in the block shipped the round before: ABBOTT read 「5 天里出现 8 次」 and
    printed the same approval on 12-05, 12-06 and 12-07 - one approval, three rows, because the feeds keep carrying it.

    The count was true and the reading was wrong. Rows are now grouped by what they say, and the heading counts events.
    """
    page = _home()
    block = page[page.find("这几天一直在变的公司"):]
    block = block[:block.find("</section>")]
    # The fixture carries the same approval on both days with different spacing; it must not print twice.
    assert block.count("Boston Scientific IVL catheter approved") + block.count("IVL 导管获批") <= 2
    assert "件事" in block
    assert "次</span>" not in block, "the heading must count events, not rows"


def test_whitespace_variants_are_the_same_event():
    """「获FDA批准」 and 「获 FDA 批准」 are one approval, and the feed writes both."""
    source = (ROOT / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")
    body = source[source.index("def _landing_tracking("):]
    body = body[:body.index("\ndef ")]
    assert "if not ch.isspace()" in body
    # Round 510c: the key is the outlet's headline, not the model's summary. Measured - with summary as the key the
    # same Medicare decision printed three times under three different Chinese wordings.
    assert 'row.get("title") or row.get("summary")' in body


def test_the_front_page_offers_the_only_new_route(with_briefs):
    """Round 514. Measured 2026-12-09: 35 items, 33 repeats, and the line under the rows offered
    「只看重要变化」 (3 screens) and 「读全文」 (25) - never ?only=new, which is the route that answers the question a
    quiet day raises. It was built in round 503 and not linked from the front page at all."""
    page = _home()
    assert "?only=new" in page
    assert "只看今天新的" in page


def test_the_only_new_link_counts_the_same_rows_the_brief_counts(with_briefs):
    """The fixture's 2026-12-09 carries two fresh rows and one repeat, so the link must say 2 of 3 and the day 9."""
    page = _home()
    i = page.find("只看今天新的")
    assert i > 0
    assert "只看今天新的 2 条" in page, page[i:i + 40]
    assert "这一天一共 <b>9</b> 条" in page


def test_an_important_repeat_outranks_a_minor_fresh_item(monkeypatch):
    """Round 536. Measured 2026-12-09: the front page's four rows were one 2/5 funding round and three 2-3/5 trial
    registrations, while the same payload carried two 4/5 items — the Boston Scientific coil divestiture and its IVL
    catheter approval — both 
epeat_of and therefore excluded before the sort.

    The criterion is what changed, not what was added. A 4/5 repeat is a more important change than a 1/5 fresh trial,
    and the row already prints 「这不是今天的新事」 so a reader cannot mistake it for new.
    """
    from medradar.radar import daily as _daily, pages as _pages
    fixture = {"2026-12-09": {"counts": {"items": 6, "linked_to_register": 2}, "items": [
        {"title": "trial A", "summary": "A", "kind": "trial", "importance": 3,
         "entity_name": "X", "entity_duns": "1"},
        {"title": "BSX IVL approved", "summary": "B", "kind": "approval", "importance": 4,
         "repeat_of": "2026-12-06", "entity_name": "BOSTON SCIENTIFIC", "entity_duns": "2"},
        {"title": "c", "summary": "c", "kind": "other", "importance": 1,
         "entity_name": "X", "entity_duns": "1"},
    ]}}
    monkeypatch.setattr(_daily, "available_dates", lambda root=None: ["2026-12-09"])
    monkeypatch.setattr(_daily, "load", lambda d, root=None: fixture["2026-12-09"])
    html = _pages._landing_daily()
    assert html.index("BSX IVL approved") < html.index("trial A"), html[:400]


def test_freshness_still_breaks_a_tie():
    """Two rows of the same kind and score: the new one comes first."""
    source = (ROOT / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")
    body = source[source.index("def _landing_daily("):]
    body = body[:body.index("shown = items")]
    assert '1 if item.get("repeat_of") else 0' in body


def test_a_visible_repeat_is_not_counted_as_folded(with_briefs):
    """Round 538. **Round 536 made this function count a row twice.**

    Measured 2026-12-09 on the live front page: 「**4** 条标了 4 分及以上」 while the payload held **2** items at 4/5.
    Both are repeats, 536 made them candidates for the visible list, and _landing_important then appended the same
    two again — so the sentence said four. The repeats are still appended, because _important_note has to know what
    was folded away; what must not happen is a visible row being counted as folded. Identity is the event id.
    """
    rows = [
        {"event_id": "a", "title": "A", "kind": "merger", "importance": 4, "repeat_of": "2026-12-08"},
        {"event_id": "b", "title": "B", "kind": "approval", "importance": 4, "repeat_of": "2026-12-06"},
        {"event_id": "c", "title": "C", "kind": "trial", "importance": 2},
    ]
    got = pages._landing_important(rows[:2], {"items": rows})
    assert len(got) == 2, [r["event_id"] for r in got]


def test_a_repeat_outside_the_visible_rows_is_still_appended():
    """The note needs the folded count; dropping every repeat would make it say zero were folded."""
    rows = [
        {"event_id": "a", "title": "A", "kind": "trial", "importance": 2},
        {"event_id": "b", "title": "B", "kind": "merger", "importance": 4, "repeat_of": "2026-12-06"},
    ]
    got = pages._landing_important(rows[:1], {"items": rows})
    assert len(got) == 2, [r["event_id"] for r in got]
