"""Public labels for research event details and library source types."""
from __future__ import annotations

from medradar.radar import library_pages as lp
from medradar.radar import research_pages as rp


def test_event_research_public_text_and_links_are_user_readable():
    text = rp._public_research_text("[investment] news_id=12460476 · A（subject）→ B（target）")
    assert "[投资]" in text and "[investment]" not in text
    assert "新闻编号 12460476" in text and "news_id=" not in text
    assert "（主体）" in text and "（对象）" in text
    assert "(subject)" not in text and "(target)" not in text
    link = rp._link_event_refs("见 ev_0123456789abcdef01234567")
    assert 'href="/intel/ev_0123456789abcdef01234567"' in link
    assert "相关事件" in link and ">ev_" not in link


def test_research_detail_title_uses_real_title_not_event_id(tmp_path):
    from medradar.radar.research import PRESENT, ResearchRecord, Section, ensure_research_tables, save_report

    ledger = tmp_path / "radar.db"
    ensure_research_tables(ledger)
    subject = "ev_0123456789abcdef01234567"
    rec = ResearchRecord(subject=subject, title="测试事件标题",
                         sections=[Section("event", "事件事实", PRESENT, ["事实"], [])])
    save_report(ledger, rec, kind="event", generated_at="2026-12-21T00:00:00+00:00")
    title = rp.detail_title(ledger, subject)
    assert title.startswith("测试事件标题")
    assert "ev_" not in title


def test_library_source_type_codes_display_in_chinese():
    assert lp._source_kind_label("vendor_technical") == "厂商技术资料"
    assert lp._source_kind_label("fda_510k") == "FDA 510(k) 注册"
    html = lp._source_table([{"title": "示例文件", "url": "https://example.org/x",
                              "source_type": "vendor_release", "publisher": "ACME"}])
    assert "厂商发布" in html and "vendor_release" not in html
    assert 'href="https://example.org/x"' in html
