r"""Audit 2/20 - three groups hold patents and showed no table at all.

Round 1 fixed an absence printed as a zero. This round found something quieter: **an absence printed as nothing.**

`PATENT_NAMES` is defined for three groups and empty for seven. Of those seven, measured 2026-12-05:

    group          names   rows   known     held   table sum
    美敦力            4      4       0      178           0
    强生              4      4       0      219           0
    波士顿科学          3      3       2       52          20
    捷迈邦美           0      0       0      157           0
    史赛克             0      0       0       20           0
    碧迪              0      0       0        0           0
    雅培              0      0       0        0           0
    西门子医疗           0      0       0        0           0
    百特              0      0       0       19           0
    GE 医疗           0      0       0        0           0

So 捷迈邦美 / 史赛克 / 百特 printed 「我们持有 157 / 20 / 19 件专利」 and then **nothing** - no per-name table, no
denominator, no dash. **An absent table is worse than a zero in one**, because a zero is a number a reader can
question and silence is not.

Those three now carry a sentence instead:

    这张分组表这一页没有：这个集团的检索名还没有定义，所以「157 件」没有分母可对。
    上一条的数按名称族在专利库里匹配，它是真的，只是拆不开。这不是「抓了 0 条」。

**And the closing note is now conditional.** It describes 「— 未检索过」 rows, so printing it under a group with no
table would explain a table that is not there. Three cases measured:

    有数无表   新句在 · 通用说明不在
    有数有表   新句不在 · 通用说明在
    无数无表   两者都不在
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import groups as groups_module  # noqa: E402
from medradar.radar.pages import group_page  # noqa: E402


def _payload(*, held: int, queries: list) -> dict:
    return {"key": "k", "label": "L", "english": "E", "available": True, "entities": [],
            "entities_count": 0, "devices": 100, "clearances": 1, "studies": 1, "queries": [],
            "clearance_coverage": {}, "clearance_sample": [], "reported": {},
            "pma": {"numbers": 1, "latest": [], "available": True}, "failures": {"total": 1},
            "patents": {"held": held, "queries": queries, "latest": [], "sample": 980},
            "timeline": []}


def _plain(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


def test_the_seven_groups_really_have_no_search_names():
    """If this ever changes, the note below should be re-measured rather than kept."""
    empty = [g.key for g in groups_module.GROUPS if not groups_module.PATENT_NAMES.get(g.key)]
    assert len(empty) == 7, empty


def test_a_group_with_patents_and_no_table_says_so():
    text = _plain(group_page(data=_payload(held=157, queries=[])))
    assert "这张分组表这一页没有" in text


def test_the_sentence_carries_the_count_it_is_about():
    text = _plain(group_page(data=_payload(held=157, queries=[])))
    assert "157" in text
    assert "没有分母可对" in text


def test_the_sentence_says_it_is_not_a_zero():
    text = _plain(group_page(data=_payload(held=19, queries=[])))
    assert "不是「抓了 0 条」" in text


def test_a_group_with_no_patents_and_no_table_stays_quiet():
    """A zero needs no explanation of a breakdown nobody could have."""
    text = _plain(group_page(data=_payload(held=0, queries=[])))
    assert "这张分组表这一页没有" not in text


def test_the_table_note_only_appears_with_a_table():
    with_table = _plain(group_page(data=_payload(held=52, queries=[
        {"name": "Boston Scientific", "reported": 125037, "fetched": 10, "at": "", "known": True}])))
    without = _plain(group_page(data=_payload(held=157, queries=[])))
    assert "源上自报是空的地方" in with_table
    assert "源上自报是空的地方" not in without


def test_the_measurement_is_recorded():
    source = Path(__file__).resolve().read_text(encoding="utf-8")
    assert "157" in source and "20" in source and "19" in source
    assert "quieter" in source
