r"""Twelve links in a nowrap scroller are not a mobile navigation.

Round 385, 20-round page-performance block, mobile round one. Founder's words: 「手机端体验挺差的，最顶部的那些太密集了」.

Measured 2026-12-07 before this change:

    nav links                  12
    mobile CSS                 nav{overflow-x:auto; flex-wrap:nowrap}
    target width at 390 px     about 32 px  (44 px is the floor for a thumb)
    links off-screen           9, behind a scrollbar nobody knew was there

**The fix is `<details>`, not a script.** Three intelligence surfaces - 每日情报, 深度报道, 行业之声, the ones the
acceptance criterion depends on - stay visible; the other nine go behind a native disclosure. It opens with the
keyboard, it works with JavaScript blocked, and it costs no bytes of script.

Desktop is untouched by construction: `.nav-more{display:contents}` flattens the wrapper and `.nav-more-list
{display:contents}` flattens its children, so the wide layout renders the same one row it always did.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import pages  # noqa: E402


def _layout() -> str:
    return pages.layout(title="t", body="b")


def _nav() -> str:
    return re.search(r"<nav>(.*?)</nav>", _layout(), re.S).group(1)


def _css() -> str:
    """The stylesheet, read from where it now lives.

    Round 392 moved it out of the page body into `/static/app.css` so a browser fetches it once instead of on every
    page; the rules are unchanged, so these assertions are unchanged, only the accessor is.
    """
    assert "<style" not in _layout(), "the stylesheet should no longer be inlined"
    from medradar.radar.pages import CSS
    return CSS


def test_three_links_stay_visible_and_the_rest_are_folded():
    nav = _nav()
    head, _, tail = nav.partition("<details")
    # Round 509: 行业之声 left the nav on founder instruction - the block carried no event a reader could act on,
    # so the visible surface count went 3 -> 2. The disclosure itself is unchanged.
    # SHOWCASE-001 (Founder directive): five primary surfaces. 首页 / 每日情报 / 研究中心 /
    # 产品与企业 stay visible; 研究记录、深度报道 等进入「更多」disclosure.
    assert len(re.findall(r"<a ", head)) == 4, "primary navigation stays out of the disclosure"
    assert len(re.findall(r"<a ", tail)) == 10
    assert 'href="/library"' in head
    assert 'href="/research"' in tail


def test_the_visible_ones_are_the_intelligence_surfaces():
    """Round 509, founder instruction: 「首页行业之声换成别的吧，说实话这方面真的没有什么信息」.

    The nav is the front page's own list of what this product offers. A slot labelled 行业之声 kept pushing opinion
    posts that carry no event; it came out. /voices still answers for anyone who asks.
    """
    nav = _nav()
    head = nav.partition("<details")[0]
    for label in ("首页", "每日情报", "研究中心", "产品与企业"):
        assert label in head, label
    assert "行业之声" not in head


def test_the_disclosure_needs_no_script():
    """A browser with scripts blocked must still collapse and expand it."""
    layout = _layout()
    assert "<details" in layout and "<summary" in layout
    assert "<script" not in layout


def test_the_mobile_scroller_is_gone():
    css = _css()
    mobile = css[css.index("nav{margin-left:0;width:100%;"):]
    assert "overflow-x:auto" not in mobile.split("}")[0], "the horizontal scroller is what hid nine links"


def test_every_mobile_target_is_at_least_44_pixels_tall():
    css = _css()
    assert "min-height:44px" in css
    # Both the links and the toggle carry it; a toggle smaller than its targets is the same mistake.
    assert css.count("min-height:44px") >= 2


def test_desktop_is_flattened_back_to_its_original_row():
    """`display:contents` is what makes the wide layout byte-for-byte the same nav it was before."""
    css = _css()
    assert ".nav-more{display:contents}" in css
    assert ".nav-more-list{display:contents}" in css
    assert ".nav-more>summary{display:none}" in css


def test_the_open_state_wraps_instead_of_scrolling():
    """A panel that scrolls hides things twice over."""
    css = _css()
    assert ".nav-more[open] .nav-more-list{display:flex}" in css
    assert "flex-wrap:wrap" in css
