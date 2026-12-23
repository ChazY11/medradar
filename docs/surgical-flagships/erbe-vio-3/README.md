# Erbe VIO 3 高频电外科发生器

**英文正式名称**：Erbe ESU Model VIO 3 with Accessories  
**产品 ID**：`SURG-VIO3-001`  
**研究状态**：首批研究完成；尚未接入生产网站、数据库或公共 PDF 流水线。

> 证据口径：A 为监管/注册一手资料，B 为论文或限定范围证据，C 为厂商页面/资料。厂商对比不等于独立临床优效；MAUDE 报告数不等于故障率。

## 30 秒结论

VIO 3 是通用高频电外科平台，覆盖单极、双极、切割、凝血与模块化 APC。400 W 是设备级别，不是所有模式的固定输出。VIO 3n 已在 2025 年获批，必须按不同 GTIN 和配置分代。

## 1. 产品身份与监管锚点

- 制造商：Erbe Elektromedizin GmbH
- 集团：Erbe
- 当前公开状态：Erbe 美国官方页仍列示；后续 VIO 3n 单列

| 监管记录 | 日期 | 范围 | 来源 |
|---|---|---|---|
| K190823 | 2019-05-22 | Erbe ESU Model VIO 3 with Accessories | [V01](#v01) |
| K251108 | 2025-08-29 | 后续 VIO 3n；不同配置，不是本档案产品 | [V02](#v02) |
| K191234 | 2019-12-20 | 配套 APC 3 模块 | [V05](#v05) |

## 2. 技术架构与主机—耗材关系

这款平台的价值在通用器械、插座模块、脚踏、中性电极与 APC 3 的组合关系。官方只公开恒压、功率定量、火花识别和 NESSY 等高层能力，25M/s 测量如何变成具体控制动作仍未公开。

| 组件 | 公开角色 | 证据 |
|---|---|---|
| VIO 3 generator | 独立高频电外科主机；触屏、波形/Effect 设置 | [V01](#v01) |
| Footswitches | 单/双脚踏，部分带 ReMode 程序切换 | [V01](#v01) |
| Monopolar/Bipolar cables | 连接通用器械与 HF 输出 | [V01](#v01) |
| APC 3 + pressure reducer/probes | 氩等离子凝固模块与配件 | [V05](#v05) |
| VIO cart / fastening sets | 推车、吊顶与模块安装 | [V01](#v01) |

**未公开部分**：25M/s 测量数据、阻抗分类、功率映射、火花识别阈值与专有控制算法。

## 3. 核心参数与逐条证据

完整原文、文档版本、页码/表号和工程意义见对应 JSON。这里保留研发阅读所需的最小证据链。

| 参数 | 公开值 | 适用型号与条件 | 证据位置 |
|---|---|---|---|
| 高频电外科输出 | 单极/双极切割与凝血，含多种波形和 Effect 级别 | VIO 3；K190823；具体模式随配置与器械 | [V01](#v01)，510(k) Summary p1 — Device Description，A 级，verified |
| 发生器级别 | 400 W device class；高动态输出最高 8 A | VIO 3；官方产品页；不是每种模式均输出 400 W | [V04](#v04)，Official product page — optimized patented power supply，C 级，vendor_verified |
| 测量与输出控制 | 官方称每秒超过 25 million 次目标组织测量；恒压与功率定量、火花识别 | VIO 3；厂商公开原理；控制算法未公开 | [V04](#v04)，Official product page — Micro-processor / Constant voltage regulation / Spark Recognition，C 级，vendor_verified |
| 中性电极安全监测 | NESSY 动态监测患者阻抗和中性电极方向/接触 | VIO 3；官方产品页；具体报警阈值未公开 | [V04](#v04)，Official product page — Neutral Electrode Safety System，C 级，vendor_verified |
| 官方 GTIN | VIO 3 04050147015685；VIO 3n 04050147023741 | VIO 3 / 3n；Erbe 官方 GS1 产品码；不是 openFDA UDI 查询结果 | [V03](#v03)，Product Codes with GS1，A 级，verified |
| APC 3 模块兼容 | 氩气 0.1–8 L/min，按器械限制，0.1 L 步进；纯度 ≥99.998% | VIO 3 + APC 3；K191234；需兼容发生器、探头与压力调节器 | [V05](#v05)，510(k) Summary — Technical / Performance Data，A 级，verified |
| 工作流与安装 | 可装于推车/系统承载或吊顶；触屏教程、设置与操作信息 | VIO 3；K190823；A/C 电源线随附 | [V01](#v01)，510(k) Summary p1 — Device Description，A 级，verified |
| 服务连接 | 安全 WiFi 用于软件更新与 Erbe 服务 | VIO 3；官方产品页；K190823 称 WiFi 可用但默认停用且仅服务用途 | [V04](#v04)，Official product page — Software updates and improved service，C 级，vendor_verified |
| 内镜使用设置示例 | endoCUT I effect 1–2、duration 2、interval 2；forcedCOAG 4.5 或 6.1；sprayCOAG 1.2 | VIO 3 + DualKnife J；2022 ESD pilot 文献中的特定设置，不是通用推荐参数 | [V08](#v08)，Colorectal ESD setting，B 级，verified |
| 模式特定功率限制示例 | preciseSECT 65 W；swiftCOAG 120 W；forcedCOAG 50 W | VIO 3 + HybridKnife I-Type；2025 ex-vivo 实验设置；不是全平台最大输出 | [V09](#v09)，Knife, electrosurgical unit, and settings，B 级，verified |

## 4. 公开验证、论文与临床证据

K190823 提供电气、软件、功能和附件验证。大量 ESD 文献给出 VIO 3 的真实使用设置，但主要评价术式、刀具或牵引装置，不是发生器独立优效试验。2025 年空气/盐水实验则提醒研发人员，模式与负载条件会显著改变输出。

- **标准与功能验证**：IEC/ANSI AAMI 60601-1、60601-1-2、60601-2-2、60529、62304、62366、60601-1-6、ISO 15223-1、IEC 17664、ISO 10993-1、ISTA 2A。（[V01](#v01)）
- **性能测试**：输出/模式比较、组织测试、接触质量监测、容性耦合与附件测试。（[V01](#v01)）
- **后续 VIO 3n 验证**：功能/设计控制、并列组织测试、EMC、电气安全、软件与网络安全；只作代际区分，不回写 VIO 3。（[V02](#v02)）

### 论文

**Effectiveness of a multi-loop traction device for colorectal endoscopic submucosal dissection performed by trainees: a pilot study**

- 关系：VIO 3 设置明确，评价牵引装置而非 VIO 3 本身
- 结果：26 例；MLTD 组与专家对照组在手术时间、解剖速度和穿孔方面无显著差异；MLTD 自完成率 100%。
- 边界：单中心、回顾性、小样本、非随机；不能据此证明 VIO 3 优效。

**Different behavior of electrosurgical currents between air and saline immersion therapeutic endoscopy**

- 关系：VIO 3 + HybridKnife I-Type 离体电流/组织效应实验
- 结果：给出空气与盐水环境下阻抗、峰值电压和功率差异，以及模式特定限值。
- 边界：离体实验，不是人体临床结果；实验设置不能视为推荐临床参数。

## 5. 上市后安全信号

- MAUDE 精确品牌查询：85 条（[V06](#v06)）。品牌级报告计数，不是故障率或因果结论。
- 召回查询：HTTP 404 No matches found；仅限精确查询，不等于无召回。（[V07](#v07)）

## 6. 耗材与商业模式

成本不能只问 VIO 3 整机价。插座模块、线缆、脚踏、APC 3、探针和氩气都影响配置与每例成本。应按实际配置和年使用量拆分，不把高级模块写成默认标配。

- 已核实：主机+可更换插座模块+脚踏+APC 模块+通用器械构成平台生态；软件与 ReMode 支持配置。
- 未核实：主机、模块、线缆、APC 探针和氩气采购价、单次手术成本、维护费用与利润率。
- 价格线索交接：产业深度 Agent：成本需拆为主机、插座模块、脚踏、线缆、APC 模块、探针和氩气，不能只问 VIO 3 整机价。

## 7. 研发人员下一步该查什么

### 25M/s 测量如何影响不同负载下的输出？

当前证据：官方只给测量频率、恒压/火花控制概念，未公开算法。

下一步：以空气/盐水、不同阻抗和模式的受控台架数据验证，而非宣传语推断。

### VIO 3 与 3n 应如何分代？

当前证据：K251108 证明 3n 有五种配置与输出/接口差异，GTIN 亦不同。

下一步：另建 3n 档案，不将配置 Fire 等完整模式写回 VIO 3。

### 平台成本如何计算？

当前证据：主机、插座模块、线缆、APC 与氩气都是成本变量。

下一步：按配置和年使用量拆分采购/维护/气体/耗材成本。

## 8. 冲突与资料缺口

- **400 W 与模式限值**：400 W 是设备级别，不代表所有模式最大输出；文献示例限值为 50/65/120 W。
- **VIO 3 与 3n**：3n 是后续不同代际，不同 GTIN 和配置，不能混用。
- **UDI 未检出**：openFDA 精确查询未命中不等于没有 UDI；Erbe 官方 GS1 GTIN 作为独立身份源。

### 尚未公开或本轮未取得

- 完整模式—Effect—功率映射表
- 25M/s 测量和控制算法
- 完整附件兼容清单与软件版本
- 各地区当前采购价与维护费
- 专利—产品对应关系
- 产品级 MAUDE 故障模式

## 9. 来源索引

<a id="v01"></a>**V01 · [FDA 510(k) K190823 — Erbe ESU Model VIO 3 with Accessories](https://www.accessdata.fda.gov/cdrh_docs/pdf19/K190823.pdf)**  
FDA；510k_summary；A 级；版本 K190823。Initial VIO 3 identity and system architecture, intended use and standards verification.

<a id="v02"></a>**V02 · [FDA 510(k) K251108 — Erbe ESU Model VIO 3n with Accessories](https://www.accessdata.fda.gov/cdrh_docs/pdf25/K251108.pdf)**  
FDA；510k_summary；A 级；版本 K251108。Successor VIO 3n, 2025-08-29; different configurations and maximum output, not evidence to backfill VIO 3.

<a id="v03"></a>**V03 · [Erbe Product Codes with GS1 — VIO 3 and VIO 3n](https://en.erbe-med.com/en-en/erbe-service/product-codes/?cHash=64f0a60b8191aeb67b62795d1025cc8d&tx_erbeclassification_classifications%5BshowAll%5D=1)**  
Erbe；official_gtin_registry；A 级；版本 Official GS1 product-code list。Official GS1 GTIN 04050147015685 for VIO 3 and 04050147023741 for VIO 3n; not openFDA UDI.

<a id="v04"></a>**V04 · [Erbe US — VIO 3 official product page](https://us.erbe-med.com/us-en/products/electrosurgery/vior-3/)**  
Erbe；official_product_page；C 级。Manufacturer states 400 W device class, >25 million measurements/s, power/spark control, NESSY and secured WiFi service; accessed 2026-12-23.

<a id="v05"></a>**V05 · [FDA 510(k) K191234 — APC 3 Argon Plasma Coagulation Unit](https://www.accessdata.fda.gov/cdrh_docs/pdf19/K191234.pdf)**  
FDA；510k_summary；A 级；版本 K191234。APC 3 modular compatibility, argon flow 0.1–8 L/min and gas purity ≥99.998%.

<a id="v06"></a>**V06 · [openFDA MAUDE — VIO 3 exact brand query](https://api.fda.gov/device/event.json?search=device.brand_name:%22VIO%203%22&limit=20)**  
FDA openFDA；maude；B 级；版本 openFDA last_updated 2026-12-09。Eighty-five brand-level reports at execution; not incidence or causality; source last_updated 2026-12-09.

<a id="v07"></a>**V07 · [openFDA Recall — VIO 3 exact product-description query](https://api.fda.gov/device/recall.json?search=product_description:%22VIO%203%22&limit=20)**  
FDA openFDA；recall_query；B 级；版本 query executed 2026-12-23。HTTP 404 No matches found for this exact query; not proof of no recalls.

<a id="v08"></a>**V08 · [PubMed/PMC PMID 35715564 — Multi-loop traction ESD pilot](https://pmc.ncbi.nlm.nih.gov/articles/PMC9205909/)**  
Scientific Reports / PMC；clinical_paper；B 级；版本 PMID 35715564; DOI 10.1038/s41598-022-14407-3。Retrospective pilot, 26 patients; VIO 3 settings documented; evaluates MLTD, not VIO 3 itself.

<a id="v09"></a>**V09 · [Scientific Reports 2025 — Electrosurgical currents in air vs saline immersion](https://www.nature.com/articles/s41598-024-83503-3.pdf)**  
Scientific Reports；engineering_paper；B 级；版本 DOI 10.1038/s41598-024-83503-3。Ex-vivo laboratory comparison using VIO 3 REF 10160-000; not human clinical validation.

<a id="v10"></a>**V10 · [openFDA UDI — Erbe exact company and VIO 3 / 3n model queries](https://api.fda.gov/device/udi.json?search=company_name:Erbe%20AND%20version_or_model_number:%22VIO%203%22&limit=50)**  
FDA openFDA；udi_query；B 级；版本 query executed 2026-12-23。Exact company+model query returned HTTP 404 no matches; absence in this query is not proof of no UDI. Erbe GS1 GTIN is recorded separately in V03.

## 交付边界

Research-only additive files. No production database, public template, deployment or common PDF generator modified.

机器可读档案：`docs/data/surgical-flagships/erbe-vio-3.json`。验收：`python3 verifier/v19/verify.py`。
