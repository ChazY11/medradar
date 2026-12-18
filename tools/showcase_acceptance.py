#!/usr/bin/env python3
"""SHOWCASE-001 public production acceptance probe. Read-only, sequential, low-risk."""
from __future__ import annotations

import argparse
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

DEFAULT_BASE = "https://medradar.icu"
ROUTES = ["/", "/daily", "/intel", "/library", "/research", "/device", "/compare",
          "/map", "/areas", "/paper", "/lineage", "/trials", "/sources",
          "/directory", "/discover?q=%E7%BE%8E%E6%95%A6%E5%8A%9B%20%E5%90%BB%E5%90%88%E5%99%A8", "/code?code=GAG", "/radar"]
QUERIES = ["美敦力", "美敦力 吻合器", "强生 超声刀", "Medtronic", "GE HealthCare",
           "Philips", "Mindray", "Voluson", "K213799", "P200029"]
BAD_MARKERS = ("502 Bad Gateway", "504 Gateway", "Internal Server Error",
               "Traceback (most recent call last)", "Application error")
UA = "MedRadar-Showcase-Acceptance/1.0 (read-only low-rate probe)"
_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def fetch(url: str, timeout: float) -> dict:
    started = time.monotonic()
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "identity"})
    try:
        with _OPENER.open(req, timeout=timeout) as resp:
            raw = resp.read()
            return {"status": resp.status, "ms": round((time.monotonic() - started) * 1000),
                    "final_url": resp.geturl(), "bytes": len(raw),
                    "content_type": resp.headers.get("Content-Type", ""),
                    "body": raw.decode("utf-8", "replace")}
    except urllib.error.HTTPError as error:
        raw = error.read() if hasattr(error, "read") else b""
        return {"status": error.code, "ms": round((time.monotonic() - started) * 1000),
                "final_url": error.geturl() if hasattr(error, "geturl") else url,
                "bytes": len(raw), "content_type": error.headers.get("Content-Type", "") if error.headers else "",
                "body": raw.decode("utf-8", "replace")}
    except Exception as error:  # noqa: BLE001 - record the failure, never hide it
        return {"status": 0, "ms": round((time.monotonic() - started) * 1000), "final_url": url,
                "bytes": 0, "content_type": "", "body": "", "error": f"{type(error).__name__}: {error}"}


def title_of(body: str) -> str:
    match = re.search(r"<title[^>]*>(.*?)</title>", body, re.I | re.S)
    return re.sub(r"\s+", " ", match.group(1)).strip() if match else ""


def page_ok(result: dict, *, min_bytes: int = 400) -> tuple[bool, list[str]]:
    problems = []
    if result.get("status") != 200:
        problems.append(f"status={result.get('status')}")
    if result.get("bytes", 0) < min_bytes:
        problems.append(f"bytes={result.get('bytes', 0)}")
    body = result.get("body", "")
    if not title_of(body):
        problems.append("missing_title")
    for marker in BAD_MARKERS:
        if marker.lower() in body.lower():
            problems.append(f"marker:{marker}")
    if result.get("error"):
        problems.append(result["error"])
    return (not problems), problems


def links(body: str) -> list[str]:
    return [m.group(1) for m in re.finditer(r'<a[^>]+href=["\']([^"\']+)["\']', body, re.I)]


def assets(body: str, kind: str) -> list[str]:
    if kind == "img":
        return [m.group(1) for m in re.finditer(r'<img[^>]+src=["\']([^"\']+)["\']', body, re.I)]
    if kind == "script":
        return [m.group(1) for m in re.finditer(r'<script[^>]+src=["\']([^"\']+)["\']', body, re.I)]
    return []


def absolute(base: str, href: str) -> str:
    return urllib.parse.urljoin(base.rstrip("/") + "/", href)


