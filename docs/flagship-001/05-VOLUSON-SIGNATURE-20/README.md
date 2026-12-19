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
- 采购文件片段（D 级，非 GE 官方，需核实）：主显示器 23.8 英寸、触摸屏 14 英寸、主屏分辨率 1920×1080、图像区 1136×786、工作深度可达 50 cm。
- GE 官方宣传册搜索片段提到 XDclear 探头技术；具体探头型号/REF/UDI 待锁定。
- 尚未取得 GE IFU/技术数据完整原文；上述显示/深度参数仅作线索，不写成 A 级规格。

## 4. 待办
- 下载 GE IFU/技术数据 PDF 原文并核对显示/深度/探头/配置；
- 补 MAUDE/召回、临床/工程验证、专利、竞品、商业战略；
- 锁定具体探头/配置与 UDI（本档案目前锁定主机 UDI）。

## 5. 上市后（2026-12-19 更新）
- MAUDE 精确品牌 Signature 20 无匹配（阴性结果，不证明不存在不良事件）；
- Voluson 家族召回为旧 E6/E8/E10/730 或 IC9-RS 探头（J48691PJ）；无 Signature 20 主机召回；详见 postmarket-maude-recall.md。


## FLAGSHIP-002 第1轮前端交付（2026-12-19）
- [research-package-v1.json](../../data/flagship/05-VOLUSON-SIGNATURE-20.research-package-v1.json)：20项研究包、探头表、K233692 PCCP更正、AI与验证边界、3层展示、3个研发问题。
- [media-index.json](../../data/flagship/05-VOLUSON-SIGNATURE-20.media-index.json)：官方页、20页官方宣传册、K233692、IFU链接、宣传册页5/6/13图与原创重绘建议。
- [publication-v1-zh.md](publication-v1-zh.md) / [publication-v1-en-summary.md](publication-v1-en-summary.md)。
