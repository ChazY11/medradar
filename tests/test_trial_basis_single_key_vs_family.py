"""「集团级 1,678」是一个查询名的数，名称族并集是 1,682。

第 289 轮实测（`PITON™ TRI-ADAPTOR`，DI 70681490225747）：
  `query_key='MEDTRONIC'`            1,678
  名称族四键并集（MEDTRONIC/COVIDIEN/VASCULAR/SOFAMOR DANEK）  **1,682**
卡片写「1,678 在研试验 集团级」——用「集团级」形容一个查询名，
读者会把 1,678 读成全集团的数，差的 4 个悄悄丢掉。
"""

from __future__ import annotations

import pathlib


def _src(name: str) -> str:
    root = pathlib.Path(__file__).resolve().parents[1]
    return (root / "medradar" / "radar" / name).read_text(encoding="utf-8")


def test_the_trial_block_carries_a_family_union():
    src = _src("device_view.py")
    assert "group_keys: int = 0" in src
    assert "group_union: int = 0" in src


def test_trials_computes_the_union_over_the_key_prefix():
    src = _src("trials.py")
    assert "COUNT(DISTINCT nct_id) FROM trial WHERE query_key IN" in src
    assert '_prefix + "%"' in src


def test_the_page_says_both_bases():
    src = _src("pages.py")
    assert "个查询名" in src and "名称族并集是" in src