# FLAGSHIP-001 工程状态（ROLE 02 — 产品情报引擎与数据基础设施）

**更新**: 2026-12-19（Asia/Shanghai）  
**角色**: ROLE 02 — 底层产品情报引擎与数据基础设施  
**公共控制中心**: `docs/flagship-001/CONTROL.md`（ROLE 03 维护）  
**数据契约**: `docs/flagship-001/DATA-CONTRACT.md`（本角色维护，v1）  
**当前生产发布**: 本角色不执行生产发布；统一发布由 ROLE 03 负责。未修改生产数据库、未部署前端。

## 1. 本轮已交付（可运行）

- **通用引擎**: `medradar/flagship/` — `identity.py`（身份解析）、`collect.py`（只读采集/快照/coverage）、`contract.py`（契约构建/校验/验收）、`pipeline.py`（断点/幂等流水线）、`cli.py`（resolve/collect/build/verify/refresh/list）。
- **CLI 接入**: `medradar/__main__.py` 增加 `flagship` 子命令早分发与顶层入口；`config/flagship/FARAWAVE-01.json` 与算法分离。
- **数据契约 v1**: `docs/flagship-001/DATA-CONTRACT.md`（24 类实体、EvidenceClaim 字段、关系边界、coverage/自动化口径、seed 规范、验收映射、真实最小样例）。
- **真实 FARAWAVE 产物**: `docs/data/flagship/FARAWAVE-01.contract-v1.json`（129 实体 / 44 claims / 50 relations / 23 coverage / 27 sources，159 KB）；输入快照 `FARAWAVE-01.db-snapshot.json`（33 KB，生产只读查询）；运行状态 `runs/FARAWAVE-01.run.json`（5 KB）。
- **回归测试**: `tests/test_flagship_engine.py`（3 个测试：通用合成器械解析/尺寸/NAV、通用流水线构建+验收+幂等、FARAWAVE 产物验收）。本地 pytest 3 passed。

## 2. 全项目资源盘点（只读，生产实测）

### 2.1 数据库与索引（生产只读查询）

- `reference_slim.db` 关键表规模：udi_device 5,258,159；udi_premarket 20,112；udi_company 12,537；pma_approval 57,478；trial 12,294；fda_document 379；fda_document_section 888；fda_letter_fact 53；paper_term 1,878,591；paper_device_link 105；paper_brand_link 37；bulk_patent_assignee 2,836；maude_failure_index 348,742；product_name 17,773；fda_510k_page 1,992；pdf_link_check 5,626。
- `radar.db`：intel_event 2,610；research_report 58,348；observation 93,529；admission_current 101,889；另有 observation_*、research_task/research_node、source_state/sync_run、company_index 等现有队列/台账表。
- **FARAWAVE 实测命中**：udi_device 6 行（target di:00191506043148/REF M004PF41M401/QZI；同族 M402/M431/M432；NAV M411/M412）；pma_approval P230030 共 27 条；trial NCT04612244 1 条；fda_document P230030 1 条（SSED，40 页，112,170 字符）；maude_failure_index 中 brand=FARAWAVE / QZI / 目标 model 均为 0（该索引覆盖有限，0 不等于无事件）；paper_device_link 无 FARAWAVE；radar.db intel_event 4 条（P230030 批准事件、BfArM 安全通告）、research_report subject=P230030 57 条。
- **可复用能力**：现有 `medradar/product/device/model.py`（DeviceIdentity/ProductFamily/Application/EvidenceRef/关系状态口径）、`medradar/product/identity.py`（组织/归属身份）、radar 的 reference/store/identity/pma_identity/patents/trials/papers/research_queue 等模块、现有 CLI 与只读 SQLite 访问路径；已有 `docs/data/flagship/FARAWAVE-01.json`（产业深度 v0.1，最新主分支 S007/862 更新）作为输入而非重复维护。
- **改造/补齐（本轮）**：没有全量重构；新增独立 `medradar/flagship` 包与数据契约，DB 适配以只读 SQL + 快照方式接入；避免改动生产发布路径。

