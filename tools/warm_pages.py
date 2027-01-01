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
import os
import base64
import json
import math
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

#: Pages that are expensive cold, with the query shape a reader actually uses.
DEFAULT_PAGES: tuple[tuple[str, str], ...] = (
    ("demo", "/demo"),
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
    # Showcase-001 emergency 2026-12-19: production cold visits measured /research 15.4s and /device?query=Medtronic 8.4s immediately after restart; both are core demo routes. Warm them after deploy so the first reader does not pay.
    ("research", "/research"),
    ("device-medtronic", "/device?" + urllib.parse.urlencode({"query": "Medtronic"})),
    ("answer", "/answer?" + urllib.parse.urlencode({"q": "Biomet"})),
    # Round 2 of the programme: measured after a restart on 2026-12-03, these were left out and a reader paid for it -
    # /radar 12.2 s, /trials 1.1 s, /code 0.55 s, /areas 0.49 s cold against 0.01-0.02 s warm.
    #
    # Round 428. **`techmap` used to be here and it is what took the site down.** Its justification was 「its snapshot
    # cache expires every 600 s, so without this one reader every ten minutes pays the rebuild」 - reasonable, and the
    # cache TTL and the file identity were both checked and found stable. But the cost of paying it on a timer, on
    # this box, is not the page it warms:
    #
    #     `py-spy dump` -> tid 1136114 "medradar-view-build"
    #       TechnologyGraph.technology_map (graph.py:665) -> _cut -> _snapshot_disk_load
    #     199 MB read in 15 s, on the 243 MB `.graph.snapshot…pickle`, with ten descriptors on the 3.5 GB store
    #
    # and it does not even succeed:
    #
    #     06:27:18  medradar-warm starting
    #     06:28:19  [FAIL] techmap  15.76s  0KB  /api/radar/technology-map
    #
    # A warm-up whose page fails still spends the reads, and those reads are what put the machine at 86 % iowait and
    # made every other page answer `000 · 40 s`. So the trade this line offered - one timer pays, every reader saves -
    # was really "one timer pays ten times over, and every reader waits anyway". It goes back to paying on first
    # request, which is at most two readers an hour here.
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
    # PHASE II (2026-12-23): measured on tc 127.0.0.1 cold after a restart: /company?q=Comen 7.05 s and
    # /answer?q=pulsed field ablation 20.0 s — the two shapes a Chinese R&D reader reaches from /search.
    ("company-comen", "/company?" + urllib.parse.urlencode({"q": "Comen"})),
    ("answer-pfa", "/answer?" + urllib.parse.urlencode({"q": "pulsed field ablation"})),
    # PHASE II (2026-12-23): measured post-deploy cold via menu_audit: /search?q=脉冲电场消融 20.4 s and
    # /search?q=科曼 8.7 s — the Chinese alias routes cache under a different key than the English ones above
    # (alias_from travels in the company cache key), so the Chinese entry shapes need their own warm rows.
    ("search-keman", "/search?" + urllib.parse.urlencode({"q": "科曼"})),
    ("search-mindray", "/search?" + urllib.parse.urlencode({"q": "迈瑞"})),
    ("search-draeger", "/search?" + urllib.parse.urlencode({"q": "德尔格"})),
    ("answer-pfa-zh", "/answer?" + urllib.parse.urlencode({"q": "脉冲电场消融"})),
)


#: The radar web service's cgroup. `memory.high` is its soft ceiling; when
#: MemoryCurrent sits close to it the kernel is already reclaiming on allocations.
#: On 2026-12-30 the timer ran during a rotating-IP crawl and both uvicorn workers
#: were respawned inside the run while MemoryCurrent stayed near 96% of high.
#: `memory.current` also charges reclaimable file cache and therefore tracks the
#: soft ceiling even after pressure has fallen.  When raw usage is high, require
#: both a low non-cache working set and low cgroup memory PSI before warming.
#: Missing/malformed stat or PSI keeps the original fail-closed skip.
DEFAULT_WEB_MEMORY_CGROUP = "/sys/fs/cgroup/system.slice/medradar-radar-web.service"

