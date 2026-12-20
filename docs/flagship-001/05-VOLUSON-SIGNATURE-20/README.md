# FLAGSHIP-001-05 · GE Voluson Signature 20 初始身份档案（v0.1）

## 1. 精确身份与监管
- 510(k) 申请人：GE Medical Systems Ultrasound and Primary Care Diagnostics（UDI 公司：GE Ultrasound Korea Ltd.）。
- 型号与 UDI：

| 型号 | UDI-DI | 公开版本 | MRI |
|---|---|---|---|
| Signature 20 | 00195278633804 | 2024-03-19 | MR Unsafe |
| Signature 20 BT27 | 00198953121382 | 2026-06-05 | MR Safe |

 - Product Codes：IYN、IYO、ITX；非无菌、非 single-use、Rx。
- FDA 510(k)：**K233692**（2024-03-07，Voluson Signature 20/18）；**K262393**（2026-11-17，Signature 16/18/20）；Product Code IYN；Advisory Committee Radiology。

## 2. MRI 版本差异（冲突保留）
- openFDA UDI：`Signature 20` = **MR Unsafe**；`Signature 20 BT27` = **MR Safe**。
- 越南 MOH 公开的 GE IFU 片段（Signature 18/20）称该系统在 MR 环境中不安全。
- 结论：不同软件/硬件版本（BT27 等）MRI 状态可能不同；必须按具体型号/版本核实，不将 BT27 的 MR Safe 泛化到 Signature 20。

## 3. 公开资料规格片段
- 官方宣传册 p16（G07，C 级厂商资料）已核实：主显示器 LCD 23.8 英寸、1920×1080、可水平旋转 180°；14 英寸电容式彩色触摸屏、1920×1080、支持手势；控制面板高度行程 25 cm、水平旋转 60°。
- 工作深度可达 50 cm 仍为采购 D 级线索（非 GE 官方），图像区 1136×786 亦待官方原文核对；不得当作 A 级规格。
- GE 官方俄语宣传册（20 页）已下载核对：p17–18 列出 C1-6/C2-9/C1-5/11L/RAB6 探头参数（C 级厂商资料）；p16 列出主机/显示规格；完整 IFU 与具体 REF/UDI 仍待锁定。
- 尚未取得 GE IFU/技术数据完整原文；显示/触控规格已由官方宣传册 p16 核实为 C 级厂商资料，工作深度 50 cm 仍为 D 级采购线索。

## 4. 待办
- 下载 GE IFU/技术数据 PDF 原文并核对显示/深度/探头/配置；
- 补 MAUDE/召回、临床/工程验证、专利、竞品、商业战略；
- 锁定具体探头/配置与 UDI（本档案目前锁定主机 UDI）。

## 4.0 20 分钟深读
- 完整深读稿：[deep-read-20min.md](deep-read-20min.md)（基于 G01/G02/G07/G08/G09 页级证据，含 PCCP 更正、MRI 版本冲突、探头/显示规格、研发问题与未知项）。

## 4.1 2026-12-20 页码核对
- 官方宣传册 PDF 全文核对：探头参数表实际位于 **PDF 第 17–18 页**（C1-6/C2-9/C1-5/11L 在 p17，RAB6 在 p18），主机/显示规格在 p16；此前部分文档写作 p13/p13–14 的引用已修正，数值与官方原文一致。

## 5. 上市后（2026-12-19 更新）
- MAUDE 精确品牌 Signature 20 无匹配（阴性结果，不证明不存在不良事件）；
- Voluson 家族召回为旧 E6/E8/E10/730 或 IC9-RS 探头（J48691PJ）；无 Signature 20 主机召回；详见 postmarket-maude-recall.md。


## FLAGSHIP-002 第1轮前端交付（2026-12-19）
- [research-package-v1.json](../../data/flagship/05-VOLUSON-SIGNATURE-20.research-package-v1.json)：20项研究包、探头表、K233692 PCCP更正、AI与验证边界、3层展示、3个研发问题。
- [media-index.json](../../data/flagship/05-VOLUSON-SIGNATURE-20.media-index.json)：官方页、20页官方宣传册、K233692、IFU链接、宣传册页5/6/17–18图与原创重绘建议。
- [publication-v1-zh.md](publication-v1-zh.md) / [publication-v1-en-summary.md](publication-v1-en-summary.md)。

## 4.2 PubMed 检索复核（2026-12-20）
- 精确查询 **Voluson Signature 20**：0 条；**Sonolyst**：0 条。
- 相关查询 `fetalHS OR "fetal heart" Voluson`：13 条，包含旧 Voluson/胎儿心脏研究与 2024–2026 **Fetal HQ（胎儿心脏量化）** 论文；Fetal HQ 属不同技术，不能作为 SonoLyst/fetalHS 或 Signature 20 的独立验证。
- 结论不变：无产品级同行评议独立 AI/临床验证；K233692 为 510(k) 安全/实质等同，不等于临床优效。

## 4.3 官方 brochure 页级复核（2026-12-20）
- G07 官方 brochure 已重新下载/核对：20 页、2,181,934 字节；显示/触控 p16；探头表实际为 p17–18（C1-6/C2-1-5/11L p17；RAB6 p18）。
- 主档 G07 note 原“probe table p13-14”为旧误引，已修正；研究包探头参数条件已是 p17/p18。
- 文本检索未发现尺寸/重量/电源规格页；相关物理规格仍不纳入官方 brochure 证据。
