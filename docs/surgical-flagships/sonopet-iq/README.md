# Stryker Sonopet iQ 超声外科吸引系统

**英文正式名称**：Stryker Sonopet iQ Ultrasonic Aspirator System  
**产品 ID**：`SURG-SONOPETIQ-001`  
**研究状态**：第四批单款研究完成；尚未接入生产网站、数据库或公共 PDF 流水线。

> 证据口径：A 为监管/注册一手资料，B 为限定范围证据，C 为厂商页面/资料。厂商功能声明不等于独立临床优效；MAUDE 报告数不等于故障率。

## 30 秒结论

Sonopet iQ 是控制台、25 kHz 复用手柄、刀头/冲洗套和一次性冲洗吸引盒件组成的超声外科吸引系统。K213824 增加 Pulse Control，K243930 增加 RISE 设备间通信。监管原文为 16 种刀头，不能照抄 P2 卡的 15 种；Series III / iQ+ 的 25.4 kHz 和新流量条件也不能回写。

## 1. 产品身份与监管锚点

- 制造商：Stryker Instruments / Stryker Corporation
- 集团：Stryker
- 当前公开状态：基础 iQ 已有 Pulse Control 与 RISE 软件更新；Series III / iQ+ 为后续独立代际，参数不回写

| 监管记录 | 日期 | 范围 | 来源 |
|---|---|---|---|
| K190070 | 2019-04-11 | Sonopet iQ Ultrasonic Aspirator System | [S01](#s01) |
| K213824 | 2022-02-03 | Pulse Control 软件增强；16 种钛刀头与 75.5 kPa | [S02](#s02) |
| K223770 | 2023-02-16 | 37cm iQ Large 一次性软组织刀头 | [S03](#s03) |
| K243930 | 2025-03-24 | RISE / DCM 设备间通信与激活 | [S04](#s04) |
| K262244 | 2026-10-08 | Series III 控制台、iQ+ 手柄与五种新硬组织刀头；独立代际 | [S05](#s05) |

### 组件与 UDI 对照

| 组件 | Primary DI / 包装标识 |
|---|---|
| Console 5500050000 | 07613327364675 |
| Universal Angled Handpiece 5500255000 | 07613327298611 |
| Irrigation Suction Cassette 5500573000 | 07613327298635（包装 DI 37613327298636，4 件装） |

## 2. 技术架构与主机—耗材关系

控制台与手柄复用，刀头和冲洗吸引盒件形成持续耗材需求。RFID 负责刀头/配置调用，Pulse Control 负责振幅调制，RISE 则把主机纳入兼容 Stryker 设备的激活式网络。任何兼容结论都必须落到具体刀头、软件与代际。

| 组件 | 公开角色 | 证据 |
|---|---|---|
| Sonopet iQ console | 供电、功率/吸引/冲洗控制、RFID 与软件功能 | [S02](#s02)、[S06](#s06)、[S09](#s09) |
| Universal angled handpiece | 25 kHz 超声机械能输出；复用并需使用前蒸汽灭菌 | [S02](#s02)、[S07](#s07) |
| Titanium tips + irrigation sleeves | 软组织与硬组织刀头；K213824 为 16 种，37 cm 型号另有独立边界 | [S02](#s02)、[S03](#s03) |
| Irrigation Suction Cassette | 无菌一次性冲洗吸引盒件与管路 | [S08](#s08) |
| Foot pedals / hand controller | 三种脚踏选择与远程控制 | [S02](#s02)、[S09](#s09) |
| RISE / DCM / Connected OR Hub / SDC4K / CORE 2 | 以太网设备间通信与统一控制；需 Stryker 激活密钥 | [S04](#s04) |

**未公开部分**：RFID 参数映射、Pulse Control 波形与温度控制算法、完整刀头—主机兼容矩阵、故障诊断和网络安全实现细节。

## 3. 核心参数与逐条证据

完整原文、文档版本、页码/表号和工程意义见对应 JSON。这里保留研发阅读所需的最小证据链。

| 参数 | 公开值 | 适用型号与条件 | 证据位置 |
|---|---|---|---|
| 适应证与禁忌 | 用于软组织与硬组织的碎裂、乳化和吸引；不得用于子宫肌瘤碎裂、乳化和吸引 | Sonopet iQ；K213824；涵盖神经外科、普外、泌尿、骨科、妇科、胸外、腹腔镜与胸腔镜等 | [S02](#s02)，Indications for Use / Contraindication，A 级，verified |
| 系统结构与刀头数量 | 控制台、25 kHz 手柄、十六（16）种钛刀头/冲洗套及 Irrigation Suction Cassette | Sonopet iQ / K213824；P2 旧卡的 15 种不作当前事实；以本监管原文 16 种为准 | [S02](#s02)，510(k) Summary p2 — Device Description，A 级，verified |
| 最大吸引负压 | 最大 75.5 | Sonopet iQ；K213824 技术特征表；不是持续工作负压 | [S02](#s02)，510(k) Summary — Comparison of Technological Characteristics，A 级，verified |
| Pulse Control 软件 | 通过调制刀头位移振幅控制超声能量剂量，降低刀头温度并尽量减少硬组织切除速率损失 | Sonopet iQ / K213824；可选软件功能；刀头内存控制参数同步更新；不等于独立临床优效 | [S02](#s02)，510(k) Summary p2 — Device Modification，A 级，verified |
| 控制台 UDI 与使用属性 | 5500050000；Primary DI 07613327364675；非一次性、MR Unsafe、在营 | Sonopet iQ console / 5500-050-000；openFDA 精确型号记录；不代表 Series III 控制台 | [S06](#s06)，UDI record — identifiers / device_description / mri_safety，A 级，verified |
| 通用手柄 UDI 与灭菌 | 5500255000；Primary DI 07613327298611；复用，使用前湿热/蒸汽灭菌，MR Unsafe | Universal Angled Handpiece / 5500-255-000；openFDA 精确型号记录；不是一次性手柄 | [S07](#s07)，UDI record — identifiers / sterilization，A 级，verified |
| 冲洗吸引盒件与包装 | Primary DI 07613327298635；无菌、一次性；包装 DI 37613327298636，每包 4 件 | Irrigation Suction Cassette / 5500-573-000；openFDA 精确型号记录；包装级与单元级标识分开 | [S08](#s08)，UDI record — identifiers / sterilization / package，A 级，verified |
| RFID 与通用手柄设置 | RFID 根据所连接刀头或用户配置即时改变设置；软组织与骨切割刀头共用一支手柄 | Sonopet iQ；厂商当前产品页；不公开映射表和控制算法 | [S09](#s09)，Features — Customization / Versatility，C 级，vendor_verified |
| 37 cm 一次性刀头边界 | 37cm iQ Large 为一次性软组织刀头；适配 5 mm trocar；不用于神经外科 | 5500-25S-601 + appropriate Sonopet iQ handpiece；K223770；比 predicate 长 17 cm；单屏障包装；不能套用全长刀头适应证 | [S03](#s03)，510(k) Summary p2 — Device Description，A 级，verified |
| RISE 设备间通信 | RISE 通过 Ethernet 与兼容 Stryker 设备通信，采用 DCM 协议；需 Stryker 激活密钥 | Sonopet iQ + Connected OR Hub / SDC4K / CORE 2；K243930；可在统一 GUI 调整功率、吸引、冲洗和 Pulse Control；不能写成默认开放联网 | [S04](#s04)，510(k) Summary p1–2 — Device Description / RISE，A 级，verified |
| Series III 代际边界 | Series III / iQ+ 为 25.4 kHz；iQ+ 手柄与 iQ+ 刀头另有 5–60 mL/min 冲洗条件；不回写基础 iQ | Sonopet iQ Series III / iQ+ only；K262244；新控制台、iQ+ 手柄和五种新硬组织刀头；基础 iQ 仍按各自 K 号 | [S05](#s05)，510(k) Summary — Technological Characteristics，A 级，verified |
| 品牌级上市后报告 | 精确品牌查询共 91 条报告；样例含过热、冲洗不足和管路问题 | SONOPET IQ brand-level query；openFDA last_updated 2026-12-09；不是故障率、发生率或器械因果 | [S10](#s10)，meta.results.total and representative device problem fields，B 级，limited |
| 单例热损伤信号 | 一例报告刀头过热熔化塑料套并造成患者及术野烧伤，需追加修复操作；不据此推算总体风险 | Sonopet iQ universal angled handpiece；MDR 11344165；单例报告，制造商与器械因果需按原文评估 | [S11](#s11)，Event Description，B 级，limited |
| 召回代际归属 | Sonopet 家族查询有 6 条，主要为 K010309 旧控制台、K020220 旧刀头等；未形成当前 K190070 召回证据 | Sonopet family / current iQ boundary；精确 Sonopet iQ 查询未命中；家族命中不得写成当前 iQ 召回，也不得写成绝对无召回 | [S12](#s12)，Six recall records — k_numbers / product_description，B 级，limited |
| 公共采购价格线索 | Sonopet iQ 控制台与 Malis 发生器打包合同 £402,247（不含 VAT），不能反推主机或耗材单价 | Cambridge University Hospitals NHS FT / Sonopet iQ + Malis bundle；2025/S 000-083266；打包采购、预计 2026–2031 合同期，非单价报价 | [S13](#s13)，Contract 1 — Scope / Contract value，A 级，verified |

## 4. 公开验证、论文与临床证据

K213824、K223770 和 K243930 分别给出软件、刀头和设备通信的非临床验证，均明确无需临床测试。当前没有由此推导产品级人体优效的依据。

- **Pulse Control 非临床验证**：软件验证、确认、性能、电气安全与 EMC；K213824 明确无需临床测试。（[S02](#s02)）
- **37 cm 刀头非临床验证**：灭菌与包装完整性、生物相容性、EMC/电气、设计验证、人因与模拟使用；K223770 无需临床测试。（[S03](#s03)）
- **RISE 非临床验证**：软件与无线技术、EMC/电气、台架、模拟使用和人因；K243930 无需临床测试。（[S04](#s04)）

## 5. 上市后安全信号

- MAUDE 精确品牌查询：91 条（[S10](#s10)）。样例含过热、冲洗不足与管路问题；不是故障率或因果结论。
- 单例 MDR 11344165：报告刀头过热熔化塑料套并造成患者及术野烧伤、需追加修复（[S11](#s11)）。只作为热安全验证信号。
- Sonopet 家族召回查询有 6 条，主要是 K010309 旧控制台和 K020220 旧刀头；不写成当前 K190070 召回，精确未命中也不证明绝对无召回（[S12](#s12)）。

## 6. 耗材与商业模式

复用控制台/手柄与一次性刀头、盒件必须分开核价，再计入清洗灭菌、周转、脚踏、RISE 激活与维护。英国官方 £402,247 不含 VAT 是 Sonopet iQ 控制台与 Malis 发生器的打包合同，不是主机单价。

- 已核实：复用控制台和手柄与一次性刀头、冲洗吸引盒件构成耗材结构；英国官方存在控制台与 Malis 发生器打包采购记录。
- 未核实：各主机/手柄/刀头/盒件单价、真实复用周转、清洗灭菌成本、RISE 激活费、维护费和利润率。
- 价格线索交接：产业深度 Agent：按控制台、手柄、刀头、盒件、脚踏、RISE 激活与维护分别询价；£402,247 仅为 Sonopet iQ + Malis 打包合同，禁止除以假设台数生成单价。

## 7. 研发人员下一步该查什么

### 冲洗不足如何转化为刀头热风险？

当前证据：MAUDE 样例有过热和冲洗不足，单例有套筒熔化与烧伤；旧 Sonopet 召回不能替代当前机理证据。

下一步：按刀头/套筒、流量、负载和时间建立热映射，记录堵塞、气泡、管路弯折与负压条件，不用报告数推算概率。

### RFID 与 Pulse Control 如何决定默认输出？

当前证据：官方确认刀头/配置调用和振幅调制，未公开参数映射与波形。

下一步：取得完整刀头矩阵和 IFU，台架核验默认值、温升、切除速率与异常提示，不反演未公开算法。

### RISE 激活后网络安全和成本如何变化？

当前证据：K243930 为 Ethernet/DCM 与激活密钥，具体协议实现和激活价格未公开。

下一步：核对激活、用户权限、日志、网络分区、升级与兼容主机清单，并单列软件激活和维护报价。

## 8. 冲突与资料缺口

- **15 与 16 种刀头**：P2 研究卡记录 15 种；K213824/K223770 监管原文为 sixteen (16)。本档案采用 16，初始 K190070 附件未完全展开，旧口径保留待核。
- **基础 iQ 与 Series III**：Series III / iQ+ 的 25.4 kHz、5–60 mL/min 和新刀头不得回写基础 iQ 的 25 kHz 系统。
- **家族召回与当前产品**：6 条 Sonopet 家族召回属于旧控制台或旧刀头身份，不写成 K190070 当前召回；精确未命中也不证明绝对无召回。
- **上市后报告与发生率**：91 条报告及单例烧伤只用于提出工程问题，不能计算故障率或证明/否定器械因果。

### 尚未公开或本轮未取得

- K190070 组合文件全部附件与初始 15/16 刀头口径
- 完整刀头—手柄—控制台—UDI 兼容矩阵
- Pulse Control 波形、RFID 参数映射与热控制算法
- RISE 协议细节、在役激活比例和网络安全配置
- 独立产品级人体临床证据
- 主机/刀头/盒件单价、灭菌周转与维护成本
- 专利—具体型号对应关系

## 9. 来源索引

<a id="s01"></a>**S01 · [FDA 510(k) K190070 — Sonopet iQ Ultrasonic Aspirator System](https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfpmn/pmn.cfm?id=K190070)**  
FDA；510k_database；A 级；版本 K190070。Initial Sonopet iQ identity; LFL; Traditional; decision 2019-04-11. Portfolio cover does not expose all attachments to this review.

<a id="s02"></a>**S02 · [FDA 510(k) K213824 — Sonopet iQ Pulse Control](https://www.accessdata.fda.gov/cdrh_docs/pdf21/K213824.pdf)**  
FDA；510k_summary；A 级；版本 K213824。Pulse Control software, 25 kHz, sixteen titanium tips, 75.5 kPa and uterine-fibroid contraindication.

<a id="s03"></a>**S03 · [FDA 510(k) K223770 — Sonopet iQ 37cm iQ Large](https://www.accessdata.fda.gov/cdrh_docs/pdf22/K223770.pdf)**  
FDA；510k_summary；A 级；版本 K223770。Single-use 37 cm soft-tissue tip, 5 mm trocar design and no neurosurgery indication.

<a id="s04"></a>**S04 · [FDA 510(k) K243930 — Sonopet iQ RISE / DCM](https://www.accessdata.fda.gov/cdrh_docs/pdf24/K243930.pdf)**  
FDA；510k_summary；A 级；版本 K243930。Ethernet-based RISE, DCM protocol, compatible Stryker devices and activation key.

<a id="s05"></a>**S05 · [FDA 510(k) K262244 — Sonopet iQ Series III](https://www.accessdata.fda.gov/cdrh_docs/pdf26/K262244.pdf)**  
FDA；510k_summary；A 级；版本 K262244。Separate Series III console, iQ+ handpiece and five new hard-tissue tips; do not backfill into base iQ.

<a id="s06"></a>**S06 · [openFDA UDI — Sonopet iQ console 5500050000](https://api.fda.gov/device/udi.json?search=version_or_model_number:5500050000&limit=25)**  
FDA openFDA；udi；A 级；版本 openFDA last_updated 2026-12-01。Console primary DI 07613327364675; reusable, MR Unsafe, in commercial distribution.

<a id="s07"></a>**S07 · [openFDA UDI — Sonopet iQ universal angled handpiece 5500255000](https://api.fda.gov/device/udi.json?search=version_or_model_number:5500255000&limit=25)**  
FDA openFDA；udi；A 级；版本 openFDA last_updated 2026-12-01。Handpiece primary DI 07613327298611; reusable, steam sterilization prior to use, MR Unsafe.

<a id="s08"></a>**S08 · [openFDA UDI — Sonopet iQ irrigation suction cassette 5500573000](https://api.fda.gov/device/udi.json?search=version_or_model_number:5500573000&limit=25)**  
FDA openFDA；udi；A 级；版本 openFDA last_updated 2026-12-01。Cassette primary DI 07613327298635; single use and sterile; pack DI 37613327298636 for four units.

<a id="s09"></a>**S09 · [Stryker — Sonopet iQ official product page](https://www.stryker.com/in/en/nse/products/sonopet-iq.html)**  
Stryker；official_product_page；C 级。RFID-based settings, one handpiece for soft-tissue and bone-cutting tips; accessed 2026-12-23.

<a id="s10"></a>**S10 · [openFDA MAUDE — SONOPET IQ exact brand query](https://api.fda.gov/device/event.json?search=device.brand_name:%22SONOPET%20IQ%22&limit=5)**  
FDA openFDA；maude；B 级；版本 openFDA last_updated 2026-12-09。91 brand-level reports; examples include overheating and irrigation problems; not incidence or causality.

<a id="s11"></a>**S11 · [FDA MAUDE MDR 11344165 — Sonopet iQ overheating report](https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfmaude/detail.cfm?mdrfoi__id=11344165&pc=LFL)**  
FDA MAUDE；maude_case；B 级；版本 MDR 11344165 / report 0001811755-2021-00611。Single injury report involving overheating, a melted sleeve and burns; used only as an engineering signal.

<a id="s12"></a>**S12 · [openFDA Recall — Sonopet family query](https://api.fda.gov/device/recall.json?search=product_description:%22Sonopet%22&limit=50)**  
FDA openFDA；recall_query；B 级；版本 query executed 2026-12-23。Six family-level records; older consoles/tips under K010309/K020220 and other older identities, not evidence of a current K190070 recall.

<a id="s13"></a>**S13 · [UK Find a Tender — Sonopet iQ and Malis Generators award](https://www.find-tender.service.gov.uk/Notice/083266-2025)**  
UK Government / Cambridge University Hospitals NHS FT；public_procurement；A 级；版本 Notice 2025/S 000-083266。Bundle value £402,247 excluding VAT for Sonopet iQ consoles and Malis generators; no unit-price inference.

## 交付边界

Research-only additive files. No production database, public template, deployment or common PDF generator modified.

机器可读档案：`docs/data/surgical-flagships/sonopet-iq.json`。验收：`python3 verifier/v22/verify.py`。
