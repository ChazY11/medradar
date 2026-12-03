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
