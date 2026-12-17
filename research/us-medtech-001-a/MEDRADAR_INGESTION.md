# MedRadar 深度报道接入说明

## 原则

沿用现有 `research_report` 的 present / absent / unknown 与证据级别，不新建平行事件库。深度报告是综合分析层，不替代单产品九节档案，也不把公司级证据提升为产品级事实。

## 推荐映射

| 本任务字段 | MedRadar 接入对象 | 说明 |
|---|---|---|
| `report_id` | 外部研究 ID，如 `USMED001A-R01` | 保持唯一，不覆盖其他 Agent |
| `title` | `research_report.title` | 中文标题，保留产品英文名 |
| `subjects` | 监管提交号、NCT、专利、召回或 UDI | 每个对象独立，不把品牌当提交号 |
| `medradar_evidence` | 生产页面与原始证据 URL | 页面仅作入口，正文引用原始来源 |
| `claim_states` | 已证实 / 合理推断 / 未知 | 映射 present / derived / unknown，不混写 |
| `sources` | 独立来源 JSON | 机构、标题、日期、URL、用途、许可、访问状态 |
| `limitations` | 研究缺口与待答问题 | 不用通用“数据不足”代替具体未知 |

## 接入顺序

1. 先按 `subjects` 做身份校验，拦截错误 K 号、品牌同名、公司同名和产品码错配。
2. 将每篇核心发现拆成配置级 claim，标注适用传感器、主机、算法和人群。
3. 关联 `fda_document_section`、`spec_counts`、`k510_lineage`、`maude_failure_index`、`paper_device_link`、`bulk_patent_assignee` 和 `intel_event`，保留各自证据级别。
4. 在深度报道层新增 `maturity`：engineering-ready / scenario-limited / evidence-insufficient / procurement-ready。该字段是编辑判断，不能自动从监管状态推导。
5. 保存原始来源与访问时间；链接失效时保留“未核”而不是改写为不存在。

## 禁止继承

- 公司级专利 → 具体产品覆盖。
- 产品码级 MAUDE → 单产品事故率。
- 集团级临床试验 → 产品自有试验。
- 旧探头/旧主机/旧算法性能 → 新平台性能。
- 企业宣传或病例海报 → 对照临床证据。
- 监管获批 → 全场景成熟或结局改善。

## 自动化机会

- 建立 `configuration_id = sensor + host + firmware + algorithm + accessories + population`。
- 对来源做家族与日期去重，保留同一研究不同发表版本和勘误，不重复计数。
- 将失效编码为研发测试用例，关联配置和版本，形成回归任务。
- 将报告的来源清单和验证结果一起接入，允许后续 Agent 按同一标准复验。
