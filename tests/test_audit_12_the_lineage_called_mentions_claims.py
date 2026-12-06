r"""Audit 12/20 - the lineage page called 85% of its edges an equivalence claim.

`/lineage` is the best-explained page this audit has read: it says what 「有关」 means, what it does not mean (not
ownership, not novelty, two companies may claim the same predecessor), gives the denominator, and says the chains
that stop are chains that stop rather than absent predecessors.

**And then one sentence overstated its own data.** The lede read

    这是 申请人对 FDA 的等同性主张：同一件事，加了这些改动。

while the JSON it renders carries a split the page never printed. Measured 2026-12-06 by counting every `method`
field across the 25,580 edge lists in `k510_lineage.json`:

    substantial_equivalence    7,886   (14.7%)    confidence: 7,457 high + 429 medium
    mention                   45,618   (85.3%)    confidence: low, every one

**So 14.7% of the edges are the claim the sentence describes.** The other 45,618 are a K number appearing somewhere
in the summary text - a test method, another product, anything.

**The detail view was already honest**: `mark` maps confidence to 「等同性章节」 / 「等同性章节（未见惯用语）」/
「正文提及（弱）」, so a reader who drilled into one K number saw the difference. Only the sentence above it did not,
and a reader who read the lede and left was told 53,504 claims where 7,886 exist.

The split now precedes the definition, so the sentence reads as being about the 15%:

    其中 7,886 条（15%）来自等同性章节——那才是申请人向 FDA 声明「与某个前代实质等同」的地方；
    另外 45,618 条（85%）只是正文里提到了一个 K 号，可能是在讲测试方法、也可能在讲另一个产品，
    不是等同性主张。逐条链路那里每条都标了是哪种。
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGES = ROOT / "medradar" / "radar" / "pages.py"


def _source() -> str:
    return PAGES.read_text(encoding="utf-8")


def test_the_split_is_printed():
    source = _source()
    assert "substantial_equivalence" in source
    assert "mention" in source
    assert "等同性章节" in source
    assert "不是等同性主张" in source


def test_the_definition_follows_the_split():
    """Order matters: the sentence about equivalence must not be the first thing a reader meets."""
    source = _source()
    split = source.index("不是等同性主张")
    definition = source.index("申请人对 FDA 的等同性主张</b>")
    assert split < definition


def test_the_split_is_read_from_the_stats_block():
    """It must come from the JSON, not from a typed pair of figures.

    The comment above the code quotes the measured figures, so this checks the **code**: no non-comment line in the
    block may carry them.
    """
    source = _source()
    block = source[source.index("Round 343"):]
    end = block.index("申请人对 FDA 的等同性主张</b>")
    block = block[:end]
    code = "\n".join(line for line in block.splitlines() if not line.lstrip().startswith("#"))
    assert 'stats.get("methods")' in code
    assert "7,886" not in code and "45,618" not in code


def test_the_measurement_is_recorded_with_the_confidence_breakdown():
    source = Path(__file__).resolve().read_text(encoding="utf-8")
    assert "7,457 high + 429 medium" in source
    assert "85.3" in source


def test_the_detail_view_still_distinguishes_the_three_kinds():
    """The per-chain marker is what made the detail honest; losing it would widen the defect."""
    source = _source()
    assert "等同性章节（未见惯用语）" in source
    assert "正文提及（弱）" in source
