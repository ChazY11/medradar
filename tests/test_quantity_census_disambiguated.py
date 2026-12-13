"""disambiguated 的覆盖边界：三个值只出现两个时，第三个的含混仍未被说清。

第 413 轮：disambiguated() 的注释写明「必须覆盖全部 wanted 值」，但既有测试
只覆盖 quantity_rows 与 census，这条边界没有测试守住。若有人把
`len(present) == len(wanted)` 放宽成 `>= 2`，含混会被静默吞掉。
"""

from __future__ import annotations

from tools.ops.quantity_census import disambiguated


def test_three_values_two_present_is_not_disambiguated():
    """三个值只出现两个（即便有对比词），第三个的含混仍未被说清。"""
    html = "<p>扫过 946 个产品码，注册表里有 5,229 个。</p>"
    assert disambiguated(html, ["946", "5,229", "7,000"]) == ""


def test_three_values_all_present_with_marker_is_disambiguated():
    """三个值全部出现且有对比词时，才算说清。"""
    html = "<p>扫过 946 个产品码，注册表里有 5,229 个，目标 7,000 个。</p>"
    said = disambiguated(html, ["946", "5,229", "7,000"])
    assert said, said
    assert "946" in said and "5,229" in said and "7,000" in said, said


def test_two_values_without_marker_is_not_disambiguated():
    """两个值同句出现但没有对比词，不算说清。"""
    html = "<p>946 个产品码，5,229 个注册证。</p>"
    assert disambiguated(html, ["946", "5,229"]) == ""


def test_single_value_is_never_disambiguated():
    """只有一个值时没有「含混」可言，返回空串。"""
    assert disambiguated("<p>946 个产品码</p>", ["946"]) == ""
