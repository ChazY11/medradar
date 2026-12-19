# MY-RADAR-001A · 100 条真实事件人工审计 v2（第 35 轮）

> 样本：生产 2026-12-05 至 12-19 的 15 个 daily JSON，去重得到 256 个唯一事件；使用固定随机种子 20261220 抽取 100 个唯一事件。对每条查看标题、摘要、现有 kind、001A 事件类型/企业/领域/技术输出，标记明显误匹配。单审（AI），不是双人独立标注，不计算精确率。

## 1. 审计发现的 8 类错误与修复

| # | 错误样例 | 误判 | 根因 | 修复 |
|---|---|---|---|---|
| 1 | B.Braun `Infusomat Volumetric Infusion Pump` | 归入 `ultrasound_imaging` | 超声域泛词 `volumetric` | 移除裸 volumetric，改为 `volumetric ultrasound` / 容积超声等短语 |
| 2 | `ORBIT 3D Body Scanner`、`Three-Dimensional VR...` | 归入 `ultrasound_imaging` | 超声域泛词 `三维` | 移除裸“三维/4D”，只保留“三维超声/4D超声/容积超声” |
| 3 | `Tablo Hemodialysis System Console`、`Bolt CONSOLE SEISMIQ IVL` | 归入 `surgical_robotics` | 机器人域泛词“控制台/open console” | 001A 与 001B 都收紧为“手术机器人控制台/surgeon console/robot console”等短语 |
| 4 | `PrisMax V2-US Hemodialysis Delivery System` | 归入 `cardiovascular_intervention` | 心血管域泛词 `delivery system` | 改为“导管输送系统/catheter delivery system/stent delivery system”等 |
| 5 | `Target Global Acquisition I Corp. 提交 8-K` | 误判 `acquisition` | 并购正则匹配公司名中的 `Acquisition` | 去掉裸 acquisition，改为 `acquir(e/ed/ing)`、`acquisition of`、merger/takeover/buyout/buy 等动作词 |
| 6 | `Clinical Outcomes and Parental Satisfaction of Zirconia Crowns` | 误判 `clinical_trial_results` | 001A 结果正则包含裸 `outcome` | 收紧为 results/结果/达到主要终点/primary endpoint met/readout/topline；观察性研究 Outcomes 标题不再算结果 |
| 7 | `MHRA: Do not use heated or frozen tummy belts...risk of serious burns` | 误判 `regulatory_change_other` | 安全警告正则未覆盖该措辞 | 增加 `do not use ... risk`、`stop using affected`、`警告勿用` 等安全警示模式，归 `safety_alert` |
| 8 | `Edwards recalls Ecliptis...`、`鱼跃医疗...取得医疗器械注册证` | 企业未识别 | 缺 Edwards 简称 / 缺鱼跃 canonical 实体 | 001A 增加 Edwards alias，新增 `yuwell`（鱼跃医疗）canonical 实体；企业主表 110 家（curated 77 + 合并上游去重） |

## 2. 修复后真实样本指标（生产 daily JSON，15 天/622 行/256 唯一事件）

| 指标 | 修复后 |
|---|---:|
| 企业直接命中（唯一事件） | 29.30% |
| 企业任意匹配（唯一事件） | 33.20% |
| 领域原文明确（唯一事件） | 22.27% |
| 技术原文明确（唯一事件） | 7.03% |
| 产品家族解析（唯一事件） | 12.89% |
| 标准事件类型非 other | 93.75% |
| 未分类 other | 6.25% |

行级（622 行）影子对比口径：001A 企业直接 45.82%、领域 explicit 21.54%、技术 6.43%；001B 经收紧后 domain_any 45.82%、tech_any 17.52%、company_curated 47.43%。

001A 唯一事件类型分布（修复后）：`regulatory_clearance_other` 11、`regulatory_change_other` 14、`fda_510k_clearance` 31、`clinical_trial_status_change` 100、`product_recall` 34、`other` 16、`financial_report` 24、`financing` 7、`acquisition` 6、`safety_alert` 2、`organization_people_change` 5、`partnership` 2、`paper_publication` 1、`guideline_update` 1、`new_product_launch` 1、`manufacturing_change` 1。

## 3. 残留与限制

