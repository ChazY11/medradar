# SHOWCASE-001 · 研究质量标签（真实可用版）

适用范围：研究中心 `library_data/manifest.json` 的 36 份报告（A01–A06、B01–B10、D01–D10、E01–E10）。生成时间 2026-12-19；机读表见 `quality-labels.json`，结构审计见 `content-audit.json`。

## 标签定义
| 标签 | 含义 | 当前数量 |
|---|---|---:|
| `structural_pass` | HTML/PDF 存在，目录/来源结构存在，无已知结构 warning（A 系列重建报告） | 6 |
| `structural_warn` | HTML/PDF 存在，但 manifest 标有 `structural=warn` 或结构性待核验（B/D/E 旧版 30 份） | 30 |
| `_claim_spotcheck_pending` | A 系列重建后声明抽查尚未完成 | 6 |
| `_source_link_check_pending` | B 系列来源链接检查待完成 | 10 |
| `_missing_method` | B10 缺少方法章节标记 | 1 |
| `partial_independent_verification` | 本轮独立查过的具体编号/论文已核验，其余未全量核验 | 3 份报告（D01、A01、A02）+ 独立 B 简报 |
| `not_independently_verified` | 本轮只做结构审计，未逐条核验论断/来源 | 33 份 |
| `evidence_verified=true`（manifest 现有字段） | 要求：所有来源/数字/引用/图表/结论均逐条核验 | **0 份**；因此 manifest 保持 false |

## 本轮已完成的独立核验（不是全量）
- **D01**：openFDA 510(k) 5/5：K192159、K250543、K252328、K261933、K262393；NCBI PubMed 2/2：PMID 26664006、37202178。结果与报告的代际/产品名/申请人主线一致；未发现编号不匹配。其余 8 个来源与全部技术数字未逐页核验；1 个来源未在 HTML 中直链（Voluson Expert Series 发布稿）。
- **A01**：openFDA 510(k) 8/8：K190008、K191106、K192972、K200494、K213234、K223531、K260343、K260656；返回的申请人/器械名与报告主线一致（GE、Comen、Mindray）。临床/专利/参数论断未全文核验。
- **A02**：openFDA 510(k) 4/4：K080238、K170168、K180046、K191059；均为 Masimo，器械名/决定日期与报告一致。PubMed 与临床试验结论本轮未重查。
- **旗舰 B 监管表**：openFDA 实时查询的 17 条外科能量/吻合器记录（见 `flagship/B-surgical-energy.md`）；其中纠正了「K112584 申请人其实是 Intuitive Surgical，不是 J&J」的归属边界。
- **A04/A05/A06、B01–B10、D02–D10、E01–E10**：本轮未做逐条外部实时核验，保持 `not_independently_verified`。**抽检不是全部核验。**

## 结构审计结论（36 份全量，非内容核验）
- 36 份均有 HTML 与 PDF 文件；A 6 / B 10 / D 10 / E 10；共 920 个 manifest 来源条目、4 图/份为主。
- **810/920** 个来源缺 `source_id`（集中在 B/D/E 30 份：30 份均缺；A 6 份为 0）。
- **174/920** 个来源 URL 未出现在对应 HTML 的 href 中（可能是文内文字引用/附录/URL编码差异；需要逐篇人工确认，不能因此断言来源无效）。
- A 系列 flags：`rebuilt_by_hermes`、`claim_spotcheck_pending` 各 6；B 系列：`source_link_check_pending` 10；B10 另有 `missing_method` 1；D/E 系列当前 flags 为空但 `structural=warn`、`evidence_verified=false`。
- 因此当前可对外说「36 份已发布深度报告，结构审计完成；其中 D01/A01/A02 部分监管引用独立核验；其余证据待逐条核验」。不能写「36 份全部已独立核验」。

## 质量标签使用规则
1. 研究中心 UI 若只支持 `evidence_verified` 布尔值，则当前 36 份全部显示「结构 QA，证据待核验」，这是诚实状态；不可批量改成 true。
2. 对旗舰展示可注明「本页部分监管编号已由 openFDA 实时核验，临床与参数论断仍以原文/待核验标注为准」。
3. 待完成 A 全量 claim spotcheck、B 来源链接回填、D/E 结构修复后，再逐份升级标签；每次升级记录核验日期与范围。