"""Warm's six passes refresh the expensive /ops base once, not on every pass."""
from __future__ import annotations

from pathlib import Path

from tools import warm_pages

ROOT = Path(__file__).resolve().parents[1]


def test_warm_headers_keep_selfcheck_and_only_opt_out_after_first_pass():
    first = warm_pages.warm_headers(True)
    assert first == {"X-Medradar-Selfcheck": "1"}
    later = warm_pages.warm_headers(False)
    assert later["X-Medradar-Selfcheck"] == "1"
    assert later[warm_pages.WARM_OPS_REFRESH_HEADER] == "0"


def test_main_forces_refresh_on_first_pass_then_opts_out(tmp_path, monkeypatch):
    beacon = tmp_path / "outside_probe.json"
    beacon.write_text("{}", encoding="utf-8")
    flags = []

    def fake_fetch(base, path, auth, timeout, **kwargs):
        flags.append((path, kwargs.get("ops_refresh", True)))
        return 200, 0.01, 100

    monkeypatch.setattr(warm_pages, "outside_window_wait", lambda path: (123, "fresh"))
    monkeypatch.setattr(warm_pages, "outside_window_stop_reason", lambda *a, **k: None)
    monkeypatch.setattr(warm_pages, "_safe_fetch", fake_fetch)
    code = warm_pages.main(["--ignore-pressure", "--repeat", "2", "--auth-file", "",
                            "--outside-beacon", str(beacon)])
    assert code == 0
    page_count = len(warm_pages.DEFAULT_PAGES) + len(warm_pages.daily_pages())
    assert len(flags) == page_count * 2
    assert all(refresh is True for _, refresh in flags[:page_count])
    assert all(refresh is False for _, refresh in flags[page_count:])
    assert any(path == "/ops" and refresh is False for path, refresh in flags[page_count:])


def test_ops_view_has_explicit_opt_out_but_default_selfcheck_keeps_refresh_contract():
    pages = (ROOT / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")
    assert 'selfcheck_header = str(request.headers.get("x-medradar-selfcheck") or "").strip()' in pages
    assert 'ops_refresh_opt_out = str(request.headers.get("x-medradar-ops-refresh") or "").strip().lower()' in pages
    assert 'if selfcheck_header and ops_refresh_opt_out not in {"0", "false", "no", "off"}:' in pages
    assert 'cache.pop("ops:base", None)' in pages
    assert '"X-Medradar-Ops-Refresh": "0"' not in (ROOT / "tools" / "selfcheck.py").read_text(encoding="utf-8")


def test_check_mode_reads_the_warm_base_without_forcing_a_rebuild(monkeypatch):
    """Round 225: --check used to send the refresh header, evict ops:base and time a fresh 5-8s build.

    The strict 2.5s check therefore reported a warmed /ops as cold on every run. It now sends the
    same opt-out as later warm passes. A missing cache still renders cold and can still fail.
    """
    flags = []

    def fake_fetch(base, path, auth, timeout, **kwargs):
        flags.append((path, kwargs.get("ops_refresh", True)))
        return 200, 0.01, 100

    monkeypatch.setattr(warm_pages, "_safe_fetch", fake_fetch)
    code = warm_pages.main(["--check", "--auth-file", "", "--busy-load", "999"])
    page_count = len(warm_pages.DEFAULT_PAGES) + len(warm_pages.daily_pages())
    assert code == 0
    assert len(flags) == page_count
    assert all(refresh is False for _, refresh in flags)
    assert any(path == "/ops" and refresh is False for path, refresh in flags)


def test_check_mode_remeasure_also_opts_out_of_forced_refresh(monkeypatch, capsys):
    def slow_fetch(base, path, auth, timeout, **kwargs):
        return 200, 3.0, 100

    seen = []

    def warm_fetch(base, path, auth, timeout, **kwargs):
        seen.append((path, kwargs.get("ops_refresh", True)))
        return 200, 0.1, 100

    monkeypatch.setattr(warm_pages, "_safe_fetch", slow_fetch)
    monkeypatch.setattr(warm_pages, "fetch", warm_fetch)
    monkeypatch.setattr(warm_pages.time, "sleep", lambda seconds: None)
    code = warm_pages.main(["--check", "--auth-file", "", "--busy-load", "999"])
    out = capsys.readouterr().out
    assert code == 0 and "复测通过" in out
    page_count = len(warm_pages.DEFAULT_PAGES) + len(warm_pages.daily_pages())
    assert len(seen) == page_count
    assert all(refresh is False for _, refresh in seen)
    assert any(path == "/ops" and refresh is False for path, refresh in seen)
