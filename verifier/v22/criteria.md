# SURGICAL FLAGSHIP RESEARCH 001 · v22 验收标准

## 本轮范围

在 v20 九款基础上新增 Stryker Sonopet iQ，累计十款。v21 是缺失基线与初版门槛；v22 根据 FDA 原文修正刀头数量，并补充 Pulse Control、RISE、Series III 和上市后边界。只验收研究档案与证据链，不宣称生产接入。

## 新增通过条件

1. Sonopet iQ 具有独立 JSON 与中文深读稿，产品 ID 为 `SURG-SONOPETIQ-001`，slug 为 `sonopet-iq`。
2. K213824 的 25 kHz、十六（16）种钛刀头和 75.5 kPa 必须保留；P2 卡“15 种”只能作为待核冲突，不得取代监管原文。
3. 控制台、复用手柄和一次性冲洗吸引盒件的 UDI 与复用/灭菌属性必须分开；不得把代表性 UDI 当作完整兼容矩阵。
4. Pulse Control、37 cm 一次性刀头、RISE / DCM 激活通信分别记录；Series III / iQ+ 的 25.4 kHz 和新流量条件不得回写基础 iQ。
5. MAUDE 总数与单例热损伤只作限定证据，6 条 Sonopet 家族召回不得错配为当前 K190070 召回。
6. 英国官方采购额必须保持 Sonopet iQ + Malis 打包口径，不得反推主机或耗材单价。
7. 候选队列、有效来源、提交状态与质量指标同步到十款；所有运行追加到 `verifier/runs/surgical-flagships-v22.log`。

## 与 v21 的差异

v21 初步要求保留 P2 的 15 种刀头并允许后续修正；v22 直接以监管原文的 16 种为通过门槛，同时新增代际、打包采购和具体上市后证据检查。v21 及其失败基线保留，不覆盖。
