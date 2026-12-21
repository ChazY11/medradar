# LithoVue Elite Digital Flexible Ureteroscope System — 医疗器械技术档案

> 质量状态：verified · Founder 2026-12-22 批量批准；自动质检 draft_passed；证据等级 C；非独立临床复核

## 摘要
LithoVue Elite 数字柔性输尿管镜系统由 StoneSmart Connect 控制台和一次性数字柔性输尿管镜（含或不含压力监测功能）组成，用于经尿道或经皮进入泌尿道进行观察和操作。本次提交涉及控制台软件更新，利用输尿管镜远端尖端的压阻式 MEMS 压力传感器实现术中实时液体温度监测，并在外接显示器上显示。

## 预期用途
用于经尿道或经皮途径观察泌尿道（尿道、膀胱、输尿管、肾盏和肾乳头）的器官、腔隙和管道，并可与内镜附件配合进行各种诊断和治疗操作。

## 技术说明
照明由输尿管镜手柄内的 LED 产生，经光纤照明纤维传输至远端尖端透镜；远端尖端的数字 CMOS 成像器提供手术野原始图像数据，经手柄和脐带传输至控制台处理并输出至外接显示器。温度监测通过利用输尿管镜远端尖端现有的压阻式 MEMS 压力传感器实现，控制台仅在连接兼容输尿管镜时激活该功能。

## 关键参数
- 当前公开 510(k) Summary 未提供可逐字核验的数值参数。

## 组成部分
- StoneSmart Connect Console：控制台，处理图像数据并输出至外接显示器，软件更新后支持温度监测功能。
- LithoVue Elite Single-Use Digital Flexible Ureteroscope with Pressure Monitoring：一次性数字柔性输尿管镜，带压力监测功能，远端尖端含压阻式 MEMS 压力传感器。
- piezoresistive MEMS pressure sensor：位于输尿管镜远端尖端的压阻式 MEMS 压力传感器，其固有能力被用于实现温度监测。
- digital CMOS imager：位于输尿管镜远端尖端的数字 CMOS 成像器，提供手术野原始图像数据。
- LED and fiber-optic illumination fiber：手柄内的 LED 产生照明，经光纤照明纤维传输至远端尖端透镜。

## 原始依据
- [K261153 510(k) Summary (FDA public PDF)](https://www.accessdata.fda.gov/cdrh_docs/pdf26/k261153.pdf)（C）
- [openFDA 510(k) K261153 监管记录](https://api.fda.gov/device/510k.json?search=k_number:%22K261153%22&limit=1)（C）
- [openFDA UDI 查询 LithoVue Elite Digital Flexible Ureteroscope System](https://api.fda.gov/device/udi.json?search=LithoVue+Elite+Digital+Flexible+Ureteroscope+System)（C）
- [openFDA 召回查询层（K261153）](https://api.fda.gov/device/recall.json?search=k_numbers%3A%22K261153%22&limit=5)（C）
- [openFDA MAUDE查询层（K261153）](https://api.fda.gov/device/event.json?search=device.k_number%3A%22K261153%22&limit=3)（C）

## 未知与边界
- 文本未提供温度监测的测量范围、精度或分辨率等具体数值规格。
- 文本未提供台架测试的具体结果数据。
- 文本未提供临床研究数据。
- 文本未明确列出 predicate 器械的具体名称或编号。
- 文本未提供 PCCP 中计划修改的详细测试结果。
- 未进行独立临床/工程复核；本案为公开 510(k) Summary 自动抽取 + Founder 批量人工批准（C 级证据）
