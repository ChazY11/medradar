"""Two nights were lost to a full disk that the nightly knew how to clean up but did not try.

Measured 2026-12-13 (round 326), `nightly.jsonl`:

    2026-12-11T20:22:43  disk preflight  fail  "free_gb": 3.68
    2026-12-11T20:22:43  aborted         fail  status 1 · 最后一步：disk preflight
    2026-12-12T20:22:46  disk preflight  fail  "free_gb": 2.70
    2026-12-12T20:22:46  aborted         fail  status 1 · 最后一步：disk preflight

The preflight is *right* to refuse to write on a full disk — the defect is that it refused without
first taking back space it already knew how to take back: a 1.36 GB never-checkpointed WAL, yesterday's
radar backup (another copy exists in `var/backup`), a three-week-old restore drill, and 520 MB of
rotated journals. Reclaiming those turned `3.9 GB` into `7.3 GB` and the same check passed.

`tools/reclaim_disk.py` is that reclamation as a tool, so the nightly can run it *before* aborting.
These tests pin the two properties that matter: it keeps the newest of each kind, and it refuses to
delete the last one of a kind.
"""

from __future__ import annotations

import sqlite3
import sys
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools import reclaim_disk  # noqa: E402


def _fake_backups(radar: pathlib.Path, names: list[str]) -> None:
    directory = radar / "backups"
    directory.mkdir(parents=True, exist_ok=True)
    for name in names:
        (directory / name).write_bytes(b"x" * 1024)


def test_the_newest_backup_is_kept_and_the_older_ones_go(tmp_path):
    _fake_backups(tmp_path, [
        "radar-20261210T194055354.db",
        "radar-20261211T194216382.db",
        "radar-20261212T194038354.db",
    ])
    removed, freed = reclaim_disk.prune_backups(tmp_path, keep=1)
    remaining = sorted(p.name for p in (tmp_path / "backups").glob("radar-*.db"))
    assert removed == 2
    assert freed == 2048
    assert remaining == ["radar-20261212T194038354.db"]


def test_it_never_removes_the_only_backup(tmp_path):
    """宁可让预检报红，也不能把最后一份备份删掉去换空间。"""
    _fake_backups(tmp_path, ["radar-20261212T194038354.db"])
    removed, _ = reclaim_disk.prune_backups(tmp_path, keep=1)
    assert removed == 0
    assert (tmp_path / "backups" / "radar-20261212T194038354.db").is_file()


def test_old_drills_go_and_the_latest_stays(tmp_path):
    for name in ("restore-drill-20261117T004422Z", "restore-drill-20261212T101010Z"):
        folder = tmp_path / name
        folder.mkdir()
        (folder / "dump.db").write_bytes(b"y" * 512)
    removed, freed = reclaim_disk.prune_drills(tmp_path, keep=1)
    assert removed == 1
    assert freed == 512
    assert (tmp_path / "restore-drill-20261212T101010Z").is_dir()


def test_the_wal_is_checkpointed_not_deleted(tmp_path):
    db = tmp_path / "radar.db"
    connection = sqlite3.connect(db)
    connection.execute("PRAGMA journal_mode=WAL")
    connection.execute("CREATE TABLE t (x INTEGER)")
    connection.execute("INSERT INTO t VALUES (1)")
    connection.commit()
    ok, _freed = reclaim_disk.checkpoint_wal(tmp_path)
    connection.close()
    assert ok is True
    # 数据还在——这是检查点，不是删除
    check = sqlite3.connect(db)
    assert check.execute("SELECT count(*) FROM t").fetchone()[0] == 1
    check.close()


def test_a_missing_radar_directory_is_not_a_crash(tmp_path):
    result = reclaim_disk.reclaim(tmp_path / "nothing-here")
    assert result["backups_removed"] == 0
    assert result["drills_removed"] == 0

def test_default_reclamation_never_reduces_radar_to_one_copy(tmp_path):
    """Two copies are the floor: freeing the second snapshot is not safe emergency cleanup."""
    names = [
        "radar-20261230T194055354.db",
        "radar-20261231T194200077.db",
        "radar-20270101T162257000.db",
    ]
    _fake_backups(tmp_path, names)
    removed, freed = reclaim_disk.prune_backups(tmp_path)
    remaining = sorted(p.name for p in (tmp_path / "backups").glob("radar-*.db"))
    assert reclaim_disk.KEEP_PER_KIND == 2
    assert removed == 1 and freed == 1024
    assert remaining == names[-2:]


def test_default_reclamation_leaves_both_newest_snapshots_untouched(tmp_path):
    names = ["radar-20261231T194200077.db", "radar-20270101T162257000.db"]
    _fake_backups(tmp_path, names)
    removed, freed = reclaim_disk.prune_backups(tmp_path)
    assert (removed, freed) == (0, 0)
    assert sorted(p.name for p in (tmp_path / "backups").glob("radar-*.db")) == names
    result = reclaim_disk.reclaim(tmp_path)
    assert result["backups_removed"] == 0
    assert sorted(p.name for p in (tmp_path / "backups").glob("radar-*.db")) == names
