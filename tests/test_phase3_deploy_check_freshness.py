# -*- coding: utf-8 -*-
"""A recorded self-check verdict belongs to the deploy that was running when it ran.

Measured on the public /ops page 2026-12-30: the page named the freshly deployed c6fa67d commit while borrowing
the previous night's drift=clean and selfcheck "number census" failure. The raw record is still useful history,
but it must not be presented as a verdict on a later build.
"""

from datetime import datetime, timezone
import json
import os

import pytest

from medradar.radar import build_info
from medradar.radar.pages import _deploy_block


NOW = 1_800_000_000.0


def _iso(epoch: float) -> str:
    return datetime.fromtimestamp(epoch, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _setup(tmp_path, monkeypatch, *, source_mtime: float):
    root = tmp_path / "radar"
    pkg = root / "app" / "medradar" / "radar"
    pkg.mkdir(parents=True)
    source = pkg / "pages.py"
    source.write_text("# release source\n", encoding="utf-8")
    os.utime(source, (source_mtime, source_mtime))
    (root / "DEPLOYED_SHA").write_text("c6fa67d137bd2c745aa27212e017794b9f6dc19a\n", encoding="utf-8")
    state_dir = tmp_path / "data"
    state_dir.mkdir()
    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(state_dir))
    return root, state_dir / "deploy_state.json"


def _write_state(path, *, drift, checked_at, failed=0, names=()):
    path.write_text(json.dumps({
        "drift": drift,
        "checked_at": checked_at,
        "selfcheck": {"total": 39, "failed": failed, "skipped": 1, "failed_names": list(names)},
    }), encoding="utf-8")


def test_old_check_is_shown_as_history_not_as_the_current_build_verdict(tmp_path, monkeypatch):
    release_time = NOW - 300
    root, state_file = _setup(tmp_path, monkeypatch, source_mtime=release_time)
    checked_at = NOW - 8 * 86400
    _write_state(state_file, drift=0, checked_at=_iso(checked_at), failed=1, names=["number census"])

    state = build_info.read(root=root, now=NOW)
    assert state["age_seconds"] == 300
    assert state["check_before_release"] is True
    # Raw evidence is retained; only its attribution to the running build changes.
    assert state["drift"] == 0
    assert state["selfcheck"]["failed"] == 1
    assert state["selfcheck"]["failed_names"] == ["number census"]

    html = _deploy_block(state)
    assert "正在跑的是 <code>c6fa67d</code>" in html
    assert "还没有本次部署后的检查记录" in html
    assert "早于当前部署" in html
    assert "：当时部署文件与仓库一致；当时<b>自检有 1 项失败</b>：number census" in html
    assert "；部署文件与仓库一致；" not in html
    assert f"上次检查 {_iso(checked_at)[:16]}" in html


def test_check_after_release_is_still_reported_as_current(tmp_path, monkeypatch):
    release_time = NOW - 3600
    root, state_file = _setup(tmp_path, monkeypatch, source_mtime=release_time)
    _write_state(state_file, drift=3, checked_at=_iso(release_time + 600), failed=0)

    state = build_info.read(root=root, now=NOW)
    assert state["check_before_release"] is False
    assert state["drift"] == 3
    assert "与仓库有 3 处差异" in build_info.footer_text(state)
    assert "早于当前部署" not in build_info.footer_text(state)
    html = _deploy_block(state)
    assert "还没有本次部署后的检查记录" not in html
    assert "不能确认" not in html
    assert "与仓库有 3 处差异" in html
    assert "自检 39 项全部通过（1 项跳过）" in html


def test_stale_drift_is_not_presented_as_current_in_shared_footer(tmp_path, monkeypatch):
    root, state_file = _setup(tmp_path, monkeypatch, source_mtime=NOW - 300)
    _write_state(state_file, drift=3, checked_at=_iso(NOW - 86400))

    state = build_info.read(root=root, now=NOW)
    assert state["check_before_release"] is True
    assert state["drift"] == 3
    footer = build_info.footer_text(state)
    assert "上次检查（早于当前部署）曾见与仓库有 3 处差异" in footer
    assert " · 与仓库有 3 处差异" not in footer


@pytest.mark.parametrize("checked_at", ["not-a-time", "2026-12-30T22:00:00"])
def test_uncomparable_check_time_is_unknown_not_current(tmp_path, monkeypatch, checked_at):
    root, state_file = _setup(tmp_path, monkeypatch, source_mtime=NOW - 300)
    _write_state(state_file, drift=0, checked_at=checked_at)

    state = build_info.read(root=root, now=NOW)
    assert state["drift"] == 0
    assert state["check_before_release"] is None
    html = _deploy_block(state)
    assert "不能确认它属于当前版本：记录显示部署文件与仓库一致" in html
    assert "还没有本次部署后的检查记录" not in html


def test_record_without_check_time_is_unknown(tmp_path, monkeypatch):
    root, state_file = _setup(tmp_path, monkeypatch, source_mtime=NOW - 300)
    _write_state(state_file, drift=0, checked_at="")

    state = build_info.read(root=root, now=NOW)
    assert state["check_before_release"] is None
    html = _deploy_block(state)
    assert "记录未带可核对的检查时间，不能确认属于当前版本：记录显示部署文件与仓库一致" in html


def test_same_recorded_instant_does_not_establish_order(tmp_path, monkeypatch):
    release_time = 1_800_000_000.0
    root, state_file = _setup(tmp_path, monkeypatch, source_mtime=release_time)
    _write_state(state_file, drift=0, checked_at=_iso(release_time))

    state = build_info.read(root=root, now=NOW)
    assert state["check_before_release"] is None
    assert "不能确认它属于当前版本" in _deploy_block(state)
