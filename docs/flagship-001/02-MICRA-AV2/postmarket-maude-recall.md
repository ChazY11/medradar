# Micra AV2 · 上市后 MAUDE 与召回状态（2026-12-19）

## 1. MAUDE
- 查询：openFDA `device.brand_name:"Micra AV2"`，检索时点 2026-12-19，total = **3,438** 条。
- 按 event_type 查询：
  - **Death：200**
  - **Injury：1,358**
  - **Malfunction：1,880**
- 抽样前 100 条：品牌均为 `MICRA¿ AV2`；型号 MC2AVR1 89 条、MC2AVR1-DELSYS 11 条；事件类型 Malfunction 62 / Injury 32 / Death 6；年份 2023 91 / 2024 9。
- **口径限制**：品牌层面报告检索，不是 REF/UDI 层面，也不是分母，不能计算故障率/发生率；Death=200 是报告事件类型，不是已裁定器械因果死亡；需逐条审阅与 UDI/REF 匹配。

## 2. 召回
本轮召回检索命中的 AV2 相关记录是 **SmartSync 软件更正**，不是 Micra AV2 植入本体召回：
- **Z-2127-2025**（2025-06-17，Open, Classified）：Medtronic SmartLink Software on SmartSync Patient Connector Model 24967；软件组件列表包含 **Micra VR2 AV2 application, Software Model D00U022**；原因是 SmartSync 在询问时可能弹出错误的 electrical reset 提示（据召回说明，无实际 reset、无参数变化或诊断丢失）；措施为软件更新。
- **Z-2128-2025**：CareLink SmartSync Device Manager Model 24967A 的同一软件更正，组件同样包含 Micra VR2 AV2 application D00U022。
- 同时命中的 Z-2492-2019 / Z-2493-2019 是旧款 Micra MC1VR01 的 IFU/操作提示更新，不属于 Micra AV2。
- 本轮检索未发现 Micra AV2 植入本体专项召回记录（仅限于已执行查询的范围，非绝对不存在）。

## 3. 对研发交流的意义
- AV2 的高报告数（3,438）需要按型号/UDI/事件类型做后续逐条审阅；本轮只给出品牌级总数和抽样分布，不能写成“AV2 故障率”。
- AV2 当前上市后监管事件的重点之一是配套 **SmartSync 软件**的误报提示更正；说明数字生态/程控软件应纳入产品质量体系，而不是只盯植入物本体。
- 下一步：按 MC2AVR1 UDI/型号筛选 MAUDE，分类失效模式；检索 FDA Safety Communications、BfArM/MHRA/Health Canada，以及厂商 PMA 补充/现场安全通知。