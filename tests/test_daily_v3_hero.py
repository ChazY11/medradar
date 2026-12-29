"""PHASE III Round 46: Daily Intelligence 3.0 briefing cover (.dv3-hero).

The cover is additive: it reads the same payload and _score helpers as the list, states the day verdict first,
shows four readings, the top three fresh rows and the intelligence-layer chips. These tests pin the verdict
branches, the readings, the ranking/anchor links, the mobile CSS hook, and that the cover renders before the list.
"""
from __future__ import annotations

import sys

sys.path.insert(0, ".")
from medradar.radar import daily, theme  # noqa: E402


def _item(title, importance, *, fresh=True, kind="product_recall", event_id="ev_abc123456789", published="2026-12-29T01:00:00+00:00"):
    row = {"kind": kind, "title": title, "summary": "s", "importance": importance,
           "sources": [{"name": "FDA", "url": "https://example.test/" + event_id}],
           "published_raw": published, "also_reported_by": [], "url": "https://example.test/a", "event_id": event_id}
    if not fresh:
        row["repeat_of"] = "2026-12-20"
    return row


def _page(items, date="2026-12-29", sources=None):
    payload = {"date": date, "generated_at": "x", "method": "m", "sources": sources or [], "backfilled": False, "run_date": date,
               "counts": {"items": len(items), "linked_to_register": 0, "with_archive_reading": 0, "repeats": sum(1 for i in items if i.get("repeat_of"))},
               "items": items}
    return daily.page(date, payload, dates=[date], today=date)


def test_cover_verdict_readings_and_ranking_for_a_day_with_fresh_important_news():
    old = _item("Old important recall", 5, fresh=False, event_id="ev_old123456789")
    low = _item("Routine clearance", 2, kind="clearance", event_id="ev_low123456789", published="2026-12-29T03:00:00+00:00")
    a = _item("Recall A", 5, event_id="ev_abc123456789")
    b = _item("Recall B", 4, event_id="ev_def987654321")
    html = _page([low, old, b, a])
    assert '<section class="dv3-hero" id="daily-v3"' in html
    assert "MEDRADAR DAILY · 3.0" in html
    assert "今天有 2 条重要新事" in html
    assert "全天采集 4 条；4 分及以上的重要变化 3 条，其中 1 条是往期也报过的" in html
    # four readings: total / fresh / important / repeats
    for label in ("全天采集", "其中新收", "重要（≥4 分）", "其中往期"):
        assert label in html
    assert '<div class="dv3-kpi"><b>4</b><span>全天采集</span></div>' in html
    assert '<div class="dv3-kpi"><b>3</b><span>其中新收</span></div>' in html  # low + Recall A + Recall B
    assert '<div class="dv3-kpi dv3-hot"><b>3</b><span>重要（≥4 分）</span></div>' in html
    assert '<div class="dv3-kpi"><b>1</b><span>其中往期</span></div>' in html


def test_cover_focus_lists_only_fresh_rows_highest_score_first_with_anchors():
    old = _item("Old important recall", 5, fresh=False, event_id="ev_old123456789")
    low = _item("Routine clearance", 2, kind="clearance", event_id="ev_low123456789")
    a = _item("Recall A", 5, event_id="ev_abc123456789")
    b = _item("Recall B", 4, event_id="ev_def987654321")
    html = _page([low, old, b, a])
    focus = html[html.index('<div class="dv3-focus">'):html.index("</section>", html.index('<div class="dv3-focus">'))]
    assert "今日先看 · 新收条目按重要度" in focus
    assert "Old important recall" not in focus  # repeats do not take the fastest route
    assert focus.index("Recall A") < focus.index("Recall B") < focus.index("Routine clearance")
    assert 'href="#eev_abc1234"' in focus and 'href="#eev_def9876"' in focus  # event_id[:10], same anchor as _item
    assert "重要度 5/5" in focus and "重要度 4/5" in focus and "重要度 2/5" in focus
    assert focus.count("<li>") == 3


def test_cover_quiet_day_verdicts_and_no_focus_when_everything_is_a_repeat():
    only_repeats = _page([_item("Old A", 5, fresh=False), _item("Old B", 3, fresh=False, event_id="ev_old223456789")])
    assert "今天没有新事" in only_repeats
    assert '<div class="dv3-focus">' not in only_repeats
    mixed = _page([_item("Old important", 5, fresh=False), _item("Routine new", 1, event_id="ev_new123456789")])
    assert "今天没有重要的新事" in mixed
    assert "Routine new" in mixed
    routine = _page([_item("Routine new", 1, event_id="ev_new123456789")])
    assert "今天以常规更新为主" in routine
    empty = _page([])
    assert "这一天没有采到条目" in empty
    assert '<div class="dv3-focus">' not in empty


