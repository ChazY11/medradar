from __future__ import annotations

from tools.ops.quantity_census import disambiguated


def test_disambiguated_bushi_erfei_must_touch_a_number():
    """「不是」「而非」是对比词，必须邻接数字；在另一分句里不得把两个数判为说清。

    第 945 轮加了这条规则，但测试只覆盖了「注册表里有」「扫过/还差」「分别」。
    """
    assert disambiguated("<p>946 个产品码。不是 5,229 个。</p>", ["946", "5,229"]) == ""
    assert disambiguated("<p>946 个产品码。而非 5,229 个。</p>", ["946", "5,229"]) == ""


def test_disambiguated_bushi_erfei_next_to_number_still_counts():
    """「不是 5,229」「而非 5,229」是真正的对比，必须仍被判为说清。"""
    assert disambiguated("<p>946 个产品码，不是 5,229 个。</p>", ["946", "5,229"]) != ""
    assert disambiguated("<p>946 个产品码，而非 5,229 个。</p>", ["946", "5,229"]) != ""
