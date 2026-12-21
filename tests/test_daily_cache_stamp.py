"""Daily brief cache keys carry content stamps and use a longer TTL."""
from __future__ import annotations

import os


def test_daily_brief_stamp_changes_with_mtime(tmp_path, monkeypatch):
    from medradar.radar import daily, pages

    monkeypatch.setattr(daily, "daily_dir", lambda root=None: tmp_path)
    f = tmp_path / "2026-12-21.json"
    f.write_text("{}", encoding="utf-8")
    os.utime(f, (1700000001, 1700000001))
    s1 = pages._daily_brief_stamp("2026-12-21")
    assert s1 == "2026-12-21:1700000001"
    f.write_text('{"x": 1}', encoding="utf-8")
    os.utime(f, (1700000099, 1700000099))
    s2 = pages._daily_brief_stamp("2026-12-21")
    assert s2 == "2026-12-21:1700000099" and s2 != s1
    assert pages._daily_brief_stamp("2026-12-25") == "2026-12-25:missing"
    assert pages._daily_brief_stamp("latest") == pages._daily_brief_stamp()
    assert pages.DAILY_PAGE_TTL >= 900
