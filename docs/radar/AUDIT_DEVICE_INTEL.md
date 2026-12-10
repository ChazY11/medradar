# DEVICE INTELLIGENCE — 阶段一审计

**日期**：2026-12-10
**范围**：`merge-intel-v2` 工作树 + 生产库（`reference_slim.db` 3.5 GB、`radar.db` 694 MB）+ 生产页面
**方法**：代码静态清点、`sqlite_master` 全表行数、表结构列清单、import 图。**没有**用自评、没有用页面 200 当证据。
**状态**：阶段一完成，阶段二（打通一款真实产品的完整证据链）待开始。

---

## 一、结论先行

**这个仓库的能力远多于我的预期，但缺的正是指令最看重的两样东西。**

已有的：520 万台 UDI 器械索引、34.8 万条 MAUDE 失效、5.7 万条 PMA 元数据、1.1 万条临床试验、1,812,398 行论文词表、5,181 个产品分类、1,350 行的器械档案页、1,604 行的导出层。

缺的：

1. **没有任何一份 FDA 文件的正文。** `pma_approval` 20 列、57,478 行，全是元数据（编号、名称、申请人、日期、类别、法规号）。**`Technological Characteristics` / `Principles of Operation` / `Device Components` / `Materials` / `Performance Testing` 一个字段都没有。**
2. **`device_dossier` 不存在。** 全仓库只有一个 23 行的 `tools/ops/render_dossier_probe.py`。指令 §7 的十一节产品技术档案没有载体。

**这两件事合起来意味着**：系统现在能告诉你「K213506 是 Boston Scientific 的某款 IVL 导管，2026-11-xx 批准，产品码 QIM」——但它不能告诉你**它怎么工作、由什么组成、FDA 依据什么证据批准**。

---

## 二、代码：哪些已经实现、哪些只是文件

1,072 个 Python 文件（排除缓存与 worktree）。

| 模块 | 行数 | 函数 | 被 import | 判断 |
|---|---|---|---|---|
| `medradar/radar/ledger.py` | 2,281 | 95 | — | 已实现、在用（观察台账） |
| `medradar/product/api.py` | 1,730 | 69 | — | 已实现、在用 |
| `medradar/radar/export.py` | 1,604 | 46 | — | 已实现、在用 |
| `medradar/radar/api.py` | 1,502 | 57 | — | 已实现、在用 |
| `medradar/radar/device_view.py` | 1,350 | 27 | **14** | 已实现、已接页面 |
| `medradar/radar/groups.py` | 863 | 14 | 23 | 已实现、已接页面 |
| `medradar/radar/reference.py` | 860 | 34 | 17 | 已实现、在用 |
| `medradar/product/identity.py` | 720 | 20 | — | 已实现（实体归并） |
| `medradar/radar/papers_index.py` | 692 | 26 | 25 | 已实现、在用 |
| `medradar/radar/gudid.py` | 594 | 21 | **6** | 已实现，接入面窄 |
| `medradar/radar/patents.py` | 565 | 32 | 6 | 已实现 |
| `medradar/radar/patents_bulk.py` | 416 | 17 | 14 | 已实现 |
| `medradar/radar/trials.py` | 381 | 16 | 18 | 已实现、在用 |
| `medradar/radar/taxonomy.py` | 357 | 18 | 11 | 已实现 |
| `medradar/radar/product_codes.py` | 239 | 11 | 23 | 已实现、在用 |
| **`papers/figures.py`** | **393** | **17** | **0** | **死代码：有实现，没有任何调用方** |
| **`tools/ops/render_dossier_probe.py`** | **23** | 0 | — | **`device_dossier` 的全部内容** |

`tools/collect_pma.py`(236) · `medradar/radar/adapters/pma.py`(189) · `tools/import_pma.py`(183) · `adapters/openfda.py`(388) · `adapters/openfda_recall.py`(333) · `medradar/data_pipeline/openfda.py`(277) —— PMA 与 510(k) 的**采集路径存在**，但采集的是列表字段，不是文件正文。

**`papers/figures.py` 那 393 行值得单独说**：17 个函数，包含图表解析能力，**import 图为 0**。指令 §4 要求「产品结构示意图 / 技术附图 / 参数对照表 / 实验装置」。这件事写过了，然后没有任何地方用它。这是「能力存在于代码中，尚未进入产品」的教科书案例。

---

## 三、数据：`reference_slim.db`（46 张表）

