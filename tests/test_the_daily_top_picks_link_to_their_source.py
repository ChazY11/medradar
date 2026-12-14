"""R46: 「今天最值得读的」那几行给原文链接（此前是纯文字，点不了）."""
from __future__ import annotations

import sys

sys.path.insert(0, ".")
from medradar.radar import daily  # noqa: E402


def _page(items):
    date = "2026-12-14"
    payload = {"date": date, "generated_at": "x", "method": "m", "sources": [],
               "backfilled": False, "run_date": date,
               "counts": {"items": len(items), "linked_to_register": 0,
                          "with_archive_reading": 0, "repeats": len(items)},
               "items": items}
    return daily.page(date, payload, dates=[date], today=date)


def _item(url):
    return {"kind": "regulatory", "title": "MHRA：safe use of insulin pumps",
            "summary": "s", "importance": 4, "repeat_of": "e1",
            "sources": [{"name": "S", "url": "u"}],
            "published_raw": "2026-12-13T00:00:00+00:00", "also_reported_by": [],
            "url": url}


def test_the_top_pick_headline_links_to_the_source_article():
    html = _page([_item("https://example.test/article")])
    assert "今天最值得读" in html
    assert 'href="https://example.test/article"' in html


def test_a_javascript_scheme_in_the_top_pick_stays_unlinked():
    html = _page([_item("javascript:alert(3)")])
    assert 'href="javascript:' not in html
