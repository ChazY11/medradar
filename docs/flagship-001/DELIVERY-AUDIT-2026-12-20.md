# FLAGSHIP-002 交付验收矩阵（2026-12-20）

范围：10 款旗舰产品主 JSON、research-package-v1、media-index、README、publication-v1-zh、publication-v1-en-summary 的结构与交付一致性审计；不是事实审核，也不是发布批准。

## 1. 结构交付矩阵

| 产品 | 主来源数 | 媒体资产数 | 研发问题 | 三层展示键 | 未知项 | 冲突 |
|---|---:|---:|---:|---|---:|---:|
| FARAWAVE-01（已上线） | 29 | 12 | 4 | executive_30s / technical_5min / deep_20min | 6 | 5 |
| 02-MICRA-AV2 | 17 | 9 | 3 | 同左 | 6 | 4 |
| 03-TRICLIP-G4 | 8 | 10 | 3 | 同左 | 6 | 5 |
| 04-EVOQUE | 9 | 8 | 3 | 同左 | 6 | 4 |
| 05-VOLUSON-SIGNATURE-20 | 9 | 11 | 3 | 同左 | 7 | 4 |
| 06-INTELLIVUE-MX850 | 9 | 10 | 3 | 同左 | 6 | 4 |
| 07-EVITA-V800 | 12 | 9 | 3 | 同左 | 6 | 4 |
| 08-HUGO-RAS | 12 | 6 | 3 | 同左 | 7 | 4 |
| 09-HARMONIC-1100 | 8 | 7 | 3 | 同左 | 6 | 3 |
| 10-MASIMO-ROOT | 8 | 9 | 3 | 同左 | 7 | 4 |

- 十款全部具备：主 JSON、research-package-v1、media-index、README、中文出版稿、英文摘要。
- 全部研发问题 ≥3、三层展示键完整（30 秒/5 分钟/20 分钟）。
- 结构完整 ≠ 事实完备：未知项与冲突仍保留在各产品包中，发布前需继续核验。

## 2. 证据门

- 运行 tools/flagship_evidence_check.py --dir docs/data/flagship：35 文件，**0 fail，24 warn**。
- 警告：W002×10（schema 覆盖）、W003×10（SCHEMA 外扩展键）、W004×4（prose provenance，MICRA/EVOQUE/EVITA/FARAWAVE）。
- gate 只判引用可解析性/等级/结构，不判事实与页码正确性。

## 3. 近期证据补强（2026-12-20）

- **Voluson Signature 20**：官方俄语宣传册 20 页 PDF 核对；探头表 p17–18（C1-6/C2-9/C1-5/11L p17，RAB6 p18）；显示/触控 p16（23.8in/1920×1080、14in 电容触控 1920×1080、控制面板 25cm/60°）；50cm 深度仍 D 级线索。
- **IntelliVue MX850**：修复原 acc.philips.co.uk 失效链接→acc.philips.no 官方页；新增 Philips 2 页官方安全/远程监护宣传册（X09/X10），远程加密/连接为 C 级声明。
- **Evita V800**：新增 K253647（2026-05-07，openFDA A 级）；Innolitics 摘要镜像（B 级）确认适用人群 ≥0.4kg、医院固定/院内转运，以及驱动压计算、分钟通气报警源、NTP 同步、服务器触发更新等；官方 IFU 下载仍受限。
- **Micra AV2**：PubMed 核实 6 篇 AV2 专属文献（2024 综述、2025 AVS 建模、2025 寿命建模、2025 HeartRhythm 病例、2026 病例），仍无大规模随机/长期对照结果。
- **TriClip G4**：NEJM 2023 主论文（win ratio 1.48，p=0.02）与 FDA SSED（1.44，p=0.0311）差异并列；新增 TRI-FR 延长随访、2026 MAUDE 分析、T-TEER vs TTVR 登记比较。
- **EVOQUE**：NEJM 2025 TRISCEND II 主论文（400 例，1 年 win ratio 2.02；严重出血 15.4% vs 5.3%；新永久起搏器 17.4% vs 2.3%）、JACC 2025 QoL、JAMA 2026 真实世界、EHJ 2026 分层、AV block 病例系列。
- **Hugo RAS**：BJU International 2026 Expand URO 主论文（144 入组/137 手术，成功率 98.5%，非 RCT）；K261444 摘要镜像确证适应证扩展至普外上腹/腹壁疝/腹股沟疝及阑尾切除；PSR 子集 259 例非随机。
- **HARMONIC 1100**：多语言官方页确认 360º；Ethicon IFU 索引摘要确认 Advanced Hemostasis ≤7mm、轴连续旋转；Stryker 再处理版不混用。
- **Masimo Root**：下载官方 Root Operator Manual lab-9274g（172 页）与官方宣传册 plm-11662d（8 页）；提取 IFU p11–12/p136/p138/p139 规格，宣传册 p8 物理规格；IFU 180VA 与宣传册 65W 等差异保留冲突。

