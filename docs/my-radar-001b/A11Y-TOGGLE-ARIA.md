# MY-RADAR-001B · 卡片收藏/不感兴趣切换按钮 aria-pressed

- 背景：卡片「收藏」与「不感兴趣」是真正可切换状态的按钮（文字会变），此前仅改 textContent，未向读屏暴露 pressed 状态；已关注企业/关注技术是单向动作，不属于切换按钮。
- 改进 `updateActions`：
  - 收藏：根据 `prefs.bookmarks.indexOf(item.id)>=0` 设置 `aria-pressed=true/false`，与「已收藏/收藏」文案同步；
  - 不感兴趣：根据 `prefs.ignored_event_ids.indexOf(item.id)>=0` 设置 `aria-pressed=true/false`，与「已标记不感兴趣/不感兴趣」文案同步；
  - 收藏/忽略操作已是 renderAll 全量刷新，aria-pressed 随之更新。
- 验证：
  - `tests/test_my_radar.py` **63 passed**（新增 `test_bookmark_and_ignore_aria_pressed`）。
  - Chrome CDP 切换按钮 ARIA 专项 **4/4 通过**：
    - 初始：收藏 aria-pressed=false、不感兴趣 aria-pressed=false；
    - 点击收藏 → aria-pressed=true 文案已收藏；再点 → aria-pressed=false 文案收藏；
    - 点击不感兴趣 → aria-pressed=true 文案已标记不感兴趣。
  - 每日主流程 **29/29**、无障碍 4/4 通过。
  - 生产部署待 ROLE03。
