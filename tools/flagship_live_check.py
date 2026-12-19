#!/usr/bin/env python3
"""Read-only production integration check for FLAGSHIP-002 unified evidence APIs and pages."""
from __future__ import annotations

import argparse
import json
import re
import ssl
import subprocess
import time
import urllib.request
from typing import Any

REQUIRED_MAUDE = {21, 862, 5665, 28}
_TIMING: dict[str, Any] = {}
REQUIRED_SLUGS = {
    "FARAWAVE-01", "02-MICRA-AV2", "03-TRICLIP-G4", "04-EVOQUE", "05-VOLUSON-SIGNATURE-20",
    "06-INTELLIVUE-MX850", "07-EVITA-V800", "08-HUGO-RAS", "09-HARMONIC-1100", "10-MASIMO-ROOT",
}


def _get_once(base: str, path: str, timeout: float = 25.0) -> tuple[int, bytes, dict[str, str]]:
    url = base.rstrip("/") + path
    # curl first: some production edges close Python urllib connections; fall back to urllib when curl is unavailable.
    try:
        cp = subprocess.run(["curl", "-sS", "--max-time", str(int(timeout)), "-w", chr(10) + "__HTTP__%{http_code}", url],
                            capture_output=True, timeout=timeout + 5)
        raw = cp.stdout or b""
        marker = b"__HTTP__"
        if marker in raw:
            body, _, code = raw.rpartition(marker)
            body = body[:-1] if body.endswith(b"\n") else body
            try: return int(code.strip()), body, {}
            except ValueError: pass
        if cp.stderr:
            return 0, cp.stderr, {}
    except Exception:  # noqa: BLE001 - fall back to urllib
        pass
    req = urllib.request.Request(url, headers={"User-Agent": "medradar-flagship-live-check/1"})
    try:
        ctx = ssl._create_unverified_context()
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
            return int(r.status), r.read(), dict(r.headers)
    except Exception as exc:  # noqa: BLE001
        return 0, str(exc).encode("utf-8", "replace"), {}


def _get(base: str, path: str, timeout: float = 25.0) -> tuple[int, bytes, dict[str, str]]:
    """GET with bounded retries for cold-start 502/503/504 and connection failures."""
    _t0 = time.perf_counter()
    last: tuple[int, bytes, dict[str, str]] = (0, b"", {})
    attempts = 0
    for attempt in range(3):
        attempts = attempt + 1
        last = _get_once(base, path, timeout)
        if last[0] not in (0, 502, 503, 504):
            _TIMING["last_request_ms"] = round((time.perf_counter() - _t0) * 1000, 2)
            _TIMING["last_attempts"] = attempts
            return last
        if attempt < 2:
            time.sleep(1.2)
    _TIMING["last_request_ms"] = round((time.perf_counter() - _t0) * 1000, 2)
    _TIMING["last_attempts"] = attempts
    return last


def _etag_probe(base: str) -> tuple[bool, str]:
    url = base.rstrip("/") + "/api/radar/flagship?query=00191506043148"
    try:
        cp = subprocess.run(["curl", "-sS", "--max-time", "20", "-D", "-", "-o", "/dev/null", "-w", chr(10) + "__HTTP__%{http_code}", url],
                            capture_output=True, timeout=25)
        text = (cp.stdout or b"").decode("utf-8", "replace")
        m = re.search(r"(?im)^etag:\s*(.+)\s*$", text)
        cc = re.search(r"(?im)^cache-control:\s*(.+)\s*$", text)
        code_m = re.search(r"__HTTP__(\d+)", text)
        if not m or not code_m: return False, "no ETag header (pending deployment of #1508)"
        etag = m.group(1).strip(); code = int(code_m.group(1))
        cp2 = subprocess.run(["curl", "-sS", "--max-time", "20", "-o", "/dev/null", "-w", "%{http_code}", "-H", "If-None-Match: " + etag, url],
                             capture_output=True, timeout=25)
        code2 = int((cp2.stdout or b"0").decode("utf-8", "replace").strip() or 0)
        cache = (cc.group(1).strip() if cc else "")
        return (code == 200 and code2 == 304 and "public" in cache.lower(), f"get={code} etag={etag} conditional={code2} cache_control={cache}")
    except Exception as exc:  # noqa: BLE001
        return False, f"etag probe error: {exc}"


