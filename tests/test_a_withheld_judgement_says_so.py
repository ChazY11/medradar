r"""A judgement withheld for lack of evidence says so; it must not read as a judgement that never existed.

Round 442. Round 436's guard drops a model field whose numbers or company names the source does not contain. It was
right to drop it - measured 2026-12-08, the day's most important row lost its 分析判断 because the model wrote
「为145亿美元收购」 and the title names no price.

But the reader then saw a top story with **no judgement and no reason**, which is indistinguishable from a model that
had nothing to say. The founder's rule 5 is 不能证实的地方写进「还不知道的」 - a field withheld for exactly that reason
belongs in the same place as one that could not be filled, not in silence.

So the collector records *which* token failed (`analysis_dropped` / `unknown_dropped`) and the page prints it:

    分析判断：模型给过一条，但它引用了标题里没有的 145，所以没有印出来。

Two properties matter and are asserted here: the notice appears **only** when there is no real field (a printed
judgement must never carry an apology beside it), and the dropped token is **shown**, so a reader can check the claim.

**Round 469 added a second reason and this file grew a branch for it.** Round 463's guard drops a gap that contradicts
a figure the source states; both reasons wrote into `unknown_dropped`, and the template reads 「模型写的那句含标题里
没有的 X」 - so the live page said:

    还不知道的：模型写的那句含标题里没有的 源里写着金额，模型仍说未披露 ，所以略去。

A sentence spliced into another sentence. The contradiction reason now has its own sentence.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import daily  # noqa: E402


def _base(**extra):
    item = {"event_id": "abc123", "kind": "merger", "importance": 4,
            "title": "X offloads Y", "summary": ""}
    item.update(extra)
    return item


def _text(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()


def test_a_dropped_judgement_says_it_was_dropped_and_why():
    """Round 598. The requirement is three facts — there was a judgement, it named X, and it is not printed.

    The wording used to be asserted literally (「模型给过一条」), which locked a word the reader should never have
    seen: 「模型」 is how this page is built, not what it is, and every other first-person on the page is 「我们」.
    The assertion now checks the facts and lets the voice change.
    """
    out = _text(daily._item(_base(analysis_dropped="145"), "2026-12-08"))
    assert "分析判断" in out          # there was a judgement
    assert "145" in out                # it named this
    assert "没有印出来" in out          # and it is withheld
    assert "模型" not in out            # the reader is not shown our tooling


def test_a_dropped_gap_says_the_same():
    """The row must name the word it withheld, under a label that says what happened.

    Round 579: the label changed from 「还不知道的」 to 「这一句不采用」. A retraction of our own sentence is not a gap
    in what we know, and putting it under the gap label told the reader we did not know something at the moment we
    were telling them we did. The requirement this test guards is unchanged — name the dropped word.
    """
    out = _text(daily._item(_base(unknown_dropped="Merit"), "2026-12-08"))
    assert "Merit" in out
    assert "这一句不采用" in out
    assert "还不知道的</b>：模型" not in daily._item(_base(unknown_dropped="Merit"), "2026-12-08")


def test_a_printed_judgement_never_carries_the_apology():
    """If the field survived the guard it is printed plainly; an apology beside it would cast doubt on a good field."""
    out = _text(daily._item(_base(analysis="真实的判断", analysis_dropped="145"), "2026-12-08"))
    assert "真实的判断" in out
    assert "模型给过一条" not in out


def test_a_clean_row_says_nothing_about_drops():
    out = _text(daily._item(_base(analysis="真实的判断", unknown="缺金额"), "2026-12-08"))
    assert "模型给过" not in out
    assert "略去" not in out


def test_a_contradicted_gap_gets_its_own_sentence():
    """Round 469. Two reasons shared one template and produced a sentence spliced into another.

    Measured on the live page: 「还不知道的：模型写的那句含标题里没有的 源里写着金额，模型仍说未披露 ，所以略去。」
    The round-463 contradiction reason is a sentence, not a token, and must not be formatted as one.

    Round 564 changed the wording, not the rule. The old sentence explained to the reader *why a field had been
    dropped* — an internal reason — and on 2026-12-09 the Boston Scientific row printed 「这两句自相矛盾，所以略去。」
    directly above 「原文读数：$14.5 billion」. It now says where the number actually is. What this test guards is
    unchanged: the contradiction must be its own sentence, never spliced into the generic token template.
    """
    out = _text(daily._judgement_block({"kind": "merger", "title": "X", "summary": "",
                                        "unknown_dropped": "源里写着金额，模型仍说未披露"}))
    assert "未披露金额" in out
    assert "不采用" in out
    assert "含标题里没有的" not in out, "must not be formatted as a token"


def test_a_contradicted_gap_points_at_the_source_figures_when_there_are_any():
    """The page must not say an amount is undisclosed while printing it two lines below."""
    out = _text(daily._judgement_block({"kind": "merger", "title": "X", "summary": "",
                                        "unknown_dropped": "源里写着金额，模型仍说未披露",
                                        "source_figures": "a $14.5 billion acquisition of Penumbra"}))
    assert "原文读数" in out, "the sentence must point at the figures it has"
    assert "自相矛盾" not in out, "a reader does not need the internal reason a field was dropped"


def test_a_dropped_token_is_still_shown_as_a_token():
    out = _text(daily._judgement_block({"kind": "merger", "title": "X", "summary": "",
                                        "unknown_dropped": "Merit"}))
    assert "标题里没有" in out
    assert "Merit" in out


def test_the_collector_records_which_token_failed():
    source = (ROOT / "tools" / "daily_collect.py").read_text(encoding="utf-8")
    assert 'target["analysis_dropped"]' in source
    assert 'target["unknown_dropped"]' in source
    assert '", ".join(bad)' in source
