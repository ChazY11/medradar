# SHOWCASE-001 · 事件重复审计与安全去重（2026-12-19）

## 生产库测量（radar.db，总事件 2,373）
- 相同标题组（lower(trim(title))）：**55 组**，多余行 **72 条**。
- 同来源+同标题+同 event_date 组：**2 组**（多余 2 行），逐一核对后：
  - bfarm_fsn 的 Cardiosave 标题：两条分别是 notice_id `51148-26`（listing 2026-12-02）与 `53874-26`（listing 2026-12-17），**不同通告，不能合并**。
  - openfda_510k 的 ColActive Plus Ag K260651：两条 event_date 同为 2026-11-16；其中一条 evidence URL 指向 K262916、另一条指向 K260651，属于**证据 URL/K 号不一致的采集异常线索**，不能按标题直接合并，需另立数据质量项。
- `accession` 重复组：**5 组**：3 组为 HKEX+SEC 跨来源同一 accession（不同证据 URL，保留为不同观测）；2 组为 SEC 同来源同 accession 的真实重复行。

## 决策：不做标题级去重，只做显式来源身份键去重
实现 `medradar/radar/event_dedupe.py`：
- 仅当同 `source_id` 且 extra_json 含显式身份字段时生成 key：`accession` / `announcement_id` / `recall_number` / `res_event_number` / `notice_id`；
- 跨来源（HKEX vs SEC）即使 accession 相同也不合并；
- 没有显式 ID 的事件返回空 key，绝不按标题或日期合并；
- `/api/radar/events` 在同一响应内把同 source+key 的重复行折叠为首条，并增加 `duplicate_count` 字段；原 `title_collisions` 继续表示同标题不同事件的数量（不是重复数）。

## 验证
- 单测 `tests/test_event_dedupe.py` + 现有 `tests/test_a_shared_title_is_not_a_shared_event.py`：**7 passed**。
- 生产预期影响：每次 API 查询最多折叠 2 对 SEC 同来源 accession 重复行；55 组同标题事件绝大多数保留（它们是不同公告/文件）。
- 注意：本轮代码合并后受 ROLE 02 发布冻结控制，未直接部署；部署后需在 /api/radar/events 验证 `duplicate_count` 与 SEC 重复折叠。

## 未解决
- openfda_510k K260651 配对行的 evidence URL K262916 不一致：需追溯采集/extraction 来源并修复原始证据 URL。
