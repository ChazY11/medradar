# -*- coding: utf-8 -*-
"""Round 171: the event identity was too narrow, and 90% of the store carried the wrong id.

Measured on the live store before the fix (`tools/ops/recompute_event_ids.py --db … `):

    事件 806 条 · 身份已过时 726 条        ← 90% of every event
    uspto_patents    400 observations -> 250 events   (150 collapsed onto one row per day)
    usaspending      300 observations -> 181 events
    health_canada      3 observations ->   2 events

The cause was one line: identity was `type | date | parties`, and the party list held only `acquirer`/`target` - the two roles a
deal needs. Every other lane uses `owner`, `supplier`, `buyer`, `manufacturer`, `subject`, so their party set was **empty** and all
events sharing a date collapsed into one row.
"""

from pathlib import Path

import pytest


def test_identity_counts_the_roles_the_lanes_actually_use():
    from medradar.intelligence.events.schema import IDENTIFYING_ROLES

    for role in ("acquirer", "target", "owner", "supplier", "buyer", "manufacturer", "product",
                 "notice", "contract", "patent"):
        assert role in IDENTIFYING_ROLES, f"{role} 必须参与身份判定"
    # 监管机构恰恰不是"哪一件事"的标识：同一天所有通告的共同参与方是它。
    assert "regulator" not in IDENTIFYING_ROLES


def test_same_day_events_stay_distinct():
    from medradar.intelligence.events.schema import Entity, Event

    def make(product: str, day: str) -> Event:
        return Event(
            event_type="safety_event", title="t", summary="s",
            entities=[Entity(name="Health Canada", role="regulator"),
                      Entity(name=product, role="product")],
            evidence=[], event_date=day,
        )

    assert make("Eufy Smart Sock", "2026-12-03").event_id == make("Eufy Smart Sock", "2026-12-03").event_id
    assert make("Eufy Smart Sock", "2026-12-03").event_id != make("Other", "2026-12-03").event_id
    assert make("Eufy Smart Sock", "2026-12-03").event_id != make("Eufy Smart Sock", "2026-12-04").event_id


def test_the_two_recall_lanes_carry_their_own_identifier():
    """监管机构 + 产品/通告标识：没有后者，同一天的两条召回拿到同一个 id 并互相覆盖。"""
    root = Path(__file__).resolve().parents[1]
    hc = (root / "medradar" / "intelligence" / "events" / "health_canada.py").read_text(encoding="utf-8")
    mhra = (root / "medradar" / "intelligence" / "events" / "mhra.py").read_text(encoding="utf-8")

    assert 'role="product"' in hc, "Health Canada 要把被召回的产品放进事件"
    assert 'role="notice"' in mhra, "MHRA 要用 GOV.UK 的链接 slug 标识这一条通告"
    assert "rsplit" in mhra, "标识取自链接，不是从标题猜"


def test_the_repair_tool_rewrites_instead_of_rescanning():
    """第一版工具删了过时行、指望各车道重新插入——对 `sec_edgar`/`hkex_news`/`openfda_*` 是错的：
    它们只回看几天，删掉的历史事件永远回不来。行内容是对的，错的只是身份，所以**就地改写**。"""
    tool = (Path(__file__).resolve().parents[1] / "tools" / "ops" / "recompute_event_ids.py").read_text(encoding="utf-8")

    assert "UPDATE intel_event SET event_id" in tool, "改写而不是删除"
    assert "first_detected_at" in tool, "真重复时保留最早发现的那一条"
    assert "--apply" in tool, "默认只打印计划"


def test_the_scanners_pick_entities_by_role_not_position():
    """第 171 轮实测：专利号被放进实体列表第一位后，按 `entities[0]` 取权利人会把观测的 record_id 变成
    「专利号:专利号」，同一批观测被重复插入（400 → 799）。所以按**角色**取。"""
    root = Path(__file__).resolve().parents[1]
    for name in ("scan_patents.py", "scan_procurement.py", "scan_mhra.py"):
        text = (root / "tools" / "ops" / name).read_text(encoding="utf-8")
        # 只看代码行：说明这件事的注释里当然可以提到 entities[0]（这一轮就是这么写下教训的）。
        code = [line for line in text.splitlines() if not line.lstrip().startswith("#")]
        assert not any("entities[0]" in line for line in code), f"{name} 不得按位置取实体"