#: Memory PSI ("some" = at least one task stalled on memory) thresholds for warm.
#: Evidence 2026-12-30: during pressure some avg10 was ~19-33% and avg60 ~16-23%;
#: after recovery, with warm still skipping on file cache, avg10 was 0.14-0.96%
#: and avg60 1.33-2.04%.  Both signals must be low before bypassing raw usage.
WARM_PSI_SOME_AVG10_LIMIT = 3.0
WARM_PSI_SOME_AVG60_LIMIT = 8.0


def _read_cgroup_number(path: Path) -> int | None:
    """Read one integer cgroup v2 file; 'max', missing or malformed means unknown."""
    try:
        text = path.read_text(encoding="utf-8").strip()
    except OSError:
        return None
    if not text or text == "max":
        return None
    try:
        return int(text)
    except ValueError:
        return None


def _read_cgroup_stat(path: Path, key: str) -> int | None:
    """Read one non-negative integer from a cgroup v2 `memory.stat` file."""
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    for line in lines:
        parts = line.split()
        if len(parts) != 2 or parts[0] != key:
            continue
        try:
            value = int(parts[1])
        except ValueError:
            return None
        return value if value >= 0 else None
    return None


def _read_memory_psi_some(path: Path) -> tuple[float, float] | None:
    """Return finite (avg10, avg60) from the `some` line of memory.pressure."""
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    for line in lines:
        fields = line.split()
        if not fields or fields[0] != "some":
            continue
        values: dict[str, float] = {}
        try:
            for field in fields[1:]:
                name, sep, raw = field.partition("=")
                if sep and name in {"avg10", "avg60"}:
                    values[name] = float(raw)
        except ValueError:
            return None
        if "avg10" in values and "avg60" in values and all(math.isfinite(value) for value in values.values()):
            return values["avg10"], values["avg60"]
        return None
    return None


def pressure_reason(memory_cgroup: str | Path = DEFAULT_WEB_MEMORY_CGROUP,
                    ratio: float = 0.85, *,
                    psi_avg10_limit: float = WARM_PSI_SOME_AVG10_LIMIT,
                    psi_avg60_limit: float = WARM_PSI_SOME_AVG60_LIMIT) -> str | None:
    """Return why this warm tick should yield the machine to readers, or None.

    Warm-up is an optimisation for the next reader. It must not push the web
    workers over their memory ceiling while they are already serving traffic.
    Raw `memory.current / ceiling` includes reclaimable file cache. If that raw
    ratio reaches the threshold, treat the cgroup as safe to warm only when the
    non-cache working set (`current - memory.stat.file`) is below the same ratio
    AND memory PSI `some` avg10/avg60 are below their limits. High PSI or a high
    non-cache working set keeps the skip. If stat/PSI cannot be read or parsed,
    retain the original raw-ratio skip. No cgroup, no numeric ceiling, or a
    disabled ratio (<= 0) still means 'go ahead and warm'.
    """
    if ratio <= 0:
        return None
    root = Path(memory_cgroup)
    current = _read_cgroup_number(root / "memory.current")
    if current is None:
        return None
    ceiling = _read_cgroup_number(root / "memory.high")
    if ceiling is None:
        ceiling = _read_cgroup_number(root / "memory.max")
    if ceiling is None or ceiling <= 0:
        return None
    used = current / ceiling
    if used < ratio:
        return None
    raw_reason = (f"web memory {current / 1048576:.0f}MB is {used:.0%} of ceiling "
                  f"{ceiling / 1048576:.0f}MB (threshold {ratio:.0%}); "
                  "skipping warm-up so readers keep the machine")
    file_bytes = _read_cgroup_stat(root / "memory.stat", "file")
    psi = _read_memory_psi_some(root / "memory.pressure")
    if file_bytes is None or file_bytes > current or psi is None:
        return raw_reason
    avg10, avg60 = psi
    working_set = max(0, current - file_bytes)
    working_set_used = working_set / ceiling
    if working_set_used < ratio and avg10 < psi_avg10_limit and avg60 < psi_avg60_limit:
        return None
    causes = []
    if working_set_used >= ratio:
        causes.append(f"working set {working_set / 1048576:.0f}MB is {working_set_used:.0%} "
                      f"of ceiling (threshold {ratio:.0%})")
    if avg10 >= psi_avg10_limit or avg60 >= psi_avg60_limit:
        causes.append(f"PSI exceeds limits avg10<{psi_avg10_limit:g}% avg60<{psi_avg60_limit:g}%")
    return (f"web memory {current / 1048576:.0f}MB is {used:.0%} of ceiling "
            f"{ceiling / 1048576:.0f}MB, file cache {file_bytes / 1048576:.0f}MB, "
            f"working set {working_set / 1048576:.0f}MB ({working_set_used:.0%}), "
            f"memory PSI some avg10={avg10:g}% avg60={avg60:g}%; "
            + "; ".join(causes)
            + "; skipping warm-up so readers keep the machine")


