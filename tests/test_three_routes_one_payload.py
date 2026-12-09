r"""Three routes over one payload must not disagree about it.

Round 539. Rounds 536-538 changed the front page's ordering, the `only=important` filter and the count that feeds the
front page's summary sentence. Each change was verified on its own; this file verifies them **together**, because the
defects those rounds found were all one route disagreeing with another:

    536  the front page hid the week's two 4/5 changes because they repeated
    537  `?only=important` filtered nothing when every important item was a repeat
    538  the front page counted 4 where the payload held 2 — 536 handed the counter rows it had already counted

Measured 2026-12-09 after the three fixes, against the live JSON:

    payload       33 total · 15 fresh · 2 at >=4 · 13 linked to a register entity
    /             33 / 13 / 2
    only=important  2 rows  (equals the 2 items at >=4)
    only=new       15 rows, and says 「15 条是新的」
    unfiltered     33 rows

A number on a page is a claim about the payload; when two pages claim differently, at least one is wrong and the
reader cannot tell which.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import daily, pages  # noqa: E402

#: A payload where every important item is a repeat — the shape that broke rounds 537 and 538.
_PAYLOAD = {
    "date": "2026-12-09", "counts": {"items": 6, "linked_to_register": 2},
    "items": [
        {"event_id": "a", "title": "BSX divests", "summary": "剥离", "kind": "merger", "importance": 4,
         "repeat_of": "2026-12-08", "published_raw": "2026-12-08", "entity_duns": "2"},
        {"event_id": "b", "title": "BSX IVL approved", "summary": "获批", "kind": "approval", "importance": 4,
         "repeat_of": "2026-12-06", "published_raw": "2026-12-08", "entity_duns": "2"},
        {"event_id": "c", "title": "trial A", "summary": "A", "kind": "trial", "importance": 3,
         "published_raw": "2026-12-09", "entity_duns": "1"},
        {"event_id": "d", "title": "trial B", "summary": "B", "kind": "trial", "importance": 2,
         "published_raw": "2026-12-09", "entity_duns": "1"},
        {"event_id": "e", "title": "funding", "summary": "E", "kind": "clinical", "importance": 2,
         "published_raw": "2026-12-09"},
        {"event_id": "f", "title": "roundup", "summary": "F", "kind": "other", "importance": 1,
         "published_raw": "2026-12-09"},
    ],
}


@pytest.fixture()
def wired(monkeypatch):
    monkeypatch.setattr(daily, "available_dates", lambda root=None: ["2026-12-09"])
    monkeypatch.setattr(daily, "load", lambda date, root=None: _PAYLOAD)
    monkeypatch.setattr(daily, "_recent_history", lambda date, root=None: {})
    return _PAYLOAD


def _rows(html: str) -> int:
    return html.count('class="daily-item')


def test_the_unfiltered_page_shows_every_row(wired):
    assert _rows(daily.page("2026-12-09", _PAYLOAD, dates=["2026-12-09"])) == 6


def test_only_important_equals_the_number_at_the_threshold(wired):
    """537: this used to return every row when all the important ones were repeats."""
    threshold = daily._IMPORTANT_AT
    expected = sum(1 for row in _PAYLOAD["items"] if int(row.get("importance") or 0) >= threshold)
    html = daily.page("2026-12-09", _PAYLOAD, dates=["2026-12-09"], only="important")
    assert _rows(html) == expected, (_rows(html), expected)


def test_only_new_equals_the_number_of_fresh_rows(wired):
    expected = sum(1 for row in _PAYLOAD["items"] if not row.get("repeat_of"))
    html = daily.page("2026-12-09", _PAYLOAD, dates=["2026-12-09"], only="new")
    assert _rows(html) == expected
    assert f"今天 <b>{expected}</b> 条是新的" in html


def test_the_front_page_sentence_agrees_with_the_payload(wired):
    """538: the sentence said 4 while the payload held 2, because a visible row was counted as folded."""
    html = pages._landing_daily()
    threshold = daily._IMPORTANT_AT
    expected = sum(1 for row in _PAYLOAD["items"] if int(row.get("importance") or 0) >= threshold)
    found = re.search(r"<b>(\d+)</b> 条标了", html)
    assert found, html[:300]
    assert int(found.group(1)) == expected, (found.group(1), expected)


def test_the_front_page_leads_with_the_most_important_kind(wired):
    """536: a 4/5 repeat must not sit below a 1/5 fresh row."""
    html = pages._landing_daily()
    assert html.index("BSX divests") < html.index("trial A")


def test_every_row_appears_at_most_once_per_page(wired):
    """The 538 defect reproduced as a duplication: a row both visible and folded is printed once, not twice."""
    html = pages._landing_daily()
    for title in ("BSX divests", "BSX IVL approved", "trial A"):
        assert html.count(title) == 1, (title, html.count(title))
