"""The measuring tool has to run from a checkout, and a missing input has to name itself.

`python tools/ops/recall_baseline.py` — the command a reader runs to get the number the founder measures
(discovery rate, disclosure → discovery latency) — ended in a traceback in any checkout that is not the
production box, because the sample file's default was the absolute path
`/srv/medradar/radar/app/docs/radar/RECALL_BASELINE_V0.json`. Measured 2026-12-20 in this repository:
`--db` given, baseline omitted →

    FileNotFoundError: [Errno 2] No such file or directory:
      '/srv/medradar/radar/app/docs/radar/RECALL_BASELINE_V0.json'

The sample file is tracked at `docs/radar/RECALL_BASELINE_V0.json`; it belongs next to the code. And the
ledger default ignores `MEDRADAR_RADAR_DIR`, which ~15 other tools in `tools/` honour, so on a box whose data
directory is set that way the tool looked at a ledger that is not there.

A missing input used to surface as `sqlite3.OperationalError: unable to open database file` or
`FileNotFoundError`. Worse, an empty ledger is a **plausible answer**: every sample row would read 「未发现」
and the report would print `发现率 0.0%` — a coverage claim produced by a path mistake. So a missing ledger is
refused with exit 2 and its path in the message, and nothing is created at that path.
"""
from __future__ import annotations

import os
import sqlite3
import subprocess
import sys
from pathlib import Path

from tools.ops.recall_baseline import DEFAULT_BASELINE, DEFAULT_DB, main

_ROOT = Path(__file__).resolve().parent.parent
_TOOL = _ROOT / "tools" / "ops" / "recall_baseline.py"

_SCHEMA = """
CREATE TABLE observation (observation_id TEXT, source TEXT, title TEXT,
                          first_observed_at TEXT, event_at TEXT, published_at TEXT);
CREATE TABLE intel_event (event_id TEXT, event_type TEXT, title TEXT,
                          first_detected_at TEXT, event_date TEXT);
"""


def _ledger(tmp_path: Path) -> Path:
    """One Masimo Rad-97 recall: disclosed 2024-02-20, first observed 2024-02-25 → 5.0 days."""
    db = tmp_path / "radar.db"
    connection = sqlite3.connect(db)
    connection.executescript(_SCHEMA)
    connection.execute(
        "INSERT INTO observation VALUES ('obs-1','openfda_recall','Masimo Rad-97 recall',"
        " '2024-02-25T00:00:00Z','2024-02-20T00:00:00Z','2024-02-20T00:00:00Z')")
    connection.commit()
    connection.close()
    return db


def test_the_default_baseline_is_the_tracked_file_in_this_repository():
    """Not the path of one machine's deploy layout — the file that ships with the code."""
    assert Path(DEFAULT_BASELINE) == _ROOT / "docs" / "radar" / "RECALL_BASELINE_V0.json"
    assert Path(DEFAULT_BASELINE).is_file(), "the default sample file does not exist in this checkout"


def test_the_default_ledger_follows_the_radar_directory_variable(tmp_path, monkeypatch):
    """`MEDRADAR_RADAR_DIR` is the convention the other tools read; this one ignored it."""
    # The default is a directory plus `radar.db`; which directory is the bar's convention, not this tool's.
    assert Path(DEFAULT_DB).name == "radar.db"
    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    proc = subprocess.run([sys.executable, str(_TOOL), "--json"], capture_output=True, text=True, env=dict(os.environ))
    # The ledger does not exist there yet, so the run is refused with the path it looked for - and the path
    # shown is the one the variable names, not the hardcoded box default.
    assert proc.returncode == 2
    assert str(tmp_path / "radar.db") in proc.stderr
    assert "/srv/medradar/data/radar" not in proc.stderr


def test_the_tool_runs_end_to_end_without_a_baseline_argument(tmp_path, capsys):
    """The whole point: no `--baseline`, and the report still comes out."""
    db = _ledger(tmp_path)
    assert main(["--db", str(db)]) == 0
    out = capsys.readouterr().out
    assert "同事件发现 1/10" in out, out
    assert "5.0 天（published_at→first_observed_at）" in out, out


def test_a_missing_ledger_is_named_and_no_empty_ledger_is_created(tmp_path, capsys):
    """A path mistake must not print `发现率 0.0%` — that is a coverage claim, not a query note."""
    missing = tmp_path / "radar.db"
    assert main(["--db", str(missing)]) == 2
    captured = capsys.readouterr()
    assert str(missing) in captured.err
    assert "MEDRADAR_RADAR_DIR" in captured.err, "the message has to name the knob that changes the path"
    assert not missing.exists(), "the tool created an empty ledger at a path that had none"
    assert captured.out == "", "nothing was reported, so nothing may be printed on stdout"


def test_a_missing_baseline_is_named(tmp_path, capsys):
    db = _ledger(tmp_path)
    absent = tmp_path / "no-such-baseline.json"
    assert main(["--db", str(db), "--baseline", str(absent)]) == 2
    captured = capsys.readouterr()
    assert str(absent) in captured.err
    assert "--baseline" in captured.err
