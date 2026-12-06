r"""A reader following the deal can see the sequence, and where 「done」 stops and 「expected」 begins.

Founder success criterion: 用户能够持续追踪一项重大企业事件. The first record listed four transactions as facts with
statuses; what it did not give was **order** - which step preceded which, and which of the later steps had not happened.

Measured on the rendered page 2026-12-06: 8 rows, **6 marked ● 已发生 and 2 marked ○ 预计**.

    2026-01-15  ●  宣布收购 Penumbra 100% 股权                        仅公告
    2026-01-27  ●  Nalu Medical 交割完成                              已完成
    2026-03-16  ●  Penumbra 收到 FTC Second Request                    已签约 · 未交割
    2026-05-06  ●  Penumbra 股东批准收购                               已签约 · 未交割
    2026-08-24  ●  新光维（Scivita Medical）交割完成                    已完成
    2026-09-11  ●  江苏霆升（TingSN）签约                              已签约 · 未交割
    2026-Q4     ○  霆升预计交割                                        已签约 · 未交割
    2027 年初    ○  Penumbra 预计完成                                  已签约 · 未交割

**Two marks, not one, and the note on the page says why**: 「前六行是文件里写明已经发生的事，后两行是文件里写明的
预计——预计不是事实，本页把它们分开列」. A filing's `expected to close during the fourth quarter of 2026` is not a
closing, and a timeline that renders both with the same dot erases the one distinction the founder put first.

**Every row comes from the same 10-Q.** No row is inferred from a media report, and the two expected rows carry the
filing's own wording so a reader can check that it says 「expected」 and not 「completed」.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import intel  # noqa: E402

EVENTS = ROOT / "medradar" / "radar" / "intel" / "events.json"


def _event() -> dict:
    return json.loads(EVENTS.read_text(encoding="utf-8"))["events"][0]


def test_the_timeline_has_both_states():
    rows = _event()["timeline"]
    states = [row["state"] for row in rows]
    assert "happened" in states and "expected" in states
    assert states.count("happened") == 6, states
    assert states.count("expected") == 2, states


def test_the_two_marks_are_different_in_the_rendered_page():
    """● for what the filing states as done, ○ for what it states as pending.

    Counts the `class="…"` attribute rather than the bare class name: the stylesheet also mentions both names, so a
    substring count over the whole document reports seven of each and proves nothing.
    """
    events, _ = intel.load_events()
    page = intel.event_page(events[0])
    assert 'class="intel-tl-done"' in page
    assert 'class="intel-tl-expected"' in page
    assert page.count('class="intel-tl-done"') == 6
    assert page.count('class="intel-tl-expected"') == 2


def test_every_row_carries_a_status_from_the_allowed_set():
    allowed = {"COMPLETED", "SIGNED_NOT_CLOSED", "ANNOUNCED_ONLY", "MIXED"}
    for row in _event()["timeline"]:
        assert row["status"] in allowed, row


def test_the_expected_rows_quote_the_filing():
    """A reader must be able to see the source said 「expected」, not 「completed」."""
    rows = [r for r in _event()["timeline"] if r["state"] == "expected"]
    assert rows
    text = " ".join(r["note"] for r in rows)
    assert "expected to close" in text


def test_the_tingsn_signing_says_it_is_not_a_closing():
    row = next(r for r in _event()["timeline"] if "霆升" in r["label"] and r["state"] == "happened")
    assert "不是交割" in row["note"]


def test_the_timeline_note_separates_the_two_states():
    note = _event()["timeline_note"]
    assert "预计不是事实" in note
    assert "分开列" in note


def test_the_timeline_is_ordered():
    dates = [row["date"] for row in _event()["timeline"]]
    happened = [d for d in dates if "Q" not in d and "年初" not in d]
    assert happened == sorted(happened), happened


def test_the_section_renders_before_the_judgements():
    """Sequence first, interpretation second - the same rule the record's own lede states."""
    events, _ = intel.load_events()
    page = intel.event_page(events[0])
    assert page.index("事件时间线") < page.index("判断")
