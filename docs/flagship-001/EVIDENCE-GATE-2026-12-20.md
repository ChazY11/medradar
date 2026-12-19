# FLAGSHIP 证据门验收（2026-12-20）

## 命令

```
python tools/flagship_evidence_check.py --dir docs/data/flagship
```

## 汇总

- 检查文件：**35** 个 JSON（十款产品主档 + 10 research-package + 10 media-index + 候选/组合/索引等）
- **fail：0**
- **warn：24**
- 警告分布：
  - **W002 ×10**：产品主档 schema 覆盖不足（SCHEMA.md v0.1 的 28 个顶层章节中，各产品覆盖 10–28/28；FARAWAVE 28/28 但仍有 W003）
  - **W003 ×10**：顶层键不在 SCHEMA.md v0.1（如 media_index_ref、research_package_ref、open_items、postmarket、status 等扩展键）
  - **W004 ×4**：provenance 写为 prose、未能解析为 source id（MICRA 6 字段、EVOQUE 1 字段、EVITA 3 字段、FARAWAVE 9 字段）
  - **W005 ×0**：无来源表零引用；原 Masimo Root 主档 W005 已通过为 identity/regulatory/postmarket 增加 source_ids 消除
- 本轮及近轮修改的 9 款档案（Voluson、IntelliVue、Evita、Micra、TriClip、EVOQUE、Hugo、HARMONIC、Masimo Root）全部 **0 fail**。

## 修复记录

- Masimo Root 主档：
  - identity.source_ids = [R01, R02, R06]
  - regulatory.source_ids = [R02, R05]
  - postmarket.source_ids = [R03, R04]
  - postmarket_maude.source_ids = [R03]
  - 结果：W005 消失（25 warn → 24 warn，0 fail 不变）。

## 限制

- 该 gate 只检查引用能否在本文件 sources 表解析、证据等级是否带 A–E、coverage 行是否声明 source_ids、schema 覆盖与漂移。
- 它不判断事实真伪、页码是否正确、结论是否被来源支持；这些仍需逐条人工/原文核验（见各产品研究包 pages/conditions/conflicts/unknowns）。
- W002/W003/W004 是已知结构性余留，清理它们需要更大范围的 schema 迁移或将 prose provenance 改为 source ids，不在本次证据核验轮次强行修改。

## 第 67 轮复核（2026-12-20，深读稿补齐后）

- 重新拉取最新 main 的全部 35 个旗舰 JSON 后重跑同一证据门：**35 文件，0 fail，24 warn**（W002×10、W003×10、W004×4；W005×0）。
- 新增的 4 个参考文献来源（TriClip T09–T12）及多轮来源映射修正未引入 fail；全部 citation 仍可解析。
- 9 款非 FARAWAVE 产品的 `deep-read-20min.md` 已全部合入 main；深读稿不改变证据门数据文件结构，证据门结果保持不变。
- 边界：W002/W003/W004 仍是既有结构性问题；证据门不判断事实真伪/页码正确性。

## 第 68 轮清理（2026-12-20，W004 → 0）

- 清理 4 个文件的 prose provenance：MICRA 6、EVOQUE 1、EVITA 3、FARAWAVE 9/10 字段。
- 原则：
  - 已确定来源的补 `source_ids`（如 Micra regulatory→M02、original_ssed→M04、indications_partial→M11/M16；EVITA specifications_verified_from_ifu→V08）；
  - 尚未取得/未连接的引用说明改名为 `intended_source` / `planned_source` / `source_description` / `source_document` / `source_note`，避免被当成已解析引用；
  - FARAWAVE `premarket_verification.evidence` 叙述改名为 `evidence_summary`，保留原文。
- 重跑证据门：**35 文件，0 fail，20 warn**：W002×10（schema 覆盖）、W003×10（SCHEMA 外顶层键）；**W004×0、W005×0**。
- 说明：改名后的 `intended_source` 等不再作为 citation 字段；原有 `source_ids` 未被删除，未把未取得来源伪装成可解析来源。
- 边界不变：gate 不判事实真伪/页码正确性；W002/W003 仍为结构性余留。

## 第 84 轮：W002/W003 判定审计（2026-12-20）

- 阅读 `tools/flagship_evidence_check.py::_check_coverage`（约 469–484 行）：
  - `W002` 在每次产品文档检查时**无条件**调用，仅报告 `schema coverage N/28 sections`；即使 FARAWAVE-01 为 28/28，也仍产生 W002。
  - `W003` 仅当存在 SCHEMA.md v0.1 未定义的顶层键时触发（`extra` 非空）。
- 因而当前 **35 文件 / 0 fail / 20 warn**（W002×10 + W003×10）是 v0.1 工具下的结构性基线：
  - 补齐缺失 SCHEMA 区块会提高 coverage 数值，但不会消除该文件的 W002；
  - 只有删除扩展键或升级 SCHEMA（例如 v0.2 纳入扩展键）才可能减少 W003；不能为清零而删除现有消费者字段。
- W002/W003 不是事实质量/完整度评分；研究包、媒体索引、中英文稿与深读稿的交付状态应看 DELIVERY-AUDIT 与各产品文档。
- 下一步由 ROLE02 决定：维持 v0.1 + 20 warn 基线，或评估 SCHEMA v0.2/扩展键迁移；本报告不改变门工具或 schema。
