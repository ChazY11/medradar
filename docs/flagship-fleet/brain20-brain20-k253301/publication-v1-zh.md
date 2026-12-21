# BraiN20® (BraiN20) — 医疗器械技术档案

> 质量状态：verified · Founder 2026-12-22 批量批准；自动质检 draft_passed；证据等级 C；非独立临床复核

## 摘要
BraiN20® 是一种有源、便携、非侵入式医疗器械，通过采集和分析体感诱发电位（SSEP）的 N20 皮层反应来监测神经状态。系统由含嵌入式软件、可充电电池、刺激与信号采集电子元件及集成触摸屏显示器的中央单元组成，患者接触通过一次性刺激和记录电极实现。

## 预期用途
用于通过记录体感诱发电位（SSEP）的 N20 反应来监测神经状态；提供客观的电生理信息，不意图独立于临床评估作出诊断。

## 技术说明
设备以同步方式提供受控电刺激并采集电生理信号；嵌入式软件实时分析记录信号，识别 N20 反应的存在与否，并在检测到时确定其潜伏期和振幅，结果直接显示在设备上。

## 关键参数
- 脉冲宽度：100-500 us（BraiN20® 的脉冲宽度规格。）
- 低频滤波器：30 Hz（BraiN20® 的低频滤波设置。）
- 高频滤波器：230 Hz（BraiN20® 的高频滤波设置。）
- EEG 连接器：1.5 mm（BraiN20® 使用 1.5mm DIN 连接器。）
- 患者接触电极使用时长：<24 hours（一次性电极贴附于完整皮肤，用于瞬时使用。）
- 货架期：24 month（加速老化评估支持适用组件的 24 个月货架期。）

## 组成部分
- 中央单元：包含嵌入式软件、可充电电池、刺激与信号采集电子元件及集成触摸屏显示器。
- 一次性刺激和记录电极：贴附于完整皮肤，用于瞬时使用（<24 小时）。

## 原始依据
- [K253301 510(k) Summary (FDA public PDF)](https://www.accessdata.fda.gov/cdrh_docs/pdf25/k253301.pdf)（C）
- [openFDA 510(k) K253301 监管记录](https://api.fda.gov/device/510k.json?search=k_number:%22K253301%22&limit=1)（C）
- [openFDA UDI 查询 BraiN20® (BraiN20)](https://api.fda.gov/device/udi.json?search=BraiN20®+(BraiN20))（C）
- [openFDA 召回查询层（K253301）](https://api.fda.gov/device/recall.json?search=k_numbers%3A%22K253301%22&limit=5)（C）
- [openFDA MAUDE查询层（K253301）](https://api.fda.gov/device/event.json?search=device.k_number%3A%22K253301%22&limit=3)（C）

## 未知与边界
- 文本未提供适应证（indications for use）的具体表述。
- 文本未提供电流密度（Current Density）数值，标注为 Not stated。
- 文本未提供刺激电流、振幅等具体刺激参数数值。
- 文本未提供临床研究数据。
- 文本未提供具体的台架测试结果数值。
- 未进行独立临床/工程复核；本案为公开 510(k) Summary 自动抽取 + Founder 批量人工批准（C 级证据）