### 2.2 数据源/处理工具盘点

| 能力 | 现状 | 本专项动作 |
|---|---|---|
| UDI / AccessGUDID / 510(k) / PMA / De Novo | reference_slim 有 udi_device/udi_premarket/pma_approval/fda_document/fda_510k_page/k510_lineage；生产可读 | 已接入 udi_device/pma_approval/trial/fda_document；UDI 使用 openFDA/reference_slim；AccessGUDID 页面仍为待人工/待接入 |
| MAUDE 与 Recall | maude_failure_index 索引覆盖有限；recall 公开查询在现有 dossier 中；radar.db 有召回/安全事件 | 契约覆盖 MAUDE 聚合口径与召回实体；个体 MAUDE/召回自动采集适配器待补 |
| ClinicalTrials.gov | trial 表 12,294 行；NCT04612244 已核对 | 已接入只读查询 + dossier 试验提取 |
| 学术数据库 | paper_term/paper_link/paper_pass 表存在；FARAWAVE 无 paper_device_link 命中 | 已承接 dossier 文献；Europe PMC/Crossref/OpenAlex 自动采集待接入 |
| 产品身份/归一化 | 现有 device model + product identity；本引擎新增 seed 驱动身份解析 | 已实现；姓名消歧/尺寸/NAV 约束已验证 |
| 事件台账/研究队列/报告引擎 | radar.db 现有 intel_event/research_report 等；研究队列/报告已有体系 | 契约 ResearchRun 记录运行 stages/状态；queue/worker 集成留待下一阶段；未写生产 DB |
| 专利 | patents/patent_* 模块与 bulk 表已有；FARAWAVE 候选 WO2018201037A1 full text 仍缺 | 契约 Patent 保持 candidate_only；专利自动全文/权利要求抽取待补 |
| FDA 技术文件解析 | fda_document/fda_document_section 已有表（379/888）；SSED 文本已提取 | 当前读取元数据与 dossier 规格；PDF/表格/OCR 自动解析器与页码级证据待补 |
| 海外安全通告/企业映射/媒体 | radar.db 有 BfArM 线索；现有 company identity；无海外系统化适配 | SafetyNotice 已从 radar.db 事件生成；海外来源自动采集待补 |
| 图片/OCR | 无合规入库图片；OCR 工具未在本轮新增 | ProductImage 留空 + 缺口记录；禁止 AI 伪造产品照片/版权图 |
| 历史 Agent 分支/工具 | 现有 worktree/技能/脚本保留未动 | 未覆盖其他 Agent 工作区；采用 GitHub 契约文件协作 |

## 3. 已验证行为（真实运行，不是空壳）

1. **身份解析**（`python -m medradar flagship resolve`）：`FARAWAVE` → ambiguous 6 候选（target M401 + 其他 5 个近缘/NAV），selected=null；`M004PF41M401` / `00191506043148` → resolved target；`FARAWAVE 31 mm` → resolved target；`FARAWAVE NAV`、`FARAWAVE 35 mm` → ambiguous 且不选 target；`P230030` / `NCT04612244` → anchor 说明系统级/研究级，不强行选 31mm。
2. **全流水线**（`python -m medradar flagship refresh --product FARAWAVE-01 --force --reference-db ""`，真实生产快照 + 最新 dossier + seed）：stages resolve/collect/build/verify=ok；verify **13/13 checks passed**；产物 129 实体，44 claims，52 relationships，23 coverage（found 12 / no_data 2 / not_connected 4 / inaccessible 1）；第二次 refresh cached=true/unchanged；force 重跑 stable content hash 不变、实体/claim 数不增长；离线全链路约 **130 ms**（Windows 本机，快照 ~29 KB；不含网络/首次 DB 查询）。
3. **通用性验证**：合成器械 `TEST-01`（ACME WIDGET 20mm，同族变体 + NAV、P999001、NCT99999999、Z-9999-0001）使用同一套算法/seed 契约跑通并 13 checks 通过；无 FARAWAVE/P230030/ADVENT 硬编码（已 grep 清理，官方文档检查由 seed.pma 驱动）。测试同时验证错尺寸/NAV 不选中、重复运行幂等。
4. **证据融合冲突**: 旧 dossier coverage 的 reference_slim “无直接命中”与实时快照（6 UDI/27 PMA/1 trial/1 SSED）冲突，契约保留为 conflicts 条目并以实时查询为当前 coverage；最新 S007 已解决标签扩展，claim 标 resolved/confirmed；MAUDE 保留宽口径 5665 + 精确 31MM 862 分析及“不是故障率”边界。

