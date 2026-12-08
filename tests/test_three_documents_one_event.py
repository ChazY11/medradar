r"""Three filings about one event is one row with three documents, not one outlet printed three times.

Round 501. Measured 2026-12-09 on `/daily/2026-12-09`, the row for 歸創通橋's acquisition:

    原文  港交所披露易 · 港交所披露易 · 港交所披露易
    同一事件另由 港交所披露易、港交所披露易 报道。

The `sources` array held three HKEX documents - `…/2026/1208/2026120801402_c.pdf`, `…/2026/1207/2026120701814_c.pdf`
and `…/2026/1207/2026120701806_c.pdf` — three separate filings about the same event, merged into one row by
`event_key`. **Merging them is right**: a reader wants one row, not three. Printing the outlet's name once per document
is not, and `also_reported_by` carried the same name twice for the same reason.

Found by reading the page, not the code: the JSON was correct and the deduplication was correct. Only the labels were
unusable.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import daily  # noqa: E402

THREE = {
    "kind": "merger",
    "title": "歸創通橋：有關建議進一步收購目標公司股權之須予披露交易",
    "summary": "",
    "sources": [
        {"name": "港交所披露易", "url": "https://www1.hkexnews.hk/listedco/listconews/sehk/2026/1208/a_c.pdf"},
        {"name": "港交所披露易", "url": "https://www1.hkexnews.hk/listedco/listconews/sehk/2026/1207/b_c.pdf"},
        {"name": "港交所披露易", "url": "https://www1.hkexnews.hk/listedco/listconews/sehk/2026/1207/c_c.pdf"},
    ],
    "also_reported_by": ["港交所披露易", "港交所披露易"],
}


def _render(item: dict) -> str:
    return daily._item(item, "2026-12-09", {}, set())


def test_three_documents_of_one_outlet_are_numbered():
    html = _render(THREE)
    assert "（1/3）" in html
    assert "（2/3）" in html
    assert "（3/3）" in html


def test_all_three_links_survive():
    """Merging the filings must not drop the evidence - three PDFs, three anchors."""
    html = _render(THREE)
    for suffix in ("a_c.pdf", "b_c.pdf", "c_c.pdf"):
        assert suffix in html


def test_a_single_source_is_not_numbered():
    item = dict(THREE, sources=[{"name": "MedTech Dive", "url": "https://x/y"}], also_reported_by=[])
    html = _render(item)
    assert "（1/1）" not in html
    assert "MedTech Dive" in html


def test_the_secondary_line_names_the_outlet_once():
    html = _render(THREE)
    tail = html.split("同一事件另由")[1].split("报道")[0]
    assert tail.count("港交所披露易") == 1


def test_two_different_outlets_are_each_named_once():
    item = dict(THREE,
                sources=[{"name": "A", "url": "https://x/1"}, {"name": "B", "url": "https://x/2"}],
                also_reported_by=["A", "B"])
    html = _render(item)
    assert "（1/" not in html
    tail = html.split("同一事件另由")[1].split("报道")[0]
    assert "A" in tail and "B" in tail


def test_a_repeat_with_several_documents_says_so():
    """Round 502. Measured 2026-12-09: 33 of 35 rows were repeats, and the 4/5 HK deal carried three filings while
    the page said only 「这不是今天的新事」 - a reader who stopped there never learned a 12-08 filing had arrived.
    """
    item = dict(THREE, repeat_of="2026-12-06")
    html = _render(item)
    assert "这不是今天的新事" in html
    assert "这次带了" in html and ">3<" in html


def test_a_repeat_with_one_document_stays_quiet():
    item = dict(THREE, repeat_of="2026-12-06",
                sources=[{"name": "X", "url": "https://a/1"}], also_reported_by=[])
    html = _render(item)
    assert "这不是今天的新事" in html
    assert "这次带了" not in html
