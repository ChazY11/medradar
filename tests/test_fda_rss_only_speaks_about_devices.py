"""FDA 的综合 RSS 里没有器械——这道筛必须继续筛掉，而不是为了有产出就放宽。

第 306 轮实测（2026-12-12，两条 feed 各 20 条）：

    fda_press    前 10 条全是药品/生物制品批准（罕见脑瘤、肌营养不良、乳腺癌激素治疗…）
    fda_recalls  食品与兽药召回（麦片、饼干粉、宠物麻醉剂…）

于是「接上 FDA RSS 就有 C 网络 live」是错的：**200 不等于情报**。
这份测试把判定钉在**标题语义**上，而不是钉在"接了几条源"上：

* 药品批准 → 丢掉（不是器械）
* 食品召回 → 丢掉
* 器械清关公告 → 收，且 event_type = regulatory_approval
* 器械召回 → 收，且 event_type = safety_event

如果哪天有人为了让 C 网络"有数"而放宽 `_DEVICE`，这些测试会先红。
"""

from __future__ import annotations

from medradar.intelligence.events.fda_rss import events_from_items


def _item(title: str, day: str = "2026-12-09") -> dict:
    return {"title": title, "url": f"https://www.fda.gov/x/{day}", "published": f"{day}T12:00:00+00:00"}


def test_a_device_clearance_press_release_becomes_a_regulatory_approval():
    items = [_item("FDA Clears First Implantable Device for Heart Failure Monitoring")]
    events = events_from_items("fda_press", items)
    assert len(events) == 1
    assert events[0].event_type == "regulatory_approval"
    assert events[0].source_published_at.startswith("2026-12-09")


def test_a_drug_approval_is_dropped_even_though_it_says_approval():
    """实测：前 10 条新闻稿全是这一类。它们说 approv*，但与器械无关。"""
    items = [_item("FDA Approves First Drug to Treat Neurological Symptoms of Gaucher Disease")]
    assert events_from_items("fda_press", items) == []


def test_a_food_recall_is_dropped_even_though_it_says_recall():
    items = [_item("Post Consumer Brands Recalls Select Cereal Products Due to Potential Health Risk")]
    assert events_from_items("fda_recalls", items) == []


def test_a_device_recall_becomes_a_safety_event():
    items = [_item("Medtronic Recalls Insulin Pump Infusion Sets Due to Device Malfunction")]
    events = events_from_items("fda_recalls", items)
    assert len(events) == 1
    assert events[0].event_type == "safety_event"


def test_the_published_time_is_the_source_time_not_our_run_time():
    """相位（live/backfill）由这个字段导出，写错就等于伪造时效。"""
    items = [_item("FDA Clears Implantable Stent for Peripheral Artery Disease", "2026-12-01")]
    events = events_from_items("fda_press", items)
    assert events[0].source_published_at.startswith("2026-12-01")
    assert events[0].event_date == "2026-12-01"
