"""PROMETHEUS Round 24: /intel/<event_id> shows a link to its research record when one exists."""
from __future__ import annotations

from medradar.radar.intel import event_page

EVENT = {
    "id": "ev_0123456789abcdef01234567",
    "headline": "Acme Medical recall of Device X",
    "kind": "safety_event",
    "region": "US",
    "one_line": "Acme Medical recalled Device X.",
    "discovered_at": "2026-12-17T00:00:00+00:00",
    "importance": {"band": "high", "score": 0.6},
    "novelty": "",
    "facts": [],
    "entities": [],
    "unknowns": [],
    "monitor": [],
    "analysis": [],
    "primary_evidence": [],
}


def _render(**kwargs):
    return event_page(EVENT, layout=lambda title, body, active="": body,
                      crumbs=lambda items: "", **kwargs)


def test_event_page_links_research_record_when_passed():
    html = _render(research_href="/research/ev_0123456789abcdef01234567")
    assert '<a href="/research/ev_0123456789abcdef01234567">查看研究记录 →</a>' in html
    assert "查看研究记录" not in _render()
