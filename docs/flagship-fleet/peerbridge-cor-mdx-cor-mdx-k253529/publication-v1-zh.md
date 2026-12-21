# Peerbridge COR MDx (Cor MDx) — 医疗器械技术档案

> 质量状态：verified · Founder 2026-12-22 批量批准；自动质检 draft_passed；证据等级 C；非独立临床复核

## 摘要
Peerbridge Cor MDx 是一种回顾性动态心电图（ECG）记录器，配有患者激活的事件按钮，可记录最长 14 天的外部 ECG 数据。记录数据在佩戴期结束后由合格临床人员手动回顾性审阅和解读。该设备不执行自动心律失常检测、实时分析或诊断性解读。

## 预期用途
用于记录最长 14 天的外部 ECG 数据，供合格临床人员在佩戴期结束后进行手动回顾性审阅和解读；设备本身仅用于手动解读。

## 技术说明
设备保留与 predicate 相同的基本 ECG 采集架构，包括双通道配置（Channel 2 和 Channel 3）、200 Hz 采样率、16-bit 分辨率、0.5 Hz 至 40 Hz 频率响应、电极几何形状与尺寸，以及 Ag-AgCl 湿电极配置。完整 ECG 记录存储在设备上，直至研究结束时下载。

## 关键参数
- 最大记录时长：14 days（Cor MDx 最长记录时长，predicate 为最长 7 天。）
- 采样率：200 Hz（ECG 采样率，与 predicate 相同。）
- 分辨率：16 bit（ECG 分辨率，与 predicate 相同。）
- 频率响应下限：0.5 Hz（频率响应范围 0.5 Hz 至 40 Hz。）
- 频率响应上限：40 Hz（频率响应范围 0.5 Hz 至 40 Hz。）

## 组成部分
- 可重复使用的可穿戴 ECG 传感器：可重复使用的可穿戴 ECG 传感器。
- 一次性粘性电极：一次性使用的粘性电极。
- 基于云的临床平台：包括 Clinical Portal 和 PBTS API（traceability API）。
- 再处理应用程序：生成 Full Disclosure Report 并交付至 Clinical Portal。

## 原始依据
- [K253529 510(k) Summary (FDA public PDF)](https://www.accessdata.fda.gov/cdrh_docs/pdf25/k253529.pdf)（C）
- [openFDA 510(k) K253529 监管记录](https://api.fda.gov/device/510k.json?search=k_number:%22K253529%22&limit=1)（C）
- [openFDA UDI 查询 Peerbridge COR MDx (Cor MDx)](https://api.fda.gov/device/udi.json?search=Peerbridge+COR+MDx+(Cor+MDx))（C）
- [openFDA 召回查询层（K253529）](https://api.fda.gov/device/recall.json?search=k_numbers%3A%22K253529%22&limit=5)（C）
- [openFDA MAUDE查询层（K253529）](https://api.fda.gov/device/event.json?search=device.k_number%3A%22K253529%22&limit=3)（C）

## 未知与边界
- 文本未提供 ECG 信噪比的具体数值结果。
- 文本未提供 14 天功能记录测试的具体通过标准或结果数据。
- 文本未提供电池续航或充电时间的具体数值。
- 文本未提供无线共存测试的具体结果。
- 文本未提供软件版本或网络安全测试的具体结果。
- 未进行独立临床/工程复核；本案为公开 510(k) Summary 自动抽取 + Founder 批量人工批准（C 级证据）
