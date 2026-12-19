# FLAGSHIP-001 · 十大旗舰医疗器械纵向深度研究

**状态**: FLAGSHIP-001 迭代 **47/50**（2026-12-19）— 十款旗舰均已锁定监管身份并建立初始/纵向档案；FARAWAVE 进入深度证据层（S007标签、bench/动物、MAUDE/召回、专利全文、竞品），其余九款完成身份/UDI/510(k)与上市后MAUDE/召回通档，部分补临床/竞品。

> 证据等级 A/B/C/D/E 与字段定义见 [SCHEMA.md](SCHEMA.md)；组合索引见 [PORTFOLIO-STATUS.md](PORTFOLIO-STATUS.md) 与 [PORTFOLIO.json](../data/flagship/PORTFOLIO.json)。

## 十款旗舰档案
| # | 产品 | 关键型号/UDI | 监管锚点 | 档案 | 当前重点缺口 |
|---|---|---|---|---|---|
| 01 | FARAWAVE 1.0 31 mm | M004PF41M401；UDI 00191506043148 | PMA P230030（+S007） | [README](FARAWAVE-01/README.md) | 官方专利认证/PCT同族核对；ADVANTAGE AF年龄亚组；完整PRECAUTIONS对比 |
| 02 | Micra AV2 | MC2AVR1；UDI 00763000078645 | PMA P150033（S161 2023-04-20） | [README](02-MICRA-AV2/README.md) | AV2专属临床证据尚未发表；竞品AVEIR监管细节待补 |
| 03 | TriClip G4 | TCDS0301-NT/NTW/XT/XTW；UDI 05415067047700/24/31/55 | PMA P230007（2024-04-01） | [README](03-TRICLIP-G4/README.md) | G4 clip implant REF/UDI仍待锁定；G5与G4区分 |
| 04 | EVOQUE | 9850EV44US/48US/52US/56US；UDI 00690103217445/526/469/19074 | PMA P230013（2024-02-01） | [README](04-EVOQUE/README.md) | 完整IFU/竞品/长期证据 |
| 05 | Voluson Signature 20 | Signature 20 UDI 00195278633804；BT27 UDI 00198953121382 | K233692（2024-03-07）/K262393（2026-11-17） | [README](05-VOLUSON-SIGNATURE-20/README.md) | 完整GE IFU/探头UDI；MRI版本差异已记录 |
| 06 | IntelliVue MX850 | 866470；UDI 00884838070790 | K210906/K231671/K221348/K251702 | [README](06-INTELLIVUE-MX850/README.md) | 完整Philips IFU/模块配置；召回未报警根因Use error |
| 07 | Evita V800 | 8422500；UDI 04048675542148 | K222024（2023-05-16） | [README](07-EVITA-V800/README.md) | IFU 3.1n技术数据已提取；完整适应证/工程验证 |
| 08 | Hugo RAS | Console MRASC0001 等30条UDI | K250725（2025-12-03）/K261444（2026-11-13） | [README](08-HUGO-RAS/README.md) | 单一配置BOM；官方IFU/bench；Expand URO摘要待原文 |
| 09 | HARMONIC 1100 | HAR1120/HAR1136；UDI 20705036026171/64 | K254196（2026-09-17） | [README](09-HARMONIC-1100/README.md) | Ethicon原厂与Stryker再处理区分；完整IFU/临床/竞品 |
| 10 | Masimo Root | 9515/9695/9904/9905等；UDI 00843997008280等 | K151644（2016-02-12）/K142394（2014-11-25） | [README](10-MASIMO-ROOT/README.md) | 选定单一配置；完整IFU/临床/竞品 |

## 重点新增产物（近期）
- [十款组合证据索引](PORTFOLIO-STATUS.md)
- [三尖瓣介入对比 EVOQUE vs TriClip G4](TRICUSPID-COMPARISON.md)
- [Schema 与证据等级审计](SCHEMA-AUDIT.md) / [Schema 归一化](SCHEMA-NORMALIZATION.md) / [设备Schema补全](SCHEMA-COMPLETION-DEVICES.md)
- FARAWAVE: [bench/动物验证](FARAWAVE-01/bench-engineering.md)、[PMA/鞘口径核实](FARAWAVE-01/pma-sheath-reconciliation.md)、[原版IFU标签](FARAWAVE-01/ifu-label-extract.md)、[S007标签对比](FARAWAVE-01/s007-label-comparison.md)、[S007警告差异](FARAWAVE-01/s007-warnings-diff.md)、[S007注意事项差异](FARAWAVE-01/s007-precautions-diff.md)、[ADVANTAGE AF年龄边界](FARAWAVE-01/advantage-af-age-boundary.md)、[WO2018201037A1](FARAWAVE-01/patent-wo2018201037a1.md)、[US10172673B2](FARAWAVE-01/patent-us10172673b2.md)
- 竞品：[Micra vs AVEIR](02-MICRA-AV2/competitor-aveir.md)、[Hugo vs da Vinci 5](08-HUGO-RAS/competitor-davinci.md)

