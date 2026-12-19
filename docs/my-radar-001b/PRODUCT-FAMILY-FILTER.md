# MY-RADAR-001B · 产品族筛选（001A 产品族元数据 UI 第二阶段）

- 数据来源：001B payload 已有的 001A `product_family_matches`（结构化产品码解析）；只列出当前日报实际出现且 `family_id` 已解析的产品族（测试日 14 个），未解析/无产品码条目不猜测归类。
- 新偏好字段：`selected_product_families`（数组，默认 []，schema_version 仍为 1，向后兼容；sanitize 上限 50）。
- 交互：
  - 设置/临时筛选「产品/型号」区新增「关注产品族」复选框（data-family-id），与 10 个稳定产品 ID、旧产品关键词并列；临时筛选 chip 显示「临时产品族：…」并可移除。
  - 同维度 OR、跨维度 AND：选产品族后条目 `product_family_ids` 必须命中任一已选族；与其他维度（企业/领域/技术/事件/关键词/产品）继续 AND。
  - 推荐原因：长期偏好显示「你关注的产品族：…」；临时筛选时计算但沿用现有设计在全部模式隐藏原因，在「我的情报」显示。
  - 相关度：命中已选产品族 +35（对齐 001A `product_family` 使用 `RELEVANCE_WEIGHTS['product']=35`）；不改变筛选口径与计数口径。
  - 我的关注摘要 chip、临时应用、保存为我的关注、导出/导入备份、重置均包含该字段。
- 验证：
  - `tests/test_my_radar.py` **36 passed**（新增产品族筛选 UI/字段/权重 token 测试）。
  - Chrome CDP 产品族筛选专项 **6/6 通过**：数据可用族（surg_instruments 手术器械/器械包/耗材，2 条）；设置区 14 个 checkbox；临时筛选 rows=2、全部含该 family、临时 chip、无溢出；保存为我的关注写入 prefs；刷新后 My 模式 rows=2 且原因含「你关注的产品族：手术器械、器械包与耗材。」；导出 JSON 含 selected_product_families。
  - 每日情报 Chrome 回归 **29/29 通过**。
  - 生产部署待 ROLE03；真实数据无码条目不显示族。
