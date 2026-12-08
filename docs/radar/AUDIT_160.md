# 数据源与情报能力审计 · 第 160 轮

按 FOUNDER DIRECTIVE 001 §6：每 10 轮提交一次**数据源与情报能力**审计（不是纯工程审计）。
本轮覆盖第 151–160 轮（S-159…S-169）。所有数字都是 2026-12-09 01:00 前后在 `tc` 上读出来的，命令附在每节末尾。

---

## 1. 这 10 轮新增的有效来源

| 来源 | 网络 | 状态 | 兑现的事实 |
|---|---|---|---|
| `usaspending_procurement` | F 产业活动 | OPERATIONAL | 1,082 条联邦采购 → 300 观测 · 181 事件；最大单笔 `OLYMPUS AMERICA INC` 获 VA 合同 **$22,544,138** |
| `uspto_patents` | E 知识产权 | OPERATIONAL | 990 件授权（2005–2026）→ 400 观测 · 250 事件；只认 `applicant` |
| `openfda_pma`（事件层新建） | C 监管 | OPERATIONAL | 999 观测 · 16 事件；`Boston Scientific P900056/S230 ROTAPRO` |

这三条之前**都不是"没有代码"，而是"没有兑现"**：采集器或数据早就存在，缺的是把它们变成观测/事件、登记台账、接进节拍。
第 161/162 轮的关键教训：**有采集器不等于有数据**——F 与 E 接进两小时节拍之前，`events_scan.jsonl` 里没有任何一行属于它们。

```
python tools/ops/source_registry.py
```

## 2. 六大网络的覆盖（今天）

```
A 商业与战略   sec_edgar(OPERATIONAL) · hkex_news(OPERATIONAL)
B 媒体与长尾   draeger_official(BLOCKED) · philips_official · news_medtechdive · news_mdo · news_prnews_health
C 监管         openfda_device · recall(OPERATIONAL) · pma(OPERATIONAL) · maude(DEGRADED) · 510k(OPERATIONAL)
D 科研与临床   crossref · europepmc · pubmed · nih_reporter(OPERATIONAL) · preprints · openalex(BLOCKED)
E 知识产权     uspto_patents(OPERATIONAL)
F 产业活动     usaspending_procurement(OPERATIONAL)
今天能产出情报的网络 6/6；缺口：无
```

**21 个来源**：OPERATIONAL 11 · CONNECTED 6 · BLOCKED 2 · DEGRADED 1 · IMPLEMENTED 1。

## 3. 事件库：794 条，按类型

```
patent                 250
procurement_award      181
corporate_change       112
investment              94
acquisition             72
regulatory_approval     55
safety_event            18
licensing                7
product_launch           5
```

## 4. 发现延迟：这一轮最重要的一条，而且是坏消息

**相位列曾经是错的。** 第 160 轮让 `source_published_at` 可以被修正之后，已存事件的 `discovery_phase` 仍停在被修正
之前的值。重算前后：

```
重算前   backfill 707 · live  87
重算后   backfill 787 · live   7      ← 少掉的 80 条里，nih_reporter 的"live"样本中位延迟 4,336 小时（181 天）
```

也就是说：**我们曾把一个把半年前的事算成"实时发现"的指标当成成绩。** 修正后能测到延迟的样本只有 3 条，中位
**0.3 小时**——这个数字很小，是因为它现在只包含真正的实时发现（`news_prnews_health` 一类的媒体源）。

判断依据只有一处（`phase_of_hours`），现在每轮扫描后按时间戳重算一遍（`step phases`）。

**另一条坏消息**：794 条事件里有 **432 条完全没有发布时刻**（`source_published_at IS NULL`），其中 E/F 全线如此——
USAspending 与专利授权都不暴露"首次公开时间"。这两条车道的延迟只能回答「说不了」，不能回答一个数。

## 5. 观测 → 事件的转化率极不均衡

| 网络 | 观测 | 事件 | 转化 |
|---|---|---|---|
| C 监管 | 41,660 | 73 | 0.18% |
| D 科研与临床 | 24,591 | 77 | 0.31% |
| E 知识产权 | 400 | 250 | 62.5% |
| F 产业活动 | 300 | 181 | 60.3% |