## 4. 展示层边界

- research-package 的 presentation_tiers 目前是“内容导航/摘要提纲”，不是完整 20 分钟长文；真正深读材料分布在 research package 各章节、publication、README 与原始来源中。
- 任何开发页面应使用这些证据等级/页码/边界，不得把厂商声明写成独立临床验证，不得跨试验比较。
- 公开页面目前仅 FARAWAVE-01 上线；其余 9 款尚未发布，发布由 ROLE03 决定。

## 5. 下一步（ROLE02/ROLE03）

1. ROLE03：从 9 款研究包/媒体索引中选择上线候选，决定是否先将 research-package 的章节映射为页面；需保留 grade/page/conflicts/unknowns。
2. ROLE02：评估是否需要将主 JSON 迁移到 SCHEMA.md v0.1 的 28 节（当前 W002 警告），或将 research-package 作为正式页面数据源。
3. 研究侧：优先补各产品 unknowns 中的关键缺页、独立临床/工程验证与专利/竞品同口径矩阵；所有补证走 A/B/C/D/E 等级与页级/章节级出处。
4. 继续执行双人独立 100 条标注与正式精确率统计（尚未完成）。

## 6. 20 分钟深读稿覆盖（第 67 轮）

- 已合入 9 份非 FARAWAVE 产品的真实深读稿（docs/flagship-001/<产品>/deep-read-20min.md）：
  - 02-MICRA-AV2、03-TRICLIP-G4、04-EVOQUE、05-VOLUSON-SIGNATURE-20、06-INTELLIVUE-MX850、07-EVITA-V800、08-HUGO-RAS、09-HARMONIC-1100、10-MASIMO-ROOT。
- FARAWAVE-01 已有上线互动产品页（含既有深读展示），构成第 10 款的展示层。
- 最新 main 重跑证据门：35 文件，**0 fail，24 warn**（W002×10、W003×10、W004×4）。未新增 fail。
- 本轮仅补深读稿与来源映射；页面接入/发布仍由 ROLE03 决定。

## 7. 生产旗舰中心只读检查（2026-12-20）

- 详见 [PROD-CHECK-2026-12-20.md](PROD-CHECK-2026-12-20.md)：生产仍只上线 FARAWAVE；9 款显示资料准备中且计数为旧快照（如 Micra 15、Voluson 6、Evita 8），优先产品路由 404；main 新计数与深读稿待 ROLE03 部署/页面接入。

## 8. 独立临床/算法验证边界交接表（2026-12-20）

- 详见 [VALIDATION-BOUNDARIES-2026-12-20.md](VALIDATION-BOUNDARIES-2026-12-20.md)：十款产品各自的验证现状、已核实文献类型与不能当作独立验证的内容；覆盖 2026-12-20 PubMed 检索边界。

## 9. 媒体索引一致性审计（2026-12-20）

- 详见 [MEDIA-INDEX-AUDIT-2026-12-20.md](MEDIA-INDEX-AUDIT-2026-12-20.md)：十款共 91 个资产；每款 2 个 original redraw/chart 候选均为 redraw_required；无缺失 source_url；真实产品图登记表为 1 in_use_official / 5 official_image_ready / 4 pending_official_image。

## 10. 第 81 轮生产复检（部署后）

- PROD-CHECK 复检：生产来源计数已更新为最新值（17/12/9/9/9/12/12/8/8）；仍仅 FARAWAVE 为已上线完整产品页，优先产品路由仍 404；详见 PROD-CHECK-2026-12-20.md 第 81 轮复检。

## 11. SCHEMA 迁移映射（2026-12-20）

- 新增 [SCHEMA-MIGRATION-MAP-2026-12-20.md](SCHEMA-MIGRATION-MAP-2026-12-20.md) 与机器可读 `docs/data/flagship-migration/FLAGSHIP-002.schema-migration-map-v1.json`。
- 9 款有 W002，共缺 140 个区块；10 款有 W003，共 82 个扩展顶层键；严格同名匹配下 research-package 已有 10 个候选区块。
- 仅作 ROLE02 迁移评估输入，不自动改主档；扩展键不得在消费者确认前删除。

## 12. 最终交接索引（2026-12-20）

