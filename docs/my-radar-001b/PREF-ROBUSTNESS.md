# MY-RADAR-001B · 偏好数据健壮性与导入大小边界

- 背景：偏好存于 localStorage，也可通过备份 JSON 导入；损坏/过大/恶意构造的数据不应拖慢页面或造成无限循环。
- `sanitize()` 新增上限：
  - `selected_company_ids` ≤200、`selected_products` ≤50、`selected_domains` ≤50、`selected_technologies` ≤100、`selected_keywords` ≤50、`selected_event_types` ≤40、`recent_company_ids` ≤20、`bookmarks` ≤200、`ignored_event_ids` ≤200、`discovery_muted_domains` ≤50。
  - ID 值裁剪到 ≤80 字符；关键词裁剪到 ≤60 字符；去除空串并去重（保留首次出现）。
  - `priority_rules` 只读取 canonical EVENTS 键 + `legacy_event_map` 键（最多 31+17 个合法键），忽略对象内任意垃圾键；legacy 映射仍生效。
- 导入保护：备份 textarea `maxlength=200000`；点击导入时若 `value.length > 200000` 直接提示「备份文本过长（上限 200KB），未修改当前设置」，不解析、不改 draft。
- 保留：正常偏好、legacy 事件迁移、导出/导入正常流程与保存后 default_view/sort 持久化均不变。
- 验证：
  - `tests/test_my_radar.py` **32 passed**（新增上限/导入保护 token 测试）
  - Chrome 健壮性专项 **2/2 通过**：300 企业→200、100 个超长关键词→50×≤60、垃圾规则键丢弃且 product_recall/legacy regulatory_approval→regulatory_clearance_other 保留；20 万字符导入被拒绝、面板保持打开、无溢出。
  - 导出/导入专项 **4/4 通过**；每日情报 Chrome 回归 **29/29 通过**。
  - 生产部署待 ROLE03。
