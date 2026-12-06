# 情报发现基准（BASELINE）· round 121 建立

## 这是什么

**"应该发现多少"的分母。** 没有它，所有覆盖率数字都只是自我评价。每条基准事件都来自 SEC 的**官方分类**（8-K `item 2.01` = 完成收购/资产处置）
或 10-Q/10-K 正文原句，附 accession 与原文 URL，可独立复核。

## 当前规模与**为什么不是 30**

```
基准 5 条 · 全部 holdout（不在我们监测的 10 家企业内）
```

目标是 30 条，实际建成 5 条。原因如实记录：

| 原因 | 证据 |
| --- | --- |
| `item 2.01` 极其罕见 | 26 家独立企业、18 个月、共 400+ 份 8-K，带 2.01 的只有 **1 份** |
| 新企业的季报正文抽取噪声大 | 抽出的"标的名"里混进 `the product rights`、`certain real property adjacent`、`by a third party`、`all` |
| 部分企业已非活跃申报人 | Hologic、Shockwave、Axonics、NuVasive、Inari、Masimo、Avanos 在 SEC 映射里查不到 |
| **CIK 曾经写错** | 第一次凭记忆填 `Shockwave Medical` 指到一家以色列国防公司，基准库里出现 Bird Aerosystems / Sentry CS——已全部改为从 `company_tickers.json` 解析并核对 |

宁可 5 条干净，不要 30 条脏的：**脏基准会让发现率变成假的**。

## 第一次度量（round 121，生产事件库 57 条）

```
发现率: holdout 0/5 = 0.0%
漏报 5 条，原因全部是「未监测该企业」
  Haemonetics → Advanced Cooling Therapy
  Haemonetics → Vivasure Medical Limited
  Envista Holdings → Versah LLC
  Merit Medical Systems → View Point
  iRhythm Holdings → Vital Connect
```

## 结论：瓶颈是**覆盖**，不是抽取

这五条都出现在我们**已经在解析的同一种文档**里（10-Q/10-K 正文、8-K 2.01）。它们没进库，唯一原因是这些企业不在采集名单。

所以下一个 10 轮的正确动作是**扩大监测企业面**（45% 档），而不是继续在抽取规则上打磨——后者对分母没有任何影响。

## 怎么扩充到 30 条（下一轮的具体做法）

1. 基准企业集从 28 家扩到 100 家，每家取 8 份历史申报（10-Q ×4 + 10-K ×2 + 8-K ×2）；
2. 标的名加**人工复核**环节：抽出的候选按"像不像公司名"打分，人工只审高分项，低分直接丢；
3. 优先用 8-K `2.01` 与 `1.01`（官方分类），季报正文只作为补充；
4. 每季度重建一次，保持"未参与调优"的 holdout 至少占一半。

## 复现方式

```
python tools/ops/build_baseline.py --since 2024-01-01 --out data/baseline/events_baseline.jsonl
python tools/ops/baseline_audit.py --baseline data/baseline/events_baseline.jsonl --db /srv/medradar/data/radar/radar.db
```
