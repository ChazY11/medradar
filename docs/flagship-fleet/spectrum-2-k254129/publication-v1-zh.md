# Spectrum-2 — 医疗器械技术档案

> 质量状态：verified · Founder 2026-12-22 批量批准；自动质检 draft_passed；证据等级 C；非独立临床复核

## 摘要
Spectrum-2 是 Neko Health AB 的 II 类血氧计（21 CFR 870.2700，产品代码 MUD），采用非接触式空间频域成像（SFDI）光学技术。该设备用于在循环或灌注检查中记录和监测浅表组织氧合水平的变化，且仅限在 Neko Health 临床设施内使用。

## 预期用途
Spectrum-2 仅限在 Neko Health 临床设施内使用，不用于其他医疗机构或普通医疗诊所；设备由合格 Neko Health 人员运输安装后不得再移动。

## 技术说明
采用非接触式空间频域成像（SFDI），通过结构化照明和基于光谱模型的回返光分析测量组织；投影仪发出多种波长和空间频率的光图案，相机对反射光成像（约 500 至 1000 nm），用于建模皮肤散射与吸收特性。设备还包含 655nm 2 类激光距离传感器，仅用于定位阶段测量工作距离，不参与组织氧合计算。

## 关键参数
- 电源电压：100 - 240 VAC（市电供电，50/60 Hz。）
- 功耗：230 VA（市电供电功耗。）
- 工作环境温度：15 to 30 °C（工作条件，对应 59 至 86°F。）
- 工作湿度：20 to 90 % RH（工作条件。）
- 储存温度：-40°C to 70°C °C（储存条件，对应 -40 至 158°F。）
- 储存湿度：10 to 100 %（储存条件，包括凝露。）
- 气压：50 kPa to 110 kPa kPa（储存条件。）
- 预期使用寿命：10 years（预期使用寿命。）

## 组成部分
- 655nm Class 2 激光距离传感器：仅用于定位阶段测量工作距离，不参与光学测量系统及组织氧合计算。
- LED 光源：提供可见光和近红外光，用于投射 SFDI 图案。
- 投影仪：发出多种波长和多种空间频率的光图案。
- 相机：对每个照明波长的反射光成像，用于建模皮肤散射和吸收特性。

## 原始依据
- [K254129 510(k) Summary (FDA public PDF)](https://www.accessdata.fda.gov/cdrh_docs/pdf25/k254129.pdf)（C）
- [openFDA 510(k) K254129 监管记录](https://api.fda.gov/device/510k.json?search=k_number:%22K254129%22&limit=1)（C）
- [openFDA UDI 查询 Spectrum-2](https://api.fda.gov/device/udi.json?search=Spectrum-2)（C）
- [openFDA 召回查询层（K254129）](https://api.fda.gov/device/recall.json?search=k_numbers%3A%22K254129%22&limit=5)（C）
- [openFDA MAUDE查询层（K254129）](https://api.fda.gov/device/event.json?search=device.k_number%3A%22K254129%22&limit=3)（C）

## 未知与边界
- 文本未提供具体的测量精度、准确度数值或临床性能指标数值。
- 文本未提供临床研究的样本量、研究设计细节或统计结果数值。
- 文本未列出完整的组件清单或软件版本信息。
- 文本未提供具体的波长列表或 LED 数量。
- 未进行独立临床/工程复核；本案为公开 510(k) Summary 自动抽取 + Founder 批量人工批准（C 级证据）
