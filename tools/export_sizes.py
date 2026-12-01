"""How much data the public entry will hand out, measured rather than assumed.

Round 171. With credentials off, `/download?kind=trials&format=json` answers with 1.29 MB in 0.13 s. That is not a leak in the security
sense - this is a public evidence project and the export links are on the pages - but "we never measured how big the public export is" is
exactly the gap that turns a growth spurt into an incident. This writes the numbers where /ops can show them, so a 10x jump is visible
instead of being discovered by a stranger with a script.

    python tools/export_sizes.py                 # measure the live site over loopback and print a table
    python tools/export_sizes.py --write PATH    # also write JSON for the page to read

Exit 0 when every measured route answered, 3 when the service could not be reached.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

BASE = "http://127.0.0.1:8791"
#: Pairs whose size matters: the pages a reader loads, and the exports that return a whole table.
PAGES = ["/", "/ops", "/sources", "/preprints", "/map", "/trials", "/lineage"]
EXPORTS = [f"/download?kind={kind}&format=json" for kind in ("map", "trials", "preprints")]


def measure(url: str, timeout: float = 120.0) -> dict[str, object]:
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:
            body = response.read()
            return {"url": url, "status": response.status, "bytes": len(body),
                    "seconds": round(time.perf_counter() - started, 3)}
    except urllib.error.HTTPError as error:  # an error page is a measurement too
        body = error.read() if hasattr(error, "read") else b""
        return {"url": url, "status": error.code, "bytes": len(body),
                "seconds": round(time.perf_counter() - started, 3)}
    except Exception as error:  # noqa: BLE001 - reported, not raised
        return {"url": url, "status": 0, "bytes": 0, "seconds": 0.0, "error": str(error)[:120]}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default=BASE)
    parser.add_argument("--write", default="")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    pages = [measure(args.base + path) for path in PAGES]
    exports = [measure(args.base + path) for path in EXPORTS]
    if all(row["status"] == 0 for row in pages):
        print(f"  说不了：{args.base} 连不上——不是「体积为 0」")
        return 3
    biggest = max(exports, key=lambda row: int(row["bytes"] or 0))
    report = {
        "measured_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "base": args.base, "pages": pages, "exports": exports,
        "largest_export_bytes": int(biggest["bytes"] or 0),
        "largest_export_url": biggest["url"],
        "truncated": False,
    }
    if args.write:
        Path(args.write).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    print("  页面：")
    for row in pages:
        print(f"    {row['url']:<22} {row['status']}  {row['bytes'] / 1024:8.1f} KB  {row['seconds']}s")
    print("  导出（format=json）：")
    for row in exports:
        print(f"    {row['url']:<42} {row['status']}  {row['bytes'] / 1024:8.1f} KB  {row['seconds']}s")
    print(f"  最大的一个：{biggest['url']} = {int(biggest['bytes'] or 0) / 1024 / 1024:.2f} MB，未截断")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
