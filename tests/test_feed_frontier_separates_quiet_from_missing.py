"""`found=0` has two meanings. Only one of them is a defect.

第 314 轮实测（生产账本）：`rss_media` 连续多轮 `found=0 new=0 upd=0`。这句话读不出区别：

    上游最近没发新文   → 我们没问题，源本来就低频
    我们漏抓了         → 真缺陷，账本看起来一模一样

`feed_frontier.py` 把「上游最新发布日 − 库里最新事件日」变成一个数：

    0  天  → 追平；`found=0` 是"上游安静"
    >2 天 → 落后，查扫描器或过滤规则
    —      → 缺可比日期（没收到过，或条目没有 pubDate），**不猜**

实测三条媒体 feed 当天都是 0 天（MPO 2026-10-30 / ODT 2026-11-25 / DeviceTalks 2026-11-20，
逐条与库里相同）——它们只是不常发文。
"""

from __future__ import annotations

import sqlite3
from datetime import date

from tools.ops.feed_frontier import _day, newest_stored, semantic_frontier


def _db(tmp_path) -> str:
    path = tmp_path / "radar.db"
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE intel_event (source_id TEXT, event_date TEXT)")
    conn.executemany("INSERT INTO intel_event VALUES (?,?)", [
        ("news_mpo", "2026-10-30"),
        ("news_odt", "2026-11-25"),
        ("news_odt", "2026-11-20"),
    ])
    conn.commit()
    conn.close()
    return str(path)


def test_the_newest_stored_date_is_per_source(tmp_path):
    stored = newest_stored(_db(tmp_path))
    assert stored["news_mpo"] == "2026-10-30"
    assert stored["news_odt"] == "2026-11-25"   # 取最大，不是最后一行


def test_a_source_never_received_is_absent_not_zero(tmp_path):
    """没收到过 ≠ 落后 0 天。前者要接源，后者没问题——两个动作。"""
    stored = newest_stored(_db(tmp_path))
    assert "news_devicetalks" not in stored


def test_dates_parse_only_when_they_are_dates():
    assert _day("2026-11-25T15:23:38") == date(2026, 11, 25)
    assert _day("") is None
    assert _day(None) is None
    assert _day("昨天") is None


def test_behind_days_is_the_difference_people_act_on():
    upstream, ours = _day("2026-11-25"), _day("2026-11-20")
    assert (upstream - ours).days == 5


def test_the_leads_lane_frontier_ignores_items_it_would_not_store():
    """第 314 轮实测（news_mdo）：上游 2026-09-17 那几条是研究/人事/3D 打印，
    `lead_events` 一条都不收，库里最新停在 09-11。用**原始头条**比会永远显示"落后 6 天"——
    量错了对象。车道的语义前沿才是该比的数。"""
    items = [
        {"title": "Yale-led study finds wearable sensors match motion capture", "published": "2026-09-17T18:15:17"},
        {"title": "UltiMaker and Bioactivx advance on-demand 3D-printed wound care", "published": "2026-09-17T05:36:13"},
    ]
    frontier, lane = semantic_frontier("news_mdo", items)
    assert lane.startswith("leads")
    assert frontier == "" or frontier < "2026-09-17"


def test_a_transaction_item_moves_the_leads_frontier():
    items = [{"title": "Stryker acquires Inari Medical in $4.9 billion deal",
              "url": "https://example.test/a", "published": "2026-09-17T10:00:00"}]
    frontier, lane = semantic_frontier("news_mdo", items)
    assert lane.startswith("leads")
    assert frontier.startswith("2026-09-17")
