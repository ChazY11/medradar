# Masimo Root · 20 分钟深读稿

> 版本：2026-12-20；证据口径：`10-MASIMO-ROOT.research-package-v1.json` + `10-MASIMO-ROOT.json`。Root 是模块化患者监测/连接平台；模块性能不等于 Root 独立临床结局；IFU 与宣传册/旧版本规格差异保留冲突。

## 0. 三层阅读路径

- **30 秒**：Masimo Root 是模块化患者监测与连接平台（Product Code MWI；K151644 2016-02-12 / K142394 2014-11-25）；10.1 英寸 1280×800 触控显示，支持 Radical-7、ISA 家族、Radius-7、SedLine 等模块；Root 本体无独立临床性能测试（K151644 p13 Clinical Testing Not applicable）。
- **5 分钟**：理解 Root 的预期用途/连接与模块化、K142394→K151644 新增内部 NIBP/温度模块、IFU p11–12/p136/p138/p139 的页级规格、电源/重量与宣传册版本差异、MAUDE/召回边界。
- **20 分钟**：继续读型号/UDI、硬件/接口、无线/网络安全、版本冲突、3 个研发问题与未知项。

## 1. 身份与监管

- 制造商：Masimo Corporation；平台：Masimo Root 患者监护系统；Product Code **MWI**；非无菌、非 single-use、Rx；标签无 MRI Safety 信息。
- FDA 510(k)：**K151644**（2016-02-12，Masimo Root Vital Signs Monitoring System and Accessories）；**K142394**（2014-11-25，Masimo Root Monitoring System and Accessories）；Advisory Committee Cardiovascular。
- 型号与 UDI（代表）：
  - 9515：Root 基础配置，UDI 00843997008280 / 00843997013642，public version 2021-11-10；
  - 9695：Root with noninvasive blood pressure and temperature，00843997011907 / 00843997013666；
  - 9904：Root（UHS Root NIBP, Temp, ISA NomoLine Capnography Kit），00843997014151；
  - 9905：Root（UHS Root NIBP, Temp Kit），00843997014168；
  - 4376：ISA AX + Root（配件/安装支架套件），00843997012904；
- Root 存在多个硬件/套件配置；未选定单一目标配置，本档案列全部已锁定型号；完整配置/BOM 与各模块验证仍待补。

## 2. K142394 → K151644：真正新增了什么

- K151644（2016-02-12）相对 K142394 的主要差异：增加内部温度模块与内部 NIBP 模块，并连接相应患者应用部分；Root 本体作为用户界面/连接 pass-through。
- K151644 p13：**Clinical Testing Not applicable**；实质等同基于 predicate K142394、模块/报警/可用性/软件验证，不是独立临床终点试验。
- 外部 MOC-9/ISA/Radical-7/Radius-7/SedLine 等属于可扩展模块；平台连接能力不等于具体测量模块性能。

## 3. 预期用途与兼容模块（IFU p11–12，A 级）

- Masimo Root Monitoring System 供医护人员在医疗机构中监测多项生理参数；可传输数据供补充远程查看/报警（例如中央站）；
- 可配合可选 Radical-7、ISA 产品族、Radius-7 和/或 SedLine 模块及兼容 Root 接口的测量模块；
- ISA 模块不用于道路救护车（IFU p12）；
- 各连接模块的完整适应证/警告需查阅各自 IFU/手册；Root 平台不作为独立临床诊断/治疗终端。

## 4. 关键规格（IFU 页级 A 级 vs 宣传册 C 级）

### IFU p136：接口/连接器
- Ethernet 10/100 Mbps ×1；Nurse Call ×1；MOC-9 ×3；USB 2.0 ×2；Iris RS-232/RJ-45 ×4；NIBP ×1；Temperature ×1。

