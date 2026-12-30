"""Blocking route handlers must not grow one AnyIO thread pool per crawler.

2026-12-30: with AnyIO defaults each of two workers reached 33/40 threads
under blocking /paper + /device bursts, pinning both CPUs at 100% and making
/healthz time out. make_app installs a startup handler that caps the default
thread limiter per worker (default 8, env MEDRADAR_BLOCKING_THREADS).
"""
from __future__ import annotations

import anyio
from medradar.product import web


class _DummyRouter:
    def __init__(self) -> None:
        self.on_startup = []


class _DummyApp:
    def __init__(self) -> None:
        self.router = _DummyRouter()


def _make(monkeypatch):
    dummy = _DummyApp()
    import medradar.product.api as api
    monkeypatch.setattr(api, "create_app", lambda **kwargs: dummy)
    return web.make_app(), dummy


def test_blocking_thread_cap_parses_env_and_fails_safe(monkeypatch):
    monkeypatch.delenv("MEDRADAR_BLOCKING_THREADS", raising=False)
    assert web._blocking_thread_cap() == 8
    monkeypatch.setenv("MEDRADAR_BLOCKING_THREADS", "5")
    assert web._blocking_thread_cap() == 5
    monkeypatch.setenv("MEDRADAR_BLOCKING_THREADS", "bogus")
    assert web._blocking_thread_cap() == 8
    monkeypatch.setenv("MEDRADAR_BLOCKING_THREADS", "0")
    assert web._blocking_thread_cap() == 8


def test_make_app_installs_startup_cap_on_the_default_limiter(monkeypatch):
    monkeypatch.setenv("MEDRADAR_BLOCKING_THREADS", "6")
    app, dummy = _make(monkeypatch)
    assert app is dummy
    assert len(dummy.router.on_startup) == 1
    handler = dummy.router.on_startup[0]

    async def exercise():
        await handler()
        import anyio.to_thread
        return anyio.to_thread.current_default_thread_limiter().total_tokens

    assert anyio.run(exercise) == 6


def test_cap_is_registered_on_the_gated_inner_app(monkeypatch):
    # Production create_app returns AlphaGate(FastAPI): the hook belongs on .app.
    dummy = _DummyApp()

    class _Gate:
        def __init__(self, app):
            self.app = app

    import medradar.product.api as api
    monkeypatch.setattr(api, "create_app", lambda **kwargs: _Gate(dummy))
    app = web.make_app()
    assert isinstance(app, _Gate) and app.app is dummy
    assert len(dummy.router.on_startup) == 1
    handler = dummy.router.on_startup[0]

    async def exercise():
        await handler()
        import anyio.to_thread
        return anyio.to_thread.current_default_thread_limiter().total_tokens

    assert anyio.run(exercise) == 8
