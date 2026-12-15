from __future__ import annotations

from tools.ops.quantity_census import disambiguated


def test_disambiguated_bushi_must_touch_a_number():
    """「不是」是对比词，必须邻接数字才算对比；在另一分句里不得把两个数判为说清。

    第 945 轮：句「946 个产品码。不是 5,229 个」中「不是」不邻接数字，
    旧实现仍返回该句，含混被静默记进 ambiguous_explained。
    """
    html = "<p>946 个产品码。不是 5,229 个。</p>"
    assert disambiguated(html, ["946", "5,229"]) == "", "「不是」不邻接数字不得算对比词"


def test_disambiguated_bushi_next_to_number_still_counts():
    """「不是 5,229」是真正的对比，必须仍被判为说清。"""
    html = "<p>946 个产品码，不是 5,229 个。</p>"
    assert disambiguated(html, ["946", "5,229"]) != "", "「不是」邻接数字应仍算说清"