#: The outside observer's last claim, written atomically into the radar data directory.
#: Warm-up is optional; an outside probe hitting a reader-facing page during a cold warm is not.
OUTSIDE_BEACON_FILENAME = "outside_probe.json"
#: Start comfortably after a beacon and stop launching new pages before the next 300 s cadence.
#: Measured on this box: single-flight cold warm took177 s on 2026-12-31 01:36:02→01:38:59.
#: The observer timer is OnUnitActiveSec=5min plus AccuracySec=30s plus RandomizedDelaySec=15s:
#: consecutive starts can be up to345s apart. Real run: warm started01:54:03 after beacon01:51:51,
#: next probe arrived01:57:01 (178s later); an earlier120s wait timed out at01:56:04 and overlapped.
#: From age>60 the remainder is at most285s;330 leaves45s margin. The unit's TimeoutStartSec=900
#: covers both this wait and the warm run.
WARM_OUTSIDE_START_MAX_AGE = 60.0
WARM_OUTSIDE_WAIT_SECONDS = 330.0
WARM_OUTSIDE_RUN_SECONDS = 180.0


def outside_window_wait(path: str | Path, *,
                        max_start_age: float = WARM_OUTSIDE_START_MAX_AGE,
                        max_wait: float = WARM_OUTSIDE_WAIT_SECONDS,
                        poll: float = 2.0,
                        wall=time.time, monotonic=time.monotonic, sleep=time.sleep) -> tuple[int | None, str]:
    """Return (beacon mtime_ns baseline, reason) before starting a warm run.

    If the last outside beacon is older than max_start_age, the next five-minute probe is close.
    Wait up to330s by default for a *new* beacon identity and start right after that probe finishes
    (the observer timer can be up to345s between starts because of accuracy/random delay). Missing
    observer or silent timeout fails open: warming must still work on a host without the observer.
    """
    beacon = Path(path)
    try:
        first = beacon.stat()
    except OSError:
        return None, "no-beacon"
    baseline = first.st_mtime_ns
    age = max(0.0, float(wall()) - first.st_mtime)
    if age <= max_start_age:
        return baseline, "fresh"
    deadline = monotonic() + max_wait
    while True:
        remaining = deadline - monotonic()
        if remaining <= 0:
            return baseline, "wait-timeout"
        sleep(min(poll, remaining))
        try:
            changed = beacon.stat().st_mtime_ns
        except OSError:
            changed = None
        if changed is not None and changed != baseline:
            return changed, "after-beacon"


def outside_window_stop_reason(path: str | Path, baseline_mtime_ns: int | None,
                               started_monotonic: float, *,
                               max_run_seconds: float = WARM_OUTSIDE_RUN_SECONDS,
                               monotonic=time.monotonic) -> str | None:
    """Stop launching warm requests when the observer's quiet slot is over or a new probe arrived."""
    elapsed = monotonic() - started_monotonic
    if elapsed >= max_run_seconds:
        return (f"warm run {elapsed:.0f}s reached the {max_run_seconds:.0f}s outside-probe reserve; "
                "leaving the remaining pages cold is safer than crowding the observer")
    if baseline_mtime_ns is not None:
        try:
            current = Path(path).stat().st_mtime_ns
        except OSError:
            current = None
        if current is not None and current != baseline_mtime_ns:
            return "a new outside beacon arrived mid-run; stopping further warm requests"
    return None


def daily_pages() -> tuple[tuple[str, str], ...]:
    """The brief is the most-read page: measured cold /daily 15.1 s, /daily/<date> 11.8 s on 2 vCPU.

    DAILY_PAGE_TTL's cache key carries the brief file's mtime, so a 5-minute pass costs one cold render
    only when the 07:03 run writes a new brief or after a restart; every other pass hits the cached page.
    """
    root = Path(os.environ.get("MEDRADAR_RADAR_DIR") or "/srv/medradar/data/radar")
    try:
        dates = sorted(f.stem for f in (root / "daily").glob("*.json") if len(f.stem) == 10)
    except OSError:
        dates = []
    out: list[tuple[str, str]] = [("daily", "/daily")]
    if dates:
        out.append(("daily-latest", "/daily/" + dates[-1]))
    return tuple(out)

