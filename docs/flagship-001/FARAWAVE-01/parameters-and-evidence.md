# FARAWAVE-01 · 参数与证据表

| # | 参数/结论 | 数值 | 单位/条件 | 来源 | 等级 | 状态 |
|---|---|---|---|---|---|---|
| 1 | REF（31 mm） | M004PF41M401 | UDI/IFU | S03/S05/S07 | A | fact |
| 2 | UDI-DI | 00191506043148 | GS1 Primary | S03/S07 | A | fact |
| 3 | 轴外径 | 12F | French | S05/S01 | A | fact |
| 4 | 完全展开远端直径 | 31 / 35 | mm；31 mm 目标型号 | S05/S01 | A | fact |
| 5 | 可用长度 | 115 | cm | S01 | C | fact (vendor) |
| 6 | 电极数 | 20 | 5 splines × 4 electrodes | S05/S01 | A | fact |
| 7 | 导丝兼容 | 0.035"；最小 180 cm | inch/cm | S01 | C | fact (vendor) |
| 8 | 鞘管兼容 | FARADRIVE 74 cm，REF M004PF21M402 | cm | S01/S05 | B/C | fact (vendor) |
| 9 | 展开形态 | basket（部分）/ flower（完全） | — | S05 | A | fact |
| 10 | 灭菌/使用 | STERILE EO / single use | — | S05/S03 | A | fact |
| 11 | 储存温度 | -29 至 60 | °C | S05 | A | fact |
| 12 | MRI | 标签无 MRI Safety 信息 | — | S03 | A | fact |
| 13 | 电气分类 | CF 型，除颤防护 | 应用部分 | S05 | A | fact |
| 14 | 材料披露 | 含钴（CAS 7440-48-4） | — | S05 | A | fact |
| 15 | 完整 BOM/公差/波形 | UNKNOWN | — | — | E | unknown |

## 临床/监管数字

| 项目 | 数值 | 来源 | 等级 |
|---|---|---|---|
| PMA 记录总数（查询时点） | 27（原始 + 补充） | S06 | A |
| 原始批准日期 | 2024-01-30 | S06 | A |
| ADVENT 入组 | 706（80 roll-in + 626 randomized） | S04/S08 | A |
| MITT | PFA 305 / thermal 302 | S04/S08 | A |
| 主要安全 CSE | 6/305 vs 4/302（非劣效界值 8%，后验 >0.999） | S04/S08 | A/B |
| 12 个月治疗成功 | 73.3% vs 71.3%（贝叶斯后验均值）；粗计数 204/305 vs 194/302 | S04/S08 | A/B |
| 召回 Z-2278-2025 | M004PF41M401 / UDI 00191506043148；initiated 2025-06-25，posted 2025-08-08；Open, Classified | S07 | A |
| MAUDE brand_name:FARAWAVE | total 5,665（口径宽，不等于故障率） | S11 | B/C |

## S007 持续性 AF 补充研究（NCT05443594，ADVANTAGE AF Phase 1，2026-12-19 核验）

| 项目 | 数值 | 来源 | 等级 |
|---|---|---|---|
| 入组 | 355（79 roll-in，260 Treatment，16 未做 index） | S15/S16 | A |
| 主要有效性 | 63.5%，单侧 97.5% LCL 57.3% > 目标 40% | S16 | A |
| 急性程序成功 | 259/260（99.6%） | S16 | A |
| 慢性失败模式 | 93/260（35.8%）至少一种慢性失败；94 例主要有效性失败 | S16 | A |
| 主要安全 CSAE | 6/260（2.3%），97.5% UCL 5.1% < 目标 12% | S16 | A |
| 设计限制 | 单臂、开放、无活性对照；标签限于 episode duration <1 year | S16 | A |

## MAUDE 31MM 精确品牌分析（862 条，2026-12-19）

| 项目 | 数值 | 来源 | 等级 |
|---|---|---|---|
| 精确品牌检索 | 862 | S18 | B |
| 事件类型 | Malfunction 602 / Injury 248 / Death 12 | S18 | B |
| 精确目标 UDI 记录 | 21；任一 UDI：28；removal_correction_number：1 | S18 | B |
| 主要 product_problem（可多选） | Adverse Event Without Identified... 473；Entrapment of Device 469；Off-Label Use 187；Detachment... 172 | S18 | B |
| 叙述关键词（非裁定） | tamponad 30；perforat 22；stroke 18；death 10；crack 9；electrode 6 | S18 | B/C |
| 口径警示 | 报告数≠故障率/发生率；Death 不等于器械因果死亡 | — | — |

## MAUDE 21 条精确 UDI 交叉核查（2026-12-19）

| 项目 | 数值 | 来源 |
|---|---|---|
| 记录数 | 21 | S18 |
| 事件类型 | Injury 10 / Malfunction 8 / Death 3 | S18 |
| 年份 | 2024：19；2026：2 | S18 |
| 含批号 | 13 | S18 |
| 召回批号直接字符串重合 | 0（编号格式不同，不能证明不在召回范围） | S18 |
| crack 叙述 | 1 条 MDR 20217874，为 flush port 开裂/分离，不是电极带裂纹 | S18 |
| Death 叙述 | 3 条，叙述涉及术后心梗/血栓/心衰；器械未返回，因果未裁定 | S18 |

## Medtronic PulseSelect 竞争者核心字段（2026-12-19）

| 项目 | PulseSelect | 来源 | 等级 |
|---|---|---|---|
| PMA / 批准 | P230017 / 2023-12-13（13 条） | S20 | A |
| 导管型号 / UDI | PSCC100 / 00763000617554（25MM） | S20 | A |
| 适应证 | PAF 或持续 AF（episode <1年） | S19 | A |
| 厂商规格片段 | 9 电极；25mm loop；9F 轴；145cm；bond 9.8F | S22 | C（需人工复核官方页） |
| 试验 | PULSED AF NCT04198701，非随机非盲，421 入组（150+150 分析） | S21/S19 | A |
| 有效性 | PAF 100/150（66.7%）；PsAF 83/150（55.3%） | S19/S21 | A |
| 主要安全 | 每 arm 1/150=0.7%（95% CI 0.1–4.6），目标 13% | S19 | A |
| 比较限制 | FARAWAVE ADVENT 为随机对照；不能跨试验直接比较百分比 | — | — |

## Abbott Volt 竞争者核心字段（2026-12-19）

| 项目 | Volt | 来源 | 等级 |
|---|---|---|---|
| PMA / 批准 | P250022 / 2025-12-19（13 条） | openFDA | A |
| 适应证 | 药物难治症状性 PAF 或持续 AF（episode <1年），配合兼容 PFA 发生器 | FDA 文本片段 | B |
| 规格片段 | balloon-in-basket，12.5F OTW，8 splines/电极，17.7mm，3 磁传感器 | S24/S25 | B/C |
| 试验 | VOLT-AF IDE NCT06223789，单臂，392 入组，320 treated（165 PAF/155 PeAF） | S23 | B |
| 主要有效性 | PAF 81.1%（95%CI 74.3–86.3）；PeAF 63.3%（95%CI 55.1–70.4） | S23 | B |
| 主要安全 | 总体 1.9%；PAF 组 0/165 | S23 | B |
| 限制 | 单臂开放；不能跨试验直接比较 | — | — |