- 本次为单人逐条审计（100 条），不是双盲/双人独立标注；不对外宣称准确率。
- 真实样本中大学、医院、研究机构不作为公司（只进入当日动态实体）；这会降低“企业”口径但不污染 canonical 公司主表。
- ClinicalTrials.gov 记录大多归 `clinical_trial_status_change`（100 条）；只有显式结果词才归结果，仍可能漏掉未使用标准措辞的真实结果新闻。
- 领域标签仍是粗粒度主题标签；新域词表在 001B 仍为简单子串匹配，覆盖提升不等于精度。
- 产品家族依赖结构化 `product_code`（164/622 行），无码事件仍无法解析。
- 001B 页面最新代码尚未包含本轮 001A 修复（仅同类“控制台”词已同步到 001B 域模块）；生产部署由 ROLE03 执行。


## 第 39 轮补丁：企业别名最高置信度选择

- 真实样本审计发现：同一企业存在简/繁体、多个别名时，`_company_matches` 遇到第一个别名命中就锁定（`if cid in found: continue`）；如果先命中的是摘要正文里的简体别名，会锁成 `mentioned_only`，跳过后续标题/结构化字段中的繁体别名，导致 `company_ids` 为空（如微創醫療/心通醫療/春立醫療）。
- 修复：对同一 canonical 企业比较候选匹配置信度，保留最高置信度匹配（结构化字段/title 主体优先于正文提及）。
- 回归测试：繁简混合事件（title/company_names=微創醫療、summary=微创医疗）现在 company_ids 包含 `microport` 且 match_type=direct、confidence≥0.78。
- 生产真实样本（256 唯一事件 / 622 行）：企业直接命中 **29.30% → 31.64%**（唯一事件）；行级 **45.82% → 51.45%**；企业任意匹配仍为 33.20%。001A 测试 32 项通过。
- 剩余未命中以大学/医院/个人/一次性企业为主；仍需持续扩充高质量商业企业主表。

## 第 40 轮补丁：结构化 company_names 参与别名匹配

- 根因：`_company_matches` 只在摘要正文/标题中检测别名，未把结构化 `company_names` 当命中来源；Essilor、Shanghai TENDFO 等只出现在公司字段的企业虽在主表却无法命中。
- 修复：结构化字段也参与别名命中（`in_struct`），直接命中（structured field）优先于正文提及；同一 canonical 企业仍保留最高置信度候选。同步 B.Braun 点号/空格变体别名（B.Braun/B.Braun Medical/B.Braun Medical, Inc.）。
- 生产样本（256 唯一事件 / 622 行）：企业直接命中 **31.64% → 33.98%**（唯一）/ **51.45% → 53.22%**（行级）；企业任意匹配 34.38%（唯一）；001B curated（行级）48.07%。
- 测试：001A **33 项通过**；001B **22 项通过**（新增 B.Braun 变体别名映射回归）。

## 第 41 轮补丁：补齐 44 家生产高频商业企业

- 从生产 15 天 daily JSON 的 company 字段重新盘点未命中商业主体（排除大学/医院/个人/纯金融机构），新增 44 家 canonical 企业：Senseonics、Tissium、The Binding Site、AllTest、X-Bolt、DGNCT、Apyx Medical、Moleculin、BIO-RAD、凯普生物、透景生命、Emboline、Nephros、Bolton Medical、Beckman Coulter、SeaSpine、Vascutek、Electromed、EBR Systems、Coloplast、Varex Imaging、Modular Medical、Brainlab、Endospan、Outset Medical、NxStage Medical、PTW Freiburg、ALM Ortho、CoreRhythm、NeuroOne、Biomerica、九州通、宜安科技等（别名来自生产 company 字段）。
- 001A curated 企业 77→**121**；合并上游后 canonical **154** 家。001B 企业目录同步重生成：21 个原 ID + **133** 条扩展 = **154** 家 curated（原 ID 保持）。
- 生产 15 天 sample（256 唯一 / 622 行）：企业直接命中 **33.98% → 51.17%**（唯一事件）；企业任意匹配 **34.38% → 51.56%**；行级 001A 直接 **53.22% → 62.22%**；001B curated **48.07% → 57.07%**（company-any 78.78% 不变）。
- 测试：001A **34 项通过**；001B **23 项通过**。
- 剩余未命中以大学、医院、个人研究者与一次性小企业为主，不把它们当 canonical 公司。
