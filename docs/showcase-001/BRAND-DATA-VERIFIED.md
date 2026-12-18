# SHOWCASE-001 · 品牌宣传数据核实清单

核实时间：服务器 UTC 2026-12-18T18:42:17Z（北京时间 2026-12-19 02:42）。只读查询生产 `/srv/medradar/data/radar/radar.db` 与 `/srv/medradar/reference_slim.db`。

> 原则：下列每个数字都给出**定义、计算方式、时间范围、数据来源**。不得把来源记录数写成独立来源数，不得把抓取/参考库总行数写成有效技术档案数。无法核实的数据不要用于宣传。

| 指标 | 已核实数值 | 定义 / 计算方式 | 时间范围 / 来源 | 可用于宣传的准确说法 |
|---|---:|---|---|---|
| 数据事件数量 | **2,367 条** | `SELECT count(*) FROM intel_event`（事件台账行数，不是独立新闻数/公司数） | 首次发现范围 2026-12-06T04:05:01Z 至 2026-12-18T18:16:19Z；`radar.db` | 「截至 2026-12-19，事件台账累计 2,367 条事件记录，覆盖 9 类事件、22 个事件来源 ID」 |
| 医疗器械数量（UDI 记录） | **5,258,159 条** | `udi_device` 表行数；一行一条 UDI 器械记录，未按型号/企业去重 | `reference_slim.db`，查询时点 2026-12-18T18:42Z | 「参考库收录 5,258,159 条 UDI 器械记录」；**不能写成 525 万台器械或 525 万个有效技术档案** |
| 医疗器械数量（510(k) 产品名） | **17,773 个 K 号** | `SELECT count(DISTINCT k_number) FROM product_name`；仅产品名库中出现的 K 号 | `reference_slim.db` | 「17,773 个 510(k) 产品名记录（按 K 号去重）」；另有 `fda_510k_page` 1,992 条 510(k) 页面记录 |
| 企业覆盖数量（UDI 企业表） | **12,537 条** | `SELECT count(*) FROM udi_company`；企业名称记录行数，未做别名归并 | `reference_slim.db` | 「12,537 条 UDI 企业名称记录」；**不能写成 12,537 家独立企业** |
| 企业覆盖数量（510(k) 申请人） | **1,324 个** | `SELECT count(distinct applicant) FROM fda_510k_page` | `reference_slim.db` | 「1,992 条 510(k) 页面记录涉及 1,324 个申请人名称」；名称未归一 |
| 企业覆盖数量（PMA 申请人） | **813 个** | `SELECT count(distinct applicant) FROM pma_approval` | `reference_slim.db` | 「PMA 记录涉及 813 个申请人名称」；名称未归一 |
| 论文数量 | **7,614 条** | `SELECT count(*) FROM paper_meta`，且 `count(distinct paper_id)=7,614`；论文元数据记录，未逐篇核验全文 | `reference_slim.db` | 「参考库 7,614 条论文元数据记录」；不能写成 7,614 篇已验证全文或全部与器械相关 |
| 专利数量 | **1,047 件** | `SELECT count(DISTINCT patent_id) FROM bulk_patent`；参考库专利记录 | `reference_slim.db` | 「1,047 件专利记录（另有 2,836 条受让人关联行）」；覆盖有限，不能写成全球专利总数 |
| 监管记录数量（PMA） | **57,478 条** | `SELECT count(*) FROM pma_approval`（PMA 及补充记录行数） | `reference_slim.db` | 「57,478 条 PMA 批准/补充记录」；不是独立器械数 |
| 监管记录数量（510(k) 页面） | **1,992 条** | `SELECT count(*) FROM fda_510k_page` | `reference_slim.db` | 「1,992 条 510(k) 页面记录」 |
| 监管证据文档 | **379 份文档 / 888 个段落** | `fda_document` / `fda_document_section` 表行数 | `reference_slim.db` | 「379 份 FDA 文档与 888 个可定位段落」；不等于全部监管记录 |
| 事件台账中的监管审批事件 | **695 条** | `SELECT count(*) FROM intel_event WHERE event_type='regulatory_approval'` | `radar.db`，首次发现 2026-12-06 至 2026-12-18 | 「事件台账中监管审批事件 695 条」；与参考库 PMA/510(k) 记录不是同一口径 |
| 研究报告数量（研究中心已发布） | **36 份** | `medradar/radar/library_data/manifest.json` 中 `reports.length`：A 6、B 10、D 10、E 10 | manifest `generated_at` 标记 2026-12-19T07:35:00+08:00；`docs/showcase-001/content-audit.json` | 「研究中心已发布 36 份深度报告：原 30 份 B/D/E + 6 份 A 方向重建报告」 |
| 自动研究报告数量 | **1,548 份** | `research_report` 按 subject 取最新行后计数：device 542、event 1,006 | `radar.db`，2026-12-18 查询；任务表对应 device_research 542 DONE、event_research 1,006 DONE | 「自动研究档案最新覆盖 1,548 个主题（542 设备 + 1,006 事件）」；与研究中心 36 份深度报告分开 |
| 数据更新时间（最新事件发现） | **2026-12-18T18:16:19Z**（北京时间 2026-12-19 02:16:19） | `SELECT max(first_detected_at) FROM intel_event` | `radar.db` | 「事件台账最新首次发现时间为北京时间 2026-12-19 02:16」；不代表所有来源同时更新 |

