r"""The filter must not remove the sentence that explains what it removed.

Round 454. Measured 2026-12-08 by diffing every number-bearing sentence between the two renders:

    全量             「Boston Scientific 一天之内 2 条重要变化——波科将外周栓塞弹簧圈出售给 Merit Medical；
                       波士顿科学 IVL 导管 Seismiq 4CE 获 FDA 批准（其中 1 条是新的）」
    ?only=important   0 occurrences of 「一天之内」

The FDA approval is a repeat, so the filter folded it away - and with one Boston Scientific row left, the cluster's
「≥2 items」 rule no longer fired. **The filter removed the second half of the story and the sentence that joined the
two halves**, which is the single most valuable editorial output on the page: 「分开读是两条新闻，一起读是一次布局」.

Root cause is one dimension, not one bug. Every sentence on this page was written when the row list was the whole
brief; the filter added a second list, and each sentence has to be told which one it describes:

* the **day** (`_day_items`, captured before filtering) - the important count, the company cluster;
* the **view** (`items`, after filtering) - the rows, the hidden count, the folded sentence.

Both lists now exist by name, so the next sentence added has a question to answer rather than a default to inherit.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import daily  # noqa: E402


def _item(index: int, importance: int, repeat: str | None = None, name: str = "BOSTON SCIENTIFIC"):
    return {"event_id": "e%d" % index, "kind": "merger", "importance": importance, "repeat_of": repeat,
            "title": "标题 %d" % index, "summary": "", "entity_name": name}


def _payload():
    return {"date": "2026-12-08", "counts": {"items": 5, "linked_to_register": 4, "repeats": 1}, "sources": [],
            "items": [_item(0, 4), _item(1, 4, "2026-12-01"), _item(2, 2, None, "OTHER CO"),
                      _item(3, 2, None, "THIRD CO"), _item(4, 2, None, "FOURTH CO")]}


def _text(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()


def test_the_cluster_survives_the_filter():
    """The measured regression: one repeat folded away, and the sentence that joined the two moves vanished."""
    full = _text(daily.page("2026-12-08", _payload(), dates=["2026-12-08"]))
    filtered = _text(daily.page("2026-12-08", _payload(), dates=["2026-12-08"], only="important"))
    assert "一天之内" in full
    assert "一天之内" in filtered


def test_the_day_is_captured_before_the_filter():
    source = (ROOT / "medradar" / "radar" / "daily.py").read_text(encoding="utf-8")
    assert "_day_items = list(items)" in source
    capture = source.index("_day_items = list(items)")
    filter_start = source.index('if only == "important" and items:')
    assert capture < filter_start, "the day must be captured before the view narrows it"
    assert "_company_cluster_note(_day_items)" in source


def test_only_the_rows_come_from_the_view():
    """The two questions are now distinguishable by name, not by remembering which list was narrowed."""
    source = (ROOT / "medradar" / "radar" / "daily.py").read_text(encoding="utf-8")
    assert "_company_cluster_note(_day_items)" in source
    assert "_important_note(items, folded=len(folded), date=date)" in source
