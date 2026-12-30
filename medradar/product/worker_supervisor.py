"""Supervisor-side worker liveness diagnostics and grace for uvicorn multi-worker web.

2026-12-30 incident context: uvicorn's parent polls each child with an IPC ping
(default timeout_worker_healthcheck: 5s).  When the worker process is alive but
does not answer within that window under CPU/I/O starvation, the parent calls
process.kill() and logs the same 'Child process died' line as a real crash.
SIGKILL leaves no Python traceback (faulthandler included) and no cgroup OOM
counter.  This mixin does not claim that mechanism is proven for the earlier
exits: it logs which branch actually fired and widens the grace period so a
transient stall does not trigger an unnecessary cold-worker kill.
"""
from __future__ import annotations

import inspect
import logging
import math
import os
from typing import Any

try:  # optional in offline environments; production always ships uvicorn
    from uvicorn.supervisors.multiprocess import Process as _UvicornProcess
    _BASE_PROCESS: Any = _UvicornProcess
except ImportError:  # pragma: no cover - exercised only without web stack
    _BASE_PROCESS = object

ENV_WORKER_HEALTHCHECK_TIMEOUT = "MEDRADAR_WORKER_HEALTHCHECK_TIMEOUT"
DEFAULT_WORKER_HEALTHCHECK_TIMEOUT = 30.0
MIN_WORKER_HEALTHCHECK_TIMEOUT = 1.0
MAX_WORKER_HEALTHCHECK_TIMEOUT = 300.0
LOGGER = logging.getLogger("uvicorn.error")


def configured_worker_healthcheck_timeout() -> float:
    raw = os.environ.get(ENV_WORKER_HEALTHCHECK_TIMEOUT)
    if raw is None:
        return DEFAULT_WORKER_HEALTHCHECK_TIMEOUT
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return DEFAULT_WORKER_HEALTHCHECK_TIMEOUT
    if not math.isfinite(value) or value <= 0:
        return DEFAULT_WORKER_HEALTHCHECK_TIMEOUT
    return max(MIN_WORKER_HEALTHCHECK_TIMEOUT, min(value, MAX_WORKER_HEALTHCHECK_TIMEOUT))


class WorkerDiagnosticsMixin:
    """Log why the supervisor considers a worker unhealthy before it kills it."""

    _last_liveness_reason: str | None = None

    def is_alive(self, timeout: float | None = None) -> bool:  # type: ignore[override]
        try:
            alive = bool(self.process.is_alive())
        except Exception as error:  # pragma: no cover - defensive supervisor IO
            self._last_liveness_reason = f"process_state_error:{type(error).__name__}:{error}"
            return False
        if not alive:
            self._last_liveness_reason = f"exited exitcode={self.process.exitcode}"
            return False
        wait = configured_worker_healthcheck_timeout() if timeout is None else float(timeout)
        if not math.isfinite(wait) or wait <= 0:
            wait = configured_worker_healthcheck_timeout()
        try:
            answered = bool(self.ping(wait))
        except Exception as error:
            self._last_liveness_reason = f"ipc_error:{type(error).__name__}:{error}"
            return False
        if answered:
            self._last_liveness_reason = None
            return True
        self._last_liveness_reason = f"ping_timeout after {wait:g}s (process alive; no IPC pong)"
        return False

    def kill(self) -> None:  # type: ignore[override]
        pid = getattr(self.process, "pid", None)
        exitcode = self.process.exitcode
        reason = self._last_liveness_reason or "unknown liveness failure"
        if exitcode is None:
            LOGGER.error(
                "worker supervisor: pid=%s liveness failure [%s]; sending SIGKILL and respawning (no in-process stack is possible for SIGKILL)",
                pid, reason,
            )
        else:
            LOGGER.error(
                "worker supervisor: pid=%s already exited exitcode=%s [%s]; joining and respawning",
                pid, exitcode, reason,
            )
        super().kill()


class DiagnosticWorkerProcess(WorkerDiagnosticsMixin, _BASE_PROCESS):  # type: ignore[misc,valid-type]
    """Stable module-level subclass so multiprocessing spawn can unpickle it.

    The first implementation created this class dynamically only inside
    install_worker_supervisor_diagnostics().  The parent could spawn-pickle the
    instance but the child, importing a fresh module, had no attribute with that
    name and failed before startup.  Keep the class at module scope: both parent
    and child now resolve medradar.product.worker_supervisor.DiagnosticWorkerProcess.
    """


def install_worker_supervisor_diagnostics() -> type:
    """Make uvicorn's multiprocess parent use the stable diagnostic subclass."""
    from uvicorn.supervisors import multiprocess as supervisor_module

    current = supervisor_module.Process
    if issubclass(current, WorkerDiagnosticsMixin):
        return current
    supervisor_module.Process = DiagnosticWorkerProcess
    return DiagnosticWorkerProcess


def worker_run_options(uvicorn_config: Any | None = None) -> dict[str, Any]:
    """Return supported uvicorn.Config options for the wider worker health grace.

    Older uvicorn releases do not accept timeout_worker_healthcheck; leave their
    call signature untouched while the diagnostic mixin remains installed.
    """
    if uvicorn_config is None:
        from uvicorn.config import Config as uvicorn_config
    parameters = inspect.signature(uvicorn_config.__init__).parameters
    if "timeout_worker_healthcheck" not in parameters:
        return {}
    return {"timeout_worker_healthcheck": configured_worker_healthcheck_timeout()}