def run(base: str, timeout: float) -> dict:
    base = base.rstrip("/")
    report = {"base": base, "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
              "routes": [], "queries": [], "details": [], "assets": [], "source_links": [], "summary": {}}
    home = None
    for path in ROUTES:
        result = fetch(base + path, timeout)
        ok, problems = page_ok(result)
        record = {"path": path, "status": result.get("status"), "ms": result.get("ms"),
                  "bytes": result.get("bytes"), "title": title_of(result.get("body", "")),
                  "final_url": result.get("final_url"), "ok": ok, "problems": problems,
                  "slow": (result.get("ms") or 0) > 2000}
        report["routes"].append(record)
        if path == "/":
            home = result
    for query in QUERIES:
        path = "/search?q=" + urllib.parse.quote(query)
        result = fetch(base + path, timeout)
        ok, problems = page_ok(result, min_bytes=800)
        final = result.get("final_url", "")
        body = result.get("body", "")
        report["queries"].append({"query": query, "path": path, "status": result.get("status"),
                                  "ms": result.get("ms"), "bytes": result.get("bytes"),
                                  "title": title_of(body), "final_url": final,
                                  "ok": ok, "problems": problems,
                                  "slow": (result.get("ms") or 0) > 5000,
                                  "category_retained": (query.split()[-1] in final or query.split()[-1] in body) if " " in query else None})
    for path in ["/device?query=K213799", "/device?query=P200029", "/library/A01"]:
        result = fetch(base + path, timeout)
        ok, problems = page_ok(result, min_bytes=600)
        body = result.get("body", "")
        hrefs = links(body)
        pdfs = [absolute(base, h) for h in hrefs if ".pdf" in h.lower()][:2]
        report["details"].append({"path": path, "status": result.get("status"), "ms": result.get("ms"),
                                  "bytes": result.get("bytes"), "title": title_of(body),
                                  "ok": ok, "problems": problems, "pdf_links": pdfs})
    if home:
        body = home.get("body", "")
        candidates = assets(body, "img") + assets(body, "script")
        for href in candidates[:3]:
            url = absolute(base, href)
            result = fetch(url, timeout)
            report["assets"].append({"url": url, "kind": "image" if href in assets(body, "img") else "script",
                                     "status": result.get("status"), "ms": result.get("ms"),
                                     "bytes": result.get("bytes"), "content_type": result.get("content_type"),
                                     "ok": result.get("status") == 200 and (result.get("bytes") or 0) > 0})
    # internal library PDF/SVG assets (real data used by Research Center)
    for path in ["/library/assets/pdf/A01.pdf", "/library/assets/assets/A02_evidence.svg"]:
        result = fetch(base + path, timeout)
        report["assets"].append({"url": base + path, "kind": "pdf" if path.endswith(".pdf") else "svg",
                                 "status": result.get("status"), "ms": result.get("ms"),
                                 "bytes": result.get("bytes"), "content_type": result.get("content_type"),
                                 "ok": result.get("status") == 200 and (result.get("bytes") or 0) > 100})
    # first external source link on daily (must be a real citation, not fabricated)
    daily = fetch(base + "/daily", timeout)
    for href in links(daily.get("body", "")):
        if href.startswith("http") and "medradar.icu" not in href:
            url = href
            result = fetch(url, timeout)
            report["source_links"].append({"url": url, "status": result.get("status"), "ms": result.get("ms"),
                                           "bytes": result.get("bytes"), "error": result.get("error"),
                                           "ok": result.get("status") == 200})
            break
    # summary
    def count(items):
        return {"total": len(items), "ok": sum(1 for x in items if x.get("ok")),
                "slow": sum(1 for x in items if x.get("slow"))}
    report["summary"] = {"routes": count(report["routes"]), "queries": count(report["queries"]),
                         "details": count(report["details"]), "assets": count(report["assets"]),
                         "source_links": count(report["source_links"])}
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default=DEFAULT_BASE)
    parser.add_argument("--timeout", type=float, default=25.0)
    parser.add_argument("--out", default="")
    args = parser.parse_args()
    report = run(args.base, args.timeout)
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0 if all(report["summary"][k]["ok"] == report["summary"][k]["total"]
                    for k in ("routes", "queries", "details", "assets")) else 1


if __name__ == "__main__":
    raise SystemExit(main())
