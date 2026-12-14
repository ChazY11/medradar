"""R45: /daily 上的「号最大 K…」做成设备页链接（整页原本没有一个 /device 链接）."""
from __future__ import annotations

import sys

sys.path.insert(0, ".")
from medradar.radar import daily  # noqa: E402


def _item():
    return {"event_id": "abc", "kind": "merger", "title": "X", "summary": "",
            "entity_name": "Microport Orthopedics Inc.",
            "entity_duns": "079118736",
            "entity_context": {"devices": 23810, "codes": 30, "name": "Microport Orthopedics Inc.",
                               "premarket_rows": 14, "premarket_max": "K894334",
                               "trials": 26, "recalls": 0}}


def test_the_largest_clearance_number_links_to_the_device_page():
    out = daily._archive_block(_item())
    assert 'href="/device?q=K894334"' in out
    assert "号最大" in out


def test_the_company_link_is_url_quoted():
    out = daily._archive_block(_item())
    assert 'href="/company?q=Microport%20Orthopedics%20Inc."' in out
