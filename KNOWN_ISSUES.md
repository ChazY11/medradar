# KNOWN_ISSUES.md — broken, missing or unproven today

## K-27 · 三个来源长期失败，却一直被当作"已覆盖"（2026-12-06，round 113）

新建 `tools/ops/source_registry.py` 后第一次跑就露出来：`radar.db.source_state` 里三个源处于连续失败状态，而站点与文档都没有人说过。

| 来源 | 连续失败 | 最近成功 | 真实原因 |
| --- | --- | --- | --- |
| openalex | **2,312** | 从未记录 | 按 scope 报 `CREDENTIAL_REQUIRED: 401`；但 `cursor=*` 的全新请求实测 **200**，台账里的 checkpoint 来自 2026-11-24 |
| openfda_maude | **685** | 从未记录 | `window: FetchError: 400 Bad Request` |
| draeger_official | **562** | 2026-11-19 | `403 Forbidden`——站点拒绝自动访问，按指令记录拒绝、不绕过 |

同一次运行还发现两件更基础的事：

1. `source_state.observations_total` **全是 0**，而 `observation` 表里有 25,974 条 `openfda_maude`。用这一列判断覆盖，会把"采过 2.6 万条"的源说成"没采到"——注册表现在改成现查 `observation`。
2. `cli run` 在**没有 `--data-dir` 也没有 `MEDRADAR_RADAR_DIR`** 时，目录解析退回"源码树的 data/radar"，于是从 release 目录执行一次命令就**静默新建了第二个台账**（`release/data/radar/radar.db`，30 MB），而真台账在 `/srv/medradar/data/radar`。命令打印"记了 200 条"，真库里一条没有。已加硬防护：没有现成台账时必须显式 `--data-dir`；误建的库已移到 `/tmp/stray-ledger-20261206/` 留证。

**状态**：
- **openalex 已修（round 114）**。根因是**游标过期**，不是凭据：11-24 保存的 cursor 请求得到 **401**，同一查询用 `cursor=*` 得到 **200**。
  我们的分类器把 401 读成"需要凭据"，于是来源被永久判失败。修法是在**恢复**请求被拒时丢掉游标重开一片（只重试一次）。
  实测：连续失败 **2,320 → 0**，最近成功 **从未 → 03:47:18**，结果 **FAILED → OK**，观测 **1,590 → 1,639**。
- openfda_maude 的 `400 Bad Request`、draeger 的 `403` 仍未修。

