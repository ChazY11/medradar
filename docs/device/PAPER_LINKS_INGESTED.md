# 论文—器械 标题级关系已入库：**105 条**，全部 `match_level='title'`（235 轮）

上一轮量出「14 台器械、标题级 35 篇」，本轮把它们真正落库。落库过程中又暴露了一个必须记录的问题。

## 一、落了什么

```
表      reference_slim.db · paper_device_link（不新建库）
主键    (brand, paper_id, match_level)
字段    brand · company · paper_id · pmid · title · year · match_level · source · query · fetched_at
级别    目前只有 'title' —— abstract / fulltext 还没量过信噪比，**不写、不合并**
```

实测结果：

```
链接总数 105 · 按级别：{'title': 105}
按器械：WATCHMAN 20 · MICRA 18 · FREESTYLE LIBRE 16 · MITRACLIP 14 · POLARX 12
        AMPLATZER 11 · FARAPULSE 10 · LINQ 3
年份分布 2021–2026
```

抽样（真标题，可核）：

```
2026  42877885    Safety, Efficacy, and Effectiveness of Pulsed Field Ablation with Farapulse™ …
2026  PMC13301791 First experiences with PulseSelect PFA ablation system in a Farapulse PFA …
2026  41972517    Perioperative parameters and myocardial necrosis: a real-world comparison of …
```

## 二、上一轮那个「35」是小样本造成的，必须更正

233/234 轮的探针用的是 `pageSize=25`，所以标题级命中被检索条数上限卡住了。本轮把 `pageSize` 提到 **100**：

```
器械           234 轮（pageSize=25）   本轮（pageSize=100）
FARAPULSE              4                    10
WATCHMAN               6                    20
MICRA                  7                    18
MITRACLIP              4                    14
AMPLATZER              2                    11
FREESTYLE LIBRE        8                    16
POLARX                 3                    12
LINQ                   0                     3
```

**结论：「35」不是真实上限，是采样上限。** 准确表述是：**这 14 台器械共 105 条标题级直接研究，中位数约 11 条**。
上一轮文档里「每台 2.5 篇」这个数**作废**——它测的是「pageSize=25 时能看见几篇」，不是库存有几篇。

## 三、仍为零的器械，以及为什么这是对的

```
AGENT DCB   0 · CARESCAPE  0 · VIVID  0 · INTELLIVUE 0 · EPIQ 0
```

`VIVID`（"vivid" 是常用词）、`CARESCAPE`、`INTELLIVUE`、`EPIQ` 是品牌名，但**标题里几乎没人写**——
研究者通常写「GE 监护仪」而不是「IntelliVUE」。`AGENT DCB` 是缩写。

**这些 0 必须保留在库里显示为 0，不能隐藏。** 一个诚实的 0 比一个凑出来的数字有用。

## 四、本轮踩到并绕过的两个工程问题

1. **Europe PMC 会限流**：14 台连查时 4 台报 `HTTPError`（第 4–7 台之后开始）。补齐时加「每台间隔 5 秒 + 失败等 8 秒重试」后 4 台全部成功。
   → 入库脚本目前**没有内建节流**，这是下一轮必须补的（现在的补齐是靠一次临时脚本）。
2. **幂等**：主键 `(brand, paper_id, match_level)` + `INSERT OR IGNORE`，重复跑不会翻倍（本轮重跑补齐只新增 17 条）。

## 五、下一轮

1. 给 `ingest_paper_links.py` 内建**节流 + 退避**（现在靠外部脚本）；
2. 抓这 105 篇的**摘要**（`resultType=core`），量一次「摘要里提到器械名」的信噪比——只有量过才允许加 `match_level='abstract'`；
3. 接进 `paper_history`：页面按 `match_level` **分别显示**，禁止合并成一个「N 篇」。
