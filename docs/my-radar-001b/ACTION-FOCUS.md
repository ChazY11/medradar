# MY-RADAR-001B · 卡片操作后 renderAll 焦点保持

- 背景：`renderAll` 用 DocumentFragment 重新 append `#daily-list>li` 行节点以排序/隐藏；当前聚焦的卡片动作按钮（收藏/不感兴趣/关注企业/关注技术/减少推荐/查看详情）随行节点移动会短暂离开 DOM，浏览器把 activeElement 丢到 body，键盘用户点击收藏/忽略后丢失位置。
- 改进（`renderAll`）：
  - 开始处记录焦点：若 activeElement 位于 `#daily-list>li` 且带 `data-mr-action`，保存 `{idx: 行 data-mr-index, act: action}`；
  - 末尾（重排、行显隐、updateActions、tabs/summary 更新后）查找同 `mrIndex` 且未隐藏的行中同 `data-mr-action` 且未隐藏的按钮，focus 回来；
  - 若行/按钮已不可见（如 My 模式点亮「不感兴趣」后该行被隐藏、仅看收藏取消收藏后行被过滤、reduce 切模式后按钮隐藏），回退聚焦当前选中 `#mr-tabs` tab；
  - 非卡片行内焦点（tab/输入/设置面板等）不干预。
- 验证：
  - `tests/test_my_radar.py` **82 passed**（新增 `test_renderall_keeps_card_action_focus`）。
  - Chrome CDP 卡片操作焦点专项 **2/2 通过**：
    - 首条可见行 bookmark focus+click 后（renderAll 重排）：activeElement 仍为该行 bookmark 按钮、aria-pressed=true、`data-mr-index` 保持 29（同一行）、非 body；
    - 预置仅关键词 medical（My 模式 14 行）；首行 ignore focus+click 后：ignored=1、可见行 14→13、焦点落到选中 my tab、非 body。
  - 每日主流程 Chrome 回归 **29/29 通过**。
  - 生产部署待 ROLE03。
