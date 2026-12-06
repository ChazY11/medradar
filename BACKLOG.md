# BACKLOG

> 方向由 `DATA_STRATEGY.md` 决定（创始人指令 001 / 003）。下面 P0 全是情报能力，不是工程优化；工程项只在服务于某条情报路径时进入队列。

## P0 · 情报感知（当前唯一主线）

- [ ] 中国商业来源：巨潮资讯、港交所披露易的公告检索（先验证 robots/接口与许可）
- [ ] 企业 IR / 新闻中心：十家监测企业的新闻页与 RSS（SEC 之外的主动披露）
- [ ] GDELT 全球新闻事件流：多语言线索发现，回溯到原始披露
- [ ] 实时监管变化：FDA 召回/警告信、NMPA 新增与变更的**增量**监测（不是历史库）
- [ ] 专利转让与法律状态：USPTO PatentsView / WIPO（EPO 凭据未到期间）
- [ ] 30 条真实历史事件回放集 + 独立验证样本，度量发现率与延迟

## P1 — 磁盘余量：已回收 715 MB，仍有 9.7 GB 需要决定（round 79 量的）

实测（2026-12-05，清理前后）：

```
清理前  52G 已用 / 4.6G 可用 (92%)
清理后  52G 已用 / 5.3G 可用 (91%)      释放 715 MB
```

**已做的两项，都不动数据**：

1. `/root/.cache/pip` —— 构建缓存，可再生（1.1 G → 剩 827 M）；
2. 8 个旧 release 目录 —— 都是 git 可重建的构建产物，保留当前版 + 上一版（`f22a2443`）以便回退。回退走 `tools/deploy.py --rollback`（按 sha 重建），**不依赖磁盘上的旧目录**。

**没有做、需要 founder 决定的三项**：

| 路径 | 大小 | 是什么 | 为什么要你决定 |
|---|---|---|---|
| `var/backup` | **6.7 G** | 17 份带日期的备份 | 保留策略是你的判断：留几份、留多久、是否异地 |
| `backup_ref_1796047730.db` | **2.7 G** | 游离在 `/srv/medradar` 根下的参考库副本 | 不知道它是不是唯一的一份旧备份 |
| `pilot001-audit` | 315 M | 旧审计目录 | 可能是历史证据，删了不可恢复 |

这三项合计 **9.7 GB**，清理后余量会到约 15 GB。**我没动它们**：删备份不是"清理缓存"，一份旧备份可能是某个时刻唯一的证据。

## P2 — 产品测试的昂贵夹具：约 170 秒花在 12 个测试上（round 62 量的）

同一台机器上量了两次全量：**6 分 32 秒**（load1 0.80）与 **27 分 54 秒**（夜间刚跑完、连续多次部署之后）。差别是环境，不是代码——写下来是因为
"测试变慢了"这个判断必须有负载作伴，否则会去追一个不存在的问题。

耗时排行显示真正的成本是夹具而不是断言：

```
40.6s  test_review_ledger.py::test_admin_decision_is_visible_and_revocable
29.3s  test_reviewer_authority.py::test_api_records_agent_authority_for_a_valid_decision
14.5s  test_products.py::ArtifactTests::test_catalog_is_idempotent_and_preserves_reviewed_entries
14.4s  test_products.py::ArtifactTests::test_catalog_covers_real_top2000
11.6s  9.6s  9.5s  9.1s  8.4s  …（前 12 名合计 ≈ 168 秒 / 393 秒）
```

这些测试里没有 `sleep`：`create_admin_app` 每次都重建申请目录。可选做法（需要单独一轮，且不得放宽断言）：

1. 把目录构建提到 session 级 fixture，测一次而不是每个测试一次；
2. 或给构建加一个只读的磁盘缓存，按输入哈希键（但会引入"夹具是旧的"这一新风险，要先有失效证据）；
3. 先只量：把每个测试的 fixture 构建时间记录下来，再决定。

顺带修掉的：`source_parity` 的"说不了"测试原本用工具默认 60 秒超时去打一个关着的端口——机器上拒绝很快，但**被防火墙丢包的环境会挂满一分钟**。现在工具支持
`--timeout`，测试传 1 秒。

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
