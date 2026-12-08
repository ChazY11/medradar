r"""A judgement may synthesise; a number and a company name may not be invented.

Round 436. The prompt for the editorial layer already said 「不能引入标题没有的公司、数字或监管程序」. Nothing checked.

Measured 2026-12-08 on the Boston Scientific merger, whose title is

    Boston Scientific offloads peripheral embolization coils ahead of Penumbra buy

and whose printed fields were

    分析判断:   为145亿美元收购剥离资产，反映反垄断前置条件
    还不知道的: 未披露Merit交易金额

`145` appears nowhere in the title or the source summary. `Merit` appears nowhere at all. Both were printed under
labels that tell a reader these are the desk's findings about the source.

The distinction this guard draws is the founder's rule 5: a judgement may read the source — 「反映反垄断前置条件」 is a
reading and passes — but a **number** and a **company name** are claims, and a claim the source does not contain is the
one failure a desk cannot publish. Dropping an ungrounded field loses a sentence; printing it costs the reader's
ability to trust the other thirty-four.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

_SPEC = importlib.util.spec_from_file_location("daily_collect_under_test", ROOT / "tools" / "daily_collect.py")
dc = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(dc)

SOURCE = ("Boston Scientific offloads peripheral embolization coils ahead of Penumbra buy "
          "波士顿科学为收购Penumbra出售外周栓塞弹簧圈 MedTech Dive")


def test_a_number_the_source_does_not_contain_is_caught():
    assert dc._ungrounded("为145亿美元收购剥离资产", SOURCE) == ["145"]


def test_a_company_name_the_source_does_not_contain_is_caught():
    """The measured case: `Merit` inside Chinese prose, with no word boundary to match."""
    assert dc._ungrounded("未披露Merit交易金额", SOURCE) == ["Merit"]


def test_a_two_letter_company_with_an_ampersand_is_caught():
    assert dc._ungrounded("对标 J&J 与 Penumbra 竞争", SOURCE) == ["J&J"]


def test_a_reading_without_new_facts_passes():
    """`反映反垄断前置条件` is a reading of the source, not an addition to it."""
    assert dc._ungrounded("反映反垄断前置条件", SOURCE) == []


def test_a_name_the_source_does_contain_passes():
    assert dc._ungrounded("为收购Penumbra出售外周栓塞弹簧圈", SOURCE) == []


def test_a_short_agency_acronym_is_not_a_company_name():
    """`FDA` is three letters and no ampersand; flagging it would drop most regulatory judgements."""
    assert dc._ungrounded("获 FDA 批准", SOURCE) == []


def test_the_collector_drops_and_counts_an_ungrounded_field():
    text = (ROOT / "tools" / "daily_collect.py").read_text(encoding="utf-8")
    assert "_ungrounded(why, original_text)" in text
    assert "_ungrounded(gap, original_text)" in text
    assert 'totals["dropped_ungrounded"]' in text


def test_the_snapshot_is_per_item_not_per_call():
    """Round 443b. `calls: 2` is two chunks, and an item in both got its second snapshot after the first chunk wrote.

    Measured 2026-12-08: `还不知道的：Merit交易金额与审批条件未披露` reached the page with `unknown_dropped: None`,
    because the model's own summary from chunk one carried `Merit` into the "source" of chunk two. The snapshot is now
    taken once, for every item, before any chunk is sent.
    """
    text = (ROOT / "tools" / "daily_collect.py").read_text(encoding="utf-8")
    assert "_pristine = {index:" in text
    capture = text.index("_pristine = {index:")
    loop = text.index("for start in range(0, len(items), batch):")
    assert capture < loop, "the snapshot must precede the chunk loop"
    assert "original_text = _pristine.get(index)" in text
