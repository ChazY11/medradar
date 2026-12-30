"""Worker fatal diagnostics: enable faulthandler once, before building the app."""
from __future__ import annotations

from medradar.product import web


def test_worker_faulthandler_is_enabled_once_and_logs_pid(monkeypatch, capsys):
    state = {"enabled": False, "calls": []}
    monkeypatch.setattr(web.faulthandler, "is_enabled", lambda: state["enabled"])

    def enable(**kwargs):
        state["calls"].append(kwargs)
        state["enabled"] = True

    monkeypatch.setattr(web.faulthandler, "enable", enable)
    assert web._enable_worker_faulthandler() is True
    assert state["calls"] == [{"all_threads": True}]
    err = capsys.readouterr().err
    assert "faulthandler enabled pid=" in err
    assert web._enable_worker_faulthandler() is False
    assert len(state["calls"]) == 1


def test_make_app_enables_diagnostics_before_create_app(monkeypatch):
    events = []

    class _DummyRouter:
        def __init__(self) -> None:
            self.on_startup = []

    class _DummyApp:
        def __init__(self) -> None:
            self.router = _DummyRouter()

    dummy = _DummyApp()
    import medradar.product.api as api

    monkeypatch.setattr(web, "_enable_worker_faulthandler", lambda: events.append("diagnostics") or True)
    monkeypatch.setattr(api, "create_app", lambda **kwargs: events.append("create_app") or dummy)
    assert web.make_app() is dummy
    assert events == ["diagnostics", "create_app"]


def test_subprocess_faulthandler_writes_a_fatal_thread_stack(tmp_path):
    """Controlled fault in a child process, never in the pytest process."""
    import subprocess
    import sys
    script = "import faulthandler; faulthandler.enable(all_threads=True); import ctypes; ctypes.string_at(0)"
    completed = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, timeout=20, cwd=tmp_path)
    assert completed.returncode != 0
    output = completed.stderr.lower()
    assert "fatal python error" in output or "access violation" in output or "segmentation fault" in output
    assert "string_at" in completed.stderr
    assert "current thread" in output