#: Round 22, measured: `/area?name=Orthopedic` renders in **2707 ms** the first time and 5 ms after the page cache holds it; `Dental` 677 ms
#: cold. `/areas` was warmed but the twenty-one pages it links to were not, so every first reader of a specialty paid that. The names come from
#: the database instead of a list nobody updates: `product_code_class` is the same table the page reads.
#: Round 411: **kept, not called.** The measurement above is why it is out of the default list, not why it should be
#: deleted - restoring the warm is one line, and the function carries the request building that made it work. A future
#: box with more RAM may want it back.
def area_pages(reference: str | None = None) -> tuple[tuple[str, str], ...]:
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
PAGE_BUDGET: dict[str, float] = {}


#: Independent passes over every warm route. With two uvicorn workers and per-connection scheduling, the
#: chance one route never reaches one worker is 2*(1/2)^passes; six turns the old two-pass coin flips
#: (50% per route) into 3.125% per route while staying inside the outside-probe reserve.
WARM_REPEAT_PASSES = 6
#: Round 216: six warm passes must not force the expensive /ops base to re-render six times. Pass 0 keeps
#: the existing selfcheck refresh; later passes send this opt-out (with selfcheck still present for the
#: throttle exemption) and read the freshly cached base. Selfcheck and other tools never send the opt-out.
WARM_OPS_REFRESH_HEADER = "X-Medradar-Ops-Refresh"
#: One identity per warm run. Each worker rebuilds ops:base once when it first sees this token, so a
#: run refreshes both worker caches without forcing six rebuilds in whichever worker gets all passes.
WARM_GENERATION_HEADER = "X-Medradar-Warm-Generation"


def warm_headers(ops_refresh: bool = True, warm_generation: str = "") -> dict[str, str]:
    headers = {"X-Medradar-Selfcheck": "1"}
    if not ops_refresh:
        headers[WARM_OPS_REFRESH_HEADER] = "0"
    if warm_generation:
        headers[WARM_GENERATION_HEADER] = warm_generation
    return headers


def fetch(base: str, path: str, auth: str, timeout: float, *, ops_refresh: bool = True,
          warm_generation: str = "") -> tuple[int, float, int]:
    request = urllib.request.Request(base + path, headers=warm_headers(ops_refresh, warm_generation))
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


