"""`EventStore.upsert` has three outcomes. The counter must not assume two.

第 313 轮实测（生产，`events_scan.jsonl`）：

    news  ok= False  stored= 0  found=0 new=0 upd=0

而单独跑就炸：

    File "tools/ops/scan_news_leads.py", line 50, in main
        bucket[counts] += 1
    KeyError: 'verified'

`store.upsert()` 的返回值有三种（实测 `store.py` 的 `return` 行）：

    inserted   新事件
    verified   已存在且内容未变，只推 last_verified_at
    updated    已存在且内容变了

原代码写死 `{"inserted": 0, "updated": 0}` 再 `bucket[counts] += 1`，
所以**一条"见过但没变"的新闻就足以让整条车道崩掉**——而账本里只写 `found=0`，
看不出是崩溃还是没料。加上当时它被节拍闸门压成一天一次，这个 bug 藏了很久。
"""

from __future__ import annotations

from tools.ops.scan_news_leads import describe, tally


def test_a_third_outcome_does_not_raise():
    bucket: dict[str, int] = {}
    for outcome in ("inserted", "verified", "updated", "verified", "verified"):
        tally(bucket, outcome)
    assert bucket == {"inserted": 1, "verified": 3, "updated": 1}


def test_the_description_lists_every_outcome_that_happened():
    text = describe({"inserted": 2, "verified": 9})
    assert "inserted 2" in text
    assert "verified 9" in text
    assert "updated" not in text          # 没发生的不要写出来


def test_an_unknown_future_outcome_is_counted_not_dropped():
    bucket: dict[str, int] = {}
    tally(bucket, "skipped_by_rule")
    assert bucket["skipped_by_rule"] == 1
    assert "skipped_by_rule 1" in describe(bucket)


def test_an_empty_bucket_says_so_instead_of_printing_nothing():
    assert describe({}) == "无变化"
