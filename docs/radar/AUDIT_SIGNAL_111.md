# 审计：为什么波科那两笔交易没有被雷达发现

**日期** 2026-12-06 · **任务** S-111 · **执行** AGENT-SIGNAL · **性质** 自审（无独立审计者）

## 结论先说

那两笔交易**在公开来源里一直存在**，且在官方申报里写得非常清楚。系统没发现，不是因为没有数据，而是因为**我们从未读取申报的正文**，
并且**没有"事件"这个概念**——台账只记录"观测变了"，不记录"发生了什么"。

## 事实基础（全部可复现）

波士顿科学 2026 Q3 10-Q（CIK 885725，accession `0000885725-26-000070`，
<https://www.sec.gov/Archives/edgar/data/885725/000088572526000070/bsx-20260930.htm>，2,142 KB）正文原句：

| 事件日期 | 原句（10-Q 正文） | 状态 |
| --- | --- | --- |
| 2026-09-11 | On September 11, 2026, we entered into a definitive agreement to acquire 100 percent of Jiangsu TingSN Technology Co., Ltd (TingSN)… | 已签约 |
| 2026-08-24 | On August 24, 2026, we completed our acquisition of 100 percent of Scivita Medical Technology Co., Ltd. | 已完成 |
| 2026-01-15 | On January 15, 2026, we announced our entry into a definitive agreement to acquire 100 percent of Penumbra, Inc. | 已签约 |
| 2026-01-27 | On January 27, 2026, we completed our acquisition of 100 percent of Nalu Medical, Inc. | 已完成 |

新光维医疗 = **Scivita Medical**；霆升科技 = **Jiangsu TingSN Technology**。这两条中英对应关系，系统里此前没有任何一张表记录。

## 分层判定（按指令 §2 的六种可能）

### 1. 数据源没有接入 —— **是，但只对了一半**

雷达台账 `radar.db` 的 12 个源，实测：

```
openfda_maude 25974 · crossref 12506 · openfda_device 6943 · openfda_recall 6795
nih_reporter 5292 · openalex 1590 · europepmc 1112 · openfda_pma 999
pubmed 486 · preprints 265 · draeger_official 31 · philips_official 10
```

**没有任何 SEC 源**。查代码后确认更准确的说法在下一层。

### 2. 已接入，但只抓元数据 —— **是，这就是主因之一**

`medradar/intelligence/sources/sec_financials.py` 确实访问 SEC，但用的是
`https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json`，`TAGS` 只有 12 个**数字**标签
（`Revenues`、`PaymentsToAcquireBusinessesNetOfCashAcquired`…）。它的 docstring 自己写着
"Company Facts contains consolidated entity facts, not reliable product/segment revenue"。

也就是说：我们拿到了「为收购支付了多少现金」这个数，**没有拿到被收购方叫什么名字**。
`grep -i "8-K|10-Q|10-K|subsequent|acquisition"` 在该文件里 **0 命中**。

### 3. 正文已获取，但未抽取事件 —— **否**（正文从未获取）

全仓库搜 `Archives/edgar/data|edgar/data|efts.sec.gov`：命中的都是 `research/`、`experiments/`、`tools/fulltext.py`
等一次性研究脚本，**没有一条进入雷达的采集器**。也就是说 EDGAR 文档正文从来没有进过生产流程。

### 4. 事件已存在，却未被识别为重要情报 —— **事件根本不存在**

`radar.db` 21 张表里没有 `event`：`observation`、`observation_change`、`observation_facet`… 全都是**观测级**的。
`observation` 已经有 `event_at` / `published_at` / `first_observed_at` 及各自的 `_precision` 字段——**时间语义的基础设施已经在了，
只是没有任何东西往里写事件**。

### 5. 企业名称 / 子公司 / 中英文映射失败 —— **是，且此前无解**

- 页面/别名表里没有 Scivita、TingSN、新光维、霆升；
- 中文名 → 英文法人名的映射表 `aliases.py` 只覆盖少数大厂；
- 两笔交易的标的是**中国企业**，而现有 12 个源里没有任何中文来源。

### 6. 已入库但未传到展示层 —— **不适用**（前五层已断，没有可展示的东西）

## 失败原因排序（可执行）

1. **只读 XBRL 数字，不读申报正文**（决定性）；
2. **没有事件抽取层**（没有 schema、没有抽取器、没有去重）；
3. **没有中英文实体映射**（中国标的企业不可见）；
4. **没有中文来源**（NMPA、交易所公告、企业官网均未接入）。

## 本轮已做的修复（能力，不是演示）

新增 `medradar/intelligence/events/`：

- `schema.py` —— 统一事件协议。`event_type` / `status` 用封闭词表；时间四元组分开
  （`event_date` / `source_published_at` / `first_detected_at` / `discovery_phase`）；
  **`confidence` 与 `importance` 是两个独立轴**，各自 0–1；`event_id` 由「类型 + 日期 + 参与方」决定，
  措辞、来源、语言**不参与**身份，所以十家媒体报道同一件事仍是一条；
- `extract.py` —— 通用句式抽取。只知道英文申报报交易的语法（`entered into a definitive agreement to acquire N percent of X`
  / `completed our acquisition of N percent of X` / 第三方 `X acquired Y`），**不含任何公司名单**；
- `dedupe()` —— 同一身份合并，保留证据最多的那条并合并全部证据。

**验收（用真实 10-Q 正文跑）**：8 处命中 → 去重后 **7 条事件**，其中

```
2026-09-11 [signed]    签署协议收购 100% Jiangsu TingSN Technology Co   ← 霆升科技
2026-08-24 [completed] 完成收购 100% Scivita Medical Technology Co      ← 新光维医疗
```

两笔都由通用规则命中，没有一行针对这两家公司的特例。

## 本轮暴露并修掉的三个抽取缺陷（我自己造的，记录在此）

| 缺陷 | 现象 | 修法 |
| --- | --- | --- |
| 状态优先级 | 「announced our entry into a **definitive agreement**」被判成 `announced` | 词表顺序改为**最具体优先**，`definitive agreement` 先于 `announced` |
| 目标名被短语吞掉 | `acquisition of the remaining shares of Bolt Medical` 抽出目标 `the remaining shares` | 识别股份短语，取 `of` 之后的实体名；整句语义记入 `extra.stake_purchase` |
| 同一事件重复 | Penumbra 在正文出现两次 → 两条 | 管线调用 `dedupe()`，按 `event_id` 合并证据 |

## 遗留（下一轮，按优先级）

1. **接 EDGAR 全文检索/申报列表**（8-K/10-Q/10-K + 附件），落地到事件表的稳定入口；
2. **中文来源**：上交所/深交所公告、港交所披露、NMPA、企业官网新闻；
3. **实体映射**：中英文对照（Scivita↔新光维、TingSN↔霆升 只是两条样例，需要可维护的表 + 认领流程）；
4. **30 条历史事件回放集**：独立验证样本，记录发现率/准确率/重复率/漏报原因/检测延迟；
5. 与 AGENT-INTEL 约定事件表结构与生产写入入口（本轮只落地 schema 与抽取器，未动生产库）。
