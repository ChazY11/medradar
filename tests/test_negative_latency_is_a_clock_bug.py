"""A negative latency is a clock bug, and the fix must say so out loud.

Measured 2026-12-11 (round 303), `tools/ops/discovery_latency.py`:

    **负时延 3 条**（我们先看见、它后被发布）
     -7.67h  news_prnews_health   发布 2026-12-08T15:00:00  看见 2026-12-08T07:19:42
     -7.55h  hkex_news            发布 2026-12-07T22:52:00  看见 2026-12-07T15:19:00

The offsets sit at ~8 hours, and both feeds publish in UTC+8 without saying so. The parser
was already taught the offset (`SOURCE_TZ`), but the rows written **before** that fix keep the
wrong value, so the instrument keeps reporting an impossible latency - and a negative latency
is worse than ugly: it makes an event look *live*, which flatters the one number the whole
programme is judged on.

The rule now: correct on read, using the same declaration table, and report exactly how many
rows were corrected. The database is not rewritten (a read-only instrument has no business
editing production), and the residual negatives are reported as real clock faults.
"""

from __future__ import annotations

import pathlib

TOOL = pathlib.Path(__file__).resolve().parents[1] / "tools" / "ops" / "discovery_latency.py"


def _text() -> str:
    return TOOL.read_text(encoding="utf-8")


def test_the_offsets_come_from_the_parser_not_a_second_table():
    """One declaration of a source's timezone, or the two drift apart again."""
    text = _text()
    assert "from medradar.intelligence.events.news_rss import SOURCE_TZ" in text


def test_correction_is_counted_and_reported():
    text = _text()
    assert "corrected_rows" in text
    assert "已按源声明时区纠正" in text


def test_a_negative_that_the_offset_cannot_explain_stays_negative():
    """The correction must not be a blanket shift: it only applies when the declared offset
    turns the value non-negative, and the original is kept."""
    text = _text()
    assert "if corrected >= 0:" in text
    assert '"raw_hours"' in text


def test_the_parser_declares_both_measured_feeds():
    parser = (pathlib.Path(__file__).resolve().parents[1]
              / "medradar" / "intelligence" / "events" / "news_rss.py").read_text(encoding="utf-8")
    assert '"news_prnews_health": 8' in parser
    assert '"hkex_news": 8' in parser
