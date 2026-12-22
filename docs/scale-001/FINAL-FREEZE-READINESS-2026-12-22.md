# Showcase 最终冻结准备清单（2026-12-22）

## 对外展示关键文档清洁性（已扫描 main docs/showcase-001）
- `THREE-CORE-PRODUCTS-ONEPAGER-2026-12-22.md`：未发现 PR/Newhost/PROMETHEUS 内部引用 → 可直接对外。
- `MEETING-QA-HONEST-LIMITS-2026-12-22.md`：未发现 PR/Newhost/PROMETHEUS 内部引用 → 可直接对外。
- `EVIDENCE-RELIABILITY-2026-12-22.md`：未发现内部流程引用 → 可直接对外（保留证据可靠性限制说明）。
- `BLIND-TEST-5-PLAN-2026-12-22.md`：含 Newhost 引用（3 处）→ 内部规划文档，不直接外发。
- `CONTENT-STATUS.md`/`CONTROL.md`/`ENGINEERING-STATUS.md`/`INTEGRATION-REPORT.md`：含 PR/PROMETHEUS/Newhost 历史内部流程字样 → 内部工程文档，不直接外发。

## 数据与口径冻结检查
- 200目标清单、P1 20/20建卡、P2 覆盖170/170（P2-COVERAGE-AUDIT）。
- 数据完整性审计（Round 178）：17批次169条+P2-BENEVISION-N17 合并为170唯一 product_id，无重复/缺失 model/product_id，等级仅 B/C；目标清单200条。
- P2 等级脚本实测（Round 104/107核对）：B 65/C105起；随轮次递增，最新以 P2-ENRICHMENT-PROGRESS 看板为准。
- 最新看板：P2 B 123 / C 47（2026-12-22 更新；120 官方 PDF/官方页/手册/数据表升级 + 3 盲测升级）；脚本核实17批次169条 + 独立N17(B)=123/47。
- 剩余C按批次分布：02=3, 03=5, 04=3, 05=1, 07=5, 08=8, 09=6, 10=6, 11=1, 12=2, 13=3, 16=3, 17=1；完整清单 `docs/scale-001/P2-REMAINING-C-GAP-LIST-2026-12-22.md`。
- 冻结清单不再固定旧计数，最终冻结时以 P2-ENRICHMENT-PROGRESS 为准。
- 已保留品牌纠错、型号边界、OCR/家族许可、无许可保持C等限制。

## 生产与回滚
- 本阶段未对生产环境做任何写入；仅GitHub仓库文档/数据变更与Newhost交接目录同步。
- 所有变更均通过PR+CI合并；如展示前需回滚，使用Git revert对应squash commit。

## Newhost 同步记录（Round 194）
- 通过 GitHub Contents API 修正路径后同步 18/18 个 P2 JSON（BATCH-01..17 + N17）；Newhost 交接目录 56 文件。
- 验证 BATCH-16：HARMONIC ACE+7、AVEIR DR、Cobalt XT DR 均为 B；旧版全 C 文件已被覆盖。

## 剩余缺口清单
- 58 个 P2 C 项明细（品牌/型号/缺口摘要）：`docs/scale-001/P2-REMAINING-C-GAP-LIST-2026-12-22.md`。

## 展示前仍待完成
1) Newhost 交接已修复：`C:\evo\repo` 已快进到最新 main；`tools/scale_001_blind_pipeline.py` 自动盲测流水线已落地并在 Newhost 实际运行（无 reference DB 时跳过本地探针，openFDA 510(k) 身份 5/5 解析，文档 0/参数 0，需人工复核）；Newhost 交接目录 58 项（含 blind-auto 子目录，2 文件）；CI tool-index/licence 与 py 套件已通过。
2) CI 修复：tools/README.md 重新生成、DATA_INVENTORY 仅追加新 JSON 条目（GREEN/medradar_derived_artifacts）；Newhost 本地 `gen_tool_index --check` 与 `check_licence` 均 PASS。
3) IFU：Mindray A9 官方 294 页 Operating Instructions 已取得并写入 P1/P2 卡；Canon Aplio i800 完整 284 页 IFU 文本（2B771-141ES*M）已取得并经 284/284 页页眉验证（公开 Scribd 镜像；原 ANVISA/Canon 公共入口受访问控制）；P2 剩余 C 47 项见缺口清单。
4) Round 186 复扫：THREE-CORE-ONEPAGER、MEETING-QA、EVIDENCE-RELIABILITY、BRAND-DATA-VERIFIED 均无 PR/Newhost/PROMETHEUS/内部路径引用；清洁通过。最终冻结时再跑一次链接检查；不要在会议材料中放入内部工程文档。


## 最终冻结签核（2026-12-22，展示前提前签核）
- P2 最终口径：B 123 / C 47 / 170；官方升级 120 + 盲测 3；缺口清单见 `P2-REMAINING-C-GAP-LIST-2026-12-22.md`。
- 外部展示关键文档复核：THREE-CORE-ONEPAGER、MEETING-QA、EVIDENCE-RELIABILITY、BRAND-DATA-VERIFIED 无 PR/Newhost/PROMETHEUS/内部路径引用，清洁通过。
- Newhost：repo 62b01b9b；交接目录 59 项；blind-auto 自动结果存在（openFDA 身份 5/5、文档0、参数0，需人工复核）。
- 生产：未写入，只读；仓库改动全部经 PR+CI；回滚用 git revert 对应 squash commit。
- 尚存边界：Canon Aplio i800 完整 284 页 IFU 文本已取得（公开镜像、284/284 页验证；原 ANVISA/Canon 入口受访问控制）；P2 剩余47项 C 已逐项记录缺口；流水线文档/参数抽取仍待扩展。
- 签核结论：展示可用；所有未闭合项已显式标注，未编造。


### 最终链接检查（Round 205）
- 扫描 THREE-CORE-PRODUCTS-ONEPAGER、MEETING-QA-HONEST-LIMITS、EVIDENCE-RELIABILITY 三份关键对外文档，外部 URL 数量为 **0**；无外链需要 HTTP 检查（N/A）。
- 文档内部引用清洁性复核已在 Round 204 通过。
