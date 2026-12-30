"""Supervisor diagnostics must distinguish a real worker exit from a ping kill."""
from __future__ import annotations

import logging

from medradar.product.worker_supervisor import (
    DEFAULT_WORKER_HEALTHCHECK_TIMEOUT,
    WorkerDiagnosticsMixin,
    configured_worker_healthcheck_timeout,
    install_worker_supervisor_diagnostics,
    worker_run_options,
)


class _FakeOSProcess:
    def __init__(self, alive=True, exitcode=None, pid=43210):
        self._alive = alive
        self.exitcode = exitcode
        self.pid = pid

    def is_alive(self):
        return self._alive


class _FakeBaseProcess:
    def ping(self, timeout=5):
        self.ping_timeouts.append(timeout)
        if self.ping_error:
            raise self.ping_error
        return self.ping_result

    def kill(self):
        self.base_kill_called = True


class _FakeSupervisorProcess(WorkerDiagnosticsMixin, _FakeBaseProcess):
    def __init__(self, *, alive=True, exitcode=None, ping_result=True, ping_error=None):
        self.process = _FakeOSProcess(alive=alive, exitcode=exitcode)
        self.ping_result = ping_result
        self.ping_error = ping_error
        self.ping_timeouts = []
        self.base_kill_called = False


def test_healthcheck_timeout_env_default_override_and_bad_values(monkeypatch):
    monkeypatch.delenv("MEDRADAR_WORKER_HEALTHCHECK_TIMEOUT", raising=False)
    assert configured_worker_healthcheck_timeout() == DEFAULT_WORKER_HEALTHCHECK_TIMEOUT == 30.0
    monkeypatch.setenv("MEDRADAR_WORKER_HEALTHCHECK_TIMEOUT", "12.5")
    assert configured_worker_healthcheck_timeout() == 12.5
    for bad in ("bogus", "", "0", "-4", "nan", "inf"):
        monkeypatch.setenv("MEDRADAR_WORKER_HEALTHCHECK_TIMEOUT", bad)
        assert configured_worker_healthcheck_timeout() == 30.0
    monkeypatch.setenv("MEDRADAR_WORKER_HEALTHCHECK_TIMEOUT", "0.1")
    assert configured_worker_healthcheck_timeout() == 1.0
    monkeypatch.setenv("MEDRADAR_WORKER_HEALTHCHECK_TIMEOUT", "999")
    assert configured_worker_healthcheck_timeout() == 300.0


def test_healthy_worker_answers_and_has_no_failure_reason(monkeypatch, caplog):
    monkeypatch.setenv("MEDRADAR_WORKER_HEALTHCHECK_TIMEOUT", "17")
    worker = _FakeSupervisorProcess(ping_result=True)
    with caplog.at_level(logging.ERROR, logger="uvicorn.error"):
        assert worker.is_alive() is True
    assert worker.ping_timeouts == [17.0]
    assert worker._last_liveness_reason is None
    assert caplog.records == []


def test_alive_worker_with_missed_ping_logs_timeout_and_sigkill(monkeypatch, caplog):
    monkeypatch.delenv("MEDRADAR_WORKER_HEALTHCHECK_TIMEOUT", raising=False)
    worker = _FakeSupervisorProcess(ping_result=False)
    with caplog.at_level(logging.ERROR, logger="uvicorn.error"):
        assert worker.is_alive() is False
        worker.kill()
    assert worker.ping_timeouts == [30.0]
    assert worker.base_kill_called is True
    text = caplog.text
    assert "pid=43210" in text and "ping_timeout after 30s" in text
    assert "sending SIGKILL" in text and "no in-process stack is possible" in text


def test_real_exit_logs_exitcode_and_does_not_claim_ping_kill(caplog):
    worker = _FakeSupervisorProcess(alive=False, exitcode=-11)
    with caplog.at_level(logging.ERROR, logger="uvicorn.error"):
        assert worker.is_alive() is False
        assert worker._last_liveness_reason == "exited exitcode=-11"
        worker.kill()
    assert worker.ping_timeouts == []
    assert "already exited exitcode=-11" in caplog.text
    assert "sending SIGKILL" not in caplog.text
    assert "joining and respawning" in caplog.text


def test_ipc_exception_is_named_not_misreported_as_exit(caplog):
    worker = _FakeSupervisorProcess(ping_error=BrokenPipeError("closed pipe"))
    with caplog.at_level(logging.ERROR, logger="uvicorn.error"):
        assert worker.is_alive(timeout=7.5) is False
        worker.kill()
    assert worker.ping_timeouts == [7.5]
    assert worker._last_liveness_reason is not None
    assert worker._last_liveness_reason.startswith("ipc_error:BrokenPipeError")
    assert "ipc_error:BrokenPipeError" in caplog.text


def test_worker_run_options_only_forward_supported_config_keyword(monkeypatch):
    class ModernConfig:
        def __init__(self, *, timeout_worker_healthcheck: float = 5.0):
            self.timeout = timeout_worker_healthcheck

    class OldConfig:
        def __init__(self, *, workers: int = 1):
            self.workers = workers

    monkeypatch.setenv("MEDRADAR_WORKER_HEALTHCHECK_TIMEOUT", "22")
    assert worker_run_options(ModernConfig) == {"timeout_worker_healthcheck": 22.0}
    assert worker_run_options(OldConfig) == {}


def test_install_replaces_uvicorn_process_class_once(monkeypatch):
    import uvicorn.supervisors.multiprocess as supervisor_module

    original = supervisor_module.Process
    monkeypatch.setattr(supervisor_module, "Process", original)
    replacement = install_worker_supervisor_diagnostics()
    assert supervisor_module.Process is replacement
    assert issubclass(replacement, WorkerDiagnosticsMixin)
    assert issubclass(replacement, original)
    assert install_worker_supervisor_diagnostics() is replacement


def test_dynamic_process_class_is_importable_by_spawn_pickler():
    import pickle
    from medradar.product import worker_supervisor

    original = getattr(worker_supervisor, "DiagnosticWorkerProcess", None)
    try:
        replacement = install_worker_supervisor_diagnostics()
        # Spawn pickles Process objects by looking up cls.__module__ + cls.__qualname__.
        assert replacement.__module__ == worker_supervisor.__name__
        assert replacement.__qualname__ == "DiagnosticWorkerProcess"
        assert getattr(worker_supervisor, replacement.__qualname__) is replacement
        assert pickle.loads(pickle.dumps(replacement)) is replacement
    finally:
        if original is None:
            delattr(worker_supervisor, "DiagnosticWorkerProcess")
        else:
            worker_supervisor.DiagnosticWorkerProcess = original