## 当前边界与纪律
- **未全部完成 Schema 20+ 维度**：十款均有 identity/sources；FARAWAVE 结构最完整；其余多数已补 postmarket/regulatory/unknowns/conflicts，仍缺 indications/system_components/components_materials/technology_principle/workflow/generation_evolution/patent_candidates/literature/clinical_trials/premarket_verification/commercial/china_implications/source_origin 等。
- MAUDE 为品牌/制造者层级检索报告，不是发生率/故障率；Death为报告类型不等于裁定因果。
- 召回可能为软件/标签/标签更正或组件范围；不能把 CE/ROW/CLIN 型号召回外推为美国上市型号召回；阴性查询不等于不存在。
- 临床数据不得跨试验/跨设计直接比较；FARAWAVE ADVENT为系统级研究，非31 mm独立临床。
- 专利为公开页面文本（B级，Google Patents），法律状态/权利要求解释需官方认证与法律分析；不是 FTO/侵权结论。
- IFU/技术数据若为搜索片段标C级；完整FDA/厂商原文才升A级。
- 未修改生产数据库、未部署公共前端；生产发布冻结，ROLE 02 唯一负责。

## 50轮总结
- [50 轮迭代综合总结](50-ROUND-SUMMARY.md)

## FLAGSHIP-002 产业深度与前端研究交付
- 说明见 [FLAGSHIP-002 索引](../flagship-002/README.md)；FARAWAVE 前端包见 `docs/data/flagship/FARAWAVE-01.research-package-v1.json` 与 [出版稿](FARAWAVE-01/publication-v1-zh.md)。

## 目录
- [CANDIDATES-02-10.md](CANDIDATES-02-10.md)：其余九款候选初筛
- [机器可读数据目录](../data/flagship/)
- [统一 Schema](SCHEMA.md)
- 研究轮次记忆位于本地工作区的 prometheus/ROUNDS.md（不在本仓库，因此不设链接）

## 交付验收
- [DELIVERY-AUDIT-2026-12-20.md](DELIVERY-AUDIT-2026-12-20.md)：十款结构交付矩阵、证据门 0 fail/24 warn、近期补证摘要与展示层边界。


## 深读稿覆盖（2026-12-20）
- 9 款非 FARAWAVE 产品均已提供 `deep-read-20min.md` 真实深读稿（详见 DELIVERY-AUDIT-2026-12-20.md 第 6 节）；证据门重跑 35 文件 / 0 fail / 24 warn。


## 验证边界
- [VALIDATION-BOUNDARIES-2026-12-20.md](VALIDATION-BOUNDARIES-2026-12-20.md)：十款产品的独立临床/算法验证现状与不可当作验证的内容。


## 媒体索引审计
- [MEDIA-INDEX-AUDIT-2026-12-20.md](MEDIA-INDEX-AUDIT-2026-12-20.md)：十款媒体索引资产/usage_status 与真实产品图策略一致性审计。


## SCHEMA 迁移
- [SCHEMA-MIGRATION-MAP-2026-12-20.md](SCHEMA-MIGRATION-MAP-2026-12-20.md)：9 款缺失区块/扩展键/同名 rp 候选映射，供 ROLE02 评估迁移。


## 交接索引
- [HANDOFF-INDEX-2026-12-20.md](HANDOFF-INDEX-2026-12-20.md)：十款产品交付文件、公开状态、审计/迁移文档与责任分工。


## 文档完整性审计
- [DOC-INTEGRITY-AUDIT-2026-12-20.md](DOC-INTEGRITY-AUDIT-2026-12-20.md)：89 个 Markdown/130 个相对链接 0 断链；两处 404 替代探测记录。