def test_cover_chips_layers_and_renders_between_title_and_list():
    html = _page([_item("Recall A", 5, event_id="ev_abc123456789")])
    for label, href in (("完整事件库", "/event-library"), ("编号追踪", "/event-library/trace"),
                        ("我的雷达", "#my-radar-root"), ("近 7 天", "/daily/window?days=7"), ("近 30 天", "/daily/window?days=30")):
        assert f'<a class="dv3-chip" href="{href}">{label}</a>' in html
    assert html.index('<h1>每日情报') < html.index('id="daily-v3"') < html.index('id="daily-list"')
    # scoped CSS is in the deployed theme, including the phone layout and print rule
    assert ".dv3-hero{" in theme.CSS and ".dv3-kpis{display:grid;grid-template-columns:repeat(4" in theme.CSS
    assert "@media (max-width:760px)" in theme.CSS and ".dv3-focus li{flex-wrap:wrap;min-width:0}" in theme.CSS
    assert "@media print{.dv3-hero{box-shadow:none;break-inside:avoid}}" in theme.CSS
    # mobile overflow guard: chips/sub must shrink inside the 390px column (measured in Chrome headless, 2026-12-29)
    assert ".dv3-top>div{min-width:0;max-width:100%}" in theme.CSS
    assert ".dv3-chips{width:100%;max-width:100%;justify-content:flex-start}" in theme.CSS


def test_v3_scope_class_and_list_card_css_are_scoped_to_the_daily_reading_column():
    html = _page([_item("Recall A", 5, event_id="ev_abc123456789")])
    assert '<div class="reading daily-v3">' in html
    assert '<div class="reading">' not in html
    css = theme.CSS
    assert ".reading.daily-v3 .daily-item{background:var(--card);border:1px solid var(--line);border-left:4px solid var(--line-strong);border-radius:12px" in css
    assert ".reading.daily-v3 .daily-item.daily-hot{border-left-color:var(--accent)}" in css
    assert ".reading.daily-v3 .daily-item.daily-repeat{opacity:1;background:var(--card-soft)}" in css
    assert ".reading.daily-v3 .daily-item .daily-kind{display:inline-block" in css
    assert ".reading.daily-v3 .daily-item .daily-judgement{background:var(--bg-soft)" in css
    assert ".reading.daily-v3 .daily-item{padding:12px 13px 11px;border-radius:10px;margin-bottom:11px}" in css
    assert "@media print{.reading.daily-v3 .daily-item{box-shadow:none;break-inside:avoid}}" in css


def test_v3_filter_bar_is_a_themed_control_surface_scoped_to_daily():
    css = theme.CSS
    assert ".reading.daily-v3 .daily-filter{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:10px 12px;box-shadow:var(--shadow);gap:8px}" in css
    assert '.reading.daily-v3 .daily-filter button[aria-pressed="true"]{font-weight:700;box-shadow:inset 0 0 0 1px var(--accent)}' in css
    assert '.reading.daily-v3 .daily-filter-tools input[type="search"],.reading.daily-v3 .daily-filter-tools select{border-radius:999px;background:var(--bg-soft);border-color:var(--line)}' in css
    assert ".reading.daily-v3 .daily-filter-count{background:var(--accent-soft);color:var(--accent-ink);font-weight:700;border-radius:999px;padding:2px 10px}" in css
    assert ".reading.daily-v3 details.editor-notes>summary{font-weight:600;color:var(--fg-soft)}" in css


def test_v3_themes_the_always_visible_personalised_control_surface():
    css = theme.CSS
    assert ".reading.daily-v3 .mr-root{display:block;background:var(--card);border:1px solid var(--line);border-radius:13px;padding:12px 14px;margin:14px 0 12px;box-shadow:var(--shadow)}" in css
    assert ".reading.daily-v3 .mr-root .mr-tabs{display:inline-flex;gap:4px;padding:4px;background:var(--bg-soft);border:1px solid var(--line);border-radius:11px;max-width:100%}" in css
    assert '.reading.daily-v3 .mr-root .mr-tabs .mr-btn[aria-pressed="true"]' in css
    assert '.reading.daily-v3 .mr-root .mr-searchbar input[type="search"],.reading.daily-v3 .mr-root .mr-searchbar select{border-radius:999px;background:var(--bg-soft);border-color:var(--line);color:var(--fg)}' in css
    assert "@media (max-width:760px){.reading.daily-v3 .mr-root{padding:10px 11px;border-radius:11px}}" in css


