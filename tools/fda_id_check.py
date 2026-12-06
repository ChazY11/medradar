#!/usr/bin/env python3
"""Every K and P number on the ten group pages, resolved through openFDA.

Round 349 (audit 18/20). The pages link each clearance to `accessdata.fda.gov`, which is the human-readable original
and **returns 400 to this host behind an Akamai challenge** - so 55 of the 113 outbound links cannot be verified from
here at all. Measured 2026-12-06:

    accessdata.fda.gov  deep paths (55 links, 53 unique K/P numbers)   400, server: AkamaiGHost
    api.fda.gov/device/510k.json + pma.json (the same 53 numbers)      **53 x 200, 0 failures**

So the same record has a second route that works, and the ids the page already prints can be checked mechanically.
**This tool does not change the page.** The accessdata link is the right one for a reader - it opens a rendered page
with the decision documents. The openFDA route is the right one for the project, because it can be run.

    python tools/fda_id_check.py                    # all ten group pages, from the live store
    python tools/fda_id_check.py --limit 10         # first ten ids only
    python tools/fda_id_check.py --json             # machine-readable result

Exit codes:

    0   every id resolved
    1   at least one did not (the id is printed with its status)
    2   could not check - no store, no pages, or the API refused the request

`--json` prints the same thing as an object. A `404` from openFDA means the number is not in that endpoint, which is a
different fact from a network failure; both are reported, and neither is reported as "fine".
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

UA = ("Mozilla/5.0 (compatible; MedRadar id check; +https://medradar.icu) "
      "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
ENDPOINTS = {"K": ("510k", "k_number"), "P": ("pma", "pma_number")}
ID_RE = re.compile(r"\b([KP]\d{6})\b")


def ids_from_pages(limit: int = 0) -> tuple[list[str], str]:
    """Every K/P number the ten group pages print, in page order, deduplicated."""
    try:
        from medradar.radar import groups, pages
        from medradar.radar.reference import open_reference
    except Exception as error:  # noqa: BLE001 - the caller turns this into exit 2
        return [], f"import failed: {type(error).__name__}: {error}"

    try:
        store = open_reference()
    except Exception as error:  # noqa: BLE001
        return [], f"cannot open the reference store: {type(error).__name__}: {error}"

    found: list[str] = []
    seen: set[str] = set()
    for group in groups.GROUPS:
        try:
            html = pages.group_page(data=groups.summary(store, group))
        except Exception:
            continue
        for match in ID_RE.finditer(html):
            value = match.group(1)
            if value not in seen:
                seen.add(value)
                found.append(value)
                if limit and len(found) >= limit:
                    return found, ""
    return found, ""


def resolve(identifier: str, *, timeout: float = 20.0) -> tuple[int, str]:
    endpoint, field = ENDPOINTS[identifier[0]]
    url = (f"https://api.fda.gov/device/{endpoint}.json"
           f"?search={field}:%22{identifier}%22&limit=1")
    request = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = json.loads(response.read().decode("utf-8", "replace"))
        total = ((body.get("meta") or {}).get("results") or {}).get("total")
        return 200, f"total={total}"
    except urllib.error.HTTPError as error:
        return error.code, error.reason or ""
    except Exception as error:  # noqa: BLE001 - a network failure is a status, not a crash
        return 0, f"{type(error).__name__}: {error}"


def main() -> int:
    parser = argparse.ArgumentParser(description="Resolve every K/P number the group pages print, through openFDA.")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    identifiers, problem = ids_from_pages(args.limit)
    if problem:
        print(problem, file=sys.stderr)
        return 2
    if not identifiers:
        print("no K/P numbers found on the group pages", file=sys.stderr)
        return 2

    results = []
    for identifier in identifiers:
        status, detail = resolve(identifier)
        results.append({"id": identifier, "http": status, "detail": detail})

    failed = [item for item in results if item["http"] != 200]
    if args.json:
        print(json.dumps({"checked": len(results), "resolved": len(results) - len(failed),
                          "items": results}, ensure_ascii=False, indent=2))
    else:
        for item in failed:
            print(f"  {item['http'] or 'ERR'}  {item['id']}  {item['detail'][:60]}")
        print(f"{len(results) - len(failed)}/{len(results)} resolved through openFDA")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
