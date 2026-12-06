"""The ten group hubs existed and nothing linked to them.

Round 280. Measured on the live landing page 2026-12-05:

    bytes: 17,983
    group names appearing: 美敦力 no · 强生 no · 波士顿科学 no · 捷迈邦美 no · 史赛克 no
                           碧迪 no · 雅培 no · 西门子医疗 no · 百特 no · GE 医疗 no
    hrefs pointing at a group: (none)

So the only way to reach a group was to guess that typing 「强生」 into the company box resolves to a group
rather than to one of its twenty-one legal entities. That is the round-70 dead end one level up: the page
existed, was correct, and nothing said so.

The landing page now carries a 「前十大美国医械」 card with all ten as chips. The link goes through
`/company?q=<key>` rather than a `/group` route, because round 66 measured that a `/group` route never
registered on the live app (`404`) while `/company` answered `200` nine lines below it in the same function.

Rendered locally after the change: 10 of 10 names present, 10 group hrefs.
"""

from __future__ import annotations

import re
import sys
from urllib.parse import quote
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import groups  # noqa: E402
from medradar.radar.pages import landing  # noqa: E402


def _html() -> str:
    return landing(stats={}, examples=[("Medtronic", "/device?query=Medtronic")])


def _text() -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", _html()))


def test_the_landing_page_names_all_ten_groups():
    text = _text()
    missing = [g.label for g in groups.GROUPS if g.label not in text]
    assert missing == [], missing


def test_each_name_is_a_link_to_its_hub():
    html = _html()
    for group in groups.GROUPS:
        # the href is percent-encoded by `quote()`; the test has to use the same function, or it is
        # asserting a string the page has no reason to produce
        assert 'href="/company?q=%s"' % quote(group.key) in html, group.key


def test_the_card_explains_that_the_group_is_a_name_family():
    """「名称族」 rather than 法定集团 - the same caveat every group page carries."""
    text = _text()
    assert "前十大美国医械" in text
    assert "名称族" in text
    assert "不是法定集团" in text


def test_the_landing_page_still_renders_without_the_block():
    """The block is wrapped in a try: a landing page one card short beats a 500."""
    source = (ROOT / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")
    assert "top_ten = \"\"" in source
    assert "{top_ten}" in source


def test_no_dead_group_route_is_offered():
    """Round 66 measured `/group` returning 404 on the live app; the landing page must not promise it."""
    html = _html()
    assert 'href="/group' not in html
