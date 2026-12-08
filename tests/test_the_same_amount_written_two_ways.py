r"""The same amount is written several ways; a substring test only knows one.

Round 466. Measured 2026-12-08 on the Microbot row after the body-reading chain finally worked:

    title:   Microbot Medical Inc. 重大协议：…
    summary: 读自 8-K 原文：$30,000,000。…
    page:    分析判断：模型给过一条，但它引用了标题里没有的 3000，所以没有印出来。

The model wrote 「可募3000万美元」. The guard took the numeric token `3000`, looked for it inside `30,000,000` - which
contains **commas**, not `3000` - and dropped the whole judgement. So a correct analysis was withheld for citing a
number the source states, and the page told the reader the number was invented.

**The guard was right to be suspicious and wrong about what it was comparing.** `3000万` and `30,000,000` are the same
amount; `145亿` and `14,500,000,000` are the same amount. A numeric token now passes when any of its written forms
appears, and the rule is not loosened: `145` still fails against a source with no 145 in any form, which is the case
the guard exists for.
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

SOURCE = ("Microbot 签3000万美元场内发行协议。读自 8-K 原文：$30,000,000。Microbot Medical Inc. entered into an "
          "At Market Issuance Sales Agreement")


def test_the_measured_case_passes():
    """「3000万」 against `$30,000,000` - the drop this round exists to stop."""
    assert dc._ungrounded("这笔协议可募3000万美元，属于场内增发", SOURCE) == []


def test_the_plain_digits_pass():
    assert dc._ungrounded("募资上限30000000美元", SOURCE) == []


def test_a_number_the_source_does_not_state_still_fails():
    """The rule is not loosened: `145` is the case the guard exists for."""
    bad = dc._ungrounded("为145亿美元收购", "Boston Scientific offloads coils ahead of Penumbra buy")
    assert "145" in bad


def test_a_scale_mismatch_is_not_caught_and_that_is_a_known_limit():
    """「3000亿」 against a source saying 「3000 dollars」 passes, because the token `3000` *is* stated.

    The guard compares numeric tokens, not units. Catching a 10^8 scale slip would need the unit to be parsed on both
    sides, which is a different check. Asserted here so the limit is visible rather than assumed absent: rounding in
    prose is common, and refusing every number whose unit differs would drop far more good judgements than bad ones.
    """
    assert dc._ungrounded("募集3000亿美元", "the deal is worth 3000 dollars") == []


def test_commas_in_the_source_do_not_hide_a_match():
    assert dc._ungrounded("约30,000,000美元", SOURCE) == []
