"""Ten pages that each link home are ten dead ends in a star; linking each other makes them a set.

Round 281. Measured on the rendered group page: the breadcrumb read 「查询 › 美敦力」 and pointed at `/`, and
there was **no link to the other nine**. Moving from 美敦力 to 强生 meant going back to the landing page and
finding the card again - which works, and is not navigation.

Two exits added:

    breadcrumb  查询 › 前十大美国医械 › 美敦力        (the middle crumb goes to `/#top-ten`)
    foot        同一个十家里的另外九家：强生 波士顿科学 … GE 医疗

**A bug was introduced and caught while writing this.** The `+ _siblings` insert matched the first
`回到查询` in the function - the one inside `if not data.get("available")` - which sits *before* `_siblings`
is assigned, so the early-return branch would have raised `NameError` for any group the register does not
hold. Both branches are now rendered in the tests: the normal one shows nine chips, the unavailable one shows
none and does not raise.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import groups  # noqa: E402
from medradar.radar.pages import group_page  # noqa: E402


def _render(label: str = "美敦力", key: str = "美敦力", available: bool = True) -> str:
    group = SimpleNamespace(label=label, english="x", note="", key=key, ir_url="")
    return group_page(data={
        "group": group, "available": available,
        "entities": [{"name": "M", "devices": 1}], "queries": [], "timeline": [],
        "devices": 1, "studies": 0, "reported": 0, "complete_keys": 0, "clearances": 0,
        "clearance_coverage": {}, "failures": {"total": 0},
        "patents": {"held": 0, "sample": 980}, "pma": {"numbers": 0, "available": True, "latest": []},
    })


def _text(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


def test_the_breadcrumb_points_at_the_list_not_just_home():
    html = _render()
    assert '/#top-ten' in html
    text = _text(html)
    assert "查询 › 前十大美国医械 › 美敦力" in text


def test_the_other_nine_are_linked():
    from urllib.parse import quote

    html = _render()
    others = [g for g in groups.GROUPS if g.key != "美敦力"]
    assert len(others) == 9
    for group in others:
        assert 'href="/company?q=%s"' % quote(group.key) in html, group.key


def test_the_page_does_not_link_to_itself():
    from urllib.parse import quote

    html = _render()
    assert 'href="/company?q=%s"' % quote("美敦力") not in html


def test_the_unavailable_branch_does_not_reference_the_sibling_row():
    """`_siblings` is assigned after the early return; using it there was a NameError waiting."""
    html = _render(available=False)
    assert "另外九家" not in html
    assert "回到查询" in html


def test_the_sibling_row_survives_a_group_with_no_key():
    """`getattr(group, "key", None)` - a group object without one keeps all ten chips."""
    html = _render(key="")
    assert _text(html).count("另外九家") == 1
