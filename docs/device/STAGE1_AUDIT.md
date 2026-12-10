# DEVICE INTELLIGENCE · 阶段一审计（2026-12-10）

指令第三条要求：动手前先完整审计现有能力，禁止重新发明已有系统。本文件是审计结果与缺口清单。
数字全部来自实测（本机仓库 `ChazY11/medradar` + 生产机 `tc` 的两个库），**未查到的写「待查」，不写猜测**。

---

## 一、代码资产（本机仓库实测）

| 指令点名的能力 | 实现位置 | 规模 | 状态 |
|---|---|---|---|
| `device_view.py` | `medradar/radar/device_view.py` | **1,205 行** | 存在，已进产品 |
| `device_dossier` | 未见同名模块（可能以 device_view 内的装配函数存在） | — | **待查** |
| `reference.py` | `medradar/radar/reference.py` | **767 行** | 存在 |
| 产品身份识别 | `medradar/product/identity.py` | **645 行** | 存在 |
| 器械采集 | `medradar/collect_device.py` | **953 行** | 存在 |
| `papers_index` | `papers_index.py` 等 3 个文件 | 1,256 行 | 存在 |
| `patents_bulk` | `patents_bulk.py` 等 2 个文件 | 712 行 | 存在（数据量极小，见下） |
| UDI / GUDID | `gudid.py` 等 2 个文件 | 1,032 行 | 存在 |
| ClinicalTrials | `clinical.py` 等 2 个文件 | 930 行 | 存在 |
| openFDA 510(k) | `openfda.py` / `openfda_bulk.py` 等 8 个文件 | 1,998 行 | 存在 |
| PMA | `pma.py` / `collect_pma.py` 等 4 个文件 | 576 行 | 存在 |
| 实体别名 | `medradar/intelligence/events/entity_alias.py` | 79 行 | 存在但很薄 |

合计约 **1.1 万行**已有实现。**结论：不能新建平行系统，本专项必须在这些模块上做增量。**

---

## 二、数据资产（生产实测）

### `radar.db`（23 张表，情报与观测）

```
observation                    68,431
observation_version            70,186
observation_facet             110,599
observation_change            145,786
observation_status_history    143,587
observation_identifier         35,164
observation_mapping            67,699
intel_event                     1,988
company_index                   1,559
```

### `reference_slim.db`（3.75 GB，46 张表，产品与本底）

```
udi_device                  5,258,159   ← 产品级主键的最大来源
udi_brand_fts / udi_model_fts  各 5,258,xxx  ← 品牌/型号全文索引已建
paper_term                  1,812,398   ← 论文术语索引
brand_token                   654,423
maude_failure_index           348,742   ← 失效事件索引
pma_approval                   57,478
udi_premarket                  20,112
udi_company                    12,537
```

**结论：产品级身份的原料已经齐全（526 万 UDI + 5.7 万 PMA 批准 + 34.9 万 MAUDE 失效索引），缺的不是数据量，是把它们连成「一个产品」的那条线。**

---

## 三、与指令十六问的差距（这才是本专项要补的）

| 指令要求的能力 | 现状 | 判定 |
|---|---|---|
| 产品身份识别 | `identity.py` 645 行 + 526 万 UDI | **有基础**，需验证准确率 |
| FDA 文件**正文**解析（Device Description / Principles of Operation / Performance Testing / Bench Testing / Sterile / Biocompatibility…） | 只查到批准记录与字段级采集，**未见到面向工程段落的抽取器** | **最大缺口** |
| 510(k) Summary / SSED 全文与表格/附图 | 未见 | **缺口** |
| 产品→论文的**直接研究**关联 | 有 `paper_term` 索引，但匹配口径待查 | **半有**，准确率未验证 |
| 产品→专利的关联与「是否实际应用」的不确定性标注 | `bulk_patent` 规模极小，Google Patents 通道 297 次 503 | **缺口 + 通道坏** |
| 组件 / 材料 / 技术参数 / 技术原理 等产品级实体 | **只有 observation 与 UDI，没有 Component/Material/Specification/Technology 实体** | **核心缺口** |
| 证据分级 Level A–D | 现有 `evidence`/`observation` 有来源字段，**无四级分级语义** | **缺口** |
| 技术演进（家族/代际对比） | 未见 | **缺口** |
| 竞品技术对比 | 未见 | **缺口** |
| 主动监测新产品 → 自动建档案 | 事件系统有（1,988 条事件），**未接产品档案** | **半有** |

---

## 四、本轮做出的三个决定

1. **不建新库、不建新前端、不建第二套实体系统**——全部在 `radar.db` + `reference_slim.db` 上做增量表与视图，复用 `device_view.py` 装配层。
2. **优先补「FDA 文件正文 → 工程段落」这一条链**：它是十六问里 1/2/3/4/5/12/13 的共同底座，也是我们与新闻站的真正区别。
3. **专利通道换代**：停止依赖 Google Patents 网页（实测 297 次 503），改走 PatentsView / EPO OPS；且新机器上 `api.patentsview.org` **DNS 可解析**（`tc` 上不可），先用新机器验证通道可用性。

## 五、下一轮（R2）的交付与退出条件

- 交付：一条**真实 510(k) 文件**的工程段落抽取结果（Device Description / Principles of Operation / Performance Testing 至少三段），每段带页码与原文片段；
- 退出条件：能在页面上按「产品 → 官方文件 → 段落 → 原文」四层追溯，且同一文件重复解析结果一致；
- 未达成不进入产品页改版。

## 六、明确未查清的三件事（不装作知道）

1. `device_dossier` 是否以函数形式存在于 `device_view.py` 内 —— 待逐文件确认；
2. `paper_term` 的产品级匹配口径与实际准确率 —— 需要抽样人工标注；
3. `reference_slim.db` 46 张表里是否有 510(k) 摘要文本表 —— 我只看了最大的 18 张，剩余需逐一列出。
