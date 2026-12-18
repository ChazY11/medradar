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

## 度量口径（写死在 `tools/ops/baseline_audit.py` 的 docstring 里）

**发现率与延迟怎么算，抄在这里是为了让读者不用读源码就能复核。**

| 口径 | 规则 |
| --- | --- |
| 什么算「发现」 | 事件库里有一条事件，其（canonical 收购方, canonical 标的）与基准条目一致，且事件日期相差 ≤ 60 天 |
| 一条基准对上**多条**事件 | 取**最早首见**（`first_detected_at` 最小）的那条量时延；同一条基准的重复事件行不算第二次发现，报告里单列一节写出选了哪一条。2026-12-17 改：以前取 SQLite 扫到的第一条，同一个 deal 的 live 3h 与 backfill 1200h 两条事件，报出来的数取决于插入顺序 |
| 延迟 | `source_published_at` → `first_detected_at` 的小时数，**按相位分开报**：`live` 是披露当时就看见（目标函数要的就是这个数），`backfill` 是事后回填补到多远的窗口。两者不相加、不混进同一个中位数 |
| 分母 | **按「笔」算，不按「行」算**：只含可匹配的基准条目；缺收购方名或标的名、或标的名**不像公司名**（`the product rights` / `certain real property adjacent` / `by a third party` / `all`）的不完整条目**不进分母**，也不算我们的漏报；同一笔交易的两种写法（`Vivasure` / `Vivasure Medical Limited`、`View Point` / `View Point Medical`）只占**一格**，两条写法的命中事件合起来取最早首见。2026-12-18 改：以前按行算，11 行被当成 11 笔，真实是 **5 笔** |

实测（2026-12-17，合成台账：同一条基准的 backfill 1200h 与 live 3h 两条事件）：

```
发现延迟 live（披露到首见，雷达自己的速度）: 中位 3.0 小时 · 最短 3.0 · 最长 3.0 · 样本 1

1 条基准在事件库里有多个匹配事件（按**最早首见**的那条量时延，重复记录不算第二次发现）:
  Haemonetics → Vivasure Medical Limited [holdout] 2 条匹配事件，取最早首见 e_live @ 2026-01-10T03:00:00
```

同两条事件换插入顺序，输出相同。

## 分母纠正（2026-12-18，`data/baseline/events_baseline.jsonl` 11 行）

```
$ python tools/ops/baseline_audit.py --baseline data/baseline/events_baseline.jsonl --db <空台账>
改前  基准 11 条（可匹配 11 · 不完整 0）    holdout 0/11 = 0.0%   漏报 11 条
改后  基准 11 条（可匹配 7 · 不完整 4，不进分母 · 同一笔交易的两种写法 2 组已按一笔算（分母 5 笔））
       holdout   0/5  =  0.0%            漏报 5 条
```

不进分母的 4 条**不是**我们漏报，是基准自己没写标的（抽取器剪下来的句子碎片）；并成一笔的 2 组是同一笔交易的两种
写法——短写法（`Vivasure`）永远匹配不上事件库里的 `Vivasure Medical`，以前同一笔被报成「发现 1 + 漏报 1」。
判据在 `tools/ops/baseline_targets.py` 一处，写入（`build_baseline._clean`）与读入（`baseline_audit`）都 import 它。
用同一判据离线重洗这份文件：`python tools/ops/build_baseline.py --reclean data/baseline/events_baseline.jsonl --out <新文件>`
实测 11 条 → **5 条**（全部 holdout）。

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