def _safe_fetch(base: str, path: str, auth: str, timeout: float, **kwargs) -> tuple[int | str, float, int]:
    """单页失败**不中止整轮**。

    Round 132 实测：`fetch` 抛出的 RuntimeError 会一路冒到 `main` 的 except 里，打印「说不了」后 `return 3`——
    于是**只要有一页慢到超时，整轮 warm 就放弃**（那 18 页里任何一页都可能）。warm 是后台任务，它的正确语义是
    "能热的都热上，热的慢的记下来"，不是"一页不顺就全放弃"。
    """
    try:
        return fetch(base, path, auth, timeout, **kwargs)
    except Exception as problem:  # noqa: BLE001 - 任何一页的错误都不该终止整轮
        return f"error:{type(problem).__name__}", 0.0, 0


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
    # Round 132（硬化工期 4/30）：warm 一直是**串行**的，18 个页面在冷启动下每个 8–20 秒，跑满 3–6 分钟；
    # 而每次 web 重启都会把它杀掉重来（实测 06:01 / 06:03 / 06:08 / 06:13 各起一次、每次被杀），于是页面永远在冷态，
    # 读者拿到的永远是冷钱。并行是给 warm 用的，**不给 --check**：测量要串行才诚实（并发会把 2.5 秒预算测成负载）。
    parser.add_argument("--jobs", type=int, default=1,
                        help="同时抓几个页面（给 warm 用；--check 永远串行，测量不能被自己污染）")
    # PHASE II (2026-12-23): the radar web runs --workers 2 and each worker keeps its own in-process PageCache.
    # Measured after a warm run: /daily/2026-12-23 0.004 s on one worker and 10.0 s on the other, because one
    # pass only reached one worker. Two warm passes were assumed to fill both, but worker selection is per
    # independent connection (SO_REUSEPORT); measured 2026-12-31: after a completed two-pass warm, tc2 probes
    # still found one rotating cold route (/, /sources or /ops) on the other worker. Six passes make the
    # chance a given route never reaches one of two workers 2*(1/2)^6 instead of 2*(1/2)^2, while six serial
    # passes still fit the 180 s outside-probe reserve. --check stays single-pass (serial, honest).
    parser.add_argument("--repeat", type=int, default=WARM_REPEAT_PASSES,
                        help="warm passes per run (default 2 for the two uvicorn workers; --check uses 1)")
    # 2026-12-30: during the rotating-IP crawl the periodic warm pushed the web
    # workers to memory.high and both were respawned mid-run. A warm tick that
    # skips under pressure costs only a cold page later; one that starves the
    # readers costs availability. --check measures latency and is never skipped.
    parser.add_argument("--memory-cgroup",
                        default=os.environ.get("MEDRADAR_WARM_WEB_CGROUP") or DEFAULT_WEB_MEMORY_CGROUP,
                        help="web service cgroup watched for memory pressure")
    parser.add_argument("--pressure-ratio", type=float, default=0.85,
                        help="skip warm when memory.current reaches this fraction of memory.high; 0 disables")
    parser.add_argument("--ignore-pressure", action="store_true",
                        help="warm even when the memory guard would skip")
    parser.add_argument("--outside-beacon", default=os.environ.get("MEDRADAR_WARM_OUTSIDE_BEACON") or "",
                        help="outside observer JSON; default <MEDRADAR_RADAR_DIR>/outside_probe.json; --check ignores it")
    args = parser.parse_args(argv)

    if not args.check and not args.ignore_pressure:
        reason = pressure_reason(args.memory_cgroup, args.pressure_ratio)
        if reason:
            if args.json:
                print(json.dumps({"skipped": reason, "pages": [], "budget": args.budget},
                                 ensure_ascii=False, indent=2))
            else:
                print(f"  [skip] {reason}")
            return 0

    outside_beacon = ""
    outside_baseline = None
    outside_started = time.monotonic()
    outside_wait_reason = ""
    if not args.check:
        outside_beacon = args.outside_beacon or str(
            Path(os.environ.get("MEDRADAR_RADAR_DIR") or "/srv/medradar/data/radar")
            / OUTSIDE_BEACON_FILENAME)
        outside_baseline, outside_wait_reason = outside_window_wait(outside_beacon)
        outside_started = time.monotonic()
        if outside_wait_reason in {"after-beacon", "wait-timeout"} and not args.json:
            print(f"  [note] outside probe window: {outside_wait_reason}")

    auth = ""
    if args.auth_file:
        try:
            auth = Path(args.auth_file).read_text(encoding="utf-8").strip()
        except OSError:
            auth = ""      # a deployment without the file still gets its pages warmed

    rows = []
    # Unique per run, inherited by both worker caches. Check mode never refreshes and sends no token.
    warm_generation = "" if args.check else f"{os.getpid()}-{time.time_ns()}"
    outside_stop = ""
    try:
        # Round 22: the twenty-one specialty pages are generated rather than listed, because the list is the database's, not mine.
        # Round 411. **The area pages are no longer warmed.** Measured 2026-12-07 on production, the same two pages
        # at two moments:
        #
        #     11:54:53  area:Obstetrics/Gynecology  25.27 s      load 5.94 · iowait 76%
        #     11:54:53  area:Ophthalmic             24.89 s
        #     12:08:01  area:Obstetrics/Gynecology   3.71 s      load 2.72 · iowait 38%
        #     12:08:01  area:Ophthalmic              2.81 s
        #
        # Same code, same data, 6.8x apart - so the 25 s was **disk contention**, not the page. And the contention was
        # this warm cycle: twenty-five area pages, each paging a 3.5 GB database through 3.7 GB of RAM with 995 MB
        # already swapped out. The warm-up was competing with itself: it kept the disk saturated, which made each page
        # slow, which made the cycle longer, which kept the disk saturated.
        #
        # The index (`/areas`) stays - it is the way in. The individual specialty pages are deep links that a reader
        # reaches from that index, and they pay one cold render of about 3 s when the disk is quiet. Warming all
        # twenty-five to save that is the trade this measurement refuses.
        pages = tuple(DEFAULT_PAGES) + daily_pages()
        jobs = 1 if args.check else max(1, int(args.jobs or 1))
        passes = 1 if args.check else max(1, int(args.repeat or 2))
        for pass_no in range(passes):
            if not args.check:
                outside_stop = outside_window_stop_reason(
                    outside_beacon, outside_baseline, outside_started) or ""
                if outside_stop:
                    break
            if jobs > 1:
                # 并行只缩短"全部变热"的墙钟时间；每个页面的耗时数字在并行下不再可比，所以 --check 永远走串行。
                from concurrent.futures import ThreadPoolExecutor

                with ThreadPoolExecutor(max_workers=jobs) as pool:
                    results = list(pool.map(lambda item: (item[0], item[1]) + _safe_fetch(args.base, item[1], auth, args.timeout, ops_refresh=(pass_no == 0), warm_generation=warm_generation),
                                            pages))
                if pass_no == 0:
                    for name, path, status, seconds, size in results:
                        rows.append({"page": name, "path": path, "status": status,
                                     "seconds": round(seconds, 2), "bytes": size})
            else:
                for name, path in pages:
                    if not args.check:
                        outside_stop = outside_window_stop_reason(
                            outside_beacon, outside_baseline, outside_started) or ""
                        if outside_stop:
                            break
                    if pass_no == 0 or args.check:
                        # Round 225: --check verifies that the warm base is already there. Sending the
                        # refresh header made it evict ops:base and time a fresh ~5-8s rebuild, so a
                        # warm page was reported cold on every run. Opt out in check mode as later
                        # warm passes do; if the cache is truly absent the reader still renders cold.
                        if args.check:
                            status, seconds, size = _safe_fetch(args.base, path, auth, args.timeout,
                                                                ops_refresh=False)
                        else:
                            status, seconds, size = _safe_fetch(args.base, path, auth, args.timeout,
                                                                warm_generation=warm_generation)
                    else:
                        # Later warm passes carry the same run generation. The worker that already rebuilt
                        # ignores it; a worker first reached by this pass rebuilds ops:base once, which is
                        # what the previous opt-out-only protocol missed when pass 0 hit the other worker.
                        status, seconds, size = _safe_fetch(args.base, path, auth, args.timeout, ops_refresh=False,
                                                            warm_generation=warm_generation)
                    if pass_no == 0:
                        rows.append({"page": name, "path": path, "status": status,
                                     "seconds": round(seconds, 2), "bytes": size})
    except RuntimeError as problem:
        print(f"  说不了：{problem}")
        return 3

    if args.json:
        payload = {"pages": rows, "budget": args.budget}
        if outside_stop:
            payload["outside_stop"] = outside_stop
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        if outside_stop:
            print(f"  [stop] {outside_stop}")
        for row in rows:
            mark = "ok  " if row["status"] == 200 else "FAIL"
            print(f"  [{mark}] {row['page']:<8} {row['seconds']:>5.2f}s  {row['bytes'] // 1024:>5}KB  {row['path']}")

    # 第 13 轮：**预计算搬去了自己的 unit（medradar-map.service）。**
    # 原因：warm 是 `PartOf=medradar-radar-web.service`，每次重启 web 都会 TERM 掉它，而预计算要 60 秒——
    # 于是产物永远写不完、接口一直 503。产物生成与页面预热是两件事，生命周期不该绑在一起。

    bad = [row for row in rows if row["status"] != 200]
    # 全部页面都够不着 = 这台部署根本没起来，**不是**"预热没做好"。这个区别必须保留——一个只会喊 18 个 FAIL 的 warm
    # 会让人以为页面慢，而真相是服务不在。退出码 3 让 selfcheck 把它记成"说不了"，而不是记成一次失败。
    if bad and len(bad) == len(rows):
        print("  说不了：服务不可达——每一页都够不着（warm 不能判断预热效果）")
        return 3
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
                # The check re-measure must also read the warm base, never evict it for a second cold build.
                status, seconds, size = fetch(args.base, row["path"], auth, args.timeout, ops_refresh=False)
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
