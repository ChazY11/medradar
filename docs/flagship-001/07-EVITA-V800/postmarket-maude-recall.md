# Evita V800 · 上市后 MAUDE 与召回状态（2026-12-19）

## 1. MAUDE
- 查询 device.brand_name:"Evita V800"；total **167**：Injury **15** / Malfunction **152** / Death **0**（Death 查询无匹配）。
- 抽样前 100 条：Malfunction 89 / Injury 11；型号 8422500 34 条、NA 54、空 11 等。
- 口径限制：品牌级报告，不是 UDI/REF 级分母，不能计算故障率/发生率；MAUDE 报告数不等于真实故障率。

## 2. 召回 Z-1691-2021
- cfres_id 187114；res_event_number 87819；状态 **Terminated**。
- 产品：Critical Care Ventilator, Catalog Number **8422500**: Evita V800。
- 原因：Evita V600、Evita V800、Babylog VN600/VN800 软件的三类独立问题：
  1. 通气单元重启（Restart of ventilation unit）；
  2. 错误 FiO2 high / FiO2 low 报警；
  3. SmartCare/PS 暂停撤机。
- 根因字段：**Software design**。
- 行动：2021-04 发布 Urgent Medical Device Correction 信函；
- 代码/范围：所有 2019-01-01 至 2019-03-31 生产的批次/序列号（FDA 文本有拼写 3/31201）；数量 **18 units**；美国多州分布（PA/TX/MD/FL/WA/MS/NY）；
- 状态 Terminated 说明该更正已结束，不等于问题从未发生；软件设计根因是重要工程警示。

## 3. 研发启示
- 呼吸机软件必须覆盖重启、报警逻辑（FiO2 high/low）、治疗模式状态机（SmartCare/PS 撤机暂停）的验证；
- 所有受影响序列号范围与现场更正记录需纳入可追溯的上市后质量体系；
- 下一步核查后续软件版本（如 3.1n）是否包含上述修复、检索其他监管机构与现场安全通告。