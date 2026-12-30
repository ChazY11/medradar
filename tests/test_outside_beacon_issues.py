r"""Reachability and soft-gate failures are separate facts in the outside monitor."""
from __future__ import annotations

import json
import time

from medradar.radar.pages import _outside_block, _outside_issues, _outside_sentence, _outside_verdict
from medradar.radar.voice import stray_numbers


def _reachable_with_streak(**overrides):
    state = {
        "observer": "tc2 (Nanjing)",
        "received_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "streak": 4,
        "failing": None,
        "routes": {
            "/": {"status": 200, "last_ms": 677, "median_ms": 677, "warm_ms": 401},
            "/areas": {"status": 200, "last_ms": 388, "median_ms": 388, "warm_ms": 1428},
            "/sources": {"status": 200, "last_ms": 778, "median_ms": 778, "warm_ms": 0},
            "/ops": {"status": 200, "last_ms": 1240, "median_ms": 1240, "warm_ms": 1119},
        },
        "issues": ["/areas warm 1.43s > 1.0s", "/ops warm 1.12s > 1.0s"],
    }
    state.update(overrides)
    return state


def test_four_reachable_routes_with_quality_streak_never_say_only_four_passed():
    state = _reachable_with_streak()
    sentence, passed, name, facts = _outside_sentence(state, 0.2)
    assert name == "failing" and passed is True
    assert facts == {"total": 4, "ok": 4, "streak": 4, "minutes": 0}
    assert sentence == "站外看：4 条路由本次都可达，但观测点已连续 4 次记录到未达标项。"
    assert "只有 4 条通过" not in sentence and "没通过" not in sentence
    assert stray_numbers(sentence, facts) == []
    html = _outside_verdict(state, 0.2)
    assert "都可达" in html and "连续 4 次记录到未达标项" in html
    assert "只有 4 条通过" not in html


def test_actual_partial_route_failure_keeps_the_existing_truthful_sentence():
    state = _reachable_with_streak(
        streak=3, failing="/ops",
        routes={"/": {"status": 200}, "/ops": {"status": 503}}, issues=[],
    )
    sentence, passed, name, facts = _outside_sentence(state, 0.2)
    assert name == "failing" and passed is True
    assert "2 条路由里只有 1 条通过" in sentence and "连续 3 次" in sentence
    assert stray_numbers(sentence, facts) == []


def test_no_route_results_with_quality_streak_does_not_claim_all_zero_passed():
    sentence, passed, name, facts = _outside_sentence({"routes": {}, "streak": 2}, 0.1)
    assert name == "failing" and passed is True
    assert "没有读到路由结果" in sentence and "连续 2 次记录到未达标项" in sentence
    assert "0 条通过" not in sentence
    assert stray_numbers(sentence, facts) == []


def test_issue_list_is_bounded_trimmed_and_typed():
    raw = [" /areas warm 1.43s > 1.0s ", "", 7, None, "  "] + [f"item-{i}" for i in range(12)]
    issues = _outside_issues({"issues": raw})
    assert len(issues) == 8
    assert issues[0] == "/areas warm 1.43s > 1.0s"
    assert issues[-1] == "item-6"
    assert _outside_issues({"issues": "not-a-list"}) == []
    assert _outside_issues({}) == []
    assert _outside_issues({"issues": ["x" * 300]})[0] == "x" * 240


def test_ops_page_names_and_escapes_the_real_failed_soft_checks(tmp_path):
    state = _reachable_with_streak(
        issues=["/areas warm 1.43s > 1.0s", "<script>alert(1)</script>"],
    )
    (tmp_path / "outside_probe.json").write_text(json.dumps(state), encoding="utf-8")
    page = _outside_block(tmp_path)
    assert "4 条路由本次都可达" in page
    assert "最近一轮未达标项" in page
    assert "/areas warm 1.43s &gt; 1.0s" in page
    assert "<script>" not in page and "&lt;script&gt;" in page
    assert page.count(">ok<") == 4
    assert ">FAIL<" not in page


def test_old_beacon_without_issues_stays_truthful_and_adds_no_invented_detail(tmp_path):
    state = _reachable_with_streak()
    state.pop("issues")
    (tmp_path / "outside_probe.json").write_text(json.dumps(state), encoding="utf-8")
    page = _outside_block(tmp_path)
    assert "4 条路由本次都可达" in page
    assert "最近一轮未达标项" not in page
