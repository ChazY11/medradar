r"""A brief that says the model classified it must be able to prove it did.

Round 432. Measured 2026-12-08 on the 07:04 brief:

    model: {prompt_tokens: 2896, completion_tokens: 6000, calls: 2, used: True, model: deepseek-flash}
    summary_source == "model":   0 items
    analysis:                    0 items
    importance is not None:      0 items
    first item's summary:        "K 号 K263811 · 决定日 2026-11-26 · 产品码 HRS"   <- a template, not a summary
    first item's kind:           "clearance", kind_source "source_kind"            <- the fallback, not the model

So the editorial layer the founder's rules 4-6 depend on - the 分析判断, the 还不知道的, the importance that decides
what a reader with ten minutes reads first - was **entirely absent**, while the record said `used: True`.

Two causes, both fixed here:

1. **`max_tokens: 3000` was too small.** Two calls, 3000 completion tokens each: both hit the cap. Each item asks
   for a 25-character Chinese summary, a 40-character analysis and a 30-character unknown plus kind and score -
   well over 150 tokens per item, so a ten-item chunk truncates mid-JSON.
2. **A parse failure was silently swallowed.** `except Exception: continue` cost the chunk and left no record, and
   `totals["used"] = True` was set unconditionally at the end.

`used` now means "the model's answer reached the brief", counted by `summary_source == "model"`, which is the same
test the page uses to decide whether to print 「分析判断」.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _source() -> str:
    return (ROOT / "tools" / "daily_collect.py").read_text(encoding="utf-8")


def test_the_token_budget_is_larger_than_one_round_of_eight_items():
    """3000 was measured to truncate; anything at or below it repeats the loss."""
    text = _source()
    assert '"max_tokens": 8000' in text
    assert '"max_tokens": 3000' not in text


def test_a_parse_failure_is_counted_not_swallowed():
    text = _source()
    assert 'totals["parse_failed"]' in text
    assert 'totals["parse_error"]' in text


def test_used_means_applied_not_called():
    """The defect was a boolean that described the HTTP request instead of the brief."""
    text = _source()
    assert 'applied = sum(1 for item in items if item.get("summary_source") == "model")' in text
    assert 'totals["used"] = applied > 0' in text


def test_an_unscored_item_is_counted():
    text = _source()
    assert 'totals["scored_missing"]' in text


def test_the_reason_says_which_loss_it_was():
    """「模型答了但没落地」 and 「答了但没解析出来」 are different failures with different fixes."""
    text = _source()
    assert "model answered but nothing was applied" in text
    assert "model answer did not parse" in text
