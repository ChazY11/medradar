# ROLE 02 · 统一证据读取 API 契约（FLAGSHIP-002）

Schema: `medradar.flagship.evidence.v1`（resolved payload）/ `medradar.flagship.resolution.v1`（resolution）/ `medradar.flagship.audit.v1`（audit）。

## 端点（仅只读）
| 端点 | 说明 |
|---|---|
| `GET /api/radar/flagship?query=<UDI/REF/PMA/K号/品牌/别名>` | 解析并返回统一旗舰证据 payload（含 scopes、sections、counts、data_conflicts） |
| `GET /api/radar/flagship/products` | 十款产品摘要列表 |
| `GET /api/radar/flagship/audit` | 十款接入审计（身份解析/来源/研究包/媒体/未知/前端可读区块） |
| `GET /api/radar/device?query=...` | 原设备 API，响应新增 `flagship` |
| `GET /api/devices/{id}` | 产品 API，自动附带 `flagship_evidence` |
| `GET /api/flagship/resolve?query=...` / `/api/flagship/products` / `/api/flagship/audit` | 产品 API 命名空间等价入口 |

## Payload 顶层字段
- `schema, status(resolved|ambiguous|variant_excluded|not_found), query, slug, product_id, matched_by, confidence`
- `title_zh, title_en, research_updated_at, source_file, identity`
- `scope_notes[]`（适用边界：系统级 PMA/ADVENT、MAUDE 分口径、专利候选、研究包合并、组合索引冲突）
- `data_conflicts[]`（`topic, portfolio_value, dossier_value, resolution, authoritative_source_file`）
- `sections`：`specifications, components, fda_documents, original_pdfs, bench_tests, clinical_trials, publications, patents, maude, recalls, competitors, technology_timeline, regulatory, indications, regulatory_s007, sources, coverage_matrix, unknowns, conflicts, research_package, media_index, data_conflicts`
- `counts`：原档案计数 + `research_package, rp_documents, rp_bench_tests, rp_rd_questions, media_assets`
- `candidates[]`（ambiguous 候选）、`excluded[]`（NAV/35mm 等排除）

## 每条重要证据的必需字段
`source_id`, `source_url`, `page_or_section`, `subject_id`, `match_method`, `evidence_grade`, `verification_status`, `scope`, `observed_at`（另有 `source_ids[]`, `original_status`）。

## 范围口径（前端必须按 scope 显示，禁止合并）
- 系统级监管：PMA P230030 属 FARAPULSE 系统/家族；不是 31mm 型号独立批准。
- 临床：ADVENT 为系统级研究，不是 31mm 单型号独立结果。
- MAUDE（FARAWAVE）：`udi_exact_target=21`（UDI 精确）；`brand_string_31mm_catheter_not_udi_specific=862`；`brand_broad_not_device_specific=5665`；`any_udi_not_device_exact=28`。四者不可相加，均为报告数，不是发生率/故障率/因果。
- 专利：`company_candidate_patent` 仅候选，不等于本型号内部实现 / FTO。
- 研究包：`sections.research_package` 来自 ROLE01 `*.research-package-v1.json`，页级文档/工程验证只在原研究包提供页码时展示。
- 组合索引冲突：PORTFOLIO 的 `maude=not extracted` 与专项档案冲突时以专项为准，冲突保留在 `data_conflicts`。

## 示例（FARAWAVE 31mm）
`GET /api/radar/flagship?query=00191506043148` → `status=resolved`, `matched_by=udi_di`, 15 规格、15 FDA 文档 / 9 PDF、3 台架验证、2 临床试验、1 召回、4 MAUDE 口径、29 来源；`sections.research_package` 含 6 页级 FDA 文档、9 项工程验证、4 研发问题；`sections.media_index.asset_count=12`。

