import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("daily_collect_medtech_date_under_test", ROOT / "tools" / "daily_collect.py")
daily = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(daily)

def test_medtech_rss_date_is_normalized_to_iso_day(monkeypatch):
    xml = b'<rss><channel><item><title>Test headline</title><link>https://example.test/a</link><description>Body</description><pubDate>Mon, 14 Dec 2026 11:34:29 -0500</pubDate></item></channel></rss>'
    monkeypatch.setattr(daily, "_get", lambda url: (200, xml))
    monkeypatch.setattr(daily, "_body_figures", lambda url: "")
    items = daily.source_medtech_dive()
    assert len(items) == 1
    assert items[0]["published_raw"] == "2026-12-14"
