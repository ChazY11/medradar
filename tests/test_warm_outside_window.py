r"""Warm-up yields to the outside probe cadence and stops when a new beacon arrives."""
from __future__ import annotations

import os

from tools import warm_pages

BASE_NS = 1_700_000_000_000_000_000


def _beacon(tmp_path, ns=BASE_NS):
    path = tmp_path / "outside_probe.json"
    path.write_text("{}", encoding="utf-8")
    os.utime(path, ns=(ns, ns))
    return path


def test_default_wait_covers_full_observer_timer_phase_with_margin():
    # 5min cadence +30s accuracy +15s random delay =345s max; from age>60 remainder <=285s.
    assert warm_pages.WARM_OUTSIDE_WAIT_SECONDS == 330.0
    assert warm_pages.WARM_OUTSIDE_START_MAX_AGE == 60.0
    assert warm_pages.WARM_OUTSIDE_RUN_SECONDS == 180.0
    assert warm_pages.WARM_OUTSIDE_WAIT_SECONDS > 345.0 - warm_pages.WARM_OUTSIDE_START_MAX_AGE


def test_fresh_beacon_opens_the_warm_window_without_waiting(tmp_path):
    path = _beacon(tmp_path)
    baseline, reason = warm_pages.outside_window_wait(
        path, wall=lambda: BASE_NS / 1e9 + 17.0, monotonic=lambda: 10.0,
        sleep=lambda seconds: (_ for _ in ()).throw(AssertionError("fresh beacon must not sleep")),
    )
    assert reason == "fresh" and baseline == path.stat().st_mtime_ns


def test_old_beacon_waits_for_the_next_atomic_replacement_then_starts(tmp_path):
    path = _beacon(tmp_path)
    clock = [100.0]
    slept = []
    newer = BASE_NS + 9_000_000_000

    def fake_sleep(seconds):
        slept.append(seconds)
        clock[0] += seconds
        if len(slept) == 2:
            os.utime(path, ns=(newer, newer))

    baseline, reason = warm_pages.outside_window_wait(
        path, max_start_age=60.0, max_wait=10.0, poll=2.0,
        wall=lambda: BASE_NS / 1e9 + 256.0, monotonic=lambda: clock[0], sleep=fake_sleep,
    )
    assert reason == "after-beacon"
    assert baseline == path.stat().st_mtime_ns == newer
    assert slept == [2.0, 2.0] and clock[0] == 104.0


def test_silent_observer_times_out_fail_open_without_inventing_a_new_beacon(tmp_path):
    path = _beacon(tmp_path)
    clock = [100.0]
    slept = []

    def fake_sleep(seconds):
        slept.append(seconds)
        clock[0] += seconds

    baseline, reason = warm_pages.outside_window_wait(
        path, max_start_age=60.0, max_wait=5.0, poll=2.0,
        wall=lambda: BASE_NS / 1e9 + 500.0, monotonic=lambda: clock[0], sleep=fake_sleep,
    )
    assert reason == "wait-timeout"
    assert baseline == path.stat().st_mtime_ns
    assert slept == [2.0, 2.0, 1.0] and clock[0] == 105.0


def test_missing_beacon_is_no_beacon_not_a_reason_to_block_warm(tmp_path):
    baseline, reason = warm_pages.outside_window_wait(tmp_path / "missing.json")
    assert baseline is None and reason == "no-beacon"


def test_stop_reason_covers_run_budget_and_midrun_beacon_replacement(tmp_path):
    path = _beacon(tmp_path)
    baseline = path.stat().st_mtime_ns
    assert warm_pages.outside_window_stop_reason(
        path, baseline, started_monotonic=100.0, monotonic=lambda: 279.0) is None
    limited = warm_pages.outside_window_stop_reason(
        path, baseline, started_monotonic=100.0, monotonic=lambda: 280.0)
    assert "180s outside-probe reserve" in limited
    newer = BASE_NS + 5_000_000_000
    os.utime(path, ns=(newer, newer))
    changed = warm_pages.outside_window_stop_reason(
        path, baseline, started_monotonic=100.0, monotonic=lambda: 120.0)
    assert "new outside beacon arrived mid-run" in changed


def test_main_stops_launching_pages_after_new_beacon_and_exits_success(tmp_path, monkeypatch):
    calls = []
    decisions = iter([None, None, "a new outside beacon arrived mid-run; stopping further warm requests"])
    monkeypatch.setattr(warm_pages, "outside_window_wait", lambda path: (123, "fresh"))
    monkeypatch.setattr(warm_pages, "outside_window_stop_reason", lambda *a, **k: next(decisions))
    monkeypatch.setattr(warm_pages, "_safe_fetch",
                        lambda base, path, auth, timeout, **kwargs: (calls.append(path) or (200, 0.01, 100)))
    code = warm_pages.main(["--ignore-pressure", "--repeat", "1", "--auth-file", "",
                            "--outside-beacon", str(tmp_path / "outside_probe.json")])
    # Checks occur before pass, before first page, before second page: only the first page was launched.
    assert code == 0 and calls == [warm_pages.DEFAULT_PAGES[0][1]]


def test_check_mode_never_waits_or_stops_on_outside_window(monkeypatch):
    def boom(*args, **kwargs):
        raise AssertionError("--check must ignore the warm scheduling window")

    calls = []
    monkeypatch.setattr(warm_pages, "outside_window_wait", boom)
    monkeypatch.setattr(warm_pages, "outside_window_stop_reason", boom)
    monkeypatch.setattr(warm_pages, "_safe_fetch",
                        lambda base, path, auth, timeout, **kwargs: (calls.append(path) or (200, 0.01, 100)))
    code = warm_pages.main(["--check", "--auth-file", ""])
    assert code in (0, 3)
    assert len(calls) == len(warm_pages.DEFAULT_PAGES) + len(warm_pages.daily_pages())
