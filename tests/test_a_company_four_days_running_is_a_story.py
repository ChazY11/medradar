r"""A company four days running is the story; one day's page cannot say it.

Round 440. Measured 2026-12-08 across four briefs:

    ABBOTT               7 rows on 4 days, every one of them 4/5
    BOSTON SCIENTIFIC    4 rows on 3 days, including a 5/5
    MICROBOT MEDICAL     3 rows on 3 days

A reader of a single day's brief saw none of that. Each day's page was an island, so the one thing an intelligence desk
exists to notice - **a company that keeps moving** - was invisible, and the founder's deliverable 「用户能持续追踪一项
重大企业事件」 had no mechanism behind it.

`_recent_history` reads the previous week's brief files; `_recent_line` says so on the row. Two things were measured
and corrected while building it:

1. **Count days, not rows.** Abbott had seven rows across four briefs. 「四天里四次」 is honest; 「七次」 would read as
   seven separate events when several were one story filed twice.
2. **Compute once per page, not once per row.** The first version called `_recent_history` from `_item`, which runs
   per row - a 35-item page would have read 245 brief files to answer the same question 35 times.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import daily  # noqa: E402


def _text(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()


def test_an_entity_on_several_days_gets_the_line():
    out = _text(daily._recent_line({"entity_name": "ABBOTT"}, {"ABBOTT": ["2026-12-07", "2026-12-06"]}))
    assert "2 份简报" in out
    assert "持续变化" in out


def test_one_earlier_day_is_not_a_pattern():
    assert daily._recent_line({"entity_name": "X"}, {"X": ["2026-12-07"]}) == ""


def test_no_history_means_no_line():
    assert daily._recent_line({"entity_name": "Y"}, {}) == ""
    assert daily._recent_line({}, {"Y": ["a", "b"]}) == ""


def test_duplicate_rows_on_one_day_count_once():
    """The measured Abbott case: seven rows, four days. The sentence must say four."""
    out = _text(daily._recent_line({"entity_name": "ABBOTT"},
                                   {"ABBOTT": ["2026-12-07", "2026-12-07", "2026-12-06", "2026-12-06"]}))
    assert "2 份简报" in out
    assert "4" not in out.split("这份")[0]


def test_the_page_computes_it_once_and_passes_it_down():
    source = (ROOT / "medradar" / "radar" / "daily.py").read_text(encoding="utf-8")
    assert "_history = _recent_history(date, root)" in source
    assert "_item(i, date, _history, _shown_duns)" in source or "_item(i, date, _history)" in source
    # The row renderer must not do the reading itself.
    body = source[source.index("def _item("):]
    body = body[: body.index("\ndef ", 10)]
    assert "_recent_history(" not in body


def test_it_reads_history_rather_than_storing_it_on_the_item():
    """Founder rule: 数字不写死进文件，渲染时从库里读. A count in the JSON is stale by the next run."""
    source = (ROOT / "tools" / "daily_collect.py").read_text(encoding="utf-8")
    assert "_recent_history" not in source