## 4. 自动化覆盖与 Founder 第 11 款问题

**当前能自动完成的（有 seed 且可访问对应数据源/输入档案时）**：
- 身份解析/消歧（REF/UDI-DI 精确解析；名称候选列表；尺寸/NAV/负向约束）；
- 只读参考库采集（UDI 行、PMA 原始+补充、Trial、FDA document 元数据、MAUDE index 覆盖查询）、radar.db 事件/报告查询、dossier/快照接入、逐来源 coverage 状态；
- 规范化实体/EvidenceClaim/Relationship 构建、确定性 ID、自动化来源统计、冲突保留；
- schema 校验、基于 seed 的 13 项验收检查、断点/幂等重跑（状态文件 + 内容 hash）。

**当前仍需人工/Agent 或尚未自动化的**：
- 未配置产品仅用名称输入时只能返回候选，不能自动锁定 new product（必须先核实并新增 seed，或提供 REF/UDI 到 seed）；
- 从 FDA PDF/表格/OCR 自动抽取规格、页码、验证标准/数值；当前规格/结论主要来自 dossier（研究 Agent 输入）；
- 自动抓取/更新 MAUDE 个体报告、召回、海外安全通告、专利全文/权利要求、学术库（Europe PMC/OpenAlex/Crossref/PubMed）与跨语言来源；
- 图片合规获取与产品结构图；个体 AdverseEvent 入库；自动增量刷新调度/队列与 Web 隔离执行器；
- 验收门槛依赖证据内容完整度（无 dossier 时只有 seed + DB 记录的契约会生成，但 verify 会因缺 trial/recall/patent/MAUDE 边界/claims 等不通过，不会伪装通过）。

**用真实运行结果回答 Founder**：第 11 款此前未研究的器械——如果已有核实 seed 且可访问 reference_slim/openFDA 只读数据，当前引擎可**自动完成身份消歧、结构化身份/监管/临床/NCT/文档元数据采集、契约实体/关系/覆盖矩阵生成与结构类质量校验、幂等重跑**；若没有 seed/档案，它能给出候选但**不会自动选定**；若没有 dossier/PDF 自动解析，**技术规格、召回/专利/MAUDE 边界等研究内容的自动填充率仍低，验收不会通过**。合成器械测试证明流程可复用，但还不是“输入任意第十一款名称即全自动完成深度研究”。下一步必须补齐 PDF/表格解析、自动来源适配器、其余九款 seed 核实与队列化增量刷新。

## 5. 质量/性能/资源影响

- **生产安全**：本角色所有 DB 查询为只读（sqlite URI mode=ro），无写入、无 schema 变更、无部署、无删除生产数据；未触碰 HERMES/ROLE03 工作区；生产发布仍由 ROLE 03 按冻结/回滚流程执行。
- **资源影响**：离线流水线处理 FARAWAVE 快照约 0.13s、契约 ~159 KB；SQLite 只读查询在样本上 <1s（大表 LIKE 查询需后续优化/索引/FTS 与并发限制）。**设计约束**：未来生产批量 PDF 解析/自动研究应放独立队列/worker、限制并发与资源、缓存和离线预计算，不进入 Web 请求路径；当前未在生产启动任何后台任务。
- **可回滚**：新增文件独立；输出/状态在 docs/data/flagship 下，可重新生成；契约产物内容 hash 与 build 重跑可验证；未修改既有 dossier/生产数据。
- **测试**: `python -m pytest tests/test_flagship_engine.py --no-header -q` → 3 passed；CI 由仓库现有流水线验证；新增 data 文件已同步 DATA_INVENTORY/DATA_LICENSES。

