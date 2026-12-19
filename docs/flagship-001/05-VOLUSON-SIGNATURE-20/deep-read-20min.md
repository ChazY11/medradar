# GE Voluson Signature 20 · 20 分钟深读稿

> 版本：2026-12-20；证据口径：`research-package-v1.json` + `05-VOLUSON-SIGNATURE-20.json`。本文只复述已登记的证据与明确标注的厂商声明，不把 510(k) 清除等同于临床优效或独立 AI 验证。

## 0. 30 秒 / 5 分钟 / 20 分钟怎么读

- **30 秒**：GE HealthCare 的专家级妇产超声系统，K233692 于 2024-03-07 清除；XDclear 单晶探头、Voluson Unity 架构与 SonoLyst/fetalHS 等厂商 AI 工具；基础版与 BT27 的 MRI 标签不同；无独立临床验证。
- **5 分钟**：理解系统定位（Track 3、3D/4D、DICOM）、适应证范围（K233692 p8）、成像模式、官方宣传册 p17–18 的探头表、p16 的显示/触控规格，以及 K233692 的 PCCP 行政更正。
- **20 分钟**：继续读本稿的监管时间线、PCCP 含义、探头/显示证据、MRI 版本冲突、工程标准、上市后边界、研发问题与未知项。

## 1. 身份与监管时间线

- 产品：GE HealthCare Voluson Signature 20 妇产超声系统（Voluson Signature 20 Ultrasound System）。
- FDA 510(k)：
  - **K233692**：2024-03-07 清除，器械名 Voluson Signature 20 / Voluson Signature 18；申请人 GE Medical Systems Ultrasound and Primary Care Diagnostics；Product Code IYN；Radiology（G02；G08 p1–2）。
  - **K262393**：2026-11-17 决定，器械名 Voluson Signature 16/18/20；Product Code IYN；Radiology（G02）。具体变更文件仍待取得。
- UDI（openFDA，G01）：
  - Signature 20：UDI-DI **00195278633804**，public version 2024-03-19，**MR Unsafe**；
  - Signature 20 BT27：UDI-DI **00198953121382**，public version 2026-06-05，**MR Safe**。

## 2. K233692 与 PCCP 行政更正

- K233692 为传统 510(k) 清除，FDA 在 2024-07-01 对 SE 决定函作**行政更正**：原始函误写包含预定变更控制计划（PCCP）审查，但该提交并未包含 PCCP；提交未重新审查（G08 p1）。
- 这表示：**不能**把 K233692 解读为已批准 AI/ML 软件更改的 PCCP 覆盖；SonoLyst/fetalHS 等工具的未来算法/软件变化仍需另行监管策略与变更控制证据链（研究包 rd_questions[0]）。
- 现有资料不能判断未来是否另行提交 PCCP，相关状态列为未知。

## 3. 系统定位、适应证与成像模式（K233692 p8）

- K233692 p8 将系统描述为 full-featured Track 3 ultrasound system：移动式主机、彩色 LCD/TFT 触摸面板、DICOM 网络能力（G08 p8）。
- 适应证范围（K233692 p8 Indications for Use）包括：Fetal/Obstetrics；Abdominal（含 Renal、Gynecology/Pelvic）；Pediatric；Small Organ；Neonatal Cephalic；Adult Cephalic；Cardiac（成人/儿童）；Peripheral Vascular；Musculoskeletal；Transrectal；Transvaginal。
- 成像模式（K233692 p8；研究包 key_parameters）：B、M、AMM、PW/CW Doppler、Color、Color M、Power、Tissue、HD-Flow、Harmonic、Coded Pulse、3D/4D、Elastography、Shearwave Elastography、B-Flow、Contrast 及组合模式。
- 边界：这是 FDA 清除摘要所述模式与适用范围；具体临床使用取决于探头、配置、软件版本与操作者，其他 Voluson 机型数据（E8/E10/Expert 等）不可直接外推到 Signature 20。

## 4. 官方宣传册：显示/触控与探头（C 级厂商资料）

### 4.1 显示与触控（G07 p16）

- 主显示器：LCD 23.8 英寸，1920×1080，可水平旋转 180°；
- 触控面板：电容式彩色触摸屏 14 英寸，1920×1080，支持手势；
- 控制面板：高度行程 25 cm，水平旋转 60°。
- 证据等级：C（厂商宣传册）；已从 2026-12-20 下载的 20 页俄语官方宣传册逐页核对（G07，p16）。

### 4.2 探头参数（G07 p17–18）

| 探头 | 官方参数（厂商） | 页 |
|---|---|---|
| C1-6 XDclear | 2–5 MHz；扫描角 113°；192 阵元；曲率半径 55 mm；深度 50 cm；支持 CW、Shearwave | p17 |
| C2-9 XDclear | 3–9 MHz；94°；192 阵元；半径 43 mm；深度 28 cm | p17 |
| C1-5 | 2–5 MHz；114°；192 阵元；半径 56.1 mm；深度 42 cm | p17 |
| 11L | 4–10 MHz；接触面 38.4 mm；192 阵元；深度 11 cm；支持压缩弹性成像 | p17 |
| RAB6 | 2–8 MHz；2D 90°；192 阵元；半径 46.8 mm；深度 26 cm；体积角 90°×85° | p18 |

