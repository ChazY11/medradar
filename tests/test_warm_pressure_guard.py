"""Memory-pressure guard for tools/warm_pages.py.

On 2026-12-30 a rotating-IP crawl kept the radar web cgroup near memory.high;
a periodic warm tick in that window was followed by both uvicorn workers being
respawned. The warm-up is an optimisation and must yield to readers when the
web service is already close to its memory ceiling.
"""
from __future__ import annotations

import json

import pytest

from tools import warm_pages

MIB = 1024 * 1024


def _cg(tmp_path, current: int | str, high: int | str, maximum: int | str = "max"):
    (tmp_path / "memory.current").write_text(str(current), encoding="utf-8")
    (tmp_path / "memory.high").write_text(str(high), encoding="utf-8")
    (tmp_path / "memory.max").write_text(str(maximum), encoding="utf-8")
    return tmp_path


def test_room_to_spare_proceeds(tmp_path):
    cg = _cg(tmp_path, 500 * MIB, 1000 * MIB, 1200 * MIB)
    assert warm_pages.pressure_reason(cg) is None


def test_at_or_above_ratio_skips_with_measured_numbers(tmp_path):
    cg = _cg(tmp_path, 850 * MIB, 1000 * MIB, 1200 * MIB)
    reason = warm_pages.pressure_reason(cg)
    assert reason is not None
    assert "850MB" in reason and "1000MB" in reason and "85%" in reason
    assert "skipping warm-up" in reason


def test_falls_back_to_memory_max_when_high_is_max(tmp_path):
    cg = _cg(tmp_path, 900 * MIB, "max", 1000 * MIB)
    reason = warm_pages.pressure_reason(cg)
    assert reason is not None and "1000MB" in reason


def test_gate_fails_open_without_numbers_or_when_disabled(tmp_path):
    cg = _cg(tmp_path, 990 * MIB, "max", "max")
    assert warm_pages.pressure_reason(cg) is None
    assert warm_pages.pressure_reason(tmp_path / "missing") is None
    assert warm_pages.pressure_reason(cg, ratio=0) is None


def test_main_skips_under_pressure_exit_zero_without_fetching(tmp_path, monkeypatch, capsys):
    cg = _cg(tmp_path, 1012 * MIB, 1000 * MIB)

    def _should_not_fetch(*args, **kwargs):
        raise AssertionError("warm fetched a page while web memory was over the guard")

    monkeypatch.setattr(warm_pages, "_safe_fetch", _should_not_fetch)
    code = warm_pages.main(["--memory-cgroup", str(cg), "--auth-file", "", "--json"])
    assert code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["pages"] == []
    assert "skipping warm-up" in payload["skipped"]


def test_main_skips_plain_text_too(tmp_path, monkeypatch, capsys):
    cg = _cg(tmp_path, 900 * MIB, 1000 * MIB)
    monkeypatch.setattr(warm_pages, "_safe_fetch", lambda *a, **k: (_ for _ in ()).throw(AssertionError("fetched")))
    assert warm_pages.main(["--memory-cgroup", str(cg), "--auth-file", ""]) == 0
    out = capsys.readouterr().out
    assert "[skip]" in out and "skipping warm-up" in out


def test_ignore_pressure_lets_warm_run(tmp_path, monkeypatch, capsys):
    cg = _cg(tmp_path, 1012 * MIB, 1000 * MIB)
    calls = []

    def _fake_fetch(base, path, auth, timeout):
        calls.append(path)
        return 200, 0.01, 128

    monkeypatch.setattr(warm_pages, "_safe_fetch", _fake_fetch)
    code = warm_pages.main(["--memory-cgroup", str(cg), "--auth-file", "", "--ignore-pressure", "--repeat", "1"])
    assert code == 0
    assert len(calls) == len(warm_pages.DEFAULT_PAGES) + len(warm_pages.daily_pages())
    assert "[skip]" not in capsys.readouterr().out