## 6. 已知限制与下一阶段

1. **契约与前端对接**: 将 `docs/flagship-001/DATA-CONTRACT.md` 与 ROLE 03 前端实体/页面字段逐项映射；确认 API/静态 JSON 消费路径；FARAWAVE 18 模块所需字段缺口由产业深度 Agent 补 dossier，再由本引擎重建契约。
2. **自动采集与解析**: 接入生产 reference_slim/openFDA/MAUDE/召回/ClinicalTrials/PubMed/Europe PMC/OpenAlex/专利适配器；实现 PDF/表格/OCR 抽取并写入 page_or_section、confidence、review_status；对数据库查询加索引/FTS/限流，补服务器只读运行脚本与定时刷新队列（避免拖垮 Web）。
3. **其余九款 seed**: 等待产业深度 Agent 核实身份后逐个新增 seeds（FARAWAVE 流水线不改）；先做候选身份/来源可行性扫描，不以未核实信息建档。
4. **验收升级**: page-level 引用、个体 MAUDE 与召回批次、专利全文/权利要求、S007/citation 完整性；每次刷新记录增量与变更集。
5. **运行证据**: 后续在服务器只读运行同一 CLI（不部署 Web），记录真实耗时、DB 查询数、内存影响；将增量刷新接入独立队列/离线预计算。
6. **自我复核**: 本轮为自审（未调用独立子 Agent 复核）；PR 合并前请 ROLE 03/产业深度 Agent 复核 DATA-CONTRACT 与 FARAWAVE 产物字段口径。

## 7. 产物清单（本轮提交）

- `medradar/flagship/{__init__,identity,collect,contract,pipeline,cli}.py`
- `config/flagship/FARAWAVE-01.json`
- `medradar/__main__.py`（flagship CLI 接入）
- `docs/flagship-001/DATA-CONTRACT.md`、`docs/flagship-001/ENGINEERING-STATUS.md`
- `docs/data/flagship/FARAWAVE-01.contract-v1.json`、`FARAWAVE-01.db-snapshot.json`、`runs/FARAWAVE-01.run.json`
- `tests/test_flagship_engine.py`
- `docs/governance/DATA_INVENTORY.yaml`、`DATA_LICENSES.yaml`（数据文件登记）、`pyproject.toml`（seed 打包）


## 8. Round 11–31 进展（50 轮计划，21/50 accepted）

- 同步 main（#1411/#1412/#1409）最新 dossier；契约当前 **131 实体 / 104 claims / 52 rel / 24 coverage / 29 sources**；verify **14/14**；tests **12 passed**。
- 章节审计：发现 P230030 fda_document_section 4 章节全部隔离（3 PMA P240030 不一致、1 空正文，section21 疑 Sphere-9/Affera 混入）；通用 sections.py 隔离 + 仅可用章节抽取。
- 真实 PDF 页级证据：下载 FDA P230030B SSED（40 页，sha 007713…，实际 PDF 全部页脚 P240030 冲突）与 P230030C IFU（65 页，sha ad6d…，干净）；新增 pdf_extract.py/CLI pdf-extract，生成 FARAWAVE-01.fda-pages.json（无全文）；接入 PDF 规格候选 60 claims 与页码匹配：**page_or_section 0→64/104**（IFU 优先，冲突保留）；仍为 heuristic/candidate 需复核。
- 通用能力：质量摘要 quality、多产品 index、diff/变更记录、snapshot、discover、validate-seeds、evidence 索引、candidates 扫描（九款）、draft-seeds/promote-seed（3 份 pending drafts，未自动提升）。
- 竞品映射：Product(role=competitor)+competes_with+competitor_landscape；FDA 文档元数据 DB-FDA-* + fda_document_inventory。
- 生产边界：所有生产查询只读；未改 DB/未部署；PDF 临时文件仅在 D 盘；提交产物不含 PDF 全文/凭据。