- 详见 [HANDOFF-INDEX-2026-12-20.md](HANDOFF-INDEX-2026-12-20.md)：逐产品交付表、全部审计/迁移文档入口、ROLE02/ROLE03 待办与边界。

## 13. 文档完整性与 404 替代探测（2026-12-20）

- 详见 [DOC-INTEGRITY-AUDIT-2026-12-20.md](DOC-INTEGRITY-AUDIT-2026-12-20.md)：docs/flagship-001 下 89 个 Markdown 文件、130 个相对链接、0 断链；Evita E03 与 Masimo Root R05 的 404 替代探测无可用同内容官方 URL。

## 14. 跨文件引用审计（2026-12-20）

- 十款主档 `*_ref` 字段检查：9 款第二代主档的 18 条 `research_package_ref`/`media_index_ref` 全部指向 main 中存在的文件；`FARAWAVE-01.competitors[0].model_ref` 是竞品型号文本，不是文件引用。
- 发现 FARAWAVE-01 主档缺少 `research_package_ref` 与 `media_index_ref`；已补为有效路径。
- portfolio-index 的 50 条路径全部有效。
- 将 schema-migration-map JSON 移出 `docs/data/flagship/` 到 `docs/data/flagship-migration/`，避免证据门 F002；同时更新 DATA_INVENTORY 与相关文档链接。
- 证据门预期：35 文件 / 0 fail / 20 warn。

## 15. 出版物与深读稿长度审计（2026-12-20）

- 十款中文出版稿：2,530–4,824 字（去空白字符计）；均含 10–11 个各级标题。
- 十款英文摘要：480–672 词；均至少含标题与正文摘要，无空壳文档。
- 9 款非 FARAWAVE 的 20 分钟深读稿：3,171–4,408 字；10–15 个各级标题，含三层阅读/器件/证据/上市后/研发问题/边界等章节。
- 最小长度产品：中文 HARMONIC 1100（约 2,530 字）、英文 HARMONIC 1100（约 480 词）、深读 HARMONIC 1100（约 3,171 字）；仍具备完整 10 个标题章节。
- 结论：结构交付均存在且非空；长度不是质量/真实性的替代指标，证据等级与边界仍以 research-package 与各文档为准。
- 本轮未修改出版物/深读稿内容。

## 16. research-package 契约完整性审计（2026-12-20）

- 十款 rp 均为 `flagship-002.research-package.v1`；必需字段（identity、key_parameters、components、technology_timeline、engineering_verification、clinical_evidence、publications、patents、postmarket、rd_questions、presentation_tiers、unknowns、conflicts、boundaries、media_index_ref）全部存在，无缺。
- 三层展示键 `executive_30s` / `technical_5min` / `deep_20min` 十款全部存在。
- executive_summary_zh 长度：137–150 字符（均 ≤150）；研发问题：FARAWAVE 4 个，其余 9 款各 3 个（均 ≥3）。
- `media_index_ref` 十款全部指向 main 中存在的媒体索引。
- 说明：rp 的 `sources` 表计数为 0 属正常——rp 使用 source_ids 引用主档 `sources` 表（各产品 8–29 条）；不是缺少来源。
- 本轮未修改 research-package 内容。

## 17. 第 91 轮综合验收快照（2026-12-20）

- 证据门：35 个旗舰 JSON，**0 fail / 20 warn**（W002×10 + W003×10；W004=0、W005=0；W002 无条件、W003 为扩展键）。
- 交接脚本 `tools/flagship_handoff_check.py`：products=10、json_files=35、md_files=90、relative_links=132、errors=0。
- 十款 README、中文出版稿、英文摘要齐全；9/9 非 FARAWAVE 深读稿存在；portfolio-index 的 deep_read_count=9、media_asset_total=91、rd_questions_total=31、all_passed=true。
- 生产 `/flagship`：仅 `/flagship/farawave-31mm` 一个完整产品页；其余 9 款显示资料准备中；9 个产品路由全部 404（未发布）；生产来源计数为最新值（17/12/9/9/9/12/12/8/8）。
- 结论：研究交付层与可消费元数据已在 main 完成；公开页面发布仍由 ROLE03 决定；未改生产。

## 18. 证据等级分布总览（2026-12-20）

- 新增 [EVIDENCE-GRADE-DISTRIBUTION-2026-12-20.md](EVIDENCE-GRADE-DISTRIBUTION-2026-12-20.md)：十款来源等级机械分布与合计（A=58, A/C=1, B=30, B/C=1, C=31, D=3, E=1）；仅结构计数，不代表临床优效或完整性。

