# Ethicon GEN11 外科能量发生器

**英文正式名称**：Ethicon Generator G11 (GEN11) Surgical Energy Generator  
**产品 ID**：`SURG-GEN11-001`  
**研究状态**：首批研究完成；尚未接入生产网站、数据库或公共 PDF 流水线。

> 证据口径：A 为监管/注册一手资料，B 为论文或限定范围证据，C 为厂商页面/资料。厂商对比不等于独立临床优效；MAUDE 报告数不等于故障率。

## 30 秒结论

GEN11 不是一把“超声刀”，而是同时驱动 HARMONIC 超声与 ENSEAL 高级双极器械的主机。公开监管记录把主机、软件版本、转接件与具体耗材绑在一起：2011 年初代 K101990，2014 年为 Scallop 调整专用输出，2020 年 K200841 对应软件 2018-1。Adaptive Tissue Technology 只公开到识别/监测器械、调节输出和声音反馈这一层，专有算法没有公开。

## 1. 产品身份与监管锚点

- 制造商：Ethicon Endo-Surgery, LLC
- 集团：Johnson & Johnson MedTech
- 当前公开状态：J&J 官方产品页仍列示；在役设备软件版本需逐台核实

| 监管记录 | 日期 | 范围 | 来源 |
|---|---|---|---|
| K101990 | 2011-06-13 | ETHICON ENDO-SURGERY GENERATOR G11, MODEL GEN11 | [G01](#g01) |
| K141122 | 2014-09-15 | HARMONIC Scallop Blade + Generator G11 software 2013_1 | [G05](#g05) |
| K200841 | 2020-05-11 | HARMONIC 1100 + Generator G11 software 2018-1 | [G02](#g02) |

- UDI-DI：`20705036013959`（[G03](#g03)）

## 2. 技术架构与主机—耗材关系

这款产品的研发价值在平台边界。GEN11 主机、HGA11/EGA11 转接件、手柄与刀头不是可以随意互换的通用件。K200841 明确系统不用于未经授权的器械；K141122 的 60 W 也只是 Scallop 的专用条件。把所有 HARMONIC 器械都写成 60 W，或者把 ENSEAL 的参数填进 HARMONIC，都是身份错误。

| 组件 | 公开角色 | 证据 |
|---|---|---|
| GEN11 | 双能量主机；触屏；器械识别与功率输出 | [G01](#g01)、[G02](#g02) |
| HGA11 / EGA11 | 分别连接 HARMONIC / ENSEAL 旧款器械 | [G02](#g02) |
| CRT11 / FSW11 / GEN11VK | 推车、脚踏开关、输出验证键 | [G09](#g09) |
| HARMONIC / ENSEAL 器械 | 专用一次性或可复用器械，具体手柄与耗材要求随型号 | [G04](#g04) |

**未公开部分**：ATT 组织/器械状态变量、采样与滤波、控制律、功率映射表、报警阈值和专有算法源代码。

## 3. 核心参数与逐条证据

完整原文、文档版本、页码/表号和工程意义见对应 JSON。这里保留研发阅读所需的最小证据链。

| 参数 | 公开值 | 适用型号与条件 | 证据位置 |
|---|---|---|---|
| 双能量输出 | ENSEAL 射频双极与 HARMONIC 超声两类器械 | GEN11；开放或腹腔镜通用及妇科手术；具体适应证随器械 | [G01](#g01)，510(k) Summary — Device Description / Indications for Use，A 级，verified |
| 接口与旧器械连接 | 触屏；单一器械插座；HGA11 接 HARMONIC，EGA11 接 ENSEAL | GEN11；HGA11；EGA11；旧款器械需对应连接器；并非所有器械均直连 | [G02](#g02)，510(k) Summary p3 — Device Description Generator G11，A 级，verified |
| UDI 与使用属性 | Primary DI 20705036013959；非一次性；Rx | GEN11；openFDA 精确型号记录；UDI 不提供灭菌字段 | [G03](#g03)，openFDA UDI result，A 级，verified |
| 软件版本 | 2018-1 | GEN11（K200841 对应版本）；K200841；官方 EMEA 产品页同版；不代表所有在役设备已升级 | [G02](#g02)，510(k) Summary p3–4 — Generator G11 Technological Characteristics，A 级，verified |
| Adaptive Tissue Technology 公开边界 | 识别并监测器械，调节功率输出并向用户提供声音反馈；专有算法未公开 | GEN11 与支持 ATT 的器械；K200841 高层功能描述；无算法、采样频率或控制律公开 | [G02](#g02)，510(k) Summary p2 — HARMONIC 1100 Device Description，A 级，verified |
| Scallop 专用功率条件 | 软件 2013_1 起最大超声输出 60 W，仅对应 HARMONIC Scallop Blade | HARMONIC Scallop Blade + GEN11；K141122 特定器械；不得外推为所有 HARMONIC 器械恒定输出 | [G05](#g05)，510(k) Summary p2 — Generator G11，A 级，verified |
| 授权器械边界 | 仅经验证/确认的 Ethicon 及授权制造商器械；非授权器械不在设计使用范围 | GEN11 系统；K200841 明确系统兼容边界 | [G02](#g02)，510(k) Summary p3 — Device Description Generator G11，A 级，verified |
| 绝育相关禁忌 | 未证明可用于绝育手术或输卵管凝固；不得用于这些操作 | GEN11 + ENSEAL/HARMONIC；与具体器械共同使用时的标签限制 | [G01](#g01)，Indications for Use，A 级，verified |
| 主机尺寸与重量 | 35.0 × 35.5 × 13.6；5.9 | GEN11；厂商 Biomed 技术资料索引；本轮未取得完整 PDF 原文，限制作布局参考 | [G10](#g10)，Biomed Technical Information Guide — Weight / Overall dimensions（索引片段），C 级，limited |
| 电气输入 | 100–240；50/60；500 | GEN11；厂商技术资料索引片段；待完整原文与铭牌复核 | [G10](#g10)，Biomed Technical Information Guide — Input Power（索引片段），C 级，limited |

## 4. 公开验证、论文与临床证据

临床部分保留一项 2018 年单中心随机研究：72 名乳腺癌患者使用 HARMONIC Focus + GEN11 或传统电灼。研究报告了血液损失、引流量和血清肿等差异，但手术时间更长。它回答的是特定器械在特定手术中的系统表现，不能拆成“GEN11 主机独立优效”。

- **软件与设计验证**：K200841 对软件 2018-1 的 minor design modifications 提供验证；基本技术特征与 predicate 相同。（[G02](#g02)）
- **专用输出验证**：K141122 对 Scallop 的 bench、急性及 30 天动物研究；60 W 条件只适用于该器械。（[G05](#g05)）
- **维护验证**：GEN11VK 输出验证键在官方附件清单中列示；具体周期以最新 IFU 为准。（[G09](#g09)）

### 论文

**A novel technique of harmonic tissue dissection reduces seroma formation after modified radical mastectomy compared to conventional electrocautery**

- 关系：HARMONIC Focus + GEN11 单中心随机对照研究
- 结果：Harmonic 组血液损失、总引流量、拔管时间与拔管后血清肿较低；手术时间更长（2.63±0.41 h vs 1.75±0.26 h）。
- 边界：特定器械与手术，不是 GEN11 独立效应；单中心、小样本，作者声明无商业利益冲突。

## 5. 上市后安全信号

- MAUDE 精确品牌查询：1 条（[G07](#g07)）。品牌级报告计数，不是故障率或因果结论。
- 召回查询：HTTP 404 No matches found；仅限所执行精确查询，不等于无召回。（[G08](#g08)）
- 范围提醒：以 GEN11 字样出现的第三方再处理耗材召回归耗材厂商，不应自动归为 Ethicon 主机召回。

## 6. 耗材与商业模式

商业模式应按资本主机、转接件/手柄、一次性或复用器械分层。公开资料不足以计算单次手术成本，更没有可核验的利润率。真正有用的下一步是把每类硬件的采购价与年手术量放进同一模型，而不是引用一个“超声刀价格”。

- 已核实：GEN11 是资本主机，HARMONIC/ENSEAL 器械和转接件构成配套生态；官方产品页显示主机与附件分列。
- 未核实：各耗材采购价、主机折旧、单次手术成本、利润率、医院实际装机量与耗材绑定程度。
- 价格线索交接：产业深度 Agent：按 GEN11 主机、HGA11/EGA11、手柄和具体耗材分别询价，禁止打包价拆成虚构单价。

## 7. 研发人员下一步该查什么

### ATT 的输入到底是器械识别、输出阻抗还是其他反馈？

当前证据：K200841 仅公开识别/监测器械、调节输出与声音反馈。

下一步：以专利族和维修手册功能测试为线索，不能反推专有控制律。

### 同一 GEN11 在不同耗材上如何改变功率曲线？

当前证据：K141122 证实 Scallop 专用 60 W；其他耗材需逐份 IFU。

下一步：建立型号—软件—连接器—手柄—输出条件矩阵。

### 平台商业价值如何量化？

当前证据：主机与耗材生态公开，但成本/利润未公开。

下一步：收集主机、手柄、连接器与单把耗材采购价，按年手术量做敏感性分析。

## 8. 冲突与资料缺口

- **最大功率**：K141122 的 60 W 为 Scallop 专用，不等于 GEN11 全部输出模式恒定 60 W。
- **技术资料完整性**：尺寸、重量和电气输入来自官方技术资料索引片段，标 limited；完整 PDF 未取得。

### 尚未公开或本轮未取得

- 完整最新 operator IFU 与 Biomed 指南原文页码
- 全部兼容耗材及软件版本矩阵
- ATT 专有算法、组织反馈变量与控制参数
- 各国家/地区当前销售与在役软件状态
- 专利—产品对应关系
- 政府采购价与真实单次手术成本
- 产品级 MAUDE 的型号和软件版本分层

## 9. 来源索引

<a id="g01"></a>**G01 · [FDA 510(k) K101990 — Ethicon Endo-Surgery Generator G11](https://www.accessdata.fda.gov/cdrh_docs/pdf10/K101990.pdf)**  
FDA；510k_summary；A 级；版本 K101990。Initial generator clearance; decision 2011-06-13; GEI/HGI/LFL in clearance letter.

<a id="g02"></a>**G02 · [FDA 510(k) K200841 — HARMONIC 1100 Shears and Generator G11](https://www.accessdata.fda.gov/cdrh_docs/pdf20/K200841.pdf)**  
FDA；510k_summary；A 级；版本 K200841。Generator software 2018-1; dual-energy platform, ATT, HGA11/EGA11 and unauthorized-device boundary.

<a id="g03"></a>**G03 · [openFDA UDI — GEN11 exact model](https://api.fda.gov/device/udi.json?search=version_or_model_number:GEN11&limit=25)**  
FDA openFDA；udi；A 级；版本 openFDA last_updated 2026-12-01。One exact model record; primary DI 20705036013959; reusable, Rx; source last_updated 2026-12-01.

<a id="g04"></a>**G04 · [J&J MedTech — ETHICON GEN11 Generator official product page](https://www.jnjmedtech.com/en-US/product/ethicon-gen11-generator)**  
J&J MedTech / Ethicon；official_product_page；C 级；版本 223143.1。Current manufacturer feature and compatibility description; accessed 2026-12-23.

<a id="g05"></a>**G05 · [FDA 510(k) K141122 — HARMONIC Scallop Blade and Generator G11](https://www.accessdata.fda.gov/cdrh_docs/pdf14/K141122.pdf)**  
FDA；510k_summary；A 级；版本 K141122。Software 2013_1 and 60 W maximum only for the Scallop Blade use case; hardware unchanged.

<a id="g06"></a>**G06 · [PubMed PMID 29796089 — Harmonic dissection RCT in mastectomy](https://pubmed.ncbi.nlm.nih.gov/29796089/)**  
PubMed / Patient Safety in Surgery；clinical_paper；B 级；版本 PMID 29796089; DOI 10.1186/s13037-018-0155-3。Single-centre randomized study, 72 women; HARMONIC Focus plus GEN11, not generator-alone evidence.

<a id="g07"></a>**G07 · [openFDA MAUDE — GENERATOR G11 exact brand query](https://api.fda.gov/device/event.json?search=device.brand_name:%22GENERATOR%20G11%22&limit=1)**  
FDA openFDA；maude；B 级；版本 openFDA last_updated 2026-12-09。Exact brand query returned one report at execution; not incidence or causality; source last_updated 2026-12-09.

<a id="g08"></a>**G08 · [openFDA Recall — GENERATOR G11 exact product-description query](https://api.fda.gov/device/recall.json?search=product_description:%22GENERATOR%20G11%22&limit=10)**  
FDA openFDA；recall_query；B 级；版本 query executed 2026-12-23。HTTP 404 No matches found for this exact query; negative result is not proof of no recalls.

<a id="g09"></a>**G09 · [J&J MedTech EMEA — ETHICON GEN11 Generator specifications](https://www.jnjmedtech.com/en-EMEA/product/ethicon-gen11-generator)**  
J&J MedTech / Ethicon；official_product_page；C 级；版本 259644-231006。Software 2018-1, GEN11/CRT11/FSW11/HGA11/EGA11/GEN11VK; current page accessed 2026-12-23.

<a id="g10"></a>**G10 · [ETHICON GEN11 Generator Biomed Technical Information Guide](https://www.jnjmedtech.com/system/files/pdf/ETHICON-GEN11-Generator-Biomed-Technical-Information-Guide-029045-171128.pdf)**  
J&J MedTech / Ethicon；official_technical_pdf；C 级；版本 029045-171128。Official document located through J&J product resources; direct full-text retrieval failed in this environment, so dimensions/electrical values remain limited, not A-grade verified.

## 交付边界

Research-only additive files. No production database, public template, deployment or common PDF generator modified.

机器可读档案：`docs/data/surgical-flagships/ethicon-gen11.json`。验收：`python3 verifier/v18/verify.py`。
