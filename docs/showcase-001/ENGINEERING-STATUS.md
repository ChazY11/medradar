# SHOWCASE-001 — Production Engineering Status

Updated: 2026-12-19 02:35 CST (initial diagnostic; will be updated)

## Current production
- GitHub main / deployed SHA (last observed): `7bb3706cb34c0bc74bd1de0ebca10ff12acabbdf` (deployed 2026-12-19T02:31:52+08:00).
- Public entry: https://medradar.icu → Caddy (80/443) → Python FastAPI `medradar-radar-web` on 127.0.0.1:8791; also local `medradar-web` on 8787.

## Server roles (verified 2026-12-19)
- tc 170.106.142.49 (2 vCPU / 3.7 GiB): production frontend, Caddy, `medradar-radar-web`, `medradar-radar-scheduler`, `medradar-web`, backup/timers, reference/radar SQLite.
- tc2 119.45.119.164 (2 vCPU / 1.9 GiB): outbound sentinel `tc2probe.timer`; 38 GiB free; not on user request path.
- newhost 100.72.235.55 (Windows 11, 370 GiB free): OCR/corpus/collection worker role; sshd/tailscale running; not on public request path.

## P0 symptoms & evidence
- **HTTP 502**: Caddy error log shows `dial tcp 127.0.0.1:8791: connect: connection refused`; 502s coincide with `medradar-radar-web` stop/start windows. Web restarts observed 02:13 / 02:18 / 02:23 / 02:28 / 02:31 CST, roughly every 4–5 minutes; each stop/start window ≈10 s (SIGKILL of old workers + 2-worker startup).
- **Who restarts**: `deploy_history.jsonl` shows concurrent automatic deployments by multiple sessions: 02:12:53 e0d472a, 02:18:36 0260f5d, 02:23:42 dfa82d3, 02:27:57 ea70b01, 02:31:52 7bb3706. This is the direct cause of recurring 502, not application request handling.
- **Intermittent slowness**: Caddy access log last ~1k/20k: slow requests >5s; internal cold-warm route measurements after restart: `/ops` 41.2s, `/device?query=K213506` 34.5s, `/compare` 10–14s, `/sources` 11.8s, `/company` 5.3s, `/groups` 10.3s; `/research` 15.4s cold and `/device?query=Medtronic` 8.4s cold. After warm: `/` 4ms internal / 0.68s public, `/research` 7ms internal / 1.11s public, `/compare` 6ms internal / 0.72s public, `/map` 38ms internal / 1.35s public, `/device` 0.63s internal / 1.09s public.
- **Resource pressure**: at 02:29 load average 4.58 (2 vCPU); vmstat iowait 31–40%; web MemoryCurrent ≈1.02GB / MemoryHigh=1000M, peak 1.049GB; scheduler `radar watch --interval 300 --no-ai` ≈30–48% CPU and can take up to 120s to stop (long cycle; systemd SIGKILL at timeout); disk 94% → 91% after removing stale /tmp artifacts (formal backups untouched).
- **Startup/cycle contention**: `medradar-warm.service` cold warms heavy pages (and runs after deploy); scheduler cycle + warm + deployment restarts overlap on 2 vCPU and 3.5GB SQLite, causing 5–15s requests. After warm, same routes are fast; the root of intermittent latency is repeated cold restarts + IO/CPU contention.

## Changes in progress (infrastructure)
- `tools/warm_pages.py`: add `/research` and `/device?query=Medtronic` to post-deploy warm list so core demo pages are warm before first reader; tests added in `tests/test_warm_pages_showcase_routes.py`.
- `tools/deploy_release.sh`: SHOWCASE-001 发布冻结守卫（`/srv/medradar/radar/SHOWCASE_DEPLOY_FREEZE`）；存在时拒绝非回滚部署，统一发布负责人通过 `MEDRADAR_SHOWCASE_RELEASE=1` 或移除冻结文件解除。部署本轮后启用冻结，阻断其他自动会话重启 Web 制造的 502 窗口。

## Acceptance probes (2026-12-19 02:31–02:32 CST, after warm, public HTTPS)
- `/` 200 684ms; `/daily` 200 735ms; `/intel` 200 170ms; `/library` 200 884ms; `/research` 200 1111ms; `/device` 200 1090ms; `/compare` 200 719ms; `/map` 200 1349ms; `/areas` 200 545ms; `/paper` 200 171ms; `/lineage` 200 519ms; `/trials` 200 2013ms; `/sources` 200 4424ms.
- Search probes: 美敦力 200 1.57s → `/company?q=Medtronic&alias=美敦力`; 美敦力 吻合器 200 1.49s → same company URL (category condition dropped — known P1 #1060, open PR #940); 强生 超声刀 200 0.49s → `/company?q=Johnson&alias=强生` (same condition drop); Medtronic 200 1.29s; GE HealthCare 200 1.05s; Philips 200 0.75s; Mindray 200 1.50s; Voluson 200 1.86s; K213799 200 3.31s; P200029 200 0.57s.
- No HTTP 500/502/504 in this probe; previously 502 bursts were observed during restart windows.

## Remaining risks / open asks
1. **Concurrent auto-deployments continue** (last observed 7bb3706 at 02:31:52); without a freeze, 502 and cold-start latency will recur during the demo. Integration owner should enforce single-release-owner cadence and avoid non-essential restarts during demo.
2. **Disk** 91% used (~5.3 GiB free): enough for demo but critical threshold is near; do not delete formal backups; prune stale `/tmp` deploy artifacts only.
3. **Search condition retention** (P1 #1060): mixed Chinese queries drop category/specifier; product lane owner should land #940 or equivalent before demo.
4. Scheduler 120s stop timeout / long watch cycles can delay restarts; background load should be kept low during demo (do not disable necessary collection).

## Rollback
- Warm-list change: revert commit/PR; no schema or data change. Production rollback uses existing deploy `--rollback` to previous SHA, but rollback itself restarts web and must be scheduled outside demo.
- No secrets are recorded in this file.
