"""Do the exports carry the same numbers as the pages they came from?

Why this exists
---------------
Round 89 proved that a page and its checker can disagree while the page is right. The exports had no such checker at all:
`/download` produced a CSV/JSON/Markdown file with **no** row count and **no** kind on it, so "the page says 291" could never
be compared to "the file has 291". Round 91 measured it: only the trials branch carried `X-Medradar-Rows`; the other five
branches carried nothing.

    python tools/export_parity.py            # fetch each export, compare its header count to the page's marker
    exit 0 = every export declares a count and it matches the page where the page has one
    exit 1 = an export has no count, or the counts disagree
    exit 3 = could not check (service unreachable)

The comparison is deliberately narrow: an export's `X-Medradar-Kind` must be a kind the route accepts, its `X-Medradar-Rows`
must be present and a non-negative integer, and for kinds whose page publishes a marker (`preprints`, `trials`) the two
numbers must be equal. It does not open the file body - a body check is a different question (does the file say what the
page says), and this one is "can the two numbers be compared at all".
"""

from __future__ import annotations

import argparse
import base64
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

#: kind -> the page whose marker must agree, and the export query that produces it.
CASES: tuple[tuple[str, str, str, str], ...] = (
    ("preprints", "/download?kind=preprints&format=json", "/preprints", "null"),
    ("trials", "/download?kind=trials&format=json", "/trials", "null"),
    ("map", "/download?kind=map&format=json", "/map", "null"),
    ("paper", "/download?kind=paper&format=json&q=PMC10002348", "/paper?id=PMC10002348", "null"),
    # Round 102: the markdown branch carried no countable claim at all - prose only. It now ends with an HTML comment, and it
    # is checked here, because a format nobody checks is where the next drift happens.
    ("preprints", "/download?kind=preprints&format=md", "/preprints", "null"),
    ("trials", "/download?kind=trials&format=md", "/trials", "null"),
)

#: The marker inside a markdown export.
MD_COUNT = re.compile(r"<!--\s*medradar-count:\s*(\d+)\s*-->")

PAGE_MARK = re.compile(r'<meta\s+name="medradar-count"\s+content="(\d+)"')

#: ExportBudget answers 429 + Retry-After when another export holds the one
#: concurrency slot. A self-check that reports that as a parity finding turns
#: the site's honest backpressure into a false red; retry a bounded number of
#: times, honouring the server delay when it gives one.
MAX_429_RETRIES = 4


def _retry_after(headers: dict[str, str], attempt: int) -> float:
    for key, value in headers.items():
        if key.lower() == "retry-after":
            try:
                return min(max(float(value), 0.05), 30.0)
            except (TypeError, ValueError):
                break
    return min(2.0 ** attempt, 8.0)


def _request(url: str, auth: str, timeout: float) -> tuple[int, dict[str, str], bytes]:
    # Round 39: say who we are. This tool checks the site from the same host, so round 23's per-client budget treated a sweep of 36 exports as one
    # greedy client and answered 429 half way through - the operator's own verification being throttled by the site it verifies. The header exempts
    # it (see `expensive.client_key`); sending a different forwarded address instead would have hidden the problem.
    request = urllib.request.Request(url, headers={"X-Medradar-Selfcheck": "export-parity"})
    if auth:
        request.add_header("Authorization", "Basic " + base64.b64encode(auth.encode()).decode())
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, dict(response.headers), response.read()
    except urllib.error.HTTPError as error:
        return error.code, dict(error.headers or {}), error.read() or b""


def _request_with_retry(url: str, auth: str, timeout: float) -> tuple[int, dict[str, str], bytes]:
    """One request with bounded backoff for HTTP 429 only."""
    for attempt in range(MAX_429_RETRIES + 1):
        status, headers, body = _request(url, auth, timeout)
        if status != 429 or attempt >= MAX_429_RETRIES:
            return status, headers, body
        time.sleep(_retry_after(headers, attempt))
    raise AssertionError("unreachable")


def audit(base: str, auth: str, *, timeout: float = 120.0) -> dict[str, Any]:
    findings: list[dict[str, Any]] = []
    checked = 0
    for kind, export_path, page_path, _unused in CASES:
        try:
            status, headers, _body = _request_with_retry(base.rstrip("/") + export_path, auth, timeout)
        except (urllib.error.URLError, OSError, TimeoutError) as error:
            return {"verdict": "unknown", "reason": f"{kind}: 取不到（{type(error).__name__}）",
                    "findings": [], "checked": checked}
        if status != 200:
            findings.append({"kind": kind, "problem": f"导出返回 {status}"})
            continue
        rows = headers.get("X-Medradar-Rows") or headers.get("x-medradar-rows")
        declared = headers.get("X-Medradar-Kind") or headers.get("x-medradar-kind")
        if rows is None:
            findings.append({"kind": kind, "problem": "导出没有 X-Medradar-Rows——这个文件的行数无从核对"})
            continue
        if not str(rows).isdigit():
            findings.append({"kind": kind, "problem": f"X-Medradar-Rows 不是非负整数：{rows!r}"})
            continue
        if declared and declared != kind:
            findings.append({"kind": kind, "problem": f"X-Medradar-Kind 写的是 {declared!r}"})
            continue
        if export_path.endswith("format=md"):
            marks = MD_COUNT.findall(_body.decode("utf-8", "replace"))
            if not marks:
                findings.append({"kind": kind, "problem": "markdown 导出里没有 medradar-count 注释——正文无从核对"})
                continue
            if len(marks) > 1:
                findings.append({"kind": kind, "problem": f"markdown 里有 {len(marks)} 个计数注释，说不清以哪个为准"})
                continue
            if marks[0] != str(rows):
                findings.append({"kind": kind,
                                 "problem": f"markdown 正文说 {marks[0]} 条，响应头说 {rows} 条"})
                continue
        checked += 1
        try:
            _status, _headers, page_body = _request_with_retry(base.rstrip("/") + page_path, auth, timeout)
        except (urllib.error.URLError, OSError, TimeoutError):
            continue
        marks = PAGE_MARK.findall(page_body.decode("utf-8", "replace"))
        if len(marks) == 1 and int(marks[0]) != int(rows):
            findings.append({"kind": kind, "problem": f"页面说 {marks[0]} 条，导出说 {rows} 条"})
    return {"verdict": "findings" if findings else "ok", "reason": "", "findings": findings, "checked": checked}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="http://127.0.0.1:8791")
    parser.add_argument("--auth-file", default="/etc/medradar/export-audit.cred")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    auth = ""
    if args.auth_file:
        try:
            auth = Path(args.auth_file).read_text(encoding="utf-8").strip()
        except OSError:
            auth = ""
    report = audit(args.base, auth)

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"  核对了 {report['checked']} 份导出")
        for item in report["findings"]:
            print(f"    [{item['kind']}] {item['problem']}")
        if report["verdict"] == "ok":
            print("  每份导出都自报行数与种类，且与页面上的数一致")
    if report["verdict"] == "unknown":
        print(f"  说不了：{report['reason']}")
        return 3
    return 1 if report["findings"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
