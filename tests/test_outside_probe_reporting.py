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


def test_judge_marks_slow_warm_record_and_keeps_its_exact_budget_failure(monkeypatch):
    class FakeTLS:
        def __init__(self):
            self.buffer = b""

        def sendall(self, data):
            self.buffer = b"HTTP/1.1 200 OK\\r\\nContent-Length: 0\\r\\n\\r\\n"

        def recv(self, size):
            chunk, self.buffer = self.buffer, b""
            return chunk

        def close(self):
            pass

    class FakeContext:
        def wrap_socket(self, sock, server_hostname=None):
            return FakeTLS()

    def fake_cold(host, path, timeout):
        return {"ok": True, "stage": "http", "status": 200, "text": "", "ttfb_ms": 300,
                "total_ms": 320, "dns_ms": 1, "tcp_ms": 2, "tls_ms": 3,
                "bytes": 10, "cert_days": 60}

    ticks = iter([0.0, 1.25, 1.25, 1.55])
    monkeypatch.setattr(probe, "tcp_tls_get", fake_cold)
    monkeypatch.setattr(probe.socket, "create_connection", lambda *a, **k: object())
    monkeypatch.setattr(probe.ssl, "create_default_context", lambda: FakeContext())
    monkeypatch.setattr(probe.time, "perf_counter", lambda: next(ticks))
    cfg = {"routes": ["/areas", "/"], "timeout_s": 25.0, "warm_max_s": 1.0,
           "cold_max_s": {"/areas": 2.5, "/": 2.5}, "cert_warn_days": 30, "must_say": {}}
    records, failures = probe.judge(cfg, "example.invalid")
    warm = [record for record in records if record["kind"] == "warm"]
    assert [(item["route"], item["ttfb_ms"], item["verdict"]) for item in warm] == [
        ("/areas", 1250, "slow_warm"), ("/", 300, "ok"),
    ]
    assert failures == ["/areas warm 1.25s > 1.0s"]
    payload = probe.beacon_payload({"last_run": "2026-12-30T16:51:48Z", "streak": 1}, records, failures)
    assert payload["issues"] == failures
    assert payload["routes"]["/areas"]["warm_ms"] == 1250
    assert payload["routes"]["/"]["warm_ms"] == 300
    assert all(item["status"] == 200 for item in payload["routes"].values())
    assert payload["failing"] is None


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
