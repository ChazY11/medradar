from __future__ import annotations

from tools.ops.quantity_census import disambiguated


def test_disambiguated_zhucebiao_must_touch_a_number():
    """「注册表里有」是对比词，必须邻接数字才算对比；在另一分句里不得把两个数判为说清。

    第 946 轮：句「946 个产品码。注册表里有 5,229 个」中对比词不邻接数字，
    旧实现仍返回该句，含混被静默记进 ambiguous_explained。
    """
    html = "<p>946 个产品码。注册表里有 5,229 个。</p>"
    assert disambiguated(html, ["946", "5,229"]) == "", "「注册表里有」不邻接数字不得算对比词"


def test_disambiguated_zhucebiao_next_to_number_still_counts():
    """「注册表里有 5,229」是真正的对比，必须仍被判为说清。"""
    html = "<p>946 个产品码，注册表里有 5,229 个。</p>"
    assert disambiguated(html, ["946", "5,229"]) != "", "「注册表里有」邻接数字应仍算说清"


def test_disambiguated_saoguo_and_haicha_must_touch_a_number():
    """「扫过」「还差」是对比词，必须邻接数字；在另一分句里不得把两个数判为说清。

    第 947 轮：第 946 轮把这两个词纳入邻接规则，但测试只覆盖「注册表里有」。
    """
    assert disambiguated("<p>946 个产品码。扫过 5,229 个。</p>", ["946", "5,229"]) == ""
    assert disambiguated("<p>960 条专利。还差 2,040 条。</p>", ["960", "2,040"]) == ""


def test_disambiguated_saoguo_and_haicha_next_to_number_still_counts():
    """「扫过 5,229」「还差 2,040」是真正的对比，必须仍被判为说清。"""
    assert disambiguated("<p>946 个产品码，扫过 5,229 个。</p>", ["946", "5,229"]) != ""
    assert disambiguated("<p>专利覆盖 960 / 3,000 条，还差 2,040 条。</p>", ["960", "2,040"]) != ""


def test_disambiguated_fenbie_must_touch_a_number():
    """「分别」是分配词，必须紧跟数字；在另一分句里不得把两个数判为说清。

    第 944 轮加了这条规则，但测试只覆盖了「注册表里有」「扫过」「还差」。
    """
    assert disambiguated("<p>946 个产品码。分别统计 5,229 个。</p>", ["946", "5,229"]) == ""


def test_disambiguated_fenbie_next_to_number_still_counts():
    """「分别 946 与 5,229」是真正的对比，必须仍被判为说清。"""
    assert disambiguated("<p>产品码分别 946 与 5,229 个。</p>", ["946", "5,229"]) != ""


def test_disambiguated_without_marker_returns_empty():
    """同一句里出现两个数、但没有任何对比词时，不得判为说清（返回空串）。

    第 984 轮：disambiguated() 的契约是「没有被说清就返回空串」，但既有测试只覆盖
    各对比词的邻接规则，没有一条断言「无对比词 → 空串」。若有人把
    `any(marker in sentence)` 改成无条件返回，现有测试全绿，含混会被静默记进
    ambiguous_explained。
    """
    html = "<p>946 个产品码，5,229 个注册证。</p>"
    assert disambiguated(html, ["946", "5,229"]) == "", "无对比词不得判为说清"


def test_disambiguated_single_value_returns_empty():
    """只有一个值时没有「两个口径」可比，必须返回空串。"""
    assert disambiguated("<p>946 个产品码，扫过 5,229 个。</p>", ["946"]) == ""
