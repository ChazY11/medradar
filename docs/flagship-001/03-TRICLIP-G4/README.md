# FLAGSHIP-001-03 · Abbott TriClip G4 初始档案（v0.1）

## 1. 身份与监管（A 级）
- 制造商：Abbott Medical（UDI 公司名 ST. JUDE MEDICAL, INC.）；PMA **P230007**，原始批准 2024-04-01；Product Code **NPS**；openFDA 24 条记录；FDA Panel 推荐 2024-02-13；Breakthrough 2020-11-19。
- G4 Delivery System 四个型号与 UDI：

| 型号 | UDI-DI | 描述 | MRI |
|---|---|---|---|
| TCDS0301-NT | 05415067047700 | G4 Delivery System | MR Conditional |
| TCDS0301-NTW | 05415067047724 | G4 Delivery System | MR Conditional |
| TCDS0301-XT | 05415067047731 | G4 Delivery System | MR Conditional |
| TCDS0301-XTW | 05415067047755 | G4 Delivery System | MR Conditional |

- **未锁定**：clip 本体（implant）的 G4 具体 REF/UDI。SSED 明确 TriClip G4 implant 与 MitraClip G4 implant 在配方、几何、灭菌和制造上相同；G4 System 增加两种 implant 尺寸；具体 G4 clip 型号与 UDI 下一轮补齐。
- G5 Delivery System 型号（TCDS0801-*）不属于 G4，本档案不混用。

## 2. 适应证（SSED A 级）
> The TriClip G4 System is indicated for improving quality of life and functional status in patients with symptomatic severe tricuspid regurgitation despite optimal medical therapy, who are at intermediate or greater risk for surgery and in whom transcatheter edge-to-edge valve repair is clinically appropriate and is expected to reduce tricuspid regurgitation severity to moderate or less, as determined by a multidisciplinary heart team.

禁忌证（SSED，部分）：不能耐受操作抗凝（包括过敏/不可治疗超敏）；对植入物成分（镍钛合金等）不可治疗超敏；完整文本待补。

## 3. TRILUMINATE Pivotal（NCT03904147）
- 设计：前瞻、多中心、随机 **1:1** 对照；TriClip + OMT vs OMT alone；除部分评估（KCCQ、6MWT、SF-36、NYHA）外为开放标签；随机队列最多 550、单臂队列最多 200；主要分析人群为 350 randomized ITT（device 175/control 175）。
- 主要终点（12 个月 hierarchical composite）：全因死亡或三尖瓣手术时间、心衰住院次数、KCCQ 评分改善（结果文本指出由至少 15 分改善驱动，device 组 21% wins vs control 7%）。
- **主要结果**：Finkelstein-Schoenfeld 统计量 **2.16**，双侧 p=**0.0311**（阈值 0.05），达标且优效；win ratio **1.44（95% CI 1.03-2.08）**。

### 关键次要终点
| 终点 | 结果 | p / 结论 |
|---|---|---|
| 30 天无主要不良事件（MAE） | **98.3%** [95% CI 96.3-100%] | p 小于 0.0001，达标 |
| 12 个月 KCCQ 评分变化（vs 基线） | **12.34 vs 0.61** 分 | p 小于 0.0001，达标 |
| 30 天 TR 降至 moderate 或以下 | **87.0%（141/162）vs 5.4%（8/147）** | p 小于 0.0001，达标 |
| 12 个月 6MWD 变化 | **-8.12 vs -25.17 米** | p=0.2482，未达标（差异不显著） |

## 4. 解释边界
- 主要终点为 hierarchical composite，其优效主要由 KCCQ 改善驱动；30 天 MAE 自由度与 TR 降低达标；6MWD 未达标。
- 随机队列 350 ITT 与单臂 100 例需区分；不能把单臂结果混入随机比较。
- 本档案数字来自 FDA P230007B SSED 原文提取；后续需交叉核对同行评议 TRILUMINATE 主论文。

## 5. 上市后（2026-12-19 更新）
- MAUDE 宽口径 TriClip 2,684（含非心脏内镜夹）；精确 TRICLIP G4 SYSTEM 1,412（Death 10/Injury 933/Malfunction 469）；TriClip G4 Delivery 38（Injury 7/Malfunction 31）。
- 召回 Z-0116-2023/Z-0117-2023 为 clip locking malfunction 更正（Process control），涉及 TriClip G4 CE/ROW/CLIN 型号 TCDS0302/0305/0303，未列已锁定的美国 TCDS0301-* 型号；不等同美国 G4 召回。详见 postmarket-maude-recall.md。

## 6. 待办
- G4 clip implant REF/UDI；IFU/eIFU 原件；ClinicalTrials.gov 交叉核对；MAUDE/召回；专利/竞品；bench/工程验证；商业战略。

## 7. 同领域对比
- 与 Edwards EVOQUE（TTVR）的 TEER vs TTVR 结构化对比见 docs/flagship-001/TRICUSPID-COMPARISON.md；两者设计/终点不同，不得直接比较百分比。


## 2026-12-19 更新：UDI家族/G4植入物现状
- 确认G4四型号UDI、TSGC0201与共享配件；发现G5（TCDS0801系列）属新产品；openFDA未找到独立TriClip G4 implant UDI记录（不等于不存在），implant REF/UDI仍待锁定。详见 udi-family-status.md。


## FLAGSHIP-002 第5轮前端交付（2026-12-19）
- [research-package-v1.json](../../data/flagship/03-TRICLIP-G4.research-package-v1.json)、[media-index.json](../../data/flagship/03-TRICLIP-G4.media-index.json)、[publication-v1-zh.md](publication-v1-zh.md)、[publication-v1-en-summary.md](publication-v1-en-summary.md)。
