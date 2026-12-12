"""verdict() 的总述句：全部 OK 时必须说「全部在更新」，不能把 OK 算成停止。

第 222 轮：verdict() 用 `status != "OK"` 判 stale，而 rows() 在状态缺失时写
`UNKNOWN`。若探针只记 last_success 不记 status，全部源都会被算成「已停止」，
与「全部在更新」正好相反——这是 /sources 页唯一一句总述。
"""

from __future__ import annotations

from medradar.radar.source_health import verdict


def _payload(statuses: list[str]) -> dict:
    return {
        "available": True,
        "reason": "",
        "generated_at": "2026-12-12T00:00:00Z",
        "sources": [
            {"source_id": f"src{i}", "status": s, "failures": 0,
             "days_since": 0.1, "last_success": "2026-12-12T00:00:00Z",
             "known_dead": False, "needs": ""}
            for i, s in enumerate(statuses)
        ],
    }


def test_all_ok_says_all_updating():
    """全部 OK 时总述必须说「全部在更新」，且不出现「已停止」。"""
    sentence = verdict(_payload(["OK", "OK", "OK"]))
    assert "全部在更新" in sentence
    assert "已停止" not in sentence


def test_one_not_ok_counts_as_stopped():
    """一个非 OK 时，分母仍是全部源数，停止数只算那一个。"""
    sentence = verdict(_payload(["OK", "OK", "FAILED"]))
    assert "3 个数据源里 2 个在更新、1 个已停止" in sentence


def test_unavailable_payload_prints_reason_not_zero():
    """读不到状态时说「说不了」，不能编一个「0 个停止」。"""
    sentence = verdict({"available": False, "reason": "说不了：没有状态文件", "sources": []})
    assert "说不了" in sentence
    assert "全部在更新" not in sentence
