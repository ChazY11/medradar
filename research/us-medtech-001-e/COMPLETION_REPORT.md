# US MEDTECH DEEP RESEARCH 001-E 完成报告

日期：2026-12-18  
分支：`research/us-medtech-001-e`  
生产写入：无

## 交付范围

完成 10 份中文专业深度报告，每份均含 Markdown、PDF、来源清单、关键数据、监测信号与结构化元数据。研究聚焦资本流向、跨企业战略、技术商业化、产业壁垒与中国研发决策，没有重复编写 001-A/B/C/D 的产品说明书。

| 报告 | 核心交付判断 |
|---|---|
| 01 并购地图 | 股权价值、企业价值、现金、里程碑与交割估值不可混加；Penumbra 仍待交割，JenaValve 已终止。 |
| 02 CGM | Abbott 与 Dexcom 的竞争已进入多指标、AID、OTC、支付与质量体系，不能用单项 MARD 排名。 |
| 03 Boston Scientific | FARAPULSE 已规模化；SEISMIQ 刚获批，TIVUS 仍在临床，Penumbra 未计入现有版图。 |
| 04 J&J 机器人 | OTTAVA 已获 De Novo 并首装，但证据仍是工具性能与早期商业导入，不是规模替代。 |
| 05 GE HealthCare | 转型为设备、药物、软件与工作流的复合收入，Intelerad ROIC、Photonova 装机和 CareIntellect 使用仍待核。 |
| 06 BD | 高频耗材、装机配套、APM 与药物递送形成不同复购机制；Alaris 召回说明装机也是长期责任。 |
| 07 AI | FDA 授权不等于部署，部署不等于结局；按设备、耗材、SaaS 与开发生态分别评价回报。 |
| 08 专利与人才 | 收购固定部分资产，创始人和团队仍可开启下一代竞争；专利数量不能替代 FTO 与团队验证。 |
| 09 下一代平台 | PFA、RLT、IVL、神经调控为 A 档；自主科学与 BCI 仍为长期观察，评分保留反证与降档条件。 |
| 10 中国研发 | 优先 ICU 工作流、传感耗材与装机配套；选择性进入多指标、PFA/IVL、专科机器人，BCI 不做规模商业线。 |

## 验收

- `python3 verifier/v15/verify.py`：**192 项通过、0 项失败、退出码 0**。
- 合计：10 份 PDF、100 页、248 条来源、100 个监测信号。
- 每份 PDF 均执行全页渲染检查并查看 contact sheet；首轮发现的图表裁切、标签重叠与漏图已修复。
- `index/manifest.json` 含全部交付路径和 SHA-256。
- 所有验收命令和结果保存在 `verifier/runs/us-medtech-001-e-v15.log` 与时间戳 JSON 中。

## 研究限制

本轮为自审，不是独立第三方审计。公开资料无法确认的资产级现金流、医院利用率、真实复购、团队留任、许可范围和部分临床结果均保留未知或待核。分析师评分与条件成功区间不是统计预测，公司估计与目标也未当作已实现结果。

## 边界

未修改 main，未写生产数据库，未部署，未触发 research-refresh。`index/MEDRADAR_INGESTION.md` 仅提供候选只读接入方式。
