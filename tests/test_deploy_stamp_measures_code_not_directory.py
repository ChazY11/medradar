"""The age of a release is the age of its code, not the age of a directory.

Round 236, measured on the box 2026-12-05:

    release dir mtime        15:34      tool reported "0.1 hours ago", verdict `pass`
    medradar/radar/pages.py  14:46
    files touched in 2h      42         most of them `__pycache__/*.pyc`

A directory mtime changes whenever any entry inside it is created or removed. The service imports its own
package, Python writes bytecode beside the source, and the directory therefore looks fresh forever - which
is how a tool whose job is "is this release stale" answered `pass` for code that had not changed in twelve
days. The measurement now takes the newest `.py`, skipping `__pycache__`.
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.deploy_stamp import STALE_AFTER_DAYS, _newest_source_mtime, check  # noqa: E402


def _age(path: Path, days: float) -> None:
    stamp = time.time() - days * 86400
    os.utime(path, (stamp, stamp))


def test_a_compiled_cache_does_not_make_old_code_look_fresh(tmp_path):
    release = tmp_path / "app"
    (release / "pkg").mkdir(parents=True)
    (release / "pkg" / "module.py").write_text("x = 1\n", encoding="utf-8")
    _age(release / "pkg" / "module.py", 12)
    # the service compiled it just now:
    cache = release / "pkg" / "__pycache__"
    cache.mkdir()
    (cache / "module.cpython-312.pyc").write_bytes(b"\\x00")
    os.utime(release / "pkg", None)

    newest = _newest_source_mtime(release)
    assert newest is not None
    age_days = (time.time() - newest) / 86400
    assert 11 < age_days < 13, age_days


def test_the_stamp_check_calls_a_twelve_day_old_release_stale(tmp_path):
    root = tmp_path
    (root / "DEPLOYED_SHA").write_text("deadbeef\\n", encoding="utf-8")
    release = root / "app"
    (release / "pkg").mkdir(parents=True)
    (release / "pkg" / "module.py").write_text("x = 1\\n", encoding="utf-8")
    _age(release / "pkg" / "module.py", 12)
    (release / "pkg" / "__pycache__").mkdir()
    (release / "pkg" / "__pycache__" / "m.pyc").write_bytes(b"\\x00")

    state = check(root)
    assert state["stale"] is True, state
    assert state["release_age_seconds"] > STALE_AFTER_DAYS * 86400


def test_no_readable_source_is_unknown_rather_than_fresh(tmp_path):
    release = tmp_path / "app"
    (release / "empty").mkdir(parents=True)
    assert _newest_source_mtime(release) is None
