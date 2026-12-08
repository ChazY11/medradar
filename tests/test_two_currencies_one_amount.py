r"""145亿美元 and $14.5 billion are the same money, and the digits move.

Round 480. The day's most important row lost its judgement, and the page said so:

    分析判断：模型给过一条，但它引用了标题里没有的 145，所以没有印出来。

Round 466 had already taught this guard that `3000万` and `30,000,000` are one amount. But 「145亿」 is
`145 x 10^8` and 「$14.5 billion」 is `14.5 x 10^9` - the same value, and the digits are **shifted by one place**, so the
round-466 normalisation compared `14500000000` against the literal `14.5` and failed.

Measured 2026-12-08 against the article the row cites (MedTech Dive, 52,323 characters of body text):

    「Boston Scientific's planned $14.5 billion acquisition of Penumbra」
    「agreed to buy Boston Scientific's peripheral embolization coils for $750 million in cash」
    「expected to generate roughly $240 million in revenue this year」

So the model was right and the guard was right given its input - the input was the title and a Chinese translation of
that title, which contains no figure at all. Reducing both sides to a plain value fixes the comparison; it does **not**
loosen it, because a number the article does not state still fails, and a source with no amounts still fails.

**What this does not fix**, and what a later round must: the collector still never reads the article body, so the model
only cites these figures from its own knowledge. The right repair is the same one round 459 made for filings - fetch
the body and let the guard check against it - and that is a separate change.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

_SPEC = importlib.util.spec_from_file_location("daily_collect_under_test", ROOT / "tools" / "daily_collect.py")
dc = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(dc)

ARTICLE = (
    "The sale to Merit Medical is contingent upon Boston Scientific's planned $14.5 billion acquisition of "
    "Penumbra, announced in January. Merit said Monday it has agreed to buy Boston Scientific's peripheral "
    "embolization coils for $750 million in cash. The devices are expected to generate roughly $240 million "
    "in revenue this year."
)


def test_the_measured_case_passes():
    """「145亿美元」 against `$14.5 billion` - the judgement the page withheld."""
    assert dc._ungrounded("为145亿美元收购", ARTICLE) == []


def test_a_figure_shifted_the_other_way_passes():
    assert dc._ungrounded("以7.5亿美元现金收购该业务", ARTICLE) == []


def test_a_million_scale_figure_passes():
    assert dc._ungrounded("该业务年收入约2.4亿美元", ARTICLE) == []


def test_a_number_the_article_does_not_state_still_fails():
    """The rule is not loosened: 999亿 is not in the text under any unit."""
    assert "999" in dc._ungrounded("为999亿美元收购", ARTICLE)


def test_a_source_with_no_amounts_still_fails():
    assert "145" in dc._ungrounded("为145亿美元收购", "Boston Scientific offloads coils ahead of Penumbra buy")


def test_the_bare_digits_still_pass():
    """Round 466's case must keep working."""
    assert dc._ungrounded("募资上限30000000美元", "读自 8-K 原文：$30,000,000。") == []
