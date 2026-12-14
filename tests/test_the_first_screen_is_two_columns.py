"""Round 740: the founder decided the first screen is two columns. These tests hold the promises that make it usable.

Five claims, each one a way this page could fail a reader:

1. **The shell means something without JavaScript.** Headings, the search box and a sentence explaining the
   two columns are server-rendered; if the module script never runs, a reader still knows what they are
   looking at. (Crawler, disabled JS, script error - same outcome.)
2. **The two columns fail independently.** One endpoint down must not blank the other, so each column owns its
   slot and its error text.
3. **No external assets.** Measured policy for this site: zero external scripts.
4. **The window is printed.** "近 24 小时" next to the counts; a count without a window is a number about the
   wrong question.
5. **Nothing pretends to be data before it loads.** The initial state is a skeleton with `aria-busy`, and the
   empty state says "这段时间没有" rather than "没有变化".
"""
from __future__ import annotations

import re

from medradar.radar.front import first_screen


def _page() -> str:
    return first_screen(counters=[("设备注册", 5_200_000), ("事件", 1_938)])


def test_the_shell_is_served_without_javascript():
    page = _page()
    assert '<h1 id="front-title">今天，哪些变化值得<span class="front-nowrap">研发关注？</span></h1>' in page
    assert 'action="/search"' in page and 'name="q"' in page
    # The reading order and the two clocks are markup, not script output.
    assert "先读产品与企业变化" in page
    assert "各自取数、各自失败" in page


def test_the_two_columns_are_separate_slots_with_their_own_control():
    page = _page()
    assert 'data-col="papers"' in page and 'data-col="events"' in page
    assert page.count('aria-busy="true"') == 2, "each column starts busy and clears itself"
    assert 'aria-live="polite"' in page, "a screen reader must be told when a column fills"


def test_no_external_assets_are_loaded():
    page = _page()
    assert "<script src" not in page
    assert "//cdn." not in page and "https://" not in page.split("<script")[0]


def test_the_window_is_printed_beside_the_numbers():
    page = _page()
    assert "近 24 小时" in page
    assert "5,200,000" in page and "1,938" in page


def test_a_column_that_fails_says_so_in_place():
    page = _page()
    # The failure copy and the isolation promise exist in the module script.
    assert "这一栏没取到" in page
    assert "另一栏不受影响" in page


def test_the_empty_state_is_about_the_window_not_the_world():
    page = _page()
    assert "这段时间没有" in page
    assert "不是「这个方向没有变化」" in page


def test_the_two_columns_share_one_window_constant():
    """The query parameter and the printed label must come from the same number."""
    page = _page()
    assert "const DAYS = 1;" in page
    assert "days=${DAYS}" in page


def test_the_layout_stacks_on_a_narrow_screen_and_respects_reduced_motion():
    page = _page()
    assert "@media (max-width:900px){.twocol{grid-template-columns:1fr}}" in page
    assert "prefers-reduced-motion:reduce" in page


def test_the_search_box_is_not_lost_in_the_redesign():
    """The front door's one job: type something and get somewhere. The redesign must not remove it."""
    page = _page()
    form = re.search(r"<form[^>]*action=\"/search\"[^>]*>.*?</form>", page, re.S)
    assert form is not None
    assert 'type="search"' in form.group(0)
    assert "aria-label" in form.group(0)


def test_the_scripts_field_names_match_the_apis_they_call():
    """Measured against a real response: /feed returns source_url / source_published_at, not url / published_at.

    The first version invented the names and would have rendered rows with no link and no date - a column that
    looks populated and is useless. This test pins the contract on the field the API actually returns.
    """
    page = _page()
    assert 'it.source_url' in page
    assert 'it.source_published_at' in page
    assert 'it.first_observed_at' in page
    # Events come from /api/radar/events, whose item shape is url / date / label / source.
    assert 'it.url' in page and 'it.label' in page


def test_the_event_column_asks_for_the_right_window_and_prints_both_clocks():
    """Measured 2026-12-11: 16 events detected in 24 h, but only 3 whose world date fell in that window.

    A feed that says 近 24 小时 must mean "what we learned since yesterday"; when the world date differs it has to
    say which date it is showing - three procurement awards carry a 2027 contract start.
    """
    page = _page()
    assert "basis=detected" in page
    assert "date_in_future" in page
    assert "首次发现" in page
