# Philips IntelliVue MX850 床旁患者监护仪 · 专业出版稿 v1

> FLAGSHIP-002 第2轮 · 2026-12-19。研究包：[research-package-v1.json](../../data/flagship/06-INTELLIVUE-MX850.research-package-v1.json)；媒体索引：[media-index.json](../../data/flagship/06-INTELLIVUE-MX850.media-index.json)。

## 30秒管理层摘要
Philips IntelliVue MX850 是22英寸高端床旁监护仪（866470，MHX），支持最多8个模块槽与2台独立显示；K210906表明它是MX800/FMS-4的硬件软件演进。最大风险在报警管理与网络可用性：Z-0870-2026未报警召回涉及全部序列号1,913,441台（Use error）；2026年FSN还披露AD75/AD85 + 软件R.00.01/R.00.02的OCSP重启风险。

## 5分钟技术概览
MX850为22英寸光学贴合LCD TFT宽屏，1920×1080，投射电容触摸（pCAP）。标准接口包括100BaseT LAN、RS232、4个USB、护士呼叫继电器、模拟ECG同步、2个MSL连接器（可接两个FMX-4模块架，合计最多8槽），前置RFID识别通信模块。标签为MR Unsafe、非无菌、非single-use、Rx。
K210906（2021-10-07）将MX750/MX850/FMX-4作为MX800/FMS-4的修改型号：新电子元件、GUI调整、Electronic Strip Recording（电子条带记录）、Remote Applications支持HTML5/PDF；FDA summary明确预期用途未改变、未改变基础技术。该文件提供的是迭代与实质等同证据，不是临床优效。
安全与上市后是产品的核心工程主题：Z-0870-2026召回（全部序列号）源于监测仪未报警，根因字段Use error；FSN 2025-094196进一步说明报警可被无限期关闭且用户可能未注意，投诉涉及治疗延迟、严重伤害或死亡报告。另一条独立风险链是FSN 2026-069533：MX750/MX850安装AD75/AD85并运行R.00.01/R.00.02时，OCSP证书请求因服务器/网络阻断或缺少DNS延迟，触发通信软件重启，出现错误码H 18112 21016，可能连续重启至证书验证成功；Philips计划用R.00.03或更高修复。

## 20分钟以上深入研究
### 1. 监管与版本
- K210906（2021-10-07）：MX750/MX850/FMX-4；predicate MX800/FMS-4；21 CFR 870.1025，Class II，Product Code MHX。
- K221348（2023-02-03）、K231671（2023-12-19）、K251702（2025-11-10）：openFDA登记的后续510(k)；具体变更需取得各文件原文。
- UDI 00884838070790，public version 2024-12-20；MR Unsafe。

### 2. 已核实系统规格（来源等级）
- 2026-12-20 复核：原 acc.philips.co.uk 页面失效，已改用 acc.philips.no/healthcare/product/HC866470（HTTP 200）；官网 Specifications 确认 22in/1920×1080/Full HD pCAP、16 waves max、最多8槽（2×FMX-4）、最多2台独立显示（Active Display/XDS，LAN加密）。
- Philips 官方2页宣传册（Apr 2022，4522 991 72911）p1–2：与PIC iX端到端加密、PIC iX Web/Mobile/XDS/Active Display/Medical Tablet远程连接、IntelliBridge/Capsule互操作、iPC Windows应用；均属厂商C级声明。

- A级（UDI描述）：22英寸（547mm）光学贴合LCD TFT宽屏；投射电容触摸；兼容测量模块/服务器；100BaseT LAN、RS232、4 USB、护士呼叫、ECG同步、2 MSL、2×FMX-4/8槽；RFID。
- C级（Philips官方页片段）：1920×1080 Full HD pCAP、最大16条波形、最多8槽、最大11kg、544×388×217mm。重量/尺寸及显示参数需完整IFU原文复核。

### 3. 报警与网络风险工程分析
**召回Z-0870-2026**：cfres 217184、res 97917；产品866470、UDI 00884838070790、全部序列号；发起2025-10-31、发布2025-12-02；原因potential issue where the IntelliVue monitors did not alarm；根因Use error；状态Open, Classified；数量1,913,441台；行动为2025-10-31 URGENT Medical Device Correction，要求客户通知用户并重新评估/配置设备。
**FSN 2025-094196**（瑞典，2025-11-07，参考C&R 2025-CC-HPM-033）：无限期报警关闭功能用于手术室/导管室/复苏等场景降低干扰，但投诉显示报警被无限期关闭且用户不知情，部分延误治疗，有严重伤害/死亡报告；受影响包括MP/MX系列及MX850 PN 866470/UDI 00884838070790；建议用户认识风险、核对视觉报警关闭指示并重新评估配置。
**FSN 2026-069533**（瑞典，2026-08-25）：MX750/MX850+AD75/AD85+R.00.01/R.00.02时，OCSP服务器/网络阻断或无DNS导致重启（H 18112 21016），可重复；建议持续多设备观察，计划R.00.03或更高修复。该风险与召回中的报警关闭属不同问题链，不能合并。
**MAUDE**：品牌MX850 23条（Injury 1/Malfunction 22/Death 0；866470 20条）为报告数，不是发生率；Death无匹配不等于无死亡报告；不能与召回1,913,441台计算比例。

### 4. 研发问题
1. **报警关闭是人的使用错误还是设计风险？** 召回根因字段Use error，但FSN显示“无限期关闭+用户不知”的模式；工程上应把报警关闭状态做成强可见、强制确认、关键报警不可永久静音，并验证交接与夜间场景。
2. **OCSP重启说明什么？** 网络身份验证/证书链失败与无DNS可使监视器反复重启；网络连通性、证书验证超时和降级策略必须纳入可用性/网络安全风险分析，不能只当IT问题。
3. **MX850相对MX800哪些是真正新增？** K210906列出的变更是新电子元件、GUI、Electronic Strip Recording、Remote Applications HTML5/PDF；预期用途与基础技术未变。竞争宣称应区分平台延续、软件工作流与真正新测量能力。

### 5. 未知与边界
- 完整Philips MX850 IFU/技术数据原文页码（越南MOH镜像403）；全部测量模块与参数；软件R.00.03+实际修复验证；独立算法/临床验证；专利与竞品同口径资料。
- 本稿不是临床、法律或投资建议；不将报告数或召回数量当发生率。

## PubMed 检索复核（2026-12-20）
- IntelliVue MX850 47 条主要为将 MX850 作为监护/数据采集设备的临床使用记录；IntelliVue AND MX750 0 条；未识别产品级诊断/算法验证。
- 结论不变：无产品级独立临床/算法验证；K210906 为安全/实质等同，不代表临床优效。


---

## 来源与可追溯性

- 本文所依据的完整来源表见 [产品主档 sources](../../data/flagship/06-INTELLIVUE-MX850.json)（9 条，含 A–E 证据等级与链接）；研究包见 [research-package](../../data/flagship/06-INTELLIVUE-MX850.research-package-v1.json)；媒体索引见 [media-index](../../data/flagship/06-INTELLIVUE-MX850.media-index.json)。
- 本文的数字、证据类型与适用边界以 research-package 与主档来源为准；本文不替代医学、法律或投资判断。

- 20 分钟深读：[deep-read-20min.md](deep-read-20min.md)
