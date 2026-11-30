#!/usr/bin/env python3
"""Which patent sources can this host actually reach, and what does each one need?

Measured 2026-11-30 while trying to grow the patent line past 394 patents: `patents.google.com` answers **503 with
Google's "Sorry" page** (it blocks this datacentre), `ops.epo.org` answers 403 Fair Use without a key, the PatentsView
API redirects to its website (the API has required a key since 2025), and PATENTSCOPE returns its search form rather
than results because the query is a JSF POST. So the line is stuck at whatever one batch produced, and that is a
source problem, not a capacity problem.

    python3 tools/patent_sources.py                 # probe every candidate, print verdicts
    python3 tools/patent_sources.py --json
    python3 tools/patent_sources.py --only patentsview

Each verdict is one of `ok`, `needs-key`, `blocked`, `no-results`, `unreachable`. The difference matters: `needs-key`
is an operator action with a known fix, `blocked` is a source deciding it does not serve this host, and `no-results`
is a URL shape that does not carry the query - three different answers that would otherwise all look like "failed".
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from typing import Any

USER_AGENT = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
              "Chrome/131.0.0.0 Safari/537.36")

#: (key, label, url, what a healthy answer looks like, what it needs)
CANDIDATES: tuple[tuple[str, str, str, str, str], ...] = (
    ("google", "Google Patents (xhr/query)", "https://patents.google.com/xhr/query?url=assignee%3Dmedtronic",
     "JSON with results.total_num_results", "nothing"),
    # Measured 2026-11-30: this hostname is NXDOMAIN from the resolver, from 1.1.1.1, from 8.8.8.8 and over DoH. So a
    # key would not have helped - the name does not resolve from here at all, which is a different problem from "no key".
    ("patentsview", "PatentsView (USPTO, search. host)",
     "https://search.patentsview.org/api/v1/patent/?q=%7B%22assignees.assignee_organization%22:%22Medtronic%22%7D",
     "JSON with patents[]", "an API key **and** a host that resolves"),
    ("patentsview-legacy", "PatentsView legacy api.patentsview.org",
     "https://api.patentsview.org/patents/query?q=%7B%22assignee_organization%22:%22Medtronic%22%7D&f=%5B%22patent_number%22%5D",
     "JSON with patents[]", "nothing (retired 2025)"),
    ("epo", "EPO OPS", "https://ops.epo.org/3.2/rest-services/published-data/search?q=pa%3Dmedtronic",
     "XML with ops:search-result", "an OAuth key"),
    ("patentscope", "WIPO PATENTSCOPE",
     "https://patentscope.wipo.int/search/en/result.jsf?query=PA:(medtronic)",
     "HTML listing patent numbers", "nothing (but a JSF POST form)"),
    ("espacenet", "Espacenet", "https://worldwide.espacenet.com/searchResults?query=pa%3Dmedtronic",
     "HTML listing results", "a session"),
    ("lens", "Lens.org", "https://www.lens.org/lens/api/search/patent", "JSON", "an API token"),
    # NODATA (no A record) rather than NXDOMAIN: the name exists, no address is published here.
    ("uspto-bulk", "USPTO bulkdata", "https://bulkdata.uspto.gov/", "HTML directory",
     "an A record **and** multi-GB files"),
)


def probe(url: str, *, timeout: float = 25.0) -> dict[str, Any]:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT,
                                                   "Accept": "application/json, text/html;q=0.9"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read(200_000)
            return {"status": response.status, "bytes": len(body),
                    "text": body[:4000].decode("utf-8", "replace")}
    except urllib.error.HTTPError as error:
        try:
            body = error.read(4000)
        except Exception:  # noqa: BLE001 - the status is enough
            body = b""
        return {"status": error.code, "bytes": len(body), "text": body.decode("utf-8", "replace")}
    except Exception as error:  # noqa: BLE001 - a probe records, it does not raise
        return {"status": 0, "bytes": 0, "text": "", "error": f"{type(error).__name__}: {error}"}


def verdict(key: str, result: dict[str, Any]) -> tuple[str, str]:
    """(verdict, reason) from one probe result. Never returns `ok` for a 200 that carries no data."""
    status = int(result.get("status") or 0)
    text = str(result.get("text") or "")
    lowered = text.lower()
    if status == 0:
        error = str(result.get("error") or "")
        # A name that does not resolve is its own verdict: no key or proxy fixes it, and calling it "unreachable" next
        # to a 403 hides the difference between "buy a key" and "this name does not exist here".
        if "Name or service not known" in error or "getaddrinfo" in error:
            return "no-dns", "域名在本机解析不了（NXDOMAIN 或 NODATA）"
        return "unreachable", error[:110]
    if status in (401, 402, 403) or "fair use" in lowered or "x-api-key" in lowered:
        return "needs-key", f"HTTP {status}"
    if status == 503 or "sorry" in lowered[:400] or "unusual traffic" in lowered:
        return "blocked", f"HTTP {status} - 源拒绝这台主机"
    if status >= 400:
        return "unreachable", f"HTTP {status}"
    # A 200 is only `ok` when the body actually holds records.
    markers = {"google": "total_num_results", "patentsview": '"patents"', "patentsview-legacy": '"patents"',
               "epo": "search-result", "patentscope": "resultList", "espacenet": "resultList",
               "lens": '"data"', "uspto-bulk": "bulkdata"}
    marker = markers.get(key, "")
    if marker and marker.lower() not in lowered:
        return "no-results", "HTTP 200 但没有记录（可能是表单页或跳转页）"
    return "ok", "HTTP 200 且含记录标记"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--only", action="append", default=[], help="probe just these keys")
    args = parser.parse_args()

    rows = []
    for key, label, url, healthy, needs in CANDIDATES:
        if args.only and key not in args.only:
            continue
        state, reason = verdict(key, probe(url))
        rows.append({"key": key, "label": label, "url": url, "verdict": state,
                     "reason": reason, "needs": needs, "expects": healthy})

    if args.json:
        print(json.dumps({"sources": rows,
                          "usable": [r["key"] for r in rows if r["verdict"] == "ok"]}, ensure_ascii=False, indent=2))
        return 0 if any(r["verdict"] == "ok" for r in rows) else 1

    print(f"  {'源':<26} {'判定':<12} {'需要':<26} 依据")
    for row in rows:
        print(f"  {row['label'][:26]:<26} {row['verdict']:<12} {row['needs'][:26]:<26} {row['reason'][:44]}")
    usable = [row["key"] for row in rows if row["verdict"] == "ok"]
    print(f"  {len(rows)} 个源，{len(usable)} 个现在可用{('：' + '、'.join(usable)) if usable else ''}")
    if not usable:
        print("  没有一个免凭据源可用：要么给一个 key（PatentsView 免费），要么接受专利线停在现状。")
    return 0 if usable else 1


if __name__ == "__main__":
    raise SystemExit(main())