### IFU p138：电源、电池与环境
- AC 100–240 VAC，47–63 Hz，**180 VA Max**；
- 保险丝 2×2A time-delay 250V；
- 10.8V Lithium Ion 电池（nominal）；续航约 4 小时；最长充电 4 小时；
- 工作温度 **10–40°C**；储运 −20–50°C；工作湿度 10–95% 非冷凝。

### IFU p139：显示、触控与安全
- 显示：10.1 英寸（25.65 cm）对角线；背光 Active Matrix TFT LCD；1280×800；24-bit RGB；多点触控 P-Cap；
- Wi-Fi IEEE 802.11 a/b/g；蓝牙 2402–2480 MHz，max 1.3 dBm；
- 加密：64/128-bit WEP、Dynamic WEP、WPA-TKIP、WPA2-AES；
- 认证：Open System、Shared Key、PSK、802.1X（LEAP、PEAP、TTLS、TLS、EAP-FAST）；
- 详见 IFU p139–140。

### 官方宣传册 p8（C 级，版本/口径差异）
- 尺寸 11 × 10.5 × 5.5 in（27.94 × 26.67 × 13.97 cm）；
- 重量 <8 lb（3.63 kg）；
- 功耗 65 W Max；电池 10.8V Li-ion 约 4 小时；
- 与 IFU 的 180 VA Max 等存在 版本/口径差异；德国产品信息片段另报 3.37 kg；工作温度旧资料片段见 0–50°C，IFU 为 10–40°C；这些差异保留 conflict，不能混用。

## 5. Root-specific 临床证据与上市后

- Root-specific 临床证据：未找到产品级同行评议独立临床/算法验证；K151644 p13 明确 Clinical Testing Not applicable；不得把连接模块（Radical-7/ISA/Radius-7/SedLine 等）的独立清关/研究数据外推为 Root 整机的临床结局。
- MAUDE（R03，B 级）：品牌/制造者 Masimo Root 共 **245 条**：Death 2、Injury 2、Malfunction 241；抽样前 100 条：Malfunction 98/Injury 1/Death 1；型号 9695 64、9515 18、25062 3、26224 3；报告数不是发生率，Death 未裁定因果；
- 召回（R04）：openFDA 查询无匹配；阴性不等于不存在召回；需做配置/UDI 级与国际检索。

## 6. 研发问题（研究包 rd_questions）

1. **Root 本体拥有独立临床性能证据吗？** 没有；K151644 p13 Clinical Testing Not applicable；Root 是模块化平台/接口；市场传播不能把 Root 描述为有独立临床疗效。
2. **K151644 相对 K142394 真正新增了什么？** 增加内部温度与内部 NIBP 模块；Root 本体作为用户界面/连接 pass-through；外部 MOC-9/ISA/Radical-7 等是可扩展模块；竞争对比应区分平台与模块。
3. **MAUDE 245 与无召回匹配如何解读？** 品牌/制造者层报告混合配置，不能定位具体 UDI；报告数不是发生率；召回查询阴性不是无召回证明；需先选定目标配置再定义性能/安全证据。

## 7. 证据等级与未知项

- A 级：openFDA UDI/510(k)；Root Operator Manual lab-9274g（IFU p11–12/p136/p138/p139）、K151644 SSED；
- B 级：MAUDE 品牌/制造者汇总；
- C 级：官方产品页/宣传册 plm-11662d；
- 未知项：单选题一 Root 配置/区域；全部模块清单/型号/兼容性；各模块独立临床/工程验证与软件版本；Root-specific 临床证据；专利与竞品同口径矩阵；MAUDE UDI/配置级逐条审计；完整 IFU/技术手册（已取得 Operator Manual，但模块与配置清单仍缺）。

## 8. 一页结论

Masimo Root 的 IFU 页级规格（显示、接口、电源/电池、无线安全）与 K142394→K151644 的模块扩展已有较强 A 级文档；但 Root 是平台/连接器，本身没有独立临床终点证据，模块性能/临床数据不可笼统归为 Root 临床结局；IFU 与宣传册的功耗/重量/温度差异需要按版本保留。