**恢复判据**：注册表里该源从 `DEGRADED/BLOCKED` 变为 `OPERATIONAL`，且最后一列"事件"为真。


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
| K-9 | **Resolved round 21** - there was no defect. Measured with per-phase timings and then re-measured on a quiet box: a brand-new `/compare` pair renders in **75 ms** idle, **2999 ms** while the warm-up unit runs on this 2-vCPU machine, 7 ms cached. `_company_data` costs 0.17 s cold for a never-touched company in a script, so the queries were never slow; every earlier number was taken seconds after a restart, which starts the warm-up. `x-render-phases` now makes the next such claim checkable | idle 75.3 / 73.6 ms · warm-up running 2999 / 1906 ms · cached 7.3 ms |
| K-10 | **Resolved round 14.** `/preprints` counted the 118 rows that carry only an open-full-text **excerpt** as 「降级为摘要（作者摘要）」, while listing `pmc-excerpt 118` two lines below it — the page contradicted itself, and `audit_evidence` measured 215 by subtracting them. The page now splits the two: **215 作者摘要 · 9 撤稿声明 · 118 只有节选 · 12 未查 = 345**, and `unseen` no longer re-counts the excerpts as unlooked-at (that arithmetic left 130 instead of 12 on the first attempt, caught by reading the rendered sentence) | before: 333 / 18 / 0 / 12 · after: 215 / 9 / 118 / 12 · tool and page now agree |
| K-11 | **Resolved round 16.** `/company` leaked ~14 file descriptors per request on the reference DB (`_company_recent_trials` opened a store when passed `None` and never closed it). Rollback-journal readers block writers, so the leak starved every nightly write: `counts` and `maude scope` both failed with `database is locked` on 2026-12-04. After the fix the FD count is flat (16 → 16 → 16 → 16 over 20 requests) and the same step runs in **87.9 s** | before: +41 FDs per 3 requests · after: +3 per 5 then flat · `maude_code_scope --refresh` 87.9 s, 12,284 companies |
| K-12 | **The 2.9 GB reference store has no current backup.** `medradar/radar/backup.py` copies the **radar ledger** (irreplaceable); `reference_slim.db` is only present as a 2026-12-02 `.bak180` and a 2026-11-23 `.gz`. It is re-derivable from the FDA sources, but a rebuild is ~50 minutes and needs those sources present | `find /srv/medradar -name 'reference*'`: 2.7G db, 2.7G .bak180 (Dec 2), 148M .gz (Nov 23) - no current snapshot |
| K-13 | **Cause fixed round 24 (trigram index); the CPU attribution corrected round 29.** I had described the box as "saturated by two scrapers at 56-60% CPU". Counted: 832 requests/hour, 568 distinct, of which the scrapers sent **173** (3 a minute) - they cannot saturate anything. Measured CPU per request with `tools/cpu_per_request.py`: **38 requests in 60 s, 760 ms of CPU each, 48% of one core**. So the load is the aggregate cost of *all* requests, most of them the site's own pages and exports, not two crawlers | 832 req/h · 173 from the two scrapers · 760 ms CPU/request · 48% of one core |
| K-14 | **Closed round 26 as contention, not code.** A clean second instance on the same box (same code, no bot traffic) renders a cold `/device?query=Arkray USA` in **1167 ms** and `Medtronic` in **283 ms**; the production numbers of 3.4-8.2 s were taken with the page cache cold *and* the scrapers saturating both cores. With `x-render-phases` on `/device`, the per-device detail is small: `failures` 55-79 ms, `papers` 90-103 ms | clean instance cold 1167/283 ms · phases resolve 4-65, failures 55-79, papers 90-103 · production same queries cached 4.3/102 ms |
| K-15 | **Corrected round 27 - it was not a code path.** With the `patents` phase added, the whole cold pipeline for the worst company measures in-process: `build` **218 ms** (papers 73, failures 36, patents 22, resolve 7, trials 5, specs 3, submissions 0.1, clearances 0) + `dossier` **2.4 ms** + map snapshot **10-14 ms** ≈ **240 ms**, every phase accounted. The 1157 ms came from a **freshly started instance whose background dataset warm was still running** when the first request arrived - the same instance's second request took **8.5 ms**, and `Zimmer`/`Medtronic` cold were 119/139 ms. Kept: a fresh instance's first request can be ~1 s slower, which is what the warm unit exists for | build 218 ms · dossier 2.4 ms · snapshot 10-14 ms · fresh-instance first request 1158 ms, second 8.5 ms |
| K-16 | **`/download` costs 0.38-0.52 s of real per-device work, and that is proportional, not a defect.** Round 23 measured the exports at 1.3-3.6 s while the search itself was scanning; with the search fixed, a cold device export is **384 ms** (K213506, 3 refs) and **521 ms** (Medtronic, 4 refs), every phase accounted: papers 162-313, failures 114-120, topics 83-85, patents 12, specs 5, trials 4. `field_topics` is 954 ms cold **once per specialty** and self-caches, and round 22's specialty warming already pays it. The exports are not cached per query, and the scrapers walk distinct model names, so caching would not help them - their cost is genuine work on distinct queries | device 384 ms / company-export 521 ms cold · phases account for all of it |
| K-17 | **`PRAGMA integrity_check` on the 3.1 GB store takes ~10 minutes**, which is why `backup_reference --check` uses the cheap path instead; the deep check runs only when a copy is taken (weekly). Not a defect, but a constraint the next session must know before adding an integrity check to anything that has a timeout | --check 0.258 s vs deep check ~10 min |
| K-18 | **Resolved round 30.** A `systemctl restart` issued while a 1.1 MB export was in flight left the unit `deactivating` for **76 s** (journal: 13:24:58 stopping -> 13:26:14 stopped), and the watchdog could not see it: 2-minute checks x 3 failures = a **6 minute** blind spot. Fixed with `TimeoutStopSec=20` + `KillMode=mixed` (measured restart with an export in flight: **3 s**) and a 1-minute watchdog (blind spot **3 min**) | before 76 s downtime, 6 min blind spot · after 3 s restart, 3 min blind spot |
| K-19 | **The 2026-12-03 nightly failed five steps, not two.** Round 38 read the ledger directly: 36 rows = 35 steps + the `done` marker, of which **counts, failure sweep, maude scope, ops doc, selfcheck** were not ok. Earlier rounds described only `counts` and `maude scope`, which understated it - the WAL switch and the file-descriptor fix landed afterwards, so the next 04:24 run is the first real test | 36 rows · 35 steps · 5 not ok (`done` present) |
| K-20 | **Resolved round 39: the operator's checker was being rate limited by the site.** `selfcheck` reported `export parity [paper] 导出返回 429` - round 23's per-client budget saw a sweep of 36 exports from loopback as one greedy client. Fixed with an explicit `x-medradar-selfcheck` header that exempts the caller (`client_key` returns None), instead of shuffling forwarded addresses, which would have hidden it | before: 429 mid-sweep · after: `核对了 6 份导出` |
| K-21 | **Four minutes of 500s on /trials and /paper (2026-12-04 20:59-21:04) - root cause not established.** The store was written at 20:58 while the service held it open; from 20:59:40 every page needing a **new** connection failed with `sqlite3.OperationalError: unable to open database file`. Ruled out: schema version (3 == 3), file ownership and write access as the service user (a probe wrote successfully), file descriptors (9 open, soft limit 1024), disk (5.7 GB free), lock contention (the error is not `database is locked`). A restart cleared it and the pages have answered 200 since. **Mitigation shipped**: the cached connection is dropped and the open retried once on that exact error, with a counter (`_OPEN_RETRIES`) so a recurrence leaves a trail. If it returns, capture `fuser -v` on the store and the writer's journal before restarting | 20:59:40-21:04 · /trials 500 · /paper 500 · restart cleared |
| K-22 | **The tests digest never converges on the deployment - cause unknown.** Round 54 added `DEPLOY_TESTS_SHA` so `check sensitivity` could prove the suite belongs to the code. Measured, in order: (1) per-file sha256 of sampled files **match** between pack and box, and both report 167 files / 104 `.py`; (2) 211 `.pyc` travelled in the archive - a real defect, fixed, digest still differed; (3) `tests_digest` normalisation differed between `.` and an absolute root - fixed (`f5c95ddb` both ways locally), digest still differed on the box (`f5c95ddb` vs `6fc72bab`). The check therefore still answers 「说不了」 rather than claiming stale tests, which the evidence does not support. Rounds 55–56 closed the remaining probes: the file **sets are identical** (167 each, nothing one-sided), **every same-named file has an identical sha256**, and rebuilding the tool's own serialisation by hand on the box reproduces its digest exactly (`34c8b67e`) while the pack's receipt said `157cb63f`. The mechanism was therefore **removed** (round 55) rather than shipped broken; `check sensitivity` is back to one honest refusal that names this issue. Remaining hypothesis, not yet probed: the receipt is produced in the **packing** environment (Windows) and compared in the **deployment** environment (Linux) — if anything in the walk depends on the host (e.g. case folding on a case-insensitive filesystem, or a differing `Path.resolve()` for a symlinked root), the two will disagree with identical bytes. Probe: emit the tool's serialised **lines** (not just the digest) on both sides and diff them directly | pack `f5c95ddb…` · box `6fc72bab…` · 167 files both |
| K-23 | **Three data sources have been failing for weeks and nothing surfaced it.** Measured 2026-12-05 from the health probe's state: `openalex` **2,296** consecutive failures (never succeeded), `openfda_maude` **572** (never; the bulk load is the only data), `draeger_official` **561** (last success 2026-11-19). The probe recorded all three and its own note reads `notification_channel: "none configured - failures are recorded here and in the journal"`; the unit had failed **1,236 times in three days** and the self-check never looked. Round 60 added `source freshness` so a **new** breakage fails the gate and a long-standing one is listed with its reason. What each needs: `openalex` an API key (or a different route), `openfda_maude` an unblocked live sweep, `draeger_official` a look at the vendor page. Until then the pages must keep saying these feeds are stale | probe state `/var/lib/medradar-radar-health/last.json` · 9 healthy sources |
| K-24 | **`test_activation_is_deferred_under_memory_pressure_and_retried` is flaky under full-suite load.** Round 66 measured it: failed once in a 2,353-test run, then passed alone (1.05 s) and passed in the next full run. It is a memory-pressure test, so the full-suite working set is part of its input - the test asserts on a condition the machine may be in. Not fixed, because the honest fixes are a fake memory probe (which would stop it testing what it names) or a longer budget (which hides the flakiness). Recorded instead of retried-until-green: a gate that needs three attempts is not a gate | `tests/data_pipeline/test_data003_reliability.py` |
| K-25 | **Google Patents blocks this machine (503), so six of eight patent denominators cannot be recorded.** Measured across four consecutive rounds (rounds 71, 74, 78, 81): every `--probe` and every fetch returns `TransientHttpError: 503 Service Unavailable` for `Ethicon`, `Biosense Webster`, `DePuy Synthes`, `Johnson & Johnson`, `Medtronic`, `Medtronic Vascular`, `Covidien`. The two that did land (`Boston Scientific` 125,037 · `Boston Scientific Scimed` 93,407) were recorded 2026-12-05 and are dated on the page. Consequence: 美敦力 and 强生 patent blocks say 「自报总数未记下，给不出比例」 instead of a share, and the two 波科 denominators are stale by design. **Needs a resource I cannot provide**: an EPO OPS key (the durable source, `tools/ops_patents.py`) or an egress IP the source does not throttle. The page now carries the date per row and the 503 note, so the gap is visible rather than implied. | blocked on founder (EPO OPS key / different egress) |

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
| K-26 | **The second box (`119.45.119.164`, 2 vCPU / 1.9 GB / 42 GB free) can hold an offsite copy of the *small* state but not of the databases: its SSH path to and from `tc` measures ~15 KB/s.** Measured 2026-12-05, three ways (`tc` push 20 MB: 1442 s = **14 KB/s**; laptop push 10 MB: 241 s = **41 KB/s**, that is the home uplink; `tc2` pull 20 MB: 3.8 s = 4888 KB/s **but the file was in page cache** - a real 30 s window during a live transfer grew 512 KB = **17 KB/s**). Its inbound from a Tencent mirror is **157 MB/s**, so the box is not the problem, the point-to-point route is. What is done: a pull-mode job (`tools/ops/offsite_pull_backup.sh`, direction matters - push is 300x slower) copies the six irreplaceable small files (5.4 MB, sha256 verified) and a gzip'd radar snapshot (670 MB -> **150 MB**, 4.5x) is pulled in the background. What is not done: the 2.89 GB reference backup would take **~57 h** on this link | small state 5.4 MB offsite · radar 150 MB in flight · reference not shippable over 15 KB/s |
