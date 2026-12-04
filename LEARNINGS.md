# LEARNINGS.md — failures and how they are prevented

Every entry names the mechanism, the evidence, and the change that stops it recurring. If a lesson can be automated, it has a test.

**Round 22 follow-up.** The rule is now enforced by a tool rather than by my memory: `tools/latency_sweep.py` measures every page **together
with `load1` and the warm-up unit's state**, prints the verdict `quiet` or `busy`, and `--require-quiet` exits 1 when the box is not quiet. The
first run of it found a genuine slow page that contention had been hiding: `/area?name=Orthopedic` **2707 ms** server-side on a quiet box.
`/areas` had been in the warm-up list since round 2, the twenty-one pages it links to never were - they now are, and `Cardiovascular` went from
**3399 ms cold to 0.9 ms**.

## 2026-12-04 — The slow page was me measuring while my own warm-up ran

Round 20 left an unexplained 10x gap: `/compare` on a new pair reported `x-response-time-ms: 3000.4` inside the service, while the same
`_company_data` calls cost 0.03-0.31 s in a script. Round 21 added per-phase timings to the response and confirmed the time sat in
`company:X` (1322 / 2097 / 1309 ms) - and then re-measured on a quieter moment:

    warm-up inactive     new pair 75.3 ms · 73.6 ms      cached 7.3 ms
    warm-up running      new pair 2999 ms · 1906 ms

**The gap was the measurement, not the code.** Every one of those "cold" numbers was taken seconds after a restart, which starts the warm-up
unit; on a 2-vCPU box the warm-up took both cores and the reader waited. `_company_data` in a script is 0.17 s cold for a company never touched,
so the queries were never the problem.

**Prevention.** `x-render-phases` now rides on the response, so the next investigation starts inside the request instead of beside it. And a
latency claim must state the box's state: `CPUQuota=50%` on the warm-up unit cut the worst case from 2999 to 2626 ms - real but small, which is
the honest reading that CPU was only part of the contention.

## 2026-12-04 — Every nightly writer was starving on a leak in one page helper

`/company` leaked **~14 file descriptors per request** on the reference database. Measured on the live process: 297 → 338 FDs after three
requests, and it never came down. The cause was `_company_recent_trials`: it opened a reference store when the caller passed `None` and then
returned down any of half a dozen paths without closing it.

**Why it showed up as something else.** In rollback-journal mode a reader blocks a writer, so a few hundred leaked read connections made every
nightly write unreliable: `counts` (`store_stats --refresh`) and `maude scope` (`maude_code_scope --refresh`) both died with
`database is locked` on the night of 2026-12-04, and the ledger recorded one of them with an **empty note** because the cause lived in a temp
log the run deletes.

**How it was found.** Not by reading code: by counting descriptors per route.

    per route, 3 requests   /company +41   /device +33   everything else +0

**After the fix**, same measurement: `/company` 5 requests +3, then flat 16 → 16 → 16 → 16 over twenty requests (the remainder is one
connection per thread-pool thread, not per request). And the step that failed under lock now completes: `maude_code_scope --refresh` **87.9 s**,
12,284 companies.

**Prevention.** A step that fails must carry its reason (the note now falls back to the log's last line). And a long-lived read connection is
not free: the resource cost of a page is a number you can measure, so measure it rather than assume the `finally: store.close()` covers every
path.

## 2026-12-03 — A one-shot that already succeeded cannot be restarted by `PartOf=`

The warm-up unit was `Type=oneshot` with `PartOf=medradar-radar-web.service`. After a restart the journal showed no new warm-up lines and
`/company?q=Medtronic` still took **33.6 s**, because a completed oneshot is **inactive**, and `PartOf=` only propagates a restart to a unit that
is active. The warm-up therefore ran exactly once - at boot - and every later restart left the pages cold.

**Prevention.** `RemainAfterExit=yes` keeps the unit active after success so the restart propagates. Verified: 33.6 s -> 0.16 s on the first
visit after a restart. The general lesson: a dependency edge that looks right on paper (`Wants=` + `PartOf=`) can be a no-op depending on the
unit's *state*, so systemd wiring is verified by reading the journal after a restart, not by reading the unit file.

## 2026-12-03 — CRLF in a shell script, twice in one session

`Path.write_text` translates `\n` to `\r\n` on Windows. The installed watchdog then failed with `unable to execute: No such file or directory`
(a `#!/bin/sh\r` shebang), and a later edit made `sh` answer `set: Illegal option -`.

**Prevention.** `.gitattributes` pins `*.sh text eol=lf`; scripts are installed with `sed -i 's/\r$//'` checked afterwards; the watchdog and the
lock guard are both exercised on the box, not just written.

## 2026-12-03 — `git add -A` swept a runtime artefact into the repo

`medradar/product/activation.json` (a pid and two timestamps) was written by the running app and committed by a broad `add`.

**Prevention.** The licence gate caught it (`tracked data file has no inventory entry`) — the gate stays in the loop; the file is ignored now.
Stage by path when a repo writes runtime state into the source tree.

## 2026-12-03 — A long synchronous build inside a request is an outage, not a slow endpoint

`/api/meta` hung 25 s and the service accepted connections without answering for 30 s on **every** path; a restart cured it. The app runs sync
handlers in a 41-thread pool, so a handful of callers behind one lock looks dead from outside.

**Prevention.** Background warm-up + bounded 503; a 2-minute watchdog that restarts after three failed `/healthz`; restore first, then diagnose.

## 2026-12-03 — My own full self-check wedged the live site

Running `tools/selfcheck.py --record` (36 export audits) against the served process saturated the same thread pool and took the site down.

**Prevention.** Heavy verification runs are throttled or run against a copy; the watchdog bounds the damage; the incident is recorded rather than
attributed to a mystery.

## 2026-12-03 — Two tests were passing for the wrong reason

`test_api_reports_configuration_and_change_feed` fetched `/data-status` (a path that never existed — the SPA catch-all answered it with 200), and
`test_spa_serves_index` asserted a shell that never had data.

**Prevention.** When deleting a catch-all, re-read every test that could have been passing through it. A passing assertion on a wrong URL is worse
than a failing one.

## 2026-12-03 — A guard check caught a break I introduced

Moving `code leaders` earlier put a `$PY` call inside the span `tools/check_nightly_lock.sh` extracts, so the guard became untestable
(`PY: parameter not set`).

**Prevention.** An explicit sentinel now marks the boundary; the check stops there. The lesson generalises: a test that extracts part of a script
must be given an explicit boundary, never an implicit one based on "the next step".
