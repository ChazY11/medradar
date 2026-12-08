r"""The newest thing leads, because the criterion is 「了解昨天发生了什么」.

Round 456. Measured 2026-12-08 by rendering the homepage at a 390 px viewport and counting the first screen:

    可见文字 5273 字 · 约 219 行 · 手机一屏约 24 行
    首屏: 今天是 2026-12-08（周二）… 情报台 · 打开就能看的那几条 …
          波士顿科学一年内在心血管与内窥镜两条线上各买一家中国公司 …
          记录文件生成于 2026-12-06T09:30:00Z

So the first thing a reader met was the **deep report from two days earlier** - and since round 450 that block is
honest enough to open with 「这不是今天写的——最后一份记录是 2026-12-06（2 天前）」. The 35-item brief of the day sat
below it.

**An earlier round had fixed this order the other way** and recorded why: 「The deep record still leads: the reorder
cost 17 tests and bought a third of a screen.」 That was right while the report was generated the same day. It no
longer is.

So neither fixed order is asserted here. What is asserted is the rule: the block about the newer day leads, and both
outcomes stay reachable.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _source() -> str:
    return (ROOT / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")


def _lead_body() -> str:
    source = _source()
    body = source[source.index("def _landing_lead()"):]
    return body[:body.index("\ndef ")]


def test_the_template_calls_the_rule_not_a_fixed_pair():
    source = _source()
    assert "{_landing_lead()}" in source
    assert "{_landing_daily()}\n        {_landing_intel()}" not in source
    assert "{_landing_intel()}\n        {_landing_daily()}" not in source


def test_the_rule_can_put_either_block_first():
    body = _lead_body()
    assert "return _landing_intel() + _landing_daily()" in body
    assert "return _landing_daily() + _landing_intel()" in body


def test_the_comparison_is_by_date():
    body = _lead_body()
    assert "report_day >= newest_brief" in body


def test_the_freshness_strip_still_comes_first():
    """It is the one line that says which date the page is about, and it must not be buried."""
    source = _source()
    assert source.index("{_landing_freshness()}") < source.index("{_landing_lead()}")


def test_the_rule_degrades_to_the_brief():
    """If the dates cannot be compared, the brief leads - the block that is about yesterday is the safer default."""
    body = _lead_body()
    assert "except Exception:" in body
    assert body.rstrip().endswith("return _landing_daily() + _landing_intel()")


def test_it_reads_the_record_through_the_reader_that_knows_where_it_is():
    """Round 456b. My first version guessed `data/radar/intel.json`, which does not exist, and silently returned `''`.

    `intel.load_events` already knows the two locations and documents why; reusing it is the only version that can
    answer on the live box.
    """
    source = _source()
    assert "_intel.load_events()" in source
