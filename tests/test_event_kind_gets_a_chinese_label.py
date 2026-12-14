"""R22: MAUDE 事件标题的那三个英文词给中文标签，原文不动.

2026-12-14。`/device` 上展开的安全事件标题全是英文：`Medtronic Grand Rapids MDR 51500754（Malfunction）`。
「Malfunction / Injury / Death / Other」是 FDA 的固定枚举，所以能补中文；原文保留（搜 Malfunction 要能搜到）。
"""
from __future__ import annotations

import sys

sys.path.insert(0, ".")
from medradar.radar.pages import _event_kind_zh  # noqa: E402


def test_the_four_enumerated_event_types_get_chinese():
    assert _event_kind_zh("Medtronic Grand Rapids MDR 51500754（Malfunction）") == "故障"
    assert _event_kind_zh("Medtronic Europe Sarl MDR 51243986（Injury）") == "伤害"
    assert _event_kind_zh("Medtronic MDR 1（Death）") == "死亡"
    assert _event_kind_zh("Medtronic MDR 1 (Other)") == "其他"


def test_case_and_spacing_do_not_matter():
    assert _event_kind_zh("x ( malfunction )") == "故障"


def test_a_title_without_an_event_type_gets_nothing():
    assert _event_kind_zh("Respironics, Inc. MDR 50641741") == ""
    assert _event_kind_zh("英国 MHRA · 现场安全通告 · Arrow") == ""
    assert _event_kind_zh("") == ""
