# 论文→器械的召回实测：1,931 命中里只有 27 条标题含器械名（233 轮）

上一轮量出本地语料只有 **5,862 篇**，且词表级品牌名匹配是噪声。所以 Level B 不能先建表，
必须先量**外部召回**：用真实器械名去 European PMC 检索，到底拿回多少、其中多少真的在说这台器械。

## 一、三层判据与实测（第一轮，5 台成功）

```
器械                    厂商                检索命中   标题含品牌名   其中带出版年
FARAPULSE              Boston Scientific       606           4            4
WATCHMAN               Boston Scientific     1,231           6            6
AGENT DCB              Boston Scientific        23           0            0
LIGHT ADJUSTABLE LENS  RxSight                  45          14           14
VIVISTIM               MicroTransponder         26           3            3
SIMPLE SCREEN          Exact Sciences           查询失败（HTTPError）

合计：命中 1,931 · 标题含品牌名 **27** · 带出版年 27
```

**标题级只占 1.4%。** 这个比例是全轮最重要的一个数：`hitCount` 统计的是「品牌名在全文任意位置出现」，
包括对照研究、参考文献、竞品比较——**命中越多，越不能说明它在研究这台器械**。

抽样看标题级命中，确实是对的研究：

```
2026  42877885  Safety, Efficacy, and Effectiveness of Pulsed Field Ablation with Farapulse™ …
2026  43050804  Outcomes Among Patients Receiving Watchman LAAO vs Antiplatelet Therapy …
2026  41988415  Study protocol for the Vivistim GRASP registry: real-world outcomes …
```

## 二、第二轮重跑暴露了探针本身的问题（必须说）

为检验稳定性重跑一次，结果：

```
WATCHMAN    查询失败：TimeoutError
VIVISTIM    查询失败：TimeoutError
SIMPLE SCREEN   0 命中（第一次是 HTTPError）
```

三个不同结果说明：**探针缺重试与退避**，网络一抖数字就变。所以第一轮的 1,931 / 27 只能当**量级参考**，
不能当基线。下一轮必须先给探针加重试/退避，再固定样本重跑两次、两次一致才写进文档。

## 三、由此确定的 Level B 设计（三条，都有实测依据）

1. **判据用标题级，不用全文命中数**：1.4% 的信噪比让全文命中数毫无决策价值；
2. **必须带厂商名共现**：`AGENT DCB` 命中 23 条却 0 条标题级——它是个缩写，单靠品牌名找不出来；
3. **描述性名称召回最高**：`LIGHT ADJUSTABLE LENS` 45 命中里 14 条标题级（31%），因为它是**描述性短语**而不是生造词。
   反过来，生造词（FARAPULSE 606 命中只有 4 条标题级）必须靠厂商名锚定。

## 四、本轮交付

```
tools/probes/probe-paper-recall.py   一条命令量上面三层判据（--limit 控制台数）
在 tc 跑过两轮，第一轮数据如上，第二轮暴露超时问题
```

## 五、下一轮

1. 给探针加**重试 + 退避**（429/超时），两轮一致才算数；
2. 把样本从 6 台扩到 20 台（跨 Boston Scientific / Medtronic / Abbott / GE / Philips 各 4 台），
   得到「每台器械平均能拿到多少篇标题级直接研究」这个可写进产品说明的数；
3. 只有这个数稳定了，才建 `paper_device_link` 表——**顺序不能反**。
