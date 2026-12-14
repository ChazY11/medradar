"""R6: 分类词能补中文，因为它是**固定枚举**，不是任意文本.

2026-12-14。反馈是「第一页一上来全英文」。外壳确实是中文的（汉字 312 / 拉丁 33），但**内容**是英文原文。
其中 FDA 的医学专科名（Orthopedic / Cardiovascular / Radiology）是可以不改原文就补中文的——它们是枚举值。

做法是**反向使用已有的 `SPECIALTY_ALIASES`**（那张表本来就是 中文→英文），不新增一份数据、不翻译任意文本。
器械名、公司名、公告标题一律保持原文：那是可检索的证据，翻译会让人搜不到。
"""
from __future__ import annotations

import sys

sys.path.insert(0, ".")
from medradar.radar.pages import _specialty_zh  # noqa: E402


def test_the_enumerated_specialties_get_chinese():
    assert _specialty_zh("Orthopedic") == "骨科"
    assert _specialty_zh("Cardiovascular") == "心血管"
    assert _specialty_zh("Radiology") == "放射"


def test_matching_ignores_case_and_surrounding_space():
    assert _specialty_zh("  orthopedic ") == "骨科"


def test_an_unknown_specialty_returns_nothing_so_the_page_keeps_the_original():
    """No Chinese term invented for a value we do not know — the English stays and that is honest."""
    assert _specialty_zh("Zzz Unknown") == ""
    assert _specialty_zh("") == ""
