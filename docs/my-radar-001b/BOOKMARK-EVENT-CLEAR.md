# MY-RADAR-001B · 跨日期收藏清空 + 临时事件类型清空

- 背景：
  1. 收藏按 event_id 跨日期累计（上限 200）；设置面板只能恢复「不感兴趣」，收藏没有集中清空入口，跨日期旧收藏只能靠「重置全部偏好」全部清掉；
  2. 临时筛选的事件类型面板（panelSectionEventFilter）没有本区清空按钮，31 个事件类型只能逐个取消。
- 改进（均只改 panel.draft 草稿，保存设置/应用本次筛选后才生效）：
  - 设置面板事件区：当 `d.bookmarks` 非空显示 `data-clear="bookmarks"` 按钮「清空全部收藏（N 条，跨日期）」；点击将 `panel.draft.bookmarks=[]` 并重渲染；不影响企业/技术/事件规则等其他偏好。
  - 临时事件类型筛选面板：当 `draft.selected_event_types` 非空显示 `data-clear="event-filter"` 按钮「清空已选事件类型」；仅清 `selected_event_types`，不动 `priority_rules`（避免临时筛选误清重要性规则），与设置事件的 `data-clear="events"` 区分。
  - 设置/临时清空企业、产品、技术、事件按钮保持不变。
- 验证：
  - `tests/test_my_radar.py` **65 passed**（新增 `test_bookmarks_and_event_filter_clear_buttons`）。
  - Chrome CDP 专项 **5/5 通过**：
    - 预置 bookmarks=['bm1','bm2'] → 设置显示「清空全部收藏（2 条，跨日期）」；点击后按钮消失；保存后 bookmarks=[]，而企业 ['mindray']、priority_rules.product_recall='high'、selected_event_types=['product_recall'] 保留，mode=my；
    - 我的情报 → 打开「事件类型」临时面板：product_recall 勾选、清空按钮存在；点击后按钮消失、product_recall 取消勾选（仅清 draft.selected_event_types）。
  - 每日主流程 Chrome 回归 **29/29 通过**。
  - 生产部署待 ROLE03。