def run_check(base: str = "https://medradar.icu") -> dict[str, Any]:
    started = time.perf_counter()
    checks: list[dict[str, Any]] = []

    def add(name: str, ok: bool, detail: str = "") -> None:
        req_ms = _TIMING.get("last_request_ms")
        attempts = _TIMING.get("last_attempts")
        _TIMING["last_request_ms"] = None
        _TIMING["last_attempts"] = None
        checks.append({"name": name, "ok": bool(ok), "detail": detail, "request_ms": req_ms, "attempts": attempts})

    st, body, _ = _get(base, "/api/radar/flagship?query=00191506043148")
    fw: dict[str, Any] = {}
    try: fw = json.loads(body.decode("utf-8"))
    except Exception: pass
    c = fw.get("counts") or {}
    add("flagship_api_200", st == 200 and fw.get("status") == "resolved", f"http={st} status={fw.get('status')}")
    add("farawave_identity", fw.get("slug") == "FARAWAVE-01" and (fw.get("identity") or {}).get("ref") == "M004PF41M401" and (fw.get("identity") or {}).get("udi_di") == "00191506043148", str(fw.get("matched_by")))
    add("farawave_counts", c.get("specifications") == 15 and c.get("sources") == 29 and c.get("clinical_trials") == 2 and c.get("recalls") == 1, json.dumps({k: c.get(k) for k in ("specifications", "sources", "clinical_trials", "recalls")}))
    maude = {m.get("count") for m in ((fw.get("sections") or {}).get("maude") or []) if isinstance(m, dict)}
    add("maude_scopes_distinct", REQUIRED_MAUDE <= maude, str(sorted(x for x in maude if isinstance(x, int))))
    rp = (fw.get("sections") or {}).get("research_package") or {}
    add("research_package_merged", len(rp.get("fda_documents") or []) == 6 and len(rp.get("engineering_verification") or []) == 9 and len(rp.get("rd_questions") or []) == 4, f"docs={len(rp.get('fda_documents') or [])} bench={len(rp.get('engineering_verification') or [])} rq={len(rp.get('rd_questions') or [])}")
    add("media_index_present", ((fw.get("sections") or {}).get("media_index") or {}).get("asset_count") == 12, str(((fw.get("sections") or {}).get("media_index") or {}).get("asset_count")))
    dc = fw.get("data_conflicts") or []
    add("portfolio_conflict_recorded", any(x.get("topic") == "maude" for x in dc if isinstance(x, dict)), f"conflicts={len(dc)}")

    st, body, _ = _get(base, "/api/radar/flagship/audit")
    audit: dict[str, Any] = {}
    try: audit = json.loads(body.decode("utf-8"))
    except Exception: pass
    prods = audit.get("products") or []
    slugs = {p.get("slug") for p in prods if isinstance(p, dict)}
    add("audit_api_200", st == 200 and audit.get("count") == 10, f"http={st} count={audit.get('count')}")
    add("audit_ten_slugs", REQUIRED_SLUGS <= slugs, f"slugs={len(slugs)}")
    add("audit_all_research_packages", len(prods) == 10 and all(p.get("has_research_package") and p.get("has_media_index") for p in prods if isinstance(p, dict)), f"packages={sum(1 for p in prods if p.get('has_research_package'))}/{len(prods)}")
    add("audit_all_identity_resolved", len(prods) == 10 and all(p.get("identity_resolved") for p in prods if isinstance(p, dict)), "")
    links_ok = all((p.get("api") or {}).get("resolve", "").startswith("/api/radar/flagship?query=") and (p.get("api") or {}).get("detail", "").startswith("/api/radar/device?query=") for p in prods if isinstance(p, dict))
    add("audit_api_links_canonical", len(prods) == 10 and links_ok, "api links -> /api/radar/* (no 404 product API paths)")
    meta_ok = all(isinstance(p.get("portfolio_index"), dict) and bool(p["portfolio_index"].get("priority_tier")) and isinstance(p["portfolio_index"].get("publication_exists_zh"), bool) and isinstance(p.get("official_images"), dict) and bool(p["official_images"].get("status")) for p in prods if isinstance(p, dict))
    add("audit_portfolio_images_metadata", len(prods) == 10 and meta_ok, "portfolio tier + official image status present for 10/10")

    st, body, _ = _get(base, "/api/radar/flagship/products")
    try: prod = json.loads(body.decode("utf-8"))
    except Exception: prod = {}
    add("products_api_200", st == 200 and prod.get("count") == 10, f"http={st} count={prod.get('count')}")

    st, body, _ = _get(base, "/api/radar/device?query=00191506043148")
    try: dev = json.loads(body.decode("utf-8"))
    except Exception: dev = {}
    add("radar_device_api_has_flagship", st == 200 and (dev.get("flagship") or {}).get("status") == "resolved", f"http={st}")

    st, body, _ = _get(base, "/device?query=P230030")
    text = body.decode("utf-8", "replace")
    add("device_page_p230030_flagship_block", st == 200 and "FLAGSHIP 深度研究证据" in text and "P230030" in text, f"http={st} bytes={len(body)}")

    st, body, _ = _get(base, "/flagship")
    add("flagship_index_200", st == 200 and b"\xe6\x97\x97\xe8\x88\xb0\xe6\x8a\x80\xe6\x9c\xaf\xe6\xa1\xa3\xe6\xa1\x88" in body, f"http={st} bytes={len(body)}")

    _etag_ok, _etag_detail = _etag_probe(base)
    add("flagship_api_etag_304", _etag_ok, _etag_detail)

    st, body, _ = _get(base, "/flagship/farawave-31mm")
    text = body.decode("utf-8", "replace")
    add("farawave_page_200_content", st == 200 and "M004PF41M401" in text and "Z-2278-2025" in text, f"http={st} bytes={len(body)}")

    st, body, _ = _get(base, "/api/flagship/resolve?query=00191506043148")
    top_level_ok = st == 200 and b"resolved" in body
    info = {"top_level_api_route_ok": top_level_ok, "top_level_http": st,
            "note": "Production reverse proxy may route /api/* to the legacy workbench; canonical deployed endpoints are /api/radar/flagship* and /api/radar/device."}
    failed = [x for x in checks if not x["ok"]]
    return {"schema": "medradar.flagship.live-check.v1", "base": base, "checked_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "elapsed_ms": round((time.perf_counter() - started) * 1000, 2), "passed": len(checks) - len(failed), "total": len(checks),
            "slowest_requests": sorted([{"name": c["name"], "request_ms": c.get("request_ms")} for c in checks if c.get("request_ms")], key=lambda x: -x["request_ms"])[:5],
            "ok": not failed, "failed": [x["name"] for x in failed], "checks": checks, "routing_info": info}


def main() -> int:
    ap = argparse.ArgumentParser(description="Read-only FLAGSHIP-002 production integration check.")
    ap.add_argument("--base", default="https://medradar.icu")
    ap.add_argument("--json-out", default=None)
    args = ap.parse_args()
    report = run_check(args.base)
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.json_out:
        from pathlib import Path
        Path(args.json_out).write_text(text + chr(10), encoding="utf-8")
    print(text)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
