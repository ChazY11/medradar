"""R57: a check that never fires still prints OK - so the indicator needs its own trust check.

R56 proved all four `verification_coverage` branches fire on a copy of the real ledger. That proof lived only inside a
tool: nothing read it, so if a branch silently stopped firing, the coverage table would go on printing `OK` for every
source and the health check would be happily green. This makes the proof itself a check.

Three outcomes, and the middle one is the point:

    PASS          the daily proof ran within 48 h and all four branches fired
    FAIL (MAJOR)  a branch did not fire -> the indicator cannot be trusted, say so loudly
    UNDETERMINED  no proof, or an old one -> we did not check, which is not the same as broken
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from medradar.radar.health import COVERAGE_PROOF_STALE_HOURS, FAIL, PASS, UNDETERMINED, _coverage_trust

NOW = datetime(2026, 12, 11, 8, 0, tzinfo=timezone.utc)


def _proof(path: Path, *, hours_ago: float, all_fired: bool, missing: list[str] | None = None) -> Path:
    branch = lambda name, ok: {"branch": name, "expected": name, "got": name if ok else "OTHER",
                               "ok": ok, "note": ""}  # noqa: E731
    items = [branch(name, all_fired) for name in ("STALE-HEAD", "QUIET-UPSTREAM", "feed-hit-rate", "RETIRED")]
    path.write_text(json.dumps({
        "checked_at": (NOW - timedelta(hours=hours_ago)).isoformat(timespec="seconds"),
        "all_fired": all_fired,
        "branches": items,
        "missing": missing or [],
    }, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def test_a_fresh_all_fired_proof_is_a_pass(tmp_path: Path):
    check = _coverage_trust(_proof(tmp_path / "p.json", hours_ago=3, all_fired=True), NOW)
    assert check["id"] == "coverage_trust"
    assert check["status"] == PASS
    assert "可以看" in check["detail"]


def test_a_branch_that_did_not_fire_is_a_major_failure(tmp_path: Path):
    check = _coverage_trust(_proof(tmp_path / "p.json", hours_ago=3, all_fired=False,
                                   missing=["feed-hit-rate"]), NOW)
    assert check["status"] == FAIL
    assert check["severity"] == "MAJOR"
    assert "feed-hit-rate" in check["detail"]
    assert "不能算数" in check["detail"]


def test_a_missing_proof_is_unknown_not_pass(tmp_path: Path):
    check = _coverage_trust(tmp_path / "absent.json", NOW)
    assert check["status"] == UNDETERMINED
    assert "不作判定" in check["detail"]


def test_a_stale_proof_is_unknown_not_pass(tmp_path: Path):
    check = _coverage_trust(_proof(tmp_path / "p.json", hours_ago=COVERAGE_PROOF_STALE_HOURS + 1,
                                   all_fired=True), NOW)
    assert check["status"] == UNDETERMINED
    assert "已过期" in check["detail"]


def test_an_unreadable_proof_is_unknown(tmp_path: Path):
    broken = tmp_path / "bad.json"
    broken.write_text("{not json", encoding="utf-8")
    assert _coverage_trust(broken, NOW)["status"] == UNDETERMINED
