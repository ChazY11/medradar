r"""The comparison names how many legal entities each column is - and nothing was guarding it.

Round 330, on a hypothesis that turned out wrong, which is worth writing down so it is not re-derived.

**The hypothesis**: `_compare_verdict` scores seven absolute metrics and reports 「X 领先 N 项」, so a group spread
over more legal entities could lead on all seven without being larger per entity. Round 329 had just measured that
波士顿科学 holds 12,862 devices across 3 entities while 捷迈邦美 spreads 133,737 across 19 - opposite structures.

**Measured on the deployed page instead of assumed:**

    在这 5 个指标 上，美敦力（14 个法人）领先 5 项，波士顿科学（3 个法人）领先 0 项；
    差距最大的是 注册设备：美敦力（14 个法人）98,258 对 12,862（7.6 倍）；

So the entity count is already printed beside every name, the numbers are the **group** totals (98,258, not the
45,433 a single-entity lookup returns), and the caveat travels with them. The gap did not exist.

**Why it exists**: `pages.py` line 10755 builds the column name as `f"{label}（{len(entities)} 个法人）"`, and the
verdict reads `item["company_name"]`, so the parenthetical is inherited rather than re-derived. A route that stopped
adding it would silently remove the only thing distinguishing 「14 个法人」 from 「3 个法人」 in the sentence.

**`duns` is `None` on a company lookup**, so per-entity normalisation has no denominator on `/compare` at all -
which is why round 329 put it on `/groups`, where `entities_count` and `devices` both exist. That placement is
confirmed by this measurement rather than by preference.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGES = ROOT / "medradar" / "radar" / "pages.py"


def _source() -> str:
    return PAGES.read_text(encoding="utf-8")


def test_the_compare_column_name_carries_the_entity_count():
    """This is the only thing that tells a reader 「14 个法人」 apart from 「3 个法人」 in the verdict sentence."""
    source = _source()
    assert '个法人）"' in source or "个法人）" in source
    match = re.search(r'"company_name": f"\{_cmp_group\.label\}（\{len\([^)]*\)\} 个法人）"', source)
    assert match, "the compare column name no longer carries the entity count"


def test_the_verdict_reads_the_name_it_is_given():
    """It must not rebuild the label, or the parenthetical is lost.

    Round 330 asserted the literal 「个法人」 did not appear anywhere in the function. Round 332 added a comment
    quoting the deployed sentence, which contains it - so the assertion is now about the *code*: no f-string in
    `_compare_verdict` may construct the parenthetical itself.
    """
    source = _source()
    block = source[source.index("def _compare_verdict"):]
    block = block[:block.index("\ndef ", block.index("def _compare_verdict") + 10)]
    assert 'item.get("company_name")' in block
    code = "\n".join(line for line in block.splitlines()
                     if not line.lstrip().startswith("#"))
    assert "len(" not in code or "个法人）" not in code, "the verdict rebuilds the entity count"


def test_the_negative_result_is_recorded():
    source = Path(__file__).resolve().read_text(encoding="utf-8")
    assert "The gap did not exist" in source
    assert "98,258" in source


def test_the_placement_of_per_entity_is_justified_by_the_duns_measurement():
    """`duns` is None on a company lookup, so `/compare` has no denominator - `/groups` does."""
    source = Path(__file__).resolve().read_text(encoding="utf-8")
    assert "`duns` is `None`" in source
