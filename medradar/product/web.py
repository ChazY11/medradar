"""Development/production server for the MedRadar workbench.

    python -m medradar web --port 8787 --host 127.0.0.1
    python -m medradar.product.web --open
    python -m medradar.product.web --workers 2

Serves the JSON API and the built React workbench from the same origin, so there is no CORS
configuration and no second process in normal use.

**Round 558 — `--workers` did not exist, and the box has two cores.**

Measured 2026-12-09 on the production service, 50 concurrent readers against `/daily`:

    single process   101 req/s   p50 165 ms   p95 2032 ms
    per request      3.5 ms      63 KB        300/300 succeeded

A single request takes 3.5 ms, so one process should sustain ~280 req/s; it sustained 101, and the p95 was twelve
times the p50 — that gap is queueing, not work. The cause was here: `uvicorn.run(app, ...)` was passed an *app
object*, and uvicorn only honours `workers` when it is given an import string it can re-import in each child. So the
service ran one process on a two-core host, and nothing in the unit file could change it.

`make_app` is that import string. It reads the same three directories from the environment, which
`main()` sets before uvicorn forks.
"""
from __future__ import annotations

import argparse
import faulthandler
import os
import sys
import threading
import webbrowser
from pathlib import Path

#: Environment names `make_app` reads. `main()` writes them before uvicorn forks, so every child sees the same
#: configuration the command line described. Named after the CLI flags rather than invented, so `--help` and the
#: environment tell one story.
ENV_DATA_DIR = "MEDRADAR_DATA_DIR"
ENV_PIPELINE_DB = "MEDRADAR_PIPELINE_DB"
ENV_RADAR_DIR = "MEDRADAR_RADAR_DIR"


def _enable_worker_faulthandler() -> bool:
    """Enable fatal-stack capture once in each web worker process.

    2026-12-30: on a 2-core host under sustained scan pressure, uvicorn's parent
    logged only ``Child process [pid] died`` for three workers; no Python
    traceback or kernel line survived to say whether a native extension faulted
    or a signal arrived. faulthandler writes the active Python stacks to stderr
    (journald here) on fatal signals, without changing request handling. It is
    diagnostic evidence for the next exit, not a claim to have found the cause.
    """
    if faulthandler.is_enabled():
        return False
    faulthandler.enable(all_threads=True)
    print(f"medradar worker diagnostics: faulthandler enabled pid={os.getpid()}", file=sys.stderr, flush=True)
    return True


def _blocking_thread_cap() -> int:
    """Maximum concurrent blocking route handlers per uvicorn worker."""
    raw = os.environ.get("MEDRADAR_BLOCKING_THREADS", "8")
    try:
        value = int(raw)
    except (TypeError, ValueError):
        return 8
    return value if value > 0 else 8


def make_app():
    """The application, built from the environment. uvicorn's `factory` entry point.

    Round 558. uvicorn re-imports this callable in every worker process, so it must take no arguments and must read
    its configuration from somewhere that survives a fork — that is what the three variables are.
    """
    _enable_worker_faulthandler()

    from .api import create_app

    app = create_app(
        data_dir=os.environ.get(ENV_DATA_DIR) or None,
        pipeline_db=os.environ.get(ENV_PIPELINE_DB) or None,
        radar_dir=os.environ.get(ENV_RADAR_DIR) or None,
    )
    # 2026-12-30: AnyIO's default is 40 blocking threads per worker. Two
    # uvicorn workers under a burst of heavy synchronous page renders grew to
    # 33/40 threads, saturated both CPUs and made /healthz time out for 8-15 s.
    # Cap the blocking pool per worker at startup; async /healthz never uses it.
    limit = _blocking_thread_cap()

    async def _cap_blocking_threads() -> None:
        import anyio.to_thread

        anyio.to_thread.current_default_thread_limiter().total_tokens = limit

    # create_app may return AlphaGate(FastAPI) or FastAPI itself. FastAPI 0.163
    # has no add_event_handler; the router startup list is the stable hook.
    inner = getattr(app, "app", app)
    on_startup = getattr(getattr(inner, "router", None), "on_startup", None)
    if not isinstance(on_startup, list):
        raise RuntimeError("web app does not expose a router startup hook for the blocking-thread cap")
    on_startup.append(_cap_blocking_threads)
    return app


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Serve the MedRadar workbench.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8787)
    parser.add_argument("--data-dir", default=None, help="snapshot directory or pipeline data root (default: medradar/product/snapshot)")
    parser.add_argument("--pipeline-db", default=None, help="read-only DATA-001 pipeline state database (default: <data-dir>/pipeline.db if present)")
    parser.add_argument("--radar-dir", default=None, help="RADAR-001 data directory (default: $MEDRADAR_RADAR_DIR, else data/radar)")
    parser.add_argument("--workers", type=int, default=1,
                        help="worker processes (default 1). Above 1, uvicorn re-imports the app per worker, so each "
                             "worker keeps its own page cache; the warm service fills one, not all.")
    parser.add_argument("--open", action="store_true", help="open the browser after start")
    parser.add_argument("--no-reload", action="store_true", help="disable the reload watcher")
    args = parser.parse_args(argv)

    if args.workers < 1:
        print("--workers must be at least 1", file=sys.stderr)
        return 2

    try:
        import uvicorn
    except ImportError:
        print("uvicorn is required: pip install 'fastapi' 'uvicorn'", file=sys.stderr)
        return 2

    url = "http://" + args.host + ":" + str(args.port)
    print("MedRadar workbench: " + url)
    print("API docs: " + url + "/api/docs")
    if args.open:
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()

    if args.workers > 1:
        # Set before uvicorn forks: the children inherit these, and `make_app` reads only these.
        if args.data_dir:
            os.environ[ENV_DATA_DIR] = str(args.data_dir)
        if args.pipeline_db:
            os.environ[ENV_PIPELINE_DB] = str(args.pipeline_db)
        if args.radar_dir:
            os.environ[ENV_RADAR_DIR] = str(args.radar_dir)
        print(f"workers: {args.workers}")
        from .worker_supervisor import install_worker_supervisor_diagnostics, worker_run_options

        install_worker_supervisor_diagnostics()
        uvicorn.run("medradar.product.web:make_app", factory=True, host=args.host,
                    port=args.port, log_level="info", workers=args.workers,
                    **worker_run_options())
        return 0

    from .api import create_app

    app = create_app(data_dir=args.data_dir, pipeline_db=args.pipeline_db,
                     radar_dir=args.radar_dir)
    uvicorn.run(app, host=args.host, port=args.port, log_level="info")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
