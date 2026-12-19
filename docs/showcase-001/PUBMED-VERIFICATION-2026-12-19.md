# SHOWCASE-001 · PubMed 引用核验（2026-12-19）

## 范围与方法
- 从 36 份 library 报告的 `manifest.json` 源列表中提取全部 `pubmed.ncbi.nlm.nih.gov/<PMID>` 链接：**102 个唯一 PMID**，覆盖 25 份报告。
- 通过 NCBI E-utilities `esummary.fcgi?db=pubmed&id=...&retmode=json` 批量查询（每批 50，间隔 0.5s），检查返回是否存在 `uid` 记录与标题/年份。

## 结果
- 首轮：**101/102 存在**；1 个 PMID `25005194`（B07-S44，标题 “PREVAIL randomized trial”）返回 `error: cannot get document summary`，即 PubMed 无该记录。
- 核实真实 PREVAIL 试验：PMID **24998121**，JACC 2014-07-08，标题 *Prospective randomized evaluation of the Watchman Left Atrial Appendage Closure device in patients with atrial fibrillation versus long-term warfarin therapy: the PREVAIL trial.*
- 已将 B07-S44 URL 从 `https://pubmed.ncbi.nlm.nih.gov/25005194/` 修正为 `https://pubmed.ncbi.nlm.nih.gov/24998121/`，并补充 published_at=2014-07-08 与 supports。
- 修复后 102/102 PMID 均能在 NCBI 查到；没有把未查到归为“可接受”。

## 后续更正（2026-12-19 13:55）
- 标题一致性审计发现：102 个 PMID 虽然都存在，但 B06–B10 中有 19 个指向完全无关的论文；已修复 5 个，剩余 14 个待修复。详见 `PUBMED-TITLE-MISMATCH-2026-12-19.md`。存在性核验不等于引用正确性。

## 边界
- 这是 PubMed 记录存在性/标题级核验；不等于报告正文对每篇论文结论、数字和适用人群的逐句核验，也不等于所有 DOI/网页来源有效。
- 其他报告 PMID 存在，但本研究只核对存在性，未自动比对 manifest 中每个来源标题与 NCBI 标题的逐字一致性。

## 复现
- 提取脚本：manifest sources URL 正则 `pubmed\.ncbi\.nlm\.nih\.gov/(\d+)`。
- 查询示例：`https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?db=pubmed&id=24998121&retmode=json`。