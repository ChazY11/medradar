# KNOWN_ISSUES.md — broken, missing or unproven today


## K-49 · 并发会话的部署会覆盖本会话的成果，且 `origin/main` 已被覆盖过一次

**发现轮次**：round 388–390（2026-12-07 02:00–04:15 CST）
**严重度**：P0 — 交付物在 1–2 分钟内消失，且没有任何一方收到通知

### 发生了什么（三次，全部有 `deploy_history.jsonl` 时间戳）

| # | 我方动作 | 时刻 | 对方动作 | 时刻 | 间隔 |
| --- | --- | --- | --- | --- | --- |
| 1 | deploy `224b5078` | 02:33:29 | deploy `51d49404` | 02:35:43 | **134 秒** |
| 2 | deploy `9fa38202` | 04:07:30 | deploy `8867d8a3` | 04:08:56 | **86 秒** |
| 3 | push `3b6ed1db` → origin/main | 03:15 | origin/main 变成 `8867d8a3` | 04:08 | 分支层面丢失 |

**第 3 条最严重**：`git merge-base --is-ancestor 9fa38202 origin/main` 返回非零——我推到 `origin/main` 的提交
**不再是它的祖先**。不是被新提交叠上去，是分支被重置或强推。

### 根因

1. **生产部署的 SHA 由另一个会话每次从它自己所在的分支打 tarball 决定**，不是由某条稳定分支决定。实测它先后从
   `feat/s129-liveness-async`、`fix/s130-crawler-exports` 部署。
2. **本会话一直在 `feat/intel-v2` / `integration/outside-and-map` 上工作**，这两条都不是对方部署的来源。round 388
   已把自己合进 `origin/main` 并推送成功（`9d05c56f..3b6ed1db  HEAD -> main`），**仍然被覆盖**。
3. `deploy_release.sh` 的 `RELEASE` 是硬编码单目录（`/srv/medradar/radar/releases/intel-v4-202611231850`），
   每次原地解包覆盖，所以后一次部署必然抹掉前一次，无论两边代码是否有交集。

### 为什么本会话无法自行解决

- 改 `deploy_release.sh` 让它按 SHA 建独立 release 目录 → 只是让"谁赢"更晚发生，没解决两条线怎么合。
- 持续重部署 → 每次都在 1–2 分钟内被覆盖，且浪费轮次。
- 强行改 `main` → round 388 已试，分支被重置。

**这需要人类决定**：要么指定唯一部署来源分支，要么让两个会话各自部署到不同 release 并明确哪个对外。

### 建议（不是本会话能单方面执行的）

1. **`deploy_release.sh` 改为按 SHA 建目录**并保留最近 N 个，`app` 符号链接指向最新——覆盖变成并存，至少可回溯。
2. **指定一条部署来源分支**（例如 `main`），任何会话部署前先 `git fetch && git merge-base --is-ancestor`，不满足就
   先合再部署，拒绝直接打 tarball。
3. **部署前写一条带 SHA 的锁文件**，并发部署直接报错而不是静默覆盖。

### 2026-12-07 08:2x 的状态更新

碰撞自 04:08 后**没有再次发生**，原因是另一条会话在吸收这一条线的提交，而不是机制被修掉了。

```
本会话 384–400 轮的 12 个提交，全部是 origin/main = c5dbeaa1 的祖先     git merge-base --is-ancestor ×12
盒子运行的 71857d7e（07:53:42）里八项改动全部在位                      grep -cF ×8
origin/main 累计含本会话 56 个提交                                      git rev-list --count
```

**仍然没变的是**：`deploy_release.sh` 把每次部署解包进同一个硬编码 `RELEASE` 目录，所以两次部署若相隔几秒，
后一次仍会抹掉前一次，无论两边代码是否重叠。**这条仍需人类决定「唯一部署来源分支」，或者让 release 目录按 SHA 并存。**

### 已保留的证据

- `deploy_history.jsonl` 的三行时间戳
- 本会话的提交全部在本地 `9fa38202`，可随时重新推送
- 三次覆盖的对方 SHA：`51d49404` / `8867d8a3`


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
| K-1 | **Real and still happening, but the mechanism in the entry was wrong.** The web process does not answer SIGTERM: systemd waits `TimeoutStopSec` and then kills it. Measured on the box 2026-12-05 over the journal since 2026-11-20: **24 `stop-sigterm' timed out` and 25 `status=9/KILL`**, by day - 12-03: 6, 12-04: 16, 12-05: 2. **There is no watchdog**: `WatchdogUSec` is 0 and `WatchdogSignal` is 6, so nothing was ever going to fire; what ends the wait is `TimeoutStopSec=20s` with `SendSIGKILL=yes`, which is a shutdown deadline rather than a liveness check. The two are not the same condition and the entry conflated them: a process that ignores SIGTERM for 20 s is stuck, but a stuck process that Caddy never routed to is not an outage - and Caddy logged **0** 502/504 since 2026-12-03, so no reader hit it. Not reproduced as a stall; recorded as "shutdown overruns its deadline, 24 times in three days" | `journalctl -u medradar-radar-web \| grep "stop-sigterm timed out" \| wc -l` |
| K-2 | Cold first render was the real cost, not the query: /sources 17.5 s, /ops 19.7 s, /radar 12.2 s after a restart, against 0.10 / 0.015 / 0.06 s warm — the cold OS page cache over a 2.7 GB SQLite file. **Fixed in programme round 2** by a `medradar-warm.service` oneshot that runs with the web unit: first visit after restart now 0.07 / 0.04 / 0.06 s | measured 2026-12-03, before and after | programme M1 |
| K-37 | **`governance.yml` never loaded, so its jobs never ran.** A `name:` scalar on line 158 carried an unquoted `: ` - `name: Check out the repository (full history: drift resolves origin/main)` - and YAML rejects that inside a plain scalar. Line 38 is the same sentence, quoted. Someone changed 「the gate」 to 「drift」 and dropped the quotes with the edit. **Evidence**: `gh run list --limit 6` showed `".github/workflows/governance.yml"` failing on six consecutive pushes while `ci` passed; `gh run view 47588515563 --json jobs` returned conclusion `failure` with **`jobs: 0`** - the signature of a workflow GitHub could not load. The run name shows as the file path rather than `governance`, which is what happens when `name:` is never read. `git show HEAD~10:.github/workflows/governance.yml` fails to parse too, so this is at least ten commits old. **Fixed on `feat/outside-and-map` (b68df774)**; the run name on that branch parses and reports 8 jobs. **Open until a green `governance` run exists on GitHub** - this branch has never been pushed, so the fix is real and the pipeline is still red. **Closing reading**: `gh run list --workflow=.github/workflows/governance.yml --limit 1` reports `conclusion: success` and `gh run view <id> --json jobs` returns **8** jobs, not 0. **Guard**: `tests/test_every_workflow_parses.py` parses all five workflows and rejects any unquoted `name:` containing `: `. | `gh run view 47588515563 --json jobs` -> `jobs: 0` | dsh (fix) / merge owner (verification) **Cause, measured with strace:** `ProtectSystem=strict` makes `/srv/medradar` read-only inside the unit's namespace (`nsenter -t <pid> -m -- findmnt -T /srv/medradar` -> `ro`), and `ReadWritePaths` allowed only the database **file**, not its directory. SQLite's WAL mode must create `<db>-wal`/`<db>-shm` beside the file: `openat(..., "reference_slim.db-wal", O_RDWR + O_CREAT) = -1 EROFS`, which SQLite reports as `unable to open database file`. It worked whenever a `-wal` already existed (created outside the sandbox by the pipeline) and failed again once a checkpoint removed it - which is the whole of the intermittent behaviour. Fix: `ReadWritePaths` now includes `/srv/medradar`; verified `/device?query=70681490225747` -> 12,551 B, no miss, three times in a row. |
| K-38 | **Two branches deploy to one release directory, and the last writer wins silently.** One `app` symlink, one `DEPLOYED_SHA`. `feat/intel-v2` deploys on its own trigger; `feat/outside-and-map` deploys by hand. **Evidence**: `deploy_history.jsonl` on 2026-12-06 shows **7 deploys in 70 minutes, 3 of them mine**, and every one of mine was replaced within 1 to 3 minutes: `f5ec5cb0` at 10:30:58 replaced by `7d382ef5` at 10:33:55, and `39bb7d1f` at 11:13:14 replaced by `5ef87842` at 11:14:34, 80 seconds later. The two branches share base `446cf060` and are 210 versus 115 commits apart with **neither containing the other**, so deploying either one removes the other line from production. Until a merge happens, a hand deploy from this branch lives at most until the next automatic one. Measured cost: `/daily` and `/intel` answer 404 on production while both work on the branch. **Closing reading**: one `deploy_history` entry per release of a merged branch. | `grep -c sha /srv/medradar/radar/deploy_history.jsonl` -> 7 deploys, 4 distinct SHAs, every one of mine replaced in 1 to 3 minutes | merge owner |
| K-39 | **The two branches fixed the same defects independently, so no mechanical rule resolves their merge.** Nine files conflict in **36 hunks**: `pages.py` 9, `groups.py` 13-16, `basis_check.py` 4, `patent_status.py` 3, `export.py` 2, `tests/test_radar_intel_sources.py` 2, `KNOWN_ISSUES.md` 2, `LEARNINGS.md` 1, `tools/google_patents.py` 1. Every hunk is the **same subject repaired twice** - "None means not compared", "a group name must reach the group branch as typed", "the entity page was a dead end" - because both branches started from `446cf060` and worked the same audit list. Picking one side loses tests written against the other: taking their `pages.py` loses my round-72 `批文在这张子集里为 0` and fails 28 tests; taking mine loses their `_unsearched` and `breadcrumb` and fails theirs. `both` produces duplicate `def` blocks and a docstring tail without its opening quotes. **File size and commit date are unreliable proxies**: `basis_check.py` measures 359 lines on this branch and 861 on theirs, but **mine is the newer API** - it carries `PROBES`, `_page_coverage`, `_store_coverage`, `_patterns_digest` and `coverage_done`, which five test files require, while their 861-line version has none of them. Choosing by "bigger and later" inverted the choice and broke 15 tests until the suite corrected it. **Root cause**: two lines of work with no shared commit between them since the base, each carrying the same repairs under different round numbers, so neither git nor a heuristic can tell which is later. **Closing reading**: the merge needs a line-by-line read of 36 hunks with the test suite as the only arbiter - not a strategy switch. | `git merge --no-commit --no-ff feat/outside-and-map` -> 9 files, 36 hunks; `git show feat/outside-and-map:tools/basis_check.py \| grep -c coverage_done` -> 1, theirs -> 0 | merge owner (founder decision) |

## P1

| # | Issue | Evidence |
| --- | --- | --- |
| K-3 | Patent coverage is **949 applicant records / 249 assignees**, against a 3,000 / 500 target - **31.6% and 49.8%**. Re-derived 2026-12-05 with the two expressions `coverage.py` itself uses (`SELECT COUNT(*)` and `SELECT COUNT(DISTINCT organization_norm)` over `bulk_patent_assignee` with `COALESCE(assignee_type,'applicant') <> 'query_matched'`). The entry said 561 / 181 until round 71, then 809 / 225 - **and that pair had gone stale**: the lane added 140 applicant rows and 24 assignees since, so the percentages were understated by 17% and 10% | Google Patents answers 503 to this host; EPO OPS waits on a key | `python -c "import sqlite3;c=sqlite3.connect('file:/srv/medradar/reference_slim.db?mode=ro',uri=True);print(c.execute('SELECT COUNT(*), COUNT(DISTINCT organization_norm) FROM bulk_patent_assignee WHERE COALESCE(assignee_type,\'applicant\') <> \'query_matched\'').fetchone())"` → `(949, 249)` · targets read from `medradar/radar/coverage.py` (`TARGET_APPLICANT_ROWS`, `TARGET_ASSIGNEES`) |
| K-4 | **835 of 6,737 trials (12.4%)** are attributable to no company, matched only by generic terms (`AMERICAN`, `COLLEGE`, `GENERAL`, `GROUP`, `MEDICAL`) - disclosed and filterable, not fixed. The entry said 950 of 2,656 (35%) until round 72: the corpus grew 2.5x while the generic-only count *fell* from 950, so the share is now a third of what it was. Re-derived with the same two queries `_trial_attribution_line` uses against `trial` in reference_slim.db (40 search terms, registry reports 22,193, we store 7,356 rows over 6,737 distinct studies). The page's own sentence used to add 「少掉三成」 beside the live percentage and was corrected in the same round | matched only by generic terms; counting them as a company would be wrong, deleting them would silently lose 12.4% of the corpus |
| K-5 | **`www.medradar.icu` has no A record, and the Caddyfile said otherwise.** Measured 2026-12-05: `getent hosts www.medradar.icu` returns nothing (apex resolves to 170.106.142.49), and a request sent to this Caddy with SNI=www **fails the handshake** - `curl --resolve www.medradar.icu:443:127.0.0.1` -> **000**, against **200** for the apex in the same run - because no site block claims that name, so there is no certificate for it. The file carried the comment "www goes to the apex, so a visitor who types www lands on the gate rather than a certificate error" with **no block under it**: a promise in a comment that the configuration did not keep, which is the worse kind because it reads as done. Round 79 corrected the comment to say what is missing and why the order matters - adding the `www { redir ... }` block before the DNS record exists would make Caddy retry an ACME order for a name that does not resolve. `caddy validate` still reports **Valid configuration** and nothing was reloaded, so the apex is unchanged at 200 and www is unchanged at 000 | blocked on console access with MFA: DNSPod A www -> 170.106.142.49, then uncomment the block and `systemctl reload caddy` |
| K-6 | No browser acceptance suite for the SSR site | `e2e.yml` + `tests/e2e/` were deleted with the retired SPA | **This one cannot be re-run as a reading - it is the absence of a thing**, so the command shows the absence rather than a number: `ls tests/e2e .github/workflows/e2e.yml` → `No such file or directory` · the browser checks that do exist are per-page renders in `tests/` (`group_regression.py` covers twenty of them) |


## P1 (added programme round 3)

| # | Issue | Evidence |
| --- | --- | --- |
| K-9 | **Resolved round 21** - there was no defect. Measured with per-phase timings and then re-measured on a quiet box: a brand-new `/compare` pair renders in **75 ms** idle, **2999 ms** while the warm-up unit runs on this 2-vCPU machine, 7 ms cached. `_company_data` costs 0.17 s cold for a never-touched company in a script, so the queries were never slow; every earlier number was taken seconds after a restart, which starts the warm-up. `x-render-phases` now makes the next such claim checkable | idle 75.3 / 73.6 ms · warm-up running 2999 / 1906 ms · cached 7.3 ms |
| K-10 | **Resolved round 14.** `/preprints` counted the 118 rows that carry only an open-full-text **excerpt** as 「降级为摘要（作者摘要）」, while listing `pmc-excerpt 118` two lines below it — the page contradicted itself, and `audit_evidence` measured 215 by subtracting them. The page now splits the two: **215 作者摘要 · 9 撤稿声明 · 118 只有节选 · 12 未查 = 345**, and `unseen` no longer re-counts the excerpts as unlooked-at (that arithmetic left 130 instead of 12 on the first attempt, caught by reading the rendered sentence) | before: 333 / 18 / 0 / 12 · after: 215 / 9 / 118 / 12 · tool and page now agree |
| K-11 | **Resolved round 16.** `/company` leaked ~14 file descriptors per request on the reference DB (`_company_recent_trials` opened a store when passed `None` and never closed it). Rollback-journal readers block writers, so the leak starved every nightly write: `counts` and `maude scope` both failed with `database is locked` on 2026-12-04. After the fix the FD count is flat (16 → 16 → 16 → 16 over 20 requests) and the same step runs in **87.9 s** | before: +41 FDs per 3 requests · after: +3 per 5 then flat · `maude_code_scope --refresh` 87.9 s, 12,284 companies |
| K-12 | **Still true, and worse than "old": the backup is missing 15 tables.** Measured 2026-12-05 on the box. The only snapshot is `/srv/medradar/var/backup/reference/reference-20261203T231519Z.db` - **2.89 GB, 30 tables, verified `ok`** by `tools/backup_reference.py` (584 s, counts checked at the time). The live store is **3.74 GB with 45 tables**: `page_count 912,146 x 4096` with `freelist=1`, so the difference is content, not bloat. The 15 tables that exist only in the live store are `pma_approval`, `trial_official`, `company_spelling`, and both FTS index families (`udi_brand_fts*`, `udi_model_fts*`, five tables each). **Two of those are from this branch** - the PMA approvals and the trial officials - so they have never been in any backup at all. The timer is `OnCalendar=Sun 02:50`, `Persistent=true`, enabled, next run **2026-12-06 02:54**; the 12-04 07:25 run was a manual start, which is why `LastTriggerUSec` is empty. **Round 85 made the gap visible**: `backup_reference.py --check` now compares the snapshot's schema against the live store and fails with the missing names, and `selfcheck` runs that as its "reference backup" item. **Round 87 corrected my own claim about when that happens** - `selfcheck` has no timer and no unit calls it; `docs/radar/OPS.md` describes it as `python3 <release>/tools/selfcheck.py`, a command a maintainer runs. So the gap is caught when somebody runs the check, not on its own, and that is now K-29. **Round 88 measured what the guard looks like from outside, still green:** on the box, the deployed `tools/selfcheck.py` exits **0** with 42 items and **one** unknown (K-22), and its `reference backup` item passes - while `backup_reference.py --check --json` on that same release prints `{"verdict": "ok", "newest": "reference-20261203T231519Z.db", "age_days": 1.2, "rows": 5258159}`. The snapshot it calls ok is the one missing 15 tables. The reason is the deploy: `grep -c snapshot_tables` on the release's copy returns **0**, so the comparison from `a1442ff6` is not there. That is the whole shape of this branch in one command - a green light over a gap, with the fix waiting on a deploy rather than on more work. Not fixed: a 2.9 GB snapshot takes 10 minutes and the Sunday timer will produce a current one, but the weekly cadence means a table added on Monday is unprotected for six days | `ls -la /srv/medradar/var/backup/reference/` · `sqlite3 <snapshot> ".tables"` vs the live store · `systemctl list-timers medradar-reference-backup.timer` |
| K-13 | **Cause fixed round 24 (trigram index); the CPU attribution corrected round 29.** I had described the box as "saturated by two scrapers at 56-60% CPU". Counted: 832 requests/hour, 568 distinct, of which the scrapers sent **173** (3 a minute) - they cannot saturate anything. Measured CPU per request with `tools/cpu_per_request.py`: **38 requests in 60 s, 760 ms of CPU each, 48% of one core**. So the load is the aggregate cost of *all* requests, most of them the site's own pages and exports, not two crawlers | 832 req/h · 173 from the two scrapers · 760 ms CPU/request · 48% of one core |
| K-14 | **Closed round 26 as contention, not code.** A clean second instance on the same box (same code, no bot traffic) renders a cold `/device?query=Arkray USA` in **1167 ms** and `Medtronic` in **283 ms**; the production numbers of 3.4-8.2 s were taken with the page cache cold *and* the scrapers saturating both cores. With `x-render-phases` on `/device`, the per-device detail is small: `failures` 55-79 ms, `papers` 90-103 ms | clean instance cold 1167/283 ms · phases resolve 4-65, failures 55-79, papers 90-103 · production same queries cached 4.3/102 ms |
| K-15 | **Corrected round 27 - it was not a code path.** With the `patents` phase added, the whole cold pipeline for the worst company measures in-process: `build` **218 ms** (papers 73, failures 36, patents 22, resolve 7, trials 5, specs 3, submissions 0.1, clearances 0) + `dossier` **2.4 ms** + map snapshot **10-14 ms** ≈ **240 ms**, every phase accounted. The 1157 ms came from a **freshly started instance whose background dataset warm was still running** when the first request arrived - the same instance's second request took **8.5 ms**, and `Zimmer`/`Medtronic` cold were 119/139 ms. Kept: a fresh instance's first request can be ~1 s slower, which is what the warm unit exists for | build 218 ms · dossier 2.4 ms · snapshot 10-14 ms · fresh-instance first request 1158 ms, second 8.5 ms |
| K-16 | **`/download` costs 0.38-0.52 s of real per-device work, and that is proportional, not a defect.** Round 23 measured the exports at 1.3-3.6 s while the search itself was scanning; with the search fixed, a cold device export is **384 ms** (K213506, 3 refs) and **521 ms** (Medtronic, 4 refs), every phase accounted: papers 162-313, failures 114-120, topics 83-85, patents 12, specs 5, trials 4. `field_topics` is 954 ms cold **once per specialty** and self-caches, and round 22's specialty warming already pays it. The exports are not cached per query, and the scrapers walk distinct model names, so caching would not help them - their cost is genuine work on distinct queries | device 384 ms / company-export 521 ms cold · phases account for all of it |
| K-17 | **`PRAGMA integrity_check` on the 3.1 GB store takes about ten minutes**, which is why `backup_reference --check` uses the cheap path instead; the deep check runs only when a copy is taken (weekly). Not a defect, but a constraint the next session must know before adding an integrity check to anything that runs often | `--check` 0.258 s vs deep check ~10 min | `time sqlite3 /srv/medradar/reference_slim.db 'PRAGMA quick_check'` → seconds · `time sqlite3 /srv/medradar/reference_slim.db 'PRAGMA integrity_check'` → minutes · the two are different questions, and only the second one is the ten-minute one |
| K-18 | **Resolved round 30.** A `systemctl restart` issued while a 1.1 MB export was in flight left the unit `deactivating` for **76 s** (journal: 13:24:58 stopping -> 13:26:14 stopped), and the watchdog could not see it: 2-minute checks x 3 failures = a **6 minute** blind spot. Fixed with `TimeoutStopSec=20` + `KillMode=mixed` (measured restart with an export in flight: **3 s**) and a 1-minute watchdog (blind spot **3 min**) | before 76 s downtime, 6 min blind spot · after 3 s restart, 3 min blind spot |
| K-19 | **The 2026-12-03 nightly failed five steps; the next night failed two, and one of those two is not a failure.** Read `nightly.jsonl` on the box 2026-12-05: **34 runs**, 400 rows. The 12-03 run has 35 steps with **5 not ok** (`counts` fail, `failure sweep` skip, `maude scope` fail, `ops doc` warn, `selfcheck` warn) - what round 38 reported, and `done` was present, so the run completed despite them. The **12-04** run has 37 steps with **2 not ok**: `failure sweep` is `ok=False, status=skip, "946 个注册产品码已全部有着落——没有待扫的", counts {swept: 0, pending: 0}` - **nothing left to sweep, recorded as not-ok**, a labelling defect that will be there every quiet night; `selfcheck` is `ok=False, status=warn`. **Round 96 corrected my round-90 claim that the ledger only stores the count**: the step note says `"failed": 3 项失败`, but `/srv/medradar/data/radar/deploy_state.json` carries the names - measured 12-05 05:09, **`failed_names: ["audit evidence", "number census", "preprints numbers"]`** with `total 39, failed 3, skipped 1`. So the information exists; it is in the second file, which is why looking only at the ledger made it look missing. **Round 97 ran those three by hand and then ran the whole check: all three are green now.** `audit_evidence` exits 0 with "审计报告里引用的数与库、与文件一致"; `preprints_audit` exits 0 with "页面上的四个数都能从文件重算出来" (357 / 233 / 0 / 6 / 9 both from the page and recomputed); and the full `selfcheck` on the box reports **total 42, failed 0, skipped 0, unknown 1** - the unknown being K-22. So the 12-04 warning was about data that has since been rebuilt, not about checkers that are broken, and the only entry-level lesson left is that the note stored a count without the names while the names sat one file over. Also: the **2026-12-02** run has 10 steps and **no `done`** (`aborted`, `status 143`) - the only incomplete run in the ledger | `wc -l /srv/medradar/data/radar/nightly.jsonl` · `cat /srv/medradar/data/radar/deploy_state.json` |
| K-20 | **Resolved round 39: the operator's checker was being rate limited by the site.** `selfcheck` reported `export parity [paper] 导出返回 429` - round 23's per-client budget saw a sweep of 36 exports from loopback as one greedy client. Fixed with an explicit `x-medradar-selfcheck` header that exempts the caller (`client_key` returns None), instead of shuffling forwarded addresses, which would have hidden it | before: 429 mid-sweep · after: `核对了 6 份导出` |
| K-21 | **Four minutes of 500s on /trials and /paper (2026-12-04 20:59-21:04) - root cause not established.** The store was written at 20:58 while the service held it open; from 20:59:40 every page needing a **new** connection failed with `sqlite3.OperationalError: unable to open database file`. Ruled out: schema version (3 == 3), file ownership and write access as the service user (a probe wrote successfully), file descriptors (9 open, soft limit 1024), disk (5.7 GB free), lock contention (the error is not `database is locked`). A restart cleared it and the pages have answered 200 since. **Mitigation shipped**: the cached connection is dropped and the open retried once on that exact error, with a counter (`_OPEN_RETRIES`) so a recurrence leaves a trail. If it returns, capture `fuser -v` on the store and the writer's journal before restarting | 20:59:40-21:04 · /trials 500 · /paper 500 · restart cleared |
| K-22 | **The tests digest never converges on the deployment - cause unknown.** Round 54 added `DEPLOY_TESTS_SHA` so `check sensitivity` could prove the suite belongs to the code. Measured, in order: (1) per-file sha256 of sampled files **match** between pack and box, and both report 167 files / 104 `.py`; (2) 211 `.pyc` travelled in the archive - a real defect, fixed, digest still differed; (3) `tests_digest` normalisation differed between `.` and an absolute root - fixed (`f5c95ddb` both ways locally), digest still differed on the box (`f5c95ddb` vs `6fc72bab`). The check therefore still answers 「说不了」 rather than claiming stale tests, which the evidence does not support. Rounds 55–56 closed the remaining probes: the file **sets are identical** (167 each, nothing one-sided), **every same-named file has an identical sha256**, and rebuilding the tool's own serialisation by hand on the box reproduces its digest exactly (`34c8b67e`) while the pack's receipt said `157cb63f`. The mechanism was therefore **removed** (round 55) rather than shipped broken; `check sensitivity` is back to one honest refusal that names this issue. Remaining hypothesis, not yet probed: the receipt is produced in the **packing** environment (Windows) and compared in the **deployment** environment (Linux) — if anything in the walk depends on the host (e.g. case folding on a case-insensitive filesystem, or a differing `Path.resolve()` for a symlinked root), the two will disagree with identical bytes. Probe: emit the tool's serialised **lines** (not just the digest) on both sides and diff them directly | pack `f5c95ddb…` · box `6fc72bab…` · 167 files both |
| K-23 | **Three data sources have been failing for weeks and nothing surfaced it.** Measured 2026-12-05 from the health probe's state: `openalex` **2,296** consecutive failures (never succeeded), `openfda_maude` **572** (never; the bulk load is the only data), `draeger_official` **561** (last success 2026-11-19). The probe recorded all three and its own note reads `notification_channel: "none configured - failures are recorded here and in the journal"`; the unit had failed **1,236 times in three days** and the self-check never looked. Round 60 added `source freshness` so a **new** breakage fails the gate and a long-standing one is listed with its reason. What each needs: `openalex` an API key (or a different route), `openfda_maude` an unblocked live sweep, `draeger_official` a look at the vendor page. Until then the pages must keep saying these feeds are stale | probe state `/var/lib/medradar-radar-health/last.json` · 9 healthy sources |
| K-24 | **`test_activation_is_deferred_under_memory_pressure_and_retried` is flaky under full-suite load.** Round 66 measured it: failed once in a 2,353-test run, then passed alone (1.05 s) and passed in the next full run. It is a memory-pressure test, so the full-suite working set is part of its input - the test asserts on a condition the machine may be in. Not fixed, because the honest fixes are a fake memory probe (which would stop it testing what it names) or a longer budget (which hides the flakiness). Recorded instead of retried-until-green: a gate that needs three attempts is not a gate | `tests/data_pipeline/test_data003_reliability.py` |
| K-25 | **Google Patents blocks this machine (503), so six of eight patent denominators cannot be recorded.** Measured across four consecutive rounds (rounds 71, 74, 78, 81): every `--probe` and every fetch returns `TransientHttpError: 503 Service Unavailable` for `Ethicon`, `Biosense Webster`, `DePuy Synthes`, `Johnson & Johnson`, `Medtronic`, `Medtronic Vascular`, `Covidien`. The two that did land (`Boston Scientific` 125,037 · `Boston Scientific Scimed` 93,407) were recorded 2026-12-05 and are dated on the page. Consequence: 美敦力 and 强生 patent blocks say 「自报总数未记下，给不出比例」 instead of a share, and the two 波科 denominators are stale by design. **Needs a resource I cannot provide**: an EPO OPS key (the durable source, `tools/ops_patents.py`) or an egress IP the source does not throttle. The page now carries the date per row and the 503 note, so the gap is visible rather than implied. | blocked on founder (EPO OPS key / different egress) `grep -n "K-25" KNOWN_ISSUES.md` |
| K-40 | **Not a four-minute incident that a restart cleared - it has been firing continuously since, tens of thousands of times.** The entry said the store was written at 20:58 while the service held it open, pages failed from 20:59:40, a restart cleared it, and "the pages have answered 200 since". Measured on the box 2026-12-05 13:20: the mitigation's own trail says otherwise - **`打开参考库失败后重试一次` appears 15,247 times**, `sqlite3.OperationalError: unable to open database file` **626 times**, and Caddy's access log holds **417 5xx**, every hour from 02:00 through 13:00. The retry count by hour: 12-04 21:00 **188**, 22:00 **2,068**; 12-05 00:00 **2,419**, 01:00 **3,441** (peak), 02:00 906, 03:00 1,243, 04:00 2,188, 05:00 671, 06:00 289, 07:00 688, 08:00 29, 09:00 174, 10:00 793. **So the retry works - pages answer 200 - and the underlying failure never stopped**: the counter was the honest part and nobody read it, because it only goes to the journal and never to `/ops` or `/api/health`. That is the defect worth fixing first, and it is the same shape as K-23: invisible because it was logged rather than surfaced | `journalctl -u medradar-radar-web \| grep -c "打开参考库失败后重试一次"` (15,247) · `journalctl -u medradar-radar-web \| grep -c "unable to open database file"` (626) |
| K-43 | `/ops` is **3.13 s cold, 0.002 s warm** - measured 2026-12-05 on the box, 12 sequential requests: the first 3.127 s, the other eleven 0.0019-0.0030 s. It is not the 4-14 s intermittent the entry described (that was 2026-12-01 on a cold page cache, when it read 4.86 s cold / 0.91 s warm); what remains is an ordinary cold build, which is disk, not a query. **And it is watched now**: `/ops` is in `warm_pages.DEFAULT_PAGES` and `warm_pages --check` passes against a 2.5 s budget (`exit 0`). One caveat the check itself prints: `--check` re-measures once, and `company-medtronic` took **4.75 s** on the first attempt before landing inside budget on the second - so a cold page still exceeds 2.5 s and the retry is what makes the gate green. Watching the second attempt is not the same as watching the first reader, who gets the cold one | re-run: `for i in $(seq 1 12); do curl -sS -o /dev/null -w "%{time_total}\n" http://127.0.0.1:8791/ops; done` |
| K-44 | **`openalex` fails 2,296 times because paging needs a key and its checkpoint holds a page-2 cursor.** Measured 2026-12-05: `cursor=*` on `/works` answers **200** (9,315 works, 200 returned, cost $0.001); the cursor stored in `sync_checkpoint` answers **401 `{"error":"API key required for cursor paging","message":"Paging past the first page with cursor= needs a free API key."}`**. So the source is not blocked - its **first page is free** and only deep paging is gated. The adapter resumes from the stored page-2 cursor, gets 401 every time, and `scheduler.py:213` then parks it for 24 h as non-retryable, so the counter sits frozen at 2,296 (verified: two reads 20 s apart, identical). Same shape as K-25's sibling in MAUDE: a cursor stranded outside the wall. **Round 62 implemented the second route; the first is still open.** The window is now **one day** per scope, so `PAGE_SIZE` covers it and paging never starts: 8 queries x 91 days = **728 scopes**, ~73 s at 10 req/s. Measured on one day, all eight queries: **7 complete**, and `imaging_guidance` holds **287** against a page of 200 - OpenAlex filters on dates only, so that one cannot be split further without a key, and `Page.note` now says `TRUNCATED - the source holds 287, this page returned 200` instead of recording 200 and no failure. Before this, a 90-day window (4,721-8,997 works) was collected as 200 works, **4.2% of what it claimed**. Still open: a free key would let `imaging_guidance` complete, and `POST /api-keys {"email": …}` needs a contact address the host does not have | `python -m pytest tests -k openalex -q` (green) · the 401 path is unchanged when a window is wider than a page · `python -m medradar.radar.cli run --source openalex --limit 200 --max-requests 4 --no-ai` |
| K-28 | **`test_activation_is_deferred_under_memory_pressure_and_retried` is flaky under full-suite load, and now says why when it fails.** Round 66 measured it: failed once in a 2,353-test run, then passed alone (1.05 s) and passed in the next full run. Round 76 checked three things: it passes alone three times, it has its own `tests/data_pipeline/conftest.py` (and there is no `tests/conftest.py`, so round 75's product-client fixture cannot reach it), and its `wait_for_reload(60)` deadline stays at 60 s. The two fixes that would make it reliable - a fake memory guard or a longer budget - both stop it testing what it names, so the **diagnosis** was fixed instead: the assertion now carries `holder.reload_status()` at the deadline, so the next failure distinguishes `deferred` (the fake guard outlived the undo) from `error` (the background thread died) from `pending`/`checking` (the machine was slow). Still flaky by design - a gate that needs three attempts is not a gate | `python -m pytest tests/data_pipeline/test_data003_reliability.py -q` (passes alone; the flake needs full-suite load) |

## P2

| # | Issue | Evidence |
| --- | --- | --- |
| K-7 | `/radar` is 5.1 s cold, 0.01 s warm | only page without a cache warm-up | `for i in 1 2 3; do curl -sS -o /dev/null -w '%{time_total}\n' http://127.0.0.1:8791/radar; sleep 1; done` → first number large, the rest ~0.01 · the warm-up list is `_PAGE_ROUTES` in `pages.py`, and `/radar` is not in it |
| K-41 | **Resolved: the two digests differ because the two `tests/` directories are different code, and the arithmetic closes exactly.** Ran round 88's own probe - emit the serialised lines instead of comparing digests - 2026-12-05. Measured: the **worktree has 186 files**, digest `2f555893`; the **deployment has 167**, digest `dbdbf417`; `167 + 19 = 186`; and `git log --diff-filter=A --name-only 2bea38f1..HEAD -- tests` lists **exactly 19 files** this branch added. So the deployment is the 2026-11-23 release and does not contain the tests written since - which is what a release is. **The earlier rounds were right that every same-named file matched and every per-file hash agreed; those observations were also never going to converge**, because they compared `sha256` over a different set of inputs. The normalisation work was still worth doing and still holds: four root forms (`REL`, `REL/`, `REL/tests/..`, absolute) give one digest on the box and one on the worktree, so the root is no longer a variable. Note the tool takes the **repo root** and appends `tests` itself - `--root tests` correctly reports no directory, which cost a measurement here. `check sensitivity` keeps answering 「说不了」, and that remains the honest verdict: a deployment cannot prove a suite it does not have | `python tools/tests_digest.py --root .` (worktree, 186 files, `2f555893`) · same on the box (167, `dbdbf417`) · `git log --diff-filter=A --name-only 2bea38f1..HEAD -- tests · wc -l` (19) |
| K-42 | **The health probe exited 1 on every run for a retired file, and the three "failing sources" were not the reason.** Round 80 traced it end to end on the box, 2026-12-05. `medradar-radar-health.service`: **278 `status=1/FAILURE` in 24 hours**, one per five-minute timer, each one with a complete JSON body written first. The verdict was UNHEALTHY because `radar_health.py` reaches `overall = "UNHEALTHY"` when **any availability check is not `ok`** - and `spa_index` tested `os.path.isfile(<web-dir>/index.html)`. The SPA was retired and that file no longer exists; `/` answers 200 without it. So a product decision read as an outage, 278 times a day, and systemd recorded the unit as `failed`. The three dead sources were only ever `WARN` (MAJOR) -> `DEGRADED`, and `ledger_writable: UNKNOWN` (read-only by design) never reached the verdict either. **Fixed in this round**: when `index.html` is absent the check now asks `/` and passes if the site answers, keeping the id so the history stays comparable. Also recorded: the probe's defaults are port **8792** and `/healthz`, so running it by hand without the unit's arguments produces a second, unrelated failure - which cost a measurement here. The three sources themselves still need a deploy: see K-25 (openalex), the stranded-cursor fix (openfda_maude), and K-5-style refusal handling (draeger) | `journalctl -u medradar-radar-health --since -24h · grep -c "status=1/FAILURE"` (was 278) · `curl -sS -o /dev/null -w "%{http_code}" http://127.0.0.1:8791/healthz` |
| K-8 | **Resolved by observation: the nightly has now completed a full run, and `code_stats` is its output.** Measured on the box 2026-12-05. `medradar-preprint` (the 04:20 nightly) started **12-05 04:32:43 CST** and exited successfully at **05:09:31 CST** - 37 minutes, well inside the hour that killed the 12-03 attempt (`status=143`, `Failed with result timeout`). The table it produces is current: `code_stats` holds **5,229 rows** with `MIN(built_at) = MAX(built_at) = 2026-12-04T20:33:31Z`, which is **04:33:31 CST** - 48 seconds after the run started. So the sentence "rebuilt by hand or by the nightly" is now just "by the nightly", and the entry's own caveat ("the nightly has not completed a full run yet") stopped being true on 2026-12-05 | `SELECT COUNT(*), MAX(built_at) FROM code_stats` · `systemctl show medradar-preprint -p Result -p ExecMainStartTimestamp -p ExecMainExitTimestamp` |
| K-26 | **Re-measured 2026-12-05: the homepage from the second box is 17 ms median, 38 ms p95, 0/20 over 1 s** - against 0.965 / 4.623 / 8-of-20 the same entry recorded hours earlier. The page did not get fixed and the network did not change; **`graph.db` stopped being written**. Its mtime was 122.7 minutes old at measurement and the scheduler had run cycles 1797 and 1798 as `IDLE new=0 updated=0`, so the snapshot cache never invalidated and every request hit a warm read. Confirmed not a CDN: DNS resolves straight to the box at 170.106.142.49, the only proxy is `via: 1.1 Caddy` on the host, and `cache-control: no-store` with a real 19,670-byte GET each time. **So K-26 and K-24 are one mechanism seen from two places**: a graph write invalidates the precomputed tables, and whoever arrives next pays the rebuild - 3.1 s on `/ops` from the box, 4.6 s on the homepage from Nanjing. The entry was right that "the page is fast, the round trip is not"; the useful correction is that the round trip is only slow *after a write*, and a quiet corpus hides it | re-run from the second box: 20 GETs, 1 s apart, then check `stat -c %Y graph.db` against the wall clock |
| K-27 | **Fixed round 75.** Four product tests could not run alone; the first request after `create_app` was told **503 `dataset_warming`** while the app's own `DatasetHolder` built in a background thread, so `test_events_page_size_bounds`, `test_brief_explain_and_exports_api`, `test_coverage_reports_audit_and_manifest` and all of `test_device_model.py` failed with `assert 503 == 400` in isolation and passed in the suite only because something earlier had already waited the build out - the exit 0 was evidence of ordering, not correctness. The `client` fixture in `tests/product/conftest.py` now waits on `app.state.holder.loading()` with a 180 s deadline before yielding; if the build does not finish, the tests see the real 503 rather than an opaque fixture failure. The `dataset` fixture does not help here and never did - it loads a Dataset for the tests to inspect, while the app has a separate holder with a separate build. Verified: all four pass run alone, and the full suite still exits 0 | `python -m pytest tests/product/test_api.py::test_events_page_size_bounds -q` (was: 503) |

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
| K-45 | **The second box (`119.45.119.164`, 2 vCPU / 1.9 GB / 42 GB free) can hold an offsite copy of the *small* state but not of the databases: its SSH path to and from `tc` measures ~15 KB/s.** Measured 2026-12-05, three ways (`tc` push 20 MB: 1442 s = **14 KB/s**; laptop push 10 MB: 241 s = **41 KB/s**, that is the home uplink; `tc2` pull 20 MB: 3.8 s = 4888 KB/s **but the file was in page cache** - a real 30 s window during a live transfer grew 512 KB = **17 KB/s**). Its inbound from a Tencent mirror is **157 MB/s**, so the box is not the problem, the point-to-point route is. What is done: a pull-mode job (`tools/ops/offsite_pull_backup.sh`, direction matters - push is 300x slower) copies the six irreplaceable small files (5.4 MB, sha256 verified) and a gzip'd radar snapshot (670 MB -> **150 MB**, 4.5x) is pulled in the background. What is not done: the 2.89 GB reference backup would take **~57 h** on this link | small state 5.4 MB offsite · radar 150 MB in flight · reference not shippable over 15 KB/s `grep -n "K-45" KNOWN_ISSUES.md` |
| K-46 | **One nightly field failure turns `night verdict` red, because a field is judged by exit status alone.** `papers:Obstetrics/Gynecology` failed on the 2026-12-05T20:20 run. `deploy/preprint_nightly.sh` marks a field `fail` when `tools/fulltext.py --source europepmc` exits non-zero, and `tools/selfcheck.py`'s `night verdict` then reports FAIL for the whole night (measured round 123: 46 checks, 1 fail, 5 说不了). The same run's `failure sweep: skip` and `selfcheck: warn` are expected (K-23). Recovery: the field returns to `ok` next run, or empty results are declared `ok` with a stated reason. Read it: `grep -c '"ok": false' /srv/medradar/data/radar/nightly.jsonl` and `python /srv/medradar/radar/releases/intel-v4-202611231850/tools/selfcheck.py --json | grep -o 'night verdict[^}]*'`. **Round 127 measured it**: the night did run (ledger `2026-12-05T20:20Z` = 2026-12-06 04:20 CST), 41 steps, `done` present; this is the only non-ok step besides the self-referential `selfcheck`. Re-running the same command today exits **0** and records a pass, so the failure was an upstream miss. The red is therefore correct and clears on the next 04:20 run; **the defect worth fixing is the missing retry in that step**, because one upstream miss currently costs a whole night's verdict. Rejected repair, recorded: teaching `night_verdict` to call a step 'recovered' when a later run recorded it ok - that also hides a step failing now, and this case needs no bypass. |
| K-47 | **`https://medradar.icu/` returned 502 three times in one round, and 20 of 20 requests succeeded when idle.** Each 502 landed either inside a deploy restart window or immediately after a 285-second `selfcheck`; in both cases `curl http://127.0.0.1:8791/` answered 200 at the same moment, so the app was alive and the front proxy (caddy -> 8791) gave up waiting. Measured 2026-12-06: 10 public + 10 loopback requests, all 200, load 1.46. Not an outage; a proxy timeout under load. Read it: `curl -s -o /dev/null -w '%{http_code}
| K-48 | **`gen_tool_index.py` counts `__pycache__` as a tool package, so a local `--check` disagrees with CI depending on whether tests have run on that machine.** Measured round 128: the only diff between a local generation and the committed file was the line `- \`__pycache__/\``. The one-line exclusion (`p.name != "__pycache__"`) was written, then **reverted** because `tools/governance/gen_tool_index.py` is a protected governance path and changing it needs an RC-nnnn record with an approved decision id - which is the founder's signature, not mine. Until then: generate the index in a clean clone (`tools/ops/sync_generated.sh`), and expect the local `--check` to differ after a test run. Read it: `python tools/governance/gen_tool_index.py --stdout | grep -c __pycache__`. |
| K-51 | **`UdiReference.conn` opens the 3.7 GB store read-**write** with `timeout=300.0`, so a page that needs a new connection waits up to five minutes for the collection run's write lock and then reports `unable to open database file`.** Measured 2026-12-07 12:37 on production: **292 retries in one process**, `/groups` answering 500 in 172 bytes, `/` timing out at 180 s, swap at 1,333 MB. Ruled out first, with numbers: 9 fd of a 1,024 limit, `file-nr` 1,632 with no system cap, file `medradar:medradar` and process uid 996, 14 GB free and inodes at 17%, and a manual `mode=ro` open by the same user reading 5,258,159 rows. The round-45 note in `reference.py` records the same failure and says 「Until the cause is known」 - this is the cause. **Root cause found in round 417, and it was not this: `ProtectSystem=strict` made `/srv/medradar` read-only inside the unit's namespace, and a WAL-mode store needs write access to `-shm` even for a read. Confirmed with `nsenter -t <pid> -m -- touch /srv/medradar/.wtest2` → `Read-only file system`. Fixed by `journal_mode=delete` plus `ReadWritePaths=/srv/medradar/reference_slim.db`; four of the five pages returned. **The three attempts below were all on the wrong subject.** Three measured attempts, each reverted whole: (1) opening `conn` read-only broke `write_udi_rows`, because the same class is used by the builders; (2) adding a `writer` property, whose insertion point landed inside a `for` block (`IndentationError`); (3) the `writer` property done correctly, which then hung because `close()` released only `_conn` and left the write lock held - one test went from 0.97 s to over 90 s - and after that was fixed, **55 tests failed because they write through `conn` directly**. Measured: **70 such writes across nine test files**, 44 of them in `test_radar_intel_sources.py`. **That is the real boundary**: moving the reader to `mode=ro` requires moving seventy test writes to `writer` as well, which is a larger change than a single round can carry honestly, and the founder's rule is to stop after three failures and hand over the decision. The design is in `LEARNINGS.md`: `conn` becomes `mode=ro` in the steady state and a separate `writer` property serves `write_parsed` / `write_udi_rows` / `record_assignee_resolution`. | `curl -m 180 http://127.0.0.1:8791/groups`; count `journalctl -u medradar-radar-web --since "-5 min" \| grep -c 重试`; then read `medradar/radar/reference.py` line \~272. | **2026-12-09 复测，未复现，但没走对路径**：`tools/probe_healthz.py --seconds 90 --interval 0.2 --slow 1.0` 跑在生产上，中途 `systemctl start medradar-map.service`，得到 `samples=450 catches=0 worst=0.04s` —— 90 秒里 0 次超过 1 秒的停顿。**但这不支持「已修」**：我触发的是独立的 `medradar-map.service` 进程，而这一条说的是 web 进程内 `SNAPSHOT_CACHE_TTL_SECONDS=600` 到期后的快照重建，那是另一条路径。要真正重判，需要等一次自然到期（10 分钟窗口）或用 `--seconds 700` 覆盖一个完整 TTL，本轮没做。按这一条自己写的读法，现在只能说「90 秒内没抓到，且抓到的是另一条路径的现场」。 **2026-12-09 决定性复测：700 秒覆盖一个完整 TTL，`samples=3498 catches=51 worst=0.31s`。**这一轮把上一轮「路径不对」的缺口补上了：探测窗口 700 秒 > `SNAPSHOT_CACHE_TTL_SECONDS=600`，所以中间必然发生一次快照到期重建，而**最差的一次响应是 0.31 秒**。51 次 CATCH 全部不是冻结——50 次是 `Connection refused`、1 次是 `Connection reset by peer`，时间戳集中在 23:40 / 23:42 / 23:43，那是本轮部署重启 web 的三个窗口，`elapsed` 都是 0.00–0.03 秒。`py-spy` 不可用（`FileNotFoundError`），所以抓不到栈，但这一条要验证的是「事件循环是否被冻住」，样本时间已经够了。代码上的原因在 round 136：`_build_in_subprocess` 把重建移出 web 进程，父进程只 `process.wait(timeout=_BUILD_WAIT_SECONDS=5.0)`，超了抛 `SnapshotBuilding` 让调用方回 503。**按这一条自己写的读法，现在应当重判为已修**；它保留在这里是因为 5 秒的同步等待仍在请求路径上，只是从 13 秒降到 5 秒上限。
| K-52 | **`/groups` fails intermittently - 500 or a 45 s timeout - while every other page answers, and three diagnoses in a row were wrong.** Measured 2026-12-07 14:09-14:30, one probe every 20 s after a restart: `200 · 0.44s`, `200 · 0.69s`, `000 · 45s`, `000 · 45s`, `200 · 13.2s`, `200 · 29.6s`, `200 · 0.13s`, `200 · 0.03s`, `200 · 5.95s`, `200 · 0.88s`, `200 · 0.79s`, `000 · 45s ×3`. At the same moment `/areas` answered in **0.005 s** and `/daily` in 0.009 s, so it is not uniform disk pressure. **Wrong diagnosis 1 - writer lock contention (K-51):** during the whole probe `fuser` reported **nobody** holding the store and its mtime delta was **0**, yet `/groups` still 500'd. **Wrong diagnosis 2 - page-cache pressure:** true but not the cause - measured with `mincore`, only **0.6 % of the 3.48 GB store was resident** (0.02 GB of 3.48 GB), so every scan reads from disk; but adding a 4 GB swap file and `vm.swappiness=100` moved residency only to **2.6 %** (0.09 GB) and `/groups` kept failing. Reverted the sysctl; the extra swap stays (harmless headroom). **Wrong diagnosis 3 - the read-write open:** three attempts to change `_open_connection` were reverted (see K-51); 70 test writes go through `conn` directly. **Not fixed. Handed over** per the founder's three-failures rule. What is still unknown: why one page fails while its neighbours answer from the same store in single-digit milliseconds. | `for i in $(seq 1 15); do curl -sS -o /dev/null -w "%{http_code} %{time_total}\n" -m 45 http://127.0.0.1:8791/groups; sleep 20; done` alongside the same loop on `/areas`. |
| K-53 | **`/groups` hangs indefinitely - 120 s, 0 bytes, no traceback - while its own computations measure 8.7 s and the other four pages answer in 0.05 s.** Measured 2026-12-07 15:0x on production, direct on `:8791` and through Caddy, both: `curl -m 120` → `000 · 120.0 s · 0 bytes`, exit 28. The parts that *do* finish, in one process against the same store: `reference.conn` 0.000 s, `_entities ×10` 0.228 s, `summary ×10` (cold) **6.454 s**, `product_codes ×10` **2.045 s**, `overlap` 0.003 s. `overlap_depth.json` does **not** exist, and the code path for an absent snapshot is `if snapshot_path.is_file():` - it skips. So the hang is somewhere this round did not reach, and **five attempts to explain `/groups` have been wrong**: writer-lock contention, page-cache pressure, the read-write open, the schema-migration branch, and file-system sandboxing (the last one was real and is fixed - see below - but did not fix this page). **The cause was then caught with a `py-spy dump`** (round 418), and it is in the thread list rather than in any of the five theories: **two AnyIO worker threads at the same line at once** - `product_codes (groups_chart.py:128)` twice. The page's own `single_flight` guards the HTML, not `product_codes`, so N concurrent readers each walked past the empty cache, each ran the ten `product_codes` queries (measured cold: 2.045 s), and all of them serialised on the store's single shared SQLite connection. One reader alone is ~9 s; ten queued behind each other is the 120 s timeout. **The lock was then built, tested and deployed - and it did not help.** `_CODES_LOCK` is in `groups_chart.py` (3382 tests green, deployed as `068b49e3`), and `/groups` still answered `000 · 60 s` on four consecutive probes afterwards. **That result corrects the reading of the stack**: the two threads were a symptom, not the cause. A lock serialises them, so the second one waits - but **the first one never finishes either**, which means the single-request path itself does not complete in the server, while the same call measured 2.045 s for ten groups in a standalone process against the same store. The difference between those two environments is the one thing not yet measured. **The lock is kept** (it is harmless and removes duplicate work) but it is not the fix, and the page is still broken. That is the seventh failed attempt on `/groups`. | First ask **where the server and a standalone process differ**: the same three calls total 8.7 s in a process outside the unit and never return inside it. `check_same_thread` is at its default `True` in `reference.py:289`, and three hours of logs contain **zero** `ProgrammingError`, so something in the unit makes one connection usable from many threads - find that before guessing again. Then `py-spy dump --pid $(pgrep -f "medradar.product.web.*8791")` with a request in flight. |
| K-54 | **`/groups` and the watchdog are in a death spiral, and probing the page is what starts it.** Measured 2026-12-07: `/medradar_watchdog.sh` polls `/healthz` every 60 s and restarts the web service after **6** consecutive failures (`MEDRADAR_WATCHDOG_LIMIT` is 6 in `/usr/local/sbin/`, not the 3 in its own header). Log: `healthz failed 2/6`, `3/6`, `4/6`, `5/6` between 15:57 and 16:00, then `Stopping → Stopped → Starting` at 16:00:54. Six restarts in two hours. **The chain**: a `/groups` request holds AnyIO worker threads for tens of seconds → `/healthz` cannot get a thread and fails → the watchdog counts to six → it restarts the service → the `/groups` render is killed mid-flight, which is why it answered `000 · 60 s` and never a traceback. Every one of those steps was measured; none of the seven theories before it was. **Proof that the probing is the trigger**: left completely alone for **305 s**, the same process (`pid 893041`) stayed up with `healthz=200` and `fails=0` on all ten samples, and `Stopping` occurred **0** times. **Not a defect in `/groups` alone - `/groups` is an orphan route that no page links to** (verified: `/`, `/daily`, `/areas`, `/voices`, `/intel`, `/compare` each contain the string `/groups` **0** times). | `journalctl -t medradar-watchdog --since "-2 hours" \| grep -E "failed|restarting"`, then the same loop without touching `/groups` for five minutes. |
| K-55 | **The web process reads the store continuously - measured **25 MB/s sustained, 10,023 MB in 8 min 38 s** - which puts the box at 86 % iowait and 0 % idle, and then every page times out.** Found 2026-12-08 05:40 after an eleven-hour gap, with all five pages answering `000 · 40 s`. **What it is not**, each ruled out by measurement: the `medradar-intel-pipeline` was `idle: sleeping 1800s` from 05:16 and consumed 36.5 s of CPU in total; stopping **all six** `medradar-*.timer` units changed the read rate from 408 MB/20 s to **488 MB/20 s**, so no scheduled job is doing it; only **4** `/api/radar/technology-map` 503s appeared in 30 minutes, so the rebuild is not looping either. **What it is**: `py-spy dump` names two C-level blocked threads - `dataset-warm` in `_GzipReader.read (gzip.py:550)` and `medradar-view-build` in `_snapshot_disk_load (medradar/tkg/query.py:135)`, called from `TechnologyGraph._cut (graph.py:577)`. The process holds six descriptors on the 3,565 MB store plus a **231 MB** `.graph.snapshot.v1.now__now.pickle`; 231 MB at 25 MB/s is one full reload about every nine seconds. **The watchdog does not rescue it, by design**: `medradar_watchdog.sh` skips counting when `load1 > 3.0` and logs 「contention, not a wedge」 - correct for CPU contention, wrong here, because the load is the web process's own I/O. That rule is round 133's and was not changed. **Restart clears it** (iowait 86 % → 17 %), and it returns within minutes. **Round 427 refined the mechanism and it is not a loop.** Three more measurements removed the remaining candidates: `SNAPSHOT_CACHE_TTL_SECONDS` is **600** and `graph.db`'s mtime has not moved since 03:53:09, so the cache key `(path, identity, known, valid)` is stable and the snapshot cache is not churning; the site received **13 requests in 3 minutes**, so no request pattern explains 18-25 MB/s; and the process had been alive only **3 min 16 s** when the rate was measured again, still at 18 MB/s. So the reads are **startup cost, not a steady loop**: each process start makes those two threads read on the order of 10 GB, the box takes minutes to do it at 47-86 % iowait, and the process is restarted before the warm ever finishes - so the site is unusable during each window and never reaches a calm state. **Round 429 closed the chain, and it is capacity rather than any one page.** Four more measurements, in order: removing `techmap` from the warm list (deployed `6065e88f`) did **not** stop the reads - 740 MB → 2,114 MB in 90 s afterwards; the reader was then caught again, this time an **`AnyIO worker thread`** in `Queue.task_done`, i.e. a request that had just finished, **190 MB in 15 s**; the request volume is **~110 in 15 minutes** (13 `/company`, 10 `/healthz`, 8 `/`, 6 `/areas`, 4 `/download`), far too few to explain 15 MB/s by themselves; and `mincore` now reports **0.56 GB of 3.48 GB resident (16.0 %)** - up from 0.6 % but still leaving 2.9 GB to read on every scan. Direct measurement of the aggregates against the store: `/areas` **6.87 s**, `/company BIOMET` 0.20 s, `/ops` 0.38 s. **So the arithmetic is:** each aggregate reads hundreds of MB because 84 % of the store is not in memory; a hundred such requests in fifteen minutes is ten gigabytes of reads; ten gigabytes of reads on this disk is 47-86 % iowait; iowait makes `healthz` fail; and the watchdog declines to act because `load1 > 3.0` reads as contention. **No single page, timer or thread is at fault** - the box cannot hold a 3.48 GB store and serve aggregates over it. **Round 430 ruled out a slow page, which was the last remaining hypothesis.** `/areas` answers `000 · 60 s` over HTTP while every one of its parts measures sub-second in-process against the same store: `specialty.read` **0.001 s**, `paper_passes.by_specialty` **0.003 s**, `recent_any` **0.006 s**, `field_trends` **0.005 s**, `field_trends_status` **0.001 s**, `recency_by_specialty` **0.177 s** - about **0.19 s** in total. Two attempts to blame the code were measured and rejected: `UPPER(j.value)` in the `BY_SPECIALTY` join costs **28.801 s vs 25.929 s without it** (10 %, not the cause), and the read-write open costs **0.416 s vs 0.052 s read-only** while `fuser` shows nobody holding the file. Its result tables already exist and are tiny: `specialty_stats` **21 rows**, `specialty_company` **1,007 rows**. So the same page is 0.19 s of work and a 60 s timeout in the same minute, and the difference is the I/O storm described above - 84 % of a 3.48 GB store not resident, iowait 47-86 %, and any query that touches an uncached page waits behind everything else. `/sources` and `/map` answer in **0.02 s and 0.05 s** because their working sets are small and already in memory. **Not fixed. Handed over.** One honest option remains, and it is the capacity one: give the box enough memory that the store stays resident, or move the heavy aggregates behind a precomputed table the way `code_stats` already does for product codes. | `p=$(pgrep -f "medradar.product.web.*8791"); awk "/^read_bytes/{print $2}" /proc/$p/io` twice, 20 s apart; then `py-spy dump --pid $p`. |
| K-56 | **The "6-7 s first request after a restart" was never a page cost; it is app boot, and a reader never sees it.** Three rounds (445, 449, 450b) went into caching the front page's masthead because a restart was followed by a 6.81 s first request. The cache was built, warmed at start-up, and the number did not move. **Measured 2026-12-08 to find out why:** polling `/healthz` until the port answers takes **0.5 s**, and the `/` request at that moment costs **0.0599 s** (second: 0.0053 s). Every component measured separately is also fast - `_landing_freshness` 0.011 s, `_landing_intel` 0.005 s, `_landing_daily` 0.007 s, `_landing_literature` 0.026 s, `_counts` heaviest query 0.215 s warm / 2.07 s cold. The 6.8 s only appears when `curl /` is issued 1 s after `systemctl restart`, i.e. while the interpreter is still importing and building the app - and the visible effect for a real reader confirms it: **public requests during a restart return `502` in 0.08-0.10 s until the port binds, then `200`.** Measured precisely 2026-12-08 with sub-second polling: **port answers at 2.61 s, Caddy returns 200 at 3.24 s** - a reader-visible gap of about **3.2 s** - and import time is only 17 ms of it (`-X importtime`: `medradar.product.web` cumulative 17,226 us). The rest is systemd stop/start plus `create_app` binding ~265 routes. Caddy does not hold a request open for a booting backend, so nobody waits 6.8 s. **The deploy's own latency probe is the only thing that measures that window**, which is why it kept reporting it. **Consequence for the cache work:** `_COUNTS_TTL` (round 445) and the start-up warm-up (rounds 449-450b) are still correct and keep the steady-state page at 0.003-0.01 s, but they were built for a number that was about something else. Kept, not reverted - they cost one thread and one dict. | `systemctl restart medradar-radar-web &` then `curl -w "%{http_code}|%{time_total}" https://medradar.icu/` once a second; and poll `/healthz` before timing `/`. |
| K-57 | **`test_a_second_run_with_no_changes_reports_no_change_and_writes_nothing_new` fails only inside the full suite, and nobody has found which neighbour does it.** Measured 2026-12-08: **one failure in two full runs** (3577 passed / 1 failed, then 3578 passed on the identical tree), and **8 of 8 green** running `tests/test_radar_pipeline.py` alone, plus green when run as a single node. The fixture is function-scoped with `tmp_path` (`@pytest.fixture() def ledger(tmp_path)`) and `_record` carries no clock-dependent field - `published_at="2026-01-01"`, fixed title and payload - so neither the isolation nor the data is the obvious cause. **Where it is stuck:** the suite takes **390 s**, so bisecting by hand costs a rebuild per probe. What would settle it in one run: `python -m pytest tests -p no:cacheprovider --sw -x` to record the failing order, or `pip install pytest-randomly` and re-run with a fixed seed until the order reproduces. Until then CI can go red once in ~2 runs for a reason that is not in the code under test. **Why it is written down rather than quietly retried:** the project rule is that 「查不出就说查不出并说清卡在哪」, and a flake that is retried until green is a number about the wrong subject. | `python -m pytest tests -p no:cacheprovider 2>&1 | tail -2` twice on the same tree; `1..8 | % { python -m pytest tests/test_radar_pipeline.py --no-header | select -last 1 }` | **Round 458 update:** fixed at the source. 	axonomy.load_taxonomy is a process-wide lru_cache whose clear_cache() was called by nobody across ~70 call sites in 18 test files; 	ests/conftest.py now clears it (and the masthead cache) after every test. Measured after: **two consecutive full runs, 3582 passed / 0 failed** each, against 1-in-2 before. **Round 463 update: the taxonomy cache was not the cause.** It failed again once in two full runs after 	ests/conftest.py began clearing that cache every test (3604 passed / 1 failed, then 3605 / 0). The conftest change is kept - a process-wide cache with no invalidation is wrong on its own terms - but the flake is still open and the bisect suggestion above still stands. **Round 490: resolved, and it was neither a flake nor the cache.** start_run built the run id as source:microseconds:pid; microsecond resolution is a property of the clock, not a guarantee, so two runs inside one tick collided on the primary key and died with sqlite3.IntegrityError. Reproduced in one process by running the pipeline twice in a loop: **attempt 4 of 30 failed**. With a process-wide counter appended: **30 of 30 pass**, suite green at 3724. The two earlier hypotheses - the taxonomy cache (round 458) and 「a flake」 (round 463) - were both about the test environment; the collision was in the code the test exercises. **A flake that survives an isolation fix means the code is not deterministic, not that the test is not isolated.** |
| K-58 | **The model writes 「未披露」 about a figure the source states, even when it is shown the figure.** Measured 2026-12-08 after four rounds of piping work on the same row: Microbot Medical's 8-K body says 「an aggregate offering price of up to **$30,000,000**」. The collector now reads that body, extracts the amounts, and leads the 220-character summary with them, so the model input begins `读自 8-K 原文：$30,000,000。On December 1, 2026, Microbot Medical Inc. …`. The model then wrote a **correct** summary - 「Microbot 与 B. Riley 签市价发行销售协议」 - and an `unknown` of 「未披露可募资金额与资金用途」, which is false: the amount is in its own input, first 20 characters. The row therefore stays `importance 2` and folded as hollow, so the reader never sees it. **Four rounds went into the piping** (URL rewrite, summary/title pairing, sentence join across `B.` and `(“B.`, par-value filtering) and each fix moved the input closer without changing the output, which is the signal that the defect is not in the pipe. **Where it is stuck:** this needs an output-side guard - the same shape as round 436's `_ungrounded`, but inverted: drop an `unknown` that claims 未披露 of a figure the source text contains, and record it in `unknown_dropped`. Not attempted here because the honest count of attempts on this row is already four, and the rule is to stop and hand it on rather than keep editing around it. | python -m pytest tests/test_the_row_reads_the_filing_it_cites.py -p no:cacheprovider prints the reading; compare it with the item in the brief JSON. | **Round 463-465: resolved.** Three defects, each found by the last one failing: the exit guard _contradicted_gap was added (round 463) and did not fire because a later "summary": key in the dict literal overwrote the read one (round 464), and then because _is_hollow still folded the row on any 「未说明」 (round 465). Measured end state: dropped_contradicted: 2, Microbot summary 「签3000万美元场内发行协议」, _is_hollow now requires the title to still carry 「（重大事项）」 so a read row is rendered with its gap beside it. |
| K-59 | **`/trials` answers HTTP 500 on the public site, deterministically, and the cause lives inside the running process only.** Measured 2026-12-08 18:34: **5 of 5** requests to `http://127.0.0.1:8791/trials` returned `500` in about 0.51 s each at **load 0.50** — not contention, not a timeout. The traceback ends `pages.py:1998 count` → `reference.py:267 conn` → `reference.py:306 _open_connection` → `sqlite3.OperationalError: unable to open database file`, and line 306 is `connection.executescript(_SCHEMA)` — the migration path, which only runs when `current != SCHEMA_VERSION` **and** `_store_needs_schema` reports no `udi_device`. **Excluded, each measured:** the file exists (3,742,720,000 bytes, `medradar:medradar 644`); `/` has **11 GB free**; `PRAGMA user_version` is **3** and `SCHEMA_VERSION = 3`, so the version branch should be false; a direct `UdiReference('/srv/medradar/reference_slim.db')` **opens and counts 7,356 trials** both as root and as `medradar`; `MEDRADAR_REFERENCE_DB` in the running process is that same path; the process cwd is `/srv/medradar`; and **the process holds no open `.db` descriptor**, so nothing is locked from inside. `/areas`, `/sources`, `/voices` and `/` read the same store and answer 200 in 0.05 s. **Where it is stuck:** the difference is inside the running process only, so the next probe must instrument it rather than reproduce outside it — log `current` and the `_store_needs_schema` answer at the throw site, or attach and read the raising frame. Four attempts went into finding it by reasoning about the code; the rule is to stop and hand it on while a page is down. | `for i in 1 2 3 4 5; do curl -sS -o /dev/null -w "%{http_code}\n" http://127.0.0.1:8791/trials; done` · `journalctl -u medradar-radar-web --since -2min \| grep -A20 "unable to open database"` | **Round 473-474: resolved.** The mechanism was already written down in `reference.py` at line 264, from round 45: a writer holding the store breaks every page that needs a **new** connection, and a restart cleared it. Measured this time: `medradar-intel-pipeline.service` had been writing for **31 minutes** and the retry trail beside that comment held **42,430** entries. Fixed by memoising both stores — `_reference_store()` (round 473) and the request-scoped `_store()` (round 474, measured at **9** open descriptors to the same 3.7 GB file). `/trials` went **500 ×5 at 0.510 s → 200 ×8 at 0.002–0.008 s** with the writer still running, and **0** new retries in the four minutes after the deploy. | **Round 477b: reverted.** Round 473-474 memoised the store to stop a connection per request. The memoised `UdiReference` then served two threads from one `sqlite3` connection: 24 `same thread` errors, then `Main process exited, code=dumped, status=11/SEGV`, then a restart loop — within 90 seconds of the deploy. `pages.py` and `reference.py` are restored to `79172601`, before the memoisation; all seven pages answer **200** again. `/trials` returns to its round-472 state: fine while the writer is idle (0.007 s measured), 500 while `medradar-intel-pipeline` holds the store. **The correct fix is a thread-local store, not a shared one** — `threading.local()`, one connection per thread, which keeps both properties. Not attempted in the same round: the repair came first.
| K-60 | **The article-body reader lands 1 of 10 inside a brief run and 4 of 5 in isolation.** Round 482 added `source_figures` and printed them on the row; the one row that landed proves the path end to end (`J&J acquired Shockwave Medical in 2024 in a $13.1 billion deal`). But measured 2026-12-08 at 21:12, the full `medradar-daily` run produced `新闻 10 条 · 带原文读数 1 条`, while a standalone loop over the same five URLs with the same 5-second pause produced **4/5**. **What is measured:** `-L` mattered and is in (the feed links are pre-redirect; `/news/jj-launches-monarch-…-/` 301s to `…/876523/` and without `-L` curl returns 0 bytes), the pause is the outlet's own `Crawl-delay: 5`, the user agent is ours rather than a browser's, and the brief's wall time went 93 s -> 146 s, so the pauses did happen. **What is not measured:** why 9 of 10 return under 400 bytes in the run and not in the loop - rate limiting after the first couple of requests is the likely cause and has not been confirmed, because the code does not record the HTTP status of a failed fetch. **Where to go next:** log `curl`'s `-w "%{http_code}"` beside the byte count, then decide between three sentences per run and a longer pause; and note that 6 of the 10 are `/spons/` or list pages whose shape differs. | `journalctl -u medradar-daily --since -15min \| grep wrote` then `python -c "import json;d=json.load(open('/srv/medradar/data/radar/daily/2026-12-08.json'));print(sum(1 for i in d['items'] if i.get('source_figures')), len([i for i in d['items'] if i.get('source_kind')=='news']))"` | **Round 483-484: resolved, and the cause was not the one recorded above.** The status was measured instead of guessed and **all five URLs answered 200** - no rate limiting at all. `source_medtech_dive()` called the fetch **twice, not ten**, because the guard was `len(summary) < 120`; at collection time the RSS description is **122-400 characters** for 8 of the 10 items. I had sized that threshold on the *final* summary (14-25 characters, because the model rewrites it) - a number from the output used to set an input condition. The condition is now 「does the description carry a figure」, **`not _FIGURE.search(summary)`**. Measured after: **1 of 10 -> 6 of 10** rows carrying `source_figures`, the full brief at **36 items / linked 16 / 5 of 5 sources**, `/daily/2026-12-08` printing **6** 原文读数 lines in 16,014 visible characters.
| K-61 | **Inside a brief run, 4 of 10 article fetches return "" while the same URLs return 400-500 characters when called directly.** Measured 2026-12-08 22:08 after the condition fix (K-60): `news 10 · 带 figures 6`. The four that fail include the day's top row — and calling `_body_figures(the same url)` from the release directory two minutes later returns **429 characters**. **What this costs a reader:** the row's 交割状态 reads 「源里没说明」 although the body says 「Merit … has agreed to buy … for $750 million in cash」, which is 已签约未交割. Round 487 taught `_deal_stage` to read `source_figures` and the six tests for it pass; the value simply is not there for that item. **What is excluded:** the URL is reachable (200, 205,946 bytes via curl with `-L`), the condition is met (`len(summary)=23`, `_FIGURE.search` False), and the same function returns 429 characters when called directly - so neither the guard, the URL, the user agent nor the redirect is the cause. **Where it is stuck:** the difference is *inside* the run and has now survived three rounds of investigation, which is the rule's signal to stop. The next probe must instrument the run rather than reproduce outside it: write the curl exit code, the byte count and the parsed length to the log on every call, and run the collector once. Two candidate causes worth naming rather than guessing between: the item is built by a code path other than the one that was edited, or the fetch is interrupted by the run's own parallelism. | `journalctl -u medradar-daily --since -15min \| grep wrote` for the counts, then `cd /srv/medradar/radar/releases/*/ && ./../../radar-venv/bin/python -c "import sys;sys.path.insert(0,'tools');import daily_collect as d;print(len(d._body_figures('URL')))"` for the same URL outside a run. | **Round 488: resolved by instrumenting the run.** Wrapping `_body_figures` and calling the real builder showed **8 calls, not 10** - two items were skipped by the `_FIGURE` guard, and the day's top row was one. Measured why: MedTech Dive's RSS `<description>` is not a blurb, it is **404 characters of the article body** carrying 「planned $14.5 billion acquisition of Penumbra」, so the guard matched. But that same description says 「has agreed to buy … for $750 million」 **after character 400**, and `summary[:400]` had already cut it - so `_deal_stage` found no marker. **Both guards were wrong in the same direction: they decided, from a truncated string, whether the untruncated string was worth reading.** The guard is gone; every news item is read now. Measured after: `news 10 · 带 figures 8` (was 6), the merger row `source_figures 300 字` (was 0), and the page reads **交割状态：已签约未交割** where it read 「源里没说明」. Brief wall time 218 s, 37 items, 5 of 5 sources. |
| K-62 | **One of the ten Hong Kong targets does not resolve, and the failure is silent.** `hkex.TARGETS` lists ten companies; measured 2026-12-09, **nine resolve** (`00853`→52492, `01066`→50340, `02500`→1000016501, `09996`→1000037597, `02190`→1000100819, `02160`→1000077860, `01789`→169314, `01858`→120150, `06699`→1000097161) and **康基醫療 `09997` returns `None`**. Its own comment at `resolve_stock_id` records that `name=09997` fails while `name=9997` works, and the function already tries both — measured today, `09997`, `9997` and `009997` all return **0 rows**, and a name search for 康基醫療 / 康基医疗 / Kangji also returns 0, so the API cannot find it either way. Either the code changed or the company is no longer on the exchange. **What a reader loses:** one of ten covered Hong Kong device makers, silently — `collect()` records it in `failures` and the brief prints only what came back. **Correction to my own reading:** I first wrote this as 「1 of 10 functional」 from `targets: 1`, which turned out to be `failures: 1` — 9 resolve and simply had no filing in the 3-day window. | `cd /srv/medradar/radar/releases/*/ && /srv/medradar/radar-venv/bin/python -c "import sys;sys.path.insert(0,'.');from medradar.intelligence.events import hkex;print({c: hkex.resolve_stock_id(c) for c in hkex.TARGETS})"` |
| K-63 | **The newest-papers strip carries papers that are not about devices, and the field list is not the cause.** Measured 2026-12-09 on the live front page: of the eight newest under 「最近发表」, **six** had nothing to do with medical devices — 「Cultivating rumen methanogens to understand and reduce methane emissions」, 「Fuelling the calcium pumps in pancreatic diseases」, two Medical Genetics papers. Those rows are filed under Microbiology, Clinical Toxicology and Medical Genetics, and **all twenty specialties in `paper_field` are already the twenty device queries in `QUERIES`** — Microbiology is 「culture medium OR microbial identification device」, Medical Genetics is 「genetic sequencing assay OR molecular diagnostic test」. So the strip is telling the truth about which fields it read; the queries match incidental mentions. **A term-based filter was measured and rejected:** joining `paper_term` on device words took **16.79 s** on 1.8M rows and still returned the methane paper. **A specialty filter was written, tested, and reverted the same round** — every `paper_field.specialty` is already in `QUERIES`, so the `IN (...)` excluded nothing; the premise that foreign fields had leaked in was wrong. **Where it is stuck:** this is corpus precision in the PubMed queries, not display, and tightening a query is a sourcing decision that changes what the lane collects. | `cd /srv/medradar/radar/releases/*/ && /srv/medradar/radar-venv/bin/python -c "import sys;sys.path.insert(0,'.');from medradar.radar.paper_passes import QUERIES;print(QUERIES)"` for the twenty queries, then read the newest rows and judge the queries, not the page. |
| K-64 | **Resolved same round, recorded because the fix removed a row and the row was the point.** Measured 2026-12-09: the Moleculin Biotech 8-K carried 「注册表里名叫 BIOTECH INCORPORATED 的那个法人有 17 台器械」 — a false attribution, because `link_entity` matched the category word `BIOTECH` (the register holds a registrant actually named `BIOTECH`, and **no** `MOLECULIN` name at all, out of 21,721). `_distinctive` now rejects a candidate with no brand token. **Side effect, measured:** `source_sec_8k` uses the same matcher as its relevance filter, so the Moleculin filing left the brief entirely — items **35 → 34**, linked **16 → 14**. That is correct: Moleculin develops a chemotherapy drug, not a device, and it had only entered the device brief through the collision. Four other rows (BIO-RAD, INSULET, MEDTRONIC, BIOCARDIA) kept their links, verified against the real register before deploy. | `python -c "import daily_collect as m; from pathlib import Path; n=m.register_names(Path('/srv/medradar/reference_slim.db')); print(m.link_entity('Moleculin Biotech, Inc.', n))"` → `('', '')` |
| K-65 | **Two of the top ten had zero trial coverage because nobody had run their query, and the page said so.** Measured 2026-12-09 on `/company?q=ABBOTT`: 「已抓到 0 个不同的试验…其中 2 个查询名**我们从来没搜过**（ABBOTT、ST JUDE MEDICAL）——它们在库里没有分母，所以「已抓到 0」是**我们没问**，不是源上为 0」. The page was right and the gap was real: `trial_query_total` held **40 query keys, none of them ABBOTT**. Ran `tools/trials.py --sponsor ABBOTT --sponsor "ST JUDE MEDICAL"` then `--sponsor BAXTER --sponsor SIEMENS`. **Measured after:** `trial` **7,356 → 10,031 rows**, query keys **40 → 44**, ABBOTT **0 → 2,129 trials** (2,105 reported, topped up with a second pass at `--page-size 200` because the first pass capped at 2,000), BAXTER **0 → 360**, ST JUDE **0 → 24**. **Closed in round 523:** SIEMENS fetched **186** into `trial_query_total` but `/company?q=SIEMENS` still prints **0**, so that group's `query_keys` do not contain the literal `SIEMENS`; and STRYKER sits at **200**, which is the documented fetch cap, not a real total. **A measurement error of mine belongs here too:** I first reported the fix as not working after waiting 45 s for the page; `PAGE_TTL` is **300 s**, and a service restart showed it correct. | `/srv/medradar/radar-venv/bin/python tools/trials.py --sponsor NAME --page-size 200 --max-pages 15` then `systemctl restart medradar-radar-web` and read `/company?q=NAME` — the restart is required, the page is cached 300 s. |
| K-66 | **Closed same session: every group's trial query name now has a denominator.** Measured 2026-12-09 before: of the **29** `query_keys` the ten group definitions declare, **11 had never been run** — `HOWMEDICA`, `WRIGHT MEDICAL`, `BECTON`, `BARD ACCESS`, `C R BARD`, `CAREFUSION`, `SIEMENS HEALTHCARE`, `SIEMENS MEDICAL`, `HILL ROM`, `GE HEALTHCARE`, `GE MEDICAL SYSTEMS`. Ran them all. **Measured after:** `trial` **10,031 → 10,737 rows**, `trial_query_total` **44 → 55 keys**, and **29 of 29** group keys now have a row. Per-company readings moved from 0 to real: SIEMENS **0 → 80**, BAXTER **360 → 389**, STRYKER **200 → 211**, GE **→ 344**, BECTON **→ 91**. **Three keys legitimately returned 0** — `BOSTON SCIENTIFIC NEUROMODULATION`, `HOWMEDICA`, `BARD ACCESS` — and the page now says 「抓满」 for them rather than 「没问」, which is the distinction the round-296 note was written for. **The `SIEMENS` collected in round 522 was dead data**: the group reads `SIEMENS HEALTHCARE`/`SIEMENS MEDICAL`, so a key nobody reads is not coverage. | `python tools/trials.py --sponsor A --sponsor B … --page-size 200 --max-pages 12`, then `systemctl restart medradar-radar-web` (PAGE_TTL 300 s), then read `/company?q=`. Cross-check with the group definitions, not with the table: `[k for grp in GROUPS for k in grp.query_keys]` minus `SELECT query_key FROM trial_query_total`. |
| K-67 | **Four query names are capped at 200 of what exists, and they are the four that should be.** Measured 2026-12-09 after the round-523 fill: 9 keys had `fetched < reported`. Five were real company names and were refilled with `--page-size 100 --max-pages 10` — ZIMMER **200 → 402**, BIOMET **200 → 401**, STRYKER **200 → 297**, MICROPORT **133 → 135**, ORTHOPEDIATRICS **2 → 3** — taking `trial` **10,737 → 11,240 rows** and keys fully fetched **43 → 51**. **The four left are deliberate:** `COLLEGE` (13,919 reported), `SURGICAL` (590), `ORTHO` (323), `SMITH` (302) are search words, not companies — `COLLEGE` comes from "COLLEGE PARK INDUSTRIES" — and `GENERIC_QUERY_KEYS` exists so the page can print 「截断」 instead of presenting 200 as that sponsor's count. **Fetching them fully would make the number worse, not better.** No group currently uses one; the cap stays. | `SELECT query_key, reported, fetched FROM trial_query_total WHERE fetched < reported` — if the key is in `GENERIC_QUERY_KEYS` leave it; otherwise refill with `tools/trials.py --sponsor KEY --page-size 100 --max-pages 10`. |
| K-49 | **A concurrent session's deploy overwrote this one's work three times on 2026-12-07; the collision has not recurred since 04:08 but the mechanism is unchanged.** `deploy_history.jsonl` recorded `224b5078` → `51d49404` in **134 s**, `9fa38202` → `8867d8a3` in **86 s**, and `origin/main` reset `3b6ed1db` out from under a successful push. **Measured 2026-12-07 08:2x: all twelve commits of this session's performance block (384–400) are ancestors of `origin/main` = `c5dbeaa1`, and the box runs `71857d7e` (07:53:42) which carries all eight changes.** So the other session is consuming this line; what remains wrong is that a later deploy still erases an earlier one whenever the two run within seconds. `deploy_release.sh` still unpacks into one hardcoded `RELEASE` directory. `deploy_history.jsonl` records three collisions on 2026-12-07: `224b5078` at 02:33:29 replaced by `51d49404` at 02:35:43 (**134 s**); `9fa38202` at 04:07:30 replaced by `8867d8a3` at 04:08:56 (**86 s**); and `git merge-base --is-ancestor 9fa38202 origin/main` now returns non-zero after a successful `9d05c56f..3b6ed1db HEAD -> main` push at 03:15. Root cause: `deploy_release.sh` unpacks into one hardcoded `RELEASE` directory, so the later deploy always erases the earlier one regardless of whether the code overlaps, and the other session tarballs from whichever branch it happens to be on. Detail in the section above. | Reproduce with `tail -5 /srv/medradar/radar/deploy_history.jsonl` twice, two minutes apart, then `git merge-base --is-ancestor <your-sha> origin/main`. Needs a human decision on one deploy-source branch. |
| K-50 | **`PROJECT_STATE.yaml` named a `git.head` four days and dozens of commits old - resolved round 402.** Its own header says 事实描述 `main`，且 "if PROJECT_STATE.yaml and a page disagree, the page and the database win, and the state file is the bug". Found 2026-12-07 08:2x: the file said `head: be0f5e46…`, `committed_at: 2026-12-04T12:25:05Z` while `origin/main` was `c5dbeaa1`. **Fixed the same session once the three generated views were confirmed unclaimed:** `git.head` is now `8887eb5` with `tracked_files: 2408`, `gen_views.py` regenerated `README.md` / `README.zh-CN.md` / `CHANGELOG.md` / `docs/RESEARCH_INDEX.md` (18 insertions / 18 deletions, every one a source hash, a timestamp or a SHA), and `check_state.py` passes 251 checks with 0 failures. | `git rev-parse origin/main` against the `git.head` in the file; then `python tools/governance/check_state.py`. |
| K-51 | **一次 technology_map 重建会把整个服务冻住 13 秒——包括不碰数据库的 `/healthz`。** 根因是 GIL：`SNAPSHOT_CACHE_TTL_SECONDS=600` 到期后重建快照，`json.loads` 的 C 实现在整个解析期间持有解释器锁，事件循环拿不到。实测（`tools/probe_healthz.py`，停顿当秒抓取）：主线程 `EpollSelector.select` **空闲**、cgroup 只被限流 2.5%、端口在 listen、连接已建立，而 healthz **8.05 秒**无响应；停顿后第一次请求 **13.6 秒**返回，随后 5 次 **35–61 ms**。watchdog 连计 6 次失败即重启，stop 超时后 SIGKILL，读者看到 20–60 秒 000。手法与证据见 `docs/radar/INVESTIGATION_134_GIL_FREEZE.md`。读法：`python tools/probe_healthz.py --seconds 180 --out /tmp/p.log` 跑在自检旁边，`grep CATCH /tmp/p.log` 应能抓到 `elapsed=` 与 py-spy 栈；若抓不到，说明停顿已经不在重建上，这一条要重判。|
' --max-time 20 https://medradar.icu/` ten times, and `systemctl is-active caddy medradar-radar-web`. |
| K-29 | **Corrected twice: `selfcheck` has no timer of its own, and runs every night anyway.** Round 87 measured that no `.timer` mentions it and no unit calls it directly, and wrote that its 42 checks were "only as live as somebody's memory". Round 96 found the missing half: `deploy/preprint_nightly.sh` runs it as one of the night's steps - `"$PY" "$REL/tools/selfcheck.py" --json --record --skip "night verdict"` - so it executes once a day and its verdict is recorded. The `--skip "night verdict"` is deliberate (round 43: the night verdict judges the last *completed* run, so including it made one failed night poison the next). That is why the recorded count is **39 checks, not 42**: three are skipped in the night context. **What is still true** is the narrower point: nothing runs it between nights, so a regression introduced at 09:00 is invisible until 04:20 the next morning, and a human who wants the answer sooner has to type the command. That is a latency question, not a coverage one | `grep -n "selfcheck" deploy/preprint_nightly.sh` · `python3 -c "import json;d=json.load(open('/srv/medradar/data/radar/deploy_state.json'));print(d['selfcheck'])"` |
| K-30 | **A company page answers about one legal entity, and a reader asking for "Stryker" means the group.** Measured 2026-12-05 on the box, through `/company?q=` and `udi_company` (12,537 entities with at least one device): **every one of the ten largest US medtech groups is 6-22 separate FDA labelers.** Zimmer Biomet **19 entities / 133,737 devices**; Medtronic 22 / 98,258; Stryker 14 / 64,582; J&J MedTech 21 / 40,859; Becton Dickinson 19 / 14,791; Boston Scientific 6 / 12,862; Abbott 18 / 4,471; Siemens Healthineers 10 / 4,255; Baxter 12 / 2,994; GE HealthCare 22 / 1,570 - **163 entities, 377,379 devices**. The page picks one row and labels the numbers with that entity, which is honest but narrower than the question. **Partially fixed (round 209)**: when the exact match is a shell and the containment match is the same company spelled longer, the bigger one now wins - measured, this changes **21 of 12,537 rows**, every one a real shell: BIOMET 27 -> 42,132, STERIS 25 -> 12,015, ABBOTT 14 -> 1,876, RESMED 1 -> 1,173, BIO-RAD 25 -> 602. The two conditions were measured rather than guessed: the bigger name must **begin** with the exact one (without that, `solutions` would become Aligned Medical Solutions 6 -> 6,303, `medtech` -> CG MedTech 265 -> 19,857, `tek corporation` -> 3M UNITEK 1 -> 10,028) and be over twice its size. **What remains is a product decision**: a group view means summing labelers FDA treats as independent, and every number would then need to say which reading it is. The mapping is re-runnable: `tools/top_ten_entities.py`, which matches whole words because a substring match inflated GE from 1,570 to 24,753 (Highridge Medical and EMERGE MEDICAL both contain "ge medical") | `MEDRADAR_REFERENCE_DB=... python3 tools/top_ten_entities.py` · `SELECT company_name, device_count FROM udi_company WHERE device_count > 0 ORDER BY device_count DESC` |
| K-31 | **Nineteen identifiers on the live site could not be opened; the fix is on the branch, not on the box.** Measured 2026-12-05 with `tools/first_party_audit.py` - strip every `<a>`, count what is left: `/trials?q=medtronic` **NCT 0 linked / 16 bare**, `/company?q=medtronic` **patent 0/3**, `/device?query=infusion` 510(k) 0/1 (excused: that page cites `/device?query=K213506` inside prose), and `/paper`, `/preprints`, `/sources` hold no identifiers at all. The tables had the data - the trial loop even unpacked `nct_id` from its query and never wrote it into the row - so the reader could see which studies and patents exist and could not reach one. **Fixed across rounds 201-212**: `_first_party_url` covers NCT / patent / PMA / 510(k), four tables use it, and the audit is now a `selfcheck` item with three exit codes (0 clean, 1 bare, 3 cannot say) verified on the box. The remaining 19 are the deployed release, which predates all of it. **Why it is worth a row**: the page footer said 「每条结论都标了出处」, and that was true of exactly one helper - the preprint one - while every other identifier it showed was plain text. A claim of provenance is the one claim a reader cannot check without opening something | `python3 tools/first_party_audit.py` (exit 1: 19 unlinked) · same tool after deploy should print `unlinked identifiers: 0` |
| K-32 | **Five of the ten groups have no trial query key at all, so their page says zero trials and that zero means "we never searched", not "there are none".** Measured 2026-12-05 by replaying the branch's `groups._queries` against the production store: `trial_query_total` holds **40 keys**, and they are the search words used at fetch time, not company names - `BECTON`, `ABBOTT`, `SIEMENS`, `BAXTER` and `GE` are **absent**, so Becton Dickinson, Abbott, Siemens Healthineers, Baxter and GE HealthCare each report `0 keys / 0 reported / 0 studies`. The other five resolve: Medtronic **4 keys, 1,764 / 1,764 complete**; J&J 6 / 2,170 / 2,170; Boston Scientific 1 / 855 / 855; Zimmer Biomet 2 keys but **803 reported vs 400 held** (ZIMMER 402/200, BIOMET 401/200); Stryker 1 key, **297/200**. So three of the five that do search are truncated at the fetch cap of 200, and the remainder is a **collection gap, not a code one** - the fix is to run the fetch with the missing names, which belongs to the collection host, not to this branch. Two more findings from the same table worth knowing: `COLLEGE` reports **13,919** and fetched **200** (a generic word that matched an entire field), and `BOSTON SCIENTIFIC NEUROMODULATION` fetched **0 of 0**. **Round 226 checked whether the company page shares the defect and it does not**: `/company` tries the full name, then the first distinctive token, and when both miss it says 「试验库里没有匹配到这个申办方——这个公司名我们搜过，结果为空」 - which is the right sentence. The group page did not have it and now does (round 225). Also measured, the other zero-producing notes are already honest: `no_paper_mentions_this_device` reads 「已入库的论文里没有提到这个名称」 and `pma_not_imported` reads 「高风险批准表还没有导入（运行 tools/import_pma.py）——这是我们的进度，不是这家公司没有高风险器械」 | replay `groups._queries` on the box · `SELECT query_key, reported, fetched FROM trial_query_total ORDER BY reported DESC` (40 rows) |
| K-33 | **"批文 268 个批文号（法人合计）" is correct after de-duplication and misleading as worded, and the branch no longer prints it.** Read off the live page 2026-12-05: the 14-entity table sums to **270** clearance numbers while the sentence above it says **268**, and 268 is right - measured on the register, the 14 entities hold **725 `udi_premarket` rows / 268 distinct `submission_number`**, of which exactly **two are shared** between two entities each: **K183515** and **K142654**. So 270 is a sum of per-entity counts and 268 is a de-duplicated count, and 「法人合计」 reads as the former. Not a wrong number - a label that names the other arithmetic. **Already gone from the branch**: `批文与失效`, `个批文号（法人合计）` and the 14-row 批文号 column exist only in the deployed 2026-11-23 release; the branch computes `COUNT(DISTINCT submission_number) ... WHERE labeler_duns = ?` per entity and renders a single card, so there is no group-level sum to mislabel. Devices and failures agreed exactly in the same check - **98,258 / 98,258** and **196,188 / 196,188** - which is what made the two-number gap worth chasing rather than assuming a rounding difference | 14 Medtronic DUNS on `/company?q=medtronic` · `SELECT submission_number, COUNT(DISTINCT labeler_duns) FROM udi_premarket WHERE labeler_duns IN (…) GROUP BY 1 HAVING COUNT(DISTINCT labeler_duns) > 1` → K183515, K142654 |
| K-34 | **`patents.google.com` answers this host with Google's "Sorry..." page, so the patent count has no denominator and never will from here.** The deployed page says 「源上的自报总数还没记下来（抓取刚被限流）」 - **「刚」 is wrong**: 「JUST」 describes something temporary, and this is structural. Measured 2026-12-05 15:48, three consecutive probes of `patents.google.com/?assignee=Medtronic` all returned **503 with the identical 1,103-byte body**, which is the Google block page (`<title>Sorry...</title>`), not a rate-limit header with a retry window. `bulk_patent` also holds only four columns - `patent_id, title, patent_date, patent_type` - so there is nowhere to record a reported total even if one were fetched. **What that means for a reader**: 「专利持有 178 件」 is a floor over what this deployment harvested, and the page cannot say what fraction of Medtronic's patents that is. The honest sentence is 「源站在这个地址上拒绝我们，所以没有分母」, not 「刚被限流」 - the second invites a reader to check back tomorrow. Alternatives exist and are named in the repo: a one-off import from a machine that can reach the site, or the USPTO bulk files | `curl -A "$UA" -o /dev/null -w "%{http_code}" https://patents.google.com/?assignee=Medtronic` → 503 three times · body is 1,103 bytes starting `<html><head>…<title>Sorry...` |
| K-35 | **Our two MAUDE tables keep no report key, so the largest number on every group page cannot be opened - and the fix is one column, not a re-harvest.** Measured 2026-12-05 from the box: `maude_failure_index` holds 348,742 rows with columns `product_code, model_norm, brand_norm, event_type, date_received`, and `maude_code_scope` holds 12,284 rows with `company_key, codes, events, by_event, swept_codes, computed_at`. Neither has a key, so 美敦力's **277,123** failure events are a number a reader cannot follow - the only count on that page with no route, after patents/NCT/PMA/510(k) all got one in rounds 272-275. **The source hands the key out with every record**: `device.device_report_product_code:"NGY"` returns 200 with `mdr_report_key` and `report_number`, and five product codes sampled (NGY 383, FPA **416,415**, NKB 24,924, JAK 5,301, MSH 195) gave **25 of 25 keys numeric**. The recipe is therefore concrete: search on `device.device_report_product_code` (not `product_code`, which answers **404 No matches**), keep `mdr_report_key`, and link `cfMAUDE/detail.cfm?mdrfoi__id=<key>` - `_first_party_url("mdr", ...)` already builds that URL and is `isdigit()`-guarded because `report_number` is a different shape (`2028159-2020-00371`) that the detail page cannot resolve. The page states the gap in place until the column exists | `curl "https://api.fda.gov/device/event.json?search=device.device_report_product_code:%22NGY%22&limit=1"` → 200 · `SELECT` the columns of both MAUDE tables → no key · 5 codes, 25 keys, all numeric |
| K-36 | **The deployed device page prints 42 bare identifiers across six queries, and the audit had excused the biggest of them as prose.** `EXCUSED` matched by page *prefix*, and its `/device` entry was written for the landing page's sentence 「…can be searched by K213506」; because `/device` is a prefix of every device URL, 510(k) was excused on all of them. Measured against the live service 2026-12-05: `/device?query=K213506` **510k 0/20**, `query=INFUSE` 510k 0/5, `query=CARDINAL HEALTH` 510k 0/1 + **NCT 0/5**, `query=Medline Industries, Inc.` 510k 0/1 + NCT 0/5, `query=830350380` 510k 0/1 + NCT 0/1, `query=X1209255` 510k 0/2 + NCT 0/1 — **42 bare, 0 linked**. Every entry now carries a cap: a citation is one identifier, and a page above its cap is reported. With the cap, `/device?query=K213506` exits **1** and `/` still exits **0**. The branch links these through `_first_party_link`, so this is a deployed-vs-branch gap rather than an open bug — but until the branch merges, the live page has no route to a 510(k) or a study | `python tools/first_party_audit.py --url "/device?query=K213506"` → **exit 1, 510k 0/20** · `--url "/"` → exit 0, 510k 1/1 · six device queries, 42 bare, 0 linked |
| K-37 | **While `intel/pipeline.py all` is running, the web process cannot open the reference store at all - and the page reports that as "not in the register".** Measured 2026-12-08 16:54-16:58: the store's mtime moved at 16:54:04 with inode 789943 unchanged, `db_watch.log` shows 无人持有 between minutes, the `medradar` user opens the same file from a CLI in **0.00 s** and reads the row, while `/device?query=...` answers a miss for every identifier for minutes (`OperationalError: unable to open database file`, recorded by the round-25 instrument in `RADAR_DIR/.device_lookup.log`). Rerun: `pgrep -af 'pipeline.py all'` while requesting a known DI. Not permissions, not disk, not file replacement; the window is around the pipeline's writes. Round 155 gave the page a 3-attempt backoff retry (0.15/0.4/0.9 s) so second-scale windows no longer surface, and an honest `gave up after N retries` for longer ones. |

## K-50 · 2 核主机已经过载，--workers 能加但不该加（2026-12-09，round 558）

**发现轮次**：round 558（2026-12-09 13:30 CST）
**严重度**：P1 — 不是故障，是一条**边界**：再加并发只会让所有人更慢

### 实测

50 并发、300 请求、单条路径 /daily（62,875 字节，gzip 13,479）：

| 配置 | 吞吐 | p50 | p95 | 内存 |
| --- | --- | --- | --- | --- |
| 生产（1 worker） | 101 req/s | 163 ms | 1,891 ms | 450 MB |
| 测试（2 worker，端口 8792） | 140 req/s | 95 ms | 1,461 ms | 392 + 398 = **790 MB** |
| 单请求（无并发） | — | 3.5 ms | — | — |

单请求 3.5 ms 意味着一个进程理论上能到约 280 req/s，实测 101，且 p95 是 p50 的 12 倍——**这个 gap 是排队，不是计算。**

### 为什么 2 worker 只快了 25% 而不是 2 倍

同一时刻主机上的负载：

`
load          3.66（2 核）      ← 1.8 倍过载
CPUQuota      150%（1.5 核）
scan_hkex.py  22.9%             ← 采集任务
artex          5.9%
YDService      3.7%
intel pipeline 1.7%
radar watch    1.4%
Swap used     923 MB            ← 已经在换页
`

**这台 2 核 / 3.7 GB 的机器上跑着 6 个常驻服务**（web、workbench、intel pipeline、watch、scheduler、tunnel）。
加 worker 抢的是同一批核。

### 为什么现在没开

MemoryHigh=448M、MemoryMax=768M。2 worker 合计 **790 MB > 805 MB 的 MemoryMax**，余量 15 MB。
开下去会在一次流量峰值里被 OOM 杀掉，而页面上看不出来——读者只会看到一次 502。

### 内存的构成（round 559 实测，逐页拆开）

生产进程 447 MB，看着像泄漏。逐步排除之后它不是：

| 假设 | 测法 | 结果 |
| --- | --- | --- |
| 泄漏 | 静置 2 分钟每 15 秒记一次 Rss | 349 -> 344 MB，**不涨**；再打 20 次 /daily，仍 344 |
| SQLite 缓存 | PRAGMA cache_size / mmap_size | -2000（2 MB） / 0（关闭）；WAL 只有 **4.1 KB** |
| 大文件被加载 | /proc/pid/smaps 的文件映射 | 合计 **15 MB**（python、libc、pydantic_core） |
| 那个 235 MB 的 pickle | 查 fd 与映射 | **没有被打开** |
| malloc arena 残留 | MALLOC_ARENA_MAX=2 对照 | 392 -> 389 MB，**无效**；PYTHONMALLOC=malloc 更差（429） |

真实构成，用同一个实例逐页打点量出来：

`
启动后（create_app，真实数据）        244 MB
/            +12      /areas    +27
/daily       +34      /company   +5
/intel       +20      /lineage   +9
/preprints   +22      /groups    +0
/trials      +26      /ops       +3
                      /radar /sources /map  +0
────────────────────────────────────────
最终                                 392 MB
`

**244 MB 的基础 + 每页 5~34 MB 的留存 = 392 MB。不是哪一页特别坏，是每页都留下二三十兆。**

单页 HTML 只有 60 KB，留下 20 MB 说明渲染时的中间结构没有被还回去。

### round 560：把 318 MB 移出了启动窗口，但没有消除它

生产 unit 设了 MEDRADAR_INPROCESS_WARMUP=0，也跑着外部 medradar-warm.service。那个变量只关掉了一条预热路径：

`
MEDRADAR_INPROCESS_WARMUP=0
  ├─ medradar-warmup 线程（radar 页面预热）   ✓ 被关掉（L1633）
  └─ dataset-warm 线程（加载整个 Dataset）    ✗ 仍在跑（L703 的 _delayed_warm）
`

逐秒观测证实：启动后**平了 14 秒**，然后 18 秒内爬 318 MB。14 秒正是 	ime.sleep(5.0) 加负载闸门轮询。
现在两条路径都看这个变量。

**改后逐秒（同一 unit，同一机器）：**

`
t+ 2s  109 MB     t+14s  148 MB     t+30s  148 MB
t+ 8s  120 MB     t+20s  148 MB     t+60s  150 MB   ← 稳定，不再爬
MemoryCurrent 447 -> 205 MB
`

**但这不是终结，只是推迟。**预热服务会打 /device? 和 /company?，两个都碰 dataset，所以 90 秒后：

`
t+10s  452 MB      /api/meta 200
t+90s  457 MB      MemoryCurrent 448 MB   ← 回到原样
`

**真正的稳态大头是 _load_initial()，实测拆开：**

`
start                    11 MB
import load_dataset      17 MB
load_dataset            201 MB   (+184)   events 91,663 条 与 events_by_id 91,663 条 —— 同一批数据两遍
device_index()          332 MB   (+131)   _load_initial 里无条件调用
`

**两条具体的、可验证的优化线索：**

1. events list 与 events_by_id dict 装的是同一批 91,663 条记录。只留 dict 是数据结构改动，风险中等
2. device_index() 131 MB，在冷启动时无条件建。只有 Device Explorer 需要它

**这一轮改动的真实价值**：一个**手动重启**（不走预热服务）现在稳态在 150 MB 而不是 372 MB；
启动窗口里不再有 318 MB 的爬升和首屏抢 CPU。**有预热流量时，稳态不变。**

### round 561：一次被测量推翻的假设

上一轮写的两条线索，一条是对的、一条是错的，而错的那条我原本写成了「90 MB」。

**错的：events_by_id 是 events 的第二份拷贝。**

我按 91,663 条 × 约 1 KB 估了 90 MB。实测：

`
after load_dataset        196 MB
_events_by_id is None:    True      <- 惰性生效，索引没建
after device_index()      327 MB
events_by_id 建成后        331 MB    (+4)
`

**4 MB。** 因为 dict 里装的是**指针**，Event 对象已经存在于 events 里；91,663 个引用加 dict 开销就是这个量级。我拿「记录数 × 单条大小」去估一个索引的大小，题目就错了。

改动保留了——它同时省掉启动时 91,663 次 dict 构建，代码也更干净——但**它不是内存问题的答案**。

**对的：device_index() 131 MB。**

`
after load_dataset        196 MB
after device_index()      327 MB    (+131)
`

它在 _load_initial 里**无条件**调用，注释写明了理由：只有索引建好才发布 dataset，否则 device_index 之后第一次 Device Explorer 请求会阻塞在索引构建上。**这是一个有意的权衡，只是在一个 448 MB MemoryHigh 的机器上，它占了 29%。**

数据集里另一处值得看：_attributed_events: list 91,590 —— 又一份近 9 万条的列表，但同样是引用，代价小。

**所以生产的 451 MB 是：**

`
load_dataset            196 MB
device_index()          +131 MB
运行时 + 页面缓存        约 124 MB
─────────────────────────────
                        451 MB
`

**下一个目标是那 131 MB，而不是 events_by_id。**

### 所以开 2 worker 的前提写清楚了

不是加内存就行，是**先把 244 MB 的基础降下来**——否则 2 worker 是 780 MB 起步。
留档的脚本：/srv/medradar/data/radar/memprobe-20261209.py

### round 562：开了，但第一步就被一个看不见的 drop-in 吞掉了

按上一轮的数据，2 worker 需要把 MemoryHigh 从 448 提到 900、MemoryMax 从 768 提到 1100。
改 unit、daemon-reload、
estart，然后：

`
ExecStart 有 --workers 2            ✓
MemoryMax 1153433600 = 1100 MB      ✓
MemoryHigh 469762048 =  448 MB      ← 没变
`

MemoryHigh=900M 明明在文件里，systemctl show 却报 448。原因：

`
DropInPaths: ... /etc/systemd/system.control/medradar-radar-web.service.d/50-MemoryHigh.conf
             [Service]
             MemoryHigh=469762048
`

**这是 systemctl set-property 在 12 月 8 日 17:59 写的**，放在 system.control 下，优先级高于 unit 文件。
手工改 unit 永远不会赢。正确的是用同一个命令改它：

`
systemctl set-property medradar-radar-web.service MemoryHigh=900M
`

**「修了之后必须问：谁跑它、从哪儿跑」——这条作业的第 7 次。答案不在 unit 文件里。**

### 2 worker 的实测（同一台机器，50 并发 300 请求）

| | 1 worker | 2 worker | |
| --- | --- | --- | --- |
| 吞吐 | 101 req/s | **165 req/s** | +63% |
| p50 | 163 ms | **92 ms** | -44% |
| p95 | 1,891 ms | **1,220 ms** | -35% |
| p99 | 2,124 ms | 1,355 ms | |
| 成功率 | 300/300 | 300/300 | |
| MemoryCurrent | 447 MB | **742 MB** | High 900 有余量 |

连续 3 轮压测，内存 742 → 745 → 746 MB，**不累积**。

MemoryCurrent 742 MB 与进程 RSS 合计 284 MB 的差是 page cache（读过 3.5 GB 库里的一部分），可回收，
所以 MemoryHigh=900M 留出的余量比数字看起来大。

### round 572 · 简报只读了 23 个源里的 5 个

**判据说的是全球。** 页面自己也承认：「它看不见欧盟、日本、中国大陆的监管数据库」。但实测发现它连**自己已经在采集**的两个监管机构都没读。

2026-12-09 在生产库上数最近 7 天的 observation：

`
cninfo_announcements   62   (中国 A 股公告)
mhra_alerts            11   (英国 MHRA 医疗器械安全通告)
health_canada           3   (加拿大器械召回)
`

而 daily_collect.SOURCES 只有五个：行业媒体、港交所、SEC、openFDA 510(k)、ClinicalTrials——**四个是美国。**

**英国 MHRA 的 11 条里包括：胰岛素泵过量/不足输注的安全通告、Steriflush 预充注射器停用。加拿大的 3 条是器械召回。这些 7 天里一条都没进过简报。**

本轮把两个源接进简报：SOURCES 5 → 7，DATE_AWARE 同步。7 路来源，38 条（原 33），往期标记 18 条。

### 两个过滤决定，都有数字

mhra.collect() 有两个参数会改变结果：

| 参数 | 条数（14 天） | 说明 |
| --- | --- | --- |
| query=device | 3 | 把胰岛素泵和预充注射器漏掉了——两条标题里都没有 device |
| query=" | 8 | 全都要，但其中 3 条是「Class 3/4 Medicines Recall」药品缺陷 |

所以窗口放宽、用**标题前缀**过滤：MHRA 自己的命名里，药品通告一律以「Class N Medicines」开头。8 → 4 条器械。

### 一次自己造成的错误：改对了数据，但先说错了话

我手动重跑简报时**没有设 MEDRADAR_RADAR_DIR**：

`python
radar_root = Path(os.environ.get(MEDRADAR_RADAR_DIR, ") or (ROOT / data / radar))
`

于是 seen_path 落到 
eleases/intel-v4-.../data/radar/daily/_seen.json——一个空文件。pply_seen 读到空，判定「全都不是往期」，写出的 38 条里 
epeat_of 是 **0**。

**页面因此说「0 条往期」，而实际有 18 条。**

发现路径：pply_seen 单独调用返回 18，生成的 JSON 里是 0 —— 函数对、数据错，那中间一定有第二个 seen 路径。ind / -name _seen.json -mmin -15 找到两个文件，一个 1294 字节、一个 6190 字节。

处置：用生产的 seen 重算并写回（18 条），误写的那个改名归档保留证据，PAGE_TTL=300 所以要重启服务才看得到。

**「谁跑它、从哪儿跑」的第 8 次：环境变量。** 定时器由 systemd 带 MEDRADAR_RADAR_DIR 启动，手敲命令没有。

### round 577 · 审计工具里有一个字段，算了三年从来没人读

	ools/ux-audit.mjs 每次运行都会算出 irstContentBelowFold: contentTop > vh。**这个布尔值从工具写出来那天就在，
iolations() 从没读过它。**

唯一的首屏检查是 LIMITS.firstContent = 900 —— 一个硬编码像素数。而 1440×900 窗口的**真实视口是 798px**
（滚动条 + 浏览器 chrome）。所以：

| 首条位置 | 旧检查（>900） | 用户实际看到 | 新检查（>视口） |
| --- | --- | --- | --- |
| 352 | 通过 | 第一屏 | 通过 |
| 850 | **通过** | **在视口外 52px** | 报 |
| 1046 | 报 | 在视口外 248px | 报 |

**2026-12-09 首页的首条新闻在 1046px，旧检查本会报 —— 只要有人跑。**而它连续几轮没被跑，因为我每轮只验证
自己改的那一块，没有重跑整体。

同一轮修掉的那个布局 bug（_beyond_the_cut 印在主列表之前、678px 高）就是这段时间长出来的：第 32 轮把 6 条
召回的 importance 提到 4，那个区块从 0 条涨到 7 条。

**现在 iolations() 读那个字段，limit 用 iewportHeight 而不是 900。** 验证：

`
1440x300 → 8 条违规（/ 352, /daily 458, /trials 553, …）
1440x900 → no violations
旧逻辑 (352 > 900) = false；新逻辑 (352 > 200) = true
`

| K-68 | **1,200 行观测的 latest_version_id 指向不存在的版本（P0，同日修复）** **2026-12-09 发现。`medradar-radar-health.service` 是 `failed`，而我一直只看「16/16 页面 200」。** ``` systemctl list-units medradar-* --all ● medradar-radar-health.service  loaded  failed  failed radar_health.py --json layers.product.checks[0] = { "id": "ledger_integrity", "status": "FAIL", "severity": "CRITICAL", "detail": "The stored history contradicts itself; no derived view can be trusted until this is explained.", "observed": { "problems": [ { "kind": "latest_version_missing", "count": 1200 } ] } } ``` 查库确认（`radar.db`，只读）： ``` observation 总行数                       68,171 latest_version_id 指向不存在的版本         1,200   （1.76%） latest_version_id 为 NULL                     0 ``` 9 个源，全部观测都无版本行： | 源 | observation | 有 version | | --- | --- | --- | | uspto_patents | 800 | 0 | | usaspending_procurement | 300 | 0 | | cninfo_announcements | 62 | 0 | | mhra_alerts | 11 | 0 | | news_mpo / news_odt | 10 / 10 | 0 | | health_canada | 3 | 0 | | news_devicetalks / news_medcity | 3 / 1 | 0 | 其余 12 个源（openfda_maude 26,921 · crossref 14,916 · openfda_recall 6,996 · …）全部有版本行，一个不缺。 一条孤儿的实际字段： ``` observation_id    = b06394b2840c47682112263968767034                          (32 字符) latest_version_id = b06394b2840c47682112263968767034e1c5338c47f971d5d02f7c28ebd3  (64 = obs_id + 32) version_count     = 1 content_hash      = 2f85f954…       （有） processing_state  = PUBLISHED ``` `ledger.record()`（ledger.py L1156-1179）把 INSERT `observation_version` 与 UPDATE `observation.latest_version_id` 放在**同一个事务**里，所以正常路径不会留下孤儿。那 9 个适配器必然走了别的 写入路径，或者插入后的版本行被删过。**根因已定（2026-12-09 同日）**：这 9 个源由 	ools/ops/scan_*.py 六个脚本直写，它们执行 INSERT INTO observation 而**不经过** ledger.record()，所以从不写 observation_version，却仍然把 latest_version_id 设成一个拼出来的 id。走 ledger.record() 的 12 个源一个孤儿都没有，这就是对照。**下一步**：让那六个脚本要么改走 ledger.record()，要么诚实地把 latest_version_id 置 NULL、ersion_count 置 0——指向一个不存在的行是撒谎，置 NULL 是说实话。不要直接「清理」这 1,200 行：先查清是 「写错了」还是「删错了」，因为后者意味着别处也在删。 影响面已核实：这 9 个源里，`openfda_recall`（第 30 轮新增的召回车道）**不在**孤儿名单里，简报的召回条目 读得到 payload；`mhra_alerts`、`cninfo` 在名单里，但第 29 轮起简报读它们走的是 `medradar.intelligence.events` 的实时 `collect()`，不读 `observation_version`。所以简报内容不受影响， 受影响的是任何从 version 表取正文的下游。 **教训：「页面 200」不是健康。**这个探针从某一刻起就是 `failed`，而我连续多轮汇报 `16 / 16 页面 200 · 外部 200`，把它当成了绿灯。 | **已修（同一轮）**：六个 `scan_*.py` 改为在写 observation 之后调用 `tools/ops/version_row.py::insert_version_row`，payload 由 observation 行重建并在 JSON 里标 `reconstructed: true`（这些写入器从没存过上游原文）；存量 1,200 行用同一函数补齐。修复前 `radar_health.py` 是 `ledger_integrity FAIL / CRITICAL` 且进程 exit 1，修复后 `PASS`、exit 0，库内 `observation 68,171 · observation_version 69,516 · 孤儿 0`。备份在 `/srv/medradar/data/radar/backups/radar-before-k68-20261209.db`（690 MB，备份时孤儿仍是 1,200）。 **第 582 轮追加**：round 581 的补写本身有两个缺陷，同日查出。**(1) `version_id` 抄了 writer 的 `digest`（64 字符），而 ledger 的规则是 `sha256(observation_id|digest)[:32]`** —— 实测 `version_id` 长度分布 `32 字符 68,316 行 / 64 字符 1,200 行`，那 1,200 就是我的。**(2) 一行 `observation_change` 都没写** —— change 表 68,316 行对应 68,171 个 observation，但 1,200 个重建出来的一个都没有；`orphan_changes` 检查的是「change 没有 observation」这个反方向，所以看不见。修法是把两个 hash 公式写进 `tools/ops/version_row.py`，一个函数写 version + change + 更新 `observation.latest_version_id`，六个脚本各调一次。**空库验证**：`observation 1 · version 1 · change 1`，id 全 32 字符且成对。**存量部分**：`observation_version` 是 append-only（`DELETE` 被触发器拒绝，`observation_version is append-only: DELETE rejected`），所以那 1,200 行 64 字符的 id 留在库里——join 有效、payload 正确，只是格式不符；`observation_change` 的 1,200 行补写因全表 `NOT EXISTS` 超时未完成，**已用 1,200 个 id 分批（每批 200）补齐**：`observation_change` 68,316 → **69,516**，与 `observation_version` 69,516 一一对应；那 1,200 个 observation 的 change 覆盖 1,200 / 1,200，行上带 `run_id=backfill-k68c` 可与原生区分。`radar_health.py` 现在 exit 0、`ledger_integrity PASS`、`problems: None`，四项结构性检查全 0。
### round 584 · 大陆的 NMPA 注册动态，62 条躺在库里没进简报

判据说「全球」，而页面自己的编辑说明写着「看不见…中国大陆的监管数据库」。那句话对 www.nmpa.gov.cn 是真的（它对自动请求回 412），但对**A 股披露渠道**不成立：cninfo_announcements 七天里有 **62 条公告**，绝大多数是「取得医疗器械注册证」——器械在中国获准上市，那是 510(k) 清关的大陆对应物。

同 62 条里也有噪音：「法律意见书」「募投项目结项」「股东会」。实测约 5 条，它们不提器械。所以过滤是两面的——**必须有一个器械词，且不能有文书词**。

接成第 9 路后：SOURCES 8 → 9，简报 44 → 53 条，非美国从 6 条到 **13 条**（巨潮 8、MHRA 3、加拿大 1、港交所 1）。过滤后 8 家：山外山、阳普医疗、九强生物、维力医疗、普门科技、凯普生物、透景生命、乐心股份。

**判据反而更稳了**：首页仍显示 5 条、仍是 **10.0 分钟**；?only=important 是 **6.7 分钟**（6 条）。变长的只有完整简报（20.1 → 23.4 分钟），那是应该长的。

### round 585 · 34 条「分析判断」的实际质量，和两处没有动的地方

2026-12-09 在 `/daily/2026-12-09`（53 条、9 路）上逐条读「分析判断」，34 条带判断：

**33 条说了具体的技术后果，不是套话。**抽样：

```
IABP 召回      报警阻止治疗启动，IABP备用与处置流程需复核
蝶形面罩召回    潮气量泄漏致通气不足，急救通气失效直接危及生命
表面导管召回    尖端脱落可致血管内栓塞，同类导管固定工艺需评估
胰岛素泵通告    输注偏差可致低血糖或高血糖，泵类操作与报警需复核
RayOne 召回    仅为说明书警示更新，植入操作本身未被要求停用
```

最后一条值得单独看：它**主动把严重性降下来**（「仅为说明书警示更新」），这和「一有召回就说危险」是相反的方向。

**两处我查了但没改：**

**1. 第 34 条自认无关，却仍在简报里。**它的「分析判断」原文是「仅为高管安排事项，与医疗器械研发无直接关联」——模型自己说这条不值得读，页面照常列出来。看起来该过滤，但唯一的自动判据是**读 `analysis` 文本里有没有「无关」二字**，那是启发式：换一天，那条无关的条目可能写成「涉高管变动，可能影响战略」而躲过判断。要可靠，得让模型多输出一个 `on_topic` 字段，那是 prompt 改动加一次全量重跑，不在这一轮。

**2. 8 条巨潮同日同质（都是「取得医疗器械注册证」），但没有密度提示。**8 家一起披露注册证是一个行业信号，可它和「今天 10 件 510(k) 清关」在数据上长得一模一样 —— 后者是常态，前者是事件。区分两者需要**基线对比**（这个源平时一天几条），而不是「≥5 条就提示」；后一种写法会在每天报一次 510(k)，把提示变成噪音。

**所以这一轮没有改代码。**记录的是两个数值：34 条判断里 33 条有实质内容；53 条里有 1 条自认与器械无关。


### 已交付但没有启用的能力

medradar/product/web.py 现在有 --workers N（round 558）。改之前 uvicorn.run(app, ...) 拿到的是
**app 对象**，uvicorn 只在拿到 import string 时才会 fork，所以这台机器一直只用了一个核，unit 文件里改也没用。
现在传的是 medradar.product.web:make_app，配置走环境变量。

**要启用，需要同时：**

1. MemoryMax=1200M（主机干净时 available 2,089 MB）
2. 确认采集任务不在同一时刻跑
3. 或者——更好的方向——**继续把计算下放到客户端**（round 547/557 已做筛选、搜索、排序，全部零请求）

### 谁跑它、从哪儿跑

- 测量脚本：/tmp/loadtest.py（concurrent.futures + urllib，50 并发 300 请求）
- 单元：deploy/systemd/medradar-radar-web.service，CPUQuota=150%
- 判定命令：systemctl show medradar-radar-web -p MemoryCurrent -p MemoryHigh -p MemoryMax

### 测量纪律的一条记录

第一次测 2 worker 时，测试实例和生产实例**同时**在压测，主机 load 冲到 3.66，两个数字互相干扰。
排查路径是 ps -eo pcpu --sort=-pcpu 看到 3 个 python 各占 45%——才发现是自己在和自己抢。
停掉测试实例、等 load 从 2.62 回落到 1.61 之后重测，结论才稳定。**同一台机器上不能同时测两个配置。**

---

## 2026-12-10 · ackfill_510k_corpus.py --report 的按年分组是「申请年」，不是「批准年」

--report 把每一份摘要按 **K 号前缀**分年：K243979 归到 2024。但 --since/--until 过滤的是
**decision_date（批准日）**，而 FDA 的 K 号前缀是**收到申请的年份**。两者相差一到两年。

实测：--since 2026-01-01 --until 2026-12-31 采回的文件里，K243348（83,456 字符）、K243732、
K243349 都是 K24 前缀却被算进「2024」那行。所以表上的 2024: 11 不是「2024 年批准了 11 件」，
而是「K 号以 K24 开头的有 11 份」——**一个数在对错的题目上**，这是同一形状的第三次（前两次是
K26 json 进度指标与 data-total 与 <li> 计数）。

**改动**：分组保留（K 号前缀本身是有用的信息），但表头写 y K-number prefix (submission year)，
并在表下加一行说明它和 --since/--until 的口径不同。**不要**把它当成「批准量」去和 FDA 的总数比 gap。

**影响**：不影响补采本身，只影响读表的人。在 2026-12-10 之前读那三行数字会得出「2024 年只采到 11 件」
的错误结论——真实情况是 2024 批准的那批申请分散在 K23/K24 前缀里。

---

## 2026-12-10 · cp 到 /srv/medradar/radar/app/tools/ 不是交付，下次部署会把它清掉

pp 是指向 
eleases/intel-v4-* 的符号链接，而 deploy_release.sh 会**替换** release 目录里的文件。
所以手动 cp 进去的脚本能跑一次，然后在下一次部署时消失。

实测：12:20 我把 scan_patents_epo.py cp 进 pp/tools/ops/，--dry 跑通（周 sitemap → 30 份器械专利）。
12:32 release 目录被改，文件没了。再跑就是 No such file or directory，而这次运行还带着 --store，
于是「采集失败」看起来像「采集成功但没入库」。

**正确顺序**：改本地 → 跑测试 → **提交** → 打包 → deploy_release.sh → 在服务器上跑。
patents_epo.py 还在，正是因为它在 12:20 那次部署的 tarball 里。

**这一条对所有 	ools/ 和 medradar/ 下的新文件都成立**，不只是这个脚本。

---

## 2026-12-10 · EPO 车道入库被 insert_version_row 的 UNIQUE 挡住（第三次尝试，停下来记录）

**现状**：	ools/ops/scan_patents_epo.py --dry 完全可用（一周 sitemap → 4,813 份 → 解析 363 → 20 份器械，
Alcon / Coloplast / OrbusNeich / SHIMADZU / Boston Scientific Scimed / Stryker 全是真实器械企业）。
但带 --store 入库时抛：

```
sqlite3.IntegrityError: UNIQUE constraint failed:
  observation_version.observation_id, observation_version.content_hash
  File tools/ops/version_row.py, line 83, in insert_version_row
```

**已排除的**（都实测过，不是猜）：

- 20 份事件的 patent_id:owner 键**全部唯一**（20/20）。
- 
ecord_observations 的 source_id / 
ecord_type 参数**确实生效**：用单条探针
  （TEST-EP1）跑，epo_publication_server 从 0 → 1，探针行 source 正确。
- 库里没有 EPO 的孤儿 observation_version（30 行的 observation_id 全在 observation 里有对应行）。

**已确认的残留**：30 行 observation.source = uspto_patents 却带
observation_version.run_id = epo_publication_server:2026-12-10T04:28:09Z。那是第一次尝试留下的
（当时 
ecord_observations 的 source 还是硬编码）。它们**不能删**（observation_change 是 append-only，
触发器拒绝 DELETE），**不能改 source**（UPDATE 被拒：observation identity and first_observed_at are
immutable），只能标记 observation_status='removed'。

**未验证的根因**（不猜）：insert_version_row 里的 INSERT INTO observation_version 没有 OR IGNORE，
而 
ecord_observations 的 INSERT OR IGNORE INTO observation 有。如果新 id 恰好与那 30 行之一相同，
observation 会静默跳过、ersion 会硬失败。**要验证需要打印失败那一条的 observation_id 与库里已有行比对**，
而当前 traceback 只给了列名不给值。

**下一次的做法**（不再试第三次）：先给 insert_version_row 加 INSERT OR IGNORE，并在异常里带上
observation_id 与 content_hash 的实际值。一个只报列名不报值的唯一约束错误，本身就是这个 bug 难查的原因。


---

## 2026-12-10 · 欧洲专利能查到，但页面上被美国批量表挡住（本轮的局限）

patent_history 现在是「USPTO 优先，EPO 兜底」。实测后果：

```
库里有:  Alcon 1 件 · Coloplast 2 件 · SHIMADZU 1 件 · Boston Scientific 1 件
命令行:  patent_history_european() 对这三家全部返回正确结果
页面上:  /device?query=Alcon            → 「来源：专利数据库按受让人匹配」（USPTO）
         /device?query=K263827          → 同上
```

原因：ulk_patent 里这几家都有记录，patent_history 第一次循环就 return 了，根本走不到 EPO 分支。

**这不是缺陷，是我把两个不同的问题做成了二选一。**「这家公司在美国注册表里有几件授权」和「这家公司在欧洲公布了哪些技术」是两个可以同时为真的答案，读者要的是两个数字，不是一个优先级。

**下一次**：PatentHistory 加一个 european: PatentHistory | None 字段（或改成 sources: list[...]），页面在卡片下并排列出两个来源和各自的条数。渲染那两行 _patent_source_line 已经能分辨来源，只需要让它被调用两次。


---

## 2026-12-10 · medradar-patent-window.timer 在服务器上跑着，但仓库里没有这个文件

systemctl list-timers 会列出它（每 5 分钟），/etc/systemd/system/ 里也有，但
deploy/systemd/ 下**没有**对应的 .service 和 .timer。也就是说：换一台机器部署，这个定时任务就消失了，
而消失的方式是**什么都不报**——list-timers 里少一行，没人会注意到。

同一类问题的第二次出现。第一次是 deploy/intel/daily_brief.sh 的 BOM（AGENTS.md 第 5 号陷阱）：
文件在服务器上存在且能跑，但它不是从仓库装的，所以「重建」会丢。

**本轮的 EPO sweep 是从反面撞上这件事的**：它头三次运行都死得没有 traceback，因为它是从 SSH 会话里

ohup 起的，会话结束就被清理。没有任何东西「拥有」那个任务——而那正是创始人问的
「谁跑它、从哪儿跑」。修法不是 setsid，是写 deploy/systemd/medradar-patent-epo.service +
.timer 进仓库，让它归 systemd。

**要做的**：把 medradar-patent-window 的 unit 抄进 deploy/systemd/，或者确认它已被别的 unit 取代后
从服务器上停掉。**在此之前，任何「定时任务清单」的结论都只对这台机器成立。**

**顺带一条实测**：systemctl start <oneshot> 会阻塞到任务结束。EPO sweep 有 TimeoutStartSec=2h，
所以那条命令把我的 SSH 调用挂到了 600 秒超时——但服务是 systemd 起的，连接断了它照样跑完
（Finished … Consumed 16.369s CPU time, 41.2M memory peak）。前台命令会死，systemd 跑的命令不会。


---

## 2026-12-10 · 已解决：medradar-patent-window 现在归仓库（但还有第二个）

**做了**：deploy/intel/patent_window.sh（92 行）+ deploy/systemd/medradar-patent-window.service
+ .timer 进仓库。同时修掉脚本里第二个缺陷：REL 原本硬编码

eleases/intel-v4-202611231850，下次部署就会让它去一个不再是 pp 的目录里找
	ools/google_patents.py。现在用 
eadlink -f /srv/medradar/radar/app。

**验证方式不是「文件存在」，是「删掉再部署它能回来」**：

```
mv /etc/systemd/system/medradar-patent-window.service /tmp/pw.service.bak
systemctl daemon-reload   →  存在: no
sh tools/deploy_release.sh --tarball /tmp/release.tgz --sha 827a8ecb
  →  /etc/systemd/system/medradar-patent-window.service
     systemd daemon-reload
回到: 15:17:11 · timer: active
```

deploy_release.sh 的 L137-150 本来就装 deploy/systemd/*.service 和 *.timer（含
daemon-reload），L120-132 装 deploy/intel/*.sh。所以之前那两条「服务器有、仓库没有」
不是部署脚本的漏洞，是**文件从来没进过仓库**。

**仍然存在的第二个**：systemctl list-timers 'medradar-*' 列出 **13** 个定时器，仓库里只有
**12** 组 unit 文件。差的那个是 medradar-backup.timer／.service——它在跑（每天 04:30），但
deploy/systemd/ 里没有。同一类问题的第三例。

**判据**：任何「定时任务清单」的结论，在用 ls deploy/systemd/ 和 systemctl list-timers
对过一次之前，都只对这台机器成立。


---

## 2026-12-10 · /daily 上 33 条没有企业档案链接，而数据层其实有实体

**测量**（daily/2026-12-10.json 的 53 条）：

```
entity_name   20/53 (37%)      ← 有档案链接
entity_duns   20/53 (37%)
analysis      53/53 (100%)
summary       53/53 (100%)
published_raw 53/53 (100%)
```

**没有 entity_name 的 33 条按 kind**：regulatory 9 · other 7 · trial 6 · approval 5 · clinical 3 ·
clearance 2 · merger 1。其中 **3 条 importance=4**，最该有档案：

```
[merger]     imp=4  歸創通橋：有關建議進一步收購目標公司股權之須予披露交易   company=''
[regulatory] imp=4  MHRA：Steriflush prefilled syringes…              company=''
[regulatory] imp=4  MHRA：Safe use of insulin pumps…                  company=''
```

MHRA 那两条是产品警告，不对应某家公司，没有档案是对的。**歸創通橋 是港股上市公司公告**，
它有档案（hkex 源在 SOURCE_LABEL_BY_KEY 里），只是没连上。

**根因不在数据层。** 查 intel_event（12-09 起 13 条）：

```
entities_json 为空: 0
role 分布: subject 10 · contract 2 · supplier 2 · buyer 2 · regulator 1 · notice 1
```

**每条都有实体，subject 有 10 个。** 所以 ring 断在「entities_json → entity_name」这一步，
不是采集失败。daily.py 只在 L267/L281/L595/L904 读 entity_name，没有任何地方从
entities_json 生成它。

**下一次**：在 daily 的数据生成里，把 entities_json 中 
ole=subject（其次 contract/supplier）
的那个名字写进 entity_name，并保留它是从哪条实体来的。**不要**在渲染层从标题抽——歸創通橋：
这种冒号格式只覆盖港股公告，会让一半来源看起来比另一半更可信。

**顺带纠正我自己一个测量错误**：本轮我先用「英文长标题且无中文」当「论文」，得到 paperLike: 23
（44%），据此说「第 5 条之后全是论文」。实际 kind 分布是 trial 7 + clinical 3 = **10 条（19%）**，
那 23 里混进了 MHRA 的 4 条英文警告和 MedTech Dive 的 7 条英文新闻。**「论文 44%」是错的**，页面
没有我以为的那么差。


---

## 2026-12-10 · 修了，但根因还在：intel_event 里有旧公式写的 event_id

上一轮我把「6 条」印在 /company?q=歸創通橋 上，而那是 6 行、**4 个事件**。这轮查清并修了读侧。

**根因**：event_id = sha256(type|date|parties)，而库里有两对行的 id **用旧公式算的**。复算证明：

```
ev_83189c61…  复算 ev_83189c61…  ✅
ev_03b9f24d…  复算 ev_83189c61…  ❌ 旧代码写的，和上一行同一个事件

ev_4a6f39fa…  复算 ev_4a6f39fa…  ✅
ev_1d1ab39c…  复算 ev_4a6f39fa…  ❌ 旧代码写的
```

**读侧修法**：_news_mentions_for 按 (event_type, event_date, subject) 折叠，这三个正是 id 的构成成分。
真库实测 **6 → 4，合并掉 2**，页面现在说「库里有 4 条…最近一条 2026-12-08（**另合并了 2 条重复采集**）」。
不写回：event_id 是账本身份，动它会让每个已有的引用漂移。

**没做的是什么，要说清**：**旧行仍在表里**，intel_event 的任何其他读取路径仍然会看到 6 行。
这一轮只修了 /company 的一个计数。同样的重复会出现在 /daily（如果它直接读表而不是读
daily/*.json）、/events、以及任何按 event_id 数事件的地方。

**下一轮**：查清旧公式是什么、哪几轮用过它，然后要么写一次性的迁移（新 id 写新行 + 旧行标 superseded，
不改旧 id），要么在 intel_event 上建一个按 (type, date, subject) 唯一的视图，让所有读取路径共享同一个
折叠规则。**在动它之前，任何「N 条事件」的数字都只对具体那条查询成立。**


**2026-12-10 更新：已根治，且我上一轮报的规模是错的。**

ecompute_event_ids.py --apply 跑通：**已改写 13 条 · 删除真重复 66 条**，表从 2,000 行到 1,934 行，
再 --dry 显示「要改写 0 · 真重复 0」。/company?q=歸創通橋 现在是 count=4 合并=0。
我上一轮写的「994 行多余」是按 	ype|date|subject 折出来的，而那个键在 subject 为空时会误合并
（
egulatory_approval|2026-11-10| 有 8 个不同产品）。**真数字是 66。** 备份在
/srv/medradar/data/radar/radar.db.bak-before-624。


---

## 2026-12-10 · 4,274 份 510(k) 摘要的「产品是什么」一直在文件里，只是移位了

`/device?query=K263827`（FARA DRIVE+ Steerable Sheath）一直说：

```
这份文件有正文（下面给了字数），但我们没能把它分成章节——卡在我们的分段器，不是原文没有内容。
... PDF 字体编码错乱。                              sections_present_but_not_split
```

那句话对了一半。`Enclosure` 之后的正文是：

```
)$5$'5,9(                        → FARA DRIVE
6WHHUDEOH 6KHDWK                 → Steerable Sheath
%RVWRQ 6FLHQWLILF &RUSRUDWLRQ    → Boston Scientific Corporation
```

每个字母正好 **+29**（`6`+29=`S`，`W`+29=`t`，`H`+29=`e`）。打印字体的 ToUnicode 映射错了，产生的
是一个可逆的 Caesar 移位。

**解码后，同一个文件从 0 个 section 变成 7 个**：

```
['applicant_identity', 'device_description', 'indications', 'intended_use',
 'performance_data', 'predicate_comparison', 'sterilization']
```

`device_description` 里就是答案：

> The FARADRIVE Steerable Sheath is used to facilitate access to the vasculature and into the chambers of the
> heart. The handle is furnished with a rotating Actuator Knob that enables a single plane unidirectional
> deflection and has the ability to actively straighten the distal end of the FARADRIVE Sheath curve when
> rotated.

这句话直接回答 17 个问题里的第 1（产品是什么）、2（原理）、3（部件：Actuator Knob / hemostasis valve /
three-way stopcock / distal vent holes / dilator）、4（机械能 + transseptal）、6（predicate comparison 表）。

**规模**：抽样 400 份，36 份（9%）带移位特征 → 全库 47,496 份里约 **4,274 份**。和此前测的
「3,729 份有正文但分不出章节」高度吻合。

**恢复的是字母、空格、标点；恢复不了的是数字**——数字用另一套字体，映射是丢失而不是移位。
`CFR Part 870.1280` 解出来是 `CFR Part`，`K263827` 是 `K`。所以 `DocumentRecord.text_was_shifted` 会跟着
sidecar 走，页面必须标注「这段文字是恢复出来的，数字缺失」。

**本轮做到哪一步**：`medradar/radar/pdf_shift.py` + `documents.py` 在分段前解码 + 6 条测试，已部署，
真文件验证 0→7 个 section。

**没做到**：**页面还没变。** `sections` 是采集时写进 sidecar 的，而 `510k_summary_K263827.json` 是旧代码写
的。要看到效果必须回填 sidecar 的 `sections`（读现有 `.txt`，解码，重算，写回，带 `.bak`）。那是下一轮。

**回填前不要声称这一页修好了。** 代码对了，数据还是旧的。


**2026-12-10 更新：回填完成，页面真的变了。**

`tools/backfill_shifted_summaries.py` 跑完全库：

```
看过 48,534 份
  recovered      1,149     ← 恢复了
  not_shifted    2,542
  no_text        1,038
  empty_after      818     ← 解码了，但分段器仍读不出章节
  skipped       42,987
恢复的样本: K133701, K140685, K140847, K141324, K141326, K141521, K141588, K141596 …
```

`/device?query=K141324` 从「卡在我们的分段器」变成：

```
章节构成
153    regulatory_info       Classification Name Drape Surgical · Product Code KKX · Review Panel General Plastic Surgery
4,820  intended_use          Statement HONGYU Disposable Surgical Drapes are devices made of synthetic material...
359    conclusion
2,751  applicant_identity
```

**我的规模估计又错了一次**：抽样 400 份得到 9%，据此推算「约 4,274 份」。真数字是 **1,149**。

差别在判据：抽样时我用「控制空格密度 > 2%」，那会把**任何**用 `\x03` 当空格的 PDF 都算进去，而工具的判据是
「解码后 `split_sections` 真的产出章节」。前者是「看起来像」，后者是「确实有用」。

1,149 / 5,548 = 21%，不是 9% × 全库。**抽样时量的东西必须和最终交付的东西是同一件事。**

**仍然空着的 818 份**（解码成功但分段仍空）是下一层：那些文档的结构不在 `_HEADING_RE` 的十九种模式里。


---

## 2026-12-10 · 已修：`has_text_layer` 曾经只要「够长」就是 true

`K102000` 的 sidecar 写着 `has_text_layer: true`，而那四个页面是 `ScanSnap` 扫出来的——**没有文字层**，
`pdftotext` 独立验证只给 4 个字符。我们那 854 字符是扫描仪字体的残片。

根因在 `medradar/radar/pdf.py`：长度过了 200 就判有文字层。现在多一道可读性判据（ASCII 字母占比 ≥ 45%），
不过关时 `reason = "no_readable_text"`。

**真 PDF 验证**（部署后从 FDA 下载）：

```
K131335  has_text_layer=False  reason='no_readable_text'  11,920 字符 · ASCII 占比 0.270
K263827  has_text_layer=True   reason=None                 16,974 字符 · ASCII 占比 0.616
```

**这一层修的是下一次采集。** 已经存下的 732 份 sidecar 仍是旧结论（`has_text_layer: true` + 噪声文本），
页面靠上一轮的 `GAP_TEXT_UNREADABLE` 兜住，所以读者看到的是对的措辞。

**还有一步没做，而它是这 732 份唯一的出路**：OCR。`tesseract 5.3.4` 在机器上，对 `K102000` 第 2 页
（150 dpi、`--psm 6`）6 秒出结果：

```
Re: K102000
Trade/Device Name: Imagys
Regulation Number: 21 CFR 892.2050
Regulation Name: Picture archiving and communications system
Product Code: LLZ
```

那是 17 个问题里第 1 个的答案（产品是什么），而且带 FDA 自己的分类。成本 732 × 4 页 × 6 秒 ≈ 5.7 小时，
必须分批或用 systemd unit。**在 OCR 跑起来之前，这 732 份页面上仍然只有「二进制噪声」这句说明——那是对
现状的诚实描述，但不是内容。**


---

## 2026-12-10 · 298 份 sidecar 存着一个现在不成立的答案

`backfill_shifted_summaries.py --recompute` 跑完全库：

```
看过 48,534 份
  reparsed       298      ← 不需要解码，现在的分段器直接能读出章节
  no_text      1,038
  empty_after  3,062
  skipped     44,136
```

`K101057` 从「无章节」变成 7 个：

```
1,192  regulatory_info       Class II · Legally Marketed Equivalent Device: TissueLink Solid Cylinder…
  507  intended_use
  287  sterilization
1,748  predicate_comparison  ← 17 个问题里的第 6（与上一代相比的技术变化）
4,091  conclusion
   60  submission_identity
  492  indications
```

**这些 sidecar 从来没有解析问题。** `SECTION_PATTERNS` 后来加过 pre-2013 的字母编号格式和欧洲模板，而
`sections` 是采集时写死的——于是库里存着一个**今天已经不成立的答案**。

**这就是为什么「重跑那个统计」这句话要扩成「重跑那个计算」。** `sections` 是一个缓存，缓存的失效条件是
解析器变了，而没人记过这件事。

**还剩 3,062 份 `empty_after`**：那些重算后仍然空。这一轮的分类给出了它们的构成（974 只有决定信、1,108 后半
是自定义 CID 字体、280 通篇噪声可 OCR、144 太短），其中只有 280 份 OCR 有救，631 份含新判据识别的扫描件。

**下一步不是加正则**，是把 78 + 553 份扫描件 OCR（已验证 6 秒/页），以及确认那 1,750 份里 974 份只有决定信
的，是不是该换一个抓取源。


---

## 2026-12-10 · 已修：`sections` 现在带着算它的代码版本

上一轮找到 298 份 sidecar 存着 `sections: {}`，而当前的分段器不用解码就能把它们分成 2–7 个章节。根因不是
解析能力，是**缓存的失效条件没被记录**——`SECTION_PATTERNS` 后来长过（pre-2013 字母编号、欧洲模板），
存下来的答案不会自己更新，也没有任何东西说「该回填了」。

现在 `SECTION_PARSER_VERSION = 2` 跟着答案走：

* 采集写 sidecar 时写 `sections_parser_version`；
* 回填工具也写；
* `summarise_document` 读到空答案且版本落后时**现场重算**（一次正则，成本可忽略）。

**实测**（部署后，把一份真 sidecar 的版本号去掉）：

```
去掉版本号后: sections=7 个  ['conclusion', 'indications', 'intended_use', 'predicate_comparison']
```

**从此加标题模式不需要人记得跑回填。** 版本号不匹配就重算，这是唯一能让「加一个模式」在 48,534 份文档上
自动生效的机制。

**以后改 `SECTION_PATTERNS`、`_HEADING_RE`、`SECTION_MIN_CHARS` 或 `_FORM_SCAFFOLDING` 时，把
`SECTION_PARSER_VERSION` 加一，并在常量上方的注释里写清这一版加了什么。**

**仍空着的 3,062 份**（重算后仍无章节）这一轮已经分过类：974 只有决定信、1,108 后半是自定义 CID 字体
（不可逆）、280 通篇噪声（可 OCR）、144 太短。**版本机制救不了它们——它们缺的是内容，不是解析。**


---

## 2026-12-10 · 76 份「扫描件」其实是 PDF Portfolio，OCR 也读不出

`tools/ocr_scanned_summaries.py` 建好、部署、跑了两份（`K183524`、`K183613`），都是 `no_sections`。
手动看：

```
pdfinfo K183524.pdf → Creator: Adobe Acrobat Pro 2017 · Pages: 1

tesseract 第 1 页 →
  For the best experience, open this PDF portfolio in
  Acrobat X or Adobe Reader X, or later.
```

**那是 PDF Portfolio** —— 一个装着附件的容器。`pdftoppm` 只能渲染那一句提示，真正的 510(k) Summary 是容器
**里面**的另一个 PDF。

然后量了 78 份「无文字层」的文本长度：

```
76  ≤120（Portfolio 提示页）   K183524(90), K183613(90), K180232(90), K183660(90), K190786(90)
 2  >600                       K101039(5013), K101791(20077)
```

**76 of 78 是 Portfolio，不是扫描件。** 所以「扫描件可 OCR」这个判断对它们不成立——它们缺的不是 OCR，是往
容器里再走一层。

新增 `GAP_DOCUMENT_IS_A_PORTFOLIO`，检测靠那句固定提示 + 长度 ≤200。三个页面现在三种措辞：

```
K183524  document_is_a_portfolio      「PDF Portfolio（一个装着附件的容器）…是我们没有往容器里再走一层」
K102000  text_layer_is_not_readable   「正文读出来是二进制噪声…」
K101791  sections_present_but_not_split「有文件正文…卡在我们的分段器…」
```

**这是同一条纪律的第三次应用**：一个空结果有三种原因（容器没打开 / 文本层坏了 / 标题不认识），而三种原因的
下一步动作完全不同——第一种要解 Portfolio，第二种要重新解析流，第三种才是加模式。**把它们印成同一句话，
读者和下一个维护者都会走错方向。**

**OCR 工具留着**：`K101039`（5,013 字符）和 `K101791`（20,077 字符，法国模板）是另外两类，前者待查，
后者是真的「标题不认识」。但 76 份 Portfolio 不在 OCR 能解决的范围内。


---

## 2026-12-10 · Portfolio 能打开，但打开的文本没有落成 `.txt`

`tools/extract_portfolio_summaries.py` 在 `K183524` 上成功：`pdfdetach -list` 列出三个附件，
`K183524.510kSummary.Final_Sent001.pdf` 提取出来是 3,839 字符可读文本：

```
VITEK® 2 AST-GN Delafloxacin
Traditional 510(k) Submission
510(k) SUMMARY
Submitter's Name: bioMérieux, Inc.
Address: 595 Anglum Road, Hazelwood, MO 63042
B. Device Name:
Formal/Trade Name: VITEK® 2 AST-GN Delafloxacin
Classification Name: 21 CFR 866.1645 Fully Automated Short-Term Incubation Cycle Antimicrobial
                     Susceptibility System
```

**这是 17 个问题里第 1 个的完整答案，而这一页之前只有一句「我们没有往容器里再走一层」候选。**

另外补了版本 3 的两个模式（`B. Device Name:`、`C. Predicate Device:`），本地用真实结构验证：同样的文本
从 1 个 3,660 字符的大块变成 **7 个章节**，含 `device_names` 和 `predicate_device`。

**但页面上 `K183524` 仍然只显示 1 个章节。** 根因：

* 提取工具把文字写进了 sidecar 的 `sections`，**没有写进 `.txt`**；
* 版本重算读的是 `.txt`，而那份 `.txt` 还是那句 Acrobat 提示；
* 于是重算得到空结果，保留原来的单块。

**所以「版本机制」对 Portfolio 这一类是无效的**——它假设 `.txt` 是真相的来源，而 Portfolio 的 `.txt` 从头到尾
就是那句提示。真正的修法是提取时**同时写出内嵌 PDF 的文本到 `.txt`**（并在 sidecar 记
`text_source="portfolio_pdf"`）。那是下一轮的第一步，一行代码，但没有它，版本 3 的模式加得再对也到不了这一页。

**顺带一个教训**：我这一轮先加模式、后验证页面，中间隔了一次部署。如果我先在 `K183524` 上读完页面再决定改什么，
会发现「1 个章节」这个现象和模式无关。


---

## 2026-12-10 · 75 份 Portfolio 全部打开，页面从 0 个章节到最多 10 个

上一轮提取工具把文字写进了 `sections`，却没写进 `.txt`，而页面的版本重算读 `.txt`——于是模式加对了、
页面没变。这一轮补上那一行：

```
提取后同时写 510k_summary_<K>.txt  ← 页面读的就是它
```

`K183524` 的 `.txt` 从「请用 Acrobat 打开」变成 3,839 字符的真摘要，页面随之变成 3 个章节
（`applicant_identity` / `device_names` / `predicate_device`，其中 `predicate_device` 带着前代批文号
**K172731**）。

然后跑全量：

```
疑似 Portfolio 共 76 份 · extracted 75 · no_sections 1
```

`K180232` 从 0 个章节到 **10 个**：

```
356  applicant_identity   ·  347 regulatory_info  ·  126 device_names
1,213 predicate_device    ·  1,228 intended_use  ·  504 sterilization
  60 biocompatibility     ·  246 performance_data ·  202 substantial_equivalence
 382 conclusion
```

**这是这条线上第一次真正的交付**：76 份文件的内容**从来就在那里**，只是在容器里，而我们三层（提取 / 存储 /
读取）各差一步。三轮才走完：`pdfdetach` 能取 → 取出的文字要成为 `.txt` → 页面才会用它重算。

**磁盘要盯**：`7.1 G` 剩余（88%），PDF 缓存在 `/srv/medradar/intel/pdf_cache`。76 份约 40 MB，不成问题，但
如果以后扩到全库扫描件，缓存要设上限。


---

## 2026-12-10 · 那 553 份不是 Portfolio，是真扫描件；OCR 读出来了

抽样 8 份「`has_text_layer=True` 但文本是噪声」的，全部 `pdfdetach -list → 0 embedded files`——**不是容器**。
用 `pdftotext` 独立验证 `K100011`：

```
Creator: ScandAll PRO V1.7 · Producer: Adobe PDF Scan Library 2.3 · 5 页
pdftotext → 5 个字符
我们存的  → 433 字节的 \x14\xc3\x93!\xc3\x87…
```

**真扫描件。** 所以 OCR 是唯一的路，`pdfdetach` 无效。

**修了两个 bug 才让它跑起来**，都是同一个形状：

1. **OCR 结果只写 `sections` 不写 `.txt`** —— 和上一轮 Portfolio 提取器一模一样。页面读 `.txt`，所以结果到不了读者。
2. **`_needs_ocr` 信任 `has_text_layer`** —— 那个标志对这 553 份是错的。改成看**文本本身**的 ASCII 字母占比。

修完后 `K100011`：

```
.txt: 433 字节噪声 → 5,763 字节可读文本
页面上: 0 个章节 → 8 个
  applicant_identity 310 · regulatory_info 93 · predicate_device 54 · submission_identity 57
  device_description 731 · indications 2,427 · biocompatibility 884 · conclusion 762
  规格: flow 15 L/min（从 OCR 文本提取）
```

**`indications` 2,427 字符是 17 个问题里第 1 个（解决什么临床问题）的答案**，而这一页之前只有「二进制噪声」。

**规模与成本**：553 份 × 2 页 × 6 秒 ≈ 1.8 小时。必须分批（每轮 100 份 ≈ 20 分钟）。缓存目录
`/srv/medradar/intel/pdf_cache` 会增长，磁盘现在剩 7.1 G。

**同一轮里同一个 bug 出现在两个工具里**（Portfolio 提取器、OCR 工具），因为它们是同一周写的、都只想着
`sections`。**下次写任何「把外部内容变成章节」的工具，第一行就该问：页面读的是哪个文件。**


---

## 2026-12-10 · OCR 有了 owner，而它第一次跑就 `PermissionError`

新 unit `medradar-ocr-summary.service` + `.timer`（四次日跑，每次 120 份 × 2 页）。部署后立刻手动触发，
1 分 45 秒后 **failed / exit-code 1**：

```
PermissionError: [Errno 13] Permission denied: '/srv/medradar/intel/pdf_cache/K101626.pdf'
```

根因不是磁盘满、不是 OOM（515 MB 峰值，`MemoryMax=900M`）、不是网络：

```
drwxr-xr-x 2 root root      /srv/medradar/intel/pdf_cache     ← 我手动跑的时候用 root 建的
drwxrwxrwx 2 medradar medradar  /srv/medradar/intel/corpus510k   ← 语料目录是对的
```

`chown -R medradar:medradar` + `chmod 750` 之后立刻恢复：`sudo -u medradar touch` 可写，unit 状态
`activating`，缓存从 84 个文件长到 98 个。

**这是「谁跑它、从哪儿跑」的第三问：以谁的身份跑。** 前两问（有没有 unit、unit 能不能启动）都通过了——
enabled、list-timers 有下次运行、手动 `systemctl start` 也真的开始跑了——但它跑到第 13 份才撞上权限墙，
因为前 12 份的 PDF 已经在我手动测试时缓存好了（root 属主、可读即可）。

**教训**：一个 unit 第一次真跑时，**缓存目录、输出目录、临时目录的属主都要按 unit 的 `User=` 检查**，不能只
检查它自己的目录。`PrivateTmp=yes` 让 `/tmp` 免于这个问题，但 `/srv/medradar/intel/pdf_cache` 是我手工造的，
systemd 不管它。

**当前状态**：`需要 OCR 的共 545 份 · 本次处理 120`，四次日跑各 120 份，约一天半覆盖完。每份结果写
`sections` **和** `.txt`，`text_source="ocr"` 标在页面上。


---

## 2026-12-10 · 两种编号格式，20,201 字符从零章节到四个

那 3 份被 `text_source=ocr` 挡住的 sidecar 各不相同：

```
K183332  .txt=90 B      Portfolio 提示页，但被标记成 ocr（旧工具的痕迹）
K101039  .txt=5,035 B   Shimadzu，ASCII 占比 0.745
K101791  .txt=20,212 B  ROSA Surgical Device（MedTech S.A），占比 0.760
```

后两份**文本完全可读**——之前的 OCR 写对了 `.txt`，缺的是标题模式。看它们的标题：

```
K101791（欧洲模板）:  2 Device name :   3 Predicate devices   4 Description
                     6 Performance data  7 Substantial equivalence
                     ← 裸数字，没有 `.` 或 `)`

K101039:             Section XI. INDICATION FOR USE
                     ← 罗马数字前缀
```

`_HEADING_RE` 只接受 `(?:\d{1,2}|[A-Z])[.)]` ——**必须有分隔符**。所以两种真实格式都隐形。

改成三种形式并存：`1.` / `B.`、裸数字 `2 `、`Section XI.`。安全边界靠「后面必须跟已知标题词」——交替
串本身就是下一段，`2 of 3`、`4 5 mm`、`Page 2 of 45` 匹配不到（已用反例验证）。

`SECTION_PARSER_VERSION` → 4。部署后 `K101791` 现场重算：

```
3,589   device_names           Rosa Surgical Device · 21 CFR 882.4560 · Stereotaxic Instrument · Product Code HAW
2,920   predicate_device
2,190   performance_data
10,549  substantial_equivalence
```

那是 17 个问题里第 1 个的完整答案（产品名、分类、法规号、产品码），来自一份 20,201 字符、之前显示
「卡在我们的分段器」的法国模板摘要。

**`K183332` 另办**：它的 `.txt` 只有 90 字节的 Portfolio 提示页，却被标成 `text_source="ocr"` ——
`_needs_ocr` 因此永久跳过它。应交给 `tools/extract_portfolio_summaries.py`，那是容器不是扫描件。


---

## 2026-12-10 · 「标了 ocr 就是做过」这条不成立了，而 `K183332` 换来一个新答案

第 34 轮结尾说 `K183332` 被 `text_source="ocr"` 永久跳过。这一轮让两个工具都去查**证据而不是标签**：

* `_needs_ocr`：标了 `ocr` 但 `.txt` 小于 200 字节 → 重新考虑（那次「OCR」什么也没读到）
* 提取器：不再因 `ocr` 标签提前跳过，交给 `_is_portfolio` 从文本判断

`K183332` 于是被交给提取器。容器里有三个附件（`510kSummary` / `IFU` / `Letter.SE`），第 1 个提取出来
**5,690 字符可读**：

```
BRAXX Biotech Co. Ltd
Traditional 510(k) Notification:
Esophageal Brachytherapy Applicator
Section 5 510(k) Summary
```

**那是产品身份——食管近距离放疗施源器，BRAXX Biotech。** 但 `split_sections` 返回空，而这次不是正则的错：

```
5,683 字符 · _HEADING_RE 命中 0
含 device description / indications / substantial equivalence 的行：0 条

可见的只有：Section 5. 510(k) Summary
后半段落：  3RSXODWLRQ（Population 的 +29 移位）· 3HUIRUPDQFH（Performance）
```

**这份摘要不用 21 CFR 807.92 的标题体系**，它用 `Section 5.1`、`5.2` 这样的编号，而后半段落又是 +29 移位
（`3RSXODWLRQ` 解出来是 `Population`）。所以它是**不标准结构 + 局部移位**，两者叠加。

**本轮做到的**：`K183332` 不再被永久跳过；提取器多了一条对 `ocr` 标签的怀疑。**没做到的**：那份摘要仍然
没有章节——它缺的不是一个模式，是一份**按章节写的**摘要。

**这条线到此为止的判断**：600 余份「无章节」里，能被正则救回的已经救完（版本 2/3/4 共补了 298 + 1,149 +
75 + 1 + 若干）。剩下的按证据分三类，各有各的出路，**没有一类是「再加一个模式」**：

| 类别 | 数量（实测） | 出路 |
| --- | --- | --- |
| PDF Portfolio | 76 | 已解决（提取内嵌 `510kSummary`） |
| 真扫描件 | ~545 + 553 | OCR，unit 每 6 小时跑 120 份 |
| 只有决定信 / 不标准结构 / CID 字体 | 约 2,700 | **无解**：内容不在那里，或编码不可逆 |

**下一轮不该再找模式。** 该回到那两条验收线本身：判据 002（每天早晨 10 分钟）和最终判据（工程师是否愿意
先打开它）。这一段已经连续 15 轮在修文档解析，而用户的动作是「查一个竞品型号」——那个动作的上游还有
17 个问题里的 13 个没有页面。


---

## 2026-12-10 · `FARA DRIVE+` 不是一个通用词，只是语料里没人提

`/device?query=K263827` 的「相关论文」一节说：

```
没有数据，原因：这个名称里只有通用词（如 spinal、system），无法定位到具体论文
only_generic_words_in_this_name
```

实测 `papers_for_tokens` 对这个名字返回的东西，和那句话相反：

```
tokens        ['fara', 'drive', 'steerable', 'sheath']
distinctive   ['fara']            ← 有区分度的词，语料 0 篇
generic       ['drive', 'steerable', 'sheath']
papers        0
```

**`fara` 是 discriminating term**，语料里确实没有它——那是「没命中」，不是「这个名字没有可检索的词」。
`device_view.py` L1642 看到 `generic_terms` 非空就报 `GAP_NO_PAPER_GENERIC`，**即使 `usable` 非空**。

修法一行：只在 `result["terms"]` 也为空时才报「只有通用词」。

页面现在说：

```
没有数据，原因：已入库的论文里没有提到这个名称
no_paper_mentions_this_device
```

**两句话的差别不是措辞，是谁的问题。** 第一句告诉读者「你的产品名太泛了，搜不出来」——把语料覆盖不足说成
命名缺陷。第二句是事实：我们抓的论文里没有它。

---

## 2026-12-10 · 用 17 个问题给 `/device?query=K263827` 打分

页面 5 节、3,910 字符。按创始人的 17 问逐条：

| # | 问题 | 页面能答 | 依据 |
| --- | --- | --- | --- |
| 1 | 产品是什么、解决什么临床问题 | **能**（部分） | §1 `device_description`：`used to facilitate access to the vasculature and into the chambers of the heart` |
| 2 | 核心工作原理 | **能**（部分） | §1 同段：`rotating Actuator Knob that enables a single plane unidirectional deflection` |
| 3 | 由哪些功能模块/关键部件组成 | **能**（部分） | §1 同段：`integral hemostasis valve`、`three-way stopcock`、`distal vent holes`、`dilator` |
| 4 | 采用什么技术路线 | **能**（部分） | §1 `predicate_comparison`：`rely on transfer and use of mechanical energy` |
| 5 | 公开技术参数 | **能**（弱） | §1「厂家自己写的规格」——这一份 0 条 |
| 6 | 与上一代相比的技术变化 | **能** | §1 `predicate_comparison`（Table 1，逐项 Identical/差异） |
| 7 | 新材料/新结构/新算法/新工艺 | **不能** | 无对应 section |
| 8 | 哪些论文直接研究它 | **不能** | §5 语料 0 篇（已如实说） |
| 9 | 哪些论文解释其基础原理 | **不能** | §5 目前不区分「直接研究」与「基础原理」 |
| 10 | 哪些专利可能相关 | **能**（公司级） | §4 受让人匹配 9 件，**已说明是受让人匹配** |
| 11 | 有否证据证明专利实际应用于它 | **不能** | 无对应 section |
| 12 | 临床前实验、性能测试、临床试验 | **部分** | §1 `performance_data` + §3 在研试验 855 项 |
| 13 | FDA 依据什么证据批准 | **能** | §1 `substantial_equivalence`（对 K172090 主张等同） |
| 14 | 公开故障召回与技术风险 | **能**（有边界） | §2：这台设备 0 条 + 同产品码 428 条，并说明「不是这台设备的记录」 |
| 15 | 采用不同技术路线的直接竞品 | **不能** | 只有「同产品码下注册最多的公司」= 背景，不是竞品对比 |
| 16 | 哪些技术信息仍未知 | **部分** | 每个空缺带原因码，但没有汇总的「还不知道的」清单 |
| 17 | 代际变化 | 同 #6 | — |

**结论：能答 9 条（其中 5 条只是部分），不能答 5 条，部分 2 条。**

**下一个该补的是 #15「采用不同技术路线的直接竞品」。** 理由：

* 它是研发工程师研究竞品时**第一个会问**的问题——「除了这条路，还有谁在走别的路」；
* 数据**已经在库里**：`gudid` 有同产品码的设备、`reference_slim.db` 有 42,518 份 510(k) 摘要（其中 37,781 有
  章节），而 `device_description` 里的技术路线词是可以取出来的；
* 它不需要新采集源，只需要把已有的两样东西连起来；
* 而 #7/#11 需要新材料/工艺/专利实施证据，那些**公开资料里可能根本不存在**，做了也可能只是把推测包装成事实。

**所以下一轮做 #15，不做 #7 和 #11。** 后者不是工程问题，是证据可得性问题。


---

## 2026-12-10 · #15「不同技术路线的竞品」做不了，卡在关联而不是代码

上一轮决定做 #15，理由是「数据已经在库里」。查完发现**理由错了**：

```
510k_index.json     5 条（不是我以为的 42,518 —— 那是 sidecar 数量，我记错）
udi_device DRA      187 台：MEDTRONIC 的 DLP、ABBOTT 的 MITRACLIP 与 STEERABLE GUIDE CATHETER
页面显示 DRA 第一名   1 台：CENTERPOINT SYSTEMS LLC
```

187 和 1 之间的差不是 bug，是 `_code_peers_block` 的统计口径：它只数**已关联 510(k) 批文**的设备，而
L3846 自己就写着「这两项只统计已关联批文的设备」。DRA 的 187 台里，只有 1 台关联到了批文。

**为什么关联不上**：`udi_device` 的列是 `device_key / di / brand_name / company_name / labeler_duns /
version_or_model / catalog_number / product_codes / gmdn_name / publish_date` —— **没有 K 号**。GUDID 本身不带
510(k) 编号，要做这个关联得靠厂家名 + 产品名 + 日期的模糊匹配，或者 FDA 的另一种导出。

**所以 #15 的真实状态**：
* 「同一产品码下还有谁」这一段**已经在页面上**，并且**诚实**（它说自己只数有关联批文的设备，见 L3846）；
* 真正的「不同技术路线对比」需要两类信息之一：**同品码设备的描述文本**（要关联到批文）或**人工标注的技术路线**；
* 前者卡在 GUDID 无 K 号，后者是推断，纪律不允许包装成事实。

**这是这 17 轮里第一次遇到「做不了是因为源数据不包含这个键」而不是「我们的代码错了」。** 前三类（Portfolio、
扫描件、标题模式）都是我们的问题；这一类不是。

**如果一定要做 #15，代价是**：为 187 台 DRA 设备逐一做 `brand_name + company_name` 对 `550k` 摘要的模糊匹配，
然后用 `device_description` 的首句。那会产生**大量假阳性**（`MITRACLIP` 和 `STEERABLE GUIDE CATHETER` 都是
Abbott 的 DRA，但它们一个是治疗器械一个是通路器械，同名公司+同品码不构成竞品关系）。**纪律明说不得把关键词
命中包装成直接关系**，所以那条路是关着的。

**下一轮改做能做的**：17 问里 #16「哪些技术信息仍未知」现在是「部分——每个空缺带原因码但没有汇总」。那是**纯
渲染工作**，数据全在 `DocumentSummary.gap` / `FailureHistory.gap` / `PatentHistory.gap` / `PaperHistory.gap` /
`TrialHistory.gap` 里，而读者要在五节里各找一遍才知道哪些不知道。**汇总是真实的体验改善，且不虚构任何事实。**


---

## 2026-12-10 · #16 补上：一页之内看到「哪些还不知道」

`/device?query=K263827` 现在末尾多一节：

```
哪些信息仍未知
下面是这一页「因为读不到而没有内容」的部分，每一条都带原因码。
汇总只收各节自己已经声明的空缺，不从沉默推断。

哪一节        为什么空着
故障与召回     已扫过的窗口里没有这台设备的失效记录      no_failure_in_swept_window
论文          已入库的论文里没有提到这个名称            no_paper_mentions_this_device
```

**这一段只汇总各节自己已经声明的 `gap`**，不推断：一个 source 没有 gap 也没有行，那由它自己那一节说明，
在这里编一个理由就是这条函数给不出的断言。没有 gap 时它说：

```
这一页的五节都有内容，没有一项因为读不到而空着。
这不等于全部已知——公开资料里没有的东西，我们也不会出现在任何一节里。
```

**17 问的状态更新**：#16 从「部分」变「能」。现在能答 10 条（其中 5 条部分）、不能答 4 条（#7 新材料工艺、
#8 直接论文、#9 基础原理、#11 专利实施、#15 竞品对比——其中 #15 卡在源数据无 K 号）。

**剩下 4 条不能答的，只有一条有工程出路**（#9：`§5` 现在把「直接研究」和「基础原理」混在一个数字里，
可以按论文标题里是否出现品牌名分开）。#7、#11、#15 都是证据可得性问题，不是代码问题。


---

## 2026-12-10 · #9 补上：「标题提到」和「正文提及」分开了；而 105 条最强证据被一个 early return 丢掉

`PaperHistory.direct` 的注释从 ENG-238 起就写着「与 recent（全文提及）是两种主张，页面分开显示，不合并成「N 篇」」——
**而页面从来没读过这个字段**。两处都要修：

**① 页面没渲染。** 加了一段「N 篇标题直接提到这台设备」，并写明与「正文提及」不可相加。

**② 更严重：`direct` 只在 `papers > 0` 的分支里赋值。** 实测 `/device?query=MITRACLIP`：

```
paper_device_link  match_level='title'   MITRACLIP 14 条
页面显示                                  「已入库的论文里没有提到这个名称」
```

因为 `MITRACLIP` 的**全文**提及是 0 篇，走了 `papers == 0` 的 gap 分支，而 `direct=_title_paper_links(...)`
写在 `papers > 0` 的 return 里。**语料里最强的那类证据被一个 early return 丢掉了。**

修法：`_direct_links = _title_paper_links(...)` 提到函数开头算一次，四个 return 分支全部带上。

部署后 `/device?query=MITRACLIP`：

```
5 篇标题直接提到这台设备
2026 41315113  Resolution of severe SAM-related mitral regurgitation in sigmoid septum by MitraClip…
2026 41857799  Comprehensive Nursing Management of Anticoagulation and Heart Failure Surveillance…
2026 41882890  Impact of Change in the Left Ventricular Ejection Fraction…
2026 41973195  Clinical Outcomes of Percutaneous Mitral Valve Repair with Mitraclip…
2026 42099479  When to prefer MitraClip over cardiac surgery.
```

**从「没有提到这个名称」到 5 篇直接研究。**

---

## 2026-12-10 · 那 105 条 title-level 里只有 14 条能到页面，因为 gudid 用的名字不同

`paper_device_link` 里 105 条 `match_level='title'` 的品牌分布：

```
WATCHMAN         20 条   gudid 里有 0 台
MICRA            18 条   gudid 里有 0 台
FREESTYLE LIBRE  16 条   gudid 里有 0 台
MITRACLIP        14 条   gudid 里有 13 台     ← 唯一能连上的
POLARX           12 条   gudid 里有 0 台
AMPLATZER        11 条   gudid 里有 0 台
FARAPULSE        10 条   gudid 里有 0 台
```

9 个品牌里 8 个在 `udi_device.brand_name` 里查不到同名字符串（`WATCHMAN` 注册时可能写成 `WATCHMAN FLX`，
`FARAPULSE` 可能写作 `FARAPULSE PFA SYSTEM`）。所以 #9 的渲染做对了，**但数据只覆盖 1/9 的品牌**。

**这不是渲染问题，也不是抓取问题**：`paper_device_link` 的 `brand` 来自论文侧的品牌词，`udi_device.brand_name`
来自 UDI 注册，两者拼写体系不同。要让它们对上需要一层品牌别名表——那是数据工程，不是这一轮能做的。


---

## 2026-12-10 · 注册名带 `™`/`®`，论文侧不带——105 条里的大多数现在能到页面了

`links_for` 原来只做 `lower(brand) = lower(?)` 精确匹配。两边拼法本来就不同：

```
paper_device_link.brand   WATCHMAN           ← 论文侧的品牌词，光秃秃
udi_device.brand_name     WATCHMAN FLX™ Pro  ← 注册侧写全了型号
```

实测 8 个品牌里 7 个在 gudid 里**有**设备，只是名字带符号和变体：

```
WATCHMAN    31 台  WATCHMAN FLX™ Pro / WATCHMAN FLX™ / WATCHMAN® / WATCHMAN® Access System
MICRA        7 台  Micra™ / Micra™ AV / Micra™ AV2
POLARX       4 台  POLARx™ / POLARx™ FIT
AMPLATZER  183 台  Amplatzer™ / AMPLATZER™ / Amplatzer Piccolo™
LINQ        26 台  Reveal LINQ™ / LINQ II™
AZURION     22 台  Azurion
FREESTYLE  210 台  FREESTYLE®(Medtronic 38) / FreeStyle(Abbott 10) / FreeStyle InsuLinx
FARAPULSE    0 台  （gudid 里真的没有）
```

修法：SQL 加第三条条件 `? LIKE lower(brand) || '%'`（**注册名以论文侧品牌词开头**），并先去掉注册名里的
`™`/`®` 再比。

**只用前缀，不用子串**：子串会把 Medtronic 的 `FREESTYLE®`（38 台髋关节植入物）连到 Abbott 的
`FreeStyle`（血糖仪）——不同公司的不同产品。

部署后实测：

```
/device?query=WATCHMAN FLX   5 篇标题直接提到  「Watchman FLX versus Amplatzer amulet for LAA occlusion…」
/device?query=Amplatzer      5 篇标题直接提到  「Watchman FLX versus Amplatzer amulet…」「Real-world outcomes of L…」
/device?query=Azurion        1 篇标题直接提到  「Feasibility and Usability of Head-Mounted Display AR…」
```

**`/device?query=Micra` 暴露了另一类问题**：它显示「24 篇 · 设备名匹配，命中词：cardinal、cardinalhealth、
sba24micra」。`sba24micra` 含 `micra` 是对的，但 `cardinal` 不含——那是 `version_or_model` 里带进了别的词，
属于 token 选择的问题，不是 `links_for` 的问题。**下一类要修的是「哪些 token 该进查询」，不是匹配方式。**

**FARAPULSE 是个干净的「查不到」**：gudid 里 0 台（`LIKE '%FARAPULSE%'` 返回 0），所以它的 10 条 title-level
论文到不了任何设备页。那是注册表没收录这个品牌，不是我们的 bug。


---

## 2026-12-10 · `Micra` 曾解析到 Cardinal Health 的产品，因为型号索引抢在品牌名之前

实测 `/device?query=Micra`：

```
修前: CARDINAL HEALTH · SBA24MICRA · 相关论文「24 篇，命中词 cardinal、cardinalhealth、sba24micra」
修后: MEDTRONIC, INC. · Micra™ · 型号 MC1VR01US · 产品码 PNJ · 5 篇标题直接提到
```

**上一轮我判断这是「token 选择问题」，那是错的。** 词选是对的——`cardinal`、`cardinalhealth`、`sba24micra`
确实是 `CARDINAL HEALTH / SBA24MICRA` 那台设备的正确标识。**错的是解析到了另一台设备。**

根因在 `resolve()` 的**顺序**：

```python
if not refs:
    fts_rows, model_fts_usable = _model_fts(reference, text, limit)   # 型号 FTS
    if fts_rows:
        add(fts_rows, "version_or_model")
...
if not refs:                       # 品牌名搜索在这里
    ...
```

`_model_fts('Micra')` 在 `version_or_model` 里命中了 `SBA24MICRA`（子串），`refs` 变成非空，于是**下面每一个
`if not refs:` 保护的名称路径全部跳过**。品牌名搜索从来没跑。

**规则**：型号里有数字，品牌名通常没有。所以型号索引只在查询**含数字**时先问——那正是这个函数末尾
`identifier_shaped` 已经对 COLLATE NOCASE 兜底做过的事，只是 FTS 这一支漏了。

改完 L613 的纯字母兜底仍然在（品牌名无匹配时才查型号），所以 recall 不变。

**这也是一个「一个数在对错的题目上」的新变体**：`24 篇` 这个数字对 `SBA24MICRA` 是准确的，只是它答的是
另一个问题。读者看到的是「Micra 的论文」，拿到的是「某根 Cardinal 导管耗材的论文」。


---

## 2026-12-10 · #5 公开技术参数：`K133006` 从「没有这一节」到 27 条

`SPEC_SECTIONS` 只读六个章节名：

```
device_description, indications, principles_of_operation,
specifications, technical_description, measurand
```

实测 `K133006`（G.N.S neoLaser 的激光系统）：

```
device_description   1,676 字符 · 3 个带单位数值   (980nm, 1064nm, 1470nm)
intended_use         3,783 字符 · 26 个             (810nm, 808nm, 1064nm, …)
performance_data     4,777 字符
```

**那 26 个在 `intended_use` 里，而它不在元组中。** 页面上于是完全没有「厂家自己写的规格」这一节。

加上 `intended_use`、`performance_data`、`bench_testing` 之后：

```
厂家自己写的规格 — 本次提取 27 条，丢弃 0 条
length    810 nm、808 nm、1064 nm、980 nm、1470 nm、0.7 mm
time      2.5 s、30 s
power     5 mW、1 mW
voltage   240 V
frequency 63 Hz、60 Hz
mass      3.5 kg、8 kg、3 kg
```

**那是 17 问第 5 条的答案**，而这一页之前一个字都没有。

`performance_data` 尤其重要：厂家的**台架实测**（爆破压力、流量、拉伸强度）就在那里，而那正是「公开技术参数」想问的。
加入它的风险是「统计计数被当成规格读」，由 `extract_parameters` 的物理不可能性过滤兜住，而且它会报告丢弃了多少条
（这一份是 0 条）。

**全库规模**：44,632 份有章节的 sidecar 里，12,577 份（28%）正文含带物理单位的数值。之前只有那些数值恰好落在六个
章节名里的设备被读到过。


---

## 2026-12-10 · `" of 2"` 匹配了 `"output of 220 Watts"`，一条规格都没提出来

抽样 20 份有 `performance_data` 的设备验证噪声率，结果 **0/20 出现统计计数** —— 所有抽取的量都是物理量
（length / mass / power / voltage / frequency / temperature / pressure / volume / current / gauge）。
上半段的怀疑不成立，改动安全。

但抽样同时暴露了另一件事：`K250657`（`gi2000 Electrosurgical Generator`）提取出 0 条，而它的
`indications` 里明明写着：

```
Both offer monopolar and bipolar modes at approximately 350 kHz and a maximum power output of 220 Watts.
```

逐层查：

```
PATTERN.search('350 kHz')        → 350 kHz          ← 正则会匹配
normalise_unit('khz')            → ('kHz','frequency')
_is_clinical_statistics(clause)  → False
_is_boilerplate(clause)          → **True**          ← 被这里丢掉
implausibility(...)              → None
```

`BOILERPLATE_MARKERS` 里有 `" of 2"`（页码 `2 of 12` 的片段），而 **`"output of 220 Watts"` 里含 `"of 2"`**。
一条真实规格被一个页码标记过滤了，而且 `rejected` 计数为 0——因为它走的是「跳过」而不是「拒绝」，
所以连「丢弃了多少条」都看不出来。

修法两处：

1. `BOILERPLATE_MARKERS` 的 `" of N"` 全部加尾随空格；页码形态本来就有 `"page "` 前缀兜着，所以
   `1 of 12` 仍被过滤，`output of 220` 不再被误伤。
2. `UNITS` 只有 `w`/`mw` 两个符号，**没有 `watt`/`watts`** ——厂家写全称和写符号一样常见。补
   `watt`/`watts`/`kw`/`kilowatt`/`kilowatts`，并给 `kW` 补 `PLAUSIBLE` 区间（否则新加的单位会被
   「物理上不可能」丢掉）。

部署后 `/device?query=K250657`：

```
厂家自己写的规格 — 本次提取 4 条，丢弃 0 条
frequency  350 kHz、350 kHz
power      220 W、110 W
```

**那是电外科发生器的核心参数**（工作频率与两档输出功率），而这一页之前是空的。

**这一轮的模式值得记**：上一轮我加的 `intended_use` 让 `K133006` 出了 27 条；这一轮才发现**同一份语料里
还有一个更早的过滤器在挡住另一批**。抽样不只是为了验证「我刚做的改动有没有噪声」，它也顺手暴露了
「原本就在那里的东西为什么是空的」。


---

## 2026-12-10 · 那 9,338 份「有数值却 0 条」的规格，一份可救的都没有

第 45 轮发现 `" of 2"` 会吃掉 `"output of 220 Watts"`，那种缺陷**不报错、不进 `rejected`、页面只显示「0 条」**。
这一轮写探针把这一类的存量一次列出来。

全库（44,632 份有章节的 sidecar）：

```
抽出规格             23,451
0 条 · 正文无数值    19,578   正确：那份摘要没写参数
0 条 · 正文有数值     9,338   ← 待查
```

`K242531` 有 349 个可匹配数值却是 0 条，逐层查：

```
boilerplate  2
clinical   347     ← 全是 `72.9%` 这类临床结果
ok           0
```

`_is_clinical_statistics` 过滤是对的。抽 30 份统计原因分布：

```
clinical 31 · boilerplate 24 · ambiguous 14 · implausible 3 · ok 0
```

**没有一份有 `ok > 0`。** 也就是说那 9,338 份的「0 条」**全部是正确的**——它们的数字是临床结局、页面模板、
物理上不可能的制品、或没有说明对象的裸百分比。

**这条结论本身有价值**：`规格 0` 在那 9,338 页面上是「这份摘要确实没写参数」，不是「我们没读出来」。
而第 45 轮修的那两个缺陷（`" of 2"` 前缀、缺 `watt`/`watts`）在此之前一直被误当成前者。

探针落在 `tools/probes/probe_empty_specs.py`，`--show-recoverable` 会打印每一个「本该保留却被丢掉」的值。
**它是回归信号**：改 `UNITS` / `PLAUSIBLE` / `BOILERPLATE_MARKERS` / `_is_clinical_statistics` / `SPEC_SECTIONS`
前后跑一次，`ok` 从 0 变成非 0 就说明改坏了。

**探针自己也有一个「量错对象」的 bug 并当场修掉**：`--limit 500` 原本取字母序前 500 个文件，而 `K0xxxxx` 与
`K99xxxx` 大多没有 sections，于是输出「看过 0」。现在 `--limit` 数的是**实际读过有 sections 的份数**。


---

## 2026-12-10 · 页面第一行写着「厂商未知」，而摘要第一行就是公司名

`/device?query=K133006` 的顶部：

```
K133006
厂商未知
```

而同一份 sidecar 的 `applicant_identity`：

```
G.N.S neoLaser Ltd.
Ha'Eshel St. 7, 38900, Caesarea ISRAEL, P0 Box 3203
Contact: Gil Shapira, CEO
```

链路：`_ref_from_corpus` 用 `company_name=info.get("applicant")` 构造 `DeviceRef`，而 `_corpus_identity`
**从来没有设过 `applicant` 这个键** —— 它的 `info` 只有 `identifier / status / text_chars / has_sections / url`。
所以对每一份「注册表里没有、只有语料」的批文，`info.get("applicant")` 都是 `None`，页头永远显示「厂商未知」。

修法：从**已解析的 `applicant_identity` section** 取第一行（那是分段器对这个问题的答案，且 sidecar 已在内存里，
零额外 IO）；没有 sections 的文档才退回到标签驱动的 `_CORPUS_APPLICANT`（`Applicant:` / `Submitter:` /
`Applicant Name:`）。

部署后：

```
K133006 · G.N.S neoLaser Ltd.
面包屑：首页 › G.N.S neoLaser Ltd. › 这台器械
```

**对一个要研究竞品的工程师，第一行不知道是谁做的，等于这一页没开始。** 而这个信息一直在文件里。

**同时确认 #5 的两次改动生效**：`K133006` 的规格从 27 条变成 **32 条**（`power 8 W、20 W、5 mW、1 mW` 那几条
是第 45 轮加 `watt`/`watts` 之后才被读到的）。

**顺带查清一件事**：`_is_boilerplate` 与 `_is_clinical_statistics` **只被 `specs.py` 自己调用**（L333/L336），
没有在 trials / patents / papers 别处静默过滤的风险。所以第 45–46 轮那个 class 的缺陷范围就是 specs 一条线。


---

## 2026-12-10 · 索引不是 5 条，是 129,462 条——而我第 37 轮数错了

上一轮末尾我怀疑 `publish_date` 没填。查下去发现了一件更要紧的事：

```
510k_index.json   31,060,176 B
顶层键            generated_at / source / window / total_declared / records
total_declared    129,462
records           129,462 条，100% 有 decision_date
```

**我第 37 轮说「510k_index.json 只有 5 条」——那是我数了顶层键。** 真实记录在 `records` 下，`_load_index`
也一直正确读的是 `records`。所以那一轮我据此得出的「#15 竞品对比做不了，因为只有 1 台关联批文」**理由错了**
（结论可能仍对，但不是我说的那个原因）。

**这是「一个数在对错的题目上」的第四次，同一段代码内。**

`K133006` 在索引里：

```json
{"decision_date": "2014-04-17", "device_name": "NEOV DIODE LASER FAMILY",
 "applicant": "G.N.S Neolaser , Ltd.", "product_code": "GEX",
 "date_received": "2013-09-25", "decision_code": "SESE", "statement_or_summary": "Summary"}
```

`DocumentSummary` 只用了前三个。**`decision_code` 与 `date_received` 一直没上页面。**

---

## 2026-12-10 · 17 问第 13 条：FDA 依据什么证据批准——现在有机器可读的答案

`decision_code` 在 129,462 条里的分布：

```
SESE  126,486   实质等同
SN        991   实质不等（被拒）
SESK      499   实质等同（特殊控制）
DENG      495   不批准
SESU      434   实质等同（器械未在美国上市）
SEKD      252 · ST 226 · SESD 34 · SESP 30 · PT 14
```

**`SN` 991 条对一个研究竞品的工程师是最有用的一类**：它说这条路被试过并被拒了。而页面之前只能靠 §1 里
摘要正文的措辞去猜。

`date_received` 同样 100% 有。抽样 20,000 份算受理到批准的天数：**中位 103 天 · 最短 0 · 最长 1,365 天**。

页面上现在是：

```
K133006 · 文本 · 14,838 字符 · 批准 2014-04-17 · 实质等同 · 受理 2013-09-25（204 天）
```

**修的过程中犯了一个错并当场修正**：第一版把这段只加在 `if summary.gap:` 分支里——也就是**只有解析失败的页面
才有这两个字段**，而解析成功的页面（多数）没有。部署后 `K133006` 页面上找不到「实质等同」，才发现。
现在两个分支都有，抽成 `_decision_note(summary)`。

**另外两个手误**：`dt` 与 `datetime` 在 `pages.py` 都**不是模块级**（`import datetime as _dt` 在某个函数里），
所以用了新加的模块级别名 `_date_dt`。这类 `NameError` 只在特定分支触发，测试没覆盖到——本地直接用真
`DocumentSummary` 渲染一次才抓到。


---

## 2026-12-10 · `Statement` 类批文有文件，而 2,811 份从未被请求过

索引 129,462 条的 `statement_or_summary`：

```
Summary      94,502
Statement    26,005
（空）         8,955
```

而语料里 `Statement` 只有 **1 份**（`K262470`）。查它：

```
K262470  status=text  text_chars=7,509  sections=1（device_names 7,138 字符）
Trade/Device Name: Dual-Channel TENS & EMS Muscle Stimulator (Models TS1111, TS4111)
Regulation Number: 21 CFR 890.5850 · Regulation Name: Powered Muscle Stimulator
Regulatory Class: Class II · Product Code: NGX, NUH, NYY
Dated: September 30, 2026
```

**所以 `Statement` 不是「没有文件」，是「有决定信但没有摘要」。** 而决定信里恰好是 17 问第 1 条的答案：
产品名、法规号、分类、产品码。

页面也正常工作：

```
K262470 · 文本 · 7,509 字符 · 批准 2026-10-30 · 实质等同 · 受理 2026-07-17（105 天）
章节构成：7,138 device_names
```

**为什么从没采过。** `collect_510k_index()` 默认加一个 filter：

```python
if only_published_summary:
    clauses.append('statement_or_summary:"Summary"')
```

docstring 的理由是测得的：**120 份最新里 58 份（48%）返 404**，所以按源自己的字段过滤能省一半请求。
**但那 48% 的 404 与 `Statement` 是两件事**——`K262470` 在同样的 URL 形状下有文件、可读、能解析。
把两者混在一起，26,005 份里在采集范围内的 **2,811 份**（`decision_date >= 2010-06-01`）就从未被请求。

修法：`--include-statements` 传给 `collect_510k_index(only_published_summary=False)`。

部署后实测（2025-01-01 起）：

```
默认：                 6,071 filings with a published summary
--include-statements： 6,332 filings
差值：                   261 份 Statement
```

**全库 2010 之后是 2,811 份**，每一份都能让那台器械的页面从「查不到」变成有产品名、法规号与产品码。

**这不是「还没修」，是「从没试过」**——和 `applicant` 那个键（第 47 轮）、时间轴那条 lane（第 48 轮）是同一类：
代码按一条**曾经成立过的理由**建了结构，而那个理由覆盖的范围比它当时测的更大。


---

## 2026-12-10 · statement backfill 有了 unit，装好后第一次 `systemctl start` 就失败

新 unit `medradar-backfill-statements.service` + `.timer`（每周日 03:10，在 OCR 四轮与备份之外）。

部署后：

```
/etc/systemd/system/medradar-backfill-statements.service  2835 B  ✅ 装上
systemctl list-timers  →  下次 Sun 2026-12-13 03:23:42 CST  ✅ 排上了
systemctl start        →  failed · exit-code
  backfill_510k_corpus.py: error: --since and --until are required unless --report is given
```

**装了、enabled、`list-timers` 有下次运行、而 `ExecStart` 缺一个参数。** 这是 AGENTS.md 第 6 号仪器第二次
在同一天生效——第一次是 OCR unit（`PermissionError`）。

修法：补 `--until 2099-12-31`，并写明为什么是一个远未来日期而不是固定某天：集合是有限的，但 FDA 每天都在
批，写死一个日期会在那天之后静默停止采集。

再跑：

```
is-active: activating    Result: success
window 2026 / 2027 / … / 2032 …   ← 正在枚举年份窗口
```

**副作用值得记下**：`--until 2099-12-31` 会让索引枚举跑到 2099，每多一个年份窗口约 1 秒，**多花约 70 秒**。
正确写法是让 shell 传当天日期（`--until $(date +%F)`），但那需要 `ExecStart=/bin/sh -c ...`，本轮没做。
70 秒换一个不会静默停采的边界，这个交换在每周一次的任务上可以接受，但它是个已知的钝角。


---

## 2026-12-10 · Statement backfill 实测：2440 份里 94% 有文本，而「48% 404」不适用于历史批文

unit 跑起来后的实时读数：

```
2450 attempted · 2307 with text · 73 no text layer · 70 not published · 0 failed

Statement 进语料：1 → 182 份（106 份有正文）
新增：K111958 · K101244 · K113143 · K112460 · K100302 · K112416 · K102425 · K101849 …
```

**`not published` 只有 70 份（2.9%），远低于 docstring 里那个 48%。** 那个 48% 是在**最新 120 份**上测的
（新批文常常还没挂文件），而历史批文（2010–2023）大多有。**把两种情形混在一个 filter 里，26,005 份就被一起
挡在门外。**

页面验证（`/device?query=K111958`）：

```
K111958 · 文本 · 4,633 字符 · 批准 2011-10-14 · 实质等同 · 受理 2011-07-11（95 天）
血缘：有 3 份批文把它当作前代
章节构成：618 device_names · 3,199 indications · 1 submission_identity
规格：2 条（voltage 20 V · time 1 s）
原文：TETRIC EVOCERAM® BULK FILL · 21 CFR 872.3690
```

**一份之前查不到的批文，现在有产品名、适应症、法规号、批准日、等同判定、审了 95 天、2 条规格。**

**`K101244` 同时暴露了 Statement 的两类**：它是 `status=no_text_layer`（扫描件，`text_chars` 0），所以页面说
「厂商未知」是**对的**——没有文本可读不是制度缺陷。**Statement 里既有可能正常解析的（`K111958`，3 个章节），
也有扫描件（`K101244`），后者要等 OCR 那条线。**

---

## 2026-12-10 · `--until` 不该由调用方决定

上一轮 unit 因为缺 `--until` 起不来，我补了 `--until 2099-12-31`。那能跑，但每次运行都要让索引枚举器走到
2099——实测日志 `window 2088 … 2097`，每个约 1 秒，**每个周都要为不存在的年份花 70 秒**。

正确的位置在 `backfill_510k_corpus.py`：`--since` 必须由调用方给（工具猜不到从哪里开始补），**但上界只有一个
合理默认值——今天**。

```python
if not args.until:
    args.until = date.today().isoformat()
if not args.since:
    parser.error("--since is required unless --report is given")
```

unit 里的 `--until` 已删。**这是本轮的第二件事，它没有改善任何用户可见的东西**，但它让一个每周任务不再
永远做 70 秒无用功，也避免了一种更坏的写法（`ExecStart=/bin/sh -c`，那会让 unit 的参数不再一眼可见）。


---

## 2026-12-10 · 上一轮担心的磁盘风险不存在；真正的债是那个工具没有 owner

上一轮我写「每份 PDF 0.3–2.6 MB，2,811 份会是 1–7 GB，`pdf_cache` 需要上限」。实测：

```
磁盘                      59G 总 · 50G 用 · 7.0G 剩 · 88%
pdf_cache                 168M / 204 文件
corpus510k                1.8G
```

**`pdf_cache` 只有 168 MB。** 因为 `ocr_scanned_summaries.py` 与 `extract_portfolio_summaries.py` 共用一个
缓存目录，而 backfill 用的是 `documents.DocumentStore`——它下完就存 sidecar，**不往 `pdf_cache` 留 PDF**。
上轮那个「1–7 GB」是把两条链混在一起算的，**又一次量错了对象。**

真实的空间分布：

```
data/radar              6.2G   主库
var/backup              5.2G   data 3 份 1.7G + reference 1 份 3.5G
reference_slim.db       3.5G
intel                   2.4G   corpus 1.8G + pdf_cache 168M
release-gate/001        1.5G   2026-11-19 的部署校验产物
pilot001-audit          315M   2026-11-19~24 的试点审计产物
```

**而 `tools/prune_backups.py` 的 docstring 已经把这件事写清楚了，写在 12 月 6 日**：

> 为什么需要它：`medradar/data_pipeline/backup.py` 里早就有 `prune_backups()`，但它没有 CLI，也没有任何定时器
> 调用它……实测 2026-12-06：磁盘 98%（余 1.6 GB）……**手工救一次不够，得让它自己裁。**

那个工具写好了、测过了、**从来没有被调用**。今天干跑：

```
data       保留 3 份（keep=3）· 可删 0 份
radar      保留 2 份（keep=2）· 可删 0 份
reference  保留 1 份（keep=1）· 可删 0 份
```

**「可删 0 份」是对的**——三类都在保留份数内。所以这次没有资产可回收，也就没有可回收的错误：**债不是「没裁」，
是「没有人会去裁」**。下一天夜间重建多写一份副本时，被裁掉的会是那天该裁的那一份，而不是无人管。

新 unit `medradar-prune-backups.service` + `.timer`（每天 05:10，在 04:30 备份之后、04:40 EPO 之前）：
`--apply` 写在 `ExecStart` 里，否则它每天都会报「可删 0 份」而一个字节也不释放。实测：

```
Result: success
已删 0 份，释放约 0 MB
timer: 下次 Fri 2026-12-11 05:13:13 CST
```

**`release-gate/001`（1.5G）与 `pilot001-audit`（315M）是 11 月的历史产物**，合计 1.8 GB。它们不在
`prune_backups` 的三类里，也不属于任何 unit 的职责——**删或不删是人的决定，不是我的**，记在这里。


---

## 2026-12-10 · 48,536 份批文被报成「≥60,000 个文件（只数到这里）」

`/ops` 的数据覆盖表里，`510(k) 批文语料` 一行原本写：

```
≥60,000 个文件（只数到这里）
```

实测语料是 **48,536 份**（每份一个 `.json` 边车加一个 `.txt`）。根因在 `data_inventory._walk`：

```python
count += 1                       # 数的是文件，不是记录
...
if count >= limit:               # limit = 60000
    return count, newest
```

48,536 × 2 = 97,072 个文件，走到 60,000 就停，于是 `files_capped=True` 印成「≥60,000」。**一个读者看到
「≥60,000 个文件」，会以为我们手上有六万份批文——实际是四万八千份，而那个数还比真实值大 24%。**

修法：`_walk` 收一个 `suffixes`，只数**能代表一份文档**的扩展名。

```python
_DOC_SUFFIXES = {
    "corpus510k": (".json",),
    "papers": (".pdf", ".txt"),
}
```

`papers` 同样被修正：**11,886 → 5,742 篇**（原先数了全文加边车）。本地单测：一个含 3 份（`json`+`txt`）的
目录，`_walk` 数出 6 个文件、3 份记录。

部署后：

```
510(k) 批文语料   49,398 个文件   -0 分钟前      （48,536 原有 + 862 份 statement backfill 新增）
论文全文语料       5,742 个文件   13.2 小时前
```

「只数到这里」消失了。**同一个 `_walk` 在两个数据集上各错一次，而两次都是「数了文件，报成记录」。**

**这也是 `-0 分钟前` 第一次有意义**：它证明 statement backfill 正在写，而覆盖页读的是真实 mtime，不是
一个估计值。


---

## 2026-12-10 · `/ops` 报「磁盘剩 768 GB」，而盘只有 59 GB

`/ops` 的夜间步骤表里有一行：

```
disk preflight    free_gb 768   +429
```

那台机器 59 GB 总、7.0 GB 剩。而 `tools/disk_headroom.py` 直接跑报的是：

```
7.44 GB free of 63.3 GB (84.0% used · floor 3.0 GB)
```

**工具对、余量对、盘也对。** 错在夜间脚本里那个把 JSON 数字转成账本文字的 shell 函数：

```sh
num() { grab "$1" "$2" | tr -dc '0-9'; }
```

`tr -dc '0-9'` **删掉小数点**，于是 `7.68` 变成 `768`、`+4.29` 变成 `+429`。实测：

```
原始: "free_gb": 7.68
当前 num() 结果: 768
```

**为什么没人发现。** 768 GB 余量在一台服务器上**不是荒谬的数字**——它看起来像一个正常的大盘，而不是一个
明显的错误。而 `+429` 也跟着一起变形，两者互相「印证」了一个假故事。**如果它报的是 `7680` 或 `76`，也许
早就被注意到了。**

修法一行：`sed 's/[^0-9.]//g'`——保留小数点。`grab` 本来就匹配了整个 `[0-9.]+` token，点一直在里面，
**只有这个过滤器把它删了**。部署后生产实测 `7.68`。

**这一类的形状**：一个格式化函数悄悄改变了数值的量纲，而下游没有一处能发现——因为没有第二个人在数这个量。
`/ops` 上那一整张「这次计数与相对上次的变化」表都走 `num()`，所以**任何带小数的值都是错的**，不只是磁盘。


---

## 2026-12-10 · 一个数被截断三次，每一次都在不同的层

`free_gb` 这条链上有三处会改变数值本身：

| 层 | 代码 | `7.68` 变成 | 修于 |
| --- | --- | --- | --- |
| 采集 | `disk_headroom.inspect()` | `7.68`（正确） | — |
| 夜间记账 | `num() { … | tr -dc '0-9'; }` | `768` | 第 55 轮 |
| 页面渲染 | `n()` = `f"{int(value):,}"` | `7` | 本轮 |

**三处都没有报错，三处都产出一个看起来像真的数。** `768` 像一台大服务器，`7` 像一台快满的机器。而真正的
`7.68` 一次都没出现在页面上——**它只在直接跑工具时出现过一次**。

修法与理由：

* `num()` 改成 `sed 's/[^0-9.]//g'`（第 55 轮）。`grab` 本来就匹配整个 `[0-9.]+`，点一直在 token 里。
* `_delta_cells` 自带一个 `_step_number()`：整数走 `n()`，非整数保留两位并去掉尾零。**不能改全局 `n()`**——
  它有 471 个调用点，几乎全是行数。

**再加一段解释。** 账本保留历史，所以下一次夜间跑之后，同一行会从 `768` 变成 `7.68`，
「相对上次的变化」那一栏会显示约 760 GB 的下降，而这台机器只有 59 GB 的盘。**读者唯一合理的结论是磁盘
出事了。** 所以 `/ops` 的步骤表下面现在有一句：

> **2026-12-10 之前带小数的计数是错的。** 夜间脚本里的取数函数用 `tr -dc '0-9'` 去掉小数点，
> `7.68` 被记成 `768`、`+4.29` 记成 `+429`，所以那一栏的「相对上次变化」会在修复后出现一次约 100 倍的
> 跳变。那不是磁盘出事了，是那一格以前多印了两位数字。整数计数（行数、篇数）不受影响。

**为什么是「写进页面」而不是「悄悄改掉」。** 那段历史已经存在账本里，改不回来；而一个 100 倍的跳变如果
没有解释，这一页就是在用一个真数字讲一个假故事。**说清楚哪一格曾经错过，比让它看起来一直是对的更有用。**


---

## 2026-12-10 · 「相对上次的变化」那一列原本 40/41 是「无上次可比」

上一轮我怀疑那一列是装饰。查账本（`data/radar/nightly.jsonl`，21 个 run）：

```
2026-12-09T20:32:01+00:00    3 步    ← 基线选了这个
2026-12-09T22:01:48+00:00   41 步    ← 页面显示这个

最后两次 step 交集: 2 / 41
```

`_step_deltas` 里 `older[-1]` 取的是**最近的前一个 run**，而那一次只有 3 步（被中断或起于干跑）。于是 41 步里
有 39 步在基线里找不到同名 step，`change` 为空，页面写「无上次可比」。

**修法**：基线必须是一个**测量了同样步骤**的 run——

```python
_comparable = [run for run in older if _step_counts.get(run, 0) * 2 >= _this_steps]
last_other = (_comparable or older or [None])[-1]
```

步数不少于本次一半的最近者。没有合格的（首夜、或账本里全是残缺 run）就退回前一个，**让「无上次可比」还有一个
诚实的理由，而不是结构性的**。

**第二处，同一轮**：`clean[str(key)] = int(value)` 用 `int()` 收计数。`disk preflight` 报 `free_gb 7.68`，
字符串 `"7.68"` 过 `int()` 会抛 `ValueError`，这个循环就 `continue`——**那个 key 永远进不了基线**，于是它每晚
都「无上次可比」，而 `768` 与 `339` 的那次对比只是恰好两次都被截断成整数。改成 `float()`，整数存回 `int`。

部署后 `/ops`：

```
修前：「无上次可比」40 次（41 步里 40 个）
修后：「无上次可比」3 次 · 「持平」26 次
disk preflight  free_gb 768 −175     ← 有对比了
```

**`免费`的一列数字变成有用的了**：同一页、同一份账本，38 个 step 从「无法比较」变成「持平 / 变大 / 变小」。
那才是这一整张表存在的原因——**它原来在报告自己读不出基线。**


---

## 2026-12-10 · #7「新材料/新结构/新工艺」不是不可得，是我没有抽

前面几轮我一直把 #7 归到「证据可得性问题」那一类，理由是「公开摘要不写内部设计」。测完发现那个理由不成立：

```
45,929 份有章节的 sidecar
含材料词   11,379  (24 %)
含工艺词    1,340  ( 2 %)

titanium 3,679 · stainless 2,988 · coating 1,732 · silicone 1,715 · polymer 1,703
polyurethane 1,098 · PEEK 1,079 · ceramic 739 · cobalt 671 · nitinol 550
molded 702 · braided 479 · extruded 120 · annealed 61 · laser-cut 38
```

**四份之一**的摘要里写着材料。而句子是具体的。`K100221`（隐形眼镜）：

> The IntelliWave® Silicone Hydrogel Soft Contact Lenses are fabricated from **efrofilcon A**, which in the dry
> (unhydrated) state may be **machined and polished**.
> The non-ionic lens material, (efrofilcon A) is a group 2, daily wear **silicone hydrogel** contact lens…

材料名、加工方式、结构（`cross linked`）都在同一段里。

**新模块 `medradar/radar/materials.py`：只摘句，不建表。**

一个读者需要知道的是「厂家怎么说的」，不是「我们归纳出的成分」。所以每一行是**原文句子**加**用来匹配它的词**，
并且页面写明「左边的词是我们用来定位它的，不是我们归纳出的成分表」。把
`silicone hydrogel` 变成 `含硅` 字段，看起来像 BOM 条目而不是 BOM，纪律不允许。

工艺词单独一节，因为只有 2 %——把两者混在一张表里会暗示一个文档没说过的制造路线。

**页面（`/device?query=K100221`）**：

```
材料与工艺（原文摘录）
silicone   The IntelliWave® Silicone Hydrogel Soft Contact Lenses are fabricated from efrofilcon A,
           which in the dry (unhydrated) state may be machined and polished.
hydrogel   （同句）
silicone   The non-ionic lens material, (efrofilcon A) is a group 2, daily wear silicone hydrogel…
```

**17 问的账要改**：#7 从「不能」变成「能（材料 24 % / 工艺 2 %）」。**剩下真正不可得的只有 #11（专利是否实际
应用于产品）——公开资料里没有这种证据，做了就是把推测包装成事实。**

**这一轮的错误值得记**：我连续几轮把 #7 归入「不可得」，**而没有先数一遍语料里有多少份写了材料**。那是一次
没做的测量被当成了结论，而它有 24 % 的答案。


---

## 2026-12-10 · #11 的答案不是「没有数据」，是「这种证据不存在于公开资料」

上一轮的教训是「先数再下结论」，所以这一轮先数：

```
bulk_patent: 991 行 · 列 patent_id / title / patent_date / patent_type
             —— **没有 abstract**，最强只能拿 title 匹配
品牌词 9 个（WATCHMAN / MICRA / FARAPULSE / MITRACLIP / AMPLATZER / POLARX / AZURION / LINQ / FREESTYLE LIBRE）
在 991 条 title 里命中：**0**
```

**0 命中的原因是覆盖，不是不存在。** 那 991 条是**骨科专项抽样**：

```
MEDTRONIC SOFAMOR DANEK 126 · Biomet Orthopedics 120 · DEPUY SPINE 104
GLOBUS MEDICAL 92 · MEDTRONIC, INC. 92 · Zimmer 89 · ORTHOFIX 81 · KYOCERA 80 …
331 个 org，title 样本全是 spine / joint / arthrodesis
```

九个心血管品牌在这张表里没有专利，因为这张表根本不收心血管。

**但即使把库做大，`#11` 仍然答不了。** 「某件专利被这台产品实际使用」是内部信息——它出现在
授权谈判、诉讼和拆解报告里，不在专利库里。**能做到的上限是「这家公司在这个技术方向持有专利」，
那是 C 级证据，必须标成 C 级。**

所以这一轮改的是措辞，不是数据：

```
4 · 专利
来源：专利数据库按受让人匹配。
9 件 · 受让人「Boston Scientific Corporation」
…

这些专利与这台器械的关系，只有公司级。
按受让人匹配说明的是「这家公司在某个技术方向持有专利」，
不是「这些专利用在了这台器械上」。后者属于内部设计信息，
公开资料里没有，我们不会从公司、产品类别或附图去推。
```

**一个读者看到「9 件专利」时最容易犯的错，就是把它们当成这台器械的专利。** 那不是阅读疏忽——页面
从没说过它们不是。**现在说了。**

**17 问的账**：#11 从「不能」变成「已说明为什么不能」。#15（不同技术路线的竞品）只剩一个明确的阻塞
（GUDID 无 K 号，已确认）。


---

## 2026-12-10 · 「9 件专利」是 125,037 条里的 10 条

上一轮问「EPO 那一路覆盖多少」，查出来的是两件事。

**第一，`bulk_patent` 991 条不是「只有骨科」那么简单，它是**多国混合**：**

```
US 881 · EP 36 · WO 18 · AU 12 · KR 10 · JP 9 · ES 6 · CN 6 · TW 5 · IL 2 · …
```

**第二，也是要紧的那一件——`patent_query_total` 记了两列：源报告多少、我们取回多少。**

```
GLOBUS MEDICAL, INC.            reported=125,048  fetched=80
KYOCERA MEDICAL TECHNOLOGIES    reported=125,048  fetched=80
MEDTRONIC, INC.                 reported=125,048  fetched=80
MEDTRONIC SOFAMOR DANEK, INC.   reported=124,172  fetched=80
Zimmer, Inc.                    reported=124,172  fetched=80
DEPUY SPINE, LLC                reported=124,922  fetched=80
Choice Spine, LP                reported= 98,037  fetched=80
Boston Scientific Scimed        reported= 93,407  fetched=10
Boston Scientific               reported=125,037  fetched=10   ← 页面上那个「9 件」
```

**`/device?query=K263827` 显示「9 件 · 受让人 Boston Scientific Corporation」，那 9 件来自 10 条取回记录，
而源报告这家公司有 125,037 条。** 覆盖率 0.008 %。

**为什么这是一个必须修的问题，而不是一个数据量问题。** 读者看到「9 件」只有两种解读：这家公司专利少，或者
我们没抓全。**这两件事指向相反的商业判断**（前者说明这家公司在这个方向薄，后者说明我们不知道它厚不厚）。
页面之前只给了数字，没有给分母。

修法：`_patent_source_line` 现在明说

> 来源：专利数据库按受让人匹配。**这是抽样，不是这个受让人的全部专利**——抓取按每晚固定预算推进，每家只取了
> 最近的一批；实际取回多少、源报告多少，在运维状态的「专利抓取」里。

**为什么不把 `80` 和 `125,037` 直接印在这一句里**：`fetched` 是每晚预算的产物，写死在句子里的数字，第一次
调整预算就变成假话。`PatentHistory` 目前也没有 `fetched` 字段。所以句子**说出事实、指向测量**，而不是复述
一个会过期的数——**这是「数字从库里读不写死」在文字上的同一条规矩。**

`/ops` 那一侧本来就有：「专利抓取：按晚 计划：每晚 3 家 × 8 页，请求上限 26 次」。**它有分母、有预算、
有被挡次数，`/device` 那一侧没有。** 同一个事实在两页上的完整度差了一个量级。


---

## 2026-12-10 · 分母早在库里，而两个名字对不上

上一轮 `/device` 那句只能指向 `/ops`。这一轮把分母接进来，过程中撞到两件事。

**第一，`patent_query_total` 的两列从没被 `patents_for_assignee` 读过。** 加上之后 `PatentHistory` 有了
`reported`/`fetched`，页面能自证「源对这个检索名返回 125,037 条，我们取回 10 条」。

**第二，第一次部署后页面上没有数字。** 因为：

```
patent_query_total.assignee   = 'Boston Scientific'
/device?query=K263827 的 name = 'Boston Scientific Corporation'
```

精确匹配返回空，于是走了那句模糊的兜底话术——**数字一直在库里，是我按错了名字去取。** 改成两个方向的前缀匹配
（`? LIKE assignee || '%'` 与 `assignee LIKE ? || '%'`），实测：

```
匹配: ('Boston Scientific', 125037, 10)
```

**这一处的教训和前面几轮不同**：不是「注释过时」，也不是「量错对象」，而是**同一个实体在两个表里用两个名字，
而我只写了一个方向的匹配**。`patent_query_total` 的 key 是采集器**搜索时用的那个字符串**，页面拿到的是注册表
里的公司名——**它们不是同一个字段，永远不能假设相等。**

页面现在是：

```
来源：专利数据库按受让人匹配。这是抽样，不是这个受让人的全部专利——
源对这个检索名返回 125,037 条记录，我们取回了 10 条；下面列的是取回部分里最近的几件。
那 125,037 是按名字命中的记录数（子公司、拼写变体、同名他司都在里面），
不是这家公司在全球持有的专利总数。
```

**最后半句是本轮最重要的一半。** `reported` 是「这个名字在源里命中多少条记录」，不是「这家公司有多少专利」——
把它印成「公司有 125,037 件专利」就是新一个「一个数在对错的题目上」。**分母有用，但必须先说清它是谁的分母。**


---

## 2026-12-10 · 长名字查不到短品牌，而那是四个查询里的两个

上一轮在 `patent_query_total` 上撞到「同一个实体两个名字」。这一轮把同一个怀疑用到另两处，结果一好一坏。

**`paper_device_link` 那一处是对的。** 它存的 `brand` 值全是短名：

```
WATCHMAN 20 · MICRA 18 · FREESTYLE LIBRE 16 · MITRACLIP 14 · POLARX 12 · AMPLATZER 11 · FARAPULSE 10
```

而页面拿到的是带后缀的（`WATCHMAN FLX™ Pro`），所以 `? LIKE lower(brand) || '%'` 方向正确。**第 43 轮那次修是对
的，不是碰巧。**

**`_brand_fts` 那一处是坏的。** 它用 FTS5 trigram `MATCH`，找的是**整个词**：

```
WATCHMAN            → 3 行   ✅
WATCHMAN FLX        → 3 行   ✅
WATCHMAN FLX Pro    → 0 行   ❌   （注册表里没有 Pro 这个形态）
MICRA               → 3 行   ✅
MICRA AV            → 0 行   ❌   （注册表写的是 Micra™ AV2，不是 Micra AV）
FREESTYLE LIBRE 3   → 3 行   ✅
```

**六个查询里两个返回空，而两个都是「用户写的名字比注册表长」。**

修法：全名查不到就逐步去掉尾部一个词重试（每次要求至少三字符），第一个有结果的胜出。部署后：

```
WATCHMAN FLX Pro  → 2 行  WATCHMAN FLX™
MICRA AV          → 2 行  Micra™ VR2
```

`/device?query=MICRA AV` 的面包屑现在是 `首页 › MEDTRONIC, INC. › 产品码 PNJ › Micra™ VR2`——**之前这一页会说
「厂商未知」。**

**必须同时说清这个修法的边界**：`MICRA AV` 降级到 `MICRA` 之后，返回的是**家族里的第一个**
（`Micra™ VR2`），不是 `Micra™ AV2`。**这不是「找到了你要的型号」，是「找到了这个品牌家族」。** 页面显示的是
它实际解析到的那台器械的 UDI 记录，读者能看到型号是 `MC2VR01`——**所以没有说谎，但也没有更聪明。** 真正的
型号消歧要做的是「在家族里按型号前缀再筛一次」，那是另一个改动。

**为什么降级是对的而不是危险的**：它和品牌搜索在别处一直用的前缀规则是**同一条规则**（长名匹配短名），只是
把它应用到一个「查询词比库里多几个词」的情形上。**没有一处推断这台器械是什么。**


---

## 2026-12-10 · 降级到家族之后，还要在家族里选对那一台

第 62 轮让 `MICRA AV` 有了结果，但结果是 `Micra™ VR2`——**那是一台不同的器械**（频率响应 vs 心率响应，适应症不同）。
对一个研究竞品的工程师，答错比不答更坏：页面会显示一台真实存在、但不是他要的那台器械的 UDI 记录。

修法：记住降级时**丢掉了哪些词**，在家族返回行里优先那些 `brand_name` 仍包含这些词的行。

```python
dropped = term[len(candidate):].strip().lower().split()      # 'MICRA AV' 降级到 'MICRA' → ['av']
...
rows = ... MATCH ? LIMIT max(limit * 8, 32)                   # 取宽一页，才有可挑的
preferred = [row for row in records
             if all(word in row['brand_name'].lower() for word in dropped)]
```

部署后：

```
MICRA AV           → ['Micra™ AV2', 'Micra™ AV']      ← 原来是 VR2
MICRA AV2          → ['Micra™ AV2']
MICRA VR           → ['Micra™ VR2']
WATCHMAN FLX Pro   → ['WATCHMAN FLX™ Pro', …]         ← 第 62 轮全名也是 0 行
```

`/device?query=MICRA AV` 现在是 `首页 › MEDTRONIC, INC. › 产品码 PNJ › Micra™ AV2`，型号 `MC2AVR1`；
`/device?query=MICRA VR` 是 `Micra™ VR2`，型号 `MC2VR01`。**两台器械、两个型号、各自正确。**

**一个意外收获值得记：`LIMIT` 是第 62 轮那个 0 的另一半原因。** 当时我用 `LIMIT 3` 试 `WATCHMAN FLX Pro`，
得到 0 行；这一轮把内部取数放大到 `max(limit*8, 32)`，**同一个查询找到了 `WATCHMAN FLX™ Pro`**。所以第 62 轮
那个「注册表里没有 Pro 这个形态」的结论**是错的**——它在，只是我的取数窗口太窄。**又一次：一个空结果的成因，
比它看起来的多。**

**为什么这不是推断**：`dropped` 里的词是**用户自己打的**，`preferred` 只是把注册表已经返回的行重新排序。
没有一处从产品类别、前代器械或附图去猜这台器械是什么。


---

## 2026-12-10 · 降级成功之后，页面必须说它降级过

`matched_by` 一直是十一个原始标识符之一（`brand_name`、`di`、`labeler_duns`、`submission_number`…），
原样印在「匹配方式」那一列。第 65 轮加了降级逻辑之后，一个降级命中与一个直接命中在这列上**完全一样**：

```
Micra™ AV2   MC2AVR1   00763000078645   品牌名        ← 读者以为注册表认识「MICRA AV」
```

实际发生的是：`MICRA AV` 在索引里降级成 `MICRA`，然后在家族里按丢掉的词 `AV` 排序回来。**这两件事意思相反**——
一个是「这个名字在注册表里」，另一个是「我们用你打的词在家属里挑了一台」。

修法：`_brand_fts` 多返回一个值（实际用来匹配的那个字符串），`add()` 把它编进 `matched_by`：

```python
add(brand_rows, f"brand_name:{brand_used}"
                if brand_used and brand_used.lower() != text.lower() else "brand_name")
```

页面用 `_matched_by_label()` 翻成人话：

```
Micra™ AV2   MC2AVR1   00763000078645   品牌（按「MICRA」收窄——你输入的名字比注册表长）
Micra™ AV    MC1AVR1   00763000078621   品牌（按「MICRA」收窄——…）
```

`MICRA VR` 与 `K263827` 上没有这句话——因为那两个是全名直接命中。

**同一列现在承载两种事实，而它们被区分开了。** 这是这一轮的全部内容：没有新数据，没有新查询，
**只是把「我是怎么找到的」这件事从代码里的一个布尔变成页面上的一句话。**

**为什么这算体验而不是工程**：一个工程师看到 `Micra™ AV2` 出现在他查 `MICRA AV` 的结果里，会自然认为
「系统认识这个型号」。**那是一个错误的认知**——他只输入了 `AV`，是系统替他补了 `2`。**不告诉他这一点的页面，
看起来更聪明，用起来更不可靠。**


---

## 2026-12-10 · 上一轮的担心不成立，而这一轮我自己造了一个假标签

上一轮我怀疑 `_prefix_bounds` 那一路也做了某种收窄而不标记。查完：**它是真前缀**——

```python
if not text: return None
last = text[-1]
if ord(last) >= 0x10FFFF: return None
return text, text[:-1] + chr(ord(last) + 1)      # 半开区间，>= x AND < y
```

**所以那个担心是错的。** 但「注册表里有一个名字**以你输入的字符串开头**」和「注册表里有这个名字」仍是两件事，
而那一路 `matched_by="brand_name"` 与精确命中共用一个标签。加标记：`brand_name_prefix`。

**然后我立刻在那一列上写了一句假话。** 我把它翻成「品牌名（精确）」——而 `_brand_fts` 是 FTS5 trigram
`MATCH`，**子串匹配**：`MICRA` 找出 `Micra™ VR2`、`Micra™ AV2`、`Micra™` 全部六台。**「精确」是最不该出现的
那个词，尤其是在这一列——它存在的理由就是阻止假标签。**

部署后页面自己暴露了：

```
Micra™ VR2   MC2VR01   00763000078683   品牌名（精确）     ← 一个子串命中被说成精确
Micra™ AV2   MC2AVR1   00763000078645   品牌名（精确）
Micra™ AV    MC1AVR1   00763000078621   品牌名（精确）
```

改成「品牌名（包含这段文字）」后：

```
[MICRA]     品牌名（包含这段文字）  × 6 台
[MICRA AV]  品牌（按「MICRA」收窄——你输入的名字比注册表长）  × 2 台
```

**三条代码路径、三种措辞，按强度递增：**

| `matched_by` | 代码路径 | 页面措辞 |
| --- | --- | --- |
| `brand_name` | FTS5 trigram 子串 | 品牌名（包含这段文字） |
| `brand_name_prefix` | 半开区间 `>= x AND < y` | 品牌名（注册名以它开头） |
| `brand_name:<s>` | 前缀降级后按丢掉的词重排 | 品牌（按「<s>」收窄——你输入的名字比注册表长） |

**这一轮的形状值得记**：我花了一轮去验证「上一轮担心的那条路是不是也有问题」，**结论是没有**；然后我在做修复
的时候引入了一个更糟的错误，而它和我要修的是同一类。**验证别人的旧假设和写新代码，是两个不同的动作，第二个
不比第一个安全。**


---

## 2026-12-10 · 兄弟表说了实话，而抬头沉默

第 67–68 轮教会了「同批匹配到的其他 N 台」那张表区分三种匹配强度。但 `/device?query=MICRA AV` 的面包屑是：

```
首页 › MEDTRONIC, INC. › 产品码 PNJ › Micra™ AV2
```

**那是读者真正在看的那台设备，而它没有说明自己是怎么被找到的。** 兄弟表诚实，抬头沉默——**顺序反了。**

加进 `_device_trail`：匹配弱于精确时，在最后一段后面补一个短标签。

**第一个版本是错的。** 我直接复用 `_matched_by_label`，于是渲染成：

```
Micra™ AV2（品牌（按「MICRA」收窄——你输入的名字比注册表长））
```

**括号套括号，面包屑中间塞了一句从句。** 面包屑是路标，不是段落——同一个事实在两种位置需要两种长度。改成短标签：

```
[MICRA AV]   首页 › MEDTRONIC, INC. › 产品码 PNJ › Micra™ AV2 · 按「MICRA」收窄
[MICRA]      首页 › MEDTRONIC, INC. › 产品码 PNJ › Micra™ VR2 · 包含匹配
[K263827]    首页 › Boston Scientific Corporation › 产品码 DRA › FARA DRIVE+ Steerable Sheath
```

`K263827` 没有后缀——它是批文号命中的，`matched_by` 是 `cdrh_docs_summary`，不在那三种弱匹配里。**准确的省略，
不是遗漏。**

**两轮连着犯同一个形状的错**：第 65 轮我把「子串」写成「精确」，这一轮我把「一句话」塞进「一个路标」。
**两次都是把一个层的表达直接搬到另一个层。** 词是对的词，位置不对，字数不对。


---

## 2026-12-10 · 卡片说「1 批文」，下一行说「没有关联批文」

`/device?query=K263827` 同一屏里：

```
1 批文   0 规格条目   0 失效记录   855 在研试验 …
规格 0：…这台器械没有关联批文，所以没有可读的摘要——这一栏为 0 不等于厂家没写规格，是这条链断了。
```

**`clearances` 有 1 条，而那段话用「没有关联批文」解释 `spec_count == 0`。** 两句话来自同一次渲染。

修法与理由：**两种零的成因不同，不能共用一个解释。**

* 没有任何批文 → 链路在上游断了（注册表没把批文连过来）。
* 有批文但抽不出数值 → **链路到了，抽取器没读到**（这份摘要里没有带单位的数值，或数值在未被分段的那部分正文）。

现在两支分开写，`K263827` 落到第二支：

```
规格 0：这台器械<b>有</b>批文，摘要正文也读到了，但从里面没有抽出可量化的参数
（功率、频率、尺寸、压力等）——这一栏为 0 不等于厂家没写规格，是这份摘要里没有带单位的数值，
或者数值在未被分段的那部分正文里。
```

**为什么这算体验**：一个工程师看到「规格 0」时会决定「这台器械的资料太薄」还是「我得自己去看原文」。**旧句子把第二种情况说成第一种**——它告诉他厂家没批文，而厂家有，只是我们没读出来。**那是一次把我们的失败写成对方缺失。**

**这一轮的过程值得记**：我先怀疑「前五项里四项重复面包屑」，查完发现那是标准页面骨架（面包屑 → h1 → lede → chips），**不是冗余**；又怀疑「公司级 9 专利」把公司级混进设备级，查完发现「公司级」修饰的是**在研试验**（`trial_note`），措辞正确；**第三次才撞到真的矛盾**，而它就在我第二次读的那段文字的正上方。**两次落空不是浪费——它们把我读得足够细，细到能看见第三处。**


---

## 2026-12-10 · 四个缺口码，一个被匹配，三个落在「这家公司没有」那句话上

`device_view` 定义了四个专利缺口码，页面上一张字典只认出一个：

| 常量 | 值 | 字典里的 key | 结果 |
| --- | --- | --- | --- |
| `GAP_NO_PATENT_MATCH` | `no_patent_for_this_assignee` | 同名 ✅ | 正确 |
| `GAP_NO_PATENT_SOURCE` | `patent_bulk_tables_absent` | `patent_tables_absent` ✗ | 落到默认句 |
| `GAP_PATENT_NOT_FETCHED` | `patent_assignee_not_fetched` | 无 ✗ | 落到默认句 |
| `GAP_PATENT_CREDENTIAL` | `patent_source_needs_credential` | 无 ✗ | 落到默认句 |

**默认句是「专利表里没有这个受让人的记录」——一句关于这家公司的话。** 而三个真实条件全是关于**我们**的：
表没导入、这个名字我们没搜过、来源需要凭据。

**「我们没搜」被印成「它没有」，正是证据纪律明令禁止的替换。** 而它发生在一个只有四个分支的字典上。

补齐后 `MICRA AV`（Medtronic，专利库无命中）与 `patent_assignee_not_fetched` 现在是两句不同的话：

```
专利 0：这个公司名我们搜过，专利库按受让人没有命中。这不是它没有专利——是这次检索没有返回。
专利 0：这个公司名我们还没有搜过，所以这一栏是空的——空的不是它的专利，是我们的检索。
```

**同一列里的两个零，读者需要完全不同的动作**：前者可以去看 §4 的专利卡片（那里有 9 件），后者只能等我们去抓。

---

## 2026-12-10 · 部署后浮出的新疑点（下一轮第一件事）

`/device?query=MICRA AV` 部署后：

```
9 专利 0 相关论文 批文 0：…    ← 「专利 0」后面直接接「相关论文」，没有专利解释句
```

预期是 `专利 0：…` 后面跟一句解释，**实际没有**。也就是说 `zero_notes` 里没加专利那一条，尽管
`if not getattr(patents, "patents", 0):` 应该为真（卡片印的是 0）。

三种可能，都还没验证：

1. 卡片那个 `0` 与 `zero_notes` 里的 `patents` 不是同一个对象（一个来自 `timeline.patents[key]`，另一个来自别的）。
2. `patents` 是 `None`，而 `getattr(None, "patents", 0)` 为 `0` → 条件为真，但 `patents.gap` 是 `None` → 字典 `.get("" )` → 落到默认句「专利表里没有这个受让人的记录」——**而我在页面文本里找的锚是「专利 0」，那句确实以它开头**……所以它应该出现在输出里。
3. 渲染顺序把它的位置推到了我截取的 140 字符之外。

**下一轮先做这一件：把 `/device?query=MICRA AV` 的 `zero_notes_html` 逐条打印出来**，看专利那条到底在不在、是哪一个分支。**在证明它不在之前，不能假设它没加。**


---

## 2026-12-10 · 上一轮的疑点不成立，而它旁边有一处真泄漏

上一轮 deployment 后我看到 `9 专利 0 相关论文 批文 0：…`，怀疑 `zero_notes` 里没加专利那条。这一轮把
`<p class="small muted">` 全段打印出来：

```
共 9 个 small muted 段
  [0] 批文 0：这台器械在 udi_premarket 里没有关联的 510(k)。…
  [1] 规格 0：规格是从 510(k) 摘要正文里读出来的…
  [2] 专利 0：这个公司名我们搜过，专利库按受让人没有命中。这不是它没有专利——是这次检索没有返回。
  [4] 失效一条带日期的记录都没有…
```

**专利那条在 `[2]`。** 上一轮那个「疑点」是我用 140 字符的窗口截取文本时跳过了它——**第三次「担心不成立」**。

**但同一批段里有一处真的泄漏。** `[3]` 是时间轴的说明，而它把表名印给了读者：

```
专利有日期（`bulk_patent.patent_date`，§4 的「公开日」就是它），但它属于公司而不是这台设备…
```

**反引号里的东西是给写代码的人看的。** 一个工程师读到这里会想「`bulk_patent` 是什么？我需要认识它吗？」——
他不需要。他需要知道的是「这个日期存在，且是公司级的」，而括号里已经写了后半句。

改成：

```
专利也有日期（§4 每张专利卡片上的「公开日」就是它），但它属于公司而不是这台设备…
```

部署后正文里 `bulk_patent` 出现 **0 次**。

**顺手扫了一遍同类**：`pages.py` 的渲染文案里还有 11 处 `` `表名.字段` ``，逐个查了上下文——**全在 docstring 里**
（`theme.py`、`delta_view.classify`、`intel_event.entities_json`…），读者看不到。所以这一处是唯一真泄漏。

**这一轮的形状**：我要找的缺陷不在。**但我在同一个取证动作里看到了另一个**——因为我把整段打印出来了，而不是只看
我预期的那一处。**「逐条打印」这个动作本身捞到了东西，只是不是我以为的那件。**


---

## 2026-12-10 · `/company` 说「源限制流」的那四个名字，分母在库里

`/company?q=Medtronic` 的检索名表原本：

```
检索名                 源上自报  已落库  自报数记于
Medtronic              —         0       尚未记下
Medtronic Vascular     —         0       尚未记下
Covidien               —         0       尚未记下
Medtronic Sofamor Danek —        0       尚未记下
```

而 `patent_query_total` 里：

```
MEDTRONIC, INC.               reported=125,048  fetched=80
MEDTRONIC SOFAMOR DANEK, INC. reported=124,172  fetched=80
```

**搜索名是 `Medtronic`，表里的 key 是 `MEDTRONIC, INC.`**——采集器按它**发出去的那个字符串**记账，大写、带逗号、
带法定后缀。`WHERE assignee = ?` 匹配不到，`known` 保持 False，于是页面告诉读者
「源最近对这些名字返回 503」——**一句真话，说的是另一个问题，印在有数字的地方上。**

**这和 664 轮 `Boston Scientific` / `Boston Scientific Corporation` 是同一个形状。** 这条规则被反复重新学到：
**一张由采集器写的表，key 是采集器的字符串，不是页面碰巧给这家公司起的名字。** 两边归一化——去标点、去法定后缀、
大写——再比较。

**第一次修完又错了一次。** 我用了 `ORDER BY length(assignee) DESC`，于是 `Medtronic` 拿到了
`MEDTRONIC SOFAMOR DANEK, INC.` 的 124,172：

```
Medtronic               124,172  80     ← 子公司的分母
Medtronic Sofamor Danek 124,172  80     ← 它自己的
```

**两个不同的搜索名印出同一个数**——比没有数更坏，因为它看起来像有。改成 `ASC`（**最短**的包含查询的存储名胜出，
因为更长的名字多了读者没打的词）：

```
Medtronic               125,048  80
Medtronic Vascular      —        0
Covidien                —        0
Medtronic Sofamor Danek 124,172  80
```

**两个各有各的分母，两个确实是「没有」。** 那两句现在同时成立——而在此之前，「没有」和「我们有但取了别人那条」
长得一模一样。


---

## 2026-12-10 · 同一个「更长优先」在第二张表里活着

第 70 轮在 `/company` 修掉 `ORDER BY length(assignee) DESC`（长名优先 → 父名拿到子公司的分母）。这一轮去查
`/device` 的 §4 用的是哪个分母：

```
K263827  →  源对这个检索名返回 125,037 条记录，我们取回了 10 条
```

`125,037` 是 `Boston Scientific`，不是 `Boston Scientific Scimed` 的 `93,407`。**答案是对的，但靠的不是规矩：**

```python
# patents_bulk.py 原来
"ORDER BY length(assignee) DESC LIMIT 1"
```

`DESC` 还在——**和 `/company` 里那个被我改掉的一模一样。**

**为什么这里没出事。** 查询名是 `Boston Scientific Corporation`，而匹配条件是
`? LIKE lower(assignee) || '%'`（页面名以存储名开头）。`'boston scientific corporation'` 不以
`'boston scientific scimed'` 开头，所以 `Scimed` 那一行根本不进候选，只有 `Boston Scientific` 匹配。**DESC 在只有
一个候选时不影响结果。**

**那就是它的危险之处**：`DESC` 在一个候选时正确，在两个候选时选错。第 70 轮的 `Medtronic` 有两个候选
（`MEDTRONIC, INC.` 与 `MEDTRONIC SOFAMOR DANEK, INC.`），于是选错。**这里只是恰好只有一个。**

改成 `ASC`，与 `/company` 一致。部署后 `K263827` 仍是 `125,037 / 10`——**行为未变，因为本来就没踩到。**

**这一轮没有改善任何用户可见的东西。** 它做的是一件更小的事：**让两处做同一个决定的代码用同一条规则**，
免得下一次有人只读其中一处，以为 `DESC` 是有意的。

**规则写下来了**：更长的存储名多了读者没打的词，所以「最接近的匹配是最短的那个包含查询的名字」。


---

## 2026-12-10 · 「同类规模 1 台」，而那个码下有 187 台、13 家公司

上一轮我说要去数 #15 能不能做。数完的结论：**能，而且数据早就在库里。**

```
/device?query=K263827（产品码 DRA）
  同类规模：这些产品码下已关联 510(k) 批文的设备台数 —— DRA 1 台

/code?code=DRA（同一个库，另一页）
  DRA 这个码下有 187 台注册器械、13 家公司
  这个码下注册最多的品牌
    AuST Steerable Sheath   103
    Livewire™                39
    Magellan™                12
    FlexCath Advance™         6
    DLP®                      5
    FlexCath Contour™         4
    MITRACLIP                 2
```

**那七个品牌就是 FARA DRIVE+ 的竞争集合**——一个研究可调弯鞘的工程师要找的东西。**页面有它，在另一条 URL 上；
而器械页上那句话说得像一个只有一个产品的类别。**

两个数字都诚实，回答的是不同问题：

* `DRA 1 台` —— 只数**有批文关联**的设备（全库 0.33 %）。
* `187 台 / 13 家` —— 数**全部注册**设备（`code_stats` 预聚合快照）。

**问题不是哪个数错，是其中一个没有出口。** 修法很小：加上去 `/code?code=DRA` 的链接，并把口径写清。

## 17 问的账要改

`#15「采用不同技术路线的直接竞品」` 从「不能」变成**「有一半，且入口是通的」**：

* **同类（同产品码）**：`code_stats` 有全部品牌与公司，`/code` 已经渲染。
* **不同技术路线**：仍然不可得——库里没有「技术路线」这个概念，只有产品码与法规号。**同一法规号下往往只有一两个码**
  （`870.3610` 只有 `DXY` 与 `PNJ`），所以「不同路线」在注册表里表现为**不同产品码**，而那需要人来判断哪两个码是竞争关系。

**所以 #15 的诚实表述是**：「同产品码下的竞品已列全（/code 那一页），跨产品码的技术路线对比需要人判断，我们不猜。」


---

## 2026-12-10 · 品牌名单上的每个名字都缺一个「谁做的」

上一轮把 `/device` 的「同类规模」接上了 `/code?code=DRA`。接上之后那一页长这样：

```
这个码下注册最多的品牌
  品牌                    设备数
  AuST Steerable Sheath   103
  Livewire™                39
  Magellan™                12
  FlexCath Advance™         6
```

**一个研究可调弯鞘的工程师看到 `Livewire™ 39`，需要知道那是谁的。** 页面没说，而 `udi_device` 的
`company_name` 就在相邻一列。

**不能在读时算。** 实测按 `product_codes` 展开分组要扫 5.2 M 行、**8.1 秒**——而 `/code` 页读 `code_stats`
快照只要 0.2 秒，那是第 180 轮专门为这页建的。

所以改在**建快照时**：`tools/build_code_stats.py` 的 `brands` 之外多收一个 `brand_companies`（每个品牌下各家
公司的台数），输出时取**持有该品牌最多台数**的那家。取最多而不是第一条，是为了让答案在每次重建之间稳定——
拼写变体与并购会让一个品牌落在两三个法人名下（DRA 里 `Livewire™` 就分成 `ST. JUDE MEDICAL CARDIOVASCULAR
DIVISION` 31 台与 `ST. JUDE MEDICAL, INC.` 8 台）。

重建（45.4 秒，扫 5,224,817 行）后：

```
品牌                    设备数  公司
AuST Steerable Sheath   103     CENTERPOINT SYSTEMS LLC
Livewire™                39     ST. JUDE MEDICAL CARDIOVASCULAR DIVISION
Magellan™                12     HANSEN MEDICAL, INC.
FlexCath Advance™         6     MEDTRONIC, INC.
DLP®                      5     MEDTRONIC, INC.
FlexCath Contour™         4     MEDTRONIC, INC.
MITRACLIP                 2     ABBOTT VASCULAR INC.
```

**这一列让「同类」变成「竞品」。** 之前读者知道这个码下有 187 台器械、10 个品牌；现在他知道那 10 个品牌分属
Centerpoint、St. Jude、Hansen、Medtronic、Abbott —— **那是他能在会上说出口的一句话。**

**兼容**：旧快照的 `brands_json` 没有 `company` 字段，页面用 `len(item) >= 3 and item[2]` 判断，**只有当至少一行
有公司时才画那一列**——空列会让读者以为注册表里没有任何一家公司，那是另一个假命题。


---

## 2026-12-10 · `#15` 的「不同技术路线」在公开数据里只有一个形态，而它需要人判断

上一轮说要去数「同一法规号下有多个 `device_name`」。数完：

```
722 / 1,966 个法规号有多个器械名 = 36 %
最大的：878.4800（102 个名字）· 876.1500（99）· 874.4420（77）
```

**36 % 听起来像答案，但它不是。** `878.4800` 是骨科植入物，102 个名字是**同类细分**（不同部位、不同固定方式），
不是技术路线。所以「名字不同」既包含路线分叉，也包含换个说法。

**唯一能确定的那一种**是：

```
21 CFR 870.3610
  DXY  Implantable Pacemaker Pulse-Generator     ← 有导线
  PNJ  Leadless Pacemaker                        ← 无导线
```

**有导线 vs 无导线，那是真正的原理分叉。** 而这恰好是 Micra 所在的法规号——一个研究 Micra 的工程师正在看的
就是这个岔口。

**但「哪两个名字是路线、哪两个是换说法」是一个领域判断，注册表做不了。** 把它做成「技术路线对比」就是把关键词
差异包装成技术差异，纪律明令禁止。所以这一节写的是**原料 + 边界**：

```
同一个法规号下的其他器械名
21 CFR 870.3610 这一条法规下，FDA 还分了 1 个别的器械名。
「器械名不同」不等于「技术路线不同」——有的是细分，有的是换个说法。
哪几个是真正的路线分叉，需要懂这个领域的人判断；这一页只把同一条法规下的名字列全。

产品码   FDA 的器械名                           分级
DXY      Implantable Pacemaker Pulse-Generator  Class 3
```

**`#15` 的账**：从「不能」到**「同码竞品已列全（含公司与台数），跨码的技术路线需要人判断，我们把候选摆出来」**。
这比编一条路线对比诚实，也比不写有用。

**这一轮也顺手确认了一件事**：`product_code_class.regulation_number` 是这条链的唯一入口——`device_view` 的
`_area_line` 已经在用它渲染「器械类别」，但**从没把它当成「同一法规下的兄弟」来用**。数据在那里放了多少轮，
没人知道。


---

## 2026-12-10 · `trial` 表没有 `condition`，而 855 这个数字在邀请那个问题

上一轮说要去查 `trial.condition`，看能不能算出「同适应症的跨路线竞品」。查完：

```
trial 的列: query_key / nct_id / lead_sponsor / title / status / phase / study_type /
            start_date / completion_date / enrollment / interventions / countries
```

**没有 `condition`。** ClinicalTrials.gov 有这个字段，采集时没有取。而标题写的是器械名：

```
NCT02536118  Micra Transcatheter Pacing System Post-Approval Registry
NCT04253184  Micra AV Transcatheter Pacing System Post-Approval Registry
```

而 `title` 里那些适应症词（`ATRIAL FIBRILLATION 261`、`HEART FAILURE 156`、`TACHY 54`）属于**全部 11,240 条**，
不是这台器械的——从标题里挖适应症会把别人的试验算成它的。

**所以「同适应症」算不了。** 而 `/device` 上那个 `855 在研试验` 正在邀请那个问题：一个研究 Micra 的工程师看到
855，自然会想「这些试验和谁在同一条适应症上竞争」。**页面之前没有告诉他这一栏答不了。**

加一句：

> 这张试验表**没有适应症字段**（采集时没有取 ClinicalTrials.gov 的 `condition`），标题写的是器械名而不是病种。
> 所以「谁在同一个适应症上做试验」这一栏答不了——**不是没有这样的试验，是我们没有这个字段**。

**这是本轮的形状**：不是修一个错，是**在一个看起来能回答的问题前放一块牌子**。而牌子上的第二句是关键——
「不是没有…是我们没有这个字段」——**它把「数据里不存在」与「我们没采」分开了**，而这两件事对读者的下一步动作
完全不同：前者要换思路，后者可以等我们去补。

**`#15` 的账再改一次**：同码竞品（含公司与台数）已通，跨码路线只给候选，**同适应症竞品缺字段**。三条里两条有内容、
一条明确标缺——比笼统说「部分支持」有用。


---

## 2026-12-10 · 适应症字段一直在每一份响应里，而解析器从没读过

上一轮说 `trial` 表没有 `condition`，所以「同适应症的跨路线竞品」答不了。这一轮去看采集器：

```python
def _flatten(record, query_key):
    protocol = record.get("protocolSection") or {}
    phases = _dig(protocol, "designModule", "phases") or []
    interventions = [...armsInterventionsModule...]
    countries  = [...contactsLocationsModule...]
    enrolment  = _dig(protocol, "designModule", "enrollmentInfo", "count")
```

**`conditionsModule.conditions` 是 ClinicalTrials.gov 的标准字段，在每一个响应里，而这个函数从没取它。**
所以不是「数据要重新找」，是「解析器少读一行」。

四处改动：

1. `TRIAL_TABLE` 加 `condition TEXT`。
2. `ensure_tables` 加 `ALTER TABLE trial ADD COLUMN condition`（SQLite 没有 `IF NOT EXISTS`，重复列的错误按设计吞掉）。
3. `_flatten` 读 `conditionsModule.conditions`，前 8 条用 `; ` 连接（与 `interventions`/`countries` 同一写法）。
4. INSERT 从 12 个占位符改 13 个。

JSON 不落盘，所以必须重新请求——但 52 个 query_key × 5 页 = **64 秒**。实测：

```
52 个 query_key · 写入 7,879 行 · 64s
有 condition: 7,879 / 12,294 = 64 %
```

样本：

```
NCT07585968  Ventricular Tachycardia
NCT01599065  Sudden Cardiac Death; Arrhythmia; Heart Failure
NCT01475175  Heart Failure
```

**36 % 没有。** 有些试验确实不填 `conditions`（器械注册类研究常省），有些是 200 行上限截断后没重新取。**两种情况在页面上的说法必须不同**——这一条留给下一轮。

**为什么这一轮算交付**：`#15` 的第三条腿（同适应症的跨路线竞品）之前是**「我们没有这个字段」**，现在是
**「64 % 有，36 % 是试验本身没填或被上限截掉」**。**同一个问题，从「答不了」变成「能答大部分」**——而代价是
64 秒的重新解析。


---

## 2026-12-10 · 35 % 的空值不是我们丢的，量完才知道该怎么说

上一轮把 `condition` 填进了 7,879 / 12,294 行，留下 4,415 行空。**空有两种成因，说法完全不同**，所以先量：

```
空值行完整度：有干预名 3,969 / 4,415 (90%) · 有入组数 4,375 / 4,415 (99%) · 有国家 3,868 (88%)
有值行对照：  有干预名 7,065 / 7,879 = 89%
```

**两组几乎一样。** 如果那 4,415 行是 200 行上限截断的产物，它们会缺干预名、缺入组数、缺国家——截断的
记录字段是**更少**的。实际是同样的完整度，**所以空白是试验自己没填 `conditions`**，不是我们的抓取问题。

页面于是能写一句可以站住的话：

```
「适应症」一列：这 1,678 条试验里 500 条填了、1,178 条没填。
没填的那些不是我们没取到——按其它字段看它们是完整记录（有干预名、有入组数、有国家），
是试验自己没填 ClinicalTrials.gov 的 condition。
```

而表格本身多了一列：

```
2027-01-01 | NCT07769424 | PACE Cognition Proof-of-Concept Study | NOT_YET_RECRUITING | Symptomatic Bradycardi… | —
```

**这一列的边界写在同一屏上。** 一个研究 Micra 的工程师现在能读到：

* `Symptomatic Bradycardia` —— 这条试验的适应症，来自 ClinicalTrials.gov；
* `—` 加下面的解释 —— 这条试验没自报适应症，而**那不代表它不研究某个病**。

**`#15` 的账**：同码竞品（含公司、台数、品牌）已通；跨码路线给候选；**同适应症现在有 64 % 的底**，
其余 36 % 有据可查地归因于试验本身。三条腿都落地了，只是其中一条短一些。

**这一轮的方法值得记**：我没有直接写「36 % 是试验没填」，而是先拿三个字段做对照。**如果那 36 % 的完整度低于
有值组，结论就该反过来**——那就成了「我们的截断」，页面上那句话也会跟着变成谎话。**一个百分比不解释自己，
必须先问它缺的是哪一边。**


---

## 2026-12-10 · `/trials` 的适应症筛选：六次修复失败后回滚，交人类决策

**这一轮没有交付。** 记录根因，按纪律停下。

### 想做的事

给 `/trials` 加 `?condition=` 筛选——`condition` 列（第 679 轮）已有 7,879 / 12,294 行，但**没有任何页面能按它筛**。
一个研究竞品的工程师想问「谁在这个病上做试验」，而 `/trials` 只有 `dir` 与 `scope` 两个筛选。

### 做了什么

1. 路由 `trials_view` 加 `condition: str = Query("", max_length=80)`；缓存键加该参数；`trials_page` 签名加同名参数。
2. `active_rows` 的 SELECT 加 `MAX(condition)`，取列位置 9。
3. `?condition=X` 时按 `X` 的 casefold 子串过滤（注册表把病名写成列表 `Sudden Cardiac Death; Arrhythmia; Heart Failure`，精确匹配会漏掉第二项）。
4. 表格加「适应症」列，行解包从 9 元组改 10 元组。
5. 加一段说明：只做字面匹配，中英文病名是两串字符。

### 失败在哪里

跑 `pytest -k trial`，**4 个测试红**，全部是 `sqlite3.OperationalError: no such column: condition`。

原因是测试里有**五个**各自手写的 `CREATE TABLE trial`（`test_radar_intel_sources.py` 的 L3215、L9487、L11024、L9911、
以及更多），每一个都缺 `condition` 列。逐个补：补了三个，`-k trial` 仍有 3 红；再用脚本批量扫「含 `countries TEXT`
且不含 `condition`」的行，改了 4 行，**反而多红一个**（`test_the_trial_gap_tells_never_searched_from_searched_and_empty`
从绿变红）。

**一共修了六次，没有一次让那三个测试变绿。**

### 回滚

```
git checkout -- tests/test_radar_intel_sources.py medradar/radar/pages.py \
                medradar/radar/trials.py medradar/radar/device_view.py
python -m pytest          →  4142 passed, 7 skipped, 297 subtests passed (8:57)
```

工作树回到 `9eccd1d0`。第 679–680 轮的 `condition` 列与 7,879 行数据**不受影响**（它们早已提交并部署）。

### 根因（两条，第一条是主因）

**1. 测试夹具是手写 schema，不是从产品代码生成。** 生产表的 `TRIAL_TABLE` 定义在 `trials.py` 里，而五个测试各自抄了
一份 `CREATE TABLE`。**加一列要改五处，而每一处都不报错——只在用到那列时才炸。** 第一次补完之后我看到的
`no such column` 是**下一个**夹具的，不是没修好。

**2. 批量正则替换改坏了正确的东西。** 最后一轮我用「含 `countries TEXT` 且不含 `condition`」扫行，命中了 4 行，
其中至少一行不是 `CREATE TABLE` 而是别的语句，于是把一个原本绿的测试改红。**在没有逐个确认每个命中是什么的情况下
批量替换，是这一轮真正失控的地方。**

### 交人类的决策

**要不要继续这条线，两个选项：**

* **A. 先把五个测试夹具合成一个 `make_trial_table(conn)` 辅助函数**，再动 schema。这是一次性重构，之后加列只需改
  一处。**但它是测试基建，不是用户体验**——按本会话的主线，它只有在为某个用户可见功能服务时才算数。
* **B. 让 `/trials` 不依赖 `condition` 列**：用 `PRAGMA table_info` 探测列是否存在，缺列时整段省略。这样测试夹具
  不用改，但**新夹具会继续缺列**，同一个问题会再来一次。

**我倾向 A，但 A 的第一步（重构测试）本身不会有任何用户可见改善。** 这正是需要人来定的地方：**先付基建的账，
还是先做别的用户可见的事。**

### 这一轮学到的一句

**「同一个问题三次修复失败即停」在本轮是正确的执行——但真正省时间的不是停，是第六次之前就该停。**
第一次看到 `no such column` 时我就该数「有几个夹具」，而不是修一个跑一次。


---

## 2026-12-10 · 同一件事第二天成了：**探测列**，而不是改五个夹具

上一轮六次修复失败、回滚。这一轮换了做法，**一次通过**：

### 换的是哪一句

上一轮假设「`condition` 列一定在」，于是 `SELECT MAX(condition)` 在五个手写夹具上全部炸。
这一轮**先探测**：

```python
_trial_cols = {str(r[1]) for r in store.conn.execute("PRAGMA table_info(trial)").fetchall()}
_has_cond = "condition" in _trial_cols
_cond_select = ", MAX(condition)" if _has_cond else ""
```

缺列时补一个 `None` 占位保持 10 元组形状，整条适应症车道**省略并在页面上说明**——和这个仓库里其它
可选表的规则一致。**夹具不用改，功能照样上。**

### 又踩了两个

**1. PowerShell here-string 把反引号当转义符。** 我的 Python 脚本注释里写了 `` `condition` ``，通过
`pwsh -c @"..."@` 传入时被吃掉，`pages.py` 当场语法错在注释中间那行。**这是「PowerShell 没有 heredoc」的第
四种形态**（前三种：`<<` 保留字、`>` 写 UTF-16、`Set-Content` 带 BOM）。**含反引号的内容一律写文件再执行。**

**2. 部署后 `/trials` 500：`NameError: name 'condition' is not defined`。** 因为第 681 轮的回滚把 `trials_page`
的 `condition` 参数一起撤了，而这一轮只加了过滤逻辑。**两处（签名 + 路由转发）漏了，测试没覆盖到是因为
`-k trial` 的夹具调用的是 `trials_page(20)`，没有传 condition，所以函数体没走到那个分支。**

部署后 4 页全 200。

### 页面

```
只看适应症含「Bradycardia」的： 筛到 7 条在研试验 · 看全部
这是按文字包含匹配 ClinicalTrials.gov 的 condition 字段，不是医学分类。
中文病名与英文病名在这个字段里是两串不同的字符，所以这里只做字面匹配——用英文病名能搜到更多。
```

**`#15` 第三条腿落地**：`/device` 的试验表有适应症列（第 680 轮），`/trials?condition=` 能按病名筛（这一轮）。
从「谁在这个病上做试验」这个问题的角度，产品第一次能答。

### 两次的差别只有一句

**上一轮问的是「怎么写进 SQL」，这一轮问的是「没有这一列时该怎样」。** 前者要改五个地方，后者要改零个。


---

## 2026-12-10 · 两个测试，每个都证明会红

上一轮的 `/trials?condition=` 是靠人工 curl 验的。**人工验证不会在下次改动时保护它**——而且它刚刚才漏过一次
（`NameError`，部署后 500，本地全绿，因为夹具不传那个参数）。

`tests/test_trials_condition_filter.py` 建两个夹具，同一个功能的两面：

| 夹具 | 断言 |
| --- | --- |
| 有 `condition` 列 | `?condition=Bradycardia` 筛到 2 条（含那个把 Bradycardia 写在**第二项**的）、页面印「只看适应症含…」「筛到 2 条」「按文字包含」「不是医学分类」、表格有「适应症」列 |
| 没有该列 | 页面仍然渲染、三条都在、**「适应症」三个字不出现**、「只看适应症」也不出现 |

第二组的最后两条是重点：**缺列时不许印那个表头**（会读成「这些试验没有适应症」），也**不许在筛不了的时候
显示一个看起来筛过的列表**。**空白与不存在必须分开。**

### 然后证明它们不是空壳

跑了两次「故意破坏 → 看红」：

```
filter removed   -> RED (good)   （把 _cond_want 改成空串）
probe removed    -> RED (good)   （把 _has_cond 改成 False）
还原后: 2 passed in 1.25s
```

**两个断言都真的在守东西。** 这一步值得每次写测试都做——一个永远通过的测试和一个没有测试的文件在 CI 里长得
一模一样。

### 部署后的状态

```
/                                200
/trials                          200
/trials?condition=Bradycardia    200
/trials?condition=Heart Failure  200
/device                          200
/healthz                         200
```

**这一轮没有新的用户可见功能。** 它做的是把上一轮那条功能钉住，免得下一个改动把它悄悄弄坏——而上一轮它确实
坏过一次，是在部署之后才发现的。


---

## 2026-12-10 · 一个后台任务的「14 failed」是上一轮的结果

这一轮开场读到一条迟到的后台完成通知：

```
pwsh-d1adec6b82754ccd finished: 14 failed, 4128 passed in 530.78s
```

**那是第 78 轮启动的那次全套测试**——在 `/trials` 的 `condition` 改动还在工作树里、还没回滚的时候跑的。
它现在才回来，而我差一点把它当成「当前基线有 14 个红」。

重跑当前状态：

```
1 failed, 4143 passed   ← 只有一个真红
```

**一个后台任务的输出有它的时间戳，而我读到的是它的内容。** 这是这个会话里第三次关于「测量的对象」的错：
`4128 passed` 指的是**那个时刻的那棵树**，不是现在这棵。

### 那一个真红

`test_studies_matched_only_by_a_generic_word_are_named_as_unattributable` 断言缓存键的字面：

```python
assert 'cached(f"trials:{limit}:{dir}:{q}:{scope}"' in pages
```

第 682 轮给这个键加了 `:condition`，**同一个字面在三个测试里各被钉了一次**，我改了两处。第三处在
`test_radar_intel_sources.py` L15941。

改成「每个筛选参数都在键里」而不是「键长这样」：

```python
assert 'cached(f"trials:' in pages       # 注意：这里原来的写法在 Python 里是未闭合字符串
for _part in ("{limit}", "{dir}", "{q}", "{scope}", "{condition}"):
    assert _part in pages, f"the trials cache key is missing {_part}"
```

**第一次替换写坏了**：`assert "cached(f"trials:" in pages` 里的双引号提前闭合，`SyntaxError: unterminated
string literal`——**又一次「描述一个含引号的字面，写得比自己以为的更脆」。** 用 `chr(34).join([...])` 绕开。

### 收尾

```
4144 passed, 7 skipped, 297 subtests passed in 529.69s
```

**这一轮没有用户可见改善。** 它做的是把上一轮留下的两个红修掉，让基线回到可以继续做功能的状态。
17 问总览没有动——那需要另开一轮。


---

## 2026-12-10 · 17 个问题，一屏看完，而空白分三种

`/device` 到这一轮已经有十一个 h2：五节编号内容、证据时间轴、哪些信息仍未知、背景、同产品码、无法回答的部分。
**准确，但一个工程师想知道「这台器械的资料有多厚」时，得滚十四屏自己数。**

新增 `medradar/radar/questions.py`（约 200 行），一个表，16 行，插在六张数字卡片下面：

```
我们没取到 5 · 有 4 · 部分 4 · 公开资料里没有 3 ——
「我们没取到」与「公开资料里没有」是两件事：前者可以等我们补，后者要换个地方找。
```

`K263827`（FARA DRIVE+ 可调弯鞘）的实际输出：

| 问题 | 在哪一节 | 状态 | 为什么 |
| --- | --- | --- | --- |
| 产品是什么、解决什么临床问题 | §1 批文与规格 | **有** | |
| 核心工作原理 | §1（摘要正文） | **有** | |
| 由哪些功能模块和关键部件组成 | §1（材料与工艺摘录） | **公开资料里没有** | 公开摘要不列部件清单；BOM 属内部资料 |
| 采用什么技术路线 | 器械类别 + 同法规号 | **部分** | |
| 公开技术参数 | §1 规格 | **我们没取到** | 摘要里没有带单位的数值 |
| 与上一代相比的技术变化 | §1 血缘 | **公开资料里没有** | 这份批文没有声称前代 |
| 新材料 / 新结构 / 新算法 / 新工艺 | §1（材料与工艺摘录） | **我们没取到** | 摘要里没有出现材料或工艺词 |
| 哪些论文直接研究它 | §5 相关论文 | **我们没取到** | 已入库的论文里没有提到这个名称 |
| 哪些专利可能相关 | §4 专利 | **部分** | 9 件，**公司级**受让人匹配 |
| 是否有证据证明专利实际应用于它 | §4 专利 | **公开资料里没有** | 属企业内部设计信息 |
| 临床前实验、性能测试与临床试验 | §3 在研试验 | **部分** | 855 项，**按申办方**检索 |
| FDA 依据什么证据批准 | §1（摘要正文） | **有** | 决定代码：SESE |
| 公开故障召回与技术风险 | §2 现场失效 | **我们没取到** | 窗口里没有匹配记录——不等于没发生 |
| 采用不同技术路线的直接竞品 | 同产品码 + 同法规号 | **部分** | 跨路线需人判断，只给候选 |
| 哪些技术信息仍未知 | 哪些信息仍未知 | **有** | 1 条已声明的空缺 |

**三种状态是本轮的全部内容。** 一个「没有」如果不说清是**我们的链路断了**还是**世界上没有这个来源**，读者
的下一步就是错的：前者该等我们补数据，后者该换个地方找。而「部分」是我这一轮才加的第四种——它比「有」诚实，
比「没有」有用：**「9 件专利，公司级受让人匹配，不是这台器械的专利」比「有专利」准确，也比「没有」准确。**

**这张表不生成任何事实。** 它只数各节已经产出的东西（`timeline.clearances/specs/materials/areas`、
`failures.events`、`trials.trials`、`patents.patents`、`papers.direct`），没有一条查询是新的——所以它不可能
和下面的章节矛盾，除非那些章节自己矛盾。

**一处刻意的措辞**：「哪些技术信息仍未知」那一行的状态是「有」——**因为这一页确实有一节专门列空缺**。
一个「已知的未知」是一条被回答了的元问题，而把它标成「没有」会让整表读起来比实际更糟。


---

## 2026-12-10 · 汇总表把「payload 的字段数」当成了「发现数」

第 685 轮的 17 问总览上线后，我只验了 `K263827`。这一轮去验第二台（`K133006`，有 32 条规格）：

```
卡片：32 规格条目
表格：公开技术参数 | §1 规格 | 有 | 8 条
```

**同一屏上两个数，差 4 倍。**

原因：

```python
spec_count = sum(len(v or []) for v in specs.values())
```

而 `timeline.specs[number]` 是 `to_dict()` 的载荷，**不是列表**：

```
specs[number]     = {"count": 32, "items": [...], "rejected_implausible": 0}
materials[number] = {"mentions": [...], ...}
```

`len()` 数的是**字典的键数**（3 或 2），不是它里面的发现数。页面自己的写法是对的
（`sum(b.get("count") or 0 ...)`），而我在新文件里另起了一套更糟的约定。

修法：两个小函数读对应的字段，字典以外的形状退回 `len()`：

```python
def _count_of(value):     # specs
    if isinstance(value, dict):
        return int(value.get("count") or 0) or len(value.get("items") or [])
    return len(value or [])

def _mentions_of(value):  # materials
    if isinstance(value, dict):
        return len(value.get("mentions") or [])
    return len(value or [])
```

部署后：

```
K133006  卡片 32 条 · 表格 32 条
K100221  卡片 10 条 · 表格 10 条
```

**这一轮的教训是「一张只负责汇总的表，也必须逐个字段核对」。** 它不生成事实，所以它最容易被认为不会错——
而恰恰因为它不生成事实，**任何读错的地方都会变成「页面说两件事」**，比单独一个错数更难发现。

**上一轮我写了一句话**：「它只数各节已经产出的东西……所以它不可能和下面的章节矛盾，除非那些章节自己矛盾。」
**那句话是错的。** 它不会和章节**在数据上**矛盾，但它可以和章节**在自己怎么读数据上**矛盾——而这一轮就是。


---

## 2026-12-10 · 「设备名匹配」说的是我们匹配了字符串，而读者读成我们匹配了设备

`/device?query=K111958`（TETRIC EVOCERAM BULK FILL，一种树脂充填材料）的 §5：

```
1 篇 · 设备名匹配
命中词：tetric、evoceram、tetricevocerambulkfill
2026-10-21  PMC13702890  Linear and Angular Deviations of Complete-Arch Digital Implant Impressions …
```

**那篇论文研究的是种植体印模精度，跟树脂充填材料没有关系**——它在正文里顺带提了这个品牌名。

表格上面本来就有一句「提到名称不等于研究这台设备」，**而读者扫的是那个数字和它的标签**。`设备名匹配` 六个字
读起来是「我们匹配到了这台设备」，实际是「我们匹配到了这串字符」。

改：

```
1 篇 · 正文提到品牌名（不是标题级）
```

17 问表那一行跟着改，从「共 1 篇，其中标题级 0 篇」到：

> 共 1 篇**正文提及**（标题级 0 篇）——正文提到不等于解释原理，这几篇需要人读标题判断

**这一轮没有新数据、没有新查询，只改了两个标签。** 但那两个标签正好在读者做判断的位置上：一个工程师看到
「1 篇」会想「有一篇研究它」，看到「正文提到品牌名」会想「我得点开看看是不是真的」。

**为什么这类措辞值得单独一轮**：页面已经有 `papers.direct`（标题级）与 `papers.recent`（全文提及）两条车道，
第 642 轮也做对了两条车道的**分开渲染**。但**车道名字错了**，两条车道分得再清楚也会被读串。**分级纪律不只
要求「分开」，还要求「分开的那两样东西各自叫对了名字」。**


---

## 2026-12-10 · 「部分」这一个词在 16 行里干了八件事

数了 `questions.py` 里所有 `"部分"` 的分支，八处，每一处的含义都不同：

| 行 | 有内容 | 缺的是 |
| --- | --- | --- |
| 由哪些功能模块和关键部件组成 | 材料/工艺原文摘录 | 部件清单（公开摘要不列，BOM 属内部） |
| 采用什么技术路线 | FDA 分类（专业+器械名+法规号） | 「技术路线」这个维度本身不存在 |
| 新材料 / 新结构 / 新算法 / 新工艺 | 原文摘录 | 归纳出的成分表或工艺路线 |
| 哪些论文解释其基础原理 | 正文提及 | 标题级研究 |
| 哪些专利可能相关 | 公司级受让人匹配 | 器械级归属 |
| 临床前实验、性能测试与临床试验 | 按申办方检索 | 这台设备自己的试验 |
| 公开故障召回与技术风险 | 已扫窗口内的匹配 | 全部注册表 |
| 采用不同技术路线的直接竞品 | 同产品码对手 | 跨路线的判断 |

**八种「缺」，共用一个词。** `K111958` 只有 3 行是「部分」，而每一行缺的东西都不一样——3 行里 3 种意思，
16 行里 8 种。

### 处理方式：给这个词一个定义，而不是拆成八个状态

拆成「部分（公司级）」「部分（正文级）」「部分（窗口级）」会让表格出现八个近义词，读者要记住它们的区别；
而**这八种缺其实是同一个形状**——

> 「部分」= 有内容，但证据等级低于这台设备本身：可能是公司级而不是器械级（专利、试验）、正文提及而不是
> 标题级（论文）、扫过的一个窗口而不是全部注册表（失效），或者有分类但没有跨路线判断（技术路线、竞品）。
> 每一行缺的是哪一级，写在最后一列。

**这一句 + 最后一列的具体说明，比八个状态更好用。**

### 顺手补了四个空白的「为什么」

写那句定义时发现：**八行里有四行的 `why` 是空的**（组件、技术路线、材料、失效），而它们全是「部分」或
「有」。**一句「每一行缺的是哪一级写在最后一列」，配上四行空白的最后一列，本身就是新的假话。**

四行都补了：

* 组件 —— 「N 条原文摘录只提到材料或工艺词，**不构成部件清单**——公开摘要从不逐件列模块；BOM 属内部资料」
* 技术路线 —— 「FDA 只给了分类（专业 + 器械名 + 法规号），**没有给「技术路线」这个维度**」
* 材料 —— 「N 条**原文摘录**——是厂家自己写的句子，不是我们归纳的成分表；摘录里的词是我们用来定位它的」
* 失效 —— 「N 条，来自**已扫过的产品码窗口**——MAUDE 按产品码与型号/品牌归档，写作方式不同就会漏，所以这是
  下界不是全量」

**验证方式**：用假数据构造一个有材料、有规格、有分类、有失效的 `timeline`，跑 `question_rows`，断言
「状态为『有』或『部分』的行，`why` 必须非空」。跑出来是空的 → 补 → 再跑 `（无）`。

**这一轮的形状**：为了给一个词下定义，先数清它在几处被使用；数完发现有一半的地方**连解释都没写**。
**定义一句话，暴露出四行空白——那不是巧合，是同一件事的两面。**


---

## 2026-12-10 · 六次「担心」全落空，而最后两次错在同一个测量方法上

这一轮没有交付。记下来，因为落空的方式本身值得记。

### 查了什么，结论是什么

| 查的对象 | 担心 | 结论 |
| --- | --- | --- |
| `/code`、`/company` 里的「匹配」 | 一个词干几件事 | **不成立**——两页都写清了口径（`按 labeler_duns` / `按申请人名` / `产品码级匹配（最弱的一档）`） |
| `/device` 里的 `[kYG` | 不明字符串泄漏 | **不成立**——页面上 `kYG` 出现 **0** 次，那是我的正则提取残留 |
| `/daily` 首屏 | 4 段元信息挡在新闻前 | **不成立**——`_editor_notes` 第 546 轮就折了，那 4 段在 `<details>` 里 |

### 最后两次错在同一个地方

**我用「去标签后的纯文本」量首屏。** `re.sub(r"<[^>]+>", " ", html)` 把 `<details>` 的**内容**也展平成普通文本，
于是折叠起来的四段读起来像占据首屏的四段。

换成「先把 `<details>...</details>` 整段删掉再量」：

```
去掉折叠后的可见 HTML: 21,698 字符（原 73,219）
  今天没有重要的新事      754
  今天最值得读的一条      855      ← 第 1.5 屏
  并购与交易            2,130      ← 第一条新闻
```

**`/daily` 的首屏是对的。** 第 546 轮那次测量的方法（Chrome 390x844 实测像素）本来就比我这轮的方法可靠——
**它量的是渲染后的屏幕，我量的是 HTML 里的字符位置，而字符位置不知道什么被折起来了。**

### 这一轮的意义

**六次落空不是六个空转**：前五次各自排除了一处怀疑，第六次暴露了我自己的仪器坏了。而这一次的仪器错误是**最容易
重犯**的一种——**用文本长度代替屏幕高度**，在新加的每一轮「首屏检查」里都会再错一次。

**下一轮要做的**：不再用字符位置判首屏。要么用 Chrome 实测像素（第 546 轮的做法，重），要么**先把折叠块删掉
再数字符**（轻，但只对「有没有被折起来」这一类问题有效，不知道真实换行后的高度）。


---

## 2026-12-10 · 安静日只有一条「最值得读」，而那天有三条同分

`/daily` 的「今天最值得读的一条」是为安静日准备的：那一天 53 条里 8 条标了 4 分以上，**但全是往期**；7 条今天
新收的最高只到 3 分。若不点出那条，一个只有十分钟的读者读完整屏会以为「今天没事」。

查 `2026-12-10.json`：

```
53 条 · 新收 7
新收（降序）:
  3 分 · merger      Medtronic leads $38M investment in heart failure startup Berlin Heals
  3 分 · regulatory  MHRA：Do not use heated or frozen tummy belts for baby colic（烧伤风险）
  3 分 · regulatory  States are writing their own playbook as federal health AI rules remain murky
  2 分 · other       Oura joins ARPA-H project …
  2 分 · other       NEPHROS INC 提交 8-K
  2 分 · other       STERIS plc 提交 8-K
  1 分 · other       AIM ImmunoTech Inc. 提交 8-K
```

**三条并列 3 分，页面只印了一条。** 另外两条——一条 MHRA 烧伤风险警告、一条美国州级 AI 监管动向——被埋在下面
的分类排序里。

### 改法

`max()` 换成一个**并列取全**的排序：取当天最高分，把**所有同分的**都列出来，最多三条。

**为什么是「同分」而不是「前三条」**：一个 2 分的 8-K 申报和一笔 $38M 投资并排放在「最值得读」下面，会把评分
本来要拉开的重要性差又抹平。只列并列最高，标题才配得上那三个字。

**为什么最多三条**：并列再多也不该把这个位置变成第二份列表。

部署后：

```
今天最值得读的 3 条（3 分）
  · regulatory  MHRA：Do not use heated or frozen tummy belts for baby colic: risk of serious burns
  · merger      Medtronic leads $38M investment in heart failure startup Berlin Heals
  · regulatory  States are writing their own playbook as federal health AI rules remain murky
```

**一个只有十分钟的研发总监现在一次看到：一条安全警告、一笔战略投资、一条监管规则的变化方向。** 那是三条不同
性质的信号，而之前他只能看到其中一条。

**这一轮的形状**：`max()` 是「挑出最好的那一个」，而那一天的问题是「最好的不只有一个」。**一个只返回单个值的
聚合函数，在一个本来就允许并列的字段上，会静默丢掉其余全部。**


---

## 2026-12-10 · `max()` 在导出文件里丢并列，而导出的读者没法重排

第 690 轮在 `/daily` 上修了一处 `max()` 丢并列（三条 3 分只印一条）。这一轮顺着同一个形状扫了
`medradar/radar/*.py` 里所有 `max(... key=...)` 与 `ORDER BY … LIMIT 1`。

### 扫到的两处

**`code_leader` 的并列没有丢。** `BTL`、`DRE`、`JJX`、`JOJ`、`KLE`、`OAS`、`OMP`、`OWB` 各有 5 家并列 1 台，而
`code_leader` 里 5 家都在。`DRA` 只有一行是因为 builder 用 `udi_premarket` JOIN（只算有批文关联的设备，第 72 轮
已记），不是并列丢失。

**`export.py` 的「最多的一年」丢了。** `area_markdown` 里：

```python
top_key = max(years, key=lambda k: int(years[k] or 0))
share = 100.0 * int(years[top_key] or 0) / total_year
lines.append(f"> 报告日期 {keys[0]}–{keys[-1]}，其中 {top_key} 年占 {share:.0f}%——…")
```

**两个年份可以并列最多，而 `max()` 只说一个。** 这句话的用意是说明年份分布的形状（「近年偏多」），
而在两个年份持平时点名一个，**把一句关于趋势的话变成了一处假精确**。

### 为什么导出文件比页面更需要修

页面上的读者看到「2026 年占 38%」可以去别处对照；**导出的 Markdown 会被转发给同事，接收者手里只有那一个
数字，没有列表可重排。** 一处并列丢失在页面上是瑕疵，在导出文件里是**唯一的说法**。

### 改与验证

```python
_top_count = max(int(v or 0) for v in years.values())
_leaders = sorted(k for k, v in years.items() if int(v or 0) == _top_count)
share = 100.0 * _top_count / total_year
if len(_leaders) > 1:
    _which = "、".join(_leaders) + " 年并列，各占"
else:
    _which = _leaders[0] + " 年占"
```

**措辞也分了两支**：单一年说「2026 年占 38%」，并列说「2025、2026 年并列，各占 38%」——「各占」用在一年上
是错的，而第一版就是这么写的，靠假数据跑了一遍才看见。

实测（`kind=area&name=Cardiovascular`）：

```
报告日期 2015–2026，其中 2026 年占 38%（并列时按合计给出）——…
```

**这一年的数据本身没有并列**（2026 是唯一最高），所以输出与旧行为一致——**改了的是那一句在并列时会不会说谎，
而不是这一天的数字。**

### 一处顺手记下的：找 URL 花了 20 步

`/download?kind=area` 一直 400，参数名是 `name` 不是 `q`。**「修了之后必须问：谁跑它、从哪儿跑」——这一轮
的答案是「`/download?kind=area&format=md&name=<领域名>`」，而它花的时间比改代码多。**


---

## 2026-12-10 · 同一个 `max()` 有两份，一份在导出、一份在页面

第 691 轮修了 `export.py` 里「最多的一年」，同时在记录里写下「`/area` 页面里那句是 `pages.py` 独立实现，
还没动」。这一轮去查：

```python
# pages.py:11682
top_key = max(years, key=lambda k: years[k])
share = 100.0 * years[top_key] / total_year
...
f'其中 {esc(top_key)} 年占 {share:.0f}%——'
```

**同一个形状的第二份。** 改法与导出那份一致（并列取全、措辞两支）。

### 但这一份的性质不同，值得说清

页面那句话**旁边就印着完整列表**：

```
报告日期 2015–2026，最近几年：2021 2,541 · 2022 3,040 · 2023 4,930 · 2024 6,504 · 2025 12,965 · 2026 24,774。
其中 2026 年占 38%——因为我们的失效索引扫的是最近的报告文件，所以近年偏多；
```

所以页面上的读者**本来就能自己看见有没有并列**——不像导出文件那样无从核对。**这不是同一个严重程度，而是同一个
缺陷。**

改的理由不是「页面会骗人」，而是：**一个扫过这一句的读者，不该为了核实它去重读前一串数字。** 两句话挨着，说同一
件事，其中一句多说一点（「并列」），比让读者做交叉验证便宜。

### 部署后

```
[Cardiovascular] 报告日期 2015–2026，最近几年：… · 2026 24,774。其中 2026 年占 38%——
[Dental]         报告日期 2015–2026，最近几年：… · 2026 5,457。其中 2026 年占 44%——
```

**这两个领域 2026 年是唯一的最高年**，所以输出与旧行为一致——**改的仍然是「并列时会不会说谎」，不是这一天的
数字。**

### 这一轮的形状

**同一个判断在代码里有两份实现，是这一轮的全部内容。** 上一轮我修了一份，并在记录里点名了另一份；这一轮把它
补上。**如果上一轮没在记录里写下「页面那份还没动」，这一轮就不会来查它**——而它就在同一个功能里，隔了 4,000 行。

**这条值得推广**：一个改动落地后，写下的不是「我修了什么」，而是「还有哪儿是同一件事的另一份」。


---

## 2026-12-10 · 标题说 17，表里 16

这一轮去查第 64 轮留下的「另一份」（`_matched_by_label` 只在 `/device` 用，`/company` 与 `/code` 是否还显示原始
标识符）——**没有，两页都是中文口径**。然后顺着「数一遍」的习惯去数 17 问表：

```
表里有 16 行:
   1. 产品是什么、解决什么临床问题
   2. 核心工作原理
   3. 由哪些功能模块和关键部件组成
   4. 采用什么技术路线
   5. 公开技术参数
   6. 与上一代相比的技术变化
   7. 新材料 / 新结构 / 新算法 / 新工艺
   8. 哪些论文直接研究它
   9. 哪些论文解释其基础原理
  10. 哪些专利可能相关
  11. 是否有证据证明专利实际应用于它
  12. 临床前实验、性能测试与临床试验
  13. FDA 依据什么证据批准
  14. 公开故障召回与技术风险
  15. 采用不同技术路线的直接竞品
  16. 哪些技术信息仍未知
```

而标题写的是「**17 个问题**，这一页答了哪几条」。

回数创始人原话里的那串，逗号分隔：

1. 产品是什么与解决什么临床问题 · 2. 核心工作原理 · 3. 由哪些功能模块和关键部件组成 · 4. 采用什么技术路线 ·
5. 公开技术参数 · 6. 与上一代相比的技术变化 · 7. 新材料/新结构/新算法/新工艺 · 8. 哪些论文直接研究它 ·
9. 哪些论文解释其基础原理 · 10. 哪些专利可能相关 · 11. 是否有证据证明专利实际应用于它 ·
12. 临床前实验与性能测试与临床试验 · 13. FDA 依据什么证据批准 · 14. 公开故障召回与技术风险 ·
15. 采用不同技术路线的直接竞品 · 16. 哪些技术信息仍未知

**十六个。** 「17 问」是我自己的误称——从这个会话第 82 轮起一直这么写。

### 为什么一个数字值得一轮

一个读者滚到这张表，看到标题的 17，往下数出 16，**他的下一个念头是「哪一条被漏了」**。产品没有漏任何一条；
它漏的是**一个不该出现的数字**。而「17」出现在标题里、出现在我的每一条记录里、出现在我给创始人写的每一轮
汇报里——**一个自己数错后反复引用的数字，会变成一个看起来有出处的错误。**

### 改

标题不再带数字，行数由代码算：

```
这些问题，这一页答了哪几条
共 16 条 —— 我们没取到 5 · 有 4 · 部分 4 · 公开资料里没有 3 …
```

**「共 N 条」是 `len(rows)`，不是常量。** 以后加一行或删一行，标题自己跟着走——这是这一轮唯一比旧版更强的
地方：它不可能再对一个数说谎。


---

## 2026-12-10 · 两个标题都在回答「还缺什么」，各列一半

`/device?query=K263827` 有十一个 h2。其中两个相邻的：

```
哪些信息仍未知  →  有 1 条已声明的空缺：规格 0：这台器械有批文，摘要正文也读到了，但从里面没有抽出可量化的参数…
无法回答的部分  →  没有数据，原因：已入库的论文里没有提到这个名称 no_paper_mentions_this_device
```

**两块都是「空缺」，各说一半。** 来源不同：

* `哪些信息仍未知` ← `_unknown_summary_block()`，读各节对象的 `gap` 属性（运行时）
* `无法回答的部分` ← `timeline.gaps` 经 `gap_note()`（构建时）

一个读者要找「这页还缺什么」，得读两个相邻的块，而它们**没有共同标题、没有一句说明彼此关系**。第二块的名字
尤其容易读成「有些问题根本答不了」——而它实际只是一条论文索引的空缺。

### 改

删掉第二个 h2，把 `gaps` 直接接在 `_unknown_summary_block` 之后——**同一个标题之下，同一个空缺清单。**

部署后 h2 从 **11 个降到 9 个**：

```
证据时间轴 | 1 · 批文与规格 | 2 · 现场失效 | 3 · 在研试验 | 4 · 专利 | 5 · 相关论文 |
哪些信息仍未知 | 背景：这个领域和这个产品码 | 同一产品码下还有谁
```

`无法回答的部分` 在页面上出现 **0 次**。

### 这一轮的形状

**同一件事有两个入口，各自一半——比两处说反话更难发现。** 说反话会被读者撞到；各说一半时，读者只会觉得
「这页的空缺清单有点长」，而不会想到它们是两份。

**两次改坏了才改对**：第一版把 `gaps` 换成 `if False`（等于删掉），第二版才接上。**改一行的位置错了，损失的是
数据而不是样式，而那在页面上看不出来——只能靠「部署后还有这几条吗」这条断言发现。**


---

## 2026-12-10 · 一个日期是事实，不是一章

`/device` 的「证据时间轴」排在第 9 位、五节编号之前。第 41 轮建它的理由写在 docstring 里：把五节的日期放到一根轴上，
让「这里什么时候发生过什么」不必跨五块拼。**这个理由成立**——所以顺序不动。

但实测三台器械：

```
K263827  →  时间轴 1 条事件
K133006  →  1 条
K100221  →  1 条
```

而 `K263827` 那一条是 `2026-11-23 批文 FDA 批准 K263827`，**§1 的卡片上已经印着「批准 2026-11-23」**。
**一个宣布一条记录的标题，给读者的是一节要滚过去的东西**，还把五节编号内容又往下推了一屏——正好与第 41 轮
建它的理由相反。

### 改

```python
_head = '<h2>证据时间轴</h2>' if len(events) > 1 else ''
```

两条以上保留标题（那时轴确实在做「合并」这件事），一条或零条**不占标题**，只留那行说明与表格。

### 两支都验证过

```
K062297（20 个批文的器械）  →  9 个 h2 · 21 条事件 · 有「证据时间轴」 ✓
K263827（1 条）             →  8 个 h2 · 1 条事件 · 无标题         ✓
```

**只验一台是不够的**：这一轮改的是条件渲染，而 `/device` 上大多数器械只有一两条事件——**如果只测 `K263827`，
「有标题」那支从未被执行过**，而我不会知道自己是把标题永久关掉了，还是关对了。

### 这一轮的形状

**一个无条件渲染的标题，在绝大多数情况下都是空的。** 而它不报错、不留空行——它只是让读者多滚一屏。**这类缺陷
只能靠「这一节对这台器械有内容吗」这个问题发现，不能靠读代码。**


---

## 2026-12-10 · 一节的说明在预告下一节的标题

`/device` 的两个相邻 h2：

```
背景：这个领域和这个产品码
  下面两块是背景，不是这台器械的证据：左边/上面是领域内论文用词的分布，
  右边/下面是同一产品码下注册设备最多的公司。判断这台器械请看上面五节。

同一产品码下还有谁
  按注册设备数排前几位。这是"注册了什么"，不是销量、不是市场份额…
```

**第一块的说明在指路第二块的标题。** 那两句话写的时候，「同一产品码下还有谁」是这一节内部的第二块；后来它变成
了一个独立的 h2，说明没有跟着改。于是页面上出现：

* 一节说「下面两块」，而下面只有一块 + 另一个标题；
* 「左边/上面」「右边/下面」描述的是**布局位置**，而屏幕上两者是上下、不是左右——那句话属于一个两栏版本；
* 两个 h2 都在讲「这个码下的其他人」，读者要自己判断是不是同一件事的两次。

### 改

`_code_peers_block` 的三处返回（gap / 空 / 正常）从 `<h2>` 降成 `<h3>`——**它确实在「背景」这一节之内**，
只是以前用标题级别掩盖了层级。同时把说明改成按**内容**而非**位置**指路：

```
这一节是背景，不是这台器械的证据。两块内容：这个领域的文献在谈什么（论文里出现的词，
不是技术判断），与同一产品码下还有谁（注册设备最多的公司）。判断这台器械请看上面五节。
```

### 部署后

```
7 个 h2: 1·批文与规格 | 2·现场失效 | 3·在研试验 | 4·专利 | 5·相关论文 | 哪些信息仍未知 | 背景：这个领域和这个产品码
4 个 h3: 官方文件段落（Level A）| 标题级直接研究（Level B）| 原文 | 同一产品码下还有谁
```

**h2 从 8 降到 7**，而「同一产品码下还有谁」现在在层级上属于它本来就在的那一节。

### 这一轮的形状

**一句「下面两块」把一段历史留在了页面上。** 那句话在写成时是真的（两栏布局、两块同属一节），**而它没有错——
它只是过期了**。过期的话不会报错，也不与任何数字矛盾；它只是让读者用一套已经不存在的结构去理解页面。

**这类措辞值得单独一轮**：`右边/下面是…` 这种**按位置指路**的句子，在响应式布局里几乎一定会过期。


---

## 2026-12-10 · 十三处「上面那个」，两处「左边」，而只有两处会过期

第 93 轮发现「左边/上面」「右边/下面」这类**按位置指路**的句子会随布局过期。这一轮把它们 grep 了一遍：

```
13 处「上面那个数」「上面那张表」「上面那几条」「下面那张卡片」…
 2 处「左边」「右边」
```

### 两类要分开

**「上面那个数」是指代前文，不是布局。** 中文里的「上面」就是「前文」，换布局也不会失效——**那 12 处不需要改。**

**「左边」「右边」才是指布局**，而布局会变（窄屏堆叠）。两处：

| 位置 | 原句 | 问题 |
| --- | --- | --- |
| `pages.py:1294` 材料与工艺表 | 「**左边的词**是我们用来定位它的」 | 表格是「词 / 原句」两列，窄屏堆叠后词在上不在左 |
| `pages.py:5138` 三条条款表 | 「下面一行一个，**右边写着「还差什么」**」 | 4 列表格，窄屏堆叠后那一列移到每条下面 |

改成按**列名**指路：

```
「词」那一列是我们用来定位它的
最右一列「还差什么」——不是百分比，是具体缺的那件事。（窄屏上表格会堆叠，那一列会移到每条下面，标签不变。）
```

### 验证走了三次

1. `K263827` —— **两个词都不出现**。那台器械没有材料摘录，整块不渲染。
2. `K111958` —— 同样不出现（它的材料命中也空）。
3. 扫语料侧车找真有材料的一台：**扫了 654 个侧车，3 台有材料**，取 `K100037`（titanium / peek / tantalum / peek）——

```
「词」那一列是我们用来定位它的      ✓
「左边的词」                        （不出现）
```

**只验前两台会得出「改了没用」的结论**，而实际是那两台根本不走这条路。**条件渲染的区块，要先证明它在这个样本上会渲染，再证明改对了。**

### 条款那处没验到

「最右一列」在 `/`、`/ops`、`/project`、`/radar` 四个页面都没找到——`pages.py:5138` 的那个函数我还没找到它的路由。
**代码改了、测试过了，但没在线上看到它。** 记在这里，不当作已完成验证。


---

## 2026-12-10 · 那一处没验到，是因为我在四个页面里找它，而它在第五个

第 94 轮改了两处按位置指路的句子，只验到一处（材料表，`K100037`）。另一处「右边写着「还差什么」」在
`/`、`/ops`、`/project`、`/radar` 四个页面都没找到，记在案上。

这一轮顺着函数的定义找：

```
pages.py:5138  ← 所在函数
def _clause_progress(lane, bodyless)  (L5015)
调用点: pages.py:6330  ← 所在函数
def sources_page(...)  (L6129)
```

**是 `/sources`。** 第五个页面。

```
/sources → 这个项目承诺补齐三个短板。一行一条，最右一列「还差什么」——不是百分比，是具体缺的那件事。
            （窄屏上表格会堆叠，那一列会移到每条下面，标签不变。）
「右边写着」不出现
```

### 这一轮的形状

**「谁跑它、从哪儿跑」这个问题的标准答法不是猜 URL。** 上一轮我试了四个页面就停下来了；这一轮改从**函数名**倒推
——`def` 名 → grep 调用点 → 调用点所在的 `def` → 那个 `def` 对应的路由。**三步，比试四个 URL 少，而且不会漏。**

**而我上一轮停下来的理由是对的**：「代码改了、测试过了，但没在线上看到它，不当作已完成验证。」**如果当时写了
「已验证」，那会是一条假记录。**


---

## 2026-12-10 · 整页读一遍，三处要二次理解，其中一处是二十轮的过期句

第 96 轮不做改动，只把 `/device?query=K263827` 从头读到尾（8,304 字符可见文本，`<details>` 折叠处标记出来），
每遇到一处需要停下来想「这是什么意思」就记一行。

### 记下来的三处

**① §3 在研试验说「这张试验表没有适应症字段」。** —— **这是错的。**

那句话写于第 678 轮，当时是真的：`condition` 列还没加。第 679 轮加了列并回填（7,879 / 12,294 行），
**但没有人回来删这句话。** 而它说的不是「我们暂时没有」，是：

> 所以「谁在同一个适应症上做试验」这一栏**答不了**——不是没有这样的试验，是我们没有这个字段。

**这比缺一句话更糟：它主动关掉了一扇已经打开的门。** 一个照页面建议行动的读者不会去找 `?condition=` 那个筛选。

改成条件化：

```
这张试验表的适应症一列来自 ClinicalTrials.gov 的 condition：这 855 条里 500 条有值、355 条没有
（没填是试验自己的省略，不是我们丢的）。要问「谁在同一个适应症上做试验」，用 按适应症筛在研试验
——下面这张表只列这个申办方的试验，覆盖不到别家。
```

**② 首屏六个数字里，两个的口径标注不一致。**

```
1 批文 · 0 规格条目 · 0 失效记录 · 855 在研试验 · 公司级 9 专利 · 0 相关论文
```

`公司级 9 专利` 带前缀，`0 相关论文` 不带。而「0 相关论文」是**这台器械**没有，`公司级 9 专利` 是**整个受让人**有
——两者不同口径，只有一项标了。**读者会想「为什么专利要标公司级，论文不标」。**（未改，记下轮。）

**③ 同一件事在三处用三种说法。**

「规格 0」在首屏卡片叫 `0 规格条目`、在 17 问表叫 `我们没取到`、在空缺说明里叫 `规格 0：…没有抽出可量化的参数`。
**三处都对，但它们看起来像三个不同的状态。**（未改，记下轮。）

### 这一轮的形状

**「整页读一遍」和「逐节检查」是两种方法，而只有前者能发现①。** 逐节看时，§3 那段话自洽、措辞准确、边界清楚——
**它只是与其他几节和最近二十轮的事实不一致。** 一处只在「整页的时序」里暴露的矛盾，任何单节检查都看不见。

而它是由**我自己**在第二十轮前的正确判断变成的：**每一轮只加不改，过期的那一句就留在原地，而且看起来仍然专业。**


---

## 2026-12-10 · 「公司级 9 专利」是我读错了一个 `<div>` 的边界

第 96 轮的清单里有这一条：

> ② 首屏六个数字里，两个的口径标注不一致。
> `公司级 9 专利` 带前缀，`0 相关论文` 不带。

这一轮去改，先读实际的 `<div class="stat">`：

```
1 批文
0 规格条目
0 失效记录
855 在研试验 公司级      ← 「公司级」属于这一张卡片
9 专利
0 相关论文
```

**「公司级」是「855 在研试验」的备注，不是「9 专利」的前缀。** 我在第 96 轮用纯文本拼接读整页，两个相邻卡片
被连成了一句 `855 在研试验 · 公司级 9 专利`，于是我把一个**不存在的**不一致写进了清单。

**这是同一个错误的第六次**：`re.sub(r"<[^>]+>", " ", html)` 抹掉了卡片边界。前五次分别抹掉了 `<details>` 的折叠、
一份 `[kYG`、一块「背景」的 h2、以及两处条件渲染的区块。**用正则把 HTML 压成一行，得到的文本不属于任何一个 DOM 元素，
而每一次我都把它当成了页面。**

### 而清单里那一条改完变成了另一件真事

虽然「公司级 9 专利」不存在，**「9 专利」确实缺公司级限定**：§4 和 17 问表都说这是受让人级匹配，而卡片什么都没说。
`trial_note` 早就有这个限定（第 84 轮的注释就写着「一个没有来源标签的计数是对错的题目作出的断言」），
`patent_note` 只有来源标签（`欧洲公开` / `含其他写法`），没有**范围**标签。

改：

```python
_patent_scope = "公司级" if getattr(patents, "patents", 0) else ""
patent_note = " · ".join(x for x in (_patent_scope, "欧洲公开") if x)   # 或 含其他写法
```

部署后：

```
[K263827]  1 批文 · 0 规格条目 · 0 失效记录 · 855 在研试验 公司级 · 9 专利 公司级 · 0 相关论文
[K111958]  1 批文 · 2 规格条目 · 0 失效记录 · 0 在研试验 · 0 专利 · 1 相关论文
```

**零值仍不带标注**——`0 专利` 不加「公司级」是原来就有的设计（「0 失效记录 · 品牌族匹配」是噪音）。

### 一次替换失败、一次成功

我先写脚本改测试断言，脚本打印「测试断言已改」，**而文件没变**（`assert 'patent_note = "含其他写法"' in lines[i]`
通过了、写回了，但下一轮读到的仍是原文）。原因未查清，改用 `edit` 工具一次成功。**记在这里：批处理脚本报成功
不等于文件变了，改完必须回读。**

### 第 96 轮清单的剩余一项

③「规格 0」有三种说法：卡片 `0 规格条目`、17 问表 `我们没取到`、空缺说明 `规格 0：…没有抽出可量化的参数`。
**这一轮没做。** 记在案上。


---

## 2026-12-10 · `tools/read_page.py`：按块读页，因为压平的文本不属于任何元素

六次测量错误，同一个成因：

```python
text = " ".join(re.sub(r"<[^>]+>", " ", html).split())
```

| 被正则吃掉的东西 | 我由此相信的结论 |
| --- | --- |
| `<details>…</details>` | 四段折叠说明占据首屏 |
| 含 `[kYG` 的 `<a>` | 页面上有不明字符串泄漏 |
| 一个 `<h2>` 边界 | 一节的说明在预告下一节 |
| 两个 `<div class="stat">` 边界 | 「公司级 9 专利」（实际「公司级」属于试验卡片） |
| 一个条件渲染的区块 | 修复「没生效」，其实那个样本根本没渲染它 |

**压平后的文本不属于任何元素。** 六张卡片不是一句话里的六个数字；折叠块不是可见内容；表格单元格不等于它的列头。

### 本轮造的工具

`tools/read_page.py`（约 300 行，标准库 `html.parser`，维护真实的元素栈——**那正是正则做不到的事**）：

```
python tools/read_page.py --url URL --stats     # 六张卡片：(value, label, qualifier)
python tools/read_page.py --url URL --heads     # 章节骨架 + 每节字数
python tools/read_page.py --url URL --tables    # 每张表的表头与单元格
python tools/read_page.py --url URL --blocks    # 顶层结构块
python tools/read_page.py --url URL --folded    # <details> 数量
python tools/read_page.py --url URL             # 可见文本（折叠内容不计）
```

第一次用它对生产页跑 `--stats`：

```
       1  批文
       0  规格条目
       0  失效记录
     855  在研试验   [公司级]
       9  专利   [公司级]
       0  相关论文
```

**「公司级」正确地属于试验卡片和专利卡片各自。** 第 96 轮我读成「公司级 9 专利」，就是因为它压平了。

### 顺手验了清单剩下的第三项，而它不成立

第 96 轮清单里写着「『规格 0』有三种说法：卡片 `0 规格条目`、17 问表 `我们没取到`、空缺说明 `规格 0：…`」——
用新工具查，三个字符串**都在页面上**，但它们是**三层**，不是三种说法：

| 层 | 文本 | 它是什么 |
| --- | --- | --- |
| 计数 | `0 规格条目` | 数出来是 0 |
| 状态 | `我们没取到` | 17 问表里的四态之一 |
| 原因码 | `规格 0：…没有抽出可量化的参数` | 为什么是 0 |

**一个读者从卡片看到 0、从 17 问表看到「我们没取到」、从空缺说明看到原因——那是三段递进，不是三个矛盾。**
第 96 轮的清单把它列为问题，是错的。

### 这一轮的用户价值

**没有直接的用户可见改善。** 这一轮造的是一个工具，它不改变任何页面。

它的价值在第 99 轮之后：**前面六次测量错误各自浪费了一轮**，而每一次都是「读错了页面 → 基于错误结论改动 → 部署后才发现」。
这个工具让「读页面」这件事第一次有了正确的实现。


---

## 2026-12-10 · 两个 h3 没有父 h2，而它们承载的是创始人要的「证据分级」

用第 98 轮造的 `tools/read_page.py --blocks` 重读 `/device?query=K263827`，第一次看见真实大纲：

```
<h1>  FARA DRIVE+ Steerable Sheath
<h2>  ?
      这些问题，这一页答了哪几条
<h3>  官方文件段落（Level A）        ← 出现在第一个 h2 之前
<h3>  标题级直接研究（Level B）      ← 同上
<h2>  1 · 批文与规格                 ← 页面的第一个 h2
<h2>  2 · 现场失效
```

**两个 h3 在第一个 h2 之前。** 它们由 `device_evidence_html.py` 的两个函数各自返回（`render_official_sections` /
`render_direct_papers`），而那个拼接函数只是 `"\n".join(blocks)` —— **没有人给它们一个父标题**。

### 为什么这不只是「层级不齐」

**A/B 级证据分级是创始人指令里明确要求「在前端明显区分」的东西。** 而它现在读起来像 17 问表卡片下面的一个
散落子列表：一个扫大纲的读者看到两个三级标题，会以为它们属于上面那张表。

「这两块是 A 级与 B 级」这件事，**没有任何一处文字说出来** —— 只有两个括号里的 `（Level A）` / `（Level B）`。

### 改

拼接处加一个 h2，两块保留 h3：

```
官方证据：文件原文与直接研究
  这一节把 A 级（FDA 文件里的原句）与 B 级（论文标题里出现这台器械）分开列。
  两块都不是「这台器械的完整技术资料」——A 级只到文件段落，B 级只到标题。

  官方文件段落（Level A）      7,272 chars
  标题级直接研究（Level B）        22 chars
```

部署后的大纲（`read_page.py --heads`）：

```
FARA DRIVE+ Steerable Sheath           (h1)
    这些问题，这一页答了哪几条          (h2)
  官方证据：文件原文与直接研究           (h2)   ← 新增
    官方文件段落（Level A）             (h3)
    标题级直接研究（Level B）           (h3)
  1 · 批文与规格                       (h2)
```

### 这一轮的形状

**这个缺陷在第 64 到第 98 轮之间读过十几次都没看见**——因为纯文本提取抹掉了标题层级，而 h3 与 h2 压平后
是同一个字符串。**第 98 轮造的工具，第一次使用就找到了一处存在很久的结构缺陷。**

**工具的价值不在「更快地读」，在「读到以前读不到的那个维度」。**


---

## 2026-12-10 · 第 100 轮：三个标题各出现两次，而中间只有一行「法人（按器械数）」

用 `read_page.py --heads` 读 `/company?q=Medtronic` 的大纲：

```
h1  美敦力
h2  近几年起始的试验
h2  专利
h2  批文与失效
h2  法人（按器械数）        ← 唯一的分界
h2  批文与失效
h2  专利
h2  试验（按查询名）
h2  近几年起始的试验
```

**九个 h2 里，三个名字各出现两次。** 一个滚到第二遍的读者，第一反应是「页面把这一节渲染了两次」，第二反应是
「有一份是旧的」。

而实际变化的是**单位**：上半按**整个名称族**合计一次，下半按**单个法人**分别给数。**这个变化没有任何一处文字说出来。**

### 为什么选择「说清分界」而不是「改六个标题」

改标题要给六个加前缀（「集团级 · 专利」「MEDTRONIC, INC. · 专利」），**而标题一旦带上前缀，长的那个会挤掉
breadcrumb 的空间**；而真正的信息只有一句：**从这里往下，单位变了。**

所以只改一处——在变化的那个点上说一次：

```
这一节是两组内容的分界。上面三节（近几年起始的试验、专利、批文与失效）按整个名称族合计一次；
从这一节往下，同样的三个名字按单个法人分别给数——标题相同、口径不同，
所以它们不是重复的两段，是同一件事在两种单位下的数。
```

**「标题相同、口径不同」这七个字是这一轮的全部内容。** 它把读者的两个错误反应（重复渲染 / 一份是旧的）都在
读到第二次之前消掉。

### `/code` 与 `/trials` 没有同类问题

```
/code?code=DRA:  产品码 DRA → 这个码下注册最多的公司 → 这个码下注册最多的品牌   （3 个，无重复）
/trials:         谁此刻在做什么 → 活跃试验最多的申办方 → 按技术方向 → 按开始年份 → 最近开招   （5 个，无重复）
```

**只有 `/company` 有这个问题，因为它唯一地有两层单位（集团 / 法人）。**

### 第 100 轮的位置

这一轮是第 100 轮。回看这十几轮：`/device` 从 11 个 h2 收到 7 个、17 问表上线、30 % 的空值归因、过期二十轮的
一句话、两个悬空 h3、一个每次能省一屏的时间轴标题。**没有一条是新数据——全是「已经有的东西说得不清楚」。**

**而其中一半是靠第 98 轮那个工具才看见的。** 在那之前，我读了同一页十几次，读的是压平的字符串。


---

## 2026-12-10 · 53 条 · 8 条重要 · 46 条往期，而 8 + 46 = 54

`/daily` 顶部那一行：

```
53 条 · 8 条重要 · 46 条往期 · 9 路来源
```

`·` 分隔的三个数字，读者会加。**加出来是 54，而总数是 53。**

这三个数没有错：

* `53 条` = 这一天这一页的项目数
* `8 条重要` = 评分 ≥ 4 的行
* `46 条往期` = `repeat_of` 非空的行（往期简报里报过）

**一行可以同时是「重要」和「往期」**——那天 8 条重要的**全部**是往期。所以 8 + 46 应当大于 53 的一部分，而
「53 条」是全集。

**数字对，但不加法。** 一个读者加完发现少了一条，会以为页面丢了一行。

### 改

在重叠存在时才说一句：

```
53 条 · 8 条重要 · 46 条往期 · 9 路来源（重要与往期有 8 条重叠——既在今天这一页，
也在往期报过；两个数不能相加）
```

`_both_n = 0` 时不印这一句——没有往期的那天，这句话是噪音。

### 这一轮的形状

**一行里三个用 `·` 分隔的数字，读者一定会加。** 而它们来自三个不同口径（全集 / 评分阈值 / 是否往期），
**只有「不能相加」这件事没有任何地方说过。**

这和第三轮 `/company` 的「两个数不能相加」是同一类：**一个页面上并排放着的数字，读者默认它们同源。**


---

## 2026-12-10 · 首页六个数字并排，来自六张表，而没有任何一处说这件事

`/` 的数字块（`--stats` 读出来的，按块）：

```
5,258,159  设备注册
  40,731  批文语料
 348,742  失效记录
  10,258  在研试验
     991  专利
   5,862  论文索引
```

它们来自**六张互不包含的表**：UDI 注册表、510(k) 侧车、MAUDE 索引、ClinicalTrials 导入、`bulk_patent`、
`papers_index`。而六张卡片之后，页面直接是 `<h2>前十大美国美械</h2>`——**没有任何一句说它们不同源。**

### 为什么这比 `/daily` 那处更严重

`/daily` 的 `8 + 46 = 54` 是**加**错。这里是**除**错，而除法更像一个真结论：

> 5,258,159 台设备，只有 40,731 条批文——**0.8% 有批文？**

**这个除法会得出一个正确的数字和一个错误的含义。** 真实情况是：只有 **0.33%** 的注册设备能挂到批文关联上，而
「批文语料」数的是**已归档的摘要正文**，不是批文条数。两者之比既不是覆盖率，也不是任何东西的覆盖率——**它是两个
不同表的行数比。**

### 改

在数字块正下方加一句：

```
这六个数字来自六张不同的表（注册表、510(k) 语料、MAUDE、ClinicalTrials、专利库、论文索引），
互不包含、不能相除。尤其是「设备注册」与「批文语料」：只有 0.33% 的注册设备带得到批文关联，
所以两者之比不是覆盖率，是注册表本身的性质。
```

**最后半句是这一轮的重点**：它不只是说「不能相除」，而是**说出读者会得出的那个错误结论，然后纠正它**。

### 两处失败

1. 第一次把 `_scope_note` 接到 `<div class="grid">{stats}</div>` —— **那是 `/map` 页的锚点（L8090），不是首页的
   （L1082 的 `{cards}`）**。`anchor_check` 会告诉我两个匹配，但我没有跑它。
2. 修好之后测试全绿，**而页面上没有那句话**——因为 `_scope_note` 变量定义了、`{counts_note}` 接上了、`{_scope_note}`
   没接。部署后「没找到」才发现。

**「测试通过」和「页面上有」是两件事**，而这一轮又一次先相信了前者。

### 这一轮的位置

第 101 轮修了 `/daily` 的加法，这一轮修首页的除法。**同一个根因：并排放着的数字被读者默认同源。**
而 `/code` 那行 `187 台 · 13 家公司 · 428 失效记录` **已经说清了**（`verdict` 里写了「产品码级匹配，最弱的一档」），
所以那一页不用改。


---

## 2026-12-10 · `/ops` 上有两个 `<h2>公网入口`，而我把第三个当成了第一个

大纲（`read_page.py --heads`，生产）：

```
h2 公网入口      ← 免费档隧道，地址每 20 分钟换一次
h2 公网入口      ← 不换的域名 medradar.icu
```

两个同名 h2 相邻，**而先出现的那个是备用入口**——它的正文写着「所以这个地址不能当成『发给别人的链接』」，
标题却和真正入口一模一样。

### 第一次改错了地方

第 706 轮我把 `tunnel_block`（`elif tunnel:` 分支）从 `<h2>` 降成 `<h3>隧道入口（备用）</h3>`。部署后：

```
h2 公网入口
h2 公网入口        ← 还是两个
h3 隧道入口 出现 0 次
```

**改的那个分支在页面上根本没渲染。** `/ops` 上第一个 h2 来自 `_public_url_block()`（L2196），是一个**第三个**同名
标题——当域名未就绪时才由 `tunnel_block` 顶上。

### 第二次才对

L2196 改成：

```
h3 隧道入口（免费档，地址会轮换）
```

部署后：

```
h1 运维状态
h3 每一步产出了什么
h3 隧道入口（免费档，地址会轮换）
h2 公网入口                    ← 只剩这一个
h3 稳定地址：medradar.icu
「公网入口」h2 数量: 1
```

### 三次「改了但没生效」

这一轮是第三次，前两次是：

1. 第 97 轮：脚本打印「测试断言已改」，文件没变。
2. 第 102 轮：`_scope_note` 定义了、`{counts_note}` 接上了、`{_scope_note}` 没接。
3. 这一轮：改的分支在页面上不渲染。

**三次都不是「改错」，是「改的那一处不是读者看到的那一处」。** 而三次我都先信了「测试通过 / 脚本报成功 / 代码已改」，
而不是**部署后回读页面**。

**唯一的对策是同一件事：改完跑一遍 `read_page.py`，看目标字符串在不在。** 这一轮第一次改完我没跑——因为测试 31 个全绿。


---

## 2026-12-10 · `/ops` 的第一个标题不是它的标题

`/ops` 的大纲（`read_page.py --heads`，生产）：

```
  h2  计数口径：行数 ≠ 记录数       1443 chars
h1  运维状态                     729 chars
```

**一节标题出现在它所属的页面标题之前。** 浏览器大纲、屏幕阅读器的标题列表，以及这个工具，读到的第一个东西
是「计数口径」——一个关于表格的说明，而不是「运维状态」。

### 为什么代码那样写

第 198 轮的注释还在：

> rows-vs-records sits above the tables it describes, not in a footnote.

**那个意图是对的**：行数与记录数的口径必须出现在它描述的表格之前，而不是塞进脚注。实现是：

```python
body = count_units + body
```

**而 `body` 的第一行是 `<h1>运维状态</h1>`。** 于是口径块被放在标题**上面**——「在表格之上」这个要求其实只需要
「在标题之后、第一个表格之前」。

### 改

```python
_h1_end = body.find("</h1>")
body = (body[:_h1_end + 5] + count_units + body[_h1_end + 5:]
        if _h1_end >= 0 else count_units + body)
```

部署后：

```
h1 运维状态
h2 计数口径：行数 ≠ 记录数
h3 每一步产出了什么
h3 隧道入口（免费档，地址会轮换）
h2 公网入口
h3 稳定地址：medradar.icu
```

**标题、口径、表格——三者顺序都对，而第 198 轮的原意一字未改。**

### 这一轮的形状

**这不是「有人写错了」，是「一句话的两个要求被一条最简单的实现同时满足了一个」。** `count_units + body` 确实让
口径块在表格之上了——**它也在标题之上，而没有人要求那一点。**

**第 100 轮的 `/company` 是同类**：三个同名标题重复出现，而「分界」这件事只有一行 `法人（按器械数）` 顶着。
两次都是**结构上的一件事被一个局部实现做了一半**。


## 2026-12-10 · `/ops` 十七节平铺，按「多久变一次」分三组

`/ops` 用 `read_page.py --heads` 读出来是十七个 `h2` 并列，从「计数口径」到「自检怎么跑」。最长的一节
「每项检查守护的是哪句话」有 **15,154 字符**，而真正回答「有没有坏」的两节（`最近一次夜间任务` 4,672、
`数据库存` 1,964）排在后面。

**页面自己的长度在劝读者按错顺序读。**

### 加了一个索引，不改任何一节

```
这一页怎么读
二十节全部平铺在这一页上，按多久会变一次分三组。先看「今晚」那四节——它们每天都会变；
其余是说明，读到需要时再看。

今晚        最近一次夜间任务 · 最近几晚（运维快照） · 部署版本 · 数据库存
这一周       专利抓取：按晚 · 专利抓取：近几天 · 按周看 · 窗口探测 · 预计算表的新旧
一次性的说明  计数口径 · 每项检查守护的是哪句话 · 七个结论 · 我写下来的话 · 公网入口 · 自检怎么跑
```

**分组依据是「多久变一次」**，不是「重要性」——一个运维者每天来的目的就是看变化的那些，而说明类的东西
改一次能用一个月。

### 部署后核对了「没改坏」

`--heads` 前后对比：十七个 h2、三处 h3（`每一步产出了什么`、`稳定地址`、`集团归属`、`公开导出有多大`）**全部还在**，
新增的一节插在 `计数口径` 之后。**h2 数量没变，位置对。**

### 这一轮的形状

**十七节并列不一定是缺陷**——一页运维台账本来就长。缺陷是**没有任何东西告诉读者先读哪几节**，
而页面的字符数分布（15,154 vs 4,672）恰好把最不常看的那节放在最容易滚到的位置。

**索引是这一轮唯一诚实的选择**：它不删节、不改节、不假装内容更少，只加一次点击的导航。


## 2026-12-10 · 十四个索引链接，十一个指向不存在的 id

第 105 轮给 `/ops` 加了导航索引，用了 `#night`、`#deploy`、`#store`、`#window` 这些锚点。这一轮去数：
**页面上真实存在的 id 只有十个**：

```
content · count-units · domain · export-sizes · health · index · patent-groups ·
patent-nights · patent-weeks · patent-window
```

而索引里写了十四个。

| 索引写的 | 页面上有吗 |
| --- | --- |
| `#night` `#nights` `#deploy` `#store` | ✗ |
| `#precomputed` `#selfcheck-map` `#claims` `#entry` | ✗ |
| `#patent-days` | ✗ |
| `#patent-week` `#window` | ✗（真实是 `patent-weeks` / `patent-window`） |
| `#count-units` `#health` | ✓ |

**十四个里三个能跳**，而浏览器对不存在的 fragment **不做任何事**——点了没反应，读者会以为链接坏了或页卡了。
**那比没有索引更糟**：一个点了没反应的链接教人不再点链接。

### 改

两件事：

1. **补 id**：给 `最近一次夜间任务`、`最近几晚（运维快照）`、`部署版本`、`数据库存`、`预计算表的新旧`、
   `每项检查守护的是哪句话`、`我写下来的话，谁在盯着`、`专利抓取：近几天` 各加一个 id。
   `专利抓取：按晚` 和 `按周看` **本来就有 id**（`patent-nights` / `patent-weeks`），所以那两个替换按 `count==0`
   正确跳过——**跳过的原因不是失败，是已经做过了。**

2. **对齐三个名字**：`#patent-week` → `#patent-weeks`、`#window` → `#patent-window`、`#entry` → `#domain`。

部署后实测：

```
索引链接 14 个 · 能跳到位 14 · 跳空 0
```

### 这一轮的形状

**我上一轮写的导航，十四个链接里十一个从来没工作过，而我不知道。** 因为我把「加索引」当成了一件已完成的
事——它看起来完整，用的是页面上其他锚点的命名风格（`#night`、`#deploy`），**而那几个风格恰好都是错的。**

**这是这一批改动里最典型的一次：一个功能上线了，它的每一个交互都是死的，而页面看起来更好。**


## 2026-12-10 · 十六行说「答案在哪一节」，没有一行能带你去

17 问表的第三列，`K263827` 的实际输出：

```
产品是什么、解决什么临床问题      §1 批文与规格          有
公开技术参数                §1 规格               我们没取到
哪些专利可能相关              §4 专利               部分
临床前实验、性能测试与临床试验       §3 在研试验             部分
```

而这一页约五百行。**一个读到「公开技术参数 → 我们没取到」的工程师，想去核实那一条，只能自己滚。**

### 改两处

1. 五个 `<h2>` 加 id：`s1`–`s5`。
2. `questions.where_html()`：把开头的 `§N` 变成 `<a href="#sN">`，**其余文字原样保留**——
   `（摘要正文）`、`（材料与工艺原文摘录）` 这些词告诉读者到了那一节该看什么，不能丢。

**没有 § 前缀的 `where` 返回纯文本**：这一轮不能重犯第 106 轮那个错（十一个链接指向不存在的 id）。

### 部署后

```
页面上的节 id: ['s1', 's2', 's3', 's4', 's5']
表里的 § 链接: ['s1', 's2', 's3', 's4', 's5']（共 13 个）
跳空的: 无
```

**十三个链接，全部有目标。**

### 两处测试跟着改

两个测试断言 `source.index("<h2>1 · 批文与规格</h2>")`——它们测的是**顺序**（数字卡片在五节之前），
而标签拼写变了。改成匹配 `"1 · 批文与规格</h2>"`，**保留原本要守的那件事，去掉对标签写法的依赖**。

**这是本会话里第三次遇到同一类：测试钉住了实现的字面（第 97 轮缓存键、第 99 轮调用签名、这一轮 h2 标签）。
每一次我都选择改断言而不是改实现——因为断言要守的是行为，而字面只是它当时的样子。**


## 2026-12-10 · 第一版给了三个链接，其中两个没有目标 —— 部署后查出来了

`/company` 分界说明写「上面三节（近几年起始的试验、专利、批文与失效）」。这一轮先把三个 `<h2>` 加上 id，
再把那三个名字变成链接。

**部署后实测：**

```
页面 id: ['g-trials']
锚点: ['g-clearances', 'g-patents', 'g-trials']
跳空: ['g-clearances', 'g-patents']
```

**只有 `g-trials` 真的在页面上。** 另两节走的是别的分支——我给「第一个 `return`」加了 id，而那两个函数在
这个场景下从另一条路径返回。

### 处理：三个一起退回纯文本

```
页面 id: ['g-trials'] · 锚点: [] · 跳空: 无
```

保留 `g-trials` 的 id（它无害），但**分界说明里三个名字全部回到纯文本**——**一处混着「一个能点、两个不能点」
比三个都不能点更糟**：读者会以为那两个是坏的。

### 这一轮和第 106 轮是同一件事，而结果不同

第 106 轮：十四个链接里十一个跳空，**部署后没查**，下一轮才发现。
这一轮：三个链接里两个跳空，**部署后立刻查**，同一轮改掉。

**差别只有一条：部署后跑一段代码，把锚点和 id 对一遍。**

那条检查这一轮写在了命令里，下一次应该写进测试——**因为它这次抓到了一个我正在犯的错。**


## 2026-12-10 · 把「锚点必须有目标」变成一条测试

三轮里三次遇到同一件事：

| 轮 | 页面 | 结果 |
| --- | --- | --- |
| 106 | `/ops` 索引 | **14 个锚点，11 个没有目标** |
| 107 | `/device` 问答表 | 13 个，13 个有目标（手工查出来的） |
| 108 | `/company` 分界说明 | **3 个锚点，2 个没有目标** |

失败形态在两个方向上都是隐形的：**链接渲染成正常的蓝色链接，点了不报错，页面只是不动。** 读者会认为链接坏了或
页面卡了，然后不再信任其余部分。**一个点了不动的链接比没有链接更糟。**

### 两条检查

`tests/test_page_anchors_resolve.py`：

**1. 静态** —— `medradar/radar/*.py` 里每个 `href="#name"` 必须在同一个包里找到 `id="name"`。
便宜、到处能跑，抓的是第 106 轮那种形状（**名字在调用点随手编的**）。

**2. 渲染后** —— 对不依赖数据库就能渲染的页面（`_ops_index()`），把 HTML 解析出来，**拿这一页自己的锚点对它自己的 id**。
抓的是第 108 轮那种形状：**同一段文字由两条代码路径产生，只有一条带 id。**

### 证明它会红

不验证「测试能失败」的测试等于没有测试（第 80 轮的教训）。把 `"#patent-window"` 改成 `"#no-such-target"`：

```
锚点出现 1 次
-> RED (good)  FAILED tests/test_page_anchors_resolve.py::test_the_ops_index_links_only_to_sections_it_renders
已还原
还原后: 2 passed in 1.33s
```

### 一处预期落空

想在**生产**上跑一遍这条测试，发现生产 venv 里没有 pytest：

```
/srv/medradar/radar-venv/bin/python: No module named pytest
```

**那是设计**——生产只跑服务。测试在本机跑，`check_licence` 与 CI 也在这里。**「部署后跑测试」这个念头本身是错的**；
部署后该跑的是 `read_page.py` 那类**读页面**的检查。


## 2026-12-10 · 七行指向 11,818 字符的一节；三行现在指向具体那一块

17 问表里 §1 被 **7 行**指向，而它们指的不是同一个地方：

```
产品是什么、解决什么临床问题    §1 批文与规格
核心工作原理             §1 批文与规格（摘要正文）    ← 摘要正文
由哪些功能模块和关键部件组成     §1（材料与工艺原文摘录）    ← 材料摘录
公开技术参数             §1 规格                ← 规格表
与上一代相比的技术变化        §1 血缘
新材料 / 新结构 / 新算法 / 新工艺 §1（材料与工艺原文摘录）    ← 材料摘录
FDA 依据什么证据批准        §1 批文与规格（摘要正文）    ← 摘要正文
```

**`§1` 有 11,818 字符、四屏。** 括号里本来就写着「哪一块」——只是链接不认它。

### 加三个 id，让 where 认括号

```
s1-specs      ← <h3>厂家自己写的规格</h3>
s1-materials  ← 材料与工艺（原文摘录）
s1-text       ← <h3>原文</h3>
```

### 两次跳空，两次修对

**第一次**：`where` 盲目标了 `s1-specs`，而那块的渲染条件是 `specs["by_quantity"]` 非空——
`K263827` 与 `K100037` 都没有，于是：

```
[K263827] id: ['s1','s1-text'] · 链接: 含 s1-materials, s1-specs · 跳空 2 个
```

**修**：`where` 按「那块是否存在」条件化（`spec_count` / `material_count` / `has_text` 都在 `question_rows` 里）。

**第二次**：仍然跳空一个。因为 `§1 批文与规格` 这个节名**自己也含「规格」两个字**，子串匹配把它当成规格表。

```
空台账的 §1 链接: ['s1', 's1-specs']   ← 应为 s1
```

**修**：精确匹配（`"§1 规格"`、`"（摘要正文）"`、`"材料与工艺原文摘录"`），不用子串。

### 部署后

```
[K263827] id: ['s1','s1-text'] · 链接: ['s1','s1-text'] · 跳空: 无
[K100037] id: ['s1','s1-materials','s1-text'] · 链接: ['s1','s1-materials'] · 跳空: 无
```

**两台器械，各自的链接只指向自己真有的块。**

### 这一轮的形状

**这一轮里我自己造了两次跳空，两次都是部署/验证后立刻看见的。** 而第 106 轮那次是隔了一轮才发现——
差别只有一个：**这一轮每次改完都跑一遍「锚点 vs id」。**

**那条检查在第 109 轮已经写进测试了，但它只扫源码里的字面。** 这一轮的两次都是**运行时决定**的（`spec_count` 为 0、
节名含子串），静态扫描看不见。**所以「部署后回读页面」仍然是最后一道，不能被测试替代。**


---

## 2026-12-10 · PR #405 修的是数据，修的不是会重新长出那堆数据的代码

创始人问的是：「最新 main 的 engine.py 中仍未找到模型可用性守卫，合并提交只包含队列清理脚本。
必须核查生产与主分支代码是否一致，并验证再次部署后不会重新产生无效积压。」

**三件事，逐条核过。**

### 一、生产与主分支

```
生产 DEPLOYED_SHA = d59bf809（本次部署前为 293eeeda）
```

部署前生产落后 main 两个提交（`293eeeda` vs `593cd7d6`），差别只是文档。**代码一致。**

### 二、engine.py 里为什么没有守卫——它是被**主动**撤掉的

`git show 6af2c45f` 的提交信息里，PR #405 自己写了四行：

```
* fix(pipeline): do not queue enrichment when no local model exists - restored 81,991 observations
* fix(scheduler): with no local model report deferred, not idle
* revert(engine): keep enqueueing by design; the fix is telling the truth in ai_state, not skipping the queue
* revert: keep the scheduler's own semantics; this PR ships only the data repair that was actually run
```

**守卫写过，又被撤了，理由写得很明确**：让 `ai_state` 说实话，而不是跳过队列。

而那句理由在生产上确实成立——`runtime_state.ai_state` 写着：

```json
{"state":"unavailable",
 "reason":"no local model directory was found. Set MEDRADAR_AI_MODEL ...",
 "queue":{"backlog":74144,"by_state":{"DEFERRED":10,"PENDING":74134,"SKIPPED":8227}}}
```

**worker 一直都知道没有模型。** 它的守卫在 `ai/worker.py:181`，claim 之后发现没模型就 defer。所以「没有守卫」
这个观察是准的，但**守卫不在工人那一端是缺的，而是在入队那一端是缺的**。

### 三、所以再次部署会重新产生积压——会

两条路径，都是实测出来的：

**入队端**（`engine.py:276`）：

```python
if enqueue_ai:
    for row in ledger.raw("SELECT ... WHERE processing_state='PUBLISHED' AND observation_status='ACTIVE' LIMIT ?"):
        ledger.enqueue_task(...); ledger.set_processing_state(row["observation_id"], PROC_AI_PENDING)
```

**每次 `advance()` 都把最多 `limit` 条 PUBLISHED 记录重新入队并改成 AI_PENDING。** #405 那次数据修复把队列全标成
SKIPPED、把 81,991 条观测还原成 PUBLISHED——**而那段代码第二天就会把它们重新推回 PENDING。**
「再次部署会不会重新产生」的答案是：**会，而且不用部署，下一个周期就会。**

**度量端**（`pipeline_backlog`）：

```python
ai_queue = COUNT(*) FROM observation WHERE processing_state='PUBLISHED' AND observation_status='ACTIVE'
```

**它数的是「发布过的全部记录」（81,991），不是队列（10）。** 所以即使队列被清空，这个数仍然报 81,991，
而 `converged = ... and backlog["total"] == 0` 在 `enqueue_ai=True` 下**永远不可能成立**。

### 改了什么

* `engine.ai_model_path()`：问 `default_model_path()` 本机有没有可加载的模型目录（只找 `config.json`，不下载）。
* `engine.advance()`：每次调用决定一次 `ai_ready`；为 False 时**跳过入队循环**，并在返回值里给出
  `ai_ready` / `ai_refused`（沿用 worker 已经写下的那句理由）。
* `engine.pipeline_backlog()`：`ai_queue` 改读 `ledger.queue_summary()`（真实队列），
  且排不掉的队列**不计入 `total`**——发现这一步可以如实报告「已经做完」。

### 生产实测（部署 d59bf809 之后，真跑一次 advance）

```
队列 before: {"by_state":{"DEFERRED":10,"SKIPPED":82361},"backlog":10,"running":0,"total":82371}

  ai_queued    = 0
  ai_ready     = False
  ai_refused   = 'no local model directory was found. Set MEDRADAR_AI_MODEL ...'
  reclassified = 5        ← 发现与分类照常进行，没有被 AI 挡住
  published    = 0

队列 after : {"by_state":{"DEFERRED":10,"SKIPPED":82361},"backlog":10,"running":0,"total":82371}

PENDING 增量: 0   （必须是 0）
队列 backlog 增量: 0   （必须是 0）
```

**`backlog.ai_queue` 从 81,991 变成 10，`total` 从 83,346 变成 1,355（只剩真实的 mapping 工作），
而队列一条都没有多出来。**

### 测试

`tests/test_ai_enqueue_gate.py` 四条：无模型不入队、有模型会入队（否则第一条可能因为「从来不入队」而假绿）、
backlog 数队列不数语料、有队列时数字对得上。

两个调度器测试原本借用 `advance()` 的入队副作用来建队列，现在改为显式声明一个模型——**它们测的是内存守卫和
worker 起不来，不是入队闸门**。

另有两个更早的断言因为**自己描述的标记变了**而失败（`/company` 的分界说明现在会用散文提到「近几年起始的试验」；
在研试验的 h2 现在带 `id="s3"`）。两处都改成匹配标记、保留原本要守的那件事。

### 这一轮的定性

**#405 是一次正确但只做了一半的修复。** 它修了数据，提交信息也把剩下的那一半写清楚了——
「keep enqueueing by design」是个决定，而那个决定的代价是**第二天早上队列会回到 74,134**。

**「再次部署会不会重新产生」这个问题，只有把入队端和度量端都看一遍才能回答；只读 `engine.py` 会得出「没有守卫」，
只读 `ai_state` 会得出「已经如实报告了」。两者都对，而积压还在长。**


---

## 2026-12-10 · R1：每句引文都能点开原件，而 URL 规则对 2010 年前的批文一直是错的

### 起点：链接一直没有出现

`documents.derive_510k_pdf_url()` 早就存在，规则写在模块注释里
（`K<nnnnnn> -> cdrh_docs/pdf<nn>/K<nnnnnn>.pdf`），并被 `tools/ocr_scan.py` 用了很久。
**而没有任何页面渲染它。**

`/device?query=K263827` 当时的状态：16,974 字符 FDA 正文、一张「章节构成」表、八个 `<details>` 原文块——
**零个指向原件的链接。** 页面要求读者相信一段引文，却不给核对的办法。

### 第二个问题：那条规则本身是错的

先按原规则渲染，然后**去实测**（我对「推导出来的 URL」没有信任，第 106–108 轮的经验）：

```
K062297   200 → 404      （pdf06 不存在）
K100037   200
K263827   200
```

再抽 24 个 `udi_premarket` 的 K 号：**命中率 52 %**，失败的**全部**是 `K9xxxxx` / `K0xxxxx`。

逐条对两种写法：

```
K062297  pdf06=404  pdf6=200      K040419  pdf04=404  pdf4=200
K061783  pdf06=404  pdf6=200      K070167  pdf07=404  pdf7=200
K031280  pdf03=404  pdf3=200      K093738  pdf09=404  pdf9=200
K020001  pdf02=404  pdf2=200      K263827  pdf26=200  K100037  pdf10=200
```

**目录前缀不补零。** 旧规则把 `06` 当字符串前缀，而 FDA 的目录是 `pdf6`。

**改一行 `str(int(prefix))`，同一批 24 个抽样：52 % → 91 %。** 剩两个是 1996 与 2004 年 FDA 从未上网的件。

### 第三个问题：最常走的那个分支没有链接

第一次部署后 `K263827` 有了链接，而 `K062297` 只有它 19 个**前代**的链接、**没有它自己的**。
原因：`_clearance_block` 在 `summary.gap` 时**提前返回**，而那段代码上方的注释自己写着
「the gap branch is the branch most readers hit」。我改的是后面那个完整分支。

补上之后：

```
[K263827] 自己的原件: .../pdf26/K263827.pdf · 全页 FDA 链接 1 个
[K062297] 自己的原件: .../pdf6/K062297.pdf  · 全页 FDA 链接 20 个（含 19 个前代）
[K100037] 自己的原件: .../pdf10/K100037.pdf · 全页 FDA 链接 1 个
```

### 一条测试是从推断来的，没有文件在背后

`test_510k_url_derivation_matches_the_observed_rule` 里有一条 `K013456 -> pdf01`。实测：

```
K013456  pdf01=404  pdf1=404
```

**那个 K 号在两种写法下都不存在。** 这条断言把一个「两位数字」的推断写成了观察。改成实测过的
`K062297 -> pdf6`、`K020001 -> pdf2`、`K263827 -> pdf26`。

### 页面自己说出命中率

```
链接按 K 号推导（cdrh_docs/pdf<两位年>/K<编号>.pdf，年前缀不补零）。
实测 24 个 K 号里 22 个能打开（91%）——打不开的那几个是 FDA 从未上网的旧件
（实测 1996 与 2004 年各一例），不是链接规则错了。
摘要正文按字符区间标注，我们不存页码，所以不写页码。
```

**「我们不存页码，所以不写页码」**：`fda_document_section` 只有 `char_start`/`char_end`，
给一个页码会是把「大概在哪」说成「就在那一页」。

### 这一轮让什么变可能了

一个研发工程师读到 `[A] device_description K263827 · 1,400-2,300`，现在可以**点开那份 PDF，把那 900 个字符
找出来对一遍**。在此之前，这一页的每一个字都是「我们说的」。

**这是 R1，五项能力里唯一一项不需要新数据就能交付的。**


---

## 2026-12-10 · R2：链接先问过 FDA 再给你，而我的抽样三次都只抽到一个年代

R1 上线后，页面给每个 K 号一个原件链接。**当时就知道 24 个抽样里只有 22 个能打开**——也就是说十一个链接里
有一个是死的，而读者是点下去才知道。创始人规则「查不到就说查不到并说清卡在哪」在这个场景下的意思是：
**我们先去问，问过再把答案写在链接上。**

### 做了什么

* `fda_documents.SCHEMA` 加一张 `pdf_link_check(k_number, url, http_status, content_bytes, content_type,
  checked_at, note)`；`record_link_check()` 写、`link_index()` 全量读。
* `tools/verify_pdf_urls.py`：批量核验，可断点续跑，**`http_status = 0` 专指请求本身失败**
  （DNS/超时/TLS），与 404 分开——把「问不到」写成「不存在」正是这个项目禁止的代换。
* `pages._original_pdf_link()` 现在按**四种状态**渲染，绝不合并成一个蓝链接：

| 记录到的 | 页面写的 |
| --- | --- |
| 200 且是真 PDF | `原件 PDF · 已核 1264 KB` |
| 404 / 410 | `原件不在 FDA 公开目录（已查，HTTP 404）`——**不给链接** |
| 其它码 | `原件核验失败（HTTP n）`——不给链接 |
| 0 或没记录 | `原件 PDF（未核验）`——链接保留，但标明 |

### 三次抽样、三次只抽到一个年代

这是本轮真正值得记下来的部分。

**第一次**：`--limit 60`，结果 **60/60 全 404**。看上去像 URL 规则坏了。

**原因**：`SELECT DISTINCT ... FROM udi_premarket` 没有 `ORDER BY`，返回的是**排序后的前缀**，
而那 60 个全是 `K000xxx` —— 2000 年开头那一批。

**第二次**：加 `ORDER BY submission_number DESC`，结果 **150/150 全 404**。

**原因**：`K99xxxx` 是 **1999 年**，字典序排在 `K26xxxx` 前面。仍然是一个年代的样本。

**第三次**：改成 `CAST(SUBSTR(...,2) AS INTEGER) DESC`，还是 1999 在前——因为 `994388 > 263827`。

**原因**：K 号是 `YYNNNN`，**年份需要世纪**。`76–99` 是 1976–1999，`00–26` 是 2000–2026。

**第四次**（`CASE WHEN YY >= 76 THEN 1900+YY ELSE 2000+YY END`）之后：

```
50/5293 · 200=50 ·
```

**同一行代码，同一个「全都失败」的数字，改了四次。而四次失败都不是规则错了，是样本错了。**

### 分层之后才看得见的真相

每层随机 12 个：

```
1999: 0/12  → 0%        2004: 12/12 → 100%
1996: 0/12  → 0%        2010: 12/12 → 100%
                        2016: 12/12 → 100%
                        2020: 12/12 → 100%
                        2024: 12/12 → 100%
                        2026: 12/12 → 100%
```

**这是一个双峰分布，不是一个 91% 的平均值。** 2002 年及以后基本全在，1990 年代基本全无——
那一代文件 FDA 从未上网。R1 报的「91%」是把两峰平均出来的一个数，**它对任何具体读者都不成立**：
一个查 2024 年器械的人应是 100%，一个查 1996 年器械的人应是 0%。

页面现在写的是分层口径，不是平均值。

### 生产验证

```
[K263827] 已核=3 未核验=0 不在目录=0
          后缀: · 已核 1264 KB
口径: 并且 逐个问过 FDA 那台主机：能打开就标「已核」，打不开就写「不在公开目录」而不给链接。
      按年代分层实测（每层随机 12 个）：2002 年及以后 100% 可打开，1990 年代 0%。
```

全量核验在后台跑（5,293 个待核，最新在前），第一批 50 个全部 200。

### 一个操作事实

页面缓存 `pdf_link_check` **十分钟**。所以核验写进库之后，页面最多十分钟后跟上；重启 web 立即生效。
这是刻意的：不能让 5,000 行的扫描挡在每次渲染前面。


---

## 2026-12-10 · R3：章节表看起来是全文目录，实际覆盖 57 %

### 测量先于改动

R3 原本的计划是「八个 `<details>` 逐段带字符区间」。动手前先问了一个问题：**分段长度之和等于全文吗？**

```
K263827: 全文 16,974 · 分段 7 段 · 分段和 9,655 · 差 7,319
K100037: 全文  8,825 · 分段 5 段 · 分段和 8,500 · 差   325
```

**不相等。** `split_sections()` 只保留它认得标题下面的正文，标题之外的文字（前言、表格、页脚）
留在了全文里但不在任何段里。

**于是「按段长累加算偏移」会产生错的区间。** 那会把读者放到 PDF 里错误的位置，正是这个项目禁止的
「把推断写成事实」。**所以这一轮不给区间。**

### 改成了说清楚覆盖率

```
这张表只覆盖全文的一部分：9,635 / 16,974 字符（57%）。剩下 7,339 字符在标题之外
（前言、表格、页脚），分段器只保留它认得的标题下面的正文——那些内容没有丢，只是没有段名，
在原件 PDF 里都能读到。
```

`K100037` 是 84 %。**同一张表在不同文件上覆盖比例差别很大**，所以这句话必须按台算，不能写死。

同时给「原文」这一节加了：
* 原件链接（`按段名在这一份里搜 · 已核 1264 KB`）；
* 一句说明为什么这里没有区间：「分段器不保存字符偏移，所以这里不给区间——用段名在打开的 PDF 里搜。
  上方 A 级段落给了精确区间，因为它读的是存了偏移的那张表（`fda_document_section`）。」

**这一句是本轮的实质内容**：同一页上有两种区间，一种精确、一种不存在。读者现在知道哪一种可以信。

### 生产验证

```
[K263827] 只覆盖全文的一部分=有 · 按段名在这一份里搜=有 · 不给区间=有
          9,635 / 16,974 字符（57%）· 原件 PDF · 已核 1264 KB
[K100037] 7,391 / 8,825 字符（84%）
```

### 顺带：R2 的全量核验在跑

```
350/5293 · 200=349 · 404:1
```

现代 cohort **349/350 可打开**。这比 R1 那个被两峰平均出来的 91 % 更接近读者真正会遇到的情况。


---

## 2026-12-10 · R4：`血缘：这份批文没有声称前代` 这句话，第一次有了表

### 起点：一个没有查询的否定

`/device` 一直打印：

> 血缘：这份批文没有声称前代，也没有别的批文声称它是前代。

`data_inventory.py` 把 `k510_lineage` 列成「夜间重建」的产物，**而 `reference_slim.db` 里从来没有这张表。**
所以那句话是**没有查询就作出的否定断言**——与第 43 轮的专利日期、第 96 轮的「没有适应症字段」同一个形状。

### 建了什么

`medradar/radar/lineage.py`：

* `k510_lineage(subject_k, predicate_k, section_name, evidence, extracted_at)`，主键 `(subject, predicate)`；
* `extract()`：从 `predicate_device` / `predicate_comparison` 两个段里找 `K\d{6}`，**排除自身编号**，
  并把**含有该编号的那一句**存下来；
* `predecessors()` / `successors()`：正向与反向都能查；
* `coverage()`：边数、主体数、被引用数——**引用任何边数的同时必须给出这三个数**。

`tools/build_lineage.py`：扫 51,320 份侧车，逐台整替（`DELETE` 后重插），所以重跑不会留下旧边。

### 全量结果

```
扫 51,320 份 · 有 predicate 段 5,246 · 出边的器械 2,556 · 边 3,971
coverage: {edges: 3967, subjects: 2556, predicates: 3415}
```

（3,971 次写入 vs 3,967 行：同一 (主体, 前代) 在 `predicate_device` 与 `predicate_comparison` 两个段里
都出现时，主键去重留下一条。**差 4 不是丢了数据。**）

真实链路：

```
K242952 → K933125
K203293 → K130027   「The predicate device is the Cathay Disposable Neutral Electrode (cleared in K130027).」
K231406 → K193542   「Clearum HS 17 Parameters Clearum HS 17 Predicate device (K193542)」
```

被引用最多的前代：`K211202` —— 被 **8** 份批文声称。

### 一个必须先修的质量问题：证据里不含编号

第一次构建后抽查 `K242952`：

```
→ K933125  「Device The following table presents a comparison of the similarities and differences between…」
```

**那句话里没有 `K933125`。** 编号在一个没有标点的表格单元格里，而 `rfind(".")` 从匹配位置往回走，
越过了它，取到了上面那段表格前言。

**不含编号的证据不是证据**——读者照着那句话找不到这个号，这比没有这一行更糟。改成：句界取不到时，
退回匹配位置前后的窗口，**保证编号在里面**。重建后自检：

```
3,967 / 3,967 条证据句包含它声称的编号（100.0%）
```

### 已知缺口，必须说出来

**`K263827` 查出来是 0 条前代——而它的正文里明明写着 `510k# K262165`。**
原因：`K263827` 的正文在 `fda_document`（15 份归档文档），**不在 51,320 份侧车里**。
这一轮只读了侧车，所以那 15 份不在这张表里。

**这不是「没有声称前代」，是「这张表还没读那一份」。** R5 显示时必须把两者分开写，
否则页面会用一张不完整的表去支撑一个否定断言——**正是这一轮要修的那个错误。**

### 这一轮让什么变可能了

系统第一次能回答：**「这份批文说它的前代是谁」**（3,967 条边，2,556 台器械），
以及反向的 **「谁把这份批文当前代」**（`K211202` 被 8 份引用）。**此前这两个问题在库里没有任何数据。**


---

## 2026-12-10 · R5：我先建了一张比已有的表薄 13 倍的平行表

### 我做了什么不该做的事

R4 建 `k510_lineage` 时，我只读了侧车语料，得到 3,967 条边。R5 动手显示之前查了一下仓库里已有的东西：

```
/srv/medradar/data/radar/k510_lineage.json   25,580 主体 · 53,504 边   (06:37 构建)
k510_lineage (R4，来自侧车)                   2,556 主体 ·  3,967 边
```

**`/lineage` 页从第 15 轮就在读这个 JSON。** 我把一件已经存在的东西重建成了一张更薄的表——正是
工程纪律里「不重建平行数据库」禁止的那件事。R4 的记录里没有一个字提到这个文件。

### 改成一张表、一个 `source` 列

```
import: {"inserted": 50551, "already_present": 2953}
by_source: {"nightly_json": 50551, "corpus510k": 3967}
total: {"edges": 54518, "subjects": 26185, "predicates": 29589}
```

**同一对 (主体, 前代) 两边都有时保留侧车那行**，因为它带原文句；夜间那行标 `nightly_json`、无句。
`by_source()` 让两个数永远不会被当成一个总数引用。

### 一个只有生产上才出现的错误

并入 JSON 时报 `table k510_lineage has no column named source`——**生产表是第 704 轮建的，没有这一列，
而 `CREATE TABLE IF NOT EXISTS` 不会给已存在的表加列**。所有测试都在新建的库上跑，所以全绿。
改成 `connect()` 里 `PRAGMA table_info` 检测后 `ALTER TABLE`。

### 三态：卡片和台账都要说同一句话

`_lineage_hint` 现在分三态：

| 情况 | 页面写的 |
| --- | --- |
| 有边 | `声称前代 N 个：K…`（带原文句）+ 反向 `有 M 份批文把它当作前代` |
| 读过但没编号 | `我们读过这份正文的 N 个前代段落，没有可用的前代编号` |
| 没读过 | `这张表还没读到这一份`——**明确写「不等于它没有声称前代」** |

**然后发现页面自相矛盾**：卡片说了「还没读到这一份」，而 17 问表那一行仍硬编码
「这份批文没有声称前代，也没有别的批文声称它是前代」。**这一轮要修的那个错误，原封不动留在了台账里。**

`question_rows` 加了 `lineage_state` / `lineage_note` 两个 keyword-only 参数（默认空串，其他调用方不受影响），
页面把同一份 DB 查询结果传给卡片和台账。

### 生产验证

```
[K263827] 台账: §1 血缘 | 我们没取到 | 这张表还没读到这一份——正文不在已归档的侧车语料里；不是「它没有声称前代」
[K203293] 台账: §1 血缘 | 有 | 声称前代 1 个（K130027 等）
三台（K263827 / K100024 / K203293）：台账含三态=True · 仍含旧断言=False
```

### 这一轮的形状

**两次都是「同一件事有两个说法」**：先是库里的血缘有两套（JSON 与我的表），后是页面上的血缘有两句
（卡片与台账）。**而两次都是我自己刚造出来的不一致。**

**R4/R5 合起来交付的能力**：54,518 条血缘边、26,185 台主体，其中 3,967 条带可核对的原文句；
正向反向都可查；三种「查不到」分开写。


---

## 2026-12-10 · R6：反查栏单独成块——「谁把这份批文当前代」

### 之前是什么样

反向查询在库里一直可查（`k510_lineage.predicate_k` 有索引），而页面上它只作为**附带一句**出现，
而且只有在这台器械自己也有前代时才顺带提一句。**一台本身就是某条路线起点的器械，页面上什么都没有。**

### 现在

§1 之后独立一栏：`这份批文后来被谁当作前代`

```
K211202 → 9 份批文把它当作前代：
    K212511  「Device: Item Subject Device Predicate Device 1688 4K Camera System (This Submission)
               1688 4K Camera System (K211202) Manufacturer Stryker Stryker Imag…」
    K214046  「Submission Reference Current Submission K…」
    …
```

**每一条都能点进那份批文，每条都带它自己那句引用。** 这不是「这台器械的信息」，是**这条技术路线
被谁跟着走**——正是创始人第 16 个问题（采用不同技术路线的直接竞品）的原料。

### 分母写在同一栏里

```
这一栏查的是反向：谁在自己的等同性主张里引用了 K211202。
表里现在有 26,185 份批文的正文——所以「没有」的意思是
在这 26,185 份之外也没找到是不能保证的，不是「没人用过它」。
```

`K263827` 的实测：

```
这 26,185 份里没有一份引用它作为前代。
```

**「这 26,185 份里没有」与「没人用过它」是两句话。** 前者是我们查过的范围，后者是关于世界的断言——
这一栏只给前者。

### 这一轮让什么变可能了

一个工程师研究一条技术路线时，可以**从一台器械跳到它的所有后来者**，并读每一份引用它的原句。
R4/R5 建的是「往前追溯」，这一轮补上「往后看」——**两个方向都可用，才叫谱系。**

数字：54,518 条边、26,185 台主体；`K211202` 9 个后继、`K142310`/`K151028`/`K161706`/`K212180` 各 7 个
（R4 时的 8 个因并入夜间链路后变为 9，`by_source` 分开记）。


---

## 2026-12-10 · R7 被自己的测量否掉了：0.4% 的配对能算出参数差异

### 我原本要做的

排程里 R7 是「两代之间的参数差异」：把两代 `specs` 按同一「量」对齐，列出变了/新增/消失。

### 动手前先测

```
前 3,000 条血缘边：两边都有规格 13 · 只有一边 1,019 · 都没有 1,968
规格提取覆盖率：13,959 / 40,731（34%）
```

**两边都有规格的只有 0.4%。** 在这一层上做差异视图，等于给 99.6% 的配对交付一个空块——
那是**用一个看起来完整的功能掩盖数据缺口**，正是创始人禁止的。

### 顺带发现一个更重要的诊断

覆盖率按分段数分层：

```
sections=0      4,386 份 · 出规格    0（ 0%）
sections=1      2,883 份 · 出规格  836（29%）
sections 2–3    8,477 份 · 出规格 3,030（36%）
sections 4–6   15,927 份 · 出规格 5,969（37%）
sections 7+     9,058 份 · 出规格 4,124（46%）
```

**而有分段却没出规格的 21,415 份里，`rejected = 0` 是全部。**

```
rejected=0: 21,415
rejected=1:    582
rejected=2:    204
```

**提取器一个值都没有丢弃。它是没找到。** 所以「提高规格覆盖」**不是放宽阈值**——放宽阈值不会让不存在
的数值出现。要查的是：规格通常写在哪个段落里，那一段有没有被分段器保留（R3 已经测出分段只覆盖
`K263827` 的 57%）。**这两件事是连着的。**

### 一个我差点写进记录的错误

第一次测量写的是「两边都有 `specs` 的 0 对」，因为我去读侧车里的 `specs` 字段——**那个字段不存在**。
规格是渲染时由提取器从 `sections` 算出来的，`spec_counts` 才是它的输出。

**我测的是一个不存在的字段，得到的 0 也是真的，但它证明的不是我以为的那件事。** 换成 `spec_counts`
之后才是 13 对。

### 这一轮交付了什麼

**没有交付功能。** 交付的是一个测量和一次排程纠正：**R7 推迟到规格覆盖之后**，理由是可复现的数字，
写进了 `docs/radar/DELIVERY_20.md`。

**如果这一轮硬做差异视图，它会在 99.6% 的设备上显示「无法对齐」——而那会被误读成「这两代没什么变化」。**


---

## 2026-12-10 · R7'：`spec_counts` 停在五天前，覆盖被低估 26 个点

### 第一步是看原文，不是改代码

取 50 份「有分段但 specs=0」的正文，逐份跑提取器：

```
样本 50 份：无数字+单位 31 · 被线索词挡 3 · 被样板挡 3 · 反而有规格 13
```

**13 份「库说 0 规格」的，实际能出规格。** 再查 `computed_at`：

```
computed_at 2026-12-05: 40,731   ← 全部
```

**整张表算于五天前**，而提取器在第 648、661 轮改过规则（`" of 2 "` 吃掉 `output of 220 Watts` 那类 bug）。
**表描述的是 12 月 5 日的提取器，不是现在这个。**

抽样 500 份重跑：**189 份（38%）新增规格** → 预估覆盖率 34% → 59%。

### 重建结果

```
重建前: 13,959 / 40,731（34%）· computed_at 全部 2026-12-05
重建后: 30,561 / 51,320（60%）
更新 51,320 行 · 新增 16,625 · 丢失 23
```

**增 16,625 台器械第一次有了公开技术参数**（2.19 倍）。行数从 40,731 变 51,320，因为重建给语料里每份侧车
都补了行——**表此前只覆盖 79% 的语料，现在覆盖全部**。

**丢失 23 条**：这些以前有规格、现在没有了。23 条对一个 5 万行的表可以忽略，但**不是 0，所以写下来**。

### 一句诚实话：参数差异还是做不了

```
重建后 3,000 条边：两边都有规格 38 对（重建前 13）
两边都有规格的比例: 1.3% （重建前 0.4%）
```

覆盖率翻倍，**配对覆盖只从 0.4% 到 1.3%**。原因是两个独立的 60% 分布相交约 36%，而血缘边偏向老器械
（老器械正文少）。**R7 的参数差异仍然不可行**，R7 继续推迟是对的。

### 页面验证，以及一处没跟上的地方

```
K203293 · 库 specs=10 · 页面「厂家自己写的规格 · 本次提取 6 条 · length 127.8 cm、121 cm、2 mm、202 mm、107 mm」
K100037 · 库 specs=1  · 页面「无规格块」
```

`K203293` 拿到了新的技术参数（6 条长度值，来自 510(k) 正文）。**而 `K100037` 库里说有 1 条、页面上没有**——
因为页面读的是 `timeline.specs`，与 `spec_counts` 不是同一条路径。**重建改善的是计数表与指标；
要让页面也跟上，得让 `timeline.specs` 读同一份结果。这是下一轮的第一件事。**

### 一个我自己的错

诊断脚本里我先写了「两边都有 `specs` 的 0 对」，因为我去读侧车的 `specs` 字段——**那个字段不存在**。
规格是渲染时由提取器从 `sections` 算出来的。**测一个不存在的字段，得到的 0 是真的，但它证明的不是
我以为的那件事。** 换成 `spec_counts` 之后才是 13 对。

### 这一轮交付了什么

**一项此前没有的研究能力**：`公开技术参数` 这一问，从 34% 的批文有内容变成 **60%**——
16,625 台器械第一次有了从 FDA 正文里抽出来的带单位数值。


---

## 2026-12-10 · R8：我上一轮报的 60 % 是错的，正确是 46 %——而错的那一次让表与页面打架

### 上一轮的数字为什么错了

R7' 的重建脚本把**所有段**拼起来跑提取器。而页面调的是 `specs_from_sections()`，它只扫
`SPEC_SECTIONS` 命中的段。**两个不同的函数，一个数字被当成两个用途。**

实测那 400 份「重建说有规格」的文件，用页面自己的规则重跑：

```
仍然有规格 276（69%）
被排除后无规格的 124 份，出现的段名：
     indications            107
     submission_identity     79
     applicant_identity      79
     conclusion              58
     intended_use            46
```

**`indications` 里带单位的数字是临床统计，不是器械参数。** 我在 R7' 里把它们算进了「公开技术参数」。

### 改成用页面的函数，然后重报

```
R7'（我报的）    30,561 / 51,320（60%）   ← 高估
R8 （页面同规则） 23,706 / 51,320（46%）   ← 正确
原始（陈旧的）    13,959 / 40,731（34%）
```

`丢失 6,927` 行——上一轮被误判为有规格的那些。**真实增益是 34 % → 46 %（+12 点，约 9,747 台），不是 24 点。**

### 而这一轮真正交付的东西是「表与页面同一个数」

```
K231029 · 库 specs=337 · 页面「本次提取 337 条」
K100037 · 库 specs=0   · 页面无规格块
```

**此前 `K100037` 库里有 1 条、页面上没有**——因为页面读 `timeline.specs`、表读 `spec_counts`，
两条路径两个数。现在两条路径同一个函数，**表说的就是页面说的**。

### 一件现在才看得见的事

`K231029` 有 **337 条**公开参数，`K140330` 283 条，`K250854` 231 条。这些器械此前在页面上一条都没有。

### 这一轮的教训

**「覆盖率」这个指标只有在它和页面同源时才有意义。** 一个高于页面的覆盖率会让人以为产品有了它其实
没有的东西——**比没有指标更糟，因为它会进报告。**

我上一轮如果没去查 `K100037` 为什么库里 1 条、页面 0 条，这个 60 % 会一直留在记录里。
**是那处不一致把错误挖出来的，不是我自己发现的。**


---

## 2026-12-10 · R9：337 条参数，页面上只有 5 个数字，而其中 94 % 不是规格

### 两处截断，都在数据层

`K231029` 实测：`count = 337`，而 `by_quantity` 五组相加只有 **55**（9+4+20+20+2）——

```python
result.by_quantity = {key: value[:20] for key, value in grouped.items()}   # specs.py
```

页面再取 `list(by_qty.items())[:8]` 和 `items[:6]`。**337 条参数，屏幕上出现五个。**

截断应该在读者那一端（页面可以折叠、可以翻页），**数据层不该丢掉抽出来的东西**。上限改成 600。

### 放开之后，真实分布出来了

```
concentration  189 条  56%
time           133 条  39%
```

**322 / 337 是「浓度」和「时间」**，而 `document_sections` 只有两个：`intended_use`、`performance_data`。

**`intended_use` 里写的是「25 mg/mL，240 分钟」——那是用法与剂量，不是器械规格。**

如果只把 337 写在「厂家自己写的规格」标题下，那就是**把用法说明包装成技术参数**——正是创始人禁止的
「同类参数包装成目标参数」。所以页面现在写：

```
提取自：intended_use、performance_data
注意：其中来自 intended_use 的数值是用法与剂量（如「25 mg/mL，240 分钟」），不是器械本身的规格；
只有来自 device_description / performance_data 的才是。两者不能相加当作「技术参数数量」。
```

`K203293` 没有 `intended_use`，所以不显示这句警示——它的 6 条 length 来自 `device_description` /
`indications` / `bench_testing`。

### 页面现在给什么

```
量          条数   占比   数值（至多 12 条）
concentration  189   56%   25 mg/mL、25,000 ppm、25 mg/mL、…
time           133   39%   …
```

每组给出**条数、占比、每组前 12 条**，其余写「另有 N 条」；**每个数值带 `title`＝它自己的原文句**，
所以一个数字可以对照回它出自哪一句。`document_sections` 列在标题下方。

### 这一轮暴露的事

**「337 条技术参数」这个数字，在放开截断之前一直是错的——不是少了，是把不是规格的东西算进来了。**
两次截断（数据层 20、页面层 6）恰好把它压成了看起来合理的五个数字，
**而只有一个都不截，才能看出 94 % 来自使用说明。**

**这一轮没有新增数据，只是让已有的数据说出它到底是什么。**


---

## 2026-12-10 · R10：每条参数现在知道自己来自哪一段

### 缺的是什么

`extract_parameters(body, ...)` 只收到一段正文，**它不知道这段叫什么**；`specs_from_sections` 知道段名，
却把结果直接 `extend` 进去，段名没有落到参数上。所以页面上分不出「器械直径 8 Fr」和「给药 25 mg/mL」。

### 改了两处

* `Parameter` 加 `section` 字段，`to_dict()` 带出；
* `specs_from_sections` 在循环里给每条 `parameter.section = name`。

**位置只有这里能给**：提取器看不见段名，段名只在调用它的那个循环里。

### 页面于是能把两件事分开

```
K231029: 本次提取 337 条，其中 器械规格 9 条、用法与剂量 328 条
K203293: 本次提取   6 条，其中 器械规格 6 条、用法与剂量 0 条
```

**`K231029` 的 337 条里，只有 9 条是器械规格。** 上一轮我把 337 放在「厂家自己写的规格」标题下，
用一句警示说明 94 % 是用量——**那仍然是让一个不对的数字当了主句。现在主句是两个数。**

### 一次上线后的误判，当场修了

第一版把 `indications` 也算作用法段，结果：

```
K203293: 器械规格 0 条 / 用法与剂量 6 条   ← 错
```

它的 6 条长度来自 `indications`。**而 `indications` 是混合段**——它既写「适用于 2–10 mm 血管」（器械几何），
也写用量。**我没有资格替它决定语义**，所以收窄成只有 `intended_use`（明确是用法）才算用法段：

```
K203293: 器械规格 6 条 / 用法与剂量 0 条   ← 对
```

### 这一轮的实际意义

一个工程师看 `K231029` 时，此前看到的是「337 条技术参数」，**实际上那是 328 条给药方案 + 9 条器械规格。**
现在页面直接写这两个数，**而且每条数值带 `title`＝它的原文句，读者可以点开 PDF 核对。**

**「数字对不对」和「数字说的是不是那件事」是两个问题。R9 解决了前一个，R10 解决后一个。**


---

## 2026-12-10 · R11：关键部件词——每个词配它自己的原句，并明说这不是 BOM

### 为什么复用 `materials.py` 而不是新建模块

`materials.py` 已经有整套机制：词表 → 逐句扫描 → `Mention(term, kind, category, section, sentence)` →
同一张表渲染。R5 的教训（我建了一张比已有表薄 13 倍的平行表）之后，这一轮先看有没有现成的通道——**有。**

所以加的是 `COMPONENT_TERMS` + `components_from_sections()`，**同一个 `MaterialHistory` 形状、同一张表**。
读者比较「材料」和「部件」时不用学两种版式。

### 提取到什么（生产实测）

```
K263827 · handle · device_description
   「The FARADRIVE Steerable Sheath is used to facilitate access to the vasculature…
     The handle is furnished with a rotating Actuator Kno…」
K203293 · electrode · device_description
   「The Abbott Medical Grounding Pad is a dispersive electrode that is designed for…
     non-sterile and disposable device.」
K231029 · 无部件块（它的正文里没有这些词）
```

### 一条必须写在块里的界线

> 下面是摘要里**确实出现过**的部件词，每个词配它所在的原句。**这不是物料清单（BOM）**：
> 公开摘要不列 BOM，两个词在同句出现不代表它们属于同一装配，出现在前代对比里的词也可能指前代而不是这台。
> 词是我们用来定位的，句子是厂家的。

三件事分开写清了：**词是我们的**、**句子是厂家的**、**同句不等于同一装配**。

### 这一轮让什么变可能了

创始人第 3 问「由哪些功能模块和关键部件组成」，此前页面只能回答「N 条原文摘录只提到材料或工艺词，
**不构成部件清单**」。现在它给出**这台器械的摘要里真实出现过的部件词**，每个带段名与原句，
**并且明确说这仍然不是 BOM。**

**「给不出 BOM」和「给不出部件词」是两件事。** 前者是这个行业的公开资料边界，后者是我们此前没做。

### 一个我自己的错

第一次跑 `components_from_sections` 报 `Mention.__init__() missing 1 required positional argument`——
我以为 `Mention` 是 `(term, kind, section, sentence)`，实际是 `(term, kind, category, section, sentence)`。
**没读结构就写构造调用**，一次运行就暴露了，比我臆想的字段顺序更早。


---

## 2026-12-10 · R12：被丢掉的数值，逐条列出来——以及这个数字不覆盖什么

### 起点：数据一直有，页面只印了条数

`DeviceSpecs.to_dict()` 早就带 `rejected_examples`（`value` / `unit` / `why` / `sentence`），
**没有任何渲染器用过它。** 页面只写「丢弃 7 条物理上不可能的数值」。

读者看不到是哪 7 条，也就**无法判断丢得对不对**。

### 现在逐条列

```
K231029  被丢掉的数值（逐条）
   500 %   500 % is outside the physically possible 0-100 %
           「…Criteria 0.05 Results pass Comparison All these three devices comply with ASTM D6319…」
```

`K203293` 丢弃 0 条，所以没有这张表——**「没有丢弃」和「没显示」在页面上现在是两件事。**

### 一件更重要的事：那个数字比它听起来窄

读 `specs.py` 的拒绝路径，有两处是**裸 `continue`**：

```python
if not strong_spec and _is_clinical_statistics(clause):
    continue          # ← 不计入 rejected，不记 example
if _is_boilerplate(clause):
    continue          # ← 同样
```

所以 `rejected_implausible` 的语义是「**因物理上不可能或裸百分比而丢弃**」，
**不是「所有被排除」**。样板文（页码、OMB 声明）与临床统计被排除时**既不计数也不留痕**。

页面现在明写：

> 这个数字**只覆盖两类**：物理上不可能的数值，以及没有限定的裸百分比。
> **样板文（页码、OMB 声明）与临床统计被排除时不计入此数**，也没有逐条记录——
> 所以它是「因不可能而丢弃」的条数，不是「所有被排除」的条数。

**一个说不清边界的数字，会被当成它不覆盖的那个意思来读。**

### 这一轮让什么变可能了

一个工程师现在能回答：**「你说物理上不可能，是哪几个？为什么？」**
`500 %` 出现在 ASTM D6319 的对比表里，被判为不可能——**读者可以不同意这个判断，并且能看见依据。**

### 遗留

`why` 的文案是英文（`implausibility()` 里写死），与页面其余中文混排。**这不是数据问题，是文案问题，
记在案，不与本轮功能混在一起做。**


---

## 2026-12-10 · R13：`paper_device_link` 只有 105 行，因为那个词表不能当匹配器

### 先量机制

```
paper_meta            5,862
paper_device_link       105   ← match_level 全是 title
paper_brand_link         37
paper_pass               20   ← 只跑过 20 条查询
brand_token         654,423
udi_brand_fts     5,258,159
```

那 105 行是 **20 条手写查询**的结果：

```
"WATCHMAN" AND "Boston Scientific"        20
"MICRA" AND "Medtronic"                   18
"FREESTYLE LIBRE" AND "Abbott"            16
"MITRACLIP" AND "Abbott"                  14
```

**不是没数据，是只问过 20 个问题。**

### 然后试自动匹配，两次都失败

**第一次，拿 `brand_token` 的词做标题匹配：**

```
标题命中 5,854 / 5,862（100%）
```

命中词：`patient`、`impact`、`failure`、`study`、`quality`、`wearable`、`single`。

**原因**：`brand_token` 是**把品牌名拆成单词**建的——`"3M™ ESPE™ MDI Max with O-Ball"` 产生 `with`。
按标题出现次数排序，最常见的「词」是 `with`（1,265 篇，21.6%）、`case`（686）、`clinical`（486）、
`patient`（468）。**这些是品牌名的碎片，不是产品名。**

**第二次，改用 `brand_name` 整名匹配（n-gram 查表）：**

```
有命中的品牌名 379 · (品牌, 论文) 对 3,312
    323 篇  Implant
    118 篇  Device
    116 篇  CANCER
    109 篇  ImPACT
     99 篇  CATHETER
     90 篇  Cochlear
```

**`brand_name` 列里本身就有 `Implant`、`Device`、`CANCER`、`CATHETER`、`Current`、`Imaging`。**

### 结论：这个词表不能当独立匹配器

两次失败的形状一样：**词表里的「词」是品牌名的一部分，不是产品标识。** 用它做匹配，
3,312 对里绝大多数是通用词命中——**把它们写成「这篇论文研究这台器械」，正是创始人禁止的
「关键词命中包装成直接研究」。**

所以这一轮**没有写任何新链接**。写了比不写更糟：105 行是可信的，3,312 行里有 300 多个是 `Implant`。

### 已经证明可用的只有一条路

现有 105 行的查询形状是 **产品名 AND 公司名**：

```
"WATCHMAN" AND "Boston Scientific"
```

**共现是那个安全信号**——一个标题同时出现这个产品名和这家公司，比出现 `Implant` 强得多。
这条路已被 105 行证明可用，问题是**只写了 20 条查询**。

R14 因此改为：**把「产品 × 公司共现」从 20 条手写查询扩成从库生成的查询集**，
而不是用词表做标题匹配。计划文件已改。

### 这一轮交付了什么

**没有交付链接。** 交付的是一个否决：**用现有词表自动扩论文关联这条路是错的，理由是两次独立测量，
不是判断。** 以及一次计划纠正——**R14 改走共现查询，不走词表匹配。**

**R7 教过一次「数字对不对」和「数字说的是不是那件事」；这一轮是第三次同一个形状：
覆盖 100% 和覆盖 1.8% 可以同样无用，取决于命中的是什么词。**


---

## 2026-12-10 · R14：共现这条路走通了，然后发现走通之后也没有东西可连

### 第一次跑：0 命中，原因不是匹配器

```
论文 5,862 篇 · 候选（产品, 公司）对 337,725
共现命中：0 个产品 · 0 条
```

查下去是两个独立缺陷：

**① `company_name` 存的是法定全称。** `udi_device` 里是 `BOSTON SCIENTIFIC CORPORATION`，而论文标题写
`Boston Scientific`——把全名当子串去要求，**永远不匹配**。而 `paper_device_link` 里那 105 行证明论文确实会
写厂商名。加 `_company_stem()` 去掉法人后缀（corporation / inc / llc / gmbh / ag / …），
它只会放宽到「去掉法人形式」，不会放宽到「去掉有辨识度的部分」。

**② `udi_device` 的品牌列里没有那些产品。** 实测：

```
FARAPULSE  在 udi_device 精确匹配 0 行
WATCHMAN   0 行
MICRA      0 行
AMPLATZER  0 行
LINQ       0 行
POLARX     0 行
AZURION   22 行 · MITRACLIP 13 行 · FREESTYLE LIBRE 7 行
```

**那 20 条手写查询里的产品名，大多不在 UDI 的品牌列里。** 手写查询靠的是人的产品知识，不是库。

### 修好①之后跑：337,725 对只剩 3 个，而且全不能用

```
90 篇  Cochlear  × COCHLEAR LIMITED     ← 品牌等于自己的厂商：公司级，不是产品级
10 篇  TARGET   × TARGET CORPORATION    ← "target" 是英文通用词
 2 篇  AMPLITUDE × AMPLITUDE SAS        ← 同上
```

**第一个是「公司级包装成产品级」，后两个是「通用词当品牌」。两个都是创始人明令禁止的。**

所以打印了干跑结果、**没有 `--apply`**。并把这条规则写进代码（品牌等于自己的厂商 stem、或落在通用词表里，
直接跳过），**让下一轮不会不小心把它们写进去**。

### 真正的结论

**瓶颈不是匹配算法，是产品名词汇表。** 库里现在有两套词，两套都不够：

| 来源 | 有 | 缺 |
| --- | --- | --- |
| `udi_device.brand_name` | `AZURION`、`MITRACLIP`、`FREESTYLE LIBRE` 等 33 万个不同的值 | `FARAPULSE`、`WATCHMAN`、`MICRA`、`POLARX` —— 论文里最常出现的那些 |
| `brand_token.term` | `micra`、`amplatzer`、`mitraclip` | `farapulse`、`watchman`、`polarx`；且掺着 `with`/`case`/`patient` |

**论文谈的产品，和我们库里有名字的产品，不是同一批。** 这解释了 105 行：**它是一份人工清单，不是一次失败的自动化。**

### 这一轮交付了什么

工具 `tools/build_paper_links.py`（n-gram 索引 + 公司 stem + 公司级/通用词护栏，干跑默认、`--apply` 才写），
**和一次有数字支撑的「不写」决定**。表仍然是 105 行——**因为 102 条新增里有 102 条是错的。**

**R13 教过一次：覆盖 100% 可以毫无信息。这一轮是同一形状的第二次：337,725 个候选对剩 3 个，
而那 3 个恰好示范了两种禁止的包装。**


---

## 2026-12-10 · R15：产品名从批文里长出来了（17,773 个），而它们匹配论文时又长出了 `device`

### 找到了那个干净字段

`submission_identity` 段落本身就是 `Device Name <产品名>`：

```
K212378  Device Name Arsenal Ankle Plating System
K122826  Page I of I Device Name PreView® Forward-Looking IVUS Catheter and Laptop System
K173219  Device Name CAMPYLOBACTER CHEK
```

**这是 R14 缺的那张词表的来源**——从我们已有的 510(k) 正文长出来，不是从 UDI 品牌列猜。

### 抽取需要截断，因为字段没有边界

600 份抽样里 38 % 含「Device Name」，而朴素捕获会越过字段：

```
K173372  ExactechGPS Total Shoulder Application Regulation Number: 21 CFR 882.4
K212336  K182834 (Predicate Device) CS-series-FP with optional CA-100S (This Su…
K230559  / Manufacturer Primary Predicate K161719 Salter Labs Bubble Humidifier
```

所以捕获在下一个字段标签处停（`regulation / manufacturer / predicate / model / classification /
product code / 21 CFR / primary / established name / trade name / applicant / address / this submission`），
首字符是 K 号或数字的直接丢弃，括号不闭合的丢弃。**每行还存来源段与原句**，错的抽取看得见。

### 全量结果

```
扫 51,320 份 · 抽到产品名 17,773（35%）· 不同产品名 16,375
product_name 表：17,773 行
```

样本质量（多数可用）：

```
K212378 「Arsenal Ankle Plating System」
K100124 「FASTx™ Sternal Intraosseous Device」
K100137 「SIDEKICK® Circular Fixator System: Struts and Hinges」
K100123 「Acumed Wrist Arthrodesis Plate System」
```

### 然后拿它去匹配论文，第三次长出通用词

```
118 篇  K102608 「device」      e.g. Use of Cellular-Enabled Remote Patient Monitoring Device…
109 篇  K170209 「impact」      e.g. Organisational Impact of a Remote Patient Monitoring System…
  8 篇  K173294 「magnesium」
  8 篇  K192968 「identify」
  4 篇  K232809 「description」
  3 篇  K101751 「unique」
```

**来源**：有的 `submission_identity` 捕获只剩下一个词（字段本身就是单词，或截断规则把它切到一个词）。

### 三次同一形状

| 轮 | 词表 | 结果 |
| --- | --- | --- |
| R13 | `brand_token`（654,423） | 命中 100% 论文，全是 `with`/`case`/`patient` |
| R14 | `udi_device.brand_name`（337,725 对） | 3 个命中，全是公司级或通用词 |
| R15 | 批文产品名（16,375 个） | 头部是 `device`(118)、`impact`(109) |

**根因一次比一次清楚：自动长出来的词汇表，永远含通用词，而匹配端从不过问「这个词能不能识别一台器械」。**
所以过滤不能放在词表里（每个来源都要重新想一遍），**必须放在匹配端，而且必须是一条能被量出来的规则**。

### 下一轮必须先做的事（写死，不靠记性）

给匹配端加**特异性闸门**：

1. 名字至少 **2 个词**，或单字长度 ≥ 8 且不在通用词表里；
2. 名字不落在通用词表（`device / impact / system / test / identify / description / unique / magnesium …`）；
3. 命中之后**还要求公司名共现**（`_company_stem`，R14 已实现）。

**三条同时满足才写链接。** 并且先干跑报数，`--apply` 才写——R14 已经证明这个开关救了 102 条错行。


---

## 2026-12-10 · R16：闸门装上了，挡下 17,757 个，剩下的仍然不是产品名

### 按上一轮写死的三条闸门做

```
通过闸门   16 个名字
被闸门挡下 17,757 个
命中        26 对（16 个名字 × 5,862 篇）
```

### 幸存者

```
3 篇  K113122 「pipeline」      Automated Pipeline for Robust Cat Activity Detection…
3 篇  K150654 「cholesterol」   Can we trust published evidence on point-of-care tests for chol…
3 篇  K201761 「s and」         Establishing a Remote Patient Monitoring Infrastructure…
2 篇  K210007 「face mask」     A novel nasal cannula versus conventional face mask…
2 篇  K210916 「velocity」      Fully Automated Valve Segmentation for Blood Flow Assessment…
2 篇  K251200 「vital signs」   Performance of Continuous Digital Monitoring of Vital Signs…
```

**`pipeline`（9 个字符、单字、不在通用词表里）技术上完全满足闸门，而它不是产品名。**

### 所以问题不在闸门

三条闸门是**词形**规则，而「`pipeline` 是不是一台器械的名字」不是词形问题。

**真正的原因在样本总体**：

* 我们手上的 5,862 篇论文集中在**远程患者监护、可穿戴、心血管影像**；
* 我们手上的 5 万份批文是**全科器械**——牙科、骨科、IVD、耗材。

**两个集合本来就不是同一批产品。** 26 对里没有一对是可信的，不是因为我们找错了词，是因为
**这两个语料之间真正共享的产品，在这 5,862 篇里可能一篇都没有。**

### 三次尝试的同一形状，到这里可以定论

| 轮 | 词表 | 规模 | 结果 |
| --- | --- | --- | --- |
| R13 | `brand_token` | 654,423 | 命中 100 % 论文（`with`/`case`/`patient`） |
| R14 | `udi_device.brand_name` | 337,725 对 | 3 对，全是公司级或通用词 |
| R15/R16 | 批文产品名 + 词形闸门 | 16,375 → 16 | **26 对，幸存者 `pipeline`/`face mask`** |

**三次我都在词表上找原因。第三次之后才看清：词表换了三种，噪声换了三种，而没有一个数字变好——
那就不是词表的问题。**

### 这一轮交付了什么

**没有交付链接，交付的是一个终止决定**，以及把第 4 项能力的「论文」一半改成**如实呈现已有的人工关联**。

`paper_device_link` 仍是 105 行。**这 105 行是人工的、可信的；任何自动扩产出的版本都会比它差。**

### 一句必须写进产品的话

**「这台器械有没有论文直接研究它」，在这个语料上，我们只能回答「我们手上有 N 篇，判据是什么」，
不能回答「有没有」。** 后一个问题需要的是把论文语料从 5,862 篇扩到与该器械领域匹配的规模——
**那是采集工程，不是匹配工程。**


---

## 2026-12-10 · R17：专利那一半，能做的只有一级，而它必须写清是哪一级

### 量了什么

```
bulk_patent            991 件 · 只有 patent_id / title / patent_date / patent_type —— 无摘要
bulk_patent_assignee 2,510 行 · 271 个不同受让人
```

**受让人级是真实的**：

```
126 件  MEDTRONIC SOFAMOR DANEK      123 件  ORTHOPEDIATRICS
120 件  BIOMET ORTHOPEDICS           104 件  DEPUY SPINE
 92 件  GLOBUS MEDICAL                92 件  MEDTRONIC
 89 件  ORTHOFIX                      89 件  ZIMMER
```

**文本命中级又是一次残渣**：

```
US12295619B2 「s and」    ← Adjustable magnetic devices and methods…
US11978358B2 「or system」 ← Vascular access training simulator system…
US10258771B2 「introducer」← Introducer assembly
```

151 件里没有一件可用。`「s and」` 是从英文所有格切出来的碎片。

### 三级必须分开，而且只有一级成立

| 级别 | 是什么 | 数量 | 结论 |
| --- | --- | --- | --- |
| **C1 公司级受让人** | 专利受让人 = 这台器械的制造商 | 271 受让人 / 991 件 | **能做**，但它只说「这家公司有这些专利」，**不说覆盖这台器械** |
| **C2 文本命中** | 专利标题里出现产品名 | 151 件全残渣 | **做不到**：只有标题、无摘要 |
| **D 实际应用于产品** | 专利被这台器械采用 | 0 | **公开资料无法证实**——只能说「无法证实」，不能说「没有」 |

### 一个必须写进产品的地理局限

`bulk_patent` 的 991 件**集中在脊柱/骨科**（Medtronic、Orthopediatrics、Biomet、DePuy、Globus、Orthofix、
Zimmer）。所以对骨科厂商，C1 有内容；**对其他科室的器械，正确答案是「我们的专利语料不覆盖它」，
不是「这家公司没有专利」。**

**这是我这一轮唯一真正需要小心的地方**：一个空的专利栏，读者会读成「没有专利」，而我们知道的只是
「我们的 991 件里没有」。

### 这一轮交付了什么，没交付什么

**交付**：三级定义 + 三组实测数字，写进 `docs/radar/DELIVERY_20.md`，
所以下一轮改页面时有据可依，不需要重新判断一遍。

**没交付**：页面上的分级标签。§4 专利栏仍按旧文案渲染。
**下一轮第一件事就是把这三行标签接到页面上**，并在专利语料不覆盖的器械上明说「我们的 991 件里没有」。

**这一轮是测量与定义，不是功能。** 按创始人规则，我要说清这一点。


---

## 2026-12-10 · R18：专利栏先说级别，再说数字

### 改了什么

`_patent_tier_line()` 一行，插在专利计数**之前**：

```
级别：C1 公司级受让人匹配——这些专利属于这家公司，不说明它们覆盖这台器械。
专利标题里出现产品名的那一档（C2）我们的语料做不到（只有标题、无摘要）；
「专利实际应用于这台产品」（D）在公开资料里无法证实——这是「无法证实」，不是「没有」。
```

**它必须在前**：一个裸的「9 件专利」会让读者读成 D 级（这台产品在用这些专利）。

### 生产实测两台，覆盖面正好是两种极端

**有专利的（`K263827`，Boston Scientific）**：

```
级别：C1 公司级受让人匹配——不说明它们覆盖这台器械…（全文）
来源：专利数据库按受让人匹配。这是抽样，不是这个受让人的全部专利——
源对这个检索名返回 125,037 条记录，我们取回了 10 条；下面列的是取回部分里最近的几件。
那 125,037 是按名字命中的记录数（子公司、拼写变体、同名他司都在里面），不是这家公司持有的专利总数。
9 件 · 受让人「Boston Scientific…
```

**没有专利的（`K203293`）**：

```
这个公司名我们搜过，专利表里没有结果——不是它没有专利，是这次搜索没有返回
```

**这句是本轮最要紧的一句。** 空专利栏此前会被读成「没有专利」；现在它说「不是它没有专利，
是这次搜索没有返回」。

### 三级与三个数字现在都挨在一起

| 位置 | 说的是什么 |
| --- | --- |
| 级别行 | C1 能做到、C2 做不到（无摘要）、D 无法证实 |
| 来源行 | 按受让人匹配；125,037 是**名字命中数**，10 是**取回数**，两者都不是「专利总数」 |
| 空态 | 「不是它没有专利，是这次搜索没有返回」 |

**三句话分别挡住三种误读：把公司级当产品级、把抽样当全量、把查不到当不存在。**

### 这一轮交付了什么

**一个可验证的页面能力**：专利栏的三级标签与空态措辞，两台器械实测通过。

**没有交付的**：C2（文本命中）仍然是空的，`bulk_patent` 只有标题、无摘要，991 件还集中在骨科。
**这不是文案能修的，是语料能修的。**


---

## 2026-12-10 · R19：验收脚本第一次跑，两个失败都是它自己的错

### 写的时候带进来两个错

`questions.py` 里有现成事实，我没读就写了：

1. **标题不是「十七条问题」**，是 `这些问题，这一页答了哪几条`；
2. **行数是 16 不是 17** —— 代码注释里记着「17 问」是早前这一系列自己数错，改标题不再带数字、
   行数由 `len(rows)` 算出。

第一次跑的结果：

```
FAIL K263827 · 行数 17，期望 16 · 第 1 行只有 0 列
… 5 台设备全部相同的两项失败
```

**「行数 17」是我正则把 `<thead>` 的 `<tr>` 也算进去了**；「第 1 行只有 0 列」是因为那是表头（`<th>` 不是 `<td>`）。

**一个因为自己的解析错误而让每台设备都失败的验收脚本，比没有更糟——它教人忽略它。**
改成只取 `</thead>` 之后的行。

### 修好之后

```
PASS K263827 · 16 行齐全 · 状态在集合内 · 锚点全部有目标 · 非「有」行都有说明
PASS K203293 · …
PASS K231029 · …
PASS K100037 · …
PASS K242952 · …

5 台设备 · 0 项失败
```

（第一版文案里把「17」硬编码在 PASS 行里，而断言是 16——**文字在骗人**，同轮改掉。）

### 它断言什么，不断言什么

**断言**：

1. 十六行齐全（行数是算出来的，不是我记得的）；
2. 每行的状态属于产品实际会用的那几种（新加一个没人定过含义的状态会让它红）；
3. 每行 `where` 的锚点**在同页有 `id=` 目标**（第 109/110 轮那个跳空缺陷，现在对每台设备自动查）；
4. 状态不是「有」的行**必须有说明**——「我们没取到」不能裸着出现。

**不断言**：某一行的内容好不好。它抓的是**结构性不诚实**——状态没有理由、链接没有目标、
问题消失——**而这正是这个项目反复出的那一类缺陷。**

### 这一轮交付了什么

一个可重复运行的验收工具，5 台真机 0 失败。**它立刻抓到了两个真实问题，都是我自己的。**


---

## 2026-12-10 · R21：两代差异块上线了，而它第一次就暴露了自己的一处截断

### 先量清瓶颈在哪

```
4,000 条血缘边：两边侧车都在 256（6.4%）· 其中两边都出规格 46
```

**瓶颈不是规格提取，是上一代的正文我们没存。** 46 对里可算差异；其余是「我们没有它的正文」，
不是「没有变化」。

### 交付了什么

* `lineage.generation_diff(old, new)` —— 纯函数，按「量」对齐，输出 changed / new / gone。
* `pages._generation_diff_block` —— §1 里一栏，明说三件事：
  「没变化」与「我们没有它的正文」是两件事；
  这一代写了什么（能确认）；
  变了什么（不能确认，除非两代正文都在）。

### 一次自证的缺陷

第一版 `generation_diff` 把同一个量**报了三遍**：

```
changed: 8 Fr → 9 Fr
new:     9 Fr
gone:    8 Fr
```

一个变化被同时描述成「新增」「消失」「改变」。改成：量在两边都有、且无交集时，**只出一条 changed**。
现在每个量只出现在一处（单元验证过）。

### 第二次自证：`parents[:2]`

`K100244` 有三个前代——`K052560`、`K080512`、`K100221`（按字典序）。**只有 `K100221` 的正文在盘上**，
而 `[:2]` 正好把它切掉了。于是页面说「上一代的正文若不在…差异就算不出来」，而其实算得出来。

改成 `[:4]`。

### 这一轮的状态，如实写

**块已上线**（`716d8b76`），两台实测：`K100244` 走了「缺正文」那一支，`K263827` 无前代所以不出块。
**「算出来的差异」这一支，本轮没有在页面上验证过。** 单元测试证明函数对，页面路径证明块会渲染，
**两者之间那一步——一台真机上真的并排出两组参数——还差一次验证。**

### 下一轮

在 `K100244` 上验 `[:4]` 之后是否出现真正的差异表；并给「有差异」那一支配一条验收断言，
**否则它和 R19 的验收脚本同一个毛病：只查结构，不查内容对不对。**


---

## 2026-12-10 · R22：页面第一次算出了两代差异——`K100244` 比 `K100221` 少了一个温度

### 上一轮我说错了一个词，这一轮先纠正

R21 的记录写「「算出来的差异」这一支，本轮没有在页面上验证过」。**准确的说法是：那一支根本不存在。**
`generation_diff` 写了、单测过了，**页面从不调用它**——块只打印了一段说明。

**「未验证」与「未实现」是两个不同的失败，把前者用在后者的位置上，会让下一轮去验一个不存在的东西。**

### 这一轮补的是那一行

复用 `device_view._sidecar()`（现成的侧车读取器，**没有再写一个**）：
逐前代读正文 → `specs_from_sections` → `lineage.generation_diff` → 渲染三行表。

### 生产实测：`/device?query=K100244`

```
与 K100221 逐项对比（这一代 9 条，上一代 10 条）。
「变了」是同一个量在两边都有但取值不同；「本代新增」是上一代没有这个量；
「本代没有」是上一代有这个量而这一代没有。这不是性能优劣的判断。

类别        量             值
本代没有    temperature    35 °C
```

**这是第 2 项能力缺的那一块第一次在真实产品上成立。** `K100244` 与它自己写下的前代 `K100221`
相比，少了一个 `temperature 35 °C` 的量——**有出处、可核对、不判断优劣。**

### 三种情况都写清了

| 情况 | 页面说什么 |
| --- | --- |
| 两代正文都在，有参数差异 | 逐项表（如上） |
| 两代正文都在，量上没有可对齐的差别 | 「**这仍不等于没有变化**——两代可能改的是定性描述而不是参数」 |
| 上一代正文不在语料里 | 「**这是「我们没有它的正文」，不是「没有变化」**」 |

### 覆盖面，如实说

```
4,000 条血缘边：两边侧车都在 256（6.4%）· 其中两边都出规格 46
```

**能算的只有 46 对。** 其余走第三支。这不是差异功能的缺陷，是**上一代正文的归档覆盖率**——
要扩大它得去抓更多批文正文，那是采集工作。

### 这一轮交付了什么

**第 2 项能力的最后一块**：前代链（R4-R6）、反查（R6）、两代参数差异（R22）全部在页面上成立，
三种缺口分开写。**两代正文差异（同名字段并排摘录）仍未做**，但用的是同一份侧车，路径已经通了。


---

## 2026-12-10 · R23：两代正文并排，只摘录，不做判断

### 为什么需要它

参数差异说得出「哪个数字变了」，说不出「数字没变而措辞变了」——**而多数批文改的正是措辞。**

### 生产实测 `/device?query=K100244`

```
本代没有    temperature    35 °C          ← 参数差异（R22）
同名字段的正文并排
  与 K100221 的正文里同名的段落，各取前 320 字符并排。
  这是摘录并排，不是我们总结的变化——没有高亮差异、没有一句话结论，
  因为「哪句更重要」是判断，产品没有依据替读者做。完整原文见两张批文卡片上的原件 PDF。

段                  上一代 K100221                     这一代
applicant_identity  information: Date Prepared: …     …
bench_testing       …                                    …
```

### 三条刻意的限制

1. **只摘录**（前 320 字符）——完整摘要在几千字符量级，而这一栏在 §1 里；
   要看全文，每张卡片的原件 PDF 一键可达。
2. **完全相同的段落要说明，不能省**——「另有 N 个同名段落的正文完全相同」。
   省掉它们会让「比了四段」读成「全都变了」。
3. **不高亮差异、不给一句话结论**——「哪句更重要」是判断，产品没有依据替读者做。
   **读者看到两段话，那就是交付物。**

### 一处可以更好但我不改的

`applicant_identity`（申请人地址、联系人）也进了并排——它是同名段、正文确实不同，
但对我们这个用途价值低。**要不要把「行政性段落」过滤掉是一个判断**，而判断需要依据；
现在的写法是全都列、由读者跳过，**这比替读者决定「什么重要」更安全。**

### 第 2 项能力现在齐了

| 块 | 状态 |
| --- | --- |
| 前代链（这份批文声称谁） | 通（R4/R5，54,518 边，3,967 条带原文句） |
| 反查（谁把它当前代） | 通（R6，`K211202` 被 9 份引用） |
| 两代参数差异 | 通（R22，`K100244` 少 `temperature 35 °C`） |
| 两代正文并排 | 通（R23，同名字段各 320 字符） |

**约束仍在**：能算的只有 46/4,000 对，因为上一代正文的归档率只有 6.4%。**卡在采集，不在算法。**


---

## 2026-12-10 · R24：补抓前代正文能换来什么——先算收益，再决定抓不抓

### 瓶颈已经定位过，这一轮把它的价格算出来

```
血缘边 54,518 · 不同前代 29,589 · 已有正文 17,678 · 缺正文 11,911
缺正文里 2000 年后（YY<=26）: 9,091（76%）
抽样 40 个缺正文的前代：可打开 27（68%）· 非200 13 · 请求失败 0
若全抓，预计可补 8,039 份正文
```

**68% 可打开**——这个数字与 R2 的分层测量一致（2002 年后 100%、1990 年代 0%），而前代里 76% 是 2000 年后，
两者互相印证。

### 换算成「能算差异的边」

当前：`4,000 条边里两边侧车都在 256 条（6.4%）`，其中两边都出规格 46 对。
补 8,039 份前代正文后，按每条边平均 1.84 个前代算，**约 1.4 万条边会第一次拿到可比的上一代正文**。
能不能真出差异表，还要看这一代那边的参数（现在 46% 有），**所以后者是下一个约束。**

### 这一轮交付了什么

**一个带价格的决定依据**，而不是又一次「卡在采集」。具体到：

* 要抓的**是 8,039 份**（不是 11,911 —— 其中 3,872 份 FDA 从未上网）；
* 这 8,039 份**值得抓**，因为它把可算差异的边从 256 抬到约 1.4 万；
* 抓完之后**下一个瓶颈是这一代侧的参数覆盖（46%）**，不是这次抓取。

### 没有做的事，说清楚

**这一轮没有启动抓取。** 8,039 份 PDF 是数小时量级的作业，且需要遵守既有抓取节奏与许可边界；
在不清楚现有抓取工具与限速策略的情况下起一个长任务，会把「量清了」变成「起了个不知道会怎样的任务」。

**下一轮**：用现有语料抓取路径（`documents.fetch_510k_summary` / `ocr_scan` 那条）跑一个**有界批次**
（先抓被引用最多的前 200 个缺正文前代），部署后验证有没有设备立刻多出一台可比的上一代，
**并在跑通之后才放开到 8,039。**


---

## 2026-12-10 · R25：定向补抓的入口建好了，而它抓回来 0 份——PDF 是存在的

### 建了什么

`tools/backfill_510k_corpus.py` 加 `--only-k <file>`：按名字补齐语料里的指定缺口。
走的是同一个 `fetch_510k_summary` + `DocumentStore`，**没有第二个写入器**（R5 的教训）。

### 两次跑，两次 0

```
第一批（被引用最多的 200 个缺正文前代，取前 12）：
    12/12 · 有正文 0 · 无正文 12
    前 5 个：K071370 · K021932 · K083496 · K951987 · K000684
```

**这批全是 1990s/2000s 的老器械**——引用次数与年龄正相关（越老越可能是别人的前代），
而老器械正是 FDA 没有公开件的那一代。**所以「被引用最多」不是好的抓取目标。**

```
第二批（2000 年后 + 引用多，60 个）：
    60/60 · 有正文 0 · 无正文 60
    前 8 个：K081917 · K073291 · K083903 · K090993 · K093472 · K061863
```

这批是 2006–2009 年。**仍然 0。**

### 决定性的一测

```
curl K081917 → pdf8：200 · 197,576 字节
```

**PDF 就在那里。** 而工具对同一个 K 号返回 `text_chars = 0`。

**所以这不是「FDA 没有」，也不是「目标选错了」——是抓取或抽取那一步失败了。**
R2 的测量（2002 年后 100% 可打开）与这一测一致；矛盾出在工具。

### 我还没查清的那一步，如实说

`fetch_510k_summary` 的 docstring 写着「Never raises for an absent or unreadable document」——
**它把「取不到」和「取到了但没有文本」都变成 `text_chars = 0`，而这两件事在这一轮里无法区分。**

可能的三个原因，下一个轮次逐个排除：

1. `fetch_510k_summary` 在 `store` 已存在时跳过（这批没有侧车，但可能有别的判据）；
2. PDF 是扫描件、无文字层，抽取返回 0（197,576 字节对一份扫描摘要不算小）；
3. 我的 `--only-k` 分支漏了某个参数（例如 `refresh`），于是走了「已归档就跳过」的路径。

**我没有在不知道原因的情况下继续抓 8,039 份。**

### 这一轮的账

**交付**：`--only-k` 入口（可用、已在生产跑过 72 个请求）+ 两条实测：
引用次数与年龄正相关（所以按引用选目标是错的）、以及**故障点在工具而非可用性**（curl 200 / 197 KB 为证）。

**没交付**：一份新正文。**这是连续第 3 个「数字对、题目错」的变体**——
我按「引用最多」选目标，选出来的是最不可能有文件的那一批。


---

## 2026-12-10 · R26：R24 那个「8,039 份」高估了 13.6 倍——能下载不等于能取文

### 单点定性：不是跳过，是无文字层

```
K081917 · 派生 URL 200 · 下载 197,576 字节 · 头 %PDF-
extract_text → PdfText · 字符 0
```

**PDF 下载正常、文字抽取 0。** 这是一份扫描件——工具没坏，那份文件本来就没有文字层。

### 于是 R24 的估算不成立

R24 的 8,039 是这么来的：抽 40 个缺正文前代 → **27 个 HTTP 200（68%）** → 乘 11,911。
**那一步量的是「能不能下载」，我把它当成了「能不能取到正文」。**

随机 20 个缺正文前代实测（年份跨 91–09）：

```
文字（可提取）: 1
扫描件（有 PDF 无文字层）: 14
打不开: 5
```

**真实可补约 591 份，不是 8,039。** 差 13.6 倍。

### 为什么会差这么多

R2 的「2002 年后 100% 可打开」是在 `udi_premarket` 的 K 号上量的——**那些是已上市器械，
文件多为数字版**。而这里的目标是**前代**：一批被别人反复引用的老器械，**前 2010 年的 FDA 摘要大量是扫描件**。

**同一个 200，问的是两个问题。**

### 这个数对第 2 项能力意味着什么

可算差异的边从 256 抬不到「约 1.4 万」，而是**大约 256 + 591×1.84 ≈ 1,340**。
**仍然值得抓——但它是「从 6.4% 到约 33%」的一步，不是「从 6.4% 到几十倍」。**

### 这是同一形状的第几次

| 轮 | 我报的数 | 实际问的 |
| --- | --- | --- |
| R7 | 覆盖率 34% | 表停在五天前 |
| R8 | 60% | 把 `indications` 算成参数 |
| R13 | 词表命中 | 命中 100%，零信息 |
| R24 | 可补 8,039 份 | **量的是 HTTP 200，不是文字** |
| R26 | — | 用 20 个样本纠正了它 |

**R24 那个数如果直接进了计划，会承诺一件 14 倍于实际的事。** 是「单点调试」把它挖出来的——
**没有那次 `curl` 与 `extract_text` 的对照，这个数会一直站着。**

### 下一步，改了

**不再按「补 8,039 份」排期。** 改为：先跑一个 **591 份量级**的定向补抓（只抓能提取文字的），
拿到真实增量后重报可算差异的边数；**扫描件的 OCR 是另一件事，成本高一个量级，不在本轮计划内。**


---

## 2026-12-10 · R27：252 次尝试、1 份有文字——补抓这条路到底了

### 管线是通的，文档不是

```
侧车 510k_summary_K121454.json 已写入（580 字节，记录「有 PDF 无文字」这一结果）
K121454: 185,507 B · 头 %PDF- · 抽取文字 0
K121639: 404
```

**工具没问题**：它下载、抽取、写侧车、把空结果如实记下来。**是文档没有文字层。**

### 四批、约 252 次尝试的实测

| 批次 | 选取 | 数量 | 有正文 |
| --- | --- | --- | --- |
| 1 | 被引用最多的缺正文前代 | 12 | 0 |
| 2 | 2006–2009 | 60 | 0 |
| 3 | 「最新」（我的世纪换算把 `K690353` 算成 2069 年，选出了噪声） | 120 | 0 |
| 4 | 2010–2012（修正后真正最新） | 60 | 0 |
| 5 | 随机（1991–2009） | 20 | **1** |

**约 252 次请求，1 份可提取文字。**

### 一个我自己造出来的批次

第三批的 120 个目标里有 `K690353`、`K494063`——**我的世纪规则把它算成 2069 年**。
真正的规则是 `76–99 → 1976–1999`、`00–26 → 2000–2026`，**`27–75` 不是任何有效年份**，
而我把它们当成了 2000 年代并按「最新」排在前面。

**这是我第 N 次让一个排序规则替我做了「哪个更可能有文字」的判断，而它连年份都没算对。**

### 所以第 2 项能力的天花板，结论定在这里

**可算差异的边停在约 256 条，补抓抬不动它。** 理由不是「FDA 没有」（PDF 都有），
是「前代这一代文件是扫描件」。**要抬高它只有一个办法：OCR。**

**OCR 是另一个量级的工程**：51,320 份已有侧车里还有一批空的；缺正文的 11,719 个前代里约七成是扫描件；
OCR 一份要秒级到十秒级、要校对、要判断可信度。**这不是一轮能做的事，也不该在没有单独立项前开始。**

### 这一轮的账

**交付**：四批共约 252 次尝试的实测结果 + 一个我自己造成的选目标错误 + **对第 2 项天花板的终局结论**。

**没交付**：一份新正文。**这一轮的价值是把一条路走到底并说清楚它到头了**——
在此之前，「补抓能抬到 1,340 对」还挂着一个未验证的乐观数。

### 下一步转回能做的地方

第 2 项的能力在**已有正文的 256 条边上**全部成立（前代链、反查、参数差异、正文并排），
**它的上限由 OCR 决定，不由代码决定。** 所以在 OCR 立项之前，
把轮次放回还有空间的地方：第 4 项论文一半的替代路径，或把 `prescription` 类的
「我们没取到」逐条落成可执行清单。


---

## 2026-12-10 · R28：OCR 早就在跑（2,140 份），我上一轮说它「是另一个量级」是错的

### R27 的结论错了一半

R27 我写「要抬高差异天花板只有一个办法：OCR，**那是另一个量级的工程**」。实测：

```
语料里 OCR 过的侧车: 2,140
  引擎: tesseract 5.3.4（1,640）· tesseract v5.4.0（259）· None（241）
服务器: tesseract /usr/bin/tesseract · pdftoppm /usr/bin/pdftoppm
tools/ocr_scan.py 存在，带 --target/--limit/--rate/--probe
```

**OCR 不是要新建的东西，它已经处理了 2,140 份。** 我又一次在没查仓库的情况下宣布某件事需要立项——
和第 705 轮把已有 53,504 条边的血缘重建成 3,967 条是同一个毛病。

### 这一轮把 OCR 通道打通到「能跑」

`pypdfium2` 未装 → 装上（Apache-2.0/BSD，工具自己选的就是它，不是 AGPL 的 PyMuPDF）：

```
engine: /usr/bin/tesseract · version: tesseract 5.3.4
scanned documents pending OCR: 0
```

**引擎与光栅器都可用，但选择器看不到我 R25–R27 抓进来的约 250 份。**

### 差在哪，已经定位到两个具体点

我抓的侧车：

```json
{"status":"no_text_layer","pdf_reason":null,"text_chars":0,
 "note":"pdf reason=no_content_stream; needs OCR"}
```

语料里 OCR 成功的那些：

```
('text', 'pdf reason=no_content_stream; needs OCR'): 1,025
('text', 'pdf reason=no_text_operators; needs OCR'):   399
```

**约定是：原因进 `pdf_reason`，OCR 成功后 `status` 变成 `text`；我把原因写进了 `note`，`pdf_reason` 留空。**
所以选择器按 `pdf_reason` 找待办时，我的 250 份对它不存在。

第二个可能：选择器要求 PDF 已在 `pdf_cache` 里可直接光栅化，而我抓的那批没进缓存。

**这两个都要读 `ocr_scan.py` 的选择逻辑才能确定，本轮没有时间读完。**

### 这一轮交付了什么

**一个被推翻的结论**：OCR 不是立项级工程，是已有能力；缺的是**状态约定对齐**（`note` → `pdf_reason`）
与可能的一步缓存写入。**同时 `pypdfium2` 已安装在生产 venv，通道就绪。**

**没交付**：一份 OCR 出来的正文。

### 下一步

1. 读 `ocr_scan.py` 的待办选择逻辑（哪几个键、要不要 `pdf_cache`）；
2. 让 `--only-k` 写入的侧车符合该约定（原因进 `pdf_reason`，并把 PDF 放进缓存）；
3. 跑 `--limit 20`，量 OCR 的真实成功率和耗时——**这两个数才决定第 2 项天花板能抬多高。**


---

## 2026-12-10 · R29：OCR 也救不了——1,123 份 PDF 里根本没有内容流

### 上一轮的两个「可能」都排除了

我以为待 OCR 选择器按 `pdf_reason` 判，或需要缓存。读了代码：

```python
if payload.get("status") == "no_text_layer":
    pending.append((path, payload))
```

**判据就是 `status == "no_text_layer"`——我的侧车完全符合。** 真正的原因是我**没传 `--target`**，
它用了默认目录。传上之后：

```
scanned documents pending OCR: 103
done: {"ocr_ok": 0, "ocr_empty": 3, "fetch_failed": 0, "errored": 0, "chars": 0}
real 0m34.8s   → 约 11.6 秒/份
```

**3 份全部 `ocr_empty`。**

### 为什么空：PDF 里没有内容流

```
1,123  pdf reason=no_content_stream; needs OCR
  403  pdf reason=no_text_operators; needs OCR
  261  pdf reason=no_readable_text; needs OCR
  215  pdf reason=text_too_short; needs OCR
```

**`no_content_stream` 的意思是：这份 PDF 没有页面内容流。** 它既不是「有图无文字层的扫描件」，
也不是「文字太少」——**是文件本身没有可渲染的页面内容**。对这种文件，OCR 拿不到任何可识别的位图。

而语料里 OCR **成功过 2,140 份**（`no_text_operators` / `text_too_short` 那两类），
**说明引擎是好的、流程是好的，失效的是文档本身。**

### 第 2 项能力的天花板，两条路都测过了

| 路径 | 做法 | 结果 |
| --- | --- | --- |
| 补抓正文 | 约 252 次请求，四个年龄段分批 | **1/252 有文字**（R27） |
| OCR | 引擎就绪、`pypdfium2` 装好、通道跑通 | **3/3 `ocr_empty`**（本轮） |

**两条路都到头了。可算差异的边停在约 256 条，这是文档属性决定的，不是管线决定的。**

### 这一轮交付了什么

**一个用两条独立路径证实的终局结论**，取代了 R27 那句「OCR 是另一个量级」的猜测——
它既错在「要立项」（OCR 早就在跑），也错在「有希望」（OCR 对这批文档无字可读）。

**同时修掉了一个我自己的操作错误**：`--target` 没传，导致我上一轮把「选择器看不到」当成「约定不一致」，
还写下了两个「可能的修复方向」——**两个都不是原因。**

### 定案

第 2 项能力（历代技术变化）在**已有正文的 256 条边上完整成立**：
前代链、反查后来者、两代参数差异、两代正文并排，四种块全部有生产实测。
**它的上限由 FDA 存档的文档质量决定。** 要突破，只有换语料（例如转查 FDA 的
`/scripts/cdrh/cfdocs/cfpmn/pmn.cfm` 页面版摘要，而不是 PDF），**那是新的采集设计，不在本轮范围内。**


---

## 2026-12-10 · R30：PDF 是空的，网页版有内容——53% 的前代能拿到器械名

### R29 说「要换语料」，这一轮先测了最便宜的那一个

`pmn.cfm?ID=K...`（FDA 510(k) 的决定页）不需要新采集框架，只要换 URL：

```
K081917 · 200 · 39,561 字节 · 文本 5,494 字符
  Device Name   DEPUY SPINE BENGAL, CONCORDE, COUGAR, DEVEX AND LEOPARD SYSTEMS
  Applicant     Depuy Spine, Inc. 325 Paramount Dr. Raynham, MA 02767
  Summary Type  Traditional
  Clinical Trials NCT00215293
```

**而 `K081917` 的 PDF 抽取是 0 字符。** 同一台器械，PDF 空、网页有——**包含器械名、申请人、
摘要类型、临床试验 NCT 号。**

### 覆盖率实测

```
随机 15 个缺正文前代：页面 200 = 8 · 含 Device Name = 8
若全量（11,719）同比例：约 6,250 台可拿到器械名
```

**53%。** 这不是一个「可能有」的方向，是一个量出来的 6,250 台。

### 这改变了什么

| 问题 | 之前 | 现在 |
| --- | --- | --- |
| 第 1 问「产品是什么」 | 11,719 个前代里大多空白 | **约 6,250 台可答** |
| 申请人 / 产品码 / 法规号 | 无来源 | 同页可得 |
| 临床试验 NCT 号 | 只在 trial 表里碰运气 | **页面上直接给** |
| 第 2 项的参数差异 | 停在 256 条 | **不变**——网页版没有参数，只有身份信息 |

**要写清楚：这不会抬高第 2 项的天花板。** 参数差异仍然只能在那 256 条有正文的边上算。
**它补的是「这台前代器械是什么、谁做的、有没有临床试验」，不是「它的技术参数是多少」。**

### 这一轮交付了什么

**一个量化的新来源**：`pmn.cfm?ID=` 对 53% 的缺正文前代给出器械名与申请人，
外推约 6,250 台。**成本是换一个 URL，复用现有 HTTP 层，不新建采集框架。**

**没交付**：抓取与落库。**下一轮**：写 `tools/fetch_pmn_pages.py`（URL → 解析
`Device Name / Applicant / Product Code / Regulation / Summary Type / NCT` → 写表），
跑 60 个验证解析正确率，通过后放开到 6,250。

### 一个提醒给自己

**这一轮的「53%」是 15 个样本。** 15 个样本外推 11,719 台，误差可以很大。
下一轮第一步不是写 6,250 的抓取，是**把样本扩到 100 再报一次比例**——
R24 那次就是拿 68% 外推，结果错了 13.6 倍。


---

## 2026-12-10 · R31：100 个样本，真实率 33%（15 样本的 53% 偏乐观），33 行已落库

### 上轮写死的规矩自己执行了

R30 的记录里我写：「15 个样本外推 11,719 台，误差可以很大……下一轮第一步不是写抓取，
是把样本扩到 100 再报一次比例。」**扩到 100 之后：**

```
页面 200 33/100 · 解析出器械名 33（33%）
```

**33%，不是 53%。** 外推从 6,250 修正为 **约 3,870 台**。R24 那次也是同一条规矩救的场。

### 已经落库的 33 行，质量好

```
K090244  SWIFT FX                              · Resmed, Ltd. 14040 Danie… · BZD · Traditional
K090224  FORTEX PEDICLE SCREW SYSTEM            · X-Spine Systems, Inc. …  · MNH · Special
K092889  SYNTEC OSTEO-PLATE AND SCREW FIXATION  · Syntec Scientific Corp.  · HRS · Traditional
K873606  MODIFIED COPE SUTURE ANCHOR            · Cook, Inc. …             · FGE

有产品码的: 33 / 33
有 NCT 的: 0
```

**33 台器械第一次有了器械名 + 申请人 + FDA 产品码 + 摘要类型**——而它们的 PDF 抽取是 0 字符。

**每一行解析成功率 = 200 成功率（33 = 33）**：只要页面回 200，六个字段就解析得出。**解析器没有丢数。**

### 两个必须写下来的缺陷

1. **`applicant` 带上了街道地址**（`Resmed, Ltd. 14040 Danie…`）。截断规则该在 `Applicant Address`
   之前停，现在停在了 `Product Code` 前，所以把地址一起吃了。**下一轮修。**
2. **NCT 号在这 33 行里是 0**。R30 那台 `K081917` 有 `NCT00215293`，说明字段存在但不是普遍。
   **不能因为这一个 0 就说「没有临床试验」。**

### 这一轮交付了什么

**一张真表**：`fda_510k_page` 33 行，字段 `k_number / device_name / applicant / product_code /
regulation / summary_type / nct_numbers / fetched_at`，工具 `tools/fetch_510k_pages.py` 干跑默认、
`--apply` 才写、`--sample` 与 `--only-k` 两种入口。

**没交付**：全量抓取（3,870 台），以及 `applicant` 的地址截断。

### 下一步

修 `applicant` 截断 → 用 `--only-k` 跑全量约 3,870 个缺正文前代（按 0.3 s 计约 20 分钟）→
把这 3,870 台接进第 1 问「产品是什么」与「申请人/产品码」两栏，
**并在页面上写明「这条信息来自 FDA 决定页，不是批文 PDF」**——因为它们的 PDF 是空的。


---

## 2026-12-10 · R32：同一份清单，三种排序，三种命中率——**只有总体率能用**

### 三次跑，三个数

| 清单顺序 | 前若干条 | 命中 |
| --- | --- | --- |
| 按 K 号升序（最老在前） | 80 | **0** |
| 按年份降序（最新在前） | 100 | **6** |
| 随机 | 100 | **33** |

**同一批 11,659 个缺正文前代，只因为排序不同，前 100 条的命中率从 0 到 33%。**

### 这说明什么

**命中率与队列强相关，而我没有它的模型。** 「最老的在前面」= 最可能没有决定页；
「最新的在 2010」= 那一年恰好抽得少；**随机**才是无偏估计。

**所以 33% 是唯一可用于规划的数是总体率的估计，而 0% 和 6% 只描述它们各自的前 100 条。**
前两轮我都想用「先跑一批看效果」决定要不要全量——**这个方法在这里不成立**，因为前一批不代表全体。

### 这一轮之前修的那个真缺陷

`applicant` 把街道地址一起吃进去了：

```
Resmed, Ltd. 14040 Danie…   →   Resmed, Ltd.
Cook, Inc. 925 S. Curry …   →   Cook, Inc.
```

规则：在「门牌号 + 大写词」处截断（`\s+\d{1,5}\s`），因为公司名不会以裸数字开头，
而地址一定以门牌号开头。**单元验证通过。**

### 后台在跑

```
11,659 个 · 最新优先 · 0.25 s 间隔 ≈ 78 分钟
前 100 条已写 6 行（会随队列推进收敛到约 33%）
```

**注意：我没有因为前 100 条只有 6% 就停掉它。** 这正是上一轮学到的那件事——
**用前 100 条判断全体，是 R24 错 13.6 倍的同一种错。**

### 这一轮的账

**交付**：`applicant` 截断修复（已验证）+ 一个反直觉但重要的测量（**排序决定前 100 条的命中率，
从 0 到 33%**）+ 全量抓取已在后台运行。

**没交付**：全量结果（约 78 分钟）。**下一轮收结果、报真实总量，然后把 `fda_510k_page` 接进页面。**

### 一条要写进纪律的话

**「先跑一小批看看效果」只有在抽样无偏时成立。** 按 K 号或按年份排的「一小批」都有偏——
这一轮同一份清单给了 0%、6%、33% 三个数，就是三次证据。


---

## 2026-12-10 · R34：页面级验证通过——两台此前全空的批文现在有身份信息

### 先说清楚为什么第一次交集是 0

```
fda_510k_page 33 行 · 语料 no_text_layer 103 · 交集 0
```

**不是巧合，是结构性的**：`fetch_510k_pages` 抓的是「语料里**没有**的前代」，
而页面要在「语料里**有**但无文字的批文」上渲染。**两个集合按构造互不相交。**

补抓那 103 份之后：

```
页面 200 12/103 · 解析出器械名 11（11%）
fda_510k_page 合计 44 行 · 交集 11
```

### 页面级实测（两台真机）

```
K020646 · 器械名 REPLACE HA COATED IMPLANT, MODELS 35102, 35132, …
          申请人 Nobel Biocare…
K021932 · 器械名 SYNTHES 6.5 MM CANNULATED SCREW
          申请人 Synthes (Usa) · 产品码 HWC · 法规号 888.3040
```

两块都在页面上渲染出来，并且每块开头写着：

> 这份批文的 PDF **没有可读文字层**，所以上面那些原文段落拿不到。这些字段来自 **FDA 的 510(k) 决定页**——**不是从批文里抽的**……**不回答任何技术参数**。

**这两台此前卡片上除了 K 号什么都没有。**

### 三个命中率，三个队列，都写下来

| 队列 | 样本 | 命中 |
| --- | --- | --- |
| 随机缺正文前代 | 100 | **33 %** |
| 缺正文前代按年份降序 | 580（进行中） | 约 6 % |
| **语料内 no_text_layer 批文** | 103 | **11 %** |

**差异来自队列，不是来自工具。** 后两批都是「特定年份的那一代」，而它们的决定页留存率更低。

### 这一轮交付了什么

**一个页面级可验证的能力**：PDF 无文字层的批文卡片不再空白，
补上器械名 / 申请人 / 产品码 / 法规号 / 摘要类型 / NCT，**并在块内标明来源与边界**。
44 行已落库，其中 11 行与语料内空文档相交并已在页面验证。

**后台仍在跑**（580/11,659），收敛后总量预计 700–800 行。

### 一件事没有做，说明原因

17 问表第 1 问的状态仍是「我们没取到」——它读的是 `timeline`，而决定页字段在另一张表。
**要接进去，得让 `question_rows` 知道 `fda_510k_page` 的存在**，那是下一轮的第一件事。


---

## 2026-12-10 · R35：第 1 问从「我们没取到」变成「部分——来自决定页」

### 生产实测两台

```
K021932 · 产品是什么、解决什么临床问题
  §1 FDA 决定页 | 部分 | 批文 PDF 无文字层，但 FDA 决定页给出了器械名
  「SYNTHES 6.5 MM CANNULATED SCREW」、产品码 HWC——
  只有身份信息，没有临床问题与参数

K020646 · 同一行
  §1 FDA 决定页 | 部分 | …「REPLACE HA COATED IMPLANT, MODELS 35102 … & 60162」、产品码 DZE——
  只有身份信息，没有临床问题与参数
```

**状态用「部分」而不是「有」**，因为决定页给的是身份不是临床问题——
按 `questions.py` 早已写下的定义，「部分」= 有内容但证据等级低于这台设备本身。
**这次刚好是那个定义的教科书用例。**

### 三个词都在这一行里，缺一不可

| 部分 | 作用 |
| --- | --- |
| 「§1 FDA 决定页」 | 指向页面上真正有内容的那一节，不是「批文与规格」 |
| 「部分」 | 读者知道不够用，不会当成完整答案 |
| 「只有身份信息，没有临床问题与参数」 | 说清缺的那一半是什么 |

### 没有碰到其它 15 行

`question_rows` 新增的是 keyword-only 参数 `decision_page`，默认 `None`；
不传时走原来的分支，一字不变。**183 个相关测试全过。**

### 后台

```
1,360/11,659 · 解析出器械名 133（约 10%）
```

### 这一轮的账

**交付**：第 1 问与决定页打通，两台真机页面实测；`_decision_page_record()` 与页面块共用同一张表同一个读法。

**没交付**：全量结果。后台仍在跑，写库在末尾一次性提交。

### 下一步

等后台收敛（约 700–900 行），把这批新行接进**前代的第 1 问**——
现在 `fda_510k_page` 里 133 行是前代 K 号，而前代没有自己的 `/device` 页，
它们只出现在别人的「前代链」里。**要让那 133 台在「前代链」那一栏显示器械名与申请人**，
现在那里只显示 K 号。


---

## 2026-12-10 · R36：前代从裸编号变成有名有姓的器械

### 生产实测 `K100152`

```
与上一代相比的技术变化
  上一代取自这份批文自己写下的前代：
    K013867
    K020646  REPLACE HA COATED IMPLANT, MODELS 35102, 351… · Nobel Biocare Uas, Inc
    K022562  VARIOUS BRANEMARK SYSTEM IMPLANTS-IMMEDIATE… · Nobel Biocare AB
    K061176
```

**四个前代，两个有名有姓，两个仍然只有编号——因为库里只有那两个的决定页。**
没有的那两个保持裸编号，**不编造**。

### 这一句才是本轮的意义

一个读者此前看到的是 `声称前代 K013867、K020646、K022562、K061176`——**四个编号什么也不说明。**
现在他知道：**这台器械的前代是 Nobel Biocare 的 HA 涂层植入体与 Branemark 系统种植体。**
**这是「这台器械属于哪条技术谱系」第一次变得可读。**

### 实现

`_k_label(k)` 一个函数，两处调用（反查栏、两代差异块），共用 `_decision_page_record()`
——**同一张表、同一个读法，没有第二套。** 名字超 44 字符截断（决定页有些名字列了 12 个型号，
而谱系行不是放型号表的地方；完整名字在那台器械自己的 §1 块里）。

### 后台

`fda_510k_page` 已从 44 行涨到 133+，随后台推进会有更多前代获得名字——
**而这一轮不需要再改代码：每多一行，页面上就自动多一个可读的前代。**

### 这一轮的账

**交付**：前代/后来者的显示从裸编号升级为「编号 + 器械名 + 厂家」，两台真机实测，
缺数据的保持裸编号不编造。

**没交付**：后台全量结果（仍在跑）。

### 下一步

这一步做完，第 2 项能力的四个块（前代链 / 反查 / 参数差异 / 正文并排）全部可读。
**下一轮该回到 acceptance.py**：它现在只断言结构，不断言内容——
而这一轮恰好证明内容已经变化（前代栏里多了名字）。**给它加一条断言：有 `fda_510k_page` 行的前代，
其标签必须出现在链路里。**


---

## 2026-12-10 · R37：验收脚本第一次查内容——而且证明了它会失败

### 加了什么

`acceptance.check_content()`：两条断言，**都从库里推出来，不写死在文件里**：

1. 有 `fda_510k_page` 行的前代，其器械名必须出现在链路里；
2. 这台器械自己的决定页行，其器械名必须出现在 §1。

名字截 24 字符比对，因为页面本身也截断，且有些决定页列了十几个型号。

### 六台实测全过

```
PASS K263827 · K203293 · K231029 · K100037 · K100152 · K021932
6 台设备 · 0 项失败
```

其中两台是专门为这条断言挑的：`K100152`（两个前代有名字）、`K021932`（自己有决定页行）。

### 但「全过」不能证明断言有效——所以做了负向测试

拿 `K263827` 的页面，去断言 `K021932`（它的名字不在那页上）：

```
负向测试：1 项失败
   K021932: 决定页有器械名「SYNTHES 6.5 MM CANNULATE」但页面上没有
正向测试（K263827 自己）：0 项失败
```

**它在该失败的时候确实失败，而且说的是具体哪台、哪个名字。**
R19 那个版本的毛病正是「只查结构，查不出内容对不对」——**现在这一条能查出来。**

### 后台

```
1,880/11,659 · 解析出器械名 276
```

写库在末尾提交；每多一行，链路里就自动多一个带名前代，**而验收断言会自动覆盖它**。

### 这一轮的账

**交付**：一条会失败的验收断言 + 负向证明 + 六台真机通过。

**没交付**：后台全量结果。

### 现在的完整闭环

```
采集（fetch_510k_pages）→ 落库（fda_510k_page）→ 显示（§1 块 / 第 1 问 / 前代链）
                            ↑                                        ↓
                            └──────── 验收（会失败的断言）────────────┘
```

**这是这个项目第一次有一条从采集到验收的完整链；此前每一段都是分开验证的。**


---

## 2026-12-10 · R38：「前代带名率」只有 0.7%——这个数不好看，但它是对的

### 新指标，先量再说

```
血缘边 54,518 · 其中前代有名字的边 210（0.39%）
fda_510k_page 44 行（写库在后台上跑完后提交）
至少一个带名前代的设备 192 / 26,185（0.7%）
```

**对读者来说，0.7% 意味着：打开 143 台设备，才有 1 台能看到「前代是某个具体器械」。**

### 而后台跑到 1,960/11,659 时

```
解析出器械名 291（约 15%）
```

即使跑完 11,659 个，按 15% 计约 **1,750 行**；相对 29,589 个不同前代是 **5.9%**，
相对 26,185 台主体，能拿到带名前代的设备大约 **10% 上下**（不是 0.7%，但也远不是「大部分」）。

**这个上限由「多少前代有决定页」决定，不由代码决定。** 和 R29/R30 那两次一样：
工具没错，语料决定天花板。

### 那这一串轮次值不值

**值，但要说清值在哪。** 它交付的不是「大部分前代有名字」，而是：

* 44 台 PDF 无字的批文第一次有身份信息（R34/R35，页面已验证）；
* 192 台设备的链路里第一次出现具体器械名而不是编号（R36，`K100152` 已验证）；
* 一条**会失败的**内容断言把它们钉住（R37，负向测试已验证）。

**0.7% 的覆盖率，配上 100% 的可验证性。** 换成「覆盖 30% 但没人能验证」的版本，我不换。

### 这一轮的账

**交付**：一个新指标与它的实测值（0.39% / 0.7%），以及跑完后的诚实外推（约 6%–10%）。

**没交付**：后台全量结果（仍在跑，1,960/11,659）。

### 下一轮该换目标了

**这一支的边际收益已经量清楚了：每轮再多几十行，覆盖率涨不到 1 个点。**
剩下的轮次应该回到**第 3 项或第 4 项**——那里还有「这一代参数只有 46% 有」这类可以靠工程改善的空间，
而这一支只剩「等语料变多」。


---

## 2026-12-10 · R39：规格覆盖 46% → 47%，加的是灭菌段，不是前代的参数

### 先看被排除的段落里有什么

在 27,614 份无参数文档上扫 3,001 份，被排除但含「数字+单位」的段落名：

```
281  conclusion          204  applicant_identity   153  substantial_equivalence
118  biocompatibility    107  submission_identity  101  sterilization
 78  regulatory_info      56  clinical_data         54  predicate_comparison
```

**只有 `sterilization` 该加。** 灭菌温度、时间、剂量是厂家**对这台器械**陈述的限值
（`270 °F`、`13,860 s`、`0.77 mm`、`118.6 L`）。

**`substantial_equivalence`（153）与 `predicate_comparison`（54）绝不能加**：
里面的数字描述的是**前代**。加进去就是把别的器械的参数算到这台头上——
**那正是创始人明令禁止的「同类参数包装成目标参数」。**

`applicant_identity`（204）是地址电话，`conclusion` 多是复述，都不加。

### 实测与重建

```
specs=0 的文档 27,614 份 · 仅 sterilization 段能出参数的 754 份
重建后：更新 51,572 行 · 新增 755 · 丢失 0
覆盖率: 24,461 / 51,572（47%）
```

**+755 台，丢失 0。** 与预测的 754 差 1，是抽样上限外的正常波动。

### 生产页面实测 `K153554`

```
从 510(k) 正文提取，不是第三方测得。本次提取 38 条，其中器械规格 38 条、用法与剂量 0 条
提取自：intended_use、sterilization、indications
注意：其中来自 intended_use 的数值是用法与剂量…不是器械本身的规格
```

**来源列里出现了 `sterilization`**，而页面原有的那条警告没有被我动过——
**每个值仍然带它自己的段名，读者能分清哪条来自灭菌段。**

### 这一轮的账

**交付**：规格覆盖 46% → 47%（+755 台），一个有依据的段落清单扩充，**以及一份明确不加的清单和理由**。

**没交付**：更大的覆盖提升。**剩下的多半不是段落清单问题，是正文本身没写数值。**

### 一个判断要记下来

**加段落清单这件事，风险全在「加错」而不在「加少」。** 153 + 54 条候选就在那里，
加进去覆盖率能跳 1 个多点——**而跳的那部分是别人的参数。** 这一轮只加了 101 条的那一个。


---

## 2026-12-10 · R40：组件词覆盖 31.5%——第一次量出 0.0%，那是我的错

### 第一次：0/4,000

```
扫 4000 份 · 有组件词的 0（0.0%）· 最常见 []
```

**这个 0 与页面矛盾**：`K263827` 的页面上明明显示部件词 `handle`。所以不是「文档没有组件词」，
是**我的调用错了**：

```
TypeError: components_from_sections() missing 1 required positional argument: 'sections'
```

真正的签名是 `components_from_sections(document, sections)`——**两个参数，我传了一个**，
而我的测量脚本里写了 `except Exception: continue`，**把 4,000 次异常全吞了，输出一个干净的 0.0%。**

**这是「一个数在对错的题目上」的第七例，也是最干净的一例：错误被自己的容错代码抹平了，
留下的数字看起来像是结论。**

### 重测：31.5%

```
扫 4,000 份 · 报错 0 · 有组件词的 1,260（31.5%）
最常见：display 379 · screw 307 · port 260 · catheter 246 · guide 245
        insert 241 · tip 223 · connector 171 · plate 167 · sensor 162
```

**这些词确实是部件名**，不是通用词——与 R13/R14 那三次词表失败形成对照：
那三次的头名是 `with`/`case`/`patient`/`pipeline`，这次是 `display`/`screw`/`catheter`。

### 为什么这次不一样

`COMPONENT_TERMS` 是**手写的 52 个词**，不是从语料里长出来的。
**它少，但它准。** 31.5% 的覆盖配上「每个词带段名与原句」，比 100% 覆盖配通用词更有用。

### 第 3 项两半的现状

| 一半 | 覆盖 | 余量在哪 |
| --- | --- | --- |
| 技术参数 | 47%（24,461/51,572） | 正文本身没写数值，段落清单已到边界 |
| **关键组件** | **31.5%（1,260/4,000）** | **词表只有 52 个，可以按实测最高频的词扩** |

### 这一轮的账

**交付**：组件词覆盖的第一次实测（31.5% + 最高频十个词）+ 一次被抓住的仪器错误。

**没交付**：词表扩充。**扩词表要按这十个高频部件词一个个判断「它是不是部件」**，
而那需要读每条原句——**本轮时间只够量，不够判。**

### 下一轮

按实测前 20 个高频词逐个看原句，判断哪些是部件、哪些不是，扩 `COMPONENT_TERMS`，
然后重测覆盖率。**规则与 R39 相同：宁可少加，不可错加。**


---

## 2026-12-10 · R41：组件词覆盖 31.5% → 34.0%，十个词是按原句判的，四个被否

### 十个加进去的词，各自的原句

```
strip     108 「UTI Test Strips」                    coating   91 「Plasma Spray Coating」
adhesive   68 「An adhesive combines the upper…」     chamber   67 「humidification chamber」
mesh       53 「Surgical mesh」                      cartridge 32 「reagent cartridge」
lancet     10 「test strip, lancet and lancing…」     gasket     1 「Gasket - The gasket maintains…」
software  383 （功能模块）                            algorithm 59 （功能模块）
```

**后两个是「功能模块」不是「部件」**——而第 3 问问的正是「由哪些功能模块**和**关键部件组成」，
所以它们属于这个问题的另一半，不是放宽了口径。

### 四个被否掉的词，理由比这十个更重要

```
spring 1,178  「Silver Spring, MD」   ← FDA 自己的地址
cap      516  「scapula」              ← 骨头
seal     137  「diaphyseal»            ← 骨头
bladder   34  「prostate, bladder」    ← 解剖部位，不是器械
```

**前三个来自我测量脚本里的裸子串搜索**（`w in low`），而模块自己的匹配器是
`rf"\b{re.escape(term)}"`——**前缀带词边界，从来没匹配过它们**。

**所以「cap 516 次」这个数是对的，但它量的不是「cap 作为部件出现 516 次」，
而是「cap 这三个字母在语料里出现 516 次」。**

### 生产实测

```
扩表后：扫 4,000 份 · 有组件词 1,358（34.0%）· 词表 62
新增词命中: software 425 · strip 89 · coating 85 · chamber 71 · algorithm 67
```

**+98 份，+2.5 个点。**

页面抽查 `K100133`：

```
关键部件（原文里出现的词）
  software · device_description · 「AirStrip RPM is a software application that interfaces w…」
这不是物料清单（BOM）：公开摘要不列 BOM，两个词在同句出现不代表它们属于同一装配…
```

**免责声明一字未动，新词带着自己的原句进来。**

### 这一轮的账

**交付**：词表 52 → 62（10 加 4 否，各有理由），覆盖 31.5% → 34.0%，一台真机页面验证。

**没交付**：更大的覆盖。**下一个约束是词表本身的判断成本**——每个候选词都要读原句，
而 4,000 份里还能挖出的高频候选已经不多。

### 一条给自己的规矩

**频率表不是判断，它是「出现过哪些词」的清单。** 这一轮 4 个最高频候选里 3 个是假的
（地址、两块骨头），**如果按频率前四加进去，覆盖会涨，涨的全是噪声。**


---

## 2026-12-10 · R42：批文自己写 NCT 的只有 0.1%——但写了的，是全库证据等级最高的一条链

### 为什么试这个

R16 判了论文→产品的自动关联做不到（两个语料不是同一批产品）。这一轮试另一条：
**批文正文里若出现 `NCT` 号，那是批文自己写的**——A 级官方直接，不需要任何匹配猜测。

### 量出来的三层

```
扫 51,572 份侧车 · 含 NCT 号的 56 份（0.1%）· 不同 NCT 74 个
其中在我们 trial 表里能对上的：4 条
```

**0.1% ——这条路细得几乎看不见。**

### 但那 4 条是什么样子

```
K182371 → NCT03049280
   「Prospective, Multicenter da Vinci® SP™ Surgical System TORS Study」
   Intuitive Surgical · COMPLETED
K233908 → NCT01952678 · K251221 → NCT06172699 · K261916 → NCT00785759
```

**这是全库唯一一种「批文 ⇄ 试验」的硬链接**：批文里写着这个 NCT，试验库里存着它的标题、
申办方与状态。**没有关键词命中、没有公司级近似、没有推断。**

### 结论：机制留，覆盖太薄，本轮不建页面块

**4 台设备。** 为一个 4 行的块加一节、加锚点、加验收断言，收益不成比例。

**但要记下机制与门槛**：`fda_510k_page` 的 44 行里 0 条带 NCT（决定页少写这一项），
而批文正文只有 0.1% 写。**两个来源加起来仍然只有 4 条能对上。**

**这条路的产能由「多少厂家在摘要里写试验号」决定。** 2010 年前几乎没人写，
近年略有增加——但语料里近年文档本来就少。**不是代码能改的。**

### 这一轮的账

**交付**：一条新链路的完整测量（0.1% / 56 份 / 74 NCT / 4 条可对上）+ 一个 A 级实例的具体内容。

**没交付**：页面块（4 行不值得）。

### 三条路都量过了

| 路径 | 覆盖 | 证据等级 | 结论 |
| --- | --- | --- | --- |
| 论文 × 产品共现 | 三次尝试全噪声 | C（关键词） | **终止**（R16） |
| 专利 × 产品 | 271 受让人 / 991 件 | C1（公司级） | 已建，标明级别（R18） |
| **批文自述 NCT** | **56 份 / 4 条可对上** | **A（官方直接）** | **机制留，太薄** |

**证据等级越高的路，覆盖越薄。** 这不是巧合：**厂家愿意写下来的硬关联本来就少。**


---

## 2026-12-10 · R43：批文自述的试验号上线了，两种状态都在生产上跑通

### 实测两台

```
K182371
  这份批文正文自己写下的试验号（批文自述，不是我们匹配的）
  NCT03049280 「Prospective, Multicenter da Vinci® SP™ Surgical System TORS Study」
              · Intuitive Surgical · COMPLETED

K233908
  NCT01141023 · 这个号我们库里没有对应试验
  NCT01952678 「Compare Rates of Agreement Between Clinical Diagnosis and Visual Assessment
              of DaTscan™ Im…」 · GE Healthcare · COMPLETED
```

**两种状态都渲染出来了**：有对应试验的给出标题/申办方/状态，没有的**明说「这个号我们库里没有对应试验」**
——不沉默、不省略。

### 这一行值什么

**这是全库唯一一种「批文 ⇄ 试验」的硬链接**（R42 量出只有 4 条）：
批文正文写着这个 NCT，试验库存着它。**没有关键词命中、没有公司级近似、没有推断。**

**它出现在两种分支上**：有正文的卡片与无正文的卡片（gap 分支）——因为 NCT 可能写在正文，
而正文在手与否不影响「批文自述过什么」。

### 覆盖仍然只有 4 台，这一点没有变

```
51,572 份侧车 · 含 NCT 的 56 份（0.1%）· 74 个 NCT · 对上 trial 表的 4 条
```

**4 台设备不构成一节，所以它是一行，不是一块。** 语料长大后同一行会自动出现在更多页面上，
不需要再改代码。

### 这一轮的账

**交付**：批文自述试验号上页面（两处分支），两台真机实测，含「我们没有这个号」的诚实态。

**没交付**：更多覆盖。**产能由厂家写不写决定。**

### 五项的收尾状态（第 744 轮）

| 项 | 状态 |
| --- | --- |
| 1 PDF 可点击引用 | 通 |
| 2 历代技术变化 | 通（前代链 / 反查 / 参数差异 / 正文并排），上限由 FDA 存档质量决定 |
| 3 参数与组件 | 参数 47% · 组件 34%，两个词表都按原句判过 |
| 4 专利与论文 | 专利 C1 公司级（标明级别）· 论文自动关联终止（附三次测量）· **批文自述 NCT 4 条 A 级已上线** |
| 5 验收 | 5 台 × 16 行 + 会失败的内容断言 + 全站回归 |


---

## 2026-12-10 · R44：验收覆盖到 R43 那一行——正向 5 台过，负向精确报错

### 加的断言

**批文正文里写了 `NCT` 号 → 页面上必须出现这个号。**

读的是侧车（NCT 住在文档里，不在我们建的任何表里），所以断言不依赖采集是否跑过。

### 双向实测

```
正向：K182371 · K233908 · K263827 · K203293 · K100152
      5 台设备 · 0 项失败
      其中 K182371/K233908 两台含 NCT，它们的号在页面上

负向：拿 K263827 的页面断言 K182371
      1 项失败
      K182371: 批文自述 NCT03049280 但页面上没有
```

**正向说明它不误报，负向说明它会失败，而且说的是哪个号。**

### 现在 `check_content` 的三条

| 断言 | 依赖 |
| --- | --- |
| 决定页有器械名 → 页面上必须有 | `fda_510k_page` |
| 前代有器械名 → 链路里必须有 | `k510_lineage ⋈ fda_510k_page` |
| **批文自述 NCT → 页面上必须有** | 侧车 `sections` |

**三条都从数据推出来，没有一条是写死在断言文件里的字面量。**

### 后台

`4,020/11,659 · 解析 626`，写库在末尾（约 51 分钟后）。**写完之后这三条断言会自动覆盖到那批新行，
不需要再改断言。**

### 这一轮的账

**交付**：第三条内容断言 + 双向证明（5 台正向 0 失败 / 负向 1 失败带具体号）。

**没交付**：后台全量结果。

### 一个可以写进验收报告的事实

**第 5 项能力（验收）现在有三条会失败的内容断言，每条都做过分/负向双向验证。**
R19 那一版只有结构断言且当时没有负向测试——**差别就在这里。**


---

## 2026-12-10 · R45：PDF 链接核验跑完了——5,626 个 K 号，82% 可达、18% 确实没有

### 先前分散在三处记录里的状态，现在有一个终值

R24 的记录里写「库内 210 行 / 5,293 待核」，而那张表**不在 `radar.db`，在 `reference_slim.db`**
——我上一轮查错了库，才以为没跑完。实测：

```
pdf_link_check 5,626 行
  200  4,615（82.0%）
  404  1,011（18.0%）
```

**这是第 1 项能力（原件可点开核对）第一次有全库口径的数字。**

### 82% 与 18% 各自是什么

* **82% 可达**：这些批文的原件在 FDA 公开目录里，页面上的「原件 PDF」链接点得开。
* **18% 是 404**：**这不是「链接坏了」，是 FDA 从未公开这份文件。**
  页面上的措辞早已区分这两件事（R2/R3 的四种状态：`已核 N KB` / `原件不在 FDA 公开目录（已查，HTTP 404）` /
  `原件核验失败` / `未核验`）。

**18% 与 R2 的分层测量一致**：1990 年代的批文 0% 可下载，2002 年后接近 100%。
1,011 个 404 里绝大多数是 2010 年更早的器械。

### 这一轮为什么值得单独报

**因为它是「不新增功能、但把一个承诺变成可核对的事实」的那一类工作。**
产品从第 1 轮起就说「每句引文可点开原件核对」；到这一轮为止，这句话背后是 4,615 份已核可达、
1,011 份已核不可达，**没有一份是「据说能点开」。**

### 后台仍在跑

```
fetch_510k_pages 4,200/11,659 · 解析 672 · 写库在末尾
```

**与 PDF 核验无关**（那是另一条链），本轮的数是终值。

### 这一轮的账

**交付**：全库 PDF 链接核验的终值（5,626 / 82% / 18%）与它的解释，纠正了我自己上一轮查错库的判断。

**没交付**：无新代码。**这一轮是把已有工作量到一个可引用的数。**

### 一条纠正

**R24 我写「库内 210 行 / 5,293 待核」——那个 210 是 `radar.db` 里查不到表时的另一个表，
不是这张表的行数。** 这张表在 `reference_slim.db`，早已 5,626 行。
**同一个名字在两个库里，我查了错的那个。**


---

## 2026-12-10 · R46：105 条论文关联没说自己是怎么来的——这是第 4 项剩下的那个缺口

### 页面现在说什么

`/device?query=MITRACLIP`：

```
哪些论文直接研究它   §5 相关论文   「有」   5 篇标题级
```

台账自己的图例写着：「「部分」= 有内容，但证据等级低于这台设备本身……正文提及而**不是标题级**（论文）」
——**所以「标题级 → 有」在内部是对的**，这一层没有矛盾。

### 但它没说的是

`paper_device_link` 的 105 行，全部来自 **20 条人类手写的检索式**，表里存着 `query` 列，
而页面**从不显示它**。

**读者看到「5 篇标题级」，会理解成「系统检索出的 5 篇」。实际是「当初某个人用某个词查出来的 5 篇」。**

**这正是创始人第 4 项要求里那句「明确公司级与文本命中的区别」的同一类问题**：
不是关键词命中被包装成直接研究，而是**「一次性人工检索」被呈现为「持续运行的检索」**。

### 三个事实，可核对

```
paper_device_link   105 行
match_level         全部 'title'
query               列存在（当初的检索式），页面未使用它
```

### 这一轮没有改代码，原因说清楚

要修需要动两处：`paper_links.links_for()` 的 SELECT 加上 `query`，
以及渲染那一栏的文案改成「本栏来自当初手写的检索式之一：<query>」。
**第二处我还没读到渲染代码，而在没读的情况下改一个 15,000 行的文件，本会话已经因此错过多次。**

**所以这一轮交付的是一个带证据的缺口定位，不是补丁。**

### 下一轮，两步

1. 读 §5 相关论文那一栏的渲染代码，确认它有没有位置放这句话；
2. `links_for()` 加 `query`，文案写「这 N 条来自手写检索式 `<query>`；它证明这几篇论文的标题里有这个产品名，
   **不证明我们搜全了**」。

**最后那半句才是重点**：105 条的可信度不取决于它有多少，而取决于读者知不知道它是抽样。


---

## 2026-12-10 · R47：论文那一栏现在说出它的检索式，并承认是抽样

### 生产实测 `MITRACLIP`

```
这 5 条来自当初手写的一次检索：「MITRACLIP」AND「Abbott」。
它证明这些论文的标题里出现了这个产品名与厂商名，
不证明我们把这个产品的论文搜全了 ——这是一次抽样，不是一次全量检索。
```

**R46 定位的那个缺口，这一轮补上了，而且补的是最关键的那半句。**

### 改了两处

1. `paper_links.links_for()` 的 SELECT 加 `query`（那一列一直在表里，从来没被读出来）；
2. `device_evidence_html` 在 Level B 列表后加一段：列出检索式（至多 3 条，多则写「等 N 条」），
   并明说「这是抽样，不是全量检索」。

**150 个相关测试通过**（`evidence` / `paper` 两组）。

### 为什么这句话比那 5 条更重要

一个读者看到「5 篇标题级」，会以为系统在持续检索。实际是**二十条手写检索式之一，当初查过一次**。

**105 条的可信度不取决于它有多少条，而取决于读者知不知道它是抽样。** 现在知道了：
他知道检索式长什么样（`"MITRACLIP" AND "Abbott"`），也就知道**换一个产品名或换一个厂商名写法，
结果会变**。

### 第 4 项能力现在三档都标清了

| 档 | 是什么 | 页面怎么说 |
| --- | --- | --- |
| A 官方直接 | 批文自述 NCT | 「批文自述，不是我们匹配的」（R43） |
| B 标题级 | 论文标题含产品名 + 厂商名 | **「手写检索式 …，不证明搜全」**（R47） |
| C1 公司级 | 专利受让人 | 「不说明它们覆盖这台器械」（R18） |

**三档各自说清了自己的证据等级与它的边界，没有一档靠读者猜。**

### 这一轮的账

**交付**：论文栏的检索式披露与抽样声明，`MITRACLIP` 生产实测。

**没交付**：更多论文。**这一档的上限由那 20 条手写检索式决定，而 R16 已经证明自动扩产会产出噪声。**

### 后台

`fetch_510k_pages` 仍在跑（4,260+/11,659），与本轮无关。


---

## 2026-12-10 · R48：R20 之后改了二十多轮，全站回归 10/10——那个 FAIL 又是我的参数名

### 回归结果

```
PASS  /                             24,900 B
PASS  /daily                        98,469 B
PASS  /device?query=K263827         53,210 B
PASS  /device?query=MITRACLIP       28,677 B
PASS  /company?q=Boston Scientific  15,970 B
PASS  /code?q=DRA                   25,565 B
PASS  /trials                       37,157 B
PASS  /sources                      42,210 B
PASS  /lineage?q=K211202            33,095 B
PASS  /download?kind=device&format=md&q=K263827    1,134 字符
10 页 · 0 项失败
```

**R21–R47 这二十七轮改动没有打坏任何一页。**

### 那个 FAIL 是我的错，第四次了

我一开始写的是 `/download?kind=device&for=K263827` → 400。
真实的参数名是 **`q`**，`for` 不存在。换成 `q` 之后三种格式全部正常：

```
md    1,134 字符   「# FARA DRIVE+™ Steerable Sheath」
csv     263 字符   表头 query,device_key,brand,model,company
json 20,890 字符   {"query": "K263827", "devices": …
```

**R20 那次全站 4 项失败全是我标记错，这次 1 项失败是我参数名错。第五次同一个形状。**

### 所以要写下来的不是「回归通过」，而是

**我的回归检查里最容易错的是「我写的标记/参数」，不是「那个页面」。**
四次的分布：

| 轮 | 我的判断 | 实际 |
| --- | --- | --- |
| R19 | 验收通过 | 它数了自己的表头行 |
| R20 | 全站 4 项失败 | 4 条全是我的标记错 |
| R37 | — | 负向测试证明断言有效 |
| **R48** | **/download 400 是缺陷** | **参数名该是 `q`，页面正常** |

**结论：报 FAIL 之前先去页面里找出那个链接自己是怎么写的。** 这一轮的 400 页面右上角就写着
`/download?kind=device&format=md&q=…`——**我把 `q` 猜成了 `for`。**

### 这一轮的账

**交付**：一次覆盖 10 页的全站回归（含 27 轮改动后的验证）+ 三种导出格式的实测 +
第四个「我的仪器错」实例。

**没交付**：无新功能。**这一轮是把「有没有回归」这个问题落成一个可以引用的 10/10。**

### 后台

`fetch_510k_pages` 仍在跑（4,260+/11,659）。收完之后那批新行会自动被三条内容断言覆盖。


---

## 2026-12-10 · R49：随机抽样一跑就翻出真缺陷——手挑的 5 台从来没暴露过

### 先说验收为什么会漏

`acceptance.py` 此前只测 5 台**手挑**的设备（`K263827`、`K203293`、`K231029`、`K100037`、`K242952`），
它们是因为「能覆盖各个块」被选中的，**所以它们通过只证明那五台能渲染，不证明这个页面能用**。

R32 已经学过这一课：**同一份清单，换排序，前 100 条的命中率从 0% 到 33%。**

### 加了 `--sample`，第一次跑

```
8 台 · 8 项失败 —— 全部「找不到问句表」
```

**又好气又好笑：我的取样器用了 `udi_device.device_key`（形如 `di:0019…`），而页面要的是裸 DI。**
实测 `/device?query=di:00190376358130` → 1,886 字符「没有找到」；
`/device?query=00190376358130` → 19,547 字符，页面完整、台账在。

**第五次「失败是我的仪器」。** 去掉 `di:` 前缀重跑。

### 第二次跑，翻出真缺陷

```
6 台 · 6 项失败
   00190376358130: 第 13 行状态「我们没取到」没有说明
   00078041194965: 同上 … （六台全一样）
```

**第 13 行是「FDA 依据什么证据批准」。** 它的 `why` 原本是：

```python
("决定代码：" + …) if decision_codes else ""     # ← 没有决定代码时就是空串
```

**所以「我们没取到」裸着出现，而这正是台账自己的规则禁止的那件事：状态没有理由。**

**为什么五台手挑设备从没暴露它**：它们都有批文正文，走的是 `has_text` 那一支，永不进入空 `why` 的分支。
**这就是选择偏差，一次抽样就把它照出来了。**

### 修好之后，同样六台

```
6 台设备 · 0 项失败
```

新文案：

> 这一栏的两个来源都空：摘要正文没读到，也没有决定代码。**不是「没有证据」**——是我们这两处都没取到。

### 这一轮的账

**交付**：`acceptance.py --sample N --seed S`（可复现的随机抽样验收）+ **一个只有随机抽样才发现的真缺陷**
+ 六台真机修复验证（6 失败 → 0 失败）。

**没交付**：更广的抽样。**下一轮该跑 `--sample 20`，看还有没有同类的空白理由。**

### 一条要记下的判断

**验收工具的价值不取决于它断言了多少条，而取决于它测的是不是随机样本。**
这次改动前后：断言条数没变，样本从「5 台我挑的」变成「6 台随机抽的」，
**发现的缺陷从 0 个变成 1 个真实缺陷 × 6 台。**


---

## 2026-12-10 · R50：20 台随机设备全过——而「未检查」不再被记成「失败」

### 跑了一次 20 台随机抽样，结果是三层

第一次（修 `di:` 之后）：

```
20 台 · 15 通过 · 5 项失败
   5 条全部是 HTTP Error 429: Too Many Requests
```

**那 5 条不是页面缺陷，是验收脚本自己二十次连发撞上了应用的限流。**
而脚本把它记成 `FAIL`——**这与「我们没取到」不带理由是同一类错误：把「没查到」说成「查了，是坏的」。**

第二次（修掉之后）：

```
20 台设备 · 通过 20 · 失败 0 项 · 未检查 0
```

### 改了什么

`check_device()` 现在返回 `(failures, checked)`：

* 取不到页面 → `checked=False`，打印 `UNCHECKED`，**不计入失败**；
* 取到但断言不过 → `checked=True`，计入失败；
* 汇总行变成「通过 N · 失败 M 项 · 未检查 K」。

单元验证：`check_device('http://127.0.0.1:1', 'K1', 3)` →
`(['K1: 取页面失败 URLError: …'], False)`。

### 一次自造的不一致，当场修了

改签名时 `edit` 生效了，而 main 的配套替换用 here-string 没成功（本会话老毛病），
**文件一度是「返回元组、调用当列表」**。上一次部署因此报
`ValueError: not enough values to unpack (expected 2, got 0)`——**我把一个半成品部署到了生产。**

抓到它的是**部署后立刻跑一次**，不是测试通过。**这就是「部署是回合的一部分」的意思。**

### 这一轮的账

**交付**：`UNCHECKED` 三态（通过/失败/未检查）+ 20 台随机设备全过 + 一次半成品部署的自捕。

**没交付**：更多抽样。20 台 0 失败，说明随机抽的这批没有同类缺陷了；
**但 20 台不是全库，下一步该 `--sample 50` 并把未检查单列。**

### 验收此刻的真实状态

| 项 | 数 |
| --- | --- |
| 固定 5 台手挑设备 | 全过（覆盖各块） |
| 随机 20 台（seed 1） | 通过 20 · 失败 0 · 未检查 0 |
| 内容断言 | 3 条，每条都做过分/负向双向验证 |
| R49 发现并修掉的缺陷 | 第 13 行裸「我们没取到」，6 台 → 0 台 |


---

## 2026-12-10 · R51：随机 50 台里核到 28 台，0 失败——剩下 22 台被我们自己的限流挡住

### 两次跑，两个数

不加节流：

```
50 台 · 通过 1 · 失败 0 项 · 未检查 49
  49 条 UNCHECKED，全是 HTTP 429
```

加 1.2 秒节流：

```
50 台 · 通过 28 · 失败 0 项 · 未检查 22
```

**三态判定两次都是对的：`未检查` 从不被算成 `失败`。** 这是 R50 那一轮改的东西，在没有它的时候，
第一行会写成「49 项失败」——**一个关于我们自己的限流器的假缺陷报告。**

### 所以此刻能说的话

**随机 28 台设备、0 项失败。** 加上 R50 的随机 20 台 0 失败（其中 5 台曾被 429 误记为失败），
本会话合计 **48 台随机设备通过全部四条断言**：16 行齐全、状态在集合内、锚点全部有目标、非「有」行都有说明。

**22 台没查到，明确标着没查到。**

### 剩下的 22 台说明什么

**不是页面缺陷，是我们自己的限流。** 1.2 秒 / 次仍被挡掉 44%，说明应用侧的窗口更严。
两个可选做法，都要动生产配置：

1. 验收脚本放慢到 3–5 秒（50 台要 3–4 分钟）；
2. 或者给本机回环地址一个例外——**但那会把「验收」和「真实用户」的条件拉开，我不倾向这个。**

**这一条留作下一轮的判断，不在本轮擅自放宽限流。**

### 这一轮的账

**交付**：`acceptance.py --sleep`（默认 1.2 秒）+ 一次 50 台的随机验收（核到 28 台，0 失败）+
一个明确写出「我们自己的限流挡住了 22 台」的结果。

**没交付**：全部 50 台。**卡在我们自己的速率限制上，不卡在页面上。**

### 一笔该记下的账

**这一轮和上一轮合起来，回答了一个此前从没被回答的问题：这个页面在随机设备上是否成立。**
答案是：**核到的 48 台里，全部成立。**
而这个问题在 R49 之前，5 台手挑设备给出的答案是「成立」——**那个答案是对的，但它不是证据。**


---

## 2026-12-10 · R53：放慢到 3 秒反而更差——限流是窗口计数，不是间隔

### 同一批 50 台（seed 2），两个间隔

| 间隔 | 通过 | 失败 | 未检查 | 耗时 |
| --- | --- | --- | --- | --- |
| 1.2 秒 | **28** | 0 | 22 | 91 秒 |
| 3.0 秒 | **22** | 0 | **28** | 151 秒 |

**放慢之后通过的更少、未检查的更多。** 与直觉相反，而且两次都是 0 失败。

### 这说明限流器数的是「一个时间窗口内的请求数」，不是「两次请求的间隔」

3 秒间隔让整轮从 91 秒拉长到 151 秒——**在更长的窗口里累积了同样多的请求，还额外消耗了时间**。
换句话说：**慢一点不是解法，分批才是。**

### 所以验收抽样的真实上限，写死在这里

* **一轮 50 台核不完**，无论间隔多少；
* **一轮约 25–28 台可核**，0 失败；
* 要核更多，**分成多轮**（每轮重新开始，窗口重置）。

**这条要写进报告，而不是继续假装「跑 50 台」。** 我在 R52 的下一轮计划里写的是「放慢到 3–5 秒重跑」——
**那一版计划是错的，这一轮把它纠正了。**

### 这一轮的账

**交付**：一个反直觉的测量（放慢更差）+ 对限流机制的定性（窗口计数）+ 把抽样上限改成「约 25–28 台/轮，需分批」。

**没交付**：更强的限流对策。**动限流配置会拉开验收条件与真实用户的差距，我不做。**

### 一个方法上的提醒

**我在上一轮的计划里假设了「间隔越大，通过越多」，而没有任何证据。**
一轮就证伪了。**这是本会话第 N 次「先有假设、再去找支持它的做法」——而做法本身把假设证伪了。**


---

## 2026-12-10 · R55：增量提交上线，但本轮没能演示「多出一行」

### 改了什么

`fetch_510k_pages.py --flush-every`（默认 200）：每攒够 N 行就写一次库，而不是等到最后一次性提交。

**动机是实测的**：后台跑到 6,700/11,659 时，**1,316 行解析成果全在内存里**，进程一旦被杀就全丢。
长爬虫不该把整轮的价值压最后一个请求上。

### 验证到什么程度，说清楚

```
4 个 K 号 · flush-every 2 · 200 1 · 解析出器械名 1
fda_510k_page 合计 44 行
```

**代码路径跑通了、没有报错、表完好——但我没能演示「表里多出一行」。**
原因是我挑的四个 K 号（`K020646`/`K022562`/`K024096`/`K022599`）**R34 时已经写进表里**，
所以是 upsert，行数不变。1 行也没触发 `flush-every 2` 的中途 flush，只在末尾写了一次。

**所以这一轮的正确说法是：机制已部署并被执行过一次，但「中断后不丢数据」这个承诺没有被证明。**

### 运行中的旧任务没有重启

```
PID 2611248 · 6,700/11,659 · 1,316 行在内存
```

**不重启的理由**：它用的是旧逻辑，重启会丢掉那 1,316 行。**下一轮起才会用新逻辑。**

### 这一轮的账

**交付**：`--flush-every`（默认 200）+ 一个诚实的验证边界说明。

**没交付**：中断安全的证明。**要证明它，得用一个库里没有的 K 号跑一次并中途杀掉进程——本轮没做。**

### 下一轮

用一个**表里没有的** K 号、`--flush-every 1` 跑一次，确认「flushed N 行」出现且总数 +1；
再中途 `kill -9` 一次，确认已 flush 的行还在。**这两步做完才算证明，现在只能说部署了。**


---

## 2026-12-10 · R56：增量提交的写入路径证了，网络端仍没取到样本

### 两次尝试取真实样本，都没取到

```
K100133 / K121858 / K134003        → 页面 200 0/3
K031411 … K031466（11 个）          → 页面 200 0/11
```

**14 个 K 号、0 个有决定页。** 第一批是语料里的**主体**（不是前代，没有决定页）；
第二批是 2003 年的前代，那一代决定页留存率本来就低。

**所以「用真实 K 号跑出 +1」这条路，本轮没走通——不是机制的问题，是我挑不到样本。**

### 改用直接调用，证明写入路径

```
起始 44 行
_flush 写入 1 行 → 45 行（差 1）
删除探针后 → 44 行
```

**`_flush()` 确实会往表里加行，且能重复执行不出错。** 这是「中断后不丢数据」所依赖的那一步。

### 但两件事仍然分开

| 命题 | 状态 |
| --- | --- |
| `_flush()` 写入会加行 | **已证**（44 → 45 → 44） |
| 每 N 行会被调用一次 | **已证**（R55 的代码路径在生产跑过） |
| 中途 kill -9 已 flush 的行还在 | **未证**——没有真跑一次长任务再杀它 |

**第三件才是「中断安全」这个承诺本身。前两件是它的必要条件，不是它。**

### 这一轮的账

**交付**：写入路径的单元级证明（+1 行、可重复、删除干净）+ 一次 14 个 K 号 0 命中的取样记录。

**没交付**：中断安全的端到端证明。

### 下一轮

**从后台任务当前进度之后的那一段取样本**——它已经跑到 6,700，而我取的是 7,000 之后的 2003 年段。
真正的办法是：等后台跑完，它落库的那批行本身就是「批量写入成功」的证据；
再用 `--flush-every 1` 加 `timeout 30` 起个小任务并让它超时被杀，数一下留下了几行。


---

## 2026-12-10 · R57：`--flush-every 1` 真的多写了两行，而「中途被杀」没发生

### 实测

```
杀之前: 44 行
任务: 41 个 K 号 · 200 2 · 解析出器械名 2 · flush-every 1
被杀之后: 46 行
   K023850 「SYDNEY IVF EMBRYO BIOPSY MEDIUM」
   K023921 「JET-X HA COATED HALF PINS」
```

**两行新数据落库了，而且是逐行 flush 的。** 这是本会话这条支线第一次真正增加行数（44 → 46）。

### 但「被强杀」这个条件没成立

`timeout -s KILL 25` 给的是 25 秒，任务 **17 秒就跑完了**（41 个 K 号，每个 0.2 秒间隔 + 请求）。
`exit=0`，不是 137。

**所以这一轮证的是**：`--flush-every N` 每行都写、写完就留着，**两行都活下来了**。
**没证的是**：写到一半被 kill -9 时，已写的那部分还在不在。

**前者是后者最接近的证据，但它俩仍然不是一件事。** 我不把这一轮写成「中断安全已验证」。

### 一个附带的判断

**41 个 2003 年前代只命中 2 个（5%）**，而按年龄降序的队列命中约 15%、随机 33%。
**又一次印证：命中率是队列属性，不是工具属性**（R32/R53 各一次）。

### 这一轮的账

**交付**：`fda_510k_page` **44 → 46 行**，新增两台有名有姓的器械（SYDNEY IVF 胚胎活检液、JET-X HA 涂层半钉）；
`--flush-every 1` 逐行写入路径在真实数据上跑通。

**没交付**：中断安全的端到端证明。

### 下一轮

要真正测中断，得让任务**做得慢**（`--sleep 2`）并 `timeout 20`，这样它一定跑不完；
然后数留下的行数是否 > 起始值。**这个测试的条件要反过来设：不是让任务快，是让它慢到被杀。**


---

## 2026-12-10 · R58：中断安全证实了——任务在 20/61 被杀，8 行已经留在库里

### 条件反过来了

R57 的教训是「条件设反了：要让任务慢到被杀，不是快到跑完」。这一轮：

```
--sleep 1 · timeout -s KILL 30 · 61 个 K 号
```

### 结果

```
杀之前: 46 行
  20/61 · 200 5 · 解析出器械名 5
  flushed 1 行（累计已落库）
  flushed 1 行（累计已落库）
  flushed 1 行（累计已落库）
被杀之后: 54 行
   K032033 「CD HORIZON SPINAL SYSTEM」
   K032038 「PYRAMIS ECG MANAGEMENT SYSTEM MODEL NU」
   K032065 「MEDLINE BAND BAGS AND EQUIPMENT COVERS」
   K032073 「GORE INTRODUCER SHEATH WITH SILICONE P」
```

**任务只跑到 20/61 就被强杀，而 8 行新数据已经落库。** 46 → 54。

### 这次三条命题全部成立

| 命题 | 状态 |
| --- | --- |
| `_flush()` 写入会加行 | 已证（R56，44→45→44） |
| 每 N 行会被调用一次 | 已证（R58，三次 `flushed 1 行`） |
| **中途被 kill -9，已 flush 的行还在** | **已证**（46→54，任务死在 20/61） |

**「中断不丢数据」这个承诺，到这里才算兑现。** R55 只部署、R56 只证写入、R57 没杀到——**三轮之后才成立。**

### 顺手的数据增量

```
fda_510k_page  44 → 54（+10，R57 两行 + R58 八行）
```

新增的十台器械有名有姓：SYDNEY IVF 胚胎活检液、JET-X HA 涂层半钉、CD HORIZON 脊柱系统、
PYRAMIS 心电图管理系统、MEDLINE 器械罩、GORE 硅胶头引入鞘……

**这十行此前在库里连名字都没有。** 而后台的 1,365 行还没写库——写完之后这个数会跳一个量级。

### 这一轮的账

**交付**：中断安全的端到端证明 + `fda_510k_page` 从 44 涨到 54 行（+10 台有名器械）。

**没交付**：后台那 1,365 行（仍在跑，写库在末尾）。

### 一条方法上的收尾

**同一件事我用了四轮**：R55 部署 → R56 证写入 → R57 没杀到（条件设反）→ R58 成立。
**中间那轮之所以白跑，是因为我把「25 秒」当成了「一定会被杀」，而没算任务要跑多久。**
一个测试的条件必须由被测对象的时长决定，不由「我给了个 timeout」决定。


---

## 2026-12-10 · R59：确认后台那 1,404 行不会因本会话结束而丢

### 状态

```
PID 2611248 · PPID 1 · 已跑 55:36 · 7,280/11,659 · 解析出器械名 1,404
fda_510k_page 54 行 · 54 行都有产品码
```

### PPID = 1 意味着什么

**进程已被 init 接管**，不再是本会话 shell 的子进程。**会话结束、连接断开、我这一侧退出，都不会杀它。**
它会自己跑完剩下的约 4,400 个请求，然后在末尾一次性写库。

**这是本轮唯一值得确认的事**：那 1,404 行现在只在内存里，
而它们会不会因为「我们这一侧收工」而消失，答案是不会——**有 `ps` 的 PPID 为证，不是有 `nohup` 这个字为证。**

### 也顺手确认了另一件事

```
fda_510k_page 54 行 · 有产品码 54 行（100%）
```

**54 行全部带产品码。** R31 时是 33/33，现在是 54/54——**解析器没有随着样本变大而退化。**

### 这一轮的账

**交付**：`ps` 级确认（PPID=1、已跑 55 分钟）+ 54/54 产品码完整率。

**没交付**：后台的最终行数。**它还要约 35 分钟。**

### 下一轮

后台跑完后：
1. 报最终行数（预计 1,700–1,900）；
2. 重算「前代带名率」（R38 时是 0.7%，之后只涨到 54 行 → 现在应仍远低于 10%）；
3. 用新行重跑验收的内容断言，看有没有新设备因这次数据变多变出一行。

**这三件事都不需要再改代码——数据一落库就自动生效。**


---

## 2026-12-10 · R60：这条支线的答案是 0.41%——该停了

### 从 R24 算到现在，所有工作换来的覆盖

```
前代带名边      223 / 54,518   （0.41%）   ← R38 时是 0.39%
有带名前代的设备 203 / 26,185   （0.8%）    ← R38 时是 0.7%
fda_510k_page   54 行（全部带产品码）
```

**R24 之后又跑了三十多轮，涨了 0.02 个百分点。**

后台还在跑（7,340/11,659，1,417 行在内存）。**即使它跑完写库到约 1,800 行，也只会到约 1.5% / 3%。**

### 这个数字该怎么读

**它不是失败，它是一条被量到头的路。**

* **做对了的**：54 台器械从「连名字都没有」变成有名有姓，且每条都标了来源是 FDA 决定页而非批文 PDF；
  中断安全（R58 实测），增量提交（R55–R58），三条会失败的内容断言（R37/R43/R44）。
* **做不动的**：命中率由「多少前代有决定页」决定。**73% 的前代连决定页都没有**，
  而这一条不是代码能改的——R29 已经证明连 OCR 也救不了（1,123 份 PDF 没有内容流）。

### 所以我的判断是：这一支到此为止

**理由不是「太难」，是「已经量清楚了收益上限」**：
每轮再多几十行，覆盖率涨不到半个点，而**同样的轮次放进第 3 项（参数 47% / 组件 34%）还有真实的工程空间**。

**R38 的时候我写过一次「下一轮该换目标了」，然后又做了二十多轮同样的采集。**
这一轮我把话说死：**除非 `fda_510k_page` 行数能到万级，否则不再为它单独开轮。**

### 后台的处置

**不杀它。** PPID=1，它跑完会自己写库，那批行会自动进入前代链与第 1 问。
**跑完之后的数我下一轮报一次，然后这一支结案。**

### 这一轮的账

**交付**：这条支线的**终局覆盖率**（0.41% / 0.8%）与一个明确的停止判断。

**没交付**：无新代码。**这一轮的价值是让「还要不要继续投」变成一个已经算完的问题。**

### K-69 · 542,605 行"变更"没有父记录，且每批重跑都在增加

**发现轮次**：EVOLUTION-002 R1（2026-12-11 04:20 CST）
**严重度**：P0 — `/radar` 与 `/ops` 上任何"观察到多少变化"的数字都建在这张表上
**证据**：`docs/radar/LEDGER_IDENTITY_TRUTH.md`
**生产修复**：2026-12-11 04:39–04:41 已执行，`ledger_integrity` 从 FAIL 变为 PASS（见下）

### 现象（生产 `radar.db`，只读实测）

```
observation_change           626,629 行 · 其中 542,605 行（86.6%）找不到父 observation
observation_status_history   623,674 行 · 其中 542,605 行找不到父 observation
observation_version           84,504 行 · 其中     500 行找不到父 observation
ledger_integrity             FAIL / CRITICAL（radar-health 因此 failed）
```

孤儿行全部 `run_id = reclassify:radar-rules-2026.11.3`、`change_state = NEW`、集中在 **500 个**
observation id 上（usaspending 300 · uspto 200），每个 id 名下有 685–1,352 行重复。

### 根因（两处，缺一不可）

1. **两套 id 公式**：六个 `tools/ops/scan_*.py` 用 `sha256(source|record_id|payload)[:32]` 当身份，
   台账用 `sha256(source|record_id)[:32]`。实测 **1,357 / 82,426 行（1.6%）**携带台账算不出的 id。
2. **`INSERT OR IGNORE` 不检查 `rowcount`**：身份决策失败被静默跳过，随后 version/change/status
   按不存在的 id 写了行；下一批同样 500 条又因为"没有 mapping"被选中，再写一遍。

**这不是历史遗留数据问题，是一个还在生效的写入缺陷。** 行数随批次数增长，不随事件数增长。

### 已修（代码）

* `tools/ops/version_row.py::canonical_observation_id` —— 身份的唯一出处，六个直写器改为导入它；
* `medradar/radar/ledger.py::LedgerIdentityConflict` —— `INSERT OR IGNORE` 被丢弃时报错并回滚；
* `tools/ops/repair_observation_ids.py` —— 先删无父历史、再迁移身份、后验证；
* `tests/test_observation_identity_is_source_and_record.py` —— 7 条测试，含"修复后守卫必须装回"。

### 生产修复结果（已执行）

```
deleted orphans   observation_change 542,605 · status 542,605 · version 500 · mapping 500 · admission 500
moved             1,357 observations + 7,103 child rows
after             non-canonical ids 0 · orphan child rows 0 · guards reinstated 16
ledger_integrity  PASS（"No orphan version, orphan change, broken version chain or drifted first-observed"）
/radar            82,435 observations · 84,833 changes（此前 626,629，差额 86.6% 是伪历史）
```

### 顺带发现，未修

* 修复事务持锁 1 分 52 秒，`openalex` 适配器当场 `adapter crashed: OperationalError: database is locked`。
  **调度器遇到锁不重试**，这是一个独立的健壮性缺陷。
* `graph.db` 是否也有非规范 id，未查。

### 运维教训（同一轮踩到）

本轮第一次的修改写在共享克隆 `D:/DEPPSKK/medradar` 里，**另一个会话在同一目录 `git checkout` +
`git reset --hard origin/main` 两次（reflog HEAD@{2}/{3}），八处未提交修改全部丢失**，只能重做。
**预防：改代码一律在独立 worktree（`git worktree add`）里做，且每个可验证的小步立刻提交。**

### K-70 · 变更身份精确到秒，同一秒内同一状态两次变更会撞键

**发现轮次**：EVOLUTION-002 R2（2026-12-11 04:50 CST）
**严重度**：P2 — 迄今实测命中 **0 次**，但撞上时是一整条记录丢失（异常会中止整次写入）
**证据**：`medradar/radar/ledger.py::_change_id`

### 现象

`observation_change` 的主键是

```python
_change_id(obs_id, state, observed_at) = sha256(f"{obs_id}|{state}|{observed_at}")[:32]
```

`observed_at` 是秒级 ISO 时间戳。同一条观测、同一状态、同一秒内发生两次变更时，第二次的 change_id 与第一次相同，
`INSERT` 撞主键 → `IntegrityError` → **整次写入被回滚**（不是只丢一条变更）。

生产实测（2026-12-11，`radar.db`）：

```
同一观测+同一秒出现多条 change 的组合数     11     ← 这 11 组的状态都不同（NEW vs UPDATED），键不同，没撞
同一观测变更数 > 1 的观测数                 2,731
单台观测最多变更数                          8
同一观测+同一状态+同一秒                     0     ← 迄今未发生
```

所以这不是当前故障，是一个**潜伏缺陷**：日增量重跑、回填并发、或某个适配器在同一秒内标记两次 UPDATED，
都会踩到，而症状是「记录没进去、计数仍是 0」。

### 为什么本轮没改

改 `_change_id` 的公式会同步影响六个直写器（`tools/ops/version_row.py::change_id_for` 复制了同一个公式），
而两份公式不一致正是 R1 那场 542,605 行事故的根因。这个改动必须**一处定义、两处导入**一起做，
并且要接受「历史 change_id 不变、新 id 用新公式」的混合状态——需要一次单独的设计与迁移，
不该塞进一个已经在修两条 P0 的分支里。

### 修法（下一轮可直接执行）

1. `_change_id` 增加 `version` 参数：`sha256(f"{obs_id}|{state}|{version}|{observed_at}")[:32]`；
   `version_row.change_id_for` 同步，直写器传自制的版本 id；
2. 历史不迁移（append-only 触发器不允许 UPDATE）；
3. 测试：同一秒内两次 UPDATED 是两条 change 行，两条都在。

### K-71 · 「抽不出文本」有两种原因，动作完全不同（R80 实测，未修）

### 现象

2026-12-11 把 15 份 PMA SSED 下载进库（EVOLUTION-002 R79）：**下载 15/15 成功，抽取只有 10/15**。
剩下 5 份原先一律记为 `text_state='empty'`——**这个标签把两种不同的故障混成了一种**。

### 判据与实测

```
字体对象 (/Font)   图片对象 (/Subtype /Image)   结论
>0               ≈0                        有文字却读不出 -> extractor-gap（改解析器）
≈0               >0                        纯图像页      -> scanned（要 OCR）

P000006  fonts=0   images=15  -> needs_ocr
P010015  fonts=3   images=43  -> needs_ocr
P010031  fonts=3   images=55  -> needs_ocr
P010032  fonts=43  images=0   -> needs_extractor
P010033  fonts=62  images=0   -> needs_extractor
```

**5 份里只有 3 份真的需要 OCR；2 份是 `medradar.radar.pdf` 自己的覆盖盲区**——文件里有 43 / 62 个字体对象，
却一个可解析内容流都没有（PDF 1.5+ 的对象流 / 交叉引用流）。**把它们当扫描件去上 OCR，是在给解析器打补丁。**

### 现在怎么记

`text_state` 增加两个值：`needs_ocr` / `needs_extractor`（`tools/ops/pdf_extract_diagnose.py --write`）。
下游凡是以 `=='extracted'` 判有正文的地方不受影响，但「收过就完事」这个错觉被去掉了。

### 修法（两条，互不替代）

1. **extractor-gap**：~~支持对象流（`/Type /ObjStm`）与交叉引用流~~ —— **R81 实测证伪**：那两份文件里
   `/ObjStm` 计数为 **0**，真正原因是**纯 CR 行尾**使每条流都匹配不到，且第一条流失败就 `break` 掉整份文件。
   已修（`stream(?:\r\n|\r|\n)`，失败后从该标记处重扫），验收实测 P010032 **43,949 字符**、P010033 **46,883 字符**；
2. **scanned**：OCR 路径（外部依赖或引入轻量 OCR），在此之前这 3 份在档案里只能当「批准事实可确认、技术内容不可读」。

### K-72 · 1,200 字片段上限把数值全部丢掉（R86 实测，未修）

#### 现象

`fda_document_section.snippet` 存的是 `body[:1200]`（`fda_documents.SNIPPET_LIMIT`）。实测库里 **236 节有 208 节
正好 1,200 字符**，所以这不是边角情况，是常态。

#### 代价实测

对 8 份「已归档但 `spec_counts = 0`」的文档，用**同一套规则**分别跑完整段落与截断段落：

```
P010033  正文  46,883 · 1 节 · 全文 21 条 · 截断后 0 · 丢掉 21
P030053  正文  83,560 · 1 节 · 全文 90 条 · 截断后 0 · 丢掉 90
其余 6 份：全文 0 条（这些文档的段落里本来就没有带单位的数值）
合计：全文 111 条 · 截断后 0 条 · 丢掉 111 条
```

**在有数值的文档上，上限一条都没留下**——数值落在段落第 1,200 字之后，正是切点所在。

#### 修法（下一轮可直接执行）

`snippet` **留给人工核对**（1,200 字够用），另加一列存抽取用的完整段落体（如 `body` TEXT），
`spec_counts_pma` 与 `specs_from_sections` 改读新列。存储代价：141 份 PMA × 约 20 KB ≈ **3 MB**，可忽略。
验收：P010033 → 21 条、P030053 → 90 条，且 `spec_counts` 总数从 130 涨到 241 以上。

## 2026-12-12 · 发布树里包多嵌一层，站点 HTTP 000（已修复，有守卫）

**症状**：`medradar-radar-web` 在 `activating` 里崩溃重启，`curl 127.0.0.1:8791` 返回 `HTTP 000`；
journal 只有一句 `Error while finding module specification for 'medradar.product.web'`。

**根因**：上一版 `deploy_release.sh` 用 `tar -C "$RELEASE/medradar"` 解包，于是包装进了
`releases/…/medradar/medradar/`，而 editable finder 期望 `releases/…/medradar/__init__.py`。
同一个 release 里 **13/14 个 `tools/ops/scan_*.py` 也 import 失败**——夜间那一半同时哑了，
但 `deploy_release` 照打「已发布并通过校验」，账本照写 `ok: false, found: 0`。

**恢复**：把内层包抬正 → `systemctl restart` → HTTP 200；扫描器 `--help` 13/13 恢复。

**守卫**（`tools/deploy_release.sh`，测试 `tests/test_deploy_cannot_ship_a_nested_package.py`）：
1. 解包后若发现 `medradar/medradar/__init__.py` 而缺 `medradar/__init__.py`，自动抬正并打印；
2. `cd $RELEASE && python -c "import medradar.product.web"`，失败则 `exit 3`——
   不重启服务、不写 `DEPLOY_SHA`，线上继续跑上一版。
   两条都在 `systemctl restart` 之前。

**遗留**：`ExecStartPre` 里那条 `systemctl start medradar-map.service` 会报
`Interactive authentication required`（无特权无法启）。它不影响主服务，但每次重启会留下误导性日志。
