# FCT iStream Phase 2 — 医疗器械技术档案

> 质量状态：verified · Founder 2026-12-22 批量批准；自动质检 draft_passed；证据等级 C；非独立临床复核

## 摘要
FCT iStream Phase 2 是一种多层面 CT 系统，与主要对比器械 SCENARIA View Phase 5.0（K250370）具有相同的预期用途和基本科学技术。该器械包含 AutoPose、AutoPositioning、Cardio StillShot 和 Body StillShot 等功能，并新增 Headrest 3 附件。文本结论认为其与主要对比器械实质等同。

## 预期用途
—

## 技术说明
该器械为多层面 CT 系统，具有轴向、螺旋和动态扫描能力；包含基于 AI 的 AutoPose 扫描范围规划辅助和 AutoPositioning 患者定位辅助功能，以及用于减少心脏和身体运动伪影的运动校正重建功能。

## 关键参数
- AutoPose 减少手动调整操作的比例：98.9 %（与常规手动扫描范围设置流程相比，AutoPose 减少所需手动调整操作的评估比例。）
- AutoPositioning 无需手动调整或仅调整一个参数的比例：97.2 %（AutoPositioning 移动患者床后，无需手动调整或仅调整一个定位参数的评估比例。）
- AutoPositioning 双侧 Wilson 95% 置信区间下限：96.0 %（AutoPositioning 评估结果的双侧 Wilson 95% 置信区间下限。）
- Cardio StillShot 在 60 bpm 下的有效时间分辨率：13 ms（数字心脏体模评估中，60 bpm 心率下的有效时间分辨率。）
- Cardio StillShot 在 70 bpm 下的有效时间分辨率：19 ms（数字心脏体模评估中，70 bpm 心率下的有效时间分辨率。）
- Cardio StillShot 在 80 bpm 下的有效时间分辨率：28 ms（数字心脏体模评估中，80 bpm 心率下的有效时间分辨率。）
- Body StillShot 平均重建吞吐量：20.51 images per second（Body StillShot 重建吞吐量评估的平均值。）

## 组成部分
- Headrest 3：该附件未包含在两个对比器械中，已通过适用性能测试评估。

## 原始依据
- [K253836 510(k) Summary (FDA public PDF)](https://www.accessdata.fda.gov/cdrh_docs/pdf25/k253836.pdf)（C）
- [openFDA 510(k) K253836 监管记录](https://api.fda.gov/device/510k.json?search=k_number:%22K253836%22&limit=1)（C）
- [openFDA UDI 查询 FCT iStream Phase 2](https://api.fda.gov/device/udi.json?search=FCT+iStream+Phase+2)（C）
- [openFDA 召回查询层（K253836）](https://api.fda.gov/device/recall.json?search=k_numbers%3A%22K253836%22&limit=5)（C）
- [openFDA MAUDE查询层（K253836）](https://api.fda.gov/device/event.json?search=device.k_number%3A%22K253836%22&limit=3)（C）

## 未知与边界
- 文本未提供预期用途的完整表述。
- 文本未提供适应证。
- 文本未提供 CT 系统具体技术规格（如管电压、管电流、层厚范围等）。
- 文本未提供 AutoPose 和 AutoPositioning 的完整算法细节或训练数据来源。
- 文本未提供 Cardio StillShot 和 Body StillShot 的完整重建算法细节。
- 未进行独立临床/工程复核；本案为公开 510(k) Summary 自动抽取 + Founder 批量人工批准（C 级证据）
