# 旗舰案例 C · 迈瑞、飞利浦、GE HealthCare 患者监护技术路线与产品演进

状态：由现有 A01/A02/A04/A05/A06 患者监护系列报告汇总的旗舰入口；**FDA 编号核验仅覆盖 A01/A02 的 12 个 K 号**，其余报告和声称待核验。
生产阅读：[A01 GE CARESCAPE](https://medradar.icu/library/A01) · [A02 Masimo SET](https://medradar.icu/library/A02) · [A04 Masimo Root/rainbow/Radius](https://medradar.icu/library/A04) · [A05 Baxter/Hillrom](https://medradar.icu/library/A05) · [A06 ZOLL](https://medradar.icu/library/A06)

## 三条路线，5 分钟看懂
1. **GE HealthCare CARESCAPE：模块化采集平台。** A01 指出其核心不是单台床旁机，而是 CARESCAPE ONE 主机 + 可插拔微模块（TruSignal ECG/PRES/TEMP/SpO2）+ DOCK + Canvas 中央监护网络；升级可从「换整机」转为加模块/底座/软件许可。
2. **Masimo：信号处理算法与传感器生态。** A02 把 SET 的价值定位在运动伪影、低灌注、静脉血搏动、环境光和肤色差异下的可解释 SpO2；A04 延伸到 Root/rainbow/Radius 多参数平台、可穿戴与医院自动化。厂商白皮书是自述，不能当独立疗效证据。
3. **患者监护不是只比屏幕和通道数。** 报警链、数据连续性、传感器/耗材生态、模块化扩展和临床验证，是更接近研发决策的指标。

## 独立核验的 FDA 510(k) 锚点（openFDA 实查，2026-12-19）
| 报告 | K 号 | device_name（摘要） | 申请人 | 决定日期 |
|---|---|---|---|---|
| A01 | K190008 | Carescape One | GE Healthcare | 2019-12-20 |
| A01 | K191106 | C50 and C80 Multi-parameter Patient Monitor | Shenzhen Comen Medical Instruments Co.,Ltd | 2019-12-13 |
| A01 | K192972 | Patient Monitor | Shenzhen Mindray Bio-Medical Electronics Co., Ltd. | 2020-05-07 |
| A01 | K200494 | CARESCAPE ONE and DOCK FO / ECG / TEMP / PRES | GE Healthcare | 2020-03-29 |
| A01 | K213234 | CARESCAPE ONE / DOCK F0 / 模块 | Ge Medical Systems Information Technologies, Inc. | 2022-04-12 |
| A01 | K223531 | CARESCAPE Canvas 1000 / Smart Display / D19 / F2 Frame | GE Healthcare Finland Oy | 2023-04-06 |
| A01 | K260343 | Carescape Canvas 1000; Carescape Canvas Smart Display | GE Healthcare Finland Oy | 2026-08-28 |
| A01 | K260656 | Carescape ONE; Dock F0; TruSignal ECG/PRES/TEMP/SpO2 | GE Healthcare Finland Oy | 2026-09-01 |
| A02 | K080238 | MASIMO RAINBOW SET RADICAL 7 / RAD 87 PULSE CO-OXIMETER | Masimo Corporation | 2008-05-12 |
| A02 | K170168 | Masimo Rad-97 and Accessories | Masimo Corporation | 2017-09-14 |
| A02 | K180046 | Masimo Rad-97 and Accessories | Masimo Corporation | 2018-10-23 |
| A02 | K191059 | Masimo Rad-97 and Accessories | Masimo Corporation | 2019-12-27 |

核验方法：逐条查询 openFDA device/510k；12/12 返回匹配。A04/A05/A06 的监管编号本轮未逐条重查，标为待核验。

## 迈瑞与飞利浦的当前可证实边界
- 迈瑞：A01 的 K192972（Patient Monitor，2020-05-07，Shenzhen Mindray）已独立核验；A01 另有迈瑞/科曼同品码对照，但具体产品代际、参数和传感器技术需查看 K192972 summary 原文，本轮未逐页解析。
- 飞利浦：A01 把 Philips 列入竞争企业列表，但本轮没有独立核验 Philips 专属 K 号；**不能把 Philips 的技术路线、型号或性能写成已核验事实**。这是旗舰 C 的下一个补齐点（高优先级）。
- 迈瑞/飞利浦完整患者监护报告不在当前 36 份 manifest 中；A01 只覆盖部分对照证据。

## 临床与证据边界（来自 A02，需继续读原文）
- 运动/低灌注下，不同研究提示 SpO2 误差与漏诊风险；肤色分层研究提示深色皮肤可能高估 SaO2；这些是设备类别证据，不应直接写成某一型号的优劣。
- NCT06432881、NCT06063148 等在 A02 中只依据注册记录；本轮未读取结果或论文，标为待核验。
- 厂商白皮书/产品页只作功能描述，不作独立验证。

## 对研发的启示与下一步
1. 评估患者监护平台时，把「主机/模块/DOCK/中央站/报警链/数据连续性」拆开做接口与失效模式清单。
2. SpO2 研发必须把运动、低灌注与肤色分层纳入验证矩阵，不能只报静息、健康志愿者数据。
3. 下一轮补齐：Philips IntelliVue 与 Mindray BeneVision 的官方监管/产品证据；A04/A05/A06 逐条 K 号核验；A01/A02 论文全文与结果核验。