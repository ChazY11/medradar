# Applied Medical Voyant 智能电外科能量系统

**英文正式名称**：Applied Medical Voyant Intelligent Energy System  
**产品 ID**：`SURG-VOYANT-001`  
**研究状态**：首批研究完成；尚未接入生产网站、数据库或公共 PDF 流水线。

> 证据口径：A 为监管/注册一手资料，B 为论文或限定范围证据，C 为厂商页面/资料。厂商对比不等于独立临床优效；MAUDE 报告数不等于故障率。

## 30 秒结论

Voyant 是复用主机加一次性器械的系统。EA030 同时支持单极、标准双极和高级双极，器械内置软件脚本并采用插入识别，主机无网络连接。7 mm 是标签边界，不是所有组织都获得相同密封的承诺。

## 1. 产品身份与监管锚点

- 制造商：Applied Medical Resources Corporation
- 集团：Applied Medical
- 当前公开状态：Applied Medical 官方 EA030 与订购页仍列示，具体市场可用性随地区

| 监管记录 | 日期 | 范围 | 来源 |
|---|---|---|---|
| K252412 | 2025-10-31 | Voyant Electrosurgical Generator (EA030) | [A01](#a01) |
| K222284 | 2022-10-14 | Maryland EB212/213/214 | [A02](#a02) |
| K201212 | 2020-06-05 | Open Fusion and 5mm Fusion | [A03](#a03) |
| K202818 | 2021-12-16 | Fine Fusion EB230 | [A04](#a04) |
| K252740 | 2025-11-04 | 当前 Open Fusion EB240 | [A05](#a05) |

### 型号与 UDI 对照

| 型号 | Primary DI |
|---|---|
| EA030 | 00607915146467 |
| EB212 | 00607915140793 |
| EB213 | 00607915140809 |
| EB214 | 00607915140816 |
| EB240 | 00607915138455 |
| EB230 | 00607915138240 |

## 2. 技术架构与主机—耗材关系

EA030 的研发重点是器械内置软件与耗材代际。Maryland 单步激活、Open 和 Fine 各有明确场景和长度配置，软件脚本、插头、密封周期和保质期会一起变化。不能只按产品名判断耗材兼容。

| 组件 | 公开角色 | 证据 |
|---|---|---|
| EA030 generator | 复用主机；单极、标准双极与高级双极；无网络连接 | [A01](#a01) |
| Maryland EB212/213/214 | 单步激活一次性弯钳，37/44/23 cm | [A02](#a02)、[A07](#a07)、[A10](#a10) |
| Open EB240 | 开放手术一次性器械，20 cm | [A03](#a03)、[A05](#a05)、[A08](#a08)、[A10](#a10) |
| Fine EB230 | 开放及头颈部手术一次性器械，19.3 cm | [A04](#a04)、[A08](#a08)、[A10](#a10) |
| EA031/EA032 footswitches / EX150 cart | 单极/双极脚踏与推车 | [A09](#a09)、[A10](#a10) |

**未公开部分**：组织特征变量、阻抗—能量映射、密封周期参数、算法版本比较和组织类别判定逻辑。

## 3. 核心参数与逐条证据

完整原文、文档版本、页码/表号和工程意义见对应 JSON。这里保留研发阅读所需的最小证据链。

| 参数 | 公开值 | 适用型号与条件 | 证据位置 |
|---|---|---|---|
| EA030 三种能量模式 | 单极、标准双极和 Voyant 高级双极 | EA030；K252412；高级双极用于开放和微创手术 | [A01](#a01)，Indications for Use — Advanced Bipolar，A 级，verified |
| 高级双极血管闭合 | 高级双极器械用于结扎至多且包括 7 mm 血管及组织束 | EA030 + Voyant advanced bipolar devices；具体耗材 IFU 决定开放/腹腔镜场景 | [A01](#a01)，Indications for Use — Advanced Bipolar，A 级，verified |
| 器械识别与软件位置 | 插入式连接识别器械；软件脚本内置于器械而非主机；主机无网络连接 | EA030；K252412；区别于 FT10 的 RFID+主机软件+网络 | [A01](#a01)，Technological Differences，A 级，verified |
| Maryland 单步激活 | EB212/213/214 三种型号；枪式手柄、扳机闭合、按钮激活、机械刀片 | Maryland EB212/213/214；K222284；单步激活，单患者使用 | [A02](#a02)，510(k) Summary p2 — Technological Characteristics，A 级，verified |
| Open/Fine 使用场景 | Open 用于开放手术；Fine 另明确包含头颈部开放手术 | Open EB240；Fine EB230；K201212/K202818/K252740；不能互换场景标签 | [A04](#a04)，Indications for Use，A 级，verified |
| 主机机械规格 | 47.6 × 38.1 × 18.5；11.3 | EA030；官方规格页：深×宽×高 | [A09](#a09)，EA030 Voyant Electrosurgical Generator Specifications，C 级，vendor_verified |
| 主机额定功率范围 | 29–375 VA，允差 ±18.75 VA | EA030；官方规格页；不是高级双极实际密封功率 | [A09](#a09)，EA030 Voyant Electrosurgical Generator Specifications，C 级，vendor_verified |
| 电压与电流范围 | Normal 15–150 Vrms/0.5–8 Arms；High 150–300 Vrms/0.5–4 Arms | EA030；官方规格页；含相应允差 | [A09](#a09)，EA030 Voyant Electrosurgical Generator Specifications，C 级，vendor_verified |
| 启动与输出验证 | 每次启动自动校准/验证；输出验证可按键执行并显示结果 | EA030；官方产品页；未公开具体测试值 | [A09](#a09)，Features — Enhanced Safety and Reliability / Easy Preventive Maintenance，C 级，vendor_verified |
| 耗材长度配置 | Maryland 37/44/23 cm；Open 20 cm；Fine 19.3 cm | EB212/213/214；EB240；EB230；官方订购页；长度是配置，不拆成独立旗舰 | [A10](#a10)，Voyant Intelligent Energy System — Laparoscopic and Open Surgery Devices，C 级，vendor_verified |
| 软件与代际变化 | 软件脚本、插头和密封周期更新；5mm Fusion 保质期由 18 延至 36 个月，Fine 由 6 延至 36 个月 | Open/5mm/Fine；K201212 与 K202818；最新 EB240 另有设计更新 | [A03](#a03)，510(k) Summary p3 — Technological Differences，A 级，verified |

## 4. 公开验证、论文与临床证据

K252412 给出 EA030 与 FT10、EA020 的非临床等效证据，Maryland/Open/Fine 另有爆破、热扩散和动物研究。历史 EB040 召回提示组织表征风险，但不能写成当前 EB240 正在召回。厂商内部算法比较保持为厂商证据。

- **EA030 非临床等效**：单极/双极输出波形与 FT10 相当；高级双极爆破和热扩散与 EA020 相当；EMC、机械/热安全、软件验证。未要求临床或慢性生存研究。（[A01](#a01)）
- **Maryland/Open/Fine 台架与动物**：爆破压力、热扩散、重复激活、慢性猪生存研究；Fine 另有急性猪研究和生物相容性评估。（[A02](#a02)、[A03](#a03)、[A04](#a04)）
- **当前 EB240 更新**：软件/物理设计更新后的爆破与热扩散满足接受标准，未观察到异常血管。（[A05](#a05)）

## 5. 上市后安全信号

- MAUDE 精确品牌查询：893 条（[A11](#a11)）。品牌级报告计数，不是故障率或因果结论。
- **Z-2769-2015**：EB040/EB040+ 历史 Open Fusion；不是当前 EB240。可能错误表征钳口内组织，导致非最佳能量输出。（[A12](#a12)）
- 范围提醒：Voyant 关键词也命中隐形眼镜召回，已排除，不纳入本外科系统。

## 6. 耗材与商业模式

复用主机与一次性 EB 耗材的成本必须分开。还要把脚本版本、激活次数、保质期和附件纳入模型。历史召回与当前型号分开，才能正确评估工程风险和商业影响。

- 已核实：主机复用、耗材单次使用；器械内置软件脚本使耗材代际与功能直接绑定，支持按主机+耗材拆解商业模型。
- 未核实：主机折旧、各耗材采购价、实际激活次数、清洗维护成本、算法升级收费、利润率与渠道报价。
- 价格线索交接：产业深度 Agent：分别按 EA030、Maryland/Open/Fine 耗材、脚踏和推车核价；比较耗材代际时必须记录软件脚本和保质期。

## 7. 研发人员下一步该查什么

### 器械内置软件如何管理代际和验证？

当前证据：K252412 明确脚本在器械中，主机无网络；各耗材脚本会更新。

下一步：建立主机—耗材—脚本—保质期矩阵，不将软件更新简单当硬件代际。

### 密封周期如何随组织变化？

当前证据：厂商称持续测量并调整能量，未公开变量或映射。

下一步：获取同组织类型、不同算法版本的原始台架数据，区分厂商内部与独立证据。

### 历史 EB040 召回对当前设计验证有何启示？

当前证据：2015 年召回原因是组织表征与非最佳输出；当前 EB240 是不同型号且已有更新。

下一步：把组织表征错误纳入 FMEA 和异常组织台架，不写成 EB240 正在召回。

## 8. 冲突与资料缺口

- **7 mm 标签**：7 mm 是平台/耗材标签，不能证明所有组织、所有型号和所有操作都获得相同密封。
- **历史召回**：Z-2769-2015 属于 EB040/EB040+，不是当前 EB240；隐形眼镜 Voyant 召回属无关品牌。
- **软件与硬件代际**：脚本更新可与插头/密封周期/设计更新并存，不能只按年份判断耗材兼容。

### 尚未公开或本轮未取得

- 完整算法与组织表征机制
- 各耗材 IFU 和当前脚本版本
- 独立产品级人体证据
- 当前采购价和耗材使用强度
- 专利—产品对应关系
- 产品级 MAUDE 故障模式与型号分层

## 9. 来源索引

<a id="a01"></a>**A01 · [FDA 510(k) K252412 — Voyant Electrosurgical Generator EA030](https://www.accessdata.fda.gov/cdrh_docs/pdf25/K252412.pdf)**  
FDA；510k_summary；A 级；版本 K252412。EA030 current identity, monopolar/standard/advanced bipolar, device-key model and nonclinical equivalence.

<a id="a02"></a>**A02 · [FDA 510(k) K222284 — Voyant Maryland Fusion EB212/213/214](https://www.accessdata.fda.gov/cdrh_docs/pdf22/K222284.pdf)**  
FDA；510k_summary；A 级；版本 K222284。Maryland single-step activation, three models and 7 mm indication.

<a id="a03"></a>**A03 · [FDA 510(k) K201212 — Voyant Open Fusion and 5mm Fusion](https://www.accessdata.fda.gov/cdrh_docs/pdf20/K201212.pdf)**  
FDA；510k_summary；A 级；版本 K201212。Open and 5mm Fusion, software/plug changes and 36-month shelf life.

<a id="a04"></a>**A04 · [FDA 510(k) K202818 — Voyant Fine Fusion EB230](https://www.accessdata.fda.gov/cdrh_docs/pdf20/K202818.pdf)**  
FDA；510k_summary；A 级；版本 K202818。Fine Fusion EB230, head-and-neck open procedures and biocompatibility evidence.

<a id="a05"></a>**A05 · [FDA 510(k) K252740 — Voyant Open Fusion EB240](https://www.accessdata.fda.gov/cdrh_docs/pdf25/K252740.pdf)**  
FDA；510k_summary；A 级；版本 K252740。Current Open Fusion EB240, updated software and physical design; 2025 Special 510(k).

<a id="a06"></a>**A06 · [openFDA UDI — EA030 exact model](https://api.fda.gov/device/udi.json?search=version_or_model_number:EA030&limit=25)**  
FDA openFDA；udi；A 级；版本 openFDA last_updated 2026-12-01。EA030 primary DI 00607915146467; source last_updated 2026-12-01.

<a id="a07"></a>**A07 · [openFDA UDI — Maryland EB212/EB213/EB214](https://api.fda.gov/device/udi.json?search=version_or_model_number:EB212%20OR%20version_or_model_number:EB213%20OR%20version_or_model_number:EB214&limit=50)**  
FDA openFDA；udi；A 级；版本 openFDA last_updated 2026-12-01。Three Maryland single-use primary DIs; source last_updated 2026-12-01.

<a id="a08"></a>**A08 · [openFDA UDI — Open EB240 and Fine EB230](https://api.fda.gov/device/udi.json?search=version_or_model_number:EB240%20OR%20version_or_model_number:EB230&limit=50)**  
FDA openFDA；udi；A 级；版本 openFDA last_updated 2026-12-01。EB240 primary DI 00607915138455 and EB230 primary DI 00607915138240; source last_updated 2026-12-01.

<a id="a09"></a>**A09 · [Applied Medical — EA030 Voyant Generator official specifications](https://www.appliedmedical.com/products/voyant/ea030generator)**  
Applied Medical；official_product_page；C 级。Official dimensions, electrical ratings, device key, startup verification and output verification; accessed 2026-12-23.

<a id="a10"></a>**A10 · [Applied Medical — Voyant reorder information](https://www.appliedmedical.com/products/reorderinformation)**  
Applied Medical；official_ordering_page；C 级。Official model-length mapping for Maryland, Fine/Open, generators, footswitches and cart; accessed 2026-12-23.

<a id="a11"></a>**A11 · [openFDA MAUDE — Voyant exact brand query](https://api.fda.gov/device/event.json?search=device.brand_name:%22Voyant%22&limit=20)**  
FDA openFDA；maude；B 级；版本 openFDA last_updated 2026-12-09。893 brand-level reports at execution; not incidence or causality; source last_updated 2026-12-09.

<a id="a12"></a>**A12 · [openFDA Recall Z-2769-2015 — Voyant Open Fusion EB040/EB040+](https://api.fda.gov/device/recall.json?search=product_res_number:%22Z-2769-2015%22&limit=1)**  
FDA openFDA；recall；A 级；版本 Z-2769-2015 / res event 71956 / cfres 139445。Historical Open Fusion recall: potential improper tissue characterization and nonoptimal power delivery; models EB040/EB040+, not current EB240.

<a id="a13"></a>**A13 · [Applied Medical — Voyant Intelligent Energy System overview](https://www.appliedmedical.com/products/voyant)**  
Applied Medical；official_product_page；C 级；版本 Voyant Intelligent Energy System。Manufacturer describes continuous tissue measurement and algorithm updates; internal test-report claims remain vendor evidence.

## 交付边界

Research-only additive files. No production database, public template, deployment or common PDF generator modified.

机器可读档案：`docs/data/surgical-flagships/applied-voyant.json`。验收：`python3 verifier/v19/verify.py`。
