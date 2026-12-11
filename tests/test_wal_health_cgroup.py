"""认亲要看 cgroup，不是看命令行。

第 279 轮实测：`medradar-radar-web.service` 派生两个 multiprocessing worker，cmdline 是
`python -B -c from multiprocessing.spawn import spawn_main …`。旧规则靠 cmdline 里有没有
`medradar.product.web` 认亲，worker 的 cmdline 没有那个串，于是被报成
「服务之外的进程持着参考库」——WAL 只有 4.1K，页面一切正常。
"""

from __future__ import annotations

import os

from tools import wal_health


def _fake_proc(tmp_path, pid, cgroup_text):
    root = tmp_path / "proc" / str(pid)
    root.mkdir(parents=True)
    (root / "cgroup").write_text(cgroup_text, encoding="utf-8")
    return root


def test_a_service_worker_is_recognised_by_its_cgroup(tmp_path, monkeypatch):
    _fake_proc(tmp_path, 111, "0::/system.slice/medradar-radar-web.service\n")
    real_open = open

    def fake_open(path, *args, **kwargs):
        text = str(path)
        if text.startswith("/proc/"):
            text = str(tmp_path) + text
        return real_open(text, *args, **kwargs)

    monkeypatch.setattr("builtins.open", fake_open)
    assert wal_health._belongs_to_a_medradar_unit("111") is True


def test_a_foreign_process_is_not_claimed(tmp_path, monkeypatch):
    _fake_proc(tmp_path, 222, "0::/system.slice/nginx.service\n")
    real_open = open

    def fake_open(path, *args, **kwargs):
        text = str(path)
        if text.startswith("/proc/"):
            text = str(tmp_path) + text
        return real_open(text, *args, **kwargs)

    monkeypatch.setattr("builtins.open", fake_open)
    assert wal_health._belongs_to_a_medradar_unit("222") is False


def test_a_missing_process_is_not_claimed():
    assert wal_health._belongs_to_a_medradar_unit("999999") is False