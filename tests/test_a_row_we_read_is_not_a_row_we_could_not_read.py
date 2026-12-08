r"""A row whose body has been read is not a row we could not read.

Round 465. The last mile of a five-round thread. After the collector began reading 8-K bodies, the Microbot row in
the brief JSON carried:

    summary: Microbot 签3000万美元场内发行协议
    unknown: 未说明资金投向与消耗速度
    importance: 2

- a real filing with one open question. The page rendered **none of it**, because `_is_hollow` asked only whether the
model had said it did not know something, and 「未说明资金投向」 is such a sentence. The row was folded into

    另外 3 家器械公司提交了 8-K，但只公告了「重大事项」。SEC 的提要里没有正文，所以这些条目没有可判断的内容
    ——不是它们不重要，是我们现在还读不到它们说了什么。

which was **no longer true of it**. Measured 2026-12-08: 「3000万美元」 appeared nowhere on `/daily/2026-12-08`.

So `_is_hollow` now also requires the row to still *say* it is a bare form - its title must carry 「（重大事项）」.
A row with its own reading is rendered, and its `unknown` appears beside it as the gap it is, which is the whole point
of having written the gap down.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import daily  # noqa: E402


def _item(**extra):
    base = {"event_id": "e1", "source_kind": "filing", "kind": "other", "importance": 1,
            "title": "X 提交 8-K（重大事项）", "summary": "", "unknown": "未披露重大事项的具体内容"}
    base.update(extra)
    return base


def test_a_row_with_its_own_reading_is_rendered():
    """The measured case: a 3000万美元 summary that the page never showed."""
    assert not daily._is_hollow(_item(title="Microbot 签3000万美元场内发行协议",
                                      unknown="未说明资金投向与消耗速度", importance=2))


def test_a_bare_form_row_is_still_folded():
    assert daily._is_hollow(_item())


def test_a_high_importance_row_was_never_hollow():
    assert not daily._is_hollow(_item(importance=4))


def test_a_row_with_no_gap_word_was_never_hollow():
    assert not daily._is_hollow(_item(unknown=""))


def test_the_reading_survives_to_the_rendered_page():
    """The summary and the gap both belong on the page once the body has been read."""
    item = _item(event_id="abc1234567", title="Microbot 签3000万美元场内发行协议",
                 summary="读自 8-K 原文：$30,000,000", unknown="未说明资金投向", importance=2)
    html = daily._item(item, "2026-12-08")
    assert "3000万美元" in html
    assert "未说明资金投向" in html
