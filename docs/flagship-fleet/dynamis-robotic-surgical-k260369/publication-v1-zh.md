# Dynamis Robotic Surgical System — 医疗器械技术档案

> 质量状态：verified · Founder 2026-12-22 批量批准；自动质检 draft_passed；证据等级 C；非独立临床复核

## 摘要
Dynamis Robotic Surgical System 是 LEM Surgical AG 的集成导航式机器人平台，具备实时追踪能力，用于颈椎、胸椎、腰椎和骶椎入路的脊柱手术。该系统此前已通过 K243326 获准，本次提交旨在扩展导航能力、增强椎体追踪并增加工作流程改进，同时保持相同的预期用途和基本科学技术。

## 预期用途
作为辅助工具，用于精确定位解剖结构，并对器械夹持器或导向管进行空间定位和定向，供外科医生在开放或经皮手术中导航和/或引导合格手术器械，前提是术中 CT 扫描上可识别所需基准标记和刚性患者解剖结构。

## 技术说明
系统通过 DICOM 格式图像（USB 和/或 Direct LAN 传输）与不同术中成像系统配合进行术中规划，建立虚拟患者（DICOM 图像上的点）与物理患者（对应患者解剖结构）之间的配准，并结合计划信息为外科医生在机器人对准合格器械或徒手导航过程中提供视觉辅助。系统还支持个体椎体追踪以监测相对椎体运动，以及稳定工作流程。

## 关键参数
- 当前公开 510(k) Summary 未提供可逐字核验的数值参数。

## 组成部分
- 计算机控制机器人臂：两个计算机控制的机器人臂用于支持手术机器人引导，第三个机器人臂用于夹持和控制 Scout 导航相机。
- 物理推车：所有组件集成在一个物理推车中，部分位于手术台下方；推车采用双侧升降机构来展开和折叠手术机器人臂并固定它们。
- 系统软件：负责所有运动控制、导航、数据存储、用户管理、病例管理和安全功能。
- 器械（注册标记、患者参考标记、手术器械、Dynacans、Dynatrackers）：系统包含的器械包括注册标记、患者参考标记（Patient Marker 和 Vertebra Markers）、手术器械、Dynacans（末端执行器）和 Dynatrackers（通用标记）；这些器械可重复使用，以非无菌状态提供给用户。

## 原始依据
- [K260369 510(k) Summary (FDA public PDF)](https://www.accessdata.fda.gov/cdrh_docs/pdf26/k260369.pdf)（C）
- [openFDA 510(k) K260369 监管记录](https://api.fda.gov/device/510k.json?search=k_number:%22K260369%22&limit=1)（C）
- [openFDA UDI 查询 Dynamis Robotic Surgical System](https://api.fda.gov/device/udi.json?search=Dynamis+Robotic+Surgical+System)（C）
- [openFDA 召回查询层（K260369）](https://api.fda.gov/device/recall.json?search=k_numbers%3A%22K260369%22&limit=5)（C）
- [openFDA MAUDE查询层（K260369）](https://api.fda.gov/device/event.json?search=device.k_number%3A%22K260369%22&limit=3)（C）

## 未知与边界
- 本文件未提供具体的导航精度数值或系统级精度测试结果。
- 本文件未提供临床研究数据。
- 本文件未列出具体的性能参数数值（如精度、范围等）。
- 本文件未提供与 predicate 器械的详细技术对比表或具体差异量化数据。
- 未进行独立临床/工程复核；本案为公开 510(k) Summary 自动抽取 + Founder 批量人工批准（C 级证据）
