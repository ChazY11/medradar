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
| K-9 | `/compare` still takes 3.7-7.3 s for a pair that is not page-cached, and this round did **not** prove where. What is known: with the aggregates warm, `_company_data` costs 0.57 s per company (`Globus`), and two companies in one process cost 0.62 s + 0.26 s. So the remainder is in the compare render or in per-request state, not in the company query. Next step: instrument `compare_page` itself rather than the data builder | measured 2026-12-03: `/compare?q=Zimmer,Stryker` 3.68 s, `NuVasive,Globus` 7.32 s, `Arthrex,Aesculap` 4.79 s, while `/compare?q=Medtronic,Bauerfeind` (page-cached) was 0.08 s |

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
