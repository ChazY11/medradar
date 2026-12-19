# FARAWAVE-01 · 来源与证据覆盖矩阵

生成日期：2026-12-19（UTC）。详细字段见 `docs/data/flagship/FARAWAVE-01.json`。

## 1. 来源清单

| ID | 来源 | 类型 | 结果 | 证据等级 | 来源属性 |
|---|---|---|---|---|---|
| S01 | Boston Scientific FARAWAVE 产品页 | 官网 | HTTP 200；产品描述 + 技术参数表 | C（厂商自述） | Founder 链接+自动抓取 |
| S02 | AccessGUDID 00191506043148 | 官方 UDI 页面 | 本地 HTTP 202 空响应，需人工浏览器复核 | pending | Founder 链接 |
| S03 | openFDA UDI API | 监管数据库 | 1 条：FARAWAVE / M004PF41M401 / 00191506043148 / QZI | A | 新增自动 |
| S04 | FDA SSED P230030B.pdf | 监管技术文件 | 服务器下载 200；SSED 40 页文本提取 | A | Founder 链接+服务器抓取 |
| S05 | FDA IFU P230030C.pdf | 说明书 | 服务器下载 200；文本提取（M004PF41M401/M402 等） | A | Founder 链接+服务器抓取 |
| S06 | openFDA PMA P230030 | 监管数据库 | 27 条记录（原始 2024-01-30 + 补充） | A | 新增自动 |
| S07 | openFDA Recall Z-2278-2025 / FDA recall id=214843 | 监管数据库 | 1 条召回，cfres 214843，res event 97207 | A | Founder 链接+自动 |
| S08 | ClinicalTrials.gov NCT04612244 | 临床试验注册库 | COMPLETED；706；结果表 | A | Founder 链接+自动 |
| S09 | PubMed 40412875 | 学术文献 | 记录存在；综述性文章 | B | Founder 链接+自动 |
| S10 | Google Patents WO2018201037A1 | 专利候选 | Google 503；仅有检索片段 | E（候选） | Founder 链接+部分 |
| S11 | openFDA MAUDE brand_name:FARAWAVE | 不良事件 | total 5,665（口径见报告；不等于故障率） | B/C | 新增自动 |
| S12 | MedRadar radar.db | 内部数据库 | FARAWAVE 2 / FARAPULSE 3 / P230030 4 events；研究队列报告多行 | B | 现有 MedRadar |
| S13 | 公开媒体（Pharmacy Times 等） | 行业媒体 | 持续性 AF 标签扩展报道线索 | D | 人工/搜索 |
| S14 | openFDA classification QZI | 分类 | QZI 通用名称含 Irreversible Electroporation | A | 新增自动 |
| S15 | FDA P230030/S007 批准信（P230030S007A.pdf） | PMA 补充批准信 | 2025-07-03；Filed 2024-11-25 / Amended 2025-04-04；确认 S007 与有效期 12 个月 | A | 新增自动 |
| S16 | FDA P230030/S007 SSED（P230030S007B.pdf） | PMA 补充 SSED | 32 页；ADVANTAGE AF Phase 1 NCT05443594；有效性 63.5% / 安全 2.3% | A | 新增自动 |
| S17 | FDA P230030/S007 IFU（P230030S007D.pdf） | 更新说明书 | S007 版本 FARAWAVE IFU | A | 新增自动 |
| S18 | openFDA MAUDE 精确 31MM 品牌分析 | 不良事件分析 | 862 条：Malfunction 602 / Injury 248 / Death 12；21 条精确目标 UDI | B | 新增自动 |
| S19 | FDA P230017 PulseSelect SSED/批准 | PMA 技术文件 | PULSED AF 150+150；有效性 66.7%/55.3%；安全 0.7% each | A | 新增自动 |
| S20 | openFDA PulseSelect PMA/UDI | 监管数据库 | P230017（13 条）；PSCC100 UDI 00763000617554 | A | 新增自动 |
| S21 | ClinicalTrials.gov NCT04198701 | 临床注册库 | PULSED AF，COMPLETED，421 入组 | A | 新增自动 |
| S22 | Medtronic 官方规格搜索片段 | 厂商资料 | 9 电极、25mm loop、9F 轴、145cm、9.8F bond；完整PDF被拒 | C | 人工/部分 |
| S23 | PMID 41649432 VOLT-AF 1年论文 | 同行评议 | 392 入组/320 treated；PAF 81.1%、PeAF 63.3%；安全总1.9% | B | 新增自动 |
| S24 | Abbott Volt 官方临床证据页搜索片段 | 厂商资料 | balloon-filled basket，8 active splines；VOLT-AF 结果 | C | 人工/部分 |
| S25 | Europace 12.5F balloon-in-basket 文献片段 | 同行评议片段 | 12.5F OTW；8 nitinol splines 17.7mm；3 磁传感器 | B/C | 人工/部分 |

## 2. 来源覆盖矩阵（强制状态）

| 来源 | 状态 | 本轮结果 | 备注 |
|---|---|---|---|
| MedRadar radar.db | 已接入且有结果 | 命中 4 条 P230030/FARAPULSE 事件与报告 | existing |
| MedRadar reference_slim.db | 未获得直接命中证据 | 快速 LIKE 查询无打印结果（不宣称全库无） | 待补查询脚本/人工 |
| openFDA PMA | 已接入且有结果 | 27 条 P230030 | |
| openFDA UDI | 已接入且有结果 | 1 条目标 UDI | |
| openFDA Recall | 已接入且有结果 | Z-2278-2025 1 条 | |
| openFDA MAUDE | 已接入且有结果 | 5,665 条 brand 搜索（口径宽） | 不可当故障率 |
| FDA Product Classification | 已接入且有结果 | QZI 分类 | |
| FDA SSED/IFU PDF | 已接入且有结果 | P230030B/C | |
| ClinicalTrials.gov | 已接入且有结果 | NCT04612244 | |
| PubMed | 已接入且有结果 | 40412875 | |
| AccessGUDID 直接页面 | 需人工核实 | 202 空响应 | openFDA UDI 替代确认 |
| Google Patents WIPO | 采集失败/部分 | 503；仅有搜索片段 | 候选，不可确认采用 |
| BfArM/MHRA/Health Canada | 尚未针对性接入 | 仅 radar.db 有 1 条 BfArM FARAWAVE 线索 | 下一轮 |
| Europe PMC/Crossref/OpenAlex | 尚未针对性接入 | 未检索 | 下一轮 |
| SEC EDGAR/投资者材料 | 尚未接入 | 商业历史待核实 | 下一轮 |
| 竞争产品官方资料 | 尚未接入 | 比较框架仅占位 | 下一轮 |

## 3. 来源来源占比（产品档案指标）

- 来源行总数：25（互斥分类）
- 来自现有 MedRadar DB 的来源行：1（S12；实际命中 intel_event 4 条 P230030/FARAPULSE、报告多行）
- 新增自动采集来源行：12（S03/S06/S11/S14/S15/S16/S17/S18/S19/S20/S21/S23）
- Founder 种子经自动/服务器核实：6（S01/S04/S05/S07/S08/S09）
- 人工/部分：6（S02、S10、S13、S22、S24、S25）
- 说明：这是来源行数口径，不是“信息条数”；人工研究判断贯穿证据分级、冲突处理、报告撰写。

## 4. 证据等级规则

A=具体型号原始文件直接确认；B=准确型号或明确适用产品的可靠直接证据；C=同系列/同平台/明确关联的系统级证据；D=企业/技术领域背景；E=尚未证实的研究候选。
状态字段：fact / conflict / hypothesis / unknown / candidate。
