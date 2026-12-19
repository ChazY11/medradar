"""「N 批文」这一格必须有检查在复算，而且用**批文号**做基准。

第 288 轮实测（生产库）：
  `di:03573026531003`  17 行关系 / **7** 个不同批文号 → 页面写「7 批文」（正确）
  全库 `udi_premarket`  20,112 行 / **5,634** 个批文号

若哪天有人把卡片改成数行，`/device` 会从 7 变成 17，而所有测试仍然绿——
所以检查必须挑「行数≠批文号」的那台机器。
"""

from __future__ import annotations

import pathlib


def _source() -> str:
    return (pathlib.Path(__file__).resolve().parents[1] / "tools" / "basis_check.py").read_text(encoding="utf-8")


def test_basis_check_compares_the_device_clearance_card():
    source = _source()
    assert "/device · 批文" in source
    assert "<span>批文</span>" in source


def test_it_picks_a_device_where_rows_and_clearances_differ():
    source = _source()
    # 没有 `HAVING n > d` 就只能挑到一台行数=批文号的机器，检查会失去区分力。
    assert "HAVING n > d" in source
    assert "COUNT(DISTINCT submission_number)" in source

def test_basis_check_reads_the_current_patent_summary_markup():
    source = _source()
    assert "条专利（公司级）" in source
    assert "<span>专利</span>" in source


def test_basis_check_accepts_the_current_measure_words_in_device_summaries():
    source = _source()
    assert "条批文" in source
    assert "条?\\s*失效记录" in source
    assert "条?\\s*在研试验" in source
