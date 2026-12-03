## 2026-12-04 — The reference store runs in WAL, because a reader must not block the night

**Decision.** `reference_slim.db` is in `journal_mode=WAL` (was `delete`). Switched during a 46 s stop of the web unit, since the change needs
exclusive access and 34 live read connections held it.

**Why.** In rollback-journal mode a reader blocks a writer. Measured on this box: with the site serving traffic, `store_stats --refresh` waited
**~4 minutes** or died at its timeout, and on 2026-12-04 both `counts` and `maude scope` failed the night with `database is locked`. After the
switch, the same write completes in **12.1 s while 40 concurrent page requests are in flight**, and the pages stay at 0.08 s.

**Safety checked before switching, not after.** `medradar/radar/backup.py` takes the ledger copy through `src.backup(dst)` - the SQLite online
backup API, which is WAL-aware - so no backup was made meaningless by the change. Verified afterwards: a fresh backup passes `integrity_check`,
and `-wal` stays at 8 KB because autocheckpoint is 1000 pages.

**Cost accepted.** Two extra files (`-shm`, `-wal`) exist next to the database; anything that copies the database by file copy instead of the API
would now be wrong, which is why the switch is written down here rather than left as a server-side detail.

**Rejected.** Raising the busy timeout further (round 15's 300 s): it treats the symptom, and a night that waits six minutes per step still
cannot finish inside its window.

## 2026-12-03 — Whole-database aggregates are memoised per database version, not per render

**Decision.** `medradar/radar/dbmemo.py` keys a memo on `(path, mtime_ns, size, args, kwargs)`. Applied to `failure_index.coverage` and
`paper_passes.field_topics` (which contains `term_field_spread`).

**Why.** A profile of `_company_data("Medtronic")` on the live store showed 4.24 s cold: `term_field_spread` 2.92 s, `failure_index.coverage`
1.46 s, `product_code_census` 1.34 s — none of which depend on the company, all recomputed inside every company rendered. `/compare` renders two
or three, so it paid them in sequence.

**Effect, measured in-process.** Second and subsequent companies: 1.00 s → 0.62 s; `_company_data("Globus")` with warm aggregates 0.57 s.

**Not claimed.** `/compare` over HTTP is still 3.7-7.3 s for an uncached pair (K-9). The memo removed the aggregate recomputation and did not
finish the job; saying otherwise would be the kind of claim this file exists to prevent.

**Rejected.** An unbounded dict keyed on nothing — it would go stale silently after a rebuild.

# DECISIONS.md — decisions and why

Newest first. Each entry states the alternative that was rejected, because that is the part a future session cannot reconstruct.

## 2026-12-03 — The product is the server-rendered site; the React workbench is deleted

**Decision.** `web/` (47 TS/TSX files), its build, its two page routes, `e2e.yml` and `tests/e2e/` are removed. `/api/radar/*` stays — it is
real JSON the pages use.

**Why.** The workbench's client called `/api/health`, `/api/search`, `/api/organizations`, `/api/events`; all 404 on this server. Its `dist` was
built 2026-11-18. It could not show one real record.

**Rejected.** (a) Rebuilding the SPA to match the API — weeks before a reader sees value; (b) keeping both — two UIs for one maintainer.

**Cost accepted.** The site now has **no browser acceptance suite**; recorded in `KNOWN_ISSUES.md` as an M5 gap rather than dropped silently.

## 2026-12-03 — The stylesheet lives in `medradar/radar/theme.py`

**Why.** 136 lines of CSS sat inside a 9,000-line renderer, so a redesign could not be reviewed as a diff. Class names stayed additive; no page
had to change to benefit.

## 2026-12-03 — `/api/meta` answers 503 while the dataset warms

**Why.** `_load_initial()` ran `load_dataset()` + `device_index()` **inside the request thread** while holding `_load_lock`: `/api/meta` hung
25 s and the whole service wedged (twice in one day). The build now starts in a background thread at app construction; a request that arrives
first gets a bounded 503 with a retry hint.

**Rejected.** A longer timeout — it hides the blocking instead of removing it.

## 2026-12-02 — Trials may not be deleted for being unattributable

**Decision.** 950 of 2,656 studies matched only by a generic search term (`COLLEGE`, `SMITH`, `SPINAL`…) stay in the corpus, labelled and
filterable at `/trials?scope=attributable` (405 → 286 active).

**Rejected.** Deleting them — it would lose 36 % of the corpus without telling the reader.

## 2026-12-02 — The nightly job's expensive tail moved to the front

**Why.** Measured: the 04:34 run was killed at 05:34 by `TimeoutStartUSec=1h` in the middle of the paper pass, so `code leaders` and
`code stats` **never ran** — `/code` kept a hand-built snapshot. They now run first; the unit allows 2 h; an explicit sentinel marks where the
lock guard ends so `tools/check_nightly_lock.sh` can still extract and test it.
