"""「另外」「分别」不得单独算对比词——同句并列不是说清。

第 909 轮：_DISAMBIGUATORS 曾含「另外」「分别」。句「946 个产品码，另外 5,229 个」
只是并列，不是对比；若判为已说清，含混被静默吞进 ambiguous_explained。
"""

from __future__ import annotations

from tools.ops.quantity_census import disambiguated


def test_disambiguated_lingwai_is_not_a_contrast_word():
    html = "<p>946 个产品码，另外 5,229 个。</p>"
    assert disambiguated(html, ["946", "5,229"]) == "", "「另外」不得单独算对比词"


def test_disambiguated_fenbie_is_not_a_contrast_word():
    html = "<p>946 个产品码，分别 5,229 个。</p>"
    assert disambiguated(html, ["946", "5,229"]) == "", "「分别」不得单独算对比词"