| 表 | 行数 | 是什么 |
|---|---|---|
| `udi_device` | 5,258,159 | UDI 器械清单（GUDID） |
| `udi_brand_fts` / `udi_model_fts` | 5,258,159 / 5,258,131 | 品牌与型号全文索引 |
| `paper_term` | 1,812,398 | 论文 → 术语倒排 |
| `brand_token` | 654,423 | 品牌词表 |
| `maude_failure_index` | 348,742 | MAUDE 失效索引 |
| `pma_approval` | 57,478 | **PMA 元数据（20 列，无正文）** |
| `udi_premarket` | 20,112 | **UDI ↔ 510(k)/PMA 桥（`submission_number`）** |
| `udi_company` | 12,537 | UDI 企业 |
| `maude_code_scope` | 12,284 | MAUDE × 产品码 |
| `trial` | 11,240 | ClinicalTrials 试验 |
| `paper_meta` | 5,862 | **论文元数据（4 列：id/title/journal/date）** |
| `code_stats` | 5,229 | 产品码统计 |
| `product_code_class` | 5,181 | FDA 产品分类 |
| `paper_field` | 2,711 | 论文 × 领域 |
| `trial_official` | 2,709 | 试验官方记录 |
| `bulk_patent_assignee` | 2,458 | 专利受让人 |
| `bulk_patent` | 991 | **专利（4 列：id/title/date/type — 无摘要、无权利要求、无附图）** |
| `assignee_alias` | 31 | 受让人别名 |

**空表：`reference_sync`（1 张）。**

**没有 510(k) 表。没有 SSED 表。没有权利要求表。没有技术参数表。没有组件表。没有证据等级字段。**

---

## 四、数据：`radar.db`（23 张表，观察台账）

`observation_facet` 110,599 · `observation_change` 89,386 · `observation_status_history` 86,828 · `observation_admission` 78,014 · `observation_version` 70,186 · `observation` 68,431 · `graph_materialization` 67,771 · `observation_mapping` 67,699 · `processing_queue` 54,062 · `spec_counts` 40,731 · `observation_identifier` 35,164 · `source_failure` 4,767 · `intel_event` 1,988 · `company_index` 1,559 · `source_state` 23。

**判断**：观察层成熟（版本、变更、状态历史、映射、标识符、加工队列都有），这正是可以承载「产品级证据」的地基。**不需要建平行系统。**

---

## 五、指令十六个问题的当前答案（审计视角）

| # | 问题 | 现在能不能答 | 卡在哪 |
|---|---|---|---|
| 1 | 这是什么产品？解决什么临床问题 | **能**（UDI + 产品分类 + PMA） | — |
| 2 | 核心工作原理 | **不能** | 无 510(k) 正文 / SSED |
| 3 | 由哪些功能模块和关键部件组成 | **不能** | 无 Device Description / Components 字段 |
| 4 | 采用什么技术路线 | **不能** | 同上 |
| 5 | 公开技术参数 | **不能** | 无参数表 |
| 6 | 与上一代相比的技术变化 | **不能** | 无代际关系表 |
| 7 | 新材料 / 新结构 / 新算法 / 新工艺 | **不能** | 无 Materials 字段 |
| 8 | 哪些论文直接研究这款产品 | **弱** | `paper_meta` 只有 4 列，只有标题能匹配；`paper_term` 有词表但没有产品级链接 |
| 9 | 哪些论文解释基础技术原理 | **弱** | 同上 |
| 10 | 哪些专利可能相关 | **弱** | `bulk_patent` 991 条，只有标题 |
| 11 | 是否有证据证明专利实际应用于产品 | **不能** | 无此概念 |
| 12 | 临床前实验 / 性能测试 / 临床试验 | **一半** | `trial` 11,240 有试验；**性能测试（bench testing）没有** |
| 13 | FDA 依据什么证据批准 | **不能** | 无 SSED、无 510(k) Summary 正文 |
| 14 | 故障 / 召回 / 技术风险 | **能** | `maude_failure_index` 348,742 + `openfda_recall` 6,795 |
| 15 | 竞争技术路线的直接竞品 | **弱** | `product_code_class` 有分类，但没有「竞品」关系 |
| 16 | 哪些技术信息尚未公开 | **不能** | 无未知项记录结构 |

**十六个问题里，能完整回答的 2 个，弱回答 4 个，不能回答 10 个。**

---

## 六、阶段二的目标（本审计给出的具体边界）

选 **Boston Scientific 的 FARAPULSE PFA 家族**（指令 §9 点名的已知技术验证案例，且必须先核实真实时间、不得未经核实标注为最新产品）。

要打通的链：

```
产品身份（UDI/型号/产品码）
  → 510(k) 或 PMA 编号（udi_premarket.submission_number 已可桥接）
  → FDA 文件正文（需新建采集：510(k) Summary / SSED / 审批决定）
  → 技术段落结构化（Principles of Operation / Device Description / Performance Testing / Substantial Equivalence）
  → 每条结论带页码 + 文件哈希 + 获取时间（证据分级 A）
  → 论文（B 级：明确研究该产品；C 级：技术路线相关）
  → 专利（C 级：技术关联，且必须显式标注「未证明应用于该产品」）
  → 未知项（无法从公开资料获得的内部设计，明确写未知，不补全）
```

**退出条件**：一款真实产品的十一节档案，其中第 02、03、04、13 节（原理、结构、参数、FDA 依据）**必须有 A 级证据，且每条能回到原文页码**。做不到就说明卡在哪一节、卡在哪个数据源。

---

## 七、前置条件（本审计发现必须先处理的）