## 19. 三层聚合一致性复核（2026-12-20）

- 对照最新 main 主档/研究包/媒体索引与 `PORTFOLIO.json`、`FLAGSHIP-002.portfolio-index-v1.json`、`SCHEMA-AUDIT.json`：
  - 实际 sources 合计 **125**，逐产品 source_count 与 PORTFOLIO、SCHEMA-AUDIT 全部一致；
  - 实际 media assets 合计 **91**，逐产品 media_assets 与 portfolio-index metrics 一致，validation.media_asset_total=91；
  - 实际 rd_questions 合计 **31**，逐产品一致，validation.rd_questions_total=31；
  - deep_read_exists 与 9 款深读文件存在性一致；validation.deep_read_count=9；all_passed=true；
  - 未发现 mismatch（0 issues）。
- 边界：聚合一致性只说明机械计数/路径同步；不代表事实正确或临床完整性。

## 20. 契约版本一致性审计（2026-12-20）

- 十款 research-package 全部声明 `contract_version: flagship-001.contract.v1`、`ui_schema: flagship-001.ui.v1`；仅 note 文本按产品不同（预期）。
- portfolio-index 同样声明 contract_version/ui_schema 对应值；schema 为 `flagship-002.portfolio-index.v1`；media-index 为 `flagship-002.media-index.v1`；research-package 为 `flagship-002.research-package.v1`。
- 未发现版本漂移/缺失。

## 21. 第 98 轮最终质量门复核（2026-12-20）

- 证据门：**35 files / 0 fail / 20 warn**（W002×10 + W003×10；W004=0、W005=0）。
- 交接脚本：**products=10、json_files=35、md_files=91、relative_links=193、errors=0**。
- 20 份中英文出版稿的来源页脚链接已计入并通过；无新断链。
- 边界：结构/路径检查通过；事实真伪与医学质量仍需人工审阅；生产未改。

## 22. Evita datasheet 后续同步（2026-12-20）

- Evita V800 研究包新增 5 条 datasheet 页级 key_parameters（15→20）；`FLAGSHIP-002.portfolio-index-v1.json` 的 Evita `metrics.key_parameters` 同步更新为 20。
- 其他 metrics（media_assets=9、rd_questions=3、unknowns=6、conflicts=4、boundaries=5 等）与 validation 保持正确；未改其他产品。
- 边界：新增参数为官方 datasheet C 级厂商资料，不替代临床/监管 A 级证据。

## 23. IntelliVue 官方页面补充（2026-12-20）

- Philips HC866470 官方页面抓取 HTTP 200；新增 2 条 key_parameters（X03，C 级）：独立显示/远程查看（最多2路 Active Display/XDS，LAN 加密；加密视频/报警）与原生 web app/网络安全（有无 iPC 均可；RFID/证书认证、数据/报告/文件系统加密、Citrix 客户端）。
- research-package key_parameters 9→11；portfolio-index IntelliVue metrics.key_parameters 同步为 11。
- 不改既有 A 级监管/召回证据；C 级官方页面仅作规格补充。

## 24. 第 97 轮更新后最终复核（2026-12-20）

- Evita V800 datasheet 页级新增参数：key_parameters 15→20，portfolio-index 已同步；IntelliVue MX850 官方页面补充参数：9→11，portfolio-index 已同步。
- 证据门：35 files / 0 fail / 20 warn（W002×10 + W003×10）。
- 交接脚本：products=10、json_files=35、md_files=91、relative_links=193、errors=0。
- 结论：新增参数（both C-grade vendor docs）未引入结构/引用错误；研究包与聚合指标保持一致。

## 25. 出版稿深读链接后最终复核（2026-12-20）

- 18 份非 FARAWAVE 中英文出版稿已添加 deep-read-20min.md 相对链接；9 个目标文件均存在。
- 证据门：35 files / 0 fail / 20 warn。
- 交接脚本：products=10、json_files=35、md_files=92、relative_links=212、errors=0。
- 结论：新增导航链接未引入断链或结构错误。

## 26. 第 98 轮最终门复核（2026-12-20）

- 证据门：**35 files / 0 fail / 20 warn**（W002×10 + W003×10；W004=0、W005=0）。
- 交接脚本：**products=10、json_files=35、md_files=92、relative_links=212、errors=0**。
- 覆盖：Evita datasheet 新增参数（kps 20）、IntelliVue 官方页面补充（kps 11）、Voluson G07 备注修正、出版稿深读链接与开放缺口登记表均已纳入。
- 结论：结构/引用一致性通过；未改产品事实/UI/生产。
