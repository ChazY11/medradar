# FLAGSHIP-002 最终交接索引（2026-12-20）

本索引面向 ROLE02（schema/数据）与 ROLE03（页面/发布）的验收与接手；逐产品列出交付文件与公开状态。

## 1. 产品交付状态总表

| 产品 | 主档 sources | media assets | rp unknowns | rp 研发问题 | README | 中文出版稿 | 英文摘要 | 20分钟深读 | 公开产品页 |
|---|---:|---:|---:|---:|---|---|---|---|---|
| FARAWAVE-01 | 29 | 12 | 6 | 4 | 有 | 有 | 有 | — | 已上线 /flagship/farawave-31mm |
| 05-VOLUSON-SIGNATURE-20 | 9 | 11 | 7 | 3 | 有 | 有 | 有 | 有 | 未发布（资料准备中） |
| 06-INTELLIVUE-MX850 | 9 | 10 | 6 | 3 | 有 | 有 | 有 | 有 | 未发布（资料准备中） |
| 07-EVITA-V800 | 12 | 9 | 6 | 3 | 有 | 有 | 有 | 有 | 未发布（资料准备中） |
| 02-MICRA-AV2 | 17 | 9 | 6 | 3 | 有 | 有 | 有 | 有 | 未发布（资料准备中） |
| 03-TRICLIP-G4 | 12 | 10 | 6 | 3 | 有 | 有 | 有 | 有 | 未发布（资料准备中） |
| 04-EVOQUE | 9 | 8 | 6 | 3 | 有 | 有 | 有 | 有 | 未发布（资料准备中） |
| 08-HUGO-RAS | 12 | 6 | 7 | 3 | 有 | 有 | 有 | 有 | 未发布（资料准备中） |
| 09-HARMONIC-1100 | 8 | 7 | 6 | 3 | 有 | 有 | 有 | 有 | 未发布（资料准备中） |
| 10-MASIMO-ROOT | 8 | 9 | 7 | 3 | 有 | 有 | 有 | 有 | 未发布（资料准备中） |

- 每款标准文件路径：`docs/data/flagship/<ID>.json`、`<ID>.research-package-v1.json`、`<ID>.media-index.json`；`docs/flagship-001/<ID>/README.md`、`publication-v1-zh.md`、`publication-v1-en-summary.md`；非 FARAWAVE 另有 `deep-read-20min.md`。
- FARAWAVE-01 以已上线互动产品页为展示层；其余 9 款 20 分钟深读稿已存在并在 `FLAGSHIP-002.portfolio-index-v1.json` 的 `deep_read_path` 暴露。

## 2. 审计与交接文档入口

- `docs/flagship-001/EVIDENCE-GATE-2026-12-20.md`：证据门复核、W004 清理、W002/W003 结构基线（0 fail / 20 warn = W002×10 + W003×10；W002 无条件触发；W003 为 82 个扩展键）。
- `docs/flagship-001/DELIVERY-AUDIT-2026-12-20.md`：十款结构交付、深读覆盖（9/9）、生产复检、SCHEMA 迁移映射索引。
- `docs/flagship-001/VALIDATION-BOUNDARIES-2026-12-20.md`：十款独立临床/算法验证现状与不可当作验证的内容（含 PubMed 检索边界）。
- `docs/flagship-001/LINK-CHECK-2026-12-20.md`：十款来源链接健康检查（含 openFDA 零匹配 404 vs 真死链、403/超时/TypeError 解释；Evita V04 官方中文 IFU 404）。
- `docs/flagship-001/MEDIA-INDEX-AUDIT-2026-12-20.md`：91 个媒体资产/usage_status 审计、红色重绘候选 redraw_required、媒体链接探测（Evita E03、Masimo Root R05 为 404）。
- `docs/flagship-001/SCHEMA-MIGRATION-MAP-2026-12-20.md` 与 `docs/data/flagship-migration/FLAGSHIP-002.schema-migration-map-v1.json`：9 款 W002 缺失 140 区块、10 款 82 扩展键、85 个语义候选（direct/partial，需审查）。
- `docs/flagship-001/PROD-CHECK-2026-12-20.md`：生产 `/flagship` 检查与第 81 轮部署后复检（来源计数已更新；仍仅 FARAWAVE 上线；优先产品路由 404）。
- `docs/data/flagship/PORTFOLIO.json`、`FLAGSHIP-002.portfolio-index-v1.json`、`SCHEMA-AUDIT.json`：组合层计数/指标/深读路径一致性（media_asset_total=91；rd_questions_total=31；deep_read_count=9）。

## 3. 待办与责任分工

### ROLE02（数据/schema）
1. 决定维持 SCHEMA v0.1 + 20 warn 基线，或评估 v0.2/扩展键迁移；不得在消费者确认前删除扩展键。
2. 按 SCHEMA 迁移映射逐项审查语义候选（direct/partial），从 rp 迁入主档前做字段级证据/来源/等级校验。
3. 处理各产品 unknowns 中仍缺的完整 IFU/独立临床/专利/竞品矩阵；优先处理 Voluson、IntelliVue、Evita 的缺口。

