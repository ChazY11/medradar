"""站外实测记录必须写在**读者读的那个目录**。

第 269 轮实测：`entry_audit.py` 默认写 `out/entry_probe.json`，而页面与 `entry_probe_check`
读的是 `<MEDRADAR_RADAR_DIR or /srv/medradar/data/radar>/entry_probe.json`。
写的地方没人读 → 记录停在 9.9 天前，selfcheck 一直报「已过期」。
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_the_audit_writes_where_the_checker_reads(tmp_path):
    env = dict(os.environ, MEDRADAR_RADAR_DIR=str(tmp_path), PYTHONPATH=str(ROOT))
    env.pop("PYTHONDONTWRITEBYTECODE", None)
    # 用一个必然失败的端口探测也可以：我们要验的是**路径**，不是连通性。
    done = subprocess.run([sys.executable, str(ROOT / "tools" / "entry_audit.py"),
                           "--write", "--timeout", "0.2", "--host", "127.0.0.1"],
                          capture_output=True, text=True, env=env, timeout=120)
    assert done.returncode in (0, 1, 3), done.stderr[-400:]
    written = tmp_path / "entry_probe.json"
    assert written.is_file(), f"没有写到 radar 目录：{done.stdout[-300:]}"
    body = written.read_text(encoding="utf-8")
    assert '"at"' in body and '"vantage"' in body, body[:200]


def test_out_flag_still_overrides(tmp_path):
    env = dict(os.environ, PYTHONPATH=str(ROOT))
    target = tmp_path / "elsewhere.json"
    subprocess.run([sys.executable, str(ROOT / "tools" / "entry_audit.py"),
                    "--write", "--timeout", "0.2", "--host", "127.0.0.1", "--out", str(target)],
                   capture_output=True, text=True, env=env, timeout=120)
    assert target.is_file(), "--out 应当仍可显式覆盖路径"