# Cube 4D Navigation System, VirtuEye Pro — 医疗器械技术档案

> 质量状态：verified · Founder 2026-12-22 批量批准；自动质检 draft_passed；证据等级 C；非独立临床复核

## 摘要
Cube 4D Navigation System（含 VirtuEye Pro）是 Fiagon GmbH 的影像引导手术系统，利用电磁追踪技术在术前 CT/MRI 影像上显示器械位置。该系统在已获准的 Cube Navigation System（K211291）基础上增加 VirtuEye Pro 注册组件并更新软件，声明不改变适应证、预期用途或性能与安全要求。

## 预期用途
作为辅助工具，在开放或经皮手术中精确定位解剖结构；适用于立体定向手术可能适用的任何医学情况，且 ENT 手术领域内的刚性解剖结构（如鼻旁窦、乳突解剖）可相对于基于 CT 或 MR 的解剖模型被识别。

## 技术说明
基于电磁空间测量原理：带集成传感器的器械与装有定位器的患者在场发生器产生的电磁场中被定位；导航信息显示需经影像-患者配准，配准通过用户触觉（导航器械）或非触觉（VirtuEye/VirtuEye Pro 注册设备）表面匹配完成，随后将器械空间位置叠加显示于影像数据。

## 关键参数
- 电气安全标准：60601-1 IEC（Cube 4D 系统符合 IEC 60601-1:2020。）
- 电磁兼容标准：60601-1-2 IEC（Cube 4D 系统符合 IEC 60601-1-2:2020。）

## 组成部分
- VirtuEye Pro：用于非触觉照片配准的注册设备，较 VirtuEye V2 更紧凑，不再需要 MapperFrame 确定位置，采用更新的立体相机配置以更高分辨率记录目标区域。
- VirtuEye：用于非触觉表面匹配配准的注册设备。
- navigation sensor (field generator)：产生电磁场的场发生器，在 Cube 4D 系统中称为 navigation sensor。
- localizers：安装于患者身上的定位器元件，在电磁场中被空间测量。

## 原始依据
- [K261540 510(k) Summary (FDA public PDF)](https://www.accessdata.fda.gov/cdrh_docs/pdf26/k261540.pdf)（C）
- [openFDA 510(k) K261540 监管记录](https://api.fda.gov/device/510k.json?search=k_number:%22K261540%22&limit=1)（C）
- [openFDA UDI 查询 Cube 4D Navigation System, VirtuEye Pro](https://api.fda.gov/device/udi.json?search=Cube+4D+Navigation+System,+VirtuEye+Pro)（C）
- [openFDA 召回查询层（K261540）](https://api.fda.gov/device/recall.json?search=k_numbers%3A%22K261540%22&limit=5)（C）
- [openFDA MAUDE查询层（K261540）](https://api.fda.gov/device/event.json?search=device.k_number%3A%22K261540%22&limit=3)（C）

## 未知与边界
- 未提供 VirtuEye Pro 立体相机的具体分辨率数值。
- 未提供台架精度测试的具体样本量、测试条件或统计细节。
- 未提供软件版本号或软件变更的具体描述。
- 未提供临床使用数据或上市后性能数据。
- 未进行独立临床/工程复核；本案为公开 510(k) Summary 自动抽取 + Founder 批量人工批准（C 级证据）
