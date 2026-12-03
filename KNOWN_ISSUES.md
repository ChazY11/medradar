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
| K-9 | `/compare`, three regimes, all measured after round 5's materialisation: **cached** 0.14-0.22 s; **uncached pair, warm process** 1.3-2.0 s in-process (`_company_data` 0.41-0.70 s per company); **uncached pair, cold process** 4 s over HTTP, of which the company data is now 1.30 s - the rest is the cold page cache for that company's rows (a second pair measured 0.14 s). The three whole-database aggregates (`term_field_spread` 2.9 s, `coverage` 0.5 s, `census` 0.5 s) are **no longer paid**: materialised into `agg_cache` (126,733 bytes) and rebuilt nightly | 2026-12-03: cold `_company_data` 4.31 s -> 1.30 s; `MicroPort,Aesculap` 3.98 s first / 0.14 s after |
| K-10 | **Resolved round 14.** `/preprints` counted the 118 rows that carry only an open-full-text **excerpt** as 「降级为摘要（作者摘要）」, while listing `pmc-excerpt 118` two lines below it — the page contradicted itself, and `audit_evidence` measured 215 by subtracting them. The page now splits the two: **215 作者摘要 · 9 撤稿声明 · 118 只有节选 · 12 未查 = 345**, and `unseen` no longer re-counts the excerpts as unlooked-at (that arithmetic left 130 instead of 12 on the first attempt, caught by reading the rendered sentence) | before: 333 / 18 / 0 / 12 · after: 215 / 9 / 118 / 12 · tool and page now agree |
| K-11 | **Resolved round 16.** `/company` leaked ~14 file descriptors per request on the reference DB (`_company_recent_trials` opened a store when passed `None` and never closed it). Rollback-journal readers block writers, so the leak starved every nightly write: `counts` and `maude scope` both failed with `database is locked` on 2026-12-04. After the fix the FD count is flat (16 → 16 → 16 → 16 over 20 requests) and the same step runs in **87.9 s** | before: +41 FDs per 3 requests · after: +3 per 5 then flat · `maude_code_scope --refresh` 87.9 s, 12,284 companies |
| K-12 | **The 2.9 GB reference store has no current backup.** `medradar/radar/backup.py` copies the **radar ledger** (irreplaceable); `reference_slim.db` is only present as a 2026-12-02 `.bak180` and a 2026-11-23 `.gz`. It is re-derivable from the FDA sources, but a rebuild is ~50 minutes and needs those sources present | `find /srv/medradar -name 'reference*'`: 2.7G db, 2.7G .bak180 (Dec 2), 148M .gz (Nov 23) - no current snapshot |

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

## P0 事故：2026-12-04 磁盘写满（已恢复）

| 项 | 事实 |
|---|---|
| 发现方式 | 部署时 `deploy_stamp.py` 抛 `OSError: [Errno 28] No space left on device`；`df` 显示 `59G 57G 1.4M 100%` |
| 站点状态 | **全程 200**，页面照常返回——只读不写盘，所以"站点活着"完全掩盖了"写不进去" |
| 距下一次夜间任务 | 26 分钟（那一次会直接失败） |
| 填满的是什么 | postgres 日志 2.9 G（产品不用 PG，日志无轮转）· `var/backup/data` 6.3 G（21 份同载荷备份）· `releases/` 2.3 G（37 个副本） |
| 处置 | 删 postgres 日志并停用该服务 · 旧 release 保留 10 个（删 27）· 备份保留最近 7 份（删 14）→ 余量 1.4 M → **7.8 G** |
| 验证 | 部署戳写入成功 · 库可写探测通过 · `/` 200 0.14s · `/ops` 200 · 自检 37 项 |

**根因不是"磁盘小"，是没有任何东西会在写满之前说话。** 因此新增 `tools/disk_headroom.py`（阈值：夜间一次重建约需 3 GB）并接进自检
第 37 项 `disk headroom`，同时登记评审记录；它报告数字**和**谁在长（`var/backup` / `releases` / `data/radar` / `/var/log`）。

**未做**：postgres 只是停用未卸载；备份保留策略目前是"最近 7 份"，没有写进定时任务，下次仍靠人看。
