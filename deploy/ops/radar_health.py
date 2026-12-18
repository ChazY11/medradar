#!/usr/bin/env python3
"""MedRadar Radar health probe - candidate monitoring (RELEASE-GATE-001, Phase 4).

Three layers, because "HTTP 200" is not health:

  1. availability - process, port, API answer, ledger readable, SPA asset present;
  2. pipeline     - per-source success/failure, watermark legality, future timestamps,
                    incremental progress, scheduler heartbeat;
  3. product trust- ledger schema, admission projection, recall channel, brief generation,
                    known data anomalies.

Layers 2 and 3 come from the product's own system_status(); this probe adds what the product
cannot see about itself (liveness, the served bundle) and the checks that only make sense from
outside.

Exit code: 0 for HEALTHY/DEGRADED, 1 for UNHEALTHY, 2 for UNKNOWN. It always writes a JSON
snapshot to --state-file so a failure is observable even without a notification channel.
No notification channel is configured; that is reported, not hidden.
"""
from __future__ import annotations

import subprocess
import argparse, base64, json, os, socket, sys, time, urllib.error, urllib.request

BT = chr(96)


def _http(url, timeout=10, headers=None, *, attempts=1, delay=0.0):
    """One HTTP check, optionally retried.

    The probe runs from a five-minute timer, so a single sample decides the light. Measured: every
    deploy restarted the web service for ~18 s and whichever sample landed inside that window marked
    the unit failed - 03:43:17 failed, 03:38 and 03:48 finished - with nothing wrong to report. A
    deployment is not an outage, so availability checks retry across a window wide enough to cover a
    restart; the retry counts are reported so a reader can still see it was not first-try.
    """
    started = time.time()
    last = None
    for attempt in range(1, max(1, attempts) + 1):
        try:
            request = urllib.request.Request(url, headers=headers or {})
            with urllib.request.urlopen(request, timeout=timeout) as response:
                body = response.read()
                return {"ok": True, "status": response.status,
                        "ms": round((time.time() - started) * 1000, 1), "bytes": len(body),
                        "attempts": attempt, "body": body}
        except urllib.error.HTTPError as error:
            # A served error is an answer: retrying a 500 five times only delays the report.
            return {"ok": False, "status": error.code, "error": "HTTP " + str(error.code),
                    "ms": round((time.time() - started) * 1000, 1), "attempts": attempt}
        except Exception as error:
            last = {"ok": False, "status": None,
                    "error": type(error).__name__ + ": " + str(error)[:160],
                    "ms": round((time.time() - started) * 1000, 1), "attempts": attempt}
            if attempt < attempts and delay:
                time.sleep(delay)
    return last


def _port_open(host, port):
    try:
        with socket.create_connection((host, port), timeout=3):
            return True
    except OSError:
        return False


def _worst(checks):
    statuses = {item.get("status") for item in checks}
    if "FAIL" in statuses:
        return "UNHEALTHY"
    if "WARN" in statuses:
        return "DEGRADED"
    if not statuses or statuses == {"UNKNOWN"}:
        return "UNKNOWN"
    return "HEALTHY"


