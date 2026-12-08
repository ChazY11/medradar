r"""A gap that contradicts the source is not a gap - it is a wrong claim about the source.

Round 463. K-58 recorded the measurements; this is the guard it asked for.

Four rounds went into the pipe: the URL rewrite, the summary/title pairing, the sentence join across `B.` and
`(“B.`, the par-value filter. After all of them the reader-visible output was unchanged:

    summary: 读自 8-K 原文：$30,000,000。On December 1, 2026, Microbot Medical Inc. …
    unknown: '未披露可募资金额与资金用途'

The figure is in the model's own input, in its first twenty characters. The row therefore stayed `importance 2` and
was folded as hollow, so the reader never saw a filing that states its own number.

`_contradicted_gap` is the exit check. Its scope is deliberately narrow, because the thing it replaces is a real
feature:

* **money only.** 「未披露是否已在中国注册」 is a gap the source genuinely cannot fill, and dropping it would remove
  information the reader wants.
* **a figure in the source only.** If the source has no amount, 「未披露金额」 is true and stays.

When it fires, the reason goes into `unknown_dropped` so the page can say why the field is empty - the same discipline
as round 442, where a withheld judgement had to say it had been withheld.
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

SOURCE = ("读自 8-K 原文：$30,000,000。On December 1, 2026, Microbot Medical Inc. entered into an "
          "At Market Issuance Sales Agreement")


def test_the_measured_case_is_dropped():
    assert dc._contradicted_gap("未披露可募资金额与资金用途", SOURCE)


def test_a_scale_claim_is_dropped_too():
    assert dc._contradicted_gap("未披露发行规模", SOURCE)


def test_a_non_money_gap_survives():
    """The source cannot answer this, and the reader wants it."""
    assert not dc._contradicted_gap("未披露是否已在中国注册", SOURCE)


def test_a_gap_with_no_figure_in_the_source_survives():
    """When the source has no amount, 「未披露金额」 is true."""
    assert not dc._contradicted_gap("未披露金额", "no figures here at all")


def test_a_statement_that_is_not_a_gap_survives():
    assert not dc._contradicted_gap("公司业务未知", SOURCE)


def test_the_guard_is_wired_at_the_exit_and_records_why():
    source = (ROOT / "tools" / "daily_collect.py").read_text(encoding="utf-8")
    assert "_contradicted_gap(gap, original_text)" in source
    assert "dropped_contradicted" in source
    assert "源里写着金额，模型仍说未披露" in source


def test_the_summary_spread_comes_last_in_the_dict():
    """Round 464. A later key wins in a dict literal: the explicit summary overwrote the read one.

    Measured: the model was handed 「8-K 本身只说明公司报告了重大事项」 while the title said 「重大协议」, wrote
    「未披露可发行规模」, and the round-463 guard saw no figure in `original_text` and stayed silent - correctly,
    because the input really had none.
    """
    source = (ROOT / "tools" / "daily_collect.py").read_text(encoding="utf-8")
    spread = source.index("**_filing_read(")
    # Only this dict literal - the next `out.append({` is the branch that has no register match and keeps an empty
    # summary on purpose.
    closing = source.index("})", spread)
    tail = source[spread:closing]
    assert '"summary":' not in tail, "the literal summary must not follow the spread"
