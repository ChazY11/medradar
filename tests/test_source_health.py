"""verdict() 的「等 N 个」：只列前 3 个时必须说清还有几个。

第 425 轮修过这条（never[:3] 只列 3 个，读者会把 3 当成全部），
但当时没有测试守住它——删掉 more 那行，测试仍全绿。这条测试补上。
"""

from __future__ import annotations

from medradar.radar.source_health import verdict


def _payload(never_count: int) -> dict:
    sources = [{"source_id": f"dead_{i}", "status": "FAILED", "days_since": None,
                "last_success": "", "known_dead": False, "needs": "", "failures": 1}
               for i in range(never_count)]
    sources.append({"source_id": "ok_one", "status": "OK", "days_since": 0.1,
                    "last_success": "2026-12-13T00:00:00Z", "known_dead": False,
                    "needs": "", "failures": 0})
    return {"available": True, "reason": "", "generated_at": "2026-12-13T00:00:00Z",
            "sources": sources}


def test_verdict_says_how_many_never_succeeded_beyond_three():
    """4 个从未成功的源：只列前 3 个，必须写「等 4 个」，否则读者把 3 当成全部。"""
    text = verdict(_payload(4))
    assert "等 4 个" in text, text
    assert "dead_0" in text and "dead_2" in text, text
    assert "dead_3" not in text, text


def test_verdict_omits_etc_when_exactly_three():
    """恰好 3 个时全部列出，不得出现「等 N 个」这种多余补语。"""
    text = verdict(_payload(3))
    assert "等" not in text, text
    for i in range(3):
        assert f"dead_{i}" in text, text
