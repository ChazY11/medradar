# Newhost 交接状态说明（2026-12-22）

## 真实状态（以Newhost目录列举为准）
- Newhost 当前可连接状态不稳定；`C:\evo\work\showcase-scale-001` 实际包含9个文件：BATCH-01-HANDOFF.md、BLIND-TEST-5-EXTRACTED-2026-12-22.md、BLIND-TEST-5-PLAN-2026-12-22.md、blind-test-5-precheck-2026-12-22.json、BLIND-TEST-5-PRECHECK-2026-12-22.md、EVIDENCE-RELIABILITY-2026-12-22.md、flagship-progress-matrix-2026-12-22.json、MEETING-QA-HONEST-LIMITS-2026-12-22.md、THREE-CORE-PRODUCTS-ONEPAGER-2026-12-22.md。
- 批量 JSON（batch-01-20.json、target-products-200.json、category-templates-v1.json、blind-test-5-extracted-2026-12-22.json、five-findings-products-2026-12-22.json、evidence-reliability-audit-2026-12-22.json）的 mcp put 实际返回 SSH timeout 文本，未写入；不得把超时当成功。
- 仓库 main 全部文件完整可拉取（GitHub ChazY11/medradar）。

## 可靠拉取方式（工程Agent）
- 从 https://raw.githubusercontent.com/ChazY11/medradar/main/docs/data/scale-001/ 拉取目标清单/batch/模板/盲测抽取；
- 从 https://raw.githubusercontent.com/ChazY11/medradar/main/docs/data/showcase-001/ 拉取五发现与证据审计；
- 拉取后用 SHA-256/行数/记录数校验；无法取得时记录失败原因，不得用空文件或旧文件冒充。

## Newhost仓库
- 截至本次检查 `git log` 仍为 a7e453e1（旧），未发现 scale-001 流水线产物；工程 Agent 需同步最新代码后再运行盲测自动抽取对照。
