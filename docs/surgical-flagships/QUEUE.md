# 外科旗舰候选队列与研究状态

更新时间：2026-12-23。

## 已完成

| 产品 | 状态 | 核心证据 | 主要未决项 |
|---|---|---|---|
| GEN11 | 首批研究完成 | 10 条参数、10 个来源、K101990/K141122/K200841、UDI、双能量耗材关系 | 完整 Biomed/IFU、全兼容矩阵、专利、采购价 |
| Sonicision 7 | 首批研究完成 | 12 条参数、10 个来源、K212301、8 条 UDI、组件/模式/召回边界 | 完整用户手册、独立人体临床、SCG7AA/AB 差异、采购价 |
| ECHELON 3000 | 首批研究完成 | 14 条参数、10 个来源、K213633/K241629、6 条 UDI、NCT05519215 | 244 例结果、最新 IFU、MAUDE 分类、采购价 |
| Valleylab LS10 | 第二批研究完成 | 10 条参数、8 个来源、K143654、2 个 DI、直接 RCT 与成本线索 | 全兼容矩阵、算法、采购价、MAUDE 分类 |
| Erbe VIO 3 | 第二批研究完成 | 10 条参数、10 个来源、K190823/K251108、双 GTIN、APC 3 | 模式—功率映射、附件清单、采购价、MAUDE 分类 |
| Applied Voyant | 第二批研究完成 | 11 条参数、13 个来源、EA030、Maryland/Open/Fine、6 个 DI | 算法、独立人体证据、采购价、MAUDE 分类 |

## 待研究

按研发价值与公开资料可得性排序，先查重再启动：

1. Medtronic Signia + Tri-Staple：已有监管证据地图和站内资料，需先继承后做产品级档案。
2. ETHICON 4000 + 3D Reloads：已有 K252739/K250835 原始监管线索，作为 ECHELON 3000 后续代际独立研究，不共用参数。
3. Valleylab FT10：已有其他研究卡，先读取并补足主机—耗材—算法证据，不重复新建身份。

已有其他研究卡、不得重复新建的候选：ENSEAL X1、LigaSure Maryland、LigaSure Exact、Valleylab FT10、ForceTriad、ESG-400、THUNDERBEAT、Sonopet iQ、HARMONIC ACE+7、da Vinci Xi/5、Versius。

## 资料缺口

| 缺口 | 影响产品 | 下一步 |
|---|---|---|
| 完整最新 IFU/Biomed 原文 | 六款 | 从厂商资源页、公开监管镜像取得原件并记录页码；访问失败保持 limited |
| 专利—具体型号关系 | 六款 | 先查受让人和核心结构，再读权利要求；不将同族背景专利直接写成产品专利 |
| 采购价与每例成本 | 六款 | 主机、转接件、手柄、刀头/钉仓分别询价；每例成本按实际耗材用量计算 |
| 产品级独立人体证据 | Sonicision 7、ECHELON 3000、Voyant | Sonicision 检索独立论文；ECHELON 等 NCT05519215 结果或正式论文；Voyant 不把混合器械研究当 EA030 专属证据 |
| MAUDE 全量故障模式分层 | 六款 | 限速拉取，按型号、问题码、日期、叙述去重，不将报告数当故障率 |
| 图片使用授权 | 六款 | 默认仅保留官方链接；公共展示优先监管文件图或确认许可的论文图 |

## 下一批

第三批建议为 Medtronic Signia + Tri-Staple、ETHICON 4000 + 3D Reloads、Valleylab FT10。启动前重新检索 `main` 和开放 PR；若出现新研究卡，则改为补证而非新建。

## 有效来源

- FDA 510(k) 原文：K101990、K141122、K200841、K212301、K180149、K213633、K241629、K252739、K143654、K190823、K251108、K252412、K222284、K201212、K202818、K252740。
- openFDA UDI / MAUDE / Recall：所有查询 URL、执行日期与 `last_updated` 已写入 JSON；Erbe 精确 UDI 未检出单独标注。
- 厂商一手页面：J&J GEN11、J&J ECHELON 比较页、Medtronic Sonicision 7、Medtronic LS10、Erbe VIO 3、Applied Voyant EA030 与订购页。
- 论文/注册：PMID 29796089、PMID 36082377、PMID 36843794、PMID 35715564、NCT05519215、FDA MAUDE MDR 22169547。

## 提交状态

- 独立分支：`kimi/surgical-flagships`。
- Draft PR：#2237（https://github.com/ChazY11/medradar/pull/2237），未合并。
- 远端回读：11 个文件 blob SHA 一致，3 份 JSON 语义一致；无内容截断。
- `main`：未修改。
- 生产数据库：未写入。
- 公共页面/部署：未修改、未部署。
- 公共 PDF 产品清单：未修改；GEN11 4 页、Sonicision 7 4 页、ECHELON 3000 5 页、LS10 4 页、VIO 3 4 页、Voyant 4 页本地评审 PDF 已完成全页视觉检查，不等于生产 PDF 已接入。
- CI：15/15 全部通过。licence 与 rule-audit 初次失败后已补研究证据豁免和 RC-0010/GOV-0010 记录并复检通过。product workbench 的 `main` 基线路由清单问题已由后续 main 提交修正；`ROUTE-TEST-FIX.patch` 仅保留为历史记录，不再需要手动应用。

## 质量指标

- 完成产品：6。
- 核心参数：67 条，均含型号、单位、条件、原文、来源链接、页码/表号与核验状态。
- 独立来源记录：61 条。
- 监管/UDI：GEN11 3 个 K 号 + 1 个 DI；Sonicision 7 主 K 号 + 8 条 UDI；ECHELON 3000 2 个主 K 号 + 6 个 DI；LS10 1 个 K 号 + 2 个 DI；Voyant 5 个主 K 号 + 6 个 DI；VIO 3 另有双 GTIN，openFDA 精确 UDI 未检出。
- 研究边界：六款均记录上市后口径、未知项和代际限制；ECHELON 4000 特征未回写，VIO 3n 与 EB040 历史召回归属未混用。
- 验收：`verifier/v18`、`verifier/v19`，所有运行追加记录；本轮为自审，不声称独立审计。
