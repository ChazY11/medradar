# Harmony Referral System with Harmony OCT Viewer (Octave) — 医疗器械技术档案

> 质量状态：verified · Founder 2026-12-22 批量批准；自动质检 draft_passed；证据等级 C；非独立临床复核

## 摘要
Harmony Referral System（Harmony RS）是一个基于互联网浏览器的软件平台，用于导入、处理、查看、测量和存储临床图像与视频，并管理及传输患者数据、诊断与临床信息及报告。可选的 Harmony OCT Viewer 模块扩展了适应证，用于处理、查看、分析和提供 OCT 及眼底图像的测量。该系统本身不进行任何解释，也不提供治疗建议。

## 预期用途
Harmony RS 预期用于通过直接连接仪器或计算机网络，导入、处理、查看、测量和存储来自眼科诊断仪器的临床图像与视频，并管理及传输患者数据、诊断与临床信息及报告；系统不进行任何解释，也不提供治疗建议。Harmony OCT Viewer 预期用于处理、查看、分析和提供来自任何 OCT 采集设备的临床 OCT 及眼底图像的测量，作为医疗图像通信系统与 Harmony RS 配合使用，不提供治疗建议。

## 技术说明
Harmony RS 是基于互联网浏览器的软件平台，可访问来自不同来源的患者检查数据，可与多种计算机化数字成像设备和第三方软件一起使用；网络通信使用 SSL 加密，并采用带防火墙的安全网络基础设施以及 VPN 和基于 IP 的访问限制。Harmony RS 不执行自动图像分析，而是基于像素提供测量。Harmony OCT Viewer 是 Harmony RS 内的可选模块，其技术特征隔离在该模块内。

## 关键参数
- 软件版本：3.12（Harmony Referral System 的软件版本。）

## 组成部分
- Harmony Referral System (Harmony RS)：基于互联网浏览器的软件平台，用于访问、导入、处理、查看、测量和存储患者检查数据。
- Harmony OCT Viewer：Harmony RS 内的可选模块，用于处理、查看、分析和提供 OCT 及眼底图像的测量。

## 原始依据
- [K253893 510(k) Summary (FDA public PDF)](https://www.accessdata.fda.gov/cdrh_docs/pdf25/k253893.pdf)（C）
- [openFDA 510(k) K253893 监管记录](https://api.fda.gov/device/510k.json?search=k_number:%22K253893%22&limit=1)（C）
- [openFDA UDI 查询 Harmony Referral System with Harmony OCT Viewer (Octave)](https://api.fda.gov/device/udi.json?search=Harmony+Referral+System+with+Harmony+OCT+Viewer+(Octave))（C）
- [openFDA 召回查询层（K253893）](https://api.fda.gov/device/recall.json?search=k_numbers%3A%22K253893%22&limit=5)（C）
- [openFDA MAUDE查询层（K253893）](https://api.fda.gov/device/event.json?search=device.k_number%3A%22K253893%22&limit=3)（C）

## 未知与边界
- 文本未提供临床研究数据。
- 文本未提供具体的定量性能数值或测量精度指标。
- 文本未列出完整的组件清单或硬件要求细节。
- 未进行独立临床/工程复核；本案为公开 510(k) Summary 自动抽取 + Founder 批量人工批准（C 级证据）