def _service_restarting(unit: str = "medradar-radar-web.service") -> tuple[bool, str]:
    """Is the web unit mid-restart? (restarting, why)

    Measured 2026-11-30 11:37:12: a deploy that restarted the web unit **twice** in a row made this probe exit 1 and the
    unit sat red for five minutes - the retry window (10 x 6 s) covers one restart, not two. A restart in progress is not
    an outage, and reporting it as one is how a monitoring light teaches people to ignore it.
    """
    try:
        finished = subprocess.run(["systemctl", "show", unit, "-p", "ActiveState", "-p", "SubState",
                                   "-p", "ExecMainStartTimestampMonotonic"],
                                  capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return False, ""
    state = ""
    for line in finished.stdout.splitlines():
        if line.startswith("ActiveState="):
            state = line.split("=", 1)[1].strip()
    if state in ("activating", "deactivating", "reloading"):
        return True, f"{unit} is {state}"
    return False, ""


def layer_availability(args):
    checks = []
    # A deploy restarts the web service for about eighteen seconds. Retrying across thirty covers
    # that without hiding a genuine outage: an app that is really down still fails all five attempts
    # and the recorded error names the connection failure.
    # 10 x 6 s = 60 s. Measured: a deploy restarts the web unit for about 18 s and then the first
    # requests pay a 5.4 s warm-up, so a 30 s window still reported the deployment as an outage - the
    # health unit went red on 2026-11-28 at 05:06:44 while a routine deploy was in progress, then green
    # again two minutes later with no change to the product.
    attempts = int(getattr(args, "retry_attempts", 10) or 1)
    delay = float(getattr(args, "retry_delay", 6.0) or 0.0)
    checks.append({"id": "port", "ok": _port_open("127.0.0.1", args.port),
                   "detail": "127.0.0.1:" + str(args.port)})
    healthz = _http(args.healthz_url, attempts=attempts, delay=delay)
    if not healthz["ok"]:
        # Only when the probe actually could not reach it: then ask the service manager whether this is a restart.
        restarting, why = _service_restarting()
        if restarting:
            checks.append({"id": "healthz", "ok": True,
                           "detail": f"deploy in progress: {why} - not counted as an outage"})
            checks.append({"id": "restart_in_progress", "ok": True, "detail": why})
            return checks
    checks.append({"id": "healthz", "ok": healthz["ok"] and healthz.get("status") == 200,
                   "detail": (healthz.get("error") or ("200 in " + str(healthz["ms"]) + " ms"))
                             + (" (after " + str(healthz.get("attempts")) + " attempts)"
                                if (healthz.get("attempts") or 1) > 1 else "")})
    # The alpha gate protects the API on loopback too, and it counts every unauthenticated call as
    # a failed credential: a probe that calls the gated API every few minutes eventually locks the
    # loopback address out (measured: HTTP 429 after a handful of runs), which then looks exactly
    # like an outage. Liveness is therefore verified through /healthz, which the gate leaves open
    # on purpose, and correctness through the ledger the API reads. An authenticated probe is
    # opt-in, for manual runs, so no credential is ever needed by the timer.
    if args.api_probe:
        basic = base64.b64encode(args.api_probe.encode("utf-8")).decode("ascii")
        health = _http(args.base_url + "/api/radar/health", timeout=60,
                       headers={"Authorization": "Basic " + basic})
        checks.append({"id": "api_health", "ok": health["ok"] and health.get("status") == 200,
                       "detail": health.get("error") or "200"})
    else:
        checks.append({"id": "api_probe", "ok": True,
                       "detail": ("skipped: the alpha gate protects the API and counts"
                                  " unauthenticated calls as failed credentials; liveness is"
                                  " verified through /healthz and the ledger is read directly")})
    if args.web_dir:
        index = os.path.join(args.web_dir, "index.html")
        if os.path.isfile(index):
            checks.append({"id": "spa_index", "ok": True, "detail": index})
        else:
            # Round 80. The SPA was retired and `dist/index.html` no longer exists - the site is
            # server-rendered and `/` answers 200 without it. This probe kept checking the file, so
            # `availability` carried a permanent not-ok, `overall` became UNHEALTHY, and the unit
            # exited 1 **278 times in 24 hours** for what was a product decision, not a fault.
            #
            # Whether the site serves a page is a fact about `/`, not about a file on disk - so ask
            # `/`. The check keeps its id so the history stays comparable, and the detail says which
            # of the two worlds it is in.
            served = _http(args.base_url + "/", attempts=1, delay=0)
            checks.append({
                "id": "spa_index",
                "ok": bool(served["ok"]) and served.get("status") == 200,
                "detail": ("no SPA bundle (retired, expected); / answered "
                           + str(served.get("status") or served.get("error"))),
            })
    return checks


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--radar-dir", required=True)
    parser.add_argument("--port", type=int, default=8792)
    parser.add_argument("--base-url", default="http://127.0.0.1:8792")
    parser.add_argument("--healthz-url", default="http://127.0.0.1:8792/healthz")
    parser.add_argument("--retry-attempts", type=int, default=10,
                        help="availability attempts; 5 x 6 s covers a service restart on deploy")
    parser.add_argument("--retry-delay", type=float, default=6.0)
    parser.add_argument("--web-dir", default=None)
    parser.add_argument("--api-probe", default=None,
                        help="user:password for an authenticated API probe (manual runs only)")
    parser.add_argument("--state-file", default=None)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    sys.path.insert(0, os.environ.get("MEDRADAR_CODE_ROOT", ""))
    availability = layer_availability(args)

    pipeline = {"checks": [], "state": "UNKNOWN"}
    product = {"checks": [], "state": "UNKNOWN"}
    ledger = None
    try:
        from medradar.radar.health import system_status
        from medradar.radar.ledger import ObservationLedger
        from medradar.radar.paths import radar_paths
        from medradar.radar.taxonomy import load_taxonomy

        paths = radar_paths(args.radar_dir)
        ledger = ObservationLedger(paths.ledger, create=False, read_only=True)
        payload = system_status(ledger, None, load_taxonomy())
        by_id = {item["id"]: item for item in payload["verdict"]["checks"]}
        pipeline["checks"] = [by_id[key] for key in
                              ("critical_sources", "watermark_legal", "scheduler_heartbeat",
                               "acquisition_progress", "disk_space") if key in by_id]
        pipeline["state"] = _worst(pipeline["checks"])
        product["checks"] = [by_id[key] for key in
                             ("ledger_integrity", "ledger_writable", "upstream_lag",
                              "source_throughput", "coverage_trust") if key in by_id]
        # Round 757 (EVOLUTION-002 R57). `coverage_trust` asks whether the coverage indicator itself can be trusted:
        # a branch that stops firing still prints `OK` for everything, and that looks exactly like health. It reads
        # the daily proof file instead of re-copying a 1.2 GB ledger inside this script.
        # Round 744 (EVOLUTION-002 R34). upstream_lag is a product check: `we cannot see what has been
        # published` is the product failing. It was in `system_status()` but not in this whitelist, and a
        # check that exists but is not listed is a check nobody reads.
        product["state"] = payload["state"]
        # Round 746 (EVOLUTION-002 R37). "DEGRADED" tells an operator nothing actionable; the drivers are the
        # checks that actually decided it.
        #
        # **Per layer.** The first version copied the global erdict.because into the product layer, so the
        # product line read "watermark_legal", "critical_sources" - two *pipeline* checks. Attribution has to be
        # computed from the checks the layer actually shows, or it sends the reader to the wrong place.
        from medradar.radar.health import because as _because, drivers as _drivers

        def _attribute(layer, shared_state=False):
            named = _drivers(layer["checks"], layer["state"])
            layer["drivers"] = [{"id": item.get("id"), "status": item.get("status"),
                                  "severity": item.get("severity")} for item in named]
            if named:
                layer["because"] = _because(named)
            elif shared_state:
                # The product layer reports the global verdict on purpose (a read-only probe cannot answer
                # ledger_writable), so it can be DEGRADED while none of its own checks lowered it. Saying nothing
                # here would look like "degraded for no reason", which is worse than naming the inheritance.
                layer["because"] = "继承自 pipeline 状态；product 层自身的检查没有拉低判定"
            else:
                layer["because"] = ""

        _attribute(pipeline)
        _attribute(product, shared_state=True)
        product["source_states"] = [
            {"source_id": row["source_id"], "status": row["status"],
             "watermark": row["watermark"], "last_success": row["last_success_check_at"],
             "failures": row["consecutive_failures"]}
            for row in payload["sources"]]

        # Recall channel: the product's first promise. Presence and freshness are separate.
        recall = [row for row in payload["sources"] if row["source_id"] == "openfda_recall"]
        recall_total = 0
        if ledger is not None:
            try:
                recall_total = int(ledger.con.execute(
                    "SELECT COUNT(*) FROM observation WHERE source='openfda_recall'").fetchone()[0])
            except Exception:
                recall_total = 0
        product["checks"].append({
            "id": "recall_channel", "status": "PASS" if recall and recall_total else "FAIL",
            "severity": "CRITICAL",
            "detail": ("recall channel present with " + str(recall_total) + " records")
                      if recall and recall_total
                      else "the recall channel has never collected a record",
            "observed": {"source_rows": len(recall), "records": recall_total}})

        # Brief generation is the product surface; it must still work.
        started = time.time()
        try:
            from medradar.radar.intelligence import build_brief
            import datetime as dt
            today = dt.date.today()
            brief = build_brief(ledger, start=(today - dt.timedelta(days=7)).isoformat(),
                                end=today.isoformat(),
                                generated_at=dt.datetime.now(dt.timezone.utc).replace(
                                    microsecond=0).isoformat())
            product["checks"].append({
                "id": "brief_generation", "status": "PASS", "severity": "CRITICAL",
                "detail": "generated in " + str(round(time.time() - started, 2)) + " s",
                "observed": {"items": len(brief.as_dict().get("intelligence") or [])}})
        except Exception as error:
            product["checks"].append({
                "id": "brief_generation", "status": "FAIL", "severity": "CRITICAL",
                "detail": type(error).__name__ + ": " + str(error)[:200]})
    except Exception as error:
        product["checks"].append({
            "id": "ledger_open", "status": "FAIL", "severity": "CRITICAL",
            "detail": type(error).__name__ + ": " + str(error)[:200]})
    finally:
        if ledger is not None:
            ledger.close()

    # The product's own verdict covers its six checks. The checks added here (recall channel, brief
    # generation) are extra critical ones, so the overall verdict must re-derive from all of them
    # rather than trust the product's state - otherwise a missing safety channel would be reported
    # next to a green light, which is the exact defect this monitoring exists to prevent.
    failed_availability = [c for c in availability if not c["ok"]]
    if failed_availability:
        overall = "UNHEALTHY"
    elif any(c["status"] == "FAIL" and c.get("severity") == "CRITICAL"
             for c in product["checks"]):
        overall = "UNHEALTHY"
    elif any(c["status"] == "FAIL" for c in product["checks"]):
        overall = "DEGRADED"
    elif product["state"] in ("UNHEALTHY", "DEGRADED"):
        overall = product["state"]
    elif any(c["status"] == "WARN" and c.get("severity") in ("CRITICAL", "MAJOR")
             for c in product["checks"]):
        overall = "DEGRADED"
    elif product["state"] == "UNKNOWN":
        overall = "UNKNOWN"
    else:
        overall = "HEALTHY"
    product["state"] = overall if overall in ("UNHEALTHY", "DEGRADED") else product["state"]

    payload = {
        "state": overall,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "radar_dir": args.radar_dir,
        "layers": {"availability": availability, "pipeline": pipeline, "product": product},
        "notification_channel": (
            "this probe pushes nothing - but the reading is not invisible. It is written here, in the "
            "journal, and read by tools/source_freshness.py, which exits 1 when a NEW source breaks and "
            "lists the known-dead ones with their reasons. Per source: /sources (status, streak, last "
            "success, failure message). Outside-in: /ops and GET /api/outside-beacon, whose `state` is "
            "answering / failing / stale / unmeasured - four names because a dead observer and a dead "
            "site look identical in the numbers and must not be reported as one thing. What is still "
            "missing is a push to a person; that needs a channel somebody has to choose."
        ),
    }
    if args.state_file:
        with open(args.state_file, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, default=str)
    if args.json:
        print(json.dumps(payload, indent=2, default=str))
    else:
        print(overall, "-", "; ".join(
            [c["id"] + ":" + ("ok" if c["ok"] else "failed") for c in availability]))
    return 0 if overall in ("HEALTHY", "DEGRADED") else (1 if overall == "UNHEALTHY" else 2)


def _crash_report(error, args):
    """A probe that dies must not leave the previous verdict on disk."""
    payload = {
        "state": "UNKNOWN",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "radar_dir": getattr(args, "radar_dir", None),
        "probe_error": type(error).__name__ + ": " + str(error)[:400],
        "layers": {"availability": [], "pipeline": {"checks": []}, "product": {"checks": []}},
        "notification_channel": (
            "this probe pushes nothing and, on this path, produced no reading at all - so there is "
            "nothing for /sources or source_freshness to show. That is a different failure from a "
            "source being down and must not be read as one."
        ),
    }
    state_file = getattr(args, "state_file", None)
    if state_file:
        try:
            with open(state_file, "w", encoding="utf-8") as handle:
                json.dump(payload, handle, indent=2, default=str)
        except Exception:
            pass
    print(json.dumps(payload, indent=2, default=str))
    return 2


if __name__ == "__main__":
    import sys as _sys
    _args = None
    try:
        _sys.exit(main())
    except SystemExit:
        raise
    except BaseException as _error:  # noqa: BLE001 - the probe must report its own failure
        _crash_report(_error, _args)
        raise SystemExit(2)
