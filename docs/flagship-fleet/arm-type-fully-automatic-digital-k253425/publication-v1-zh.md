# Arm-type Fully Automatic Digital Blood Pressure Monitor (DBP-6194-P,DBP-6294B-P,DBP-6195P,DBP-6295B-P, DBP-6196P,DBP-6296B-P,DBP-61E1-P, DBP-62E1B-P,DBP-62E3B-P,DBP-61E2-P,DBP-62E2B-P,DBP-61E3-P,DBP-6173-P,DBP-6273B-P,DBP-6179-P,DBP-6279B-P) — 医疗器械技术档案

> 质量状态：verified · Founder 2026-12-22 批量批准；自动质检 draft_passed；证据等级 C；非独立临床复核

## 摘要
JOYTECH Healthcare 的臂式全自动数字血压计系列（K253425）为自动、无创血压测量系统，用于家庭和临床环境的非处方（OTC）使用。该系列采用示波法测量收缩压、舒张压和脉率，并可通过内置 2.4GHz BLE 模块与 JoyTech APP 连接。FDA 认定其与已上市 predicate 器械实质等同。

## 预期用途
用于测量 12 岁以上成人及青少年的血压（收缩压和舒张压）和脉率，适用臂围 22–36 cm、22–42 cm 或 32–48 cm；亦适用于血压正常、妊娠期高血压或子痫前期的孕妇（臂围 22–42 cm）。

## 技术说明
采用示波法：内置可控压电泵向袖带充气，电动自动快速放气阀放气；微处理器内软件算法分析脉搏波形数据以确定脉率、收缩压和舒张压。通过比较检测到脉搏波的最长与最短时间间隔与平均时间间隔，当差异超过 25% 时显示不规则心跳警告信号。

## 关键参数
- 袖带压力测量范围：0 to 299 mmHg（袖带可测量压力范围）
- 脉率测量范围：30 to 180 beats/min（脉率测量范围）
- 不规则心跳判定阈值：25 %（脉搏波时间间隔差异超过该比例时显示警告）
- 孕妇临床研究收缩压平均差：-0.89 mmHg（孕妇临床验证结果）
- 孕妇临床研究舒张压平均差：-0.17 mmHg（孕妇临床验证结果）
- 脉率验证 RMSE：less than 3 bpm（脉率临床验证结果）

## 组成部分
- 压电泵：内置可控压电泵，用于向袖带充气
- 电动自动快速放气阀：用于袖带放气
- 2.4GHz BLE 模块：嵌入式蓝牙模块，用于连接附近 BT 接收终端
- LCD 显示屏：测量结束后显示结果

## 原始依据
- [K253425 510(k) Summary (FDA public PDF)](https://www.accessdata.fda.gov/cdrh_docs/pdf25/k253425.pdf)（C）
- [openFDA 510(k) K253425 监管记录](https://api.fda.gov/device/510k.json?search=k_number:%22K253425%22&limit=1)（C）
- [openFDA UDI 查询 Arm-type Fully Automatic Digital Blood Pressure Monitor (DBP-6194-P,DBP-6294B-P,DBP-6195P,DBP-6295B-P, DBP-6196P,DBP-6296B-P,DBP-61E1-P, DBP-62E1B-P,DBP-62E3B-P,DBP-61E2-P,DBP-62E2B-P,DBP-61E3-P,DBP-6173-P,DBP-6273B-P,DBP-6179-P,DBP-6279B-P)](https://api.fda.gov/device/udi.json?search=Arm-type+Fully+Automatic+Digital+Blood+Pressure+Monitor+(DBP-6194-P,DBP-6294B-P,DBP-6195P,DBP-6295B-P,+DBP-6196P,DBP-6296B-P,DBP-61E1-P,+DBP-62E1B-P,DBP-62E3B-P,DBP-61E2-P,DBP-62E2B-P,DBP-61E3-P,DBP-6173-P,DBP-6273B-P,DBP-6179-P,DBP-6279B-P))（C）
- [openFDA 召回查询层（K253425）](https://api.fda.gov/device/recall.json?search=k_numbers%3A%22K253425%22&limit=5)（C）
- [openFDA MAUDE查询层（K253425）](https://api.fda.gov/device/event.json?search=device.k_number%3A%22K253425%22&limit=3)（C）

## 未知与边界
- 各型号的完整功能配置表（如记忆容量、蓝牙、语音等）未在节选中完整呈现。
- 未提供各型号的具体尺寸、重量等完整规格。
- 未提供 predicate 器械的详细技术参数以逐项比较。
- 未进行独立临床/工程复核；本案为公开 510(k) Summary 自动抽取 + Founder 批量人工批准（C 级证据）
