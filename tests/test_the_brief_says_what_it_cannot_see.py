r"""The lane table says what ran. It never said what this brief does not look at.

Round 448. Measured 2026-12-08: the brief reads **five** lanes - 行业媒体, 港交所披露易, SEC 申报, FDA 清关,
临床试验注册 - and neither `/daily` nor `/sources` stated that.

`/sources` does have a 「知道什么、不知道什么」 block, but it describes the **database's** limits: which product codes
were swept, which assignees' patents were fetched. Not the brief's coverage. So a reader who sees 「35 条」 had no way
to know that:

* Europe, Japan and mainland China have no lane at all;
* PMA approvals, recalls and new registrations are not read;
* and openFDA's device family - 510(k), pma, registrationlisting, udi, recall - is **one upstream**, measured as
  `2026-11-30 · 2026-11-30 · 2026-11-30 · 2026-12-01 · 2026-12-05`.

That last point is why the note names the family rather than the lanes: listing them separately would suggest five
independent recoveries when there is one publisher and one date.

The page's whole discipline is that 「我们没看见」 and 「没发生」 are different statements. Silence about a whole
region is the largest possible version of that error, and it was the only one still unstated.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import daily  # noqa: E402


def _payload(*keys):
    return {"sources": [{"source": k} for k in (keys or ("news", "hkex", "filing", "clearance", "trial"))]}


def _text(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()


def test_it_names_the_lanes_and_counts_them_from_the_payload():
    out = _text(daily._coverage_note(_payload()))
    assert "5" in out
    assert "行业媒体" in out
    assert "临床试验注册" in out


def test_it_names_the_regions_this_brief_cannot_see():
    out = _text(daily._coverage_note(_payload()))
    for region in ("欧盟", "日本", "中国大陆"):
        assert region in out


def test_it_names_the_fda_products_this_brief_does_not_read():
    out = _text(daily._coverage_note(_payload()))
    for product in ("PMA", "召回", "产品注册"):
        assert product in out


def test_it_says_absence_is_not_evidence():
    """The sentence this page is built on: 「上面没有的东西，不代表那里没发生事」."""
    out = _text(daily._coverage_note(_payload()))
    assert "不代表那里没发生事" in out


def test_it_points_at_the_page_that_covers_the_database_limits():
    """Two different subjects - the brief's lanes and the store's holes - and the reader should reach both."""
    assert "/sources" in daily._coverage_note(_payload())


def test_an_empty_payload_says_nothing():
    assert daily._coverage_note({}) == ""
    assert daily._coverage_note({"sources": []}) == ""


def test_daily_prints_it():
    source = (ROOT / "medradar" / "radar" / "daily.py").read_text(encoding="utf-8")
    assert "+ _coverage_note(payload)" in source


def test_the_sixth_source_is_named_not_counted():
    """Round 494. Measured: the sentence said 「共 5 路」 and the page printed a sixth block right below it.

    Voices are authors' own RSS - opinion, not reporting - so folding them into the wire count would overstate it.
    They are named separately instead, and said to be outside the count.
    """
    source = (ROOT / "medradar" / "radar" / "daily.py").read_text(encoding="utf-8")
    note = source[source.index("def _coverage_note("):]
    note = note[:note.index("\ndef ")]
    assert "_voices_block" in note, "the count must know the voices block exists"
    assert "不计入上面那几路" in note
    assert "观点，不是新闻事实" in note
