"""R28: /sources 的「其余保持原状态」给裸状态码中文标签（原代码保留）.

2026-12-14 生产 bodyless.json 的 by_status：rate_limited_block 317 · failed 86 · empty_record 65。
页面之前直接印裸代码（「rate_limited_block 317 · failed 86」）—— /preprints 与导出的 CSV 用同一个代码，
所以英文原样留着，前面加中文标签。
"""
from __future__ import annotations

import sys

sys.path.insert(0, ".")
from medradar.radar.pages import BODYLESS_STATUS_ZH  # noqa: E402


def test_the_three_codes_seen_in_production_have_a_chinese_label():
    assert BODYLESS_STATUS_ZH["rate_limited_block"] == "被限流"
    assert BODYLESS_STATUS_ZH["failed"] == "抓取失败"
    assert BODYLESS_STATUS_ZH["empty_record"] == "空记录"


def test_the_raw_code_is_kept_in_the_mapping_keys():
    for code in ("rate_limited_block", "failed", "empty_record",
                 "access_restricted", "no_fulltext", "no_abstract_at_source"):
        assert code in BODYLESS_STATUS_ZH