## 覆盖范围（同次查询）
- 事件类型（radar.db）：regulatory_approval 695、patent 413、safety_event 390、procurement_award 319、investment 203、corporate_change 179、acquisition 77、product_launch 63、licensing 28。
- 事件来源 ID：22 个；事件数量前列：uspto_patents 413、openfda_510k 375、usaspending_procurement 319、openfda_pma 255、sec_edgar 223、nih_reporter 185、openfda_recall 154、openfda_maude 130、news_prnews_health 81 等。来源 ID 是采集通道标识，不是独立第三方法律主体数。
- 参考库论文关联：`paper_device_link` 105 条人工关联记录（仅品牌/企业级线索，不能写成 105 篇产品特异性临床证据）；`fda_letter_fact` 53 条；`trial` 12,294 条查询记录。
- `events_scan` 等外部文件未在本清单使用；不将未核实的外部文件数字用于宣传。

## 不可使用的宣传口吻（避免超范围）
- 不要写「覆盖 525 万台器械」或「525 万份有效技术档案」；准确说法是 5,258,159 条 UDI 记录。
- 不要写「12,537 家企业」；准确说法是 12,537 条 UDI 企业名称记录。
- 不要写「7,614 篇临床论文验证」；准确说法是 7,614 条论文元数据记录。
- 不要写「全部 36 份报告已独立核验」；当前 `evidence_verified` 全部为 false，只有部分案例做了独立抽样核验，详见 `QUALITY-LABELS.md` 与 `CONTENT-STATUS.md`。

## 可复现查询
```sql
-- radar.db
SELECT count(*) FROM intel_event;
SELECT min(first_detected_at), max(first_detected_at) FROM intel_event;
SELECT event_type, count(*) FROM intel_event GROUP BY event_type ORDER BY count(*) DESC;
SELECT count(*) FROM research_report rr WHERE generated_at=(SELECT max(generated_at) FROM research_report s WHERE s.subject=rr.subject);
-- reference_slim.db
SELECT count(*) FROM udi_device;
SELECT count(DISTINCT k_number) FROM product_name;
SELECT count(*) FROM udi_company;
SELECT count(DISTINCT applicant) FROM fda_510k_page;
SELECT count(DISTINCT applicant) FROM pma_approval;
SELECT count(*), count(DISTINCT paper_id) FROM paper_meta;
SELECT count(DISTINCT patent_id) FROM bulk_patent;
SELECT count(*) FROM pma_approval;
SELECT count(*) FROM fda_510k_page;
SELECT count(*) FROM fda_document; SELECT count(*) FROM fda_document_section;
```