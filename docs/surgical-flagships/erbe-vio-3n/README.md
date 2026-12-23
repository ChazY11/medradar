# Erbe VIO 3n 高频电外科发生器

**英文正式名称**：Erbe ESU Model VIO 3n with Accessories  
**产品 ID**：`SURG-VIO3N-001`  
**研究状态**：第三批研究完成；尚未接入生产网站、数据库或公共 PDF 流水线。

> 证据口径：A 为监管/注册一手资料，B 为论文或限定范围证据，C 为厂商页面/资料。厂商对比不等于独立临床优效；MAUDE 报告数不等于故障率。

## 30 秒结论

VIO 3n 是 VIO 3 的后续代际，提供 Fire、Water、Metal、Timber、Stone 五种配置。endoCUT U 面向水下应用，K251108 增加软件与网络安全验证。它不能只被写成“VIO 3 的 400 W 升级版”。

## 1. 产品身份与监管锚点

- 制造商：Erbe Elektromedizin GmbH
- 集团：Erbe
- 当前公开状态：K251108 已获批；后续配置 Fire/Water/Metal/Timber/Stone 分开记录

| 监管记录 | 日期 | 范围 | 来源 |
|---|---|---|---|
| K251108 | 2025-08-29 | Erbe ESU Model VIO 3n with Accessories | [N01](#n01) |
| K191234 | 2019-12-20 | 配套 APC 3 模块 | [N04](#n04) |

## 2. 技术架构与主机—耗材关系

五种配置决定可用模式与 Effect 级别。Fire 含全部功能，其余配置缩减。APC 3 模块、ECB 接口、物理控制与安装方式仍需按具体配置核对，完整模式—功率表尚未公开。

| 组件 | 公开角色 | 证据 |
|---|---|---|
| VIO 3n generator | 新一代 HF 主机；五种配置、触屏与物理控制 | [N01](#n01) |
| Footswitches / neutral electrode | 激活与中性电极安全相关附件 | [N01](#n01) |
| APC 3 + probes | 氩等离子模块、流量/纯度与探针 | [N04](#n04) |
| ECB connections | Erbe 模块通信与系统承载 | [N01](#n01) |

**未公开部分**：各配置完整模式与功率表、25M/s 或同类测量机制、阻抗分类和控制算法。

## 3. 核心参数与逐条证据

完整原文、文档版本、页码/表号和工程意义见对应 JSON。这里保留研发阅读所需的最小证据链。

| 参数 | 公开值 | 适用型号与条件 | 证据位置 |
|---|---|---|---|
| 高频切割与凝血 | 单极/双极切割和凝血，含多种波形和 Effect 级别 | VIO 3n；K251108；具体模式随五种配置 | [N01](#n01)，510(k) Summary p2 — Device Description，A 级，verified |
| 五种配置 | Fire、Water、Metal、Timber、Stone；Fire 含全部模式，其余为缩减配置 | VIO 3n；K251108；配置随专科流程 | [N01](#n01)，510(k) Summary p2 — Device Description，A 级，verified |
| 水下切割模式 | endoCUT U，面向水下应用的新模式 | VIO 3n；2025 发布资料；不是 VIO 3 既有模式 | [N03](#n03)，Launch release — Five configurations，C 级，vendor_verified |
| 官方 GTIN | 04050147023741 | VIO 3n；Erbe 官方 GS1；与 VIO 3 的 04050147015685 不同 | [N02](#n02)，Product Codes with GS1，A 级，verified |
| 功率限定与 Effect | 每个 Effect 级别对应定义的最大输出功率和电压限制；具体数值随配置 | VIO 3n；K251108；不能把 400 W 设备级别当所有模式输出 | [N01](#n01)，510(k) Summary p2 — Device Description，A 级，verified |
| APC 模块兼容 | 兼容 APC 3；氩气流量 0.1–8 L/min，纯度 ≥99.998% | VIO 3n + APC 3；K191234 与 K251108 兼容描述 | [N04](#n04)，510(k) Summary — Technical / Performance Data，A 级，verified |
| 安装与接口 | 推车/系统承载或吊顶；物理电源/器械/中性电极接口与 ECB 模块接口 | VIO 3n；K251108；含少量物理控制件 | [N01](#n01)，510(k) Summary p2 — Device Description，A 级，verified |
| 软件与网络安全验证 | 软件验证增强文档级；网络安全按 FDA 指南评估 | VIO 3n；K251108；未公开具体测试值 | [N01](#n01)，510(k) Summary p5 — Non-clinical performance testing，A 级，verified |
| 性能验证 | 功能/设计控制、并列组织测试、EMC、电气安全和软件验证 | VIO 3n；K251108；不是独立人体临床试验 | [N01](#n01)，510(k) Summary p4–5 — Non-clinical performance testing，A 级，verified |
| 上市后单例边界 | 一例角膜溃疡报告，制造商未发现设备异常且无法确定原因；另有一条 Death 类型记录，均未裁定因果 | VIO 3n；MDR 50840905 与品牌查询；不能推算总体风险 | [N06](#n06)，Event Description and Additional Manufacturer Narrative，B 级，limited |

## 4. 公开验证、论文与临床证据

K251108 提供功能、并列组织、EMC、电气、软件和网络安全验证。当前只有两条 MAUDE 报告，一例角膜溃疡无法定因，另为 Death 类型，均不能用来推算总体风险或证明器械安全。

- **功能与组织验证**：功能/设计控制和并列组织测试，验证不同配置的技术特征不降低安全有效性。（[N01](#n01)）
- **EMC/电气/软件/网络安全**：IEC 60601-1-2、IEC 60601-1、IEC 60601-2-2、IEC 62304 和 FDA 软件/网络安全指南。（[N01](#n01)）

## 5. 上市后安全信号

- MAUDE 精确品牌查询：2 条（[N05](#n05)）。仅两条品牌级报告，Death/Injury 类型不等于因果或发生率。
- 召回查询：HTTP 404 No matches found；仅限精确查询，不等于无召回。（[N07](#n07)）

## 6. 耗材与商业模式

成本分析必须先分配置，再拆主机、模块、线缆、APC 和氩气。把 Fire 当默认配置会高估功能与成本，把所有 3n 当同一硬件也会误判耗材兼容。

- 已核实：五种配置与模块生态；软件/网络安全验证、endoCUT U 与 APC 兼容已公开。
- 未核实：各配置采购价、主机与模块报价、维护费用、单次手术成本、在役配置与软件版本。
- 价格线索交接：产业深度 Agent：先按 Fire/Water/Metal/Timber/Stone 区分配置，再拆主机、模块、线缆、APC 和氩气成本。

## 7. 研发人员下一步该查什么

### 五种配置各自的模式和功率上限是什么？

当前证据：K251108 只给配置数量和 Effect 级限值原则，未给完整映射。

下一步：取得对应配置 IFU，建立 Fire/Water/Metal/Timber/Stone 对照表。

### endoCUT U 在水下如何改变输出和组织效应？

当前证据：发布资料只说明新模式，未公开参数和独立结果。

下一步：以水下/空气对照台架验证阻抗、电压、功率与热效应。

### VIO 3n 的 MAUDE 报告说明什么？

当前证据：仅两条，一例角膜溃疡无法定因，另为 Death 类型。

下一步：不做总体风险判断，保留单例并跟踪后续记录。

## 8. 冲突与资料缺口

- **VIO 3 与 3n**：不同 GTIN 和配置，不能将 VIO 3 的参数或模式直接写入 3n。
- **400 W 级别与模式限值**：K251108 不给统一最大输出，必须按具体配置和 Effect 级别。
- **上市后单例**：一例角膜溃疡无法定因，Death 类型不等于器械导致死亡；都不能推算总体风险。

### 尚未公开或本轮未取得

- 五种配置完整模式与功率表
- endoCUT U 参数和独立验证
- 完整附件兼容清单与软件版本
- 独立产品级人体研究
- 采购价与维护费
- 专利—产品对应关系
- VIO 3n UDI 其他公开注册路径

## 9. 来源索引

<a id="n01"></a>**N01 · [FDA 510(k) K251108 — Erbe ESU Model VIO 3n with Accessories](https://www.accessdata.fda.gov/cdrh_docs/pdf25/K251108.pdf)**  
FDA；510k_summary；A 级；版本 K251108。VIO 3n identity, five configurations, HF cutting/coagulation, software and cybersecurity verification.

<a id="n02"></a>**N02 · [Erbe Product Codes with GS1 — VIO 3n](https://en.erbe-med.com/en-en/erbe-service/product-codes/?cHash=64f0a60b8191aeb67b62795d1025cc8d&tx_erbeclassification_classifications%5BshowAll%5D=1)**  
Erbe；official_gtin_registry；A 级；版本 Official GS1 product-code list。Official GTIN 04050147023741 for VIO 3n; not openFDA UDI.

<a id="n03"></a>**N03 · [Erbe / Business Wire — VIO 3n and VIO seal launch](https://www.businesswire.com/news/home/20250425843193/en/)**  
Erbe / Business Wire；launch_press_release；C 级；版本 2025-04-25。Five configurations Fire, Water, Metal, Timber, Stone; endoCUT U underwater mode and specialty workflows.

<a id="n04"></a>**N04 · [FDA 510(k) K191234 — APC 3 Argon Plasma Coagulation Unit](https://www.accessdata.fda.gov/cdrh_docs/pdf19/K191234.pdf)**  
FDA；510k_summary；A 级；版本 K191234。APC 3 module compatibility, flow 0.1–8 L/min and gas purity ≥99.998%.

<a id="n05"></a>**N05 · [openFDA MAUDE — VIO 3n exact brand query](https://api.fda.gov/device/event.json?search=device.brand_name:%22VIO%203n%22&limit=20)**  
FDA openFDA；maude；B 级；版本 openFDA last_updated 2026-12-09。Two brand-level reports at execution; one Death and one Injury; not incidence or causality; source last_updated 2026-12-09.

<a id="n06"></a>**N06 · [FDA MAUDE MDR 50840905 — VIO 3n corneal ulcer report](https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfmaude/detail.cfm?mdrfoi__id=50840905&pc=GEI)**  
FDA MAUDE；maude_case；B 级；版本 MDR 50840905 / report 9610614-2026-00148。Single injury report after blepharoplasty; manufacturer found no equipment anomaly and could not determine cause.

<a id="n07"></a>**N07 · [openFDA Recall — VIO 3n exact product-description query](https://api.fda.gov/device/recall.json?search=product_description:%22VIO%203n%22&limit=20)**  
FDA openFDA；recall_query；B 级；版本 query executed 2026-12-23。HTTP 404 No matches found for this exact query; not proof of no recalls.

<a id="n08"></a>**N08 · [openFDA UDI — Erbe exact company and VIO 3n model query](https://api.fda.gov/device/udi.json?search=company_name:Erbe%20AND%20version_or_model_number:%22VIO%203n%22&limit=50)**  
FDA openFDA；udi_query；B 级；版本 query executed 2026-12-23。Exact company+model query returned HTTP 404 no matches; absence is not proof of no UDI. Erbe GS1 GTIN is recorded separately in N02.

## 交付边界

Research-only additive files. No production database, public template, deployment or common PDF generator modified.

机器可读档案：`docs/data/surgical-flagships/erbe-vio-3n.json`。验收：`python3 verifier/v20/verify.py`。
