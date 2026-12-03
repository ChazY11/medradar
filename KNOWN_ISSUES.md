# KNOWN_ISSUES.md — broken, missing or unproven today

Ordered by what hurts a reader most. Nothing here is "fine because it is documented"; it is here so it is not mistaken for working.

## P0

| # | Issue | Evidence | Owner |
| --- | --- | --- | --- |
| K-1 | Heavy concurrent work can still stall the sync-thread pool; the site answers nothing until the watchdog fires | 2026-12-03: two stalls in one day, both cured by restart | programme M1 |
| K-2 | Cold first render was the real cost, not the query: /sources 17.5 s, /ops 19.7 s, /radar 12.2 s after a restart, against 0.10 / 0.015 / 0.06 s warm — the cold OS page cache over a 2.7 GB SQLite file. **Fixed in programme round 2** by a `medradar-warm.service` oneshot that runs with the web unit: first visit after restart now 0.07 / 0.04 / 0.06 s | measured 2026-12-03, before and after | programme M1 |

## P1

| # | Issue | Evidence |
| --- | --- | --- |
| K-3 | Patent coverage is 561 applicant records / 181 assignees, against a 3,000 / 500 target | Google Patents answers 503 to this host; EPO OPS waits on a key |
| K-4 | 950 of 2,656 trials are attributable to no company | matched only by generic terms (`COLLEGE`, `SMITH`, `SPINAL`); disclosed and filterable, not fixed |
| K-5 | `www.medradar.icu` has no DNS record | needs console access with MFA |
| K-6 | No browser acceptance suite for the SSR site | `e2e.yml` + `tests/e2e/` were deleted with the retired SPA |


## P1 (added programme round 3)

| # | Issue | Evidence |
| --- | --- | --- |
| K-9 | `/compare` has three regimes, all measured: **cached pair** 0.01-0.22 s; **uncached pair in a warm process** 1.1-2.4 s (`_company_data` 0.41-0.67 s per company + per-specialty caches); **uncached pair in a cold process** 4-5 s, of which 4.3 s is the three whole-database aggregates (`term_field_spread` 2.9 s, `coverage` 0.5 s, `census` 0.5 s). The memo removes the repeat but not the first. Closing the cold regime needs the aggregates materialised offline (nightly), not memory | 2026-12-03, after the memo and the warm-up: local 0.007-0.03 s cached, 0.50 + 0.58 s per company warm, 4.31 s globals cold |

## P2

| # | Issue | Evidence |
| --- | --- | --- |
| K-7 | `/radar` is 5.1 s cold, 0.01 s warm | only page without a cache warm-up |
| K-8 | `code_stats` snapshot is rebuilt by hand or by the nightly job; the nightly has not completed a full run yet | 2026-12-03 night was killed by the 1 h timeout; the fix ships for the next run |

## Blocked on a human

| # | Issue | Needs |
| --- | --- | --- |
| H-1 | `ChazY11/medradar-next` cannot be deleted | `gh auth refresh -h github.com -s delete_repo` |
| H-2 | EPO OPS key absent | an OPS key |
| H-3 | `www` DNS record | console access |
