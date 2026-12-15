from __future__ import annotations

from tools.ops.quantity_census import disambiguated


def test_disambiguated_lingwai_is_not_a_contrast_word():
    """「另外」只是并列连接词，不得单独把两个数判为说清。

    第 909 轮：_DISAMBIGUATORS 含「另外」，同句「946 个产品码，另外 5,229 个」
    会被判为已说清，含混被静默记进 ambiguous_explained。
    """
    html = "<p>946 个产品码，另外 5,229 个。</p>"
    assert disambiguated(html, ["946", "5,229"]) == "", "「另外」不得单独算对比词"
