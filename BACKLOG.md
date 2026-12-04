## ~~P1 — 增长型指标不该用"精确相等"去比~~（round 50 当轮处理，见下）

`audit evidence` 要求最新审计文档里的数与库**精确相等**。对稳定值（申请人记录、受让人数）这是对的；但专利检索命中会在**文档写完之后**继续增长——round 50 里 973 在
三十分钟内变成 983，期间抓取自己跑了一批，于是门禁红了、文档"过期"了，而两边都没有错。

可选做法（需要单独一轮，不在自审里顺手改）：
1. 文档声明读数时间，门禁只比"该时间点之后库没有变化"的值；
2. 增长型指标按容差（如 ±2%）比较，并在报告里写出实际差值；
3. 增长型指标改为"不低于文档值"，因为库只会增不会减——最简单，但也最容易被滥用。

**当轮结论（round 50）**：选了方案 2 的变体——增长型计数（申请人记录、受让人、检索命中）允许文档**低于**库 5% 以内，且**高于**库一律算编数；稳定值仍精确相等。
理由：同一轮内实测到 973→983、653→663、187→193 三次漂移，精确相等不可达；而门禁要防的是编数。判据与理由都写在 `tools/audit_evidence.py` 的注释里，判据变化会打印差值。

## ~~P1 · 型号子串检索用 trigram 索引~~ — 已做（round 24）

**实测（2026-12-04）**：`/device?query=DCTclock` 走 `version_or_model LIKE '%DCTclock%'`，计划是
`SCAN udi_device USING COVERING INDEX idx_udi_model_nocase`，**每次 1.3–1.8 秒 CPU**。去重后 `version_or_model` 仍有 **4,553,483** 条
（几乎每行唯一），所以"先去重再搜"救不了；`brand_name` 339,101、`company_name` 12,392 可以做小表。

**为什么是 P1 不是 P2**：两个爬虫（74.7.227.41、216.73.217.83）占了 20 分钟内 412 次请求中的 172 次，进程 CPU 长期 59%，每次延迟测量都
被判 `busy`。第 23 轮加的每客户端预算只能把单个客户端压到约 3 次/分，再紧就会拒掉真的在查东西的读者——**限流不是解法**。

**已做**：`udi_model_fts` + `udi_brand_fts`（fts5 trigram）。实测未命中路径 **1421 ms → 203–322 ms**，MATCH 2–5 ms vs LIKE 685–927 ms；建索引 5,258,131 行 / 190 s / +200 MB 与 5,258,159 行 / 108 s / +100 MB。
**原计划**：`CREATE VIRTUAL TABLE udi_model_fts USING fts5(version_or_model, tokenize='trigram')`，检索走 `MATCH`。
**代价必须先在盒子外算清**：4.55M 行、平均模型名 ~30 字符 → 估计 **3–6 GB** 索引，而当前只剩 6.6 GB；构建期间写锁与磁盘都要留窗口。
先在一份副本上量出体积与构建时间，再决定是否上线；若放不下，替代是"只对 `brand_name`/`company_name` 建 trigram，型号退化为前缀+精确"。

# BACKLOG.md — what to do next

Priority order is load-bearing: a P0 stops feature work. Every item names the number that proves it is done.

## P0 — data truth, outage, boundary

| # | Item | Done when |
| --- | --- | --- |
| P0-1 | Any endpoint that can block the event loop for seconds is bounded or precomputed (`/ops` cold 11.5 s; `/api/meta` hung 25 s before round 199) | no route exceeds 2 s cold on the box, measured |
| P0-2 | A wedged-but-alive service is detected automatically | watchdog restarts within 4 min of a stall; verified by killing the worker |
| P0-3 | Rows-vs-records audit covers every table a page quotes | `/ops` block lists each link table with both counts |
| P0-4 | `clause (1)` of the programme: patent coverage 561 applicant records / 181 assignees vs the 3,000 / 500 target — blocked on Google Patents 503 and EPO OPS key | either the sources open, or the gap is reported with its cause on `/sources` |

## P1 — the reader's core loop

| # | Item | Done when |
| --- | --- | --- |
| P1-1 | Device page: evidence as a scannable timeline (clearance → specification → failure → paper), each number naming its table | page renders the four stages with counts and denominators |
| P1-2 | **Answer-first, measured**: `tools/verdict_sweep.py` reports every page at once. 2026-12-03 baseline: 16/16 pages carry a number in the first 300 characters; 6/16 render the shared `.verdict` block (company, device, code, areas, answer, lineage). The rest carry equivalent prose in `small muted` | `--require 8` holds as a ratchet; raising it is the remaining work |
| P1-3 | Breadcrumbs and back-links on every detail page | no page needs the browser back button to escape |
| P1-4 | Empty states carry a reason code and an action | `grep` for a page without a `gap_note` on an empty path |

## P2 — performance, coverage, maintainability

| # | Item | Done when |
| --- | --- | --- |
| P2-1 | External latency: median 0.61 s across 16 routes; `/radar` 5.1 s cold | p95 < 1 s external, measured over 16 routes |
| P2-2 | Chinese routing coverage beyond the 26 category aliases and company table | a wrong-language query returns a routed answer, not a miss |
| P2-3 | `www.medradar.icu` DNS record | resolves and serves the same site |
| P2-4 | Engineering memory: `docs/radar/AUDIT_NN.md` every 10 rounds | next audit due at round 10 of the program |

## Blocked on a human

| # | Item | Needs |
| --- | --- | --- |
| H-1 | Delete the `ChazY11/medradar-next` repository | `gh auth refresh -h github.com -s delete_repo` |
| H-2 | EPO OPS access for patent coverage | an OPS key |
| H-3 | `www` DNS record | console access with MFA |
