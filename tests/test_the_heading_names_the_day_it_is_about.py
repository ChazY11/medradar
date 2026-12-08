r"""A heading that names a day must name the day the block is about.

Round 517. Measured 2026-12-09 on the live front page, three sentences in a row:

    今天是 2026-12-09（周三），下面的简报就是今天的。
    昨天发生了什么 · 每日情报
    2026-12-09 这一天：35 条，其中 16 条能挂到已建档的企业上

Today, yesterday, today. The heading was written when the brief was always the previous day's file; once a brief can be
generated on its own date — which the 07:03 timer does — 「昨天」 is simply wrong, and the reader is told two different
things about the same block.

Founder criterion is about 「昨天…发生了哪些重要变化」, so 昨天 still has to be available: it is the word for a file one
day old. It is not the word for every file.

Measured after the change, on three files:

    2026-12-09 (today)      → 这一天发生了什么 · 每日情报
    2026-12-08 (yesterday)  → 昨天发生了什么 · 每日情报
    2026-12-06 (3 days)     → 3 天前的这一天 · 每日情报
"""

from __future__ import annotations

import re
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import daily, pages  # noqa: E402


def _heading_for(monkeypatch, day: str) -> str:
    payload = {"date": day, "counts": {"items": 3, "linked_to_register": 1},
               "items": [{"title": "T", "summary": "S", "kind": "merger", "importance": 4},
                         {"title": "U", "summary": "S2", "kind": "merger", "importance": 4},
                         {"title": "V", "summary": "S3", "kind": "merger", "importance": 4}]}
    monkeypatch.setattr(daily, "available_dates", lambda root=None: [day])
    monkeypatch.setattr(daily, "load", lambda which, root=None: payload if which == day else None)
    html = pages._landing_daily()
    found = re.search(r"<h2>([^<]+)</h2>", html)
    return found.group(1) if found else ""


def test_todays_brief_does_not_say_yesterday(monkeypatch):
    assert _heading_for(monkeypatch, date.today().isoformat()) == "这一天发生了什么 · 每日情报"


def test_yesterdays_brief_still_says_yesterday(monkeypatch):
    """The founder's criterion is about yesterday, so that word has to exist for the file it fits."""
    day = (date.today() - timedelta(days=1)).isoformat()
    assert _heading_for(monkeypatch, day) == "昨天发生了什么 · 每日情报"


def test_an_older_file_counts_the_days(monkeypatch):
    day = (date.today() - timedelta(days=3)).isoformat()
    assert _heading_for(monkeypatch, day) == "3 天前的这一天 · 每日情报"


def test_an_unparseable_date_is_not_guessed(monkeypatch):
    """A date that cannot be compared gets named, not described."""
    assert "not-a-date" in _heading_for(monkeypatch, "not-a-date")


def test_the_heading_is_no_longer_a_constant():
    source = (ROOT / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")
    assert "<h2>昨天发生了什么 · 每日情报</h2>" not in source
    assert "_heading = " in source
