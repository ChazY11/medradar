# Enobio Dx (Enobio Dx 8);Enobio Dx (Enobio Dx 20);Enobio Dx (Enobio Dx 32) — 医疗器械技术档案

> 质量状态：verified · Founder 2026-12-22 批量批准；自动质检 draft_passed；证据等级 C；非独立临床复核

## 摘要
Enobio Dx 是 Neuroelectrics Barcelona S.L.U. 的便携式无线电池供电脑电图（EEG）系统，提供 8、20、32 通道三种型号，用于医院及其他医疗环境中的临床患者监测，作为诊断辅助。系统通过带电极的帽采集头皮电生理信号，经数字化后以 WiFi 传输至装有专用软件 NIC-EnobioDx 的主机。本次为 Special 510(k)（K261604），相对已上市 predicate K162681 增加了 Holter 模式自主记录、双电池配置和 TCP/TLS 安全通信。

## 预期用途
用于记录脑电图（EEG）的无线、电池供电、便携式电生理传感器系统，提供 8、20、32 通道三种型号，用于医院及其他医疗环境中的临床患者监测；采集、存储、传输并显示电生理信号，作为诊断辅助。系统将带电极帽采集的模拟 EEG 信号数字化，并通过 WiFi 传输至装有软件的专用主机。仅限受过培训的医疗人员使用，且仅限由医师销售或按医师医嘱销售。

## 技术说明
系统通过带电极的帽采集模拟 EEG 信号并数字化，使用 WiFi 将数据传输至专用主机软件 NIC-EnobioDx；本次修改增加 Holter 模式（由嵌入式固件管理协议执行，数据直接存于 Necbox 的 SD 卡，无需持续连接主机）、双电池配置（仅增加工作时长）以及 TCP/TLS 安全通信（向网络内授权的第三方软件流式传输数据）。设备本身不独立连接外部网络，未引入新的诊断或分析功能，也无算法或数据处理修改。

## 关键参数
- 当前公开 510(k) Summary 未提供可逐字核验的数值参数。

## 组成部分
- NIC-EnobioDx 主机软件：提供配置、控制、可视化和数据管理功能。
- 带电极的帽：用于采集模拟 EEG 信号。
- Necbox SD 卡：Holter 模式下 EEG 数据可直接采集并存储于 Necbox 的 SD 卡。
- 双电池配置：双电池配置仅增加工作时长。

## 原始依据
- [K261604 510(k) Summary (FDA public PDF)](https://www.accessdata.fda.gov/cdrh_docs/pdf26/k261604.pdf)（C）
- [openFDA 510(k) K261604 监管记录](https://api.fda.gov/device/510k.json?search=k_number:%22K261604%22&limit=1)（C）
- [openFDA UDI 查询 Enobio Dx (Enobio Dx 8);Enobio Dx (Enobio Dx 20);Enobio Dx (Enobio Dx 32)](https://api.fda.gov/device/udi.json?search=Enobio+Dx+(Enobio+Dx+8);Enobio+Dx+(Enobio+Dx+20);Enobio+Dx+(Enobio+Dx+32))（C）
- [openFDA 召回查询层（K261604）](https://api.fda.gov/device/recall.json?search=k_numbers%3A%22K261604%22&limit=5)（C）
- [openFDA MAUDE查询层（K261604）](https://api.fda.gov/device/event.json?search=device.k_number%3A%22K261604%22&limit=3)（C）

## 未知与边界
- 文本未给出具体性能测试数值结果或接受标准数值。
- 文本未提供临床研究数据。
- 文本未列出电池容量、工作时长、通道采样率等具体规格数值。
- 文本未提供 TCP/TLS 通信的具体安全参数或版本信息。
- 未进行独立临床/工程复核；本案为公开 510(k) Summary 自动抽取 + Founder 批量人工批准（C 级证据）
