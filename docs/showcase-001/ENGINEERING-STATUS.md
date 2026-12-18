# SHOWCASE-001 — Production Engineering Status

Updated: 2026-12-19 03:03 CST (latest approved deploy 965cd59d verified)

## Current production
- Production deployed SHA: `965cd59d7452ca51b3b818c6532dd1854dbdefdc` (deployed 2026-12-19T02:58:32+08:00; web restarted 02:58:37). Freeze file remains active; this deploy is the unified release owner's approved "global frontend shell / product front door" release. GitHub main is at docs/acceptance follow-up `2e0bbdc4` (not deployed).
- Since 02:38 CST there have been 0 HTTP 5xx in Caddy access log; current web active. No deployment after 02:58:32 as of 03:01.
- SHOWCASE-001 发布冻结已启用：`/srv/medradar/radar/SHOWCASE_DEPLOY_FREEZE` 存在；验证一次测试部署 exit 9、DEPLOYED_SHA 未变、Web 未重启。统一发布负责人通过 `MEDRADAR_SHOWCASE_RELEASE=1` 或移除文件解除。
- Public entry: https://medradar.icu → Caddy (80/443) → Python FastAPI `medradar-radar-web` on 127.0.0.1:8791; also local `medradar-web` on 8787.

## Server roles (verified 2026-12-19)

> Public coordination doc: host addresses and credentials are intentionally omitted; roles and capacity are sufficient for coordination.
- tc (production frontend; 2 vCPU / 3.7 GiB): production frontend, Caddy, `medradar-radar-web`, `medradar-radar-scheduler`, `medradar-web`, backup/timers, reference/radar SQLite.
- tc2 (outbound sentinel; 2 vCPU / 1.9 GiB): outbound sentinel `tc2probe.timer`; 38 GiB free; not on user request path.
- newhost (Windows 11 worker; 370 GiB free): OCR/corpus/collection worker role; sshd/tailscale running; not on public request path.

## P0 symptoms & evidence
- **HTTP 502**: Caddy error log shows `dial tcp 127.0.0.1:8791: connect: connection refused`; 502s coincide with `medradar-radar-web` stop/start windows. Web restarts observed 02:13 / 02:18 / 02:23 / 02:28 / 02:31 CST, roughly every 4–5 minutes; each stop/start window ≈10 s (SIGKILL of old workers + 2-worker startup).
- **Who restarts**: `deploy_history.jsonl` shows concurrent automatic deployments by multiple sessions: 02:12:53 e0d472a, 02:18:36 0260f5d, 02:23:42 dfa82d3, 02:27:57 ea70b01, 02:31:52 7bb3706, 02:34:47 67a9039, 02:37:57 df72960. This is the direct cause of recurring 502, not application request handling. 冻结启用后未再观察到新部署。
- **Intermittent slowness**: Caddy access log last ~1k/20k: slow requests >5s; internal cold-warm route measurements after restart: `/ops` 41.2s, `/device?query=K213506` 34.5s, `/compare` 10–14s, `/sources` 11.8s, `/company` 5.3s, `/groups` 10.3s; `/research` 15.4s cold and `/device?query=Medtronic` 8.4s cold. After warm: `/` 4ms internal / 0.68s public, `/research` 7ms internal / 1.11s public, `/compare` 6ms internal / 0.72s public, `/map` 38ms internal / 1.35s public, `/device` 0.63s internal / 1.09s public.
- **Resource pressure**: at 02:29 load average 4.58 (2 vCPU); vmstat iowait 31–40%; web MemoryCurrent ≈1.02GB / MemoryHigh=1000M, peak 1.049GB; scheduler `radar watch --interval 300 --no-ai` ≈30–48% CPU and can take up to 120s to stop (long cycle; systemd SIGKILL at timeout); disk 94% → 91% after removing stale /tmp artifacts (formal backups untouched).
- **Startup/cycle contention**: `medradar-warm.service` cold warms heavy pages (and runs after deploy); scheduler cycle + warm + deployment restarts overlap on 2 vCPU and 3.5GB SQLite, causing 5–15s requests. After warm, same routes are fast; the root of intermittent latency is repeated cold restarts + IO/CPU contention.

