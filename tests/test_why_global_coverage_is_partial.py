r"""The criterion says 「全球」; the brief reads the United States and Hong Kong. This records why.

Round 475. Every number here is a `curl` from the box on 2026-12-08, not a guess:

    source             URL                                                    HTTP
    PMDA English       pmda.go.jp/english/review-services/reviews/0002.html    200
    EMA medicines      ema.europa.eu/en/medicines                              200
    NMPA               nmpa.gov.cn/xxgk/ggtg/index.html                        412
    cninfo             cninfo.com.cn/new/disclosure/stock                      500
    EUDAMED API        ec.europa.eu/tools/eudamed/api/devices                  429

Both 200s have **no feed**: `ema.europa.eu/en/rss.xml` is 404 and `pmda.go.jp/rss/index.xml` is 404. PMDA's page is
12,928 characters with 15 occurrences of `Device` and no parseable approval list.

So the finding is not 「not started」 - it is **three routes, each needing a human decision**, and the strategy file now
says so. The failure this guards against is the one the file opens with: adding a source that returns 200 and then
claiming coverage grew, when the page would silently return zero rows the day the layout changes.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STRATEGY = ROOT / "docs" / "DATA_STRATEGY.md"


def test_the_strategy_records_why_global_coverage_is_partial():
    text = STRATEGY.read_text(encoding="utf-8")
    assert "## 2c." in text
    for measured in ("412", "429", "500", "404"):
        assert measured in text, measured


def test_it_names_all_three_routes():
    """A finding with no decision attached is a complaint, not a record."""
    text = STRATEGY.read_text(encoding="utf-8")
    assert "HTML 抓取" in text
    assert "key" in text
    assert "等" in text


def test_the_table_row_points_at_the_measurement():
    text = STRATEGY.read_text(encoding="utf-8")
    assert "§2c" in text


def test_it_forbids_claiming_coverage_from_a_200():
    text = STRATEGY.read_text(encoding="utf-8")
    assert "不要因为加了一个源有 200 响应就宣称覆盖扩大" in text


def test_the_page_already_states_what_it_cannot_see():
    """The measured half of the promise: `_coverage_note` names the missing regulators."""
    daily = (ROOT / "medradar" / "radar" / "daily.py").read_text(encoding="utf-8")
    note = daily[daily.index("def _coverage_note("):]
    note = note[:note.index("\ndef ")]
    assert "欧盟" in note and "日本" in note and "中国大陆" in note


def test_a_feed_that_carries_the_wrong_subject_is_recorded():
    """Round 479. MHRA returns a working 20-entry Atom and **0** of them are about devices.

    A source with a feed is not a source with the right subject. Adding this one would not widen coverage - it would
    put a dozen medicines-defect notices into a medical-device brief every day.
    """
    text = STRATEGY.read_text(encoding="utf-8")
    assert "MHRA" in text
    assert "20 条" in text and "0 条" in text
    assert "药品" in text


def test_recalls_are_absent_for_timeliness_not_access():
    """Round 499. Measured 2026-12-08: the recall endpoint answers, and its newest event_date_posted is 2026-12-02.

    Six days old cannot be 「昨天发生了什么」. The data is already used per company in the archive block, so what is
    missing is timeliness, not access - and the note says which field to query, because event_date returns a 404 that
    reads like 「no recalls」.
    """
    text = STRATEGY.read_text(encoding="utf-8")
    assert "2d 召回为什么没有单独一路" in text
    assert "2026-12-02" in text
    assert "event_date_posted" in text
    assert "404 No matches found" in text
