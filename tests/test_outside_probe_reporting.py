r"""The managed outside observer must send reachability and quality evidence together."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "deploy" / "ops" / "outside_probe.py"
spec = importlib.util.spec_from_file_location("managed_outside_probe", SCRIPT)
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)


def _records():
    return [
        {"kind": "cold", "route": "/", "status": 200, "ttfb_ms": 677},
        {"kind": "cold", "route": "/areas", "status": 200, "ttfb_ms": 388},
        {"kind": "cold", "route": "/sources", "status": 200, "ttfb_ms": 778},
        {"kind": "cold", "route": "/ops", "status": 200, "ttfb_ms": 1240},
        {"kind": "warm", "route": "/", "ttfb_ms": 401, "verdict": "ok"},
        {"kind": "warm", "route": "/areas", "ttfb_ms": 1428, "verdict": "slow_warm"},
        {"kind": "warm", "route": "/sources", "ttfb_ms": 0, "verdict": "ok"},
        {"kind": "warm", "route": "/ops", "ttfb_ms": 1119, "verdict": "slow_warm"},
    ]


def test_payload_keeps_cold_status_warm_latency_and_exact_quality_issues_separate():
    issues = ["/areas warm 1.43s > 1.0s", "/ops warm 1.12s > 1.0s"]
    body = probe.beacon_payload(
        {"last_run": "2026-12-30T16:51:48Z", "streak": 4}, _records(), issues,
    )
    assert body["observer"] == "tc2 (Nanjing)"
    assert body["checked_at"] == "2026-12-30T16:51:48Z"
    assert body["streak"] == 4 and body["failing"] is None
    assert set(body["routes"]) == {"/", "/areas", "/sources", "/ops"}
    assert all(item["status"] == 200 for item in body["routes"].values())
    assert body["routes"]["/areas"]["last_ms"] == 388
    assert body["routes"]["/areas"]["warm_ms"] == 1428
    assert body["routes"]["/ops"]["last_ms"] == 1240
    assert body["routes"]["/ops"]["warm_ms"] == 1119
    assert body["issues"] == issues
    assert json.loads(json.dumps(body)) == body


def test_payload_without_issues_or_warm_evidence_invents_neither():
    body = probe.beacon_payload(
        {"last_run": "2026-12-30T16:55:00Z", "streak": 0},
        [{"kind": "cold", "route": "/", "status": 200, "ttfb_ms": 300}],
    )
    assert body["issues"] == [] and body["failing"] is None
    assert body["routes"]["/"] == {"status": 200, "last_ms": 300, "median_ms": 300}
    assert "warm_ms" not in body["routes"]["/"]


def test_payload_bounds_remote_issue_text_and_keeps_first_cold_sample():
    records = [
        {"kind": "cold", "route": "/", "status": 200, "ttfb_ms": 111},
        {"kind": "cold", "route": "/", "status": 503, "ttfb_ms": 999},
    ]
    issues = [("issue-%02d-" % i) + ("x" * 300) for i in range(20)]
    body = probe.beacon_payload({"last_run": None, "streak": 1}, records, issues)
    assert len(body["issues"]) == 12 and all(len(item) == 240 for item in body["issues"])
    assert body["routes"]["/"]["status"] == 200 and body["routes"]["/"]["last_ms"] == 111


def test_judge_reads_full_warm_bodies_then_marks_slow_exact_budget_failure(monkeypatch):
    bodies = {"/areas": b"a" * 100, "/": b"b" * 40}
    seen = {"reads": [], "conn": None}

    class FakeWarmResponse:
        def __init__(self, route):
            self.route = route
            self.status = 200
            self.will_close = False

        def read(self):
            seen["reads"].append(self.route)
            return bodies[self.route]

    class FakeHTTPSConnection:
        def __init__(self, host, timeout=None, context=None):
            self.host, self.timeout, self.context = host, timeout, context
            self.sock = None
            self.requests = []
            self.closed = False
            seen["conn"] = self

        def connect(self):
            self.sock = object()

        def request(self, method, route, headers=None):
            self.requests.append((method, route, headers))

        def getresponse(self):
            return FakeWarmResponse(self.requests[-1][1])

        def close(self):
            self.closed = True
            self.sock = None

    def fake_cold(host, path, timeout):
        return {"ok": True, "stage": "http", "status": 200, "text": "", "ttfb_ms": 300,
                "total_ms": 320, "dns_ms": 1, "tcp_ms": 2, "tls_ms": 3,
                "bytes": 10, "cert_days": 60}

    ticks = iter([0.0, 1.25, 1.25, 1.55])
    monkeypatch.setattr(probe, "tcp_tls_get", fake_cold)
    monkeypatch.setattr(probe.ssl, "create_default_context", lambda: "test-context")
    monkeypatch.setattr(probe.http.client, "HTTPSConnection", FakeHTTPSConnection)
    monkeypatch.setattr(probe.time, "perf_counter", lambda: next(ticks))
    cfg = {"routes": ["/areas", "/"], "timeout_s": 25.0, "warm_max_s": 1.0,
           "cold_max_s": {"/areas": 2.5, "/": 2.5}, "cert_warn_days": 30, "must_say": {}}
    records, failures = probe.judge(cfg, "example.invalid")
    warm = [record for record in records if record["kind"] == "warm"]
    assert [(item["route"], item["ttfb_ms"], item["bytes"], item["status"], item["verdict"])
            for item in warm] == [
        ("/areas", 1250, 100, 200, "slow_warm"), ("/", 300, 40, 200, "ok"),
    ]
    assert failures == ["/areas warm 1.25s > 1.0s"]
    conn = seen["conn"]
    assert conn.host == "example.invalid" and conn.timeout == 25.0 and conn.context == "test-context"
    assert conn.closed is True
    assert seen["reads"] == ["/areas", "/"]
    assert conn.requests == [
        ("GET", "/areas", {"User-Agent": "medradar-outside/1 (availability probe)",
                           "Accept": "text/html", "Connection": "keep-alive"}),
        ("GET", "/", {"User-Agent": "medradar-outside/1 (availability probe)",
                      "Accept": "text/html", "Connection": "keep-alive"}),
    ]
    payload = probe.beacon_payload({"last_run": "2026-12-30T16:51:48Z", "streak": 1}, records, failures)
    assert payload["issues"] == failures
    assert payload["routes"]["/areas"]["warm_ms"] == 1250
    assert payload["routes"]["/"]["warm_ms"] == 300
    assert all(item["status"] == 200 for item in payload["routes"].values())
    assert payload["failing"] is None


def test_warm_pass_flags_non_success_and_closed_connection_instead_of_claiming_ok(monkeypatch):
    seen = {"conn": None, "reads": 0}

    class FakeResponse:
        status = 503
        will_close = False

        def read(self):
            seen["reads"] += 1
            return b"unavailable"

    class FakeConn:
        def __init__(self, *args, **kwargs):
            self.sock = None
            self.requests = []
            seen["conn"] = self

        def connect(self):
            self.sock = object()

        def request(self, method, route, headers=None):
            self.requests.append(route)

        def getresponse(self):
            response = FakeResponse()
            response.will_close = len(self.requests) == 1
            return response

        def close(self):
            self.sock = None

    def fake_cold(host, path, timeout):
        return {"ok": True, "stage": "http", "status": 200, "text": "", "ttfb_ms": 100,
                "total_ms": 120, "dns_ms": 1, "tcp_ms": 2, "tls_ms": 3,
                "bytes": 10, "cert_days": 60}

    monkeypatch.setattr(probe, "tcp_tls_get", fake_cold)
    monkeypatch.setattr(probe.http.client, "HTTPSConnection", FakeConn)
    ticks = iter([0.0, 0.1, 0.1])
    monkeypatch.setattr(probe.time, "perf_counter", lambda: next(ticks))
    cfg = {"routes": ["/", "/ops"], "timeout_s": 25.0, "warm_max_s": 1.0,
           "cold_max_s": {"/": 2.5, "/ops": 20.0}, "cert_warn_days": 30, "must_say": {}}
    records, failures = probe.judge(cfg, "example.invalid")
    warm = [record for record in records if record["kind"] == "warm"]
    assert [(item["route"], item["status"], item["bytes"], item["verdict"]) for item in warm] == [
        ("/", 503, 11, "bad_warm"),
    ]
    assert failures == ["/ warm answered 503", "warm pass connection closed after /"]
    assert seen["conn"].requests == ["/"] and seen["reads"] == 1

class _Response:
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def test_authenticated_post_serializes_the_new_evidence_without_network(tmp_path, monkeypatch):
    token = tmp_path / "beacon.token"
    token.write_text("dummy-test-token", encoding="utf-8")
    captured = {}

    def fake_urlopen(request, timeout):
        captured["body"] = json.loads(request.data.decode("utf-8"))
        captured["headers"] = dict(request.header_items())
        captured["method"] = request.get_method()
        captured["timeout"] = timeout
        return _Response()

    monkeypatch.setattr(probe, "BEACON_TOKEN_FILE", token)
    monkeypatch.setattr(probe.urllib.request, "urlopen", fake_urlopen)
    issues = ["/areas warm 1.43s > 1.0s"]
    message = probe.push_beacon(
        {"beacon_url": "https://example.invalid/api/outside-beacon"},
        {"last_run": "2026-12-30T16:51:48Z", "streak": 4}, _records(), issues,
    )
    assert message == "beacon: HTTP 200" and captured["method"] == "POST" and captured["timeout"] == 15
    headers = {key.lower(): value for key, value in captured["headers"].items()}
    assert headers["x-medradar-beacon"] == "dummy-test-token"
    assert headers["content-type"] == "application/json"
    assert captured["body"]["issues"] == issues
    assert captured["body"]["routes"]["/ops"]["warm_ms"] == 1119
    assert captured["body"]["failing"] is None


def test_warm_pass_uses_real_keep_alive_http_framing_and_reads_each_full_body(monkeypatch):
    import http.client
    import http.server
    import threading

    bodies = {"/": b"root" * 10000, "/areas": b"A" * 128,
              "/sources": b"S" * 32000, "/ops": b"O" * 64}
    requests_seen = []

    class Handler(http.server.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *args):
            pass

        def do_GET(self):
            requests_seen.append(self.path)
            body = bodies[self.path]
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    port = server.server_address[1]

    def factory(host, timeout=None, context=None):
        return http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)

    def fake_cold(host, path, timeout):
        return {"ok": True, "stage": "http", "status": 200, "text": "", "ttfb_ms": 50,
                "total_ms": 60, "dns_ms": 1, "tcp_ms": 2, "tls_ms": 3,
                "bytes": 10, "cert_days": 60}

    monkeypatch.setattr(probe, "tcp_tls_get", fake_cold)
    monkeypatch.setattr(probe.http.client, "HTTPSConnection", factory)
    cfg = {"routes": ["/", "/areas", "/sources", "/ops"], "timeout_s": 10.0,
           "warm_max_s": 10.0, "cold_max_s": {"/": 2.5, "/areas": 2.5, "/sources": 2.5, "/ops": 20.0},
           "cert_warn_days": 30, "must_say": {}}
    try:
        records, failures = probe.judge(cfg, "127.0.0.1")
    finally:
        server.shutdown()
        server.server_close()
        worker.join(timeout=5)
    warm = [record for record in records if record["kind"] == "warm"]
    assert failures == []
    assert requests_seen == ["/", "/areas", "/sources", "/ops"]
    assert [(item["route"], item["status"], item["bytes"], item["verdict"]) for item in warm] == [
        ("/", 200, 40000, "ok"), ("/areas", 200, 128, "ok"),
        ("/sources", 200, 32000, "ok"), ("/ops", 200, 64, "ok"),
    ]
    payload = probe.beacon_payload({"last_run": "2026-12-30T17:12:12Z", "streak": 0}, records, failures)
    assert payload["issues"] == []
    assert [payload["routes"][route]["warm_ms"] for route in cfg["routes"]] == [item["ttfb_ms"] for item in warm]
