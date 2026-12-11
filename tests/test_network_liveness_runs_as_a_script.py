"""The tool must run the way the server runs it: as a script, not as a module.

第 309 轮实测：`python tools/ops/network_liveness.py` 在服务器上炸了——

    ModuleNotFoundError: No module named 'tools'

因为 Python 把**脚本所在目录**（`tools/ops`）放进 `sys.path[0]`，而不是仓库根。
`medradar/intelligence/events/feeds.py` 的 docstring 里记过同一个坑
（那次是 `from tools.ops.feed_head_check import ...` 静默退化）。

这条测试用 subprocess **真跑一次脚本**，所以路径问题不会再只在上线时暴露。
"""

from __future__ import annotations

import sqlite3
import subprocess
import sys
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "ops" / "network_liveness.py"


def _db(tmp_path) -> str:
    path = tmp_path / "radar.db"
    conn = sqlite3.connect(path)
    conn.execute(
        "CREATE TABLE intel_event (source_id TEXT, source_published_at TEXT, event_date TEXT,"
        " first_detected_at TEXT, discovery_phase TEXT)")
    conn.executemany("INSERT INTO intel_event VALUES (?,?,?,?,?)", [
        ("mhra_alerts", "2026-12-08T13:59:54+00:00", "2026-12-08", "2026-12-08T18:30:26+00:00", "backfill"),
        ("mhra_alerts", "2026-12-09T16:17:51+00:00", "2026-12-09", "2026-12-09T16:27:26+00:00", "live"),
    ])
    conn.commit()
    conn.close()
    return str(path)


def test_it_runs_as_a_script_without_a_pythonpath(tmp_path):
    done = subprocess.run([sys.executable, str(TOOL), "--db", _db(tmp_path)],
                          capture_output=True, text=True, encoding="utf-8",
                          cwd=str(ROOT), env={"PATH": "", "PYTHONIOENCODING": "utf-8"})
    assert done.returncode == 0, done.stderr[-400:]
    assert "mhra_alerts" in done.stdout
    # 稳态列必须出现，且是 10 分钟那一档，不是回填的 4.5 小时
    assert "0.16" in done.stdout


def test_json_mode_also_works_as_a_script(tmp_path):
    done = subprocess.run([sys.executable, str(TOOL), "--db", _db(tmp_path), "--json"],
                          capture_output=True, text=True, encoding="utf-8",
                          cwd=str(ROOT), env={"PATH": "", "PYTHONIOENCODING": "utf-8"})
    assert done.returncode == 0, done.stderr[-400:]
    assert '"source"' in done.stdout