## 9. Round 33–48 进展（50 轮计划，37/50 accepted）

- **第二款产品 MICRA-AV2**：行业确认 #1414 后提升正式 seed；生产只读快照（6 UDI、P150033 全量 226 条、1 trial、2 radar events、47 reports、18 paper_device_link、MAUDE brand MICRA=53）。契约 **273 实体 / 26 claims / 37 rel / 19 coverage；verify 14/14**；dossier 路径支持。
- **多产品泛化**：verify 改为 seed acceptance 驱动；早期 dossier 字段映射；paper_device_link → Publication/claims；MAUDE 索引聚合；bulk_patent_assignee 公司级索引（candidate，非产品应用确认）。
- **PDF/OCR**：PDF 页级审计新增 needs_ocr_pages/requires_ocr；P230030B SSED 40 页页脚冲突保留，P230030C IFU 65 页干净；page_or_section 64/105（FARAWAVE）。
- **质量/性能**：`flagship check` 跨产品 2/2 ok；`bench` 基准 FARAWAVE ~27.6ms、MICRA ~29.0ms（临时目录离线重跑，不覆盖产物）；`bench.json`/`check.json` 已登记库存。
- 当前：FARAWAVE 131 实体/105 claims/52 rel/24 coverage；MICRA 273/26/37/19；tests **15 passed**；verify 均 14/14；未修改生产 DB、未部署。

## 10. Round 49–55 进展

- 同步 #1415 Micra 临床证据状态（clinical_evidence_status claim + 7 ResearchQuestion；AV2 专属已发表证据未建立、进行中研究不等同批准证据）；MICRA 重生成 **284 实体/28 claims/37 rel/19 coverage**，verify 14/14。
- 干净 PR #1418（基于 main 0a07ba4，单提交）取代 #1410；CI 运行中。
- 新增：device_type 参数 schema（spec_schemas.json/spec_schema.py）；report.py/STATUS 摘要；ui_export.py/UI JSON；validate_contract 引用完整性；MICRA MAUDE 分布 claim；测试 17 passed。


## 11. 50 轮迭代最终状态（Round 11–60）

- **轮次**: 50/50 完成（本轮计划）。两项产品契约 verify 均 14/14；测试 17 passed；check 2/2 ok。
- **FARAWAVE-01**: 131 实体 / 105 claims / 52 rel / 24 coverage / 29 sources；page_or_section 64/105；PDF 页级审计（SSED 40 页页脚冲突，IFU 65 页干净）；证据索引 105 claims/29 sources。
- **MICRA-AV2**: 284 实体 / 28 claims / 37 rel / 19 coverage / 8 sources；18 篇论文；MAUDE 宽口径 53（Malfunction 26/Injury 18/Death 9，2026）；clinical_evidence_status claim；7 个 ResearchQuestion。
- **候选**: 九款 config 扫描 + 官方 #1413 监管锚点；3 份 pending drafts（MICRA 已按 #1414 提升）；HARMONIC HAR1120/HAR1136 UDI 已发现待选型。
- **交付 PR**: #1418（基于 main 0a07ba4 干净单提交分支；旧 #1410 已关闭 superseded）；合并/发布归 ROLE 03。
- **如实限制**: PDF 候选 heuristic/unreviewed；SSED 页脚冲突保留；fda_document_section doc7 4/4 隔离；其余候选/研究未完成；MAUDE 个体/召回/海外通告/专利全文/学术库自动采集与 OCR 引擎仍未接入；未改生产 DB/未部署。
- **性能**: 离线快照流水线 FARAWAVE ~33.7ms / MICRA ~28.5ms（单次，临时目录）；所有生产查询只读。