E/F 高是因为**一条记录本身就是一次事件**（一次授权、一份合同）。C/D 低不是缺陷——器械登记与论文绝大多数不构成
"重大变化"。但它说明了真实产出位置：**目前雷达的"事件"主要来自 E/F，而 A/B/C/D 的观测在排队等抽取规则。**

`crossref` 14,091 条观测、0 事件是这里面最刺眼的：D 网络的论文侧还没有"什么算变化"的定义。

## 6. 跨源关联（第 167 轮落表）

```
事件 794 条 · 公司 294 家 · 出现在 ≥2 个网络的 5 家
  Boston Scientific     5 个网络 (A,B,C,E,F) · 21 条
  Orthopediatrics       2 个 (A,E) · 26 条
  Edwards Lifesciences  2 个 (A,C) · 12 条
  Abbott                2 个 (A,B) · 7 条
  Howmedica Osteonics   2 个 (E,F) · 4 条
```

**5 家是真话，也是短板。** 根因不是匹配算法：来源覆盖的人群不同——专利/采购里大量中小公司，而 SEC 只追 24 家大公司。
要提升这个数，得扩 SEC 与港交所的公司面，而不是继续改折叠规则。

另有 404 种公司写法在折叠后合并了 21 种（Orthopediatrics 5 种、Medos 3 种）。折叠只做大小写/重音/标点/封闭法人后缀，
**不做模糊匹配**：把两家不同公司并成一家，比不合并更糟。

## 7. 仍失效的来源（一次性列清，需要决定）

| 来源 | 事实 | 需要 |
|---|---|---|
| `openalex` | HTTP 401 CredentialRequired；3,122 条历史观测还在，不再增长 | 一个（免费的）API key |
| `draeger_official` | HTTP 403 Refused；三个端点带浏览器 UA 全 403，按数据中心 IP 拦 | 代理，或决定放弃这条源 |
| `crossref` / `europepmc` / `pubmed` / `preprints` | CONNECTED，有观测，0 事件 | 先定"论文侧的什么算变化" |

## 8. 下一轮 10 轮的方向（按指令 §7 的劳动分配）

1. **45% 新来源**：NMPA / EUDAMED 的增量（C 网络覆盖中国与欧洲），或 GDELT（B 网络长尾）；
2. **25% 事件抽取**：先给 D 网络一个"什么算变化"的可判据定义（引用突增？新适应症？），而不是把 1.4 万条论文变成事件；
3. **15% 跨源关联**：扩 SEC 与港交所的公司面，把 5 家这个数字推上去；收购关系两侧建边；
4. **10% 来源恢复**：`openalex`（等 key）、`draeger`（等决定）；
5. **5% 工程维护**：自检 5 项红（`deploy drift`、`number census`、`/ops` basis、`stats parity`、`entry probe`）。

## 9. 本轮顺带修掉的一个 P0（工程，但必须记）

`deploy/intel/scan_events.sh` 从第 167 轮起就是坏的：一次锚点替换吃掉了 `split_openfda()` 的函数定义，脚本跑到该行
报 `split_openfda: not found` 并以 2 退出，`events done` 从不打印。**`sh -n` 看不出这个问题**，只有端到端跑一次才会
暴露。已按结构重建并通过 `sh -n` 与一次完整运行：`events done: 9/9 sources ok`。

## 10. 证据行（`tools/audit_evidence.py` 读取，2026-12-09 01:0x 实测）

| 证据 | 数 |
|---|---|
| 申请人记录 | 959 条 |
| 受让人 | 252 家 |
| 检索命中 | 1366 条 |
| 「有记录无正文」 | 389 条 |
| 已降级为摘要 | 251 条 |
| 撤稿/撤版声明 | 9 条 |
| `nightly.jsonl` | 400 行 |

这几行是**给工具读的**，不是给人读的：`tools/audit_evidence.py` 会把审计里引用的数与库、与文件逐项比对，
对不上就报出来。它们会随夜间抓取增长（工具按 ±20% 或单调增长放行），所以引用时必须写"实测时刻"。

夜间账本 `nightly.jsonl` 400 行（本轮实测，2026-12-09 01:0x）。
