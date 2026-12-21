# BedDot (G1) — 医疗器械技术档案

> 质量状态：verified · Founder 2026-12-22 批量批准；自动质检 draft_passed；证据等级 C；非独立临床复核

## 摘要
BedDot (G1) 是一种非接触式、床装式生命体征监测仪，用于在验证工作范围内连续测量成人呼吸频率（RR）及运动。该设备为 Class II 呼吸频率监测仪（21 CFR 868.2375，产品代码 BZQ），通过 510(k) K253274 被判定与 EarlySense InSight System（K152911）实质等同。

## 预期用途
用于在医院病房或诊所环境中，对仰卧静息状态的成人患者连续测量呼吸频率（RR，验证工作范围 12–24 次/分）及运动。

## 技术说明
采用安装在床架下方的基于检波器（geophone）的振动传感元件，采集心脏活动、呼吸和身体运动产生的低幅机械微动信号，再经信号处理得出呼吸频率等生理参数。

## 关键参数
- 呼吸频率验证工作范围：12–24 breaths/min（预期用途声明中的呼吸频率验证工作范围。）
- 研究人群体重下限：50 Kg（预期用途声明中研究成人的体重范围下限。）
- 研究人群体重上限：115 Kg（预期用途声明中研究成人的体重范围上限。）
- 呼吸频率平均绝对误差：1.77 breaths/min（临床验证研究中 BedDot 呼吸频率输出的 MAE。）
- 呼吸频率均方根误差：2.80 breaths/min（临床验证研究中 BedDot 呼吸频率输出的 RMSE。）
- 呼吸频率标准差：2.57 breaths/min（临床验证研究中 BedDot 呼吸频率输出的 STD。）
- 临床研究受试者总数：52 adult subjects（临床验证研究纳入并分析的成人受试者数量。）

## 组成部分
- geophone-based vibration sensing element：安装在床架下方的检波器式振动传感元件，用于采集机械微动信号。

## 原始依据
- [K253274 510(k) Summary (FDA public PDF)](https://www.accessdata.fda.gov/cdrh_docs/pdf25/k253274.pdf)（C）
- [openFDA 510(k) K253274 监管记录](https://api.fda.gov/device/510k.json?search=k_number:%22K253274%22&limit=1)（C）
- [openFDA UDI 查询 BedDot (G1)](https://api.fda.gov/device/udi.json?search=BedDot+(G1))（C）
- [openFDA 召回查询层（K253274）](https://api.fda.gov/device/recall.json?search=k_numbers%3A%22K253274%22&limit=5)（C）
- [openFDA MAUDE查询层（K253274）](https://api.fda.gov/device/event.json?search=device.k_number%3A%22K253274%22&limit=3)（C）

## 未知与边界
- 文本未提供设备的具体尺寸、重量、电源/电池规格或无线通信参数。
- 文本未提供呼吸频率在 12–24 次/分范围之外的性能数据。
- 文本未提供儿童、非仰卧或活动状态人群的数据。
- 文本未列出除检波器传感元件外的其他组件清单。
- 文本未提供货架期与可靠性的具体数值结果。
- 未进行独立临床/工程复核；本案为公开 510(k) Summary 自动抽取 + Founder 批量人工批准（C 级证据）
