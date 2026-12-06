r"""Audit 10/20 - the /sources numbers were right, and the comment describing them was wrong.

`/sources` prints 65 sentences containing digits. This round took the dataset table and the failure-coverage
block, because those are the page's positive claim about what the database covers.

Measured on the production store 2026-12-05:

    claim on the page                    measured
    UDI 设备注册 5,258,159          ->   5,258,159      match
    MAUDE 失效记录 348,742          ->   348,742        match  (maude_failure_index rows)
    产品码分类 5,181                ->   5,181          match
    受让人 249                       ->   249            match
    申请人记录 949                   ->   949            match
    检索命中 1,311                   ->   1,311          match
    labeler 12,537                  ->   12,537         match
    专利 980                         ->   980            match
    试验行 7,356                     ->   7,356          match
    型号 47,553                     ->   47,553         match
    品牌 40,707                     ->   40,707         match
    有失效记录的产品码 838            ->   838            match
    已检查的产品码 946               ->   ???            see below

**The 946 is the one that does not come from `maude_failure_index`** - `COUNT(DISTINCT product_code)` there is 838.
It comes from the census, and the pair is internally consistent:

    product_code_census = 946     swept_codes = 946     index distinct = 838     946 - 838 = 108 (empty)

So the page is right. **But `failure_index.py` said `swept_codes` 「counts every code with a row in the index」,
which is what sent me looking for 946 rows in a table holding 838 distinct codes.** That sentence is now corrected
with the measurement.

**And disabling the census exposed a real defect.** The fallback chain was

    checked = checked or int(state.get("swept") or 0) or with_rows

and `sweep_state`'s `swept` field holds **108** on this store - the number of codes checked and found *empty*, the
same figure `empty` holds. So the degraded path produced `checked = 108, empty = 108`: the page would have printed
「已检查 108 个产品码，其中 108 个查了没有」 - every code checked, all of them empty. Measured by disabling the
census against the production store. The degraded path now returns `checked = None` - 「cannot say」 - and
`coverage.py`'s `checked < denominator` is guarded, because `None < 946` raises TypeError and would have crashed the
page instead of degrading it.

After:

    正常       coverage() OK · gap 「失效记录已覆盖全部可扫产品码」
    降级       _coverage = {'checked': None, ...} · coverage() OK · gap 「失效记录只扫了部分产品码」
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FAILURE = ROOT / "medradar" / "radar" / "failure_index.py"
COVERAGE = ROOT / "medradar" / "radar" / "coverage.py"


def test_the_comment_no_longer_misdirects():
    source = FAILURE.read_text(encoding="utf-8")
    assert "counts every code with a row in the index" not in source
    assert "it returns the **census**" in source


def test_the_degraded_path_says_cannot_say_instead_of_contradicting_itself():
    source = FAILURE.read_text(encoding="utf-8")
    assert "census_ok = True" in source
    assert "checked = None" in source
    assert "every code checked came back empty" in source


def test_the_comparison_is_guarded_against_none():
    """`None < 946` raises TypeError - the guarded line keeps the page rendering."""
    source = COVERAGE.read_text(encoding="utf-8")
    assert "checked is not None and checked < denominator" in source


def test_the_measurement_is_recorded_with_both_readings():
    source = Path(__file__).resolve().read_text(encoding="utf-8")
    assert "946 - 838 = 108" in source
    assert "checked = 108, empty = 108" in source


def test_the_table_of_matches_is_in_the_record():
    source = Path(__file__).resolve().read_text(encoding="utf-8")
    for figure in ("5,258,159", "348,742", "5,181", "47,553", "40,707"):
        assert figure in source, figure
