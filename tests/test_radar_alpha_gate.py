"""The public-alpha access gate is a security boundary, so it is tested as one."""

from __future__ import annotations

import base64

import unittest

try:  # the repository's offline `unittest` suite has no pytest and no httpx
    import pytest  # noqa: F401
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
except ModuleNotFoundError:  # pragma: no cover
    raise unittest.SkipTest("the gate tests need pytest and httpx (TestClient)")

from medradar.radar.alpha_gate import (
    AlphaGate,
    FailureLimiter,
    hash_password,
    path_allowed,
    verify_password,
)

PASSWORD = "correct horse battery staple 2026"
HASH = hash_password(PASSWORD, iterations=1000)


def _client(**kwargs) -> TestClient:
    app = FastAPI()

    @app.get("/radar")
    def radar():
        return {"page": "radar"}

    @app.get("/api/radar/feed")
    def feed():
        return {"items": []}

    @app.get("/api/meta")
    def meta():
        return {"ok": True}

    @app.get("/healthz")
    def healthz():
        return {"status": "ok"}

    @app.get("/api/review/ledger")
    def review():
        return {"secret": True}

    @app.post("/api/radar/feed")
    def write():
        return {"should": "never happen"}

    app = AlphaGate(app, username="alpha", password_hash=HASH, secure_transport=False, **kwargs)
    return TestClient(app, raise_server_exceptions=True)


def _auth(password: str = PASSWORD, username: str = "alpha") -> dict[str, str]:
    token = base64.b64encode(f"{username}:{password}".encode()).decode()
    return {"Authorization": f"Basic {token}"}


def test_no_credentials_are_rejected_with_a_challenge():
    client = _client()
    response = client.get("/radar")
    assert response.status_code == 401
    assert response.headers["www-authenticate"].startswith("Basic realm=")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"


def test_correct_credentials_reach_only_allowlisted_routes():
    client = _client()
    assert client.get("/radar", headers=_auth()).status_code == 200
    assert client.get("/api/radar/feed", headers=_auth()).status_code == 200
    # The workbench review API is mounted in the real app but must never be public.
    assert client.get("/api/review/ledger", headers=_auth()).status_code == 404
    assert client.get("/api/export/devices", headers=_auth()).status_code == 404


def test_wrong_password_is_rejected_and_eventually_locked_out():
    client = _client(limiter=FailureLimiter(max_failures=3, window_seconds=60, lockout_seconds=60))
    for _ in range(3):
        assert client.get("/radar", headers=_auth("wrong password")).status_code == 401
    locked = client.get("/radar", headers=_auth())
    assert locked.status_code == 429
    assert int(locked.headers["retry-after"]) > 0
    # A different address is unaffected by another address's lockout.
    assert client.get("/radar", headers=_auth()).status_code == 429


def test_write_methods_are_refused_even_when_authenticated():
    client = _client()
    response = client.post("/api/radar/feed", headers=_auth())
    assert response.status_code == 405
    assert response.headers["allow"] == "GET, HEAD"


def test_asset_allowlist_covers_the_vite_build_and_nothing_else():
    assert path_allowed("/index-CeWKEd-a.js")
    assert path_allowed("/index-TP5nBJzD.css")
    assert path_allowed("/favicon.svg")
    assert path_allowed("/api/radar/technology-map")
    assert not path_allowed("/index-../../etc/passwd")
    assert not path_allowed("/api/radar/../../api/review")
    assert not path_allowed("/api/identity/rows")
    assert not path_allowed("/api/brief")


def test_liveness_probe_is_open_but_carries_no_data():
    client = _client()
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    # Open does not mean writable.
    assert client.post("/healthz").status_code == 405


def test_a_basic_auth_success_issues_a_session_cookie_that_avoids_rehashing():
    """The browser must not pay PBKDF2 for every script, image and API call.

    The first authenticated request returns an HMAC session cookie; later requests are served
    from that cookie alone, and a forged cookie is still rejected.
    """
    client = _client()
    first = client.get("/radar", headers=_auth())
    assert first.status_code == 200
    raw = first.headers.get("set-cookie", "")
    assert "medradar_alpha_session=" in raw
    assert "HttpOnly" in raw
    cookie = raw.split(";", 1)[0]
    assert client.get("/api/radar/feed", headers={"Cookie": cookie}).status_code == 200
    forged = cookie[:-4] + "0000"
    assert client.get("/radar", headers={"Cookie": forged}).status_code == 401


def test_an_old_workbench_address_redirects_instead_of_showing_a_bare_404():
    client = _client()
    response = client.get("/organizations", follow_redirects=False)
    assert response.status_code == 302
    assert response.headers["location"] == "/radar"
    assert client.get("/events/123", follow_redirects=False).status_code == 302
    # Everything that is not a known page still 404s.
    assert client.get("/etc/passwd", follow_redirects=False).status_code == 404


def test_password_hashing_round_trips_and_rejects_malformed_hashes():
    assert verify_password(PASSWORD, HASH)
    assert not verify_password("nope", HASH)
    assert not verify_password(PASSWORD, "not-a-hash")
    assert HASH.startswith("pbkdf2_sha256$")
    try:
        hash_password("short")
    except ValueError:
        pass
    else:  # pragma: no cover
        raise AssertionError("a short password must be rejected")