### ROLE03（页面/发布）
1. 评估 9 款待发布产品页的接入顺序；优先 Voluson Signature 20、IntelliVue MX850、Evita V800。
2. 使用 `FLAGSHIP-002.portfolio-index-v1.json` 的 package/media/publication/deep_read_path 元数据；深读稿 9/9 已可发现。
3. 处理媒体链接 404（Evita E03、Masimo Root R05 官方 PDF）及受限来源（403/镜像超时）；在版权/来源确认前不要把链接资产镜像为自有资产。
4. 发布前执行最终证据复核/医学审阅；生产只读检查见 PROD-CHECK；本项目未写生产。

## 4. 边界声明

- 所有产品级结论以 research-package 的证据等级/来源/边界为准；本索引不新增产品事实。
- 证据门 0 fail / 20 warn 是结构性基线，不代表 100% 完整或事实全部经医学审阅。
- 未改生产数据库/部署；公开上线由 ROLE03 按流程决定。


## 5. 可重复交接检查

在完整仓库根目录运行：

```bash
python tools/flagship_handoff_check.py
```

检查项：35 个旗舰 JSON 可解析；10 款主档/研究包/媒体索引/README/中英文稿齐全；9 款深读稿齐全；research-package 必需字段、三层展示键、摘要长度 ≤150、研发问题 ≥3、media_index_ref 有效；portfolio-index 路径与媒体总数/深读数量一致；docs/flagship-001 下 Markdown 相对链接有效。结构性检查，不判断事实真伪/医学质量。2026-12-20 在完整相关工作树运行结果：products=10、json_files=35、md_files=91、relative_links=193、errors=0（2026-12-20 更新：20 份出版稿追加来源页脚后复跑）。

## 6. 第 99 轮最终交接状态（2026-12-20）

- 最终验收 main SHA：`51af9ddf83cb166230843a2e9538ce388461b226`。
- docs/data/flagship 下 JSON 文件：35；非 FARAWAVE 深读稿：9 份（9/9）。
- 证据门：35 files / 0 fail / 20 warn（W002×10 + W003×10；W004=0、W005=0）。
- 交接脚本：products=10、json_files=35、md_files=91、relative_links=193、errors=0。
- 生产 `/flagship`：已上线链接 /flagship/farawave-31mm；其余 9 款尚未发布（路由 404）。
- 剩余事项：ROLE03 页面接入/发布与版权/医学审阅；ROLE02 schema v0.1/v0.2 决策与迁移审查；各产品 unknowns 中完整 IFU/独立临床/专利/竞品矩阵等补证。
- 边界：研究交付与结构验收已完成；未写生产、未直接发布。

## 7. 第 99 轮收尾核验（2026-12-20）

- 最新 main：`0b5a593b8d958022f4286819ccc7fad39a53d63a`。
- 最近补证：Evita V800 官方 datasheet 8 页页级核实（key_parameters 15→20）；IntelliVue MX850 官方页面补充（9→11）；Voluson G07 官方 brochure 20 页复核（修正 p13-14→p16/p17-18 备注）。
- 证据门：35 files / 0 fail / 20 warn（W002×10 + W003×10）。
- 交接脚本：products=10、json_files=35、md_files=91、relative_links=193、errors=0。
- 生产：仍仅 `/flagship/farawave-31mm` 上线；其余 9 款资料准备中/路由 404。
- 研究交付层与聚合元数据已闭环；剩余为 ROLE03 页面发布/医学审阅与 ROLE02 schema v0.1/v0.2 决策。


## 8. 开放证据缺口登记
- [OPEN-GAPS-REGISTER-2026-12-20.md](OPEN-GAPS-REGISTER-2026-12-20.md)：十款 research-package unknowns 原始条目汇总（共 63 项）。

## 9. 第 97 轮最新 main 核对（2026-12-20）

- main SHA：`d3e0c45a61121261577c5883f0ea3fda46fbc1e1`。
- API 路径核对：十款主档/rp/media-index/README/中英文稿缺项 **0**；35 个 `docs/data/flagship/*.json`；非 FARAWAVE 深读 **9** 份。
- 生产 `/flagship` 仍仅 `/flagship/farawave-31mm` 链接；其余 9 款未发布。
- 证据门 35/0/20、handoff 10/35/92/212/0（最近本地复核）；结构交付与元数据保持闭环。
- 未改产品数据/UI/生产；最终发布由 ROLE03 决定。

## 10. 第 99 轮最终归档（2026-12-20）

- 最新验收 main：`d633d3fc41b4e2f11fe5e861a5b20e6a2ae46a0e`。
- 文件核对：docs/data/flagship JSON = 35；非 FARAWAVE 深读稿 = 9；十款主档/rp/media-index/README/中英文稿 API 核对缺项 0。
- 证据门（最近本地复核）：35 files / 0 fail / 20 warn（W002×10 + W003×10；W004=0、W005=0）。
- 交接脚本（最近本地复核）：products=10、json_files=35、md_files=92、relative_links=212、errors=0。
- 生产 `/flagship` 仅链接：/flagship/farawave-31mm；其余 9 款资料准备中、路由 404。
- 第 100 轮仅做最终 goal 状态确认与完成标记；本归档已记录可复核证据。
- 未改产品数据/UI/生产。
