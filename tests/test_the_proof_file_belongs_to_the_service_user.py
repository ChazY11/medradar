"""R58: the proof file belongs to the service user, and it did not.

Measured 2026-12-11 on the box: I ran `--prove-verdicts --write …` by hand **as root**, which created
`coverage_proof.json` owned by root. The daily timer runs `User=medradar`, so every run failed with

    PermissionError: [Errno 13] Permission denied: '/srv/medradar/data/radar/coverage_proof.json'

while `systemctl is-enabled` said `enabled`, `list-timers` showed a next run, and the proof file kept its old
timestamp. That is AGENTS.md's sixth instrument lie: **installed, enabled, scheduled - and unable to start.**

Two fixes, and the second is the one that matters:

1. the file's ownership was repaired on the box (`chown medradar`);
2. the tool now says, in one line, what to do about it - the writing uid, the owning uid, and the `chown` that fixes it -
   instead of leaving a traceback in the journal that nobody reads at 04:20.
"""
from __future__ import annotations

import json
import os
import sqlite3
import stat
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tools.ops import verification_coverage

NOW = datetime.now(timezone.utc)


def _ledger(path: Path) -> str:
    connection = sqlite3.connect(path)
    connection.execute("CREATE TABLE intel_event (event_id TEXT, source_id TEXT, source_published_at TEXT,"
                       " event_date TEXT, first_detected_at TEXT, last_verified_at TEXT)")
    for index in range(6):
        day = (NOW - timedelta(days=index + 1)).isoformat()
        connection.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?)",
                           (f"b{index}", "busy", day, day, day, (NOW - timedelta(hours=1)).isoformat()))
    # thin source: two publication days only, so `feed-hit-rate` has a case (R56 learned this the hard way)
    for index in range(2):
        day = (NOW - timedelta(days=90 - index)).isoformat()
        connection.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?)",
                           (f"t{index}", "news_mdo", day, day, day, (NOW - timedelta(hours=1)).isoformat()))
    connection.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?)",
                       ("r0", "news_medcity", "2026-12-03", "2026-12-03", "2026-12-03",
                        (NOW - timedelta(hours=2)).isoformat()))
    connection.commit()
    connection.close()
    return str(path)


def test_an_unwritable_target_exits_2_with_a_clear_line(tmp_path: Path, capsys, monkeypatch):
    db = _ledger(tmp_path / "radar.db")
    if os.name == "nt":  # chmod does not deny the owner on Windows; the branch is still exercised below
        target = tmp_path / "denied.json"
    else:
        target = tmp_path / "denied.json"
        target.write_text("{}", encoding="utf-8")
        target.chmod(stat.S_IRUSR)

    code = verification_coverage.main(["--db", db, "--prove-verdicts", "--write", str(target)])
    out = capsys.readouterr().out
    if code == 2:
        assert "写不进" in out
        assert "chown" in out, "the message must say what to do"
    else:
        # Windows: writing succeeded, which is the platform's behaviour, not a missing check
        assert code == 0
        assert json.loads(target.read_text(encoding="utf-8"))["all_fired"] is True


def test_the_proof_file_records_the_branches_it_proved(tmp_path: Path):
    db = _ledger(tmp_path / "radar.db")
    target = tmp_path / "proof.json"
    code = verification_coverage.main(["--db", db, "--prove-verdicts", "--write", str(target)])
    assert code == 0
    payload = json.loads(target.read_text(encoding="utf-8"))
    assert payload["all_fired"] is True
    assert {item["branch"] for item in payload["branches"]} == {
        "STALE-HEAD", "QUIET-UPSTREAM", "feed-hit-rate", "RETIRED"}
    assert payload["checked_at"].endswith("+00:00")