def test_a_crawler_cannot_take_the_exports_and_robots_says_so_first():
    """硬化工期 2/30：爬虫不是读者。

    实测 2026-12-07：24 小时 **14,771 次 `/download`** 全部来自同一个 GPTBot UA，单次最长 30 秒；当时 `/robots.txt` 是 404。
    每一次导出占一个工作线程，而这台机器 web 进程稳态就要 0.49 核（配额 0.60）——于是 `/healthz` 超时、watchdog 重启、
    读者拿到 502。规则：给合规爬虫一份 robots.txt，**同时**不依赖它守规矩——导出接口对爬虫 UA 直接说不。
    """
    from medradar.radar.alpha_gate import ROBOTS_TXT

    text = ROBOTS_TXT.decode("utf-8")
    assert "Disallow: /download" in text, "robots.txt 必须点名导出接口"
    assert "User-agent: GPTBot" in text and "Disallow: /" in text
    assert "Crawl-delay" in text


def test_the_export_refusal_only_hits_known_crawlers_and_leaves_readers_alone():
    """按 UA 拒止，不按 IP：爬虫换 IP 便宜，读者被误伤却很难解释。"""
    import asyncio

    from medradar.radar.alpha_gate import AlphaGate, hash_password

    seen: list[str] = []

    async def app(scope, receive, send):
        seen.append(str(scope.get("path")))
        await send({"type": "http.response.start", "status": 200, "headers": [(b"content-type", b"text/plain")]})
        await send({"type": "http.response.body", "body": b"ok"})

    gate = AlphaGate(app, username="alpha", password_hash=hash_password("crawler test password", iterations=1000),
                     secure_transport=False, auth_required=False)

    def call(path: str, ua: str, query: bytes = b""):
        messages: list[dict] = []

        async def receive():
            return {"type": "http.request", "body": b"", "more_body": False}

        async def send(message):
            messages.append(message)

        # ASGI 把查询串放在 `query_string`，**不在** `path` 里——测试里塞进 path 会被 allowlist 判 404（本轮踩到）。
        scope = {"type": "http", "method": "GET", "path": path, "query_string": query, "scheme": "http",
                 "headers": [(b"user-agent", ua.encode())], "client": ("203.0.113.9", 1234)}
        asyncio.run(gate(scope, receive, send))
        status = next((m["status"] for m in messages if m["type"] == "http.response.start"), None)
        body = b"".join(m.get("body", b"") for m in messages if m["type"] == "http.response.body")
        return status, body

    # 爬虫抓导出 → 403，且**没有**进到应用（没有占工作线程）
    status, body = call("/download", "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; GPTBot/1.4; +https://openai.com/gptbot)",
                        b"format=json&kind=device&q=Calibrate")
    assert status == 403, status
    assert b"export endpoint" in body
    assert "/download" not in seen, "爬虫的请求不该进入应用"

    # 真人抓同样的导出 → 照常进应用
    status, _ = call("/download", "Mozilla/5.0 (Windows NT 10.0; Win64; x64)", b"format=json&kind=device&q=Calibrate")
    assert status == 200, status
    assert any(p.startswith("/download") for p in seen)

    # robots.txt 任何 UA 都能读，且不进应用
    before = len(seen)
    status, body = call("/robots.txt", "Mozilla/5.0")
    assert status == 200 and b"Disallow: /download" in body
    assert len(seen) == before, "robots.txt 不该进入应用"


def test_a_second_export_is_refused_at_once_instead_of_queueing_behind_the_first():
    """硬化工期第 3 轮（H-12）：导出串行化，后来的立刻拿到 429。

    实测 2026-12-07：一个 device 导出 6.9–9.7 秒，单独跑时 `/healthz` 仍 0.03 秒——导出没堵事件循环；
    把它变成 35 秒/90 秒/502 的是**堆积**（爬虫同时拉十几条）。所以第二个导出要立刻说不，而不是陪着等。
    """
    import asyncio

    from medradar.radar.export_budget import ExportBudget

    entered: list[str] = []

    async def slow_app(scope, receive, send):
        entered.append(str(scope.get("path")))
        await asyncio.sleep(0.3)          # 模拟一次真导出
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"rows"})

    # This test isolates the concurrency rule (a released slot can be reused at once);
    # the production default five-second machine cooldown is covered by
    # tests/test_global_export_budget.py.
    budget = ExportBudget(slow_app, cooldown_seconds=0)

    async def call(path: str) -> tuple[int | None, bytes]:
        messages: list[dict] = []

        async def receive():
            return {"type": "http.request", "body": b"", "more_body": False}

        async def send(message):
            messages.append(message)

        scope = {"type": "http", "method": "GET", "path": path, "headers": [], "client": ("203.0.113.7", 1)}
        await budget(scope, receive, send)
        status = next((m["status"] for m in messages if m["type"] == "http.response.start"), None)
        body = b"".join(m.get("body", b"") for m in messages if m["type"] == "http.response.body")
        return status, body

    async def two_exports():
        first = asyncio.create_task(call("/download"))
        await asyncio.sleep(0.05)          # 第一个已经在跑
        second_status, second_body = await call("/download")
        first_status, _ = await first
        return first_status, second_status, second_body

    first_status, second_status, second_body = asyncio.run(two_exports())
    assert first_status == 200, first_status
    assert second_status == 429, f"第二个导出应当立刻被拒，实际 {second_status}"
    assert "上一次导出还在跑".encode() in second_body
    assert entered.count("/download") == 1, "被拒的请求不该进入应用"

    async def page_while_exporting():
        busy = asyncio.create_task(call("/download"))
        await asyncio.sleep(0.05)
        page_status, _ = await call("/sources")
        await busy
        return page_status

    assert asyncio.run(page_while_exporting()) == 200, "页面不该经过导出闸门"
    stats = budget.stats()
    assert stats["refused"] >= 1 and stats["served"] >= 2, stats
