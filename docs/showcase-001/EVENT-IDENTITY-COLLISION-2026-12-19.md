# SHOWCASE-001 · 事件身份冲突审计：同申请人同日多 K 号被合并（2026-12-19）

## 现象
生产 `ev_39929163507e7d9037dba096`（标题 K260651 ColActive Plus Ag）的 evidence_json 同时包含 K262916、K260651、P210032 三条证据；另一条 `ev_79b089c06ad9b244ccc1fdf3` 只含 K260651/P210032，且曾被列为同标题重复候选。

## 根因
- `medradar/intelligence/events/schema.py` 的 `Event.event_id` 只由 `event_type | event_date | identifying parties` 哈希生成。
- 同一申请人（Covalon Technologies）同一天（2026-11-16）的两个不同 510(k)（K262916、K260651）因此得到同一个 event_id。
- `EventStore.upsert()` 对已有 event_id 调用 `_merge_json_list(..., key="url")` 合并 evidence，导致两条不同审批被写成一条，标题/extra 被后一条覆盖；其中一条事件从台账消失。

## 生产影响测量（radar.db，只读查询）
- `openfda_510k` 事件行：375；evidence 中出现多于 1 个 K 号的行：**33**。
- 示例：
  - K260651 行混入 K262916、P210032（1 个丢失）；
  - Masimo K261022 行 evidence 含 19 个 K 号；
  - Vy Spine K260712 行含 6 个 K 号；
  - Qingdao Future Medical K261538 行含 12 个 K 号。
- 这是实际事件丢失/证据归并错误，不只是展示去重问题；影响监管审批事件完整性与下游研究队列。

## 修复（代码）
- `Event.event_id` 现在把显式来源身份键纳入哈希基础：`k_number`、`pma_number`、`supplement_number`、`accession`、`announcement_id`、`notice_id`、`recall_number`、`res_event_number`、`nct_id`、`project_num`（按固定顺序，值大写归一）。
- 没有显式身份键的事件保持原公式，不改变已有并购等身份。
- 新增 `tests/test_event_identity_extra_ids.py`：同申请人同日不同 K 号分属不同事件；同 K 号稳定；PMA 补充号/公告号/accession 区分；无身份键保持原身份。8 个身份测试通过。

## 生产迁移（尚未执行；受 ROLE 02 发布冻结约束）
1. 发布包含本修复的版本后，先备份 `/srv/medradar/data/radar/radar.db`（保留回滚副本）。
2. 运行 `python tools/ops/recompute_event_ids.py --db /srv/medradar/data/radar/radar.db --dry`，核对计划改写的行数与来源分布。
3. 确认后运行同一命令 `--apply`（该工具先删除真正碰撞重复、再改写 event_id，单事务）。
4. 注意边界：已被合并行仅保存最后一次写入的 `extra.k_number`；重算只会把它归到该 K 号，**不会自动恢复此前被吞掉的 K 号事件**。丢失的旧 K 号需要从 openFDA 历史记录/补录流程重建；已合并行 evidence_json 中的多 K 证据需另行清理或标记。
5. 重算后再次运行本审计查询，确认 `multi_identity_evidence_rows` 不因新写入继续增加；对历史残留行逐条修复。

## 暂未解决
- 生产历史 33 条多 K 证据合并行的拆分/补录；
- 需要确认其他来源（PMA、SEC accession、CNINFO announcement_id）是否也有历史合并行，同样只能在迁移/补录阶段处理；
- 现有测试环境与最新 main 之间 `recompute_event_ids` 旧测试存在快照差异（本地快照 2 个旧测试因 integrity 标题校验收紧失败）；本次新增身份测试 8 passed，CI 结果为准。