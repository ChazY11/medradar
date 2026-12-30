"""R195: WAL guard watches earlier (128 MiB) and more often (1 min) without unsafe busy handling."""
from __future__ import annotations

import importlib.util
from pathlib import Path
import sqlite3
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "deploy" / "ops" / "wal_guard.py"
DROPIN = ROOT / "deploy" / "systemd" / "medradar-wal-guard.timer.d" / "10-burst-cadence.conf"
DESCRIPTION = ROOT / "deploy" / "systemd" / "medradar-wal-guard.service.d" / "10-threshold-description.conf"


def _module():
    spec = importlib.util.spec_from_file_location("radar_wal_guard", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _keeper_and_wal(tmp_path):
    db = tmp_path / "radar.db"
    con = sqlite3.connect(str(db))
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA wal_autocheckpoint=0")
    con.execute("CREATE TABLE t (id INTEGER PRIMARY KEY, payload TEXT)")
    con.executemany("INSERT INTO t(payload) VALUES (?)", [("x" * 500,) for _ in range(600)])
    con.commit()
    return con, db


def test_defaults_watch_at_128_mib_and_busy_is_not_a_fatal_error():
    guard = _module()
    assert guard.DEFAULT_THRESHOLD_MB == 128.0
    assert guard.DEFAULT_BUSY_TIMEOUT_MS == 15_000
    assert guard.DEFAULT_DB == "/srv/medradar/data/radar/radar.db"


def test_below_threshold_skips_and_leaves_wal_untouched(tmp_path):
    guard = _module()
    keeper, db = _keeper_and_wal(tmp_path)
    try:
        before = guard.size_mb(Path(str(db) + "-wal"))
        assert before > 0
        result = guard.run_guard(db, threshold_mb=1000.0, busy_timeout_ms=100)
        assert result["action"] == "skip"
        assert result["before_mb"] == before and result["after_mb"] == before
        assert Path(str(db) + "-wal").stat().st_size > 0
    finally:
        keeper.close()


def test_threshold_reached_truncates_wal_after_safe_checkpoint(tmp_path):
    guard = _module()
    keeper, db = _keeper_and_wal(tmp_path)
    try:
        before = guard.size_mb(Path(str(db) + "-wal"))
        assert before > 0.01
        result = guard.run_guard(db, threshold_mb=0.01, busy_timeout_ms=500)
        assert result["action"] == "truncated"
        assert result["busy"] == 0 and result["checkpoint"][0] == 0
        assert result["after_mb"] == 0.0
        assert int(guard.size_mb(Path(str(db) + "-wal")) * 1048576) == 0
    finally:
        keeper.close()


def test_busy_reader_defers_then_wal_is_cleared_for_next_run(tmp_path):
    guard = _module()
    keeper, db = _keeper_and_wal(tmp_path)
    try:
        keeper.execute("BEGIN")
        assert keeper.execute("SELECT count(*) FROM t").fetchone()[0] == 600
        writer = sqlite3.connect(str(db))
        writer.execute("PRAGMA wal_autocheckpoint=0")
        writer.executemany("INSERT INTO t(payload) VALUES (?)", [("y" * 500,) for _ in range(400)])
        writer.commit()
        writer.close()
        busy = guard.run_guard(db, threshold_mb=0.01, busy_timeout_ms=40)
        assert busy["action"] == "deferred_busy" and busy["busy"] == 1
        assert busy["after_mb"] > 0
        keeper.rollback()
        # Keep one idle connection open so SQLite's last-connection close does not
        # auto-checkpoint behind our back; the guard retry must do the truncation.
        anchor = sqlite3.connect(str(db))
        try:
            keeper.close()
            retry = guard.run_guard(db, threshold_mb=0.01, busy_timeout_ms=500)
            # SQLite may auto-clear on the blocker's exit; otherwise this tick truncates.
            assert retry["action"] in ("truncated", "skip") and retry["after_bytes"] == 0
        finally:
            anchor.close()
    finally:
        try:
            keeper.close()
        except sqlite3.Error:
            pass


def test_cli_truncated_log_and_invalid_database_typed_error(tmp_path):
    keeper, db = _keeper_and_wal(tmp_path)
    try:
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--db", str(db), "--threshold-mb", "0.01", "--busy-timeout-ms", "500"],
            capture_output=True, text=True, timeout=20,
        )
        assert proc.returncode == 0
        assert proc.stdout.startswith("wal_guard: ") and "-> 0.0 MB checkpoint=(0," in proc.stdout
    finally:
        keeper.close()
    bad = tmp_path / "bad.db"
    bad.write_bytes(b"not a sqlite database")
    Path(str(bad) + "-wal").write_bytes(b"x" * 30000)
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), "--db", str(bad), "--threshold-mb", "0.01", "--busy-timeout-ms", "50"],
        capture_output=True, text=True, timeout=20,
    )
    assert proc.returncode == 1 and "wal_guard: checkpoint error" in proc.stdout


def test_timer_dropin_is_ascii_lf_and_restores_one_minute_cadence():
    raw = DROPIN.read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf") and b"\r\n" not in raw
    lines = [line.strip() for line in raw.decode("ascii").splitlines() if line.strip() and not line.startswith("#")]
    assert lines == ["[Timer]", "OnUnitActiveSec=", "OnUnitActiveSec=1min", "AccuracySec=10s"]


def test_service_description_matches_active_threshold_and_cadence():
    raw = DESCRIPTION.read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf") and b"\r\n" not in raw
    lines = [line.strip() for line in raw.decode("ascii").splitlines() if line.strip() and not line.startswith("#")]
    assert lines == ["[Unit]", "Description=MedRadar WAL guard (checkpoint radar.db WAL at or above 128 MiB; one-minute burst cadence)"]
