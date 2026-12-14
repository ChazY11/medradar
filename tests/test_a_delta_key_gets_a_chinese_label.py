"""R30: /sources 与 /ops 的计数器 key 给中文标签（key 原样保留）.

2026-12-14 实测 nightly.jsonl 里出现过的 key：st 22 · requests 22 · blocked 22 · net 12 · errors 12 ·
stored 11 · indexed 11 · papers 11 · swept 11 · pending 11 · companies 11 · restricted 10 ·
with_abstract 9 · records 9 · retryable 9 · recovered 9 · missed 9 · gap 2。
之前直接印裸 key（「net 0 持平 · errors 2 持平」）。`st` 含义不确定，不猜 —— 不在映射里就原样显示。
"""
from __future__ import annotations

import sys

sys.path.insert(0, ".")
from medradar.radar.pages import DELTA_KEY_ZH, _delta_cells  # noqa: E402


def test_the_counter_keys_seen_in_production_have_a_chinese_label():
    assert DELTA_KEY_ZH["net"] == "净增"
    assert DELTA_KEY_ZH["errors"] == "出错"
    assert DELTA_KEY_ZH["blocked"] == "被挡"
    assert DELTA_KEY_ZH["stored"] == "已存"
    assert DELTA_KEY_ZH["restricted"] == "受限"


def test_an_unknown_key_is_shown_verbatim():
    assert "st" not in DELTA_KEY_ZH
    html = _delta_cells({"counts": {"st": 3}, "change": {"st": 0}})
    assert "st 3" in html and "持平" in html


def test_a_known_key_keeps_its_raw_name_for_the_ledger():
    html = _delta_cells({"counts": {"errors": 2}, "change": {"errors": 0}})
    assert "出错（errors） 2" in html
