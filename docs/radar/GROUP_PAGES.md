# 前十家集团页 — 一条可重跑的读数

> 这份文件的每条断言都跟着一条命令。数会变；命令不变。**不要手抄这里的数字，跑一次。**
>
> 最后复核：2026-12-05，第 300 轮。

## 一条命令

```bash
python tools/group_regression.py --db /srv/medradar/reference_slim.db
```

它渲染十组页，然后跑两个判据，退出码 0 / 1 / 3。

```
rendered 10 group pages
1. basis_check: page vs store
   116 check(s), 0 disagreement(s)      (group pages only)
2. first_party_audit: identifiers without links (every rendered page)
   pages 20 · bare identifiers 0
PASS: both judgements hold across 20 rendered pages (10 group + 10 legal entity)
```

## 一条完整的链：从矩阵格子到 FDA 原文（第 312 轮验的）

`/groups` 的重叠矩阵把每条共享产品码链到它自己的页面，那个页面再链到 FDA。**三跳，每一跳都量过。**

```
/groups                        矩阵格子「GCJ」
  ↓ href="/code?code=GCJ"
/code?code=GCJ                 16,003 B（线上）/ 3,259 B（分支 body）
                               21 CFR 876.1500 · Class 2 · 24,762 台 · 189 家
  ↓ href="https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfPCD/classification.cfm?ID=GCJ"
FDA 的产品码分类原文
```

**而第二跳在线上是断的。** 量了：

```
线上  /code?code=GCJ   15,116 字节   出站链接 0    fda.gov 链接 0
分支  /code?code=GCJ    3,259 字节   出站链接 1    fda.gov 链接 1
```

**所以「几下能到原始文件」的答案是：分支上三下，线上一共两下然后停住。**

命令：

```bash
curl -sS "http://127.0.0.1:8791/code?code=GCJ" | grep -o 'href="https\?://[^"]*"' | wc -l   # 0
python tools/first_party_audit.py --url "/code?code=GCJ"
```

`/code?code=GCJ` 现在进了 `first_party_audit` 的默认清单——原来只有 `NGY`，而矩阵把人送进来的是 GCJ 这种八家共处的码。

**那页本身已经带着正确的注**：器械数按注册条目计不是销量、产品码级匹配是最弱的一档、快照建于 20:33 可能晚一晚。**缺的只有那一个链接。**

**顺带记一处虚惊**：分支那页渲染成 3,259 字节，线上 16,003，差五倍看着像被砍了一半。**其实不是**——线上那个数含导航和 `layout()` 外壳，两边正文一字不差。**先比了正文，才没去追一个不存在的回归。**

## 两个判据分别是什么

**`first_party_audit`** 回答用户的第一条要求：页面上每个标识符（K 号、PMA 号、NCT 号、专利号、产品码、DI）**有没有一个能点到原始记录的链接**。判据是裸标识符为 0，不是「有没有链接」。

**`basis_check`** 回答「这个数是不是在它自己那个基上算的」：它读**渲染后的文本**（一个和页面共用代码的检查会共用它的错误），然后自己从库里重算一遍。

覆盖的量（116 项 = 每组 8 个单值 + 逐年 + 一次性 4 个全局）：

| 量 | 来源表 | 口径 |
| --- | --- | --- |
| 法人 / 器械 | `udi_company` | 名称族聚合，应用 `entity_excludes` |
| 已抓试验 | `trial` | `COUNT(DISTINCT nct_id)`，按组的检索名并集 |
| 官方自报合计 | `trial_query_total` | `SUM(reported)`，同一批检索名 |
| 510(k) | `udi_premarket` | 按 `labeler_duns`（法人） |
| PMA | `pma_approval` | 按 `applicant`（申请人名）——**和 510(k) 不是同一种匹配** |
| 失效 | `maude_code_scope` | 按 `company_key`（大写的公司名） |
| 专利 | `bulk_patent_assignee` | 名称族，在 980 件样本内 |
| 逐年 | `trial` | `COUNT(DISTINCT nct_id) GROUP BY 起始年` |
| 覆盖率（全局） | `udi_premarket` / `udi_company` | 一次，不重复十遍 |

## 页面上七处「含义」标注

**链接和数字之外，还有一层：一个正确的数可能让读者得出数据不支持的结论。** 这一层每处都带着量出来的数字。

| 标注 | 在第几页 | 命令 |
| --- | --- | --- |
| 试验样本的实际申办方 | 5 / 10（只有 5 家有试验数据） | `SELECT lead_sponsor FROM trial WHERE nct_id=?` |
| 54% 的试验不是自家发起 | 10 / 10 | `SELECT COUNT(*) FROM trial WHERE UPPER(lead_sponsor) NOT LIKE '%'||query_key||'%'` → 3,944 / 7,356 |
| 失效不是故障率 | 10 / 10 | `maude_code_scope` 前三行对照 `udi_company` 的器械数 → 0.15 – 2.00 条/台，13 倍跨度 |
| 专利样本是脊柱与骨科 | 10 / 10 | `SELECT COUNT(DISTINCT patent_id) FROM bulk_patent_assignee WHERE UPPER(organization) LIKE '%SPINE%' OR ...` → 662 / 980 |
| 510(k) 与 PMA 不可相加 | 10 / 10 | 两种匹配口径 + 两个上市通道 |
| 哪些检索名从没搜过 | 7 / 10 | `SELECT query_key FROM trial_query_total` vs 组的 `query_keys` → 12 个键，5 家 |
| 覆盖率 14% | 10 / 10 | 1,704 / 12,537 家法人，20,112 行 / 5,634 个批文号（四个数都进 `basis_check`） |

**7 / 10 那一行是对的**：五家一个键都没搜过，波士顿科学缺 1 个、史赛克缺 2 个，其余三家全搜过。

## 已知的六项缺口

| 项 | 状态 | 命令 |
| --- | --- | --- |
| 失效点不开单条记录 | 源上有 `mdr_report_key`，我们两张 MAUDE 表都没留（K-35） | `PRAGMA table_info(maude_code_scope)` |
| 12 个检索名从没搜过 | 采集任务，不是产品决定 | 上表第 6 行 |
| 抓取上限 200 | ZIMMER / BIOMET / STRYKER / ORTHO / SMITH / SURGICAL / COLLEGE 的 `fetched` 都是 200 | `SELECT query_key, reported, fetched FROM trial_query_total WHERE fetched = 200` |
| 专利样本只覆盖脊柱骨科 | 980 件、327 受让人、68% 名字带 SPINE/ORTHO/SYNTHES/BIOMET/SOFAMOR | 上表第 4 行 |
| 查询名不可点 | `clinicaltrials.gov` 是 JS 应用，HTML 里没有结果，URL 形状在这里验不了 | 三个候选 URL 都返回 94,250 字节、零个 NCT |
| 推送渠道 / AI 车道模型 / 集团视图 | 三个等人类决定 | — |

## 谁跑它、从哪儿跑

`group_regression.py` 在**有库的那台机器上跑**（`/srv/medradar/reference_slim.db`），用分支代码。它不需要服务在跑——**集团页还没部署**，所以它直接渲染，而不是走 HTTP。它抓不到的是**路由**本身（`/company?q=` 有没有接上），那由 `tests/test_company_page_reaches_its_group.py` 守。

合并后必须重跑它：合并正好是会把裸标识符和基差弄回去的那个事件。见 `MERGE_PLAN.md`。
