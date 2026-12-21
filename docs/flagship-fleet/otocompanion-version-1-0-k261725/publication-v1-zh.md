# OtoCompanion (Version 1.0) — 医疗器械技术档案

> 质量状态：verified · Founder 2026-12-22 批量批准；自动质检 draft_passed；证据等级 C；非独立临床复核

## 摘要
OtoCompanion 是 Ironsides Medical 的独立软件（SaMD），使用卷积神经网络分析耳镜图像，将鼓膜后方有无积液分类为“Fluid Present”或“Dry”，并输出分割叠加图供临床医生核对。该软件在 macOS 本地离线运行，供合格医疗专业人员作为儿科患者（6 个月至 21 岁）临床评估的辅助工具。

## 预期用途
供医生及其他医疗专业人员用于儿科患者（6 个月至 21 岁），作为辅助工具支持临床评估；软件补充而非替代临床判断，最终临床决策由临床医生负责。

## 技术说明
基于卷积神经网络的机器学习算法，作为独立 macOS 应用程序离线处理高分辨率耳镜静态图像（JPEG、PNG、TIFF 或 BMP），输出分类结果及标注分割叠加图。

## 关键参数
- 患者年龄范围：6 months to 21 years（预期使用人群为 6 个月至 21 岁儿科患者）
- 内部算法评估测试集样本量：460 images（独立留出测试集图像数量）
- 内部算法评估敏感度：96.09 %（留出测试集敏感度（95% CI: 92.7–98.2%））
- 内部算法评估特异度：96.96 %（留出测试集特异度（95% CI: 93.8–98.8%））
- 临床验证队列耳数：181 ears（来自 93 名儿科患者的可评估耳数）
- 临床验证患者数：93 patients（临床验证队列儿科患者数）
- 低置信度输出比例：4.4 %（181 耳中 8 耳返回低置信度输出）
- 主要分析总体准确率：93.4 %（意向诊断分析（181 耳全部纳入，低置信度计为分类错误））

## 组成部分
- 当前公开摘要未列明可核验部件。

## 原始依据
- [K261725 510(k) Summary (FDA public PDF)](https://www.accessdata.fda.gov/cdrh_docs/pdf26/k261725.pdf)（C）
- [openFDA 510(k) K261725 监管记录](https://api.fda.gov/device/510k.json?search=k_number:%22K261725%22&limit=1)（C）
- [openFDA UDI 查询 OtoCompanion (Version 1.0)](https://api.fda.gov/device/udi.json?search=OtoCompanion+(Version+1.0))（C）
- [openFDA 召回查询层（K261725）](https://api.fda.gov/device/recall.json?search=k_numbers%3A%22K261725%22&limit=5)（C）
- [openFDA MAUDE查询层（K261725）](https://api.fda.gov/device/event.json?search=device.k_number%3A%22K261725%22&limit=3)（C）

## 未知与边界
- 文本未列出具体软件组件或硬件部件清单。
- 文本未提供设备尺寸、重量等物理规格。
- 文本未说明训练数据集规模与构成。
- 文本未提供上市后监测或长期临床结局数据。
- 文本未说明除 macOS 外的其他运行平台支持情况。
- 未进行独立临床/工程复核；本案为公开 510(k) Summary 自动抽取 + Founder 批量人工批准（C 级证据）
