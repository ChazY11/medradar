"""第 208 轮：抽取队列必须**按公告日**排，不能按采集时间排。

实测（`tc` 2026-12-09）：`nih_reporter` 有 5,402 条观测、近 3 天进了 110 条，采集完全正常；
但事件停在 2026-09-17 达 83 天。不是上游没数据——全库 `award_notice_date` 最新到 2026-11-18。

原因：旧队列是 `ORDER BY o.first_observed_at DESC LIMIT ?`。最新采到的 120 条里有 104 条
`award_notice_date` 为空，它们把窗口占满，于是**采集早但公告日新的记录永远排不进去**——
不管跑多少轮、limit 调多大。这是死循环，不是慢。

改后实测：事件 126 → **218（+92）**，最新 2026-09-17 → 2026-09-28。
（那 5 条 09-23 / 10-26 / 11-18 仍未抽出，原因待查——已写进 KNOWN_ISSUES，不在本轮声称已解决。）
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_the_extraction_queue_is_ordered_by_the_payload_date():
    text = (ROOT / "medradar" / "intelligence" / "events" / "research.py").read_text(encoding="utf-8")
    start = text.index("def observations(")
    body = text[start:start + 1400]

    assert "json_extract(p, '$.award_notice_date')" in body, "必须按公告日排"
    assert "AS p" in body, "子查询要有别名，否则 json_extract 取不到列"
    # 采集时间可以作次序（同日再按采集时间），但不能是**唯一**排序键
    order = body[body.index("ORDER BY"):body.index("LIMIT ?")]
    assert "award_notice_date" in order, f"ORDER BY 必须含公告日：{order[:120]}"
