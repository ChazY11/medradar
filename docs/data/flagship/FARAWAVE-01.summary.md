# Boston Scientific FARAWAVE 1.0 脉冲电场消融导管（31 mm） · 契约摘要

- product_id: FLAGSHIP-001-01 · slug: farawave-01 · contract: flagship-001.contract.v1
- 目标变体: variant:farawave-01 · REF: M004PF41M401 · UDI-DI: 00191506043148 · PMA: P230030 · product_code: QZI
- 生成时间: 2026-12-19T07:10:59Z

## 数据覆盖与质量（机器摘要）

- 实体 131 · claims 105 · relationships 52 · sources 29 · coverage 24
- coverage 状态: {'found': 13, 'inaccessible': 1, 'no_data': 6, 'not_connected': 4}
- claim 验证状态: {'candidate': 61, 'confirmed': 21, 'supported': 18, 'unknown': 5}；证据等级: {'A': 25, 'B': 13, 'C': 63, 'E': 4}
- 自动化来源: {'AGENT_RESEARCH': 10, 'AUTO_EXISTING': 5, 'AUTO_NEW': 90}；auto_sourced_ratio=0.905
- 页码/章节覆盖: 64/105；有来源: 101/105
- 缺口: {'claims_without_page_or_section': 41, 'claims_without_source': 4, 'inaccessible_count': 1, 'no_data_count': 6, 'not_connected_count': 4, 'section_quarantined_count': 4}

## 实体计数
- claims: 105
- coverage: 24
- entities: 131
- relationships: 52
- research_questions: 10
- sources: 29

## 关键注册与身份
- nct: NCT04612244 (target=True)
- pma: P230030 (target=True)
- product_code: QZI (target=True)
- recall_number: Z-2278-2025 (target=True)
- ref: M004PF41M401 (target=True)
- ref: M004PF41M402 (target=False)
- ref: M004PF41M411 (target=False)
- ref: M004PF41M412 (target=False)
- ref: M004PF41M431 (target=False)
- ref: M004PF41M432 (target=False)
- udi_di: 00191506043148 (target=True)
- udi_di: 00191506043155 (target=False)
- udi_di: 00191506043193 (target=False)
- udi_di: 00191506043209 (target=False)
- udi_di: 00191506043216 (target=False)
- udi_di: 00191506043223 (target=False)

## 证据限制与冲突
- PDF P230030B (pma_ssed): pages=40, integrity=pma_footer_conflict, sha256=007713bb554904f8…
- PDF P230030C (ifu): pages=65, integrity=ok, sha256=ad6dabd79c7be1cb…
- data_quality high section_pma_code_mismatch: fda_document_section:7:21
- data_quality high section_pma_code_mismatch: fda_document_section:7:22
- data_quality high section_pma_code_mismatch: fda_document_section:7:23
- data_quality medium section_empty_body: fda_document_section:7:24
- data_quality low section_product_name_absent: fda_document_section:7:24
- conflict: 原始适应证 vs 后续标签扩展（已由 S007 原文解决）
- conflict: SSED 页脚编号
- conflict: ADVENT 成功率定义
- conflict: dossier v0.1 coverage vs live query
- conflict: dossier v0.1 coverage vs live query

## 未知项
- 完整 BOM、电极合金成分/厚度、绝缘层材料、导管内部结构
- FARASTAR 输出电压/脉冲宽度/脉冲间隔/脉宽序列/总能量/电极相位与软件算法
- 真实生产成本、良率、内部公差、供应商细节、内部质量记录
- 31 mm 单一型号的独立临床结果（ADVENT 为系统级研究）
- 召回实际受影响批次的使用数量、发生率和根因工程细节
- FDA SSED 中所有 bench 测试的原始数值与验收标准（当前仅提取部分）
- 竞争产品的同口径参数/结局
- 持续性 AF 标签中 episode duration >=1 年的人群未被 S007 文本覆盖，需另行核实后续 S012 或其他标签
- 21 条 UDI 记录中 3 条 Death 的最终因果裁定/随访结论（MAUDE 叙述未提供）
- Abbott Volt 的目标 UDI/REF 未完成锁定（openFDA UDI 品牌/公司组合检索未返回）；完整厂商规格页/SSED数值待人工复核

## 说明
本摘要由契约机器生成，仅重述契约中的既有字段；未核验 candidate/heuristic 条目不应当作已确认事实。
