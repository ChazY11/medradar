# Syneris PACS v.1.0.1.0 — 医疗器械技术档案

> 质量状态：verified · Founder 2026-12-22 批量批准；自动质检 draft_passed；证据等级 C；非独立临床复核

## 摘要
Syneris PACS v.1.0.1.0 是一款软件即医疗器械的医学影像归档与通信系统（PACS），供放射科人员查看、解读和管理医学影像检查。系统遵循 DICOM 标准，组件间使用 HTTPS 安全通信，并包含结构化查看、测量、标注和报告功能。

## 预期用途
供医疗人员使用，用于查看、审阅、执行测量/定量以及报告从符合 DICOM 的医学成像系统获取的医学图像和数据；图像和数据可在系统内或跨分布式位置的计算机网络存储、通信、处理和显示。

## 技术说明
基于 DICOM 标准的软件系统，使用 HTTPS 进行组件间安全通信，包含日志与加密模块，可与 RIS 及成像模态等外部系统交互；支持多种 DICOM 模态，并通过 Hanging Protocols 组织工作区以支持多显示器工作。

## 关键参数
- 当前公开 510(k) Summary 未提供可逐字核验的数值参数。

## 组成部分
- 日志与加密模块：系统包含日志和加密模块。
- Hanging Protocols 工作区：通过 Hanging Protocols 组织工作区，支持多显示器工作。

## 原始依据
- [K261874 510(k) Summary (FDA public PDF)](https://www.accessdata.fda.gov/cdrh_docs/pdf26/k261874.pdf)（C）
- [openFDA 510(k) K261874 监管记录](https://api.fda.gov/device/510k.json?search=k_number:%22K261874%22&limit=1)（C）
- [openFDA UDI 查询 Syneris PACS v.1.0.1.0](https://api.fda.gov/device/udi.json?search=Syneris+PACS+v.1.0.1.0)（C）
- [openFDA 召回查询层（K261874）](https://api.fda.gov/device/recall.json?search=k_numbers%3A%22K261874%22&limit=5)（C）
- [openFDA MAUDE查询层（K261874）](https://api.fda.gov/device/event.json?search=device.k_number%3A%22K261874%22&limit=3)（C）

## 未知与边界
- 文本未提供具体性能测试数值、台架测试指标或软件验证测试结果数据。
- 文本未提供临床研究数据。
- 文本未列出具体组件清单（如服务器、查看器等）及其规格。
- 文本未提供系统硬件/软件环境要求或网络安全测试细节。
- 未进行独立临床/工程复核；本案为公开 510(k) Summary 自动抽取 + Founder 批量人工批准（C 级证据）
