"""R43: 研究记录详情页给一个「在设备页看这台器械」的链接.

生产 /research/K263333 的站内链接里没有 /device：读完整份记录，读者要回查询框重新输入提交号。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, ".")
from medradar.radar.research import PRESENT, Section, ResearchRecord, ensure_research_tables, save_report  # noqa: E402
from medradar.radar.research_pages import detail_body  # noqa: E402


def test_the_record_links_to_its_device_page(tmp_path):
    path = tmp_path / "radar.db"
    ensure_research_tables(path)
    save_report(path, ResearchRecord(subject="K263333", title="K263333 研究记录", sections=[
        Section("identity", "身份", PRESENT, ["x"], []),
    ]))
    body = detail_body(path, "K263333")
    assert body is not None
    assert 'href="/device?q=K263333"' in body
    assert "在设备页看这台器械" in body
