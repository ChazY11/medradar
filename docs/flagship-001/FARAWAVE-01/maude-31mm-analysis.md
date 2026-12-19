# FARAWAVE 31MM · MAUDE 精确品牌分析（2026-12-19）

## 查询口径
- 数据源：openFDA device/event.json
- 查询：device.brand_name:"FARAWAVE PULSED FIELD ABLATION CATHETER, 31MM"（精确品牌字符串）
- 检索时点：2026-12-19（UTC）
- 分页拉取：skip=0..800，共 862 条；skip=900 返回 NOT_FOUND（无更多匹配）
- **口径限制**：品牌字符串层面的报告检索，不是 UDI/型号级分母，不能计算故障率或发生率；同一报告可以有多个 product_problem，不能相加为事件总数。 [S18]

## 1. 事件类型（862 条）
| 事件类型 | 报告数 |
|---|---:|
| Malfunction | 602 |
| Injury | 248 |
| Death | 12 |

Death 仅表示报告事件类型字段；未逐条核实与器械的因果关系，不能写成“器械导致 12 例死亡”。

## 2. 主要 product_problem 码（可多选，不等于独立事件数）
| product_problem | 报告数 |
|---|---:|
| Adverse Event Without Identified Device or Use Problem | 473 |
| Entrapment of Device | 469 |
| Off-Label Use | 187 |
| Detachment of Device or Device Component | 172 |
| Improper Flow or Infusion | 128 |
| Material Twisted/Bent | 105 |
| Fluid/Blood Leak | 105 |
| Positioning Failure | 92 |
| Material Integrity Problem | 88 |
| Device Contamination with Chemical or Other Material | 74 |

## 3. 年份分布（date_of_event / date_received fallback）
| 年份 | 报告数 |
|---|---:|
| 2023 | 21 |
| 2024 | 662 |
| 2025 | 129 |
| 2026 | 50 |

## 4. UDI 与召回关联字段
- 记录中包含任一 UDI 字段：28
- 记录中 UDI-DI 明确等于目标 00191506043148：**21**
- 存在 removal_correction_number 字段：1
- 其余大量记录 UDI 为空，不能把 862 条都绑定到 M004PF41M401；UDI 子集 21 条不等同于型号级完整报告集。 [S18]

## 5. 叙述关键词信号（mdr_text 检索；不是裁定）
| 关键词 | 命中报告数 |
|---|---:|
| tamponad | 30 |
| perforat | 22 |
| stroke | 18 |
| death | 10 |
| disconnect | 10 |
| crack | 9 |
| thromb | 9 |
| coronary spasm | 8 |
| electrode | 6 |
| phrenic | 3 |
| fracture | 2 |
| steam pop | 1 |

这些命中只作为后续人工逐条审阅入口：关键词可能来自病史、鉴别诊断、否定句或非器械原因；本轮没有把任何关键词认定为器械因果或失效模式发生率。

## 6. 与召回 Z-2278-2025 的关系
召回原文的公开原因是特定制造设备可能导致导管远端电极带裂纹；本 MAUDE 品牌检索中 crack 仅 9 条叙述命中，不能据此估计召回发生率或现场故障率；召回批次、受影响使用数量与报告因果关系需按批次/UDI/时间窗逐条匹配。 [S07][S18]

## 7. 下一步
1. 对 21 条 UDI 精确匹配记录与召回批次清单做逐条勾稽；
2. 对 Death/Injury 及 perforation/tamponade/stroke 关键词记录做人工裁定；
3. 与 BfArM/MHRA/Health Canada 及量产批次数据交叉；
4. 在报告和演示中坚持报告数≠故障率/发生率。