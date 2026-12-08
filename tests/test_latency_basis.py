"""第 173 轮：57% 的事件「算不了延迟」，其中 700 条本来算得了。

实测 2026-12-09（`tc`）：

    改前  算不了 712 条（uspto_patents 400 · usaspending_procurement 300 · nih_reporter 12）
    改后  算不了  12 条（只剩 nih_reporter）

两处立场修正，都是我自己先前写错的：

1. **专利**：第 159 轮把 `source_published_at` 设成 None，理由是「授权日不是发布时间」。对**已授权专利**这条不成立——
   授权文本就是在授权日公开的。400 条事件因此被算成"算不了"，而它们一直算得了。
2. **采购**：改用 FPDS 记录的 `payload.last_modified_date`，并**标明它是下界**：真实公开时刻 ≤ 记录修改时刻，
   所以算出来的延迟是"我们最多慢了多少"，不是精确值。仍然**不**用 `available_at`（取快照那天）——那是第 160 轮
   造出「300 条全是 12 小时」的原因。
"""

from pathlib import Path


def test_a_granted_patent_is_published_on_its_grant_date():
    module = (Path(__file__).resolve().parents[1] / "medradar" / "intelligence" / "events"
              / "patents_events.py").read_text(encoding="utf-8")

    assert "source_published_at=date," in module, "授权日要进事件，否则专利的延迟永远算不了"
    assert "source_published_at=None" not in module, "第 159 轮的判断已修正"
    assert "grant date" in module or "授权日" in module


def test_procurement_latency_is_labelled_as_a_lower_bound():
    module = (Path(__file__).resolve().parents[1] / "medradar" / "intelligence" / "events"
              / "procurement.py").read_text(encoding="utf-8")

    assert "def _fpds_modified(" in module, "要用 FPDS 的记录修改时间"
    assert '"latency_basis": "lower_bound_from_fpds_last_modified"' in module, "下界必须写在事件里"
    # 取快照那天不是发布时刻
    assert "source_published_at=str(row.get(\"available_at\")" not in module
    assert "source_published_at=None" not in module


def test_the_fpds_helper_returns_aware_timestamps_or_nothing():
    import json
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from medradar.intelligence.events.procurement import _fpds_modified

    assert _fpds_modified({"payload": json.dumps({"last_modified_date": "2026-07-06 11:34:37"})}) \
        == "2026-07-06T11:34:37Z"
    # 已经带时区的原样保留
    assert _fpds_modified({"payload": json.dumps({"last_modified_date": "2026-07-06T11:34:37+00:00"})}) \
        == "2026-07-06T11:34:37+00:00"
    # 拿不到就是 None，不猜
    assert _fpds_modified({"payload": None}) is None
    assert _fpds_modified({"payload": "not json"}) is None
