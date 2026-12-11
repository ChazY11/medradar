"""R60: the last check without a falsification - `upstream_lag`.

R55-R59 proved the coverage branches and the supply verdicts. `upstream_lag` was the only one left: it consumes a probe
file written by a timer, so the interesting question is not "does the JSON parse" but "when the file says a source is
behind, does the health check actually fail".

These cases build copies of a real-shaped probe and ask `health._upstream_lag` what it thinks. The probe shape below is
the one the timer writes (`checked_at`, `rows[].source/upstream_newest/ledger_newest/verdict/upstream_ahead_days`).
"""
from __future__ import annotations

import json
import shutil
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from medradar.radar.health import FAIL, PASS, UNDETERMINED, _upstream_lag
from tools.ops.upstream_lag import prove_verdicts

NOW = datetime.now(timezone.utc)


class _Ledger:
    def __init__(self, directory: Path) -> None:
        self.path = directory / "radar.db"


def _probe(path: Path, *, verdicts: list[str], checked_at: str | None = None) -> str:
    payload = {
        "checked_at": checked_at or NOW.isoformat(timespec="seconds"),
        "rows": [
            {"source": f"src{index}", "upstream_newest": "2026-12-11", "ledger_newest": "2026-12-11",
             "verdict": verdict, "upstream_ahead_days": 0 if verdict == "SAME" else 12, "error": None}
            for index, verdict in enumerate(verdicts)
        ],
    }
    path.write_text(json.dumps(payload, ensure_ascii=False) + "\n", encoding="utf-8")
    return str(path)


def test_every_upstream_verdict_can_fire(tmp_path: Path):
    target = _probe(tmp_path / "upstream_lag.json", verdicts=["SAME", "SAME"])
    results = prove_verdicts(target)
    branches = {item["branch"]: item for item in results}
    assert set(branches) == {"all SAME -> PASS", "one BEHIND -> FAIL",
                             "stale probe -> UNDETERMINED", "no probe -> UNDETERMINED"}
    for branch, item in branches.items():
        assert item["ok"], f"{branch} did not fire: {item}"


def test_a_probe_saying_behind_makes_the_check_fail(tmp_path: Path):
    target = _probe(tmp_path / "upstream_lag.json", verdicts=["BEHIND", "SAME"])
    check = _upstream_lag(_Ledger(tmp_path), NOW)
    assert check["status"] == FAIL
    assert check["severity"] == "MAJOR"
    assert "src0" in check["detail"]


def test_an_old_probe_is_unknown_not_pass(tmp_path: Path):
    _probe(tmp_path / "upstream_lag.json", verdicts=["SAME"], checked_at="2020-01-01T00:00:00+00:00")
    check = _upstream_lag(_Ledger(tmp_path), NOW)
    assert check["status"] == UNDETERMINED
    assert "h ago" in check["detail"] and "no verdict is claimed" in check["detail"]


def test_a_missing_probe_is_unknown_not_pass(tmp_path: Path):
    check = _upstream_lag(_Ledger(tmp_path), NOW)
    assert check["status"] == UNDETERMINED


def test_the_proof_never_writes_the_live_probe(tmp_path: Path):
    target = _probe(tmp_path / "upstream_lag.json", verdicts=["SAME", "SAME"])
    before = Path(target).read_text(encoding="utf-8")
    prove_verdicts(target)
    assert Path(target).read_text(encoding="utf-8") == before
