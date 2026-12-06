"""Touch the expensive pages once, right after a deploy, so the first reader does not pay for a cold box.

Measured 2026-12-01 on the 2-vCPU box, immediately after a restart:

    /ops      4.86 s cold, 0.91 s warm      /company?q=BIOMET  7.7 s cold, 1.0 s warm
    /sources  3.39 s cold                   两个并发冷请求各 6.4 s（单飞已合并成一次渲染）

None of that is a slow query; it is disk. The device table holds 5.2M rows and the first render walks indexes that have to
come off a cold page cache. Nobody is waiting at deploy time, which is exactly when to pay it.

    python tools/warm_pages.py                     # warm the default set
    python tools/warm_pages.py --check             # exit 1 if any page is slower than --budget
Exit 0 = every page answered 200, 3 = the service was unreachable (cannot say), 1 = a page failed or was too slow.
"""

from __future__ import annotations

import argparse
import base64
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

#: Pages that are expensive cold, with the query shape a reader actually uses.
DEFAULT_PAGES: tuple[tuple[str, str], ...] = (
    ("ops", "/ops"),
    ("sources", "/sources"),
    ("company", "/company?" + urllib.parse.urlencode({"q": "BIOMET"})),
    # Round 3: measured right after the deploy, the first hit on a company that was not in this list cost **30.8 s** (Medtronic, from the
    # homepage's own example). BIOMET alone warmed the aggregates but not the per-company path. These three are the names a reader is most
    # likely to type, and each is a different size class (45k / 29k / small), so the warm covers both the big scans and the small ones.
    ("company-medtronic", "/company?" + urllib.parse.urlencode({"q": "Medtronic"})),
    ("company-zimmer", "/company?" + urllib.parse.urlencode({"q": "Zimmer"})),
    ("company-stryker", "/company?" + urllib.parse.urlencode({"q": "Stryker"})),
    ("device", "/device?" + urllib.parse.urlencode({"query": "K213506"})),
    ("answer", "/answer?" + urllib.parse.urlencode({"q": "Biomet"})),
    # Round 2 of the programme: measured after a restart on 2026-12-03, these were left out and a reader paid for it -
    # /radar 12.2 s, /trials 1.1 s, /code 0.55 s, /areas 0.49 s cold against 0.01-0.02 s warm.
    # The 17-second page. Measured 2026-12-05: /api/radar/technology-map is 10.0 s cold and
    # 0.75-1.25 s warm, and its snapshot cache expires every 600 s - so without this line one
    # reader every ten minutes pays the whole rebuild, and on a single worker everyone behind
    # them waits too. Warming it moves that cost to a timer.
    ("techmap", "/api/radar/technology-map"),
    ("radar", "/radar"),
    # Round 384 of the programme (20-round page-performance block). Measured 2026-12-07, cold then warm:
    #
    #     /groups   26.125 s cold · 1.7-2.8 s warm     <- added below
    #     /          0.199 s
    #     /intel     0.219 s
    #     /daily     0.055 s
    #     /voices    0.051 s
    #
    # **Only `/groups` qualifies.** The other four are under a quarter second and warming them would be noise, and
    # `test_the_warm_list_is_not_justified_by_a_number_from_another_region` already rejected an earlier attempt to add
    # the homepage on the strength of a cross-region first-byte figure. The list earns its entries from this box's own
    # measurements or it does not get them.
    ("groups", "/groups"),
    ("trials", "/trials"),
    ("code", "/code?" + urllib.parse.urlencode({"code": "NKB"})),
    ("areas", "/areas"),
    ("map", "/map"),
    ("lineage", "/lineage"),
    ("preprints", "/preprints"),
    ("compare", "/compare?" + urllib.parse.urlencode({"q": "Medtronic,Bauerfeind"})),
)

#: Round 22, measured: `/area?name=Orthopedic` renders in **2707 ms** the first time and 5 ms after the page cache holds it; `Dental` 677 ms
#: cold. `/areas` was warmed but the twenty-one pages it links to were not, so every first reader of a specialty paid that. The names come from
#: the database instead of a list nobody updates: `product_code_class` is the same table the page reads.
def area_pages(reference: str | None = None) -> tuple[tuple[str, str], ...]:
    import os
    import sqlite3

    path = reference or os.environ.get("MEDRADAR_REFERENCE_DB") or "/srv/medradar/reference_slim.db"
    try:
        connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=60)
        try:
            names = [row[0] for row in connection.execute(
                "SELECT DISTINCT medical_specialty FROM product_code_class "
                "WHERE medical_specialty IS NOT NULL AND TRIM(medical_specialty) <> '' "
                "ORDER BY medical_specialty").fetchall()]
        finally:
            connection.close()
    except sqlite3.Error:
        return ()
    return tuple((f"area:{name}", "/area?" + urllib.parse.urlencode({"name": name})) for name in names[:24])

#: Warm is under this; above it the page is still paying first-touch cost.
DEFAULT_BUDGET = 2.5

