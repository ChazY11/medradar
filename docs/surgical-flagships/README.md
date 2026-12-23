# SURGICAL FLAGSHIP RESEARCH 001

MedRadar 大外科旗舰产品研究专项。首批目标是建立可复核、可接续的主机—耗材中文技术档案，不追求把尺寸变体凑成数量。

## 三批九款 + 第四批单款，共十款

| 产品 | 研究价值 | 监管锚点 | 档案 |
|---|---|---|---|
| Ethicon GEN11 | HARMONIC + ENSEAL 双能量主机、软件与耗材生态 | K101990 / K141122 / K200841；UDI 20705036013959 | [中文深读](ethicon-gen11/README.md) · [JSON](../data/surgical-flagships/ethicon-gen11.json) |
| Medtronic Sonicision 7 | 无线超声系统、7/5 mm 双模式、复用件与一次性刀头 | K212301；四种 SCD7A + SCG7 + SCBA | [中文深读](sonicision-7/README.md) · [JSON](../data/surgical-flagships/sonicision-7.json) |
| Ethicon ECHELON 3000 | 电动吻合器、六型号、GST 钉仓与后续 4000 代际 | K213633 / K241629；NCT05519215 | [中文深读](echelon-3000/README.md) · [JSON](../data/surgical-flagships/echelon-3000.json) |
| Valleylab LS10 | 单通道 LigaSure 主机、TissueFect、RFID 与成本线索 | K143654；2 个 UDI-DI；PMID 36843794 | [中文深读](valleylab-ls10/README.md) · [JSON](../data/surgical-flagships/valleylab-ls10.json) |
| Erbe VIO 3 | 通用电外科、模块化 APC、VIO 3/3n 分代 | K190823 / K251108；双 GTIN | [中文深读](erbe-vio-3/README.md) · [JSON](../data/surgical-flagships/erbe-vio-3.json) |
| Applied Voyant | 三模式主机、器械内置软件、Maryland/Open/Fine 耗材 | K252412 / K222284 / K202818 / K252740；6 个 UDI-DI | [中文深读](applied-voyant/README.md) · [JSON](../data/surgical-flagships/applied-voyant.json) |
| Valleylab FT10 | 434k/s 组织监测、RFID、FX/LS 变体、5.0 软件 | K151649 / K191601 / K241085；2 个 UDI-DI；47,901 台软件纠正 | [中文深读](valleylab-ft10/README.md) · [JSON](../data/surgical-flagships/valleylab-ft10.json) |
| ForceTriad | 旧代综合平台、Instant Response、双极切除 375 W | K110268；3 个 UDI；软件 3.30+ | [中文深读](forcetriad/README.md) · [JSON](../data/surgical-flagships/forcetriad.json) |
| Erbe VIO 3n | 五种配置、endoCUT U、软件与网络安全验证 | K251108；GTIN 04050147023741 | [中文深读](erbe-vio-3n/README.md) · [JSON](../data/surgical-flagships/erbe-vio-3n.json) |
| Stryker Sonopet iQ | 超声吸引、Pulse Control、RFID、RISE 与一次性盒件 | K190070 / K213824 / K223770 / K243930；Series III 分代 | [中文深读](sonopet-iq/README.md) · [JSON](../data/surgical-flagships/sonopet-iq.json) |

## 读法

- 先读每款的“30 秒结论”和“核心参数与逐条证据”。
- 所有未知项保留为未知，不用同系列参数补齐。
- 厂商资料、监管资料、动物/台架证据、人体临床证据分开阅读。
- 上市后报告只作风险信号，不能计算故障率或证明因果。

## 接续文件

- [现有项目机制审计](PROJECT-AUDIT.md)
- [候选队列、质量指标与提交状态](QUEUE.md)
- [四批研究日报](DAILY-2026-12-23.md)

## 验收

```bash
python3 verifier/v22/verify.py
```

验收历史位于 `verifier/runs/surgical-flagships-v18.log` 至 `verifier/runs/surgical-flagships-v22.log`，包括失败基线、初步标准、来源修正和最终复核。本轮为自审，不声称独立验收。

## 发布边界

本目录是研究交付，不是第二套网站。未修改生产数据库、公共页面模板、公共 PDF 产品清单或部署配置。新档案接入网页/PDF前，需要按 [项目机制审计](PROJECT-AUDIT.md) 的发布步骤另行验收。