## Emergency operations (reversible, local to production)
- `/etc/cron.d/medradar-showcase-tmp-prune` + `/usr/local/sbin/medradar-showcase-tmp-prune.sh` installed 02:54 CST: every 5 minutes calls deployed `reclaim_disk.prune_tmp_release('/tmp', min_age_seconds=300)`, only matching `rel-*` / `src-*.tgz` / `release-*.tgz` / `atlas-deploy-*`; never touches DB or formal backups. Current cron active; manual run removed 19 stale items / 1.697 GB, disk 90% / 6.2 GiB free, radar-health `disk_space=PASS`. Rollback: remove both files.

## Changes shipped (infrastructure)
- `tools/warm_pages.py`: add `/research` and `/device?query=Medtronic` to post-deploy warm list; deployed in df729609 and carried into 965cd59d. Warm journal confirms `/research` 8.26s and `/device?query=Medtronic` 4.69s were warmed successfully.
- `tools/deploy_release.sh`: SHOWCASE-001 发布冻结守卫（`/srv/medradar/radar/SHOWCASE_DEPLOY_FREEZE`）；存在时拒绝非回滚部署（exit 9），统一发布负责人通过 `MEDRADAR_SHOWCASE_RELEASE=1` 或移除冻结文件解除。生产已部署并验证 guard_rc=9、DEPLOYED_SHA 未变、Web 未重启。
- `tools/showcase_acceptance.py`: 正式公网验收探针（13 主导航 + 10 查询 + 详情页 + 内部 PDF/SVG + 来源外链，校验标题/正文/错误标记与耗时，输出 JSON）。

## Acceptance probes (formal probe, 2026-12-19 02:40–02:44 CST, public HTTPS)
- Report: `docs/showcase-001/showcase-acceptance-20261219T0240Z.json` (refreshed 03:02 CST against deployed 965cd59d).
- Routes: **17/17 ok** (13 original + newly discovered `/directory`, `/discover?q=美敦力 吻合器`, `/code?code=GAG`, `/radar`), all titles/bodies valid. Slow >2s: `/radar` 4.24s. 0 HTTP 5xx since 02:38; web active since 02:58:37 (approved 965cd59d deploy).
- Queries: 10/10 HTTP 200 valid pages; slow >2s in latest run: Voluson 2.39s, P200029 3.13s; others under 2s.
- Mixed Chinese queries now route to `/discover?q=...` and retain the full query text: 美敦力 吻合器 offers 美敦力 company entry + FDA product-code GAG/GDW stapler entry; 强生 超声刀 offers 强生 company + LFL ultrasonic surgical device entry. No silent condition drop. `/discover` is a routing entry (not a 45 mm filtered candidate list), so original #1060 candidate expectation still needs product verification; new deploy 965cd59d carries the fix.
- Details: /device?query=K213799 (slow 2.11s), /device?query=P200029, /library/A01 3/3 ok; low-concurrency probe (df729) 30 requests had 0 5xx/errors, P50 1.04s, P95 3.24s, max 3.40s.
- Assets: /library/assets/pdf/A01.pdf and A02_evidence.svg 2/2 ok (PDF 4.97s).
- Source link sample: medtechdive.com returns HTTP 403 to probe (external site bot protection); recorded as external-source risk, not MedRadar outage.
- Earlier public probe (after warm): / 684ms, /daily 735ms, /research 1111ms, /map 1349ms, /compare 719ms, /device 1090ms, /sources 4424ms.

## Remaining risks / open asks
1. **Concurrent auto-deployments continue** (last observed 7bb3706 at 02:31:52); without a freeze, 502 and cold-start latency will recur during the demo. Integration owner should enforce single-release-owner cadence and avoid non-essential restarts during demo.
2. **Disk** 91% used (~5.3 GiB free): enough for demo but critical threshold is near; do not delete formal backups; prune stale `/tmp` deploy artifacts only.
3. **Search condition retention** (P1 #1060): 965cd59d routes mixed queries to `/discover`, retaining full query and giving company/product-code entries; verify the product owner's candidate/45 mm requirement before demo.
4. **External source link** medtechdive.com sample returns 403 to automated probe; browser may pass, but verify manually before demo.
5. **Disk** currently 90% used / 6.2 GiB free (health PASS); cron prunes stale tmp every 5 min. Avoid deleting formal backups.
4. Scheduler 120s stop timeout / long watch cycles can delay restarts; background load should be kept low during demo (do not disable necessary collection).

## Rollback
- Warm-list change: revert commit/PR; no schema or data change. Production rollback uses existing deploy `--rollback` to previous SHA, but rollback itself restarts web and must be scheduled outside demo.
- No secrets are recorded in this file.