#: Pages whose cold build is legitimately longer than the shared budget. The technology map rebuilds
#: a 138k-node / 109k-edge projection on first call - measured 2026-12-05: **10.0 s cold, 0.75-1.25 s
#: warm** - and the snapshot cache that makes it warm expires after 600 s. A 2.5 s budget would call
#: that a warm-up failure when it is the work itself, so this page carries its own ceiling and the
#: warm timer runs more often than the cache expires.
PAGE_BUDGET: dict[str, float] = {"techmap": 30.0}


def fetch(base: str, path: str, auth: str, timeout: float) -> tuple[int, float, int]:
    request = urllib.request.Request(base + path, headers={"X-Medradar-Selfcheck": "1"})
    if auth:
        request.add_header("Authorization", "Basic " + base64.b64encode(auth.encode()).decode())
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read()
            return response.status, time.perf_counter() - started, len(body)
    except urllib.error.HTTPError as error:
        return error.code, time.perf_counter() - started, 0
    except (urllib.error.URLError, OSError, TimeoutError) as error:
        raise RuntimeError(f"服务不可达：{type(error).__name__}: {error}") from error


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="http://127.0.0.1:8791")
    parser.add_argument("--auth-file", default="/etc/medradar/export-audit.cred")
    parser.add_argument("--budget", type=float, default=DEFAULT_BUDGET,
                        help=f"seconds a page may take before --check fails (default {DEFAULT_BUDGET})")
    parser.add_argument("--check", action="store_true", help="verify warm instead of just warming")
    # Round 43: this check measures pages against a 2.5 s budget, and `selfcheck` runs it while nine other checks are hitting the same box -
    # measured 2026-12-04: it failed twice inside selfcheck and passed on its own seconds later. A latency budget on a loaded box measures the
    # load, not whether the warm-up ran. Exit 3 means "cannot say" (selfcheck maps it to unknown, not to a failure), so a busy box is stated
    # instead of blamed on the warm-up.
    parser.add_argument("--busy-load", type=float, default=2.0,
                        help="exit 3 when load1 is above this: the budget cannot be measured on a loaded box")
    parser.add_argument("--timeout", type=float, default=180.0)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    auth = ""
    if args.auth_file:
        try:
            auth = Path(args.auth_file).read_text(encoding="utf-8").strip()
        except OSError:
            auth = ""      # a deployment without the file still gets its pages warmed

    rows = []
    try:
        # Round 22: the twenty-one specialty pages are generated rather than listed, because the list is the database's, not mine.
        pages = tuple(DEFAULT_PAGES) + area_pages()
        for name, path in pages:
            status, seconds, size = fetch(args.base, path, auth, args.timeout)
            rows.append({"page": name, "path": path, "status": status,
                         "seconds": round(seconds, 2), "bytes": size})
    except RuntimeError as problem:
        print(f"  说不了：{problem}")
        return 3

    if args.json:
        print(json.dumps({"pages": rows, "budget": args.budget}, ensure_ascii=False, indent=2))
    else:
        for row in rows:
            mark = "ok  " if row["status"] == 200 else "FAIL"
            print(f"  [{mark}] {row['page']:<8} {row['seconds']:>5.2f}s  {row['bytes'] // 1024:>5}KB  {row['path']}")

    bad = [row for row in rows if row["status"] != 200]
    if bad:
        return 1
    if args.check:
        try:
            load1 = float(open("/proc/loadavg", encoding="utf-8").read().split()[0])
        except Exception:  # noqa: BLE001 - no loadavg means the platform cannot say, and neither can we
            load1 = 0.0
        if load1 > args.busy_load:
            print(f"  说不了：盒子忙（load1 {load1:.2f} > {args.busy_load:.2f}）——负载下的延迟预算测的是负载，不是预热")
            return 3
        slow = [row for row in rows
                if row["seconds"] > PAGE_BUDGET.get(row["page"], args.budget)]
        if slow:
            # Round 43, measured: the same command returned 1 and then 0 a minute apart. A single page over budget is usually the first request
            # after a restart paying the cold OS cache, not "the warm-up did not run" - so the slow pages are re-measured once before they are
            # blamed. Only a second slow reading is a failure; the first one is recorded in the sentence either way.
            first = {row["page"]: row["seconds"] for row in slow}
            time.sleep(1.5)
            still = []
            for row in slow:
                status, seconds, size = fetch(args.base, row["path"], auth, args.timeout)
                row.update({"status": status, "seconds": round(seconds, 2), "bytes": size})
                if seconds > PAGE_BUDGET.get(row["page"], args.budget):
                    still.append(row)
            if still:
                print("  冷启动还没做完：" + "、".join(f'{row["page"]} {row["seconds"]}s' for row in still)
                      + f"（第一次读数是 {', '.join(f'{k} {v}s' for k, v in first.items())}）")
                return 1
            print("  复测通过：" + "、".join(f'{k} {v}s' for k, v in first.items()) + " 首次偏慢，第二次在预算内")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