## 未完成/限制（如实）
- 08/09/10 尚无 ROLE01 研究包；7/10 已有（含 EVOQUE）。
- 本 PR 只读 JSON，无 DB 写入/迁移；生产发布由 ROLE03 负责。
- `/flagship` 页面/重定向由 #1462 提供；本 API 与之共享产品身份但不替代其前端渲染。

## 生产路由实测（2026-12-19 21:05 CST，部署 89529433）

- 生产规范可用端点（均 200）：`/api/radar/flagship?query=...`、`/api/radar/flagship/products`、`/api/radar/flagship/audit`、`/api/radar/device?query=...`（含 `flagship`）。
- 顶层 `/api/flagship/*` 与 `/api/devices*` 在生产返回 404：生产进程 `medradar.product.web`（8787 旧 workbench / 8791 新雷达）由反向代理按路径分流；`/api/*` 落到旧 workbench，未包含新端点。代码中 `/api/flagship/*` 已存在，若前端需要顶层路径，需 ROLE03 将 `/api/flagship/*` 代理至新雷达服务（8791）。
- 生产页面：`/flagship/farawave-31mm` 首次冷启动可能短暂 502（实测约 7.2s 后重试 200，随后 0.2s）；`/device?query=P230030` 200 且包含旗舰证据区块；`/device?query=00191506043148` 303 重定向到 FARAWAVE 档案页。
- 只读整合探针：`tools/flagship_live_check.py`（15 项检查，当前 15/15 通过）。

## 审计 API 链接契约（修复）

- `audit_flagship()` 的 `api` 字段统一为生产可用路径：`resolve=/api/radar/flagship?query=<urlencoded>`、`detail=/api/radar/device?query=<urlencoded>`、`page=/flagship/farawave-31mm` 或 `/flagship`；`legacy_product_api=/api/devices/<encoded>` 仅保留为兼容标注（生产反向代理未挂载）。
- 查询词必须 URL 编码（例如 `Root / Root™`、含空格品牌）。
- `tools/flagship_live_check.py` 增加 `audit_api_links_canonical` 检查（部署本修复后共 16 项）。

- 探针更新：`tools/flagship_live_check.py` 现共 17 项（含 `/flagship` 首页与审计 canonical 链接检查），curl 优先。

## 审计扩展字段（portfolio-index / image registry）

- `audit_flagship()` 逐款增加 `portfolio_index`（priority_tier/priority_order/publication_exists_zh/en/metrics）与 `official_images`（status/official_source_page/asset_count/assets），读取自 `FLAGSHIP-002.portfolio-index-v1.json` 与 `FLAGSHIP-002.real-product-images-v1.json`；无数据时为空对象，不伪造。
- 映射按 product_id/slug 回退（portfolio/image 文件的 `product_id` 为 slug 形式，如 FARAWAVE-01）。

## 产品索引 `/api/radar/flagship/products` 字段增强

- 每款返回：slug/product_id/title_zh/title_en/identity/research_updated_at/sources、`specs_count`、`has_research_package`、`has_media_index`、`media_assets`、`research_package`（fda_documents/engineering_verification/rd_questions 计数）。
- 供前端 `/flagship` 卡片直接使用，避免硬编码“仅 FARAWAVE 完整”判断；缺失研究包时 has_research_package=false，不伪造。

- 探针更新：`tools/flagship_live_check.py` 现共 18 项（新增 `audit_portfolio_images_metadata`），生产 f2a68104 实测 18/18。

## 缓存与条件请求（ETag / 304）

- `/api/radar/flagship`、`/flagship/products`、`/flagship/audit` 响应带 `ETag`（基于规范化 JSON 的稳定弱 ETag）与 `Cache-Control: public, max-age=60`。
- 客户端携带 `If-None-Match: <ETag>` 时，命中返回 **304 Not Modified**（无 body），减少前端重复传输；ETag 会随 payload 内容变化。
- 服务级实现：`flagship_evidence.payload_etag()/cache_headers()`；测试覆盖键序无关与内容变更。