def test_daily_card_shows_official_identifier_chip_when_present():
    recalled = dict(_item("FDA 召回：Mindray BeneVision", 4, kind="product_recall", event_id="ev_recall123456"),
                    identifier="recall:Z-0739-2027")
    html = _page([recalled])
    assert '<div class="daily-tags"><p class="daily-kind">' in html
    assert '<span class="daily-id" title="官方编号 recall:Z-0739-2027">编号 Z-0739-2027</span>' in html
    # Items without an identifier keep the plain kind paragraph; no empty chip / wrapper is invented.
    plain = _page([_item("Recall without identifier", 5, event_id="ev_plain123456")])
    assert 'class="daily-id"' not in plain and 'class="daily-tags"' not in plain
    # Other identifier kinds (SEC accession, filing UUID, title-like strings) must not become chips on every row.
    for other in ("sec:1225748384", "806d8f77-10dd-4e05-bfa7-20aa71335b43", "時代天使：關於某項交易的公告"):
        page = _page([dict(_item("Other item", 3, event_id="ev_other123456"), identifier=other)])
        assert 'class="daily-id"' not in page and 'class="daily-tags"' not in page, other
    css = theme.CSS
    assert ".reading.daily-v3 .daily-item .daily-tags{display:flex;flex-wrap:wrap;align-items:center;gap:6px;margin:0 0 8px}" in css
    assert ".reading.daily-v3 .daily-item .daily-id{display:inline-block;padding:2px 10px;border-radius:999px;border:1px solid var(--line);background:var(--bg-soft);color:var(--fg-soft);font-family:var(--mono);font-size:.74rem;font-weight:700;line-height:1.6;letter-spacing:.01em;white-space:nowrap}" in css
    assert "@media (max-width:760px){.reading.daily-v3 .daily-item .daily-id{white-space:normal;overflow-wrap:anywhere}}" in css


def test_v3_appendix_wraps_collection_and_coverage_cards_with_unified_frame():
    html = _page([_item("Recall A", 5, event_id="ev_abc123456789")])
    assert '<div class="daily-v3-appendix">' in html
    # both cards live inside the appendix wrapper, before the deep-report link
    start = html.index('<div class="daily-v3-appendix">')
    end = html.index('深度报道与并购分析', start)
    appendix = html[start:end]
    assert "监测范围" in appendix and "这一天的采集状态" in appendix
    css = theme.CSS
    assert ".daily-v3-appendix{max-width:var(--measure);margin:22px auto 0;display:grid;gap:14px}" in css
    assert ".daily-v3-appendix>section.card{margin:0;border:1px solid var(--line);border-radius:13px;background:var(--card);padding:16px 18px;box-shadow:var(--shadow)}" in css
    assert ".daily-v3-appendix>section.card h2{margin:0 0 8px;padding:0;border:0;font-size:1rem;line-height:1.35;letter-spacing:.01em;color:var(--fg)}" in css
    assert ".daily-v3-appendix table.grid th,.daily-v3-appendix table.grid td{padding:7px 9px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}" in css
    assert "@media (max-width:760px){.daily-v3-appendix{max-width:none;margin-top:16px;gap:11px}.daily-v3-appendix>section.card{padding:12px 13px;border-radius:11px}}" in css
    assert "@media print{.daily-v3-appendix>section.card{box-shadow:none;break-inside:avoid}}" in css


def test_v3_appendix_source_table_overrides_the_global_grid_class():
    # The site-wide `.grid` helper is a six-column CSS grid. A <table class="grid">
    # inherited display:grid and collapsed into a one-character-wide column on
    # production (visible Chrome walkthrough, 2026-12-30). The appendix table
    # must opt back into native table layout.
    css = theme.CSS
    assert ".grid{display:grid;grid-template-columns:repeat(6,1fr);gap:12px;margin:0 0 10px}" in css
    rule = ".daily-v3-appendix table.grid{display:table;width:100%;border-collapse:collapse;font-size:.86rem;margin:0;gap:0;grid-template-columns:none}"
    assert rule in css
    html = _page([_item("Recall A", 5, event_id="ev_abc123456789")], sources=[
        {"source": "openfda_recall", "ok": True, "items": 51, "newest": "2026-12-22"},
    ])
    appendix = html[html.index('<div class="daily-v3-appendix">'):html.index('深度报道与并购分析')]
    assert '<table class="grid"><thead><tr><th>源</th><th>状态</th><th>结果</th></tr></thead>' in appendix
    assert "51 条" in appendix and "最新 <b>2026-12-22</b>" in appendix


def test_cover_marks_truncated_long_titles_with_an_ellipsis():
    long_title = "FDA 召回：" + "Very long wire title about a monitoring system " * 4
    html = _page([_item(long_title, 5, event_id="ev_long123456789")])
    focus = html[html.index('<div class="dv3-focus">'):html.index("</section>", html.index('<div class="dv3-focus">'))]
    assert focus.count("…</a>") == 1
    assert "Very long wire title about a monitoring sy…</a>" in focus
    assert long_title not in focus  # the full 190+ char wire title is not dumped into the cover