1. **`[graph]` 每轮 400 errors 挡着 `cycle_counter` 不推进**（2026-12-10 07:34 实测，上一轮遗留）。指令 §11：「不得在数据完整性存在重大故障的情况下，大规模写入新的产品证据数据。」——这是硬门槛。
2. `papers/figures.py` 393 行 17 函数、import 0 次。在新建附图解析之前，先查明它为什么没被用上——可能已经能用，也可能有已知缺陷。
3. `pma_approval` 57,478 行有 `source_url`。在新建采集之前，先测量这些 URL 里有多少能取到正文——**已经入库的地址是可以直接试的，不需要新代码**。

---

## 八、本审计没有做的事（诚实声明）

- 没有验证任何一条「论文研究某产品」的关联准确率。表结构说明它不可能准——`paper_meta` 没有产品字段。
- 没有打开任何一份 FDA 文件。不知道 510(k) Summary 的 PDF 结构长什么样，因此**不知道解析难度**。
- 没有测 EPO OPS 凭据是否可用（指令 §4 要求检查但不得泄露）。
- 没有测企业官网的可访问性（Boston Scientific / Medtronic 的 IFU 与规格表）。
- 上面四项都属于阶段二/三，不能靠读代码回答。

---

## 九、数据源实测（2026-12-10 补充，`tools/probes/`）

§8 写「没有打开任何一份 FDA 文件，不知道解析难度」。这一轮测了。四个脚本留在 `tools/probes/`，
只测量不写库。

### openFDA 元数据层：全部可用

| 端点 | 命中总数 | 实测最新 |
| --- | --- | --- |
| `device/510k` 按申请人 Boston Scientific | **880** | K262205 (2026-11-25) BodyGuardian · K263827 (2026-11-23) FARADRIVE+ |
| `device/510k` 全库 | **176,902** | K263887 (2026-11-29) CORIOGRAPH |
| `device/pma` 按申请人 Boston Scientific | **6,813** | P900056 · P230035 (2026-11-13) AGENT DCB |
| `device/classification` | **7,106** | JED · ECG |
| `device/udi` 按 brand_name 查 FARAPULSE | **404 No matches** | — |

**最后一行是个约束**：openFDA 的 `udi` 索引里查不到 FARAPULSE。UDI 数据要走 AccessGUDID 或
本地那 5,258,159 行 `udi_device`，不能指望这个端点。

### 技术文件 PDF：4/4 下载成功

目录规则一致：`https://www.accessdata.fda.gov/cdrh_docs/pdf<YY>/<编号>.pdf`

| 文件 | 字节 | PDF 版本 | 页数 |
| --- | --- | --- | --- |
| K262205 | 858,284 | 1.7 | ~10 |
| K263827 | 1,294,374 | 1.7 | ~8 |
| P230035（PMA，含 SSED） | 1,321,693 | 1.6 | ~49 |
| K213506（旧号，验规则） | 1,245,204 | 1.4 | ~12 |

### 正文提取：可读，而且正是指令要的段落

服务器有 `gs`（Ghostscript）和 `tesseract`；Python 侧**没有** pypdf/PyPDF2/fitz/pdfminer/pdfplumber。
用 `gs -sDEVICE=txtwrite` 即可，不需要安装任何东西。

```
P230035 (PMA,  49 页)  251,066 字符 · 2,486 行 · 十二个技术段落命中 7
  Device Description · Bench Testing×3 · Biocompatibility×9 · Sterilization×10 ·
  Clinical Studies×2 · Materials · Indications for Use×2

K263827 (510k,  8 页)   22,329 字符 · 268 行 · 命中 8
  Principles of Operation · Substantial Equivalence×2 · Performance Testing×2 ·
  Sterilization×6 · Materials×3 · Predicate Device×16 · Indications for Use×3
```

K263827 抽出的原文片段，就是十六个问题里第 2 项与第 13 项的答案：

> principles of operation and mechanism of action. Differences between the subject and predicate
> devices do not raise new or different questions of safety and effectiveness. The results of
> verification and validation activities support substantial equivalence of the…

### 结论

**「官方技术文件」这条路是通的，不需要新建采集框架**：openFDA 给编号与元数据，`cdrh_docs` 给 PDF，
`gs` 给文本。缺的只是把这三步接起来、把段落定位到页码、把每条结论记住出处。

§5 那张表里第 2、3、4、13 项的「不能」，从这一轮起是**能力问题**而不是**数据不可得**问题。

---

## 十、修正 §3 与 §5 的两处判断

**`openfda_device` 的 6,945 行不是「采过 510(k)」**——实测它们全部是 1976–1980 年代的记录
（K760971 POSITIVE DISPLACEMENT SPIROMETER、K770907、K772016、K780064、K782145…），`published_at`
全部为 `NULL`，且**没有一条 Boston Scientific**。审计当初只看了行数，看错了。510(k) 这一路
从来没有真正采过。

**`udi_premarket` 只有 20,112 行，占 `udi_device` 的 0.38%。** 它的 `device_key` 与 `udi_device`
**100% join 得上**（20,112/20,112），所以桥是好的，是样本太小。Boston Scientific 在 `udi_device` 里
有 12,862 条，落在这 2 万条里的**恰好是 0**。所以「产品 → K 号」这条路要走 FDA API 按申请人查，
不能依赖这张桥表——除非把它补全。
