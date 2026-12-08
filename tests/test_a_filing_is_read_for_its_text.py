r"""The platform's founding failure was not reading filing text. This reads it, and measures itself against the case.

Round 459. `docs/DATA_STRATEGY.md` names the main cause in one row of a table:

    层                        判定
    SEC 已接入但只读 XBRL 数字   主因：`sec_financials.py` 只有 12 个数字标签，没有任何申报正文

and the evidence it points at is a pair of deals 「在 10-Q 正文里写得清清楚楚，系统一条都没有」.

Measured 2026-12-08 against Boston Scientific's 10-Q for the quarter ended 2026-09-30
(`.../000088572526000070/bsx-20260930.htm`): **2,193,705 bytes, 222,265 characters of text**, `Scivita` 8 times,
`TingSN` 5 times. The filing says more than the `/intel` page does -

    Scivita  「completed our acquisition of 100 percent of Scivita Medical」
             「upfront cash payment of $213 million」…「up to $30 million upon achievement of a commercialization milestone」
    TingSN   「entered into a definitive agreement to acquire 100 percent of Jiangsu TingSN」
             「approximately $250 million and up to an additional $75 million」
             「expected to close during the fourth quarter of 2026」

- and the difference is exactly founder rule 4: one has **completed**, the other is **signed and closing**.

The tests below use that wording, because a synthetic paragraph that reads like the real filing is what caught the
first version's defect (the next section), and it costs nothing to run.

**The defect this file exists to prevent.** The first `sentences_around` used a symmetric `+/- 320`-character window.
Around `Jiangsu TingSN` that reached back into Scivita's 「completed our acquisition」, so:

    Jiangsu TingSN  1 次 · 已完成交割 · 金额 ['$213 million', '$30 million', '$250 million', '$75 million']

- the signed deal was reported as closed, and its amounts included the other company's. That is the exact error the
platform exists to avoid, produced by a window that crossed a sentence boundary. The fix reads the containing
sentence and stops at the next sentence that names a different company.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

import filing_text as ft  # noqa: E402

TWO_DEALS = (
    "On August 24, 2026, we completed our acquisition of 100 percent of Scivita Medical Technology Co., Ltd. "
    "The transaction price consisted of an upfront cash payment of $ 213 million and up to $ 30 million. "
    "On September 11, 2026, we entered into a definitive agreement to acquire 100 percent of Jiangsu TingSN "
    "Technology Co., Ltd. The purchase price is approximately $ 250 million and up to $ 75 million."
)
NAMES = ["Scivita Medical", "Jiangsu TingSN", "Nalu Medical"]


def _one(name: str) -> ft.Mention:
    found = [m for m in ft.mentions(TWO_DEALS, NAMES) if m.name == name]
    assert found, "%s not found" % name
    return found[0]


def test_a_completed_deal_is_completed():
    assert ft.classify_stage(_one("Scivita Medical").sentences) == "已完成交割"


def test_a_signed_deal_is_not_a_closed_one():
    """The measured defect: a character window reached into the neighbour's 「completed」."""
    assert ft.classify_stage(_one("Jiangsu TingSN").sentences) == "已签约未交割"


def test_amounts_do_not_cross_between_companies():
    assert _one("Scivita Medical").amounts == ["$ 213 million", "$ 30 million"]
    assert _one("Jiangsu TingSN").amounts == ["$ 250 million", "$ 75 million"]


def test_a_name_that_is_not_there_is_omitted_not_zeroed():
    """Absent is reported by omission; a zero would be a claim the filing did not make."""
    assert "Nalu Medical" not in [m.name for m in ft.mentions(TWO_DEALS, NAMES)]


def test_nothing_in_the_verbs_says_nothing():
    assert ft.classify_stage(["a privately held company in China"]) == "源里没说明"


def test_tags_and_entities_are_removed():
    raw = "<p>we completed&nbsp;our acquisition of <b>X</b>&amp;Y</p>"
    # A tag becomes a space, so X</b>&amp;Y reads X &Y; the entity is decoded, the tag gap is kept.
    assert ft.text_of(raw) == "we completed our acquisition of X &Y"


def test_sentences_split_on_a_full_stop_and_a_capital():
    """Three sentences, and a `$` figure after a full stop is not mistaken for a new one mid-number."""
    parts = ft.split_sentences("We did A. Then we did B. And $ 5 million more.")
    assert len(parts) == 3, parts
    assert parts[0] == "We did A."
