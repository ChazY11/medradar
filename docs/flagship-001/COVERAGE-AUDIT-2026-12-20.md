# 设备研究证据覆盖率审计（2026-12-20）

范围：生产 `/srv/medradar/data/radar/radar.db` 与 `/srv/medradar/reference_slim.db` 只读查询；对应 Founder 看到的 556 份设备研究覆盖率指标。

## 1. 指标生成逻辑

- 数据表：`radar.db.research_report`；按 `subject` 取最新 `generated_at` 一条，`kind='device'` 计为设备研究。当前最新设备记录 **722** 条（此前 Founder 看到的 556 为较早快照）。
- 每份报告 `sections` JSON 的 7 个证据节各带三态：`present`（有证据）、`absent`（查过没有）、`unknown`（查不了，附原因）。
- 覆盖率 = 该节 `status=present` 的记录数 / 最新设备记录总数；这是“结构化研究报告中该节有证据的记录比例”，不是医学验证率或参数完整率。
- 页面展示函数：`medradar/radar/research_pages.py::quality_summary()`；七节由 `medradar/radar/research.py` 生成。

## 2. 生产实测（2026-12-20）

| 节 | present | absent | unknown | 覆盖率 | Founder 快照 |
|---|---:|---:|---:|---:|---:|
| 身份 identity | 722 | 0 | 0 | 100.0% | 100% |
| 监管依据 regulatory_basis | 573 | 24 | 125 | 79.4% | 81% |
| 技术参数 specs | 271 | 326 | 125 | 37.5% | 39% |
| 前代与后来者 lineage | 207 | 515 | 0 | 28.7% | 26% |
| 失效与召回 failures | 393 | 326 | 3 | 54.4% | 52% |
| 专利 patents | 61 | 661 | 0 | 8.4% | 7% |
| 论文 papers | 73 | 649 | 0 | 10.1% | 10% |

结论：Founder 快照与当前生产同一逻辑；数值差异来自最新设备记录数 556→722 与期间更新。

## 3. 数据来源与真实缺口

- `radar.db.research_report` 总行 60,218；按 subject 最新记录 2,315（device 722 / event 1,593）；历史版本仍在库中但覆盖率只取最新一条。
- 论文：`reference_slim.db.paper_device_link` 仅 **105 行**、**9 个品牌 / 4 家公司**，匹配级别 `title`（标题级人工关联）；因此 649 条设备记录为 absent 属于“人工关联表不覆盖”，不是“该设备无论文”。
- 专利：`reference_slim.db.bulk_patent_assignee` **2,912 行**；匹配是**公司级受让人**（`organization` / `organization_norm`），不代表具体器械；头部为脊柱/骨科公司（Medtronic Sofamor Danek、Biomet Orthopedics、DePuy Spine 等），大量设备所在公司不在语料。
- 技术参数：`radar.db.spec_counts` 51,759 行，但 326 条设备记录为 absent；125 条为 unknown（缺品牌/公司或无法定位）。
- 监管依据：`reference_slim.db.fda_document` 379 份、`fda_document_section` 888 节；125 条 unknown 对应无法检索/解析的提交号。
- 前代/后来者：`reference_slim.db.k510_lineage` 54,518 行；515 条设备 absent（没有匹配到的 lineage 记录或没有可定位的 predicate）。
- 关联标识问题：研究记录以提交号（K/PMA）为 `subject`；企业别名未统一（代码仅去法律后缀和前缀匹配）；论文/专利仍品牌或公司级，未建立型号/UDI 级关联；同一产品多提交号可能重复记录。

## 4. 不能通过放宽定义“美化”

- 不能把 absent 改为 present（查过没有不是有证据）；不能把 company-level 专利/论文说成产品级；不能把同领域候选当型号验证；不能把未解析的 unknown 填成 absent/present。

## 5. 下一步改进（按证据质量优先）

1. 扩充 `paper_device_link` 人工关联表：先接入本轮已核实的 FARAWAVE 4 篇、MX850 3 篇同领域候选（分级标注，不混用）；后续按产品逐批补充真实品牌/型号研究。
2. 统一企业别名与产品标识：`companies_device`/组织名规范化，提交号→产品系列/型号/UDI 映射，降低 company-level 匹配失败。
3. 对已存在监管 PDF/文献/专利但未匹配的记录，先做可验证的规则改进（如精确品牌/型号词、已知别名），再重新生成研究报告；不批量改状态。
4. 研究结果刷新与页面联动：当新论文/专利/监管文件入库时，对相关 subject 重跑研究报告；页面显示最新覆盖率与关键来源。
5. 对 unknown 与 absent 分开展示原因（缺品牌、缺表、语料不覆盖），让用户理解“查不了”与“查过没有”。
