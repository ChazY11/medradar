from __future__ import annotations

from tools.ops.quantity_census import disambiguated


def test_disambiguated_fenbie_must_touch_a_number():
    """「分别」是分配词，必须紧跟数字才算对比；在另一分句里不得把两个数判为说清。

    第 944 轮：句「946 个产品码。分别统计 5,229 个」中「分别」不邻接数字，
    旧实现仍返回该句，含混被静默记进 ambiguous_explained。
    """
    html = "<p>946 个产品码。分别统计 5,229 个。</p>"
    assert disambiguated(html, ["946", "5,229"]) == "", "「分别」不邻接数字不得算对比词"


def test_disambiguated_fenbie_next_to_numbers_still_counts():
    """「分别 946 与 5,229」是真正的对比，必须仍被判为说清。"""
    html = "<p>分别 946 与 5,229 个。</p>"
    assert disambiguated(html, ["946", "5,229"]) != "", "「分别」紧跟数字应仍算说清"
