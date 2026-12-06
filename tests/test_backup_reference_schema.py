"""A backup that cannot restore the current schema is not a backup.

K-12, measured 2026-12-05: `check()` returned `ok` for a two-day-old snapshot while the live store had
gained fifteen tables since - `pma_approval`, `trial_official`, `company_spelling` and the FTS indexes.
Counting rows in `udi_device` proves one table is readable; it says nothing about tables that did not
exist when the check was written.

The first draft of this test hand-made a snapshot with two tables and then ran `take()`, which copied
all three - so `missing` was `[]` and the test proved nothing while passing. The comparison only means
something when the source gains a table *after* a snapshot was taken, which is what these do.
"""

from __future__ import annotations

import importlib.util
import os
import sqlite3
import time
from pathlib import Path

TOOL = Path(__file__).resolve().parents[1] / "tools" / "backup_reference.py"
_spec = importlib.util.spec_from_file_location("backup_reference_under_test", TOOL)
backup = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(backup)


def _touch_old(path: Path, days: int) -> None:
    stamp = time.time() - days * 86400
    os.utime(path, (stamp, stamp))


def test_check_fails_when_the_snapshot_lacks_a_table_the_source_has(tmp_path):
    source = tmp_path / "source.db"
    dest = tmp_path / "backups"
    dest.mkdir()

    con = sqlite3.connect(str(source))
    con.execute("CREATE TABLE udi_device (a INTEGER)")
    con.execute("INSERT INTO udi_device VALUES (1)")
    con.commit()

    # a snapshot taken today, with only the one table
    snapshot = dest / "reference-20261205T000000Z.db"
    snap = sqlite3.connect(str(snapshot))
    snap.execute("CREATE TABLE udi_device (a INTEGER)")
    snap.execute("INSERT INTO udi_device VALUES (1)")
    snap.commit()
    snap.close()

    # the store then gains two tables - the real case
    con.execute("CREATE TABLE pma_approval (a INTEGER)")
    con.execute("CREATE TABLE trial_official (a INTEGER)")
    con.commit()
    con.close()

    report = backup.check(str(source), str(dest), max_age_days=10)
    assert report["verdict"] == "fail", report
    assert report["tables"]["missing"] == ["pma_approval", "trial_official"]
    assert "缺 2 张表" in report["reason"]


def test_check_passes_when_the_snapshot_carries_the_whole_schema(tmp_path):
    source = tmp_path / "source.db"
    dest = tmp_path / "backups"
    dest.mkdir()

    con = sqlite3.connect(str(source))
    con.execute("CREATE TABLE udi_device (a INTEGER)")
    con.execute("CREATE TABLE pma_approval (a INTEGER)")
    con.execute("INSERT INTO udi_device VALUES (1)")
    con.commit()
    con.close()

    report = backup.take(str(source), str(dest), keep=1)
    assert report["verdict"] == "ok"
    assert report["tables"]["missing"] == []

    checked = backup.check(str(source), str(dest), max_age_days=10)
    assert checked["verdict"] == "ok", checked
    assert checked["tables"]["source"] == checked["tables"]["snapshot"]
