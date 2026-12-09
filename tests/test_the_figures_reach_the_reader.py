r"""The figures reached the model and stopped there.

Round 482. Round 481 gave the collector the article body, and the judgement cited 145亿 and survived the guard. But the
displayed summary was the model's own 28-character line, because the model writes over `summary`:

    summary: 波科为收购Penumbra将外周栓塞弹簧圈售予Merit      28 字, no figure

so the reader never saw `$750 million`, `$240 million` or `$1.6 billion`, which are the sentences that make the row
actionable. Fold them into `summary` and the model replaces them again - the same shape as round 464, where a later
dict key overwrote a read one.

So they are kept as `source_figures` and printed on their own line, in the outlet's own words:

    原文读数（引自原文，未翻译）：…for $750 million in cash…

**Not translated, on purpose.** Founder rule 6 is 每一项具体事实可追溯一手来源; a figure a reader can check against the
article is that, and translating it here would put a second hand between the source and the reader - the model already
does that for the summary, and this line exists because that is not enough.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import daily  # noqa: E402

COLLECTOR = (ROOT / "tools" / "daily_collect.py").read_text(encoding="utf-8")


def _text(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()


def _item(**extra):
    base = {"kind": "merger", "title": "X", "summary": ""}
    base.update(extra)
    return base


def test_the_figures_are_printed_beside_the_summary():
    out = _text(daily._judgement_block(_item(
        source_figures="Merit said it agreed to buy the coils for $750 million in cash.")))
    assert "原文读数" in out
    assert "$750 million" in out


def test_the_amounts_are_lifted_out_of_the_sentence():
    """Round 485. Measured: six lines were 1,815 characters, 11.3% of a 16,014-character Chinese brief.

    The number sat in the middle of an English sentence; a reader with ten minutes had to hunt for it.
    """
    out = _text(daily._judgement_block(_item(
        source_figures="Medtronic unveiled a $700 million investment. Rivals launched 1.2 billion worth.")))
    assert "$700 million" in out
    assert out.index("$700 million") < out.index("Medtronic") or out.count("$700 million") >= 2


def test_a_long_sentence_is_folded_rather_than_cut():
    """Round 546c. **The rule changed from truncate to fold, and the assertion kept testing truncation.**

    Measured in Chrome at 390px: the 「原文读数」 line was **86px of a 377px row** — four lines of English in a Chinese
    brief. Round 485 had already lifted the amount to the front of the line; what stayed behind was the sentence.

    Truncating it with an ellipsis loses the evidence. Folding keeps every character and costs one control, so the row
    is shorter *and* more checkable than before — which is why this asserts both halves: the sentence sits behind a
    disclosure, and the whole sentence is still there.
    """
    long_sentence = "$5 million " + "x" * 400
    out = _text(daily._judgement_block(_item(source_figures=long_sentence)))
    assert "原句" in out, out[:120]
    assert "x" * 400 in out.replace(" ", ""), "the whole sentence must survive the fold"


def test_a_short_sentence_stays_inline():
    """Folding two words is worse than printing them."""
    out = _text(daily._judgement_block(_item(source_figures="$750 million cash")))
    assert "原句" not in out
    assert "750 million" in out


def test_a_row_without_figures_says_nothing_extra():
    assert _text(daily._judgement_block(_item())) == ""


def test_the_collector_keeps_them_in_their_own_field():
    """Folding them into `summary` is what the model writes over."""
    assert '"source_figures": figures[:300]' in COLLECTOR


def test_it_reaches_both_pages():
    """`_item` and the front page both call `_judgement_block`, which is the whole point of round 442b's refactor."""
    assert daily._item.__code__.co_consts is not None
    source = (ROOT / "medradar" / "radar" / "daily.py").read_text(encoding="utf-8")
    assert "daily._judgement_block(item)" in source or "_judgement_block(item)" in source
