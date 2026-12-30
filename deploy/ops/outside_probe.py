#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""medradar-outside — the first reader from outside.

Why this exists
---------------
The web box probes itself on 127.0.0.1. That probe can never see DNS, TCP or
TLS, and it is structurally blind to what a first-time reader pays. Measured on
2026-12-05 from a cold connection: first visit to / took 1.80 s and the same
page on a warm connection took 0.52 s. The difference is connection setup, which
no localhost probe can observe.

This runs on a different machine in a different region and answers, per route:

  cold  - a brand-new connection: DNS + TCP + TLS + first byte
  warm  - the same request on a reused connection
  body  - status, size, and whether the page actually says something

Written for Python 3.6 (TencentOS Server 3.3 ships 3.6.8): no dataclasses, no
`from __future__ import annotations`, no PEP 585 generics in annotations.
Standard library only.

Exit codes: 0 healthy, 1 a failure state (consecutive_failures reached), 2 usage.
"""

import http.client
import json
import socket
import ssl
import sys
import urllib.request
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
STATE = HERE / "state.json"
HISTORY = HERE / "history.jsonl"

DEFAULTS = {
    "host": "medradar.icu",
    "routes": ["/", "/areas", "/sources", "/ops"],
    "timeout_s": 25.0,
    "warm_max_s": 1.0,          # QUALITY_GATES 9: "every page under ~1 s"
    # Per-route budgets, because the routes do not have the same job. A reader page must answer
    # fast; /ops is the operator page and walks a 3.4 GB store for the coverage audit, so it is
    # held to a looser budget rather than the same one. Measured 2026-12-05 over four samples:
    # / 478-3997 ms, /areas 388-654 ms, /sources 477-2142 ms, /ops 421-14296 ms. The wide /ops
    # range is real and is why one flat threshold would either miss it or cry every run.
    "cold_max_s": {"/": 2.5, "/areas": 2.5, "/sources": 2.5, "/ops": 20.0},
    "cert_warn_days": 30,
    # Where this box reports to, so `/ops` can show a measurement made from outside the site.
    # Empty means "do not report" - the file on this disk stays the record either way.
    "beacon_url": "https://medradar.icu/api/outside-beacon",
    "consecutive_failures": 2,   # one blip is noise, two is a state
    "must_say": {
        "/": "MedRadar",
        "/sources": "source",
    },
}

#: Written while a failure is a *state*, removed the moment it clears. A file rather than an
#: email because the project has no notification channel yet: `notification_channel: none` was
#: the reason a failed unit went unreported for days. A file at a known path is readable by a
#: human, by systemd, and by the next agent, which is what "visible" has to mean first.
ALERT = HERE / "ALERT"


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def tcp_tls_get(host, path, timeout):
    """One brand-new connection: DNS, TCP, TLS, request, first byte, body."""
    out = {"path": path, "ok": False, "stage": "dns", "dns_ms": None,
           "tcp_ms": None, "tls_ms": None, "ttfb_ms": None, "total_ms": None,
           "status": None, "bytes": 0, "cert_days": None, "error": None,
           "text": ""}
    t0 = time.perf_counter()
    try:
        infos = socket.getaddrinfo(host, 443, proto=socket.IPPROTO_TCP,
                                   family=socket.AF_INET)
        out["dns_ms"] = round((time.perf_counter() - t0) * 1000)
        family, socktype, proto, _canon, addr = infos[0]
    except OSError as exc:
        out["error"] = "dns: %s" % exc
        return out

    out["stage"] = "tcp"
    t1 = time.perf_counter()
    raw = socket.socket(family, socktype, proto)
    raw.settimeout(timeout)
    try:
        raw.connect(addr)
        out["tcp_ms"] = round((time.perf_counter() - t1) * 1000)
    except OSError as exc:
        out["error"] = "tcp: %s" % exc
        raw.close()
        return out

    out["stage"] = "tls"
    t2 = time.perf_counter()
    ctx = ssl.create_default_context()
    try:
        tls = ctx.wrap_socket(raw, server_hostname=host)
        out["tls_ms"] = round((time.perf_counter() - t2) * 1000)
    except ssl.SSLError as exc:
        out["error"] = "tls: %s" % exc
        raw.close()
        return out

    try:
        cert = tls.getpeercert()
        not_after = cert.get("notAfter")
        if not_after:
            exp = datetime.strptime(not_after, "%b %d %H:%M:%S %Y %Z")
            exp = exp.replace(tzinfo=timezone.utc)
            out["cert_days"] = (exp - datetime.now(timezone.utc)).days
    except (ValueError, AttributeError):
        pass

    out["stage"] = "http"
    req = ("GET %s HTTP/1.1\r\nHost: %s\r\n"
           "User-Agent: medradar-outside/1 (availability probe)\r\n"
           "Accept: text/html\r\nConnection: close\r\n\r\n" % (path, host))
    t3 = time.perf_counter()
    chunks = []
    try:
        tls.sendall(req.encode())
        first = None
        while True:
            piece = tls.recv(65536)
            if not piece:
                break
            if first is None:
                first = time.perf_counter()
                out["ttfb_ms"] = round((first - t3) * 1000)
            chunks.append(piece)
    except OSError as exc:
        out["error"] = "read: %s" % exc
        tls.close()
        return out
    finally:
        try:
            tls.close()
        except OSError:
            pass

    out["total_ms"] = round((time.perf_counter() - t3) * 1000)
    body = b"".join(chunks)
    out["bytes"] = len(body)
    head = body.split(b"\r\n\r\n", 1)
    try:
        status_line = head[0].split(b"\r\n", 1)[0].decode("latin-1")
        out["status"] = int(status_line.split()[1])
    except (IndexError, ValueError):
        out["error"] = "no status line"
        return out
    out["ok"] = 200 <= out["status"] < 400
    if len(head) > 1:
        out["text"] = head[1].decode("utf-8", "replace")
    return out


def limit_for(cfg, route):
    """The cold budget for one route; a mapping keyed by route, or one number for all."""
    limits = cfg.get("cold_max_s")
    if isinstance(limits, dict):
        return float(limits.get(route, limits.get("*", 2.5)))
    return float(limits)


def judge(cfg, host):
    """Probe every route; return (records, failures)."""
    records = []
    failures = []

    for route in cfg["routes"]:
        r = tcp_tls_get(host, route, cfg["timeout_s"])
        rec = {"at": now(), "route": route, "kind": "cold",
               "dns_ms": r["dns_ms"], "tcp_ms": r["tcp_ms"], "tls_ms": r["tls_ms"],
               "ttfb_ms": r["ttfb_ms"], "total_ms": r["total_ms"],
               "status": r["status"], "bytes": r["bytes"],
               "cert_days": r["cert_days"]}

        if not r["ok"]:
            failures.append("%s cold failed at %s: %s"
                            % (route, r["stage"], r.get("error") or r["status"]))
            rec["verdict"] = "fail"
            rec["reason"] = r.get("error") or ("status %s" % r["status"])
            records.append(rec)
            continue

        cold_s = (r["ttfb_ms"] or 0) / 1000.0
        budget = limit_for(cfg, route)
        rec["verdict"] = "ok"
        if cold_s > budget:
            rec["verdict"] = "slow_cold"
            failures.append("%s first byte %.2fs > %.1fs"
                            % (route, cold_s, budget))
        if r["cert_days"] is not None and r["cert_days"] < cfg["cert_warn_days"]:
            failures.append("certificate expires in %d days" % r["cert_days"])

        want = cfg["must_say"].get(route)
        if want and want.lower() not in r["text"].lower():
            rec["verdict"] = "empty"
            failures.append("%s answered %s but does not mention %r"
                            % (route, r["status"], want))

        records.append(rec)

    # Warm pass: one pre-connected TLS session, timed to response headers. http.client frames
    # each response and response.read() drains the full body before the next request; reading
    # only until the first header terminator left body bytes for the next route, whose recv then
    # returned them in ~0 ms. That made later warm_ms values look fast while measuring nothing.
    conn = None
    try:
        context = ssl.create_default_context()
        conn = http.client.HTTPSConnection(host, timeout=cfg["timeout_s"], context=context)
        conn.connect()
        try:
            for route in cfg["routes"]:
                if conn.sock is None:
                    failures.append("warm pass connection closed before %s" % route)
                    break
                t0 = time.perf_counter()
                conn.request("GET", route, headers={
                    "User-Agent": "medradar-outside/1 (availability probe)",
                    "Accept": "text/html",
                    "Connection": "keep-alive",
                })
                response = conn.getresponse()
                ttfb = (time.perf_counter() - t0) * 1000
                body = response.read()
                verdict = "ok"
                if not (200 <= response.status < 400):
                    verdict = "bad_warm"
                    failures.append("%s warm answered %s" % (route, response.status))
                if ttfb / 1000.0 > cfg["warm_max_s"]:
                    if verdict == "ok":
                        verdict = "slow_warm"
                    failures.append("%s warm %.2fs > %.1fs"
                                    % (route, ttfb / 1000.0, cfg["warm_max_s"]))
                records.append({"at": now(), "route": route, "kind": "warm",
                                "status": response.status, "ttfb_ms": round(ttfb),
                                "bytes": len(body), "verdict": verdict})
                if response.will_close or conn.sock is None:
                    failures.append("warm pass connection closed after %s" % route)
                    break
        finally:
            conn.close()
    except (OSError, http.client.HTTPException) as exc:
        failures.append("warm pass failed: %s" % exc)

    return records, failures


def load_state():
    try:
        return json.loads(STATE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"streak": 0, "since": None}


BEACON_TOKEN_FILE = HERE / "beacon.token"


def beacon_payload(state, records, issues=None):
    """The observer's claim, including why a pass was not fully within budget.

    Cold status answers reachability; warm_ms answers reused-connection latency. Issues are the
    exact failure strings from this pass, so the site can distinguish a dead route from a page
    that answered but missed its quality gate. The receiver bounds and escapes display.
    """
    warm = {}
    for rec in records:
        if rec.get("kind") != "warm":
            continue
        route = str(rec.get("route") or "")
        ms = rec.get("ttfb_ms")
        if route and route not in warm and isinstance(ms, (int, float)):
            warm[route] = ms

    cold = [rec for rec in records if rec.get("kind") == "cold"]
    routes = {}
    for rec in cold:
        route = str(rec.get("route") or "")
        if not route or route in routes:
            continue
        ttfb = rec.get("ttfb_ms")
        entry = {"status": rec.get("status"),
                 "last_ms": ttfb,
                 "median_ms": ttfb}
        if route in warm:
            entry["warm_ms"] = warm[route]
        routes[route] = entry
    return {
        "observer": "tc2 (Nanjing)",
        "checked_at": state.get("last_run"),
        "streak": int(state.get("streak") or 0),
        "failing": next((r["route"] for r in cold
                         if not (isinstance(r.get("status"), int) and 200 <= r["status"] < 400)),
                        None),
        "routes": routes,
        "issues": [str(item)[:240] for item in (issues or [])][:12],
    }


def push_beacon(cfg, state, records, issues=None):
    """Send this pass to the site so `/ops` can show a measurement from outside itself.

    The site cannot test its own availability - a connect to its own public IP takes the loopback
    path - so this box's reading is the only one that is evidence. Until round 39 that reading lived
    in `/opt/medradar-outside/state.json` on a second machine nobody looks at, which is the same
    blindness the ALERT file was written to fix, one directory further away.

    Deliberately never raises and never affects the exit code: the observation is the job, the
    delivery is a convenience. A beacon that fails because the site is down would turn an outage into
    two outages, and the file on this box remains the record either way.
    """
    url = str(cfg.get("beacon_url") or "").strip()
    if not url:
        return "beacon skipped: no beacon_url in config.json"
    try:
        token = BEACON_TOKEN_FILE.read_text(encoding="utf-8").strip()
    except OSError:
        return "beacon skipped: no token at %s" % BEACON_TOKEN_FILE
    if not token:
        return "beacon skipped: token file is empty"

    body = json.dumps(beacon_payload(state, records, issues),
                      ensure_ascii=False).encode("utf-8")

    request = urllib.request.Request(url, data=body, method="POST")
    request.add_header("Content-Type", "application/json")
    request.add_header("X-Medradar-Beacon", token)
    request.add_header("User-Agent", "medradar-outside/1")
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            return "beacon: HTTP %s" % response.status
    except Exception as problem:                     # noqa: BLE001 - delivery never fails the pass
        return "beacon: not delivered (%s)" % problem


def save_state(state):
    try:
        STATE.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    except OSError:
        pass


def main(argv):
    cfg = dict(DEFAULTS)
    cfgfile = HERE / "config.json"
    if cfgfile.is_file():
        try:
            cfg.update(json.loads(cfgfile.read_text(encoding="utf-8")))
        except ValueError as exc:
            print("config.json is not valid JSON: %s" % exc, file=sys.stderr)
            return 2

    host = cfg["host"]
    records, failures = judge(cfg, host)

    state = load_state()
    if failures:
        state["streak"] = int(state.get("streak", 0)) + 1
        if state.get("since") is None:
            state["since"] = now()
    else:
        state["streak"] = 0
        state["since"] = None
    state["last_run"] = now()
    save_state(state)
    print(push_beacon(cfg, state, records, failures))

    try:
        with HISTORY.open("a", encoding="utf-8") as fh:
            for rec in records:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except OSError:
        pass

    for rec in records:
        if rec["kind"] == "cold":
            print("%-12s %4s  dns=%s tcp=%s tls=%s ttfb=%sms  %s" % (
                rec["route"], rec.get("status") or "-", rec.get("dns_ms"),
                rec.get("tcp_ms"), rec.get("tls_ms"), rec.get("ttfb_ms"),
                rec["verdict"]))
    print("streak=%d/%d failures=%d"
          % (state["streak"], cfg["consecutive_failures"], len(failures)))
    for f in failures:
        print("  ! %s" % f)

    # Non-zero only once the failure is a state: systemd then marks the unit
    # failed and `systemctl --failed` answers "is the outside check broken?".
    hard = state["streak"] >= cfg["consecutive_failures"]

    # The alert file is the visible half: a state nobody can see is the same blindness the
    # project keeps paying for. Written once a failure is a state, removed the moment it clears,
    # so `ls ALERT` answers "is production broken right now" without reading a log.
    try:
        if hard:
            ALERT.write_text(json.dumps({
                "since": state.get("since"),
                "streak": state["streak"],
                "checked_at": state["last_run"],
                "host": host,
                "failures": failures,
            }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print("ALERT written: %s" % ALERT)
        elif ALERT.exists():
            ALERT.unlink()
            print("ALERT cleared")
    except OSError as problem:
        print("could not update %s: %s" % (ALERT, problem))

    return 1 if hard else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
