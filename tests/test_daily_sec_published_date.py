import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("daily_collect_sec_date_under_test", ROOT / "tools" / "daily_collect.py")
daily = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(daily)

def test_sec_8k_published_date_is_normalized_to_iso_day(monkeypatch):
    xml = b'''<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>8-K - MEDTRONIC PLC (0001613103) (Filer)</title><link rel="alternate" href="https://www.sec.gov/example"/><updated>2026-12-17T16:25:08-05:00</updated></entry></feed>'''
    monkeypatch.setattr(daily, "_get", lambda url: (200, xml))
    items = daily.source_sec_8k(None)
    assert len(items) == 1
    assert items[0]["published_raw"] == "2026-12-17"
