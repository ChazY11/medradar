"""PROMETHEUS Round 48: device research detail links back to the device research filter."""
from __future__ import annotations

from medradar.radar.research_experience import render_report


def test_device_research_detail_links_to_device_filter():
    html = render_report({"subject": "K123456", "title": "Device", "sections": [], "generated_at": "2026-12-17"})
    assert 'href="/research?kind=device"' in html
    assert 'href="/research">研究目录</a>' in html