- 证据等级 C，来自官方宣传册；**不是**完整配置清单，全部探头型号/配置与 GE IFU 原文仍待核对。
- 页码修正说明：此前部分文档写作 p13–14，是错误页码；2026-12-20 以宣传册 PDF 实际页为准修正为 p17–18。

## 5. 成像功能与 AI：厂商声明 vs 独立证据

- 宣传册提及：Voluson Unity 架构、XDclear 单晶探头、Shadow Reduction、Radiantflow、Augment、SlowflowHD。
- AI/自动化工具：SonoLyst、SonoLystX、SonoLystIR、SonoLystlive、fetalHS。
- 厂商效率宣称：
  - “daily tasks 25% faster”（宣传册 p3）：属厂商声明，脚注条件未完整取得/核实；
  - “fetalHS reduces fetal heart evaluation time 48%”：来自宣传资料片段，未在独立研究中核实。
- 本次检索未找到 Signature 20 产品级、同行评议的独立临床或 AI 效用验证；因此：
  - 不能把这些百分比写成临床效能事实；
  - 不能把其他 Voluson 机型或通用超声 AI 研究外推为 Signature 20 的验证；
  - 产品对比应标注 C 级厂商声明，并设计自有前瞻验证与工作流测量。

## 6. MRI 安全：按版本区分，不能泛化

- openFDA UDI：Signature 20（00195278633804）**MR Unsafe**；Signature 20 BT27（00198953121382）**MR Safe**（G01）。
- 越南 MOH 公开的 GE IFU 片段（Signature 18/20）称该系统在 MR 环境中不安全（G03，C 级片段，官网镜像当前 403）。
- 结论：MRI 状态必须绑定具体硬件/软件版本（含 BT27）；不可把 BT27 的 MR Safe 泛化到基础版，也不可用旧 IFU 片段覆盖全部配置。缺 GE 官方 MRI 条件全文与配置差异说明，列为未知。

## 7. 工程验证与标准（K233692 p8–10）

- 510(k) 性能/安全声明：实质等同、声输出低于 FDA 限值、符合安全标准（K233692 p2，A 级）。
- 标准符合性：AAMI/ANSI ES60601-1；IEC 60601-1-2 Ed4.1；IEC 60601-2-37 Ed2.1；ISO 10993-1（K233692 p10，A 级）。
- Shearwave Elastography：K233692 p9 说明该模式与 predicate Voluson Expert 22/20/18（K231965）类似；属于清除背景，不等于 Signature 20 专属临床研究。
- 观察：510(k) 摘要为监管安全/实质等同证据，不是临床优效或独立 AI 验证；完整 bench/工程测试数据未公开。

## 8. 上市后与安全边界

- MAUDE 精确品牌 “Voluson Signature 20” 查询为阴性结果；这不等于不存在不良事件报告（G05）。
- Voluson 家族召回命中旧 E6/E8/E10/730 或 IC9-RS 探头等；无 Signature 20 主机召回；不能把旧机型召回外推到 Signature 20（G06）。
- 边界：MAUDE 是报告数据库，不是发生率；召回查询阴性不是无召回证明；完整探头级/宽口径安全证据仍待补。

## 9. 研发问题（研究包 rd_questions 摘要）

1. **K233692 的 PCCP 行政更正对 AI/ML 意味着什么？** 该提交未包含 PCCP，且未重新审查；不能把 SonoLyst 等工具的变化当作已获 PCCP 覆盖；需要独立的变更控制计划与证据链。
2. **SonoLyst/fetalHS 的 AI 效能是否有独立验证？** 现有材料为厂商宣传与 510(k) 摘要，未找到产品级同行评议独立验证；研发需自行建立外部验证与工作流测量。
3. **Signature 20 与 BT27 的 MRI 状态为何不同？** UDI 公开版本不同，MRI 状态按具体硬件/软件配置决定；必须绑定版本/配置，不得以单条字段覆盖全产品线。

## 10. 未知项与下一步核验

- 完整 GE Signature 20 IFU/技术数据原文页码（越南 MOH 镜像 403）仍待取得；
- 全部探头型号清单、频率/阵元/深度与生产配置仍待补；
- 工作深度 50 cm（目前为采购 D 级线索）与图像区 1136×786 需 GE IFU 官方核实；主屏/触控已由宣传册 p16 核实（C 级）；
- SonoLyst/fetalHS/Radiantflow 等 AI 工作流的独立验证与软件版本仍待补；
- 完整 BOM/工程技术细节、专利与竞品同口径矩阵、MAUDE 宽口径与探头级安全证据仍待补。

## 11. 一页结论

Voluson Signature 20 的身份、510(k) 与部分模式/适应证有 A 级 FDA 文档支撑；探头与显示/触控规格有 C 级官方宣传册页级证据；AI 效率、50 cm 工作深度、完整配置与 MRI 条件仍受厂商声明/D 级线索/版本冲突限制。最值得工程团队关注的是 PCCP 不存在、MRI 版本差异与 AI 独立验证缺口。
