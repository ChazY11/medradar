# MY-RADAR-001B · 卡片「关注企业/关注技术」切换按钮 aria-pressed 与企业取消关注

- 背景（两个相关缺口）：
  1. 卡片动作「关注企业」「关注技术」文本切换（关注企业↔已关注企业），但未暴露 `aria-pressed`，读屏器无法得知 toggle 状态（收藏/不感兴趣已有）；
  2. 「关注企业」handler 只添加不取消：已显示「已关注企业」时再次点击仍走添加/已关注 toast；与「关注技术」的真实切换、详情页公司 follow 按钮的「已关注（点击取消）」不一致。
- 改进：
  - `updateActions`：fav 设置 `aria-pressed = has`；tech 设置 `aria-pressed = t`；
  - company action 改为真正切换：已关注时从 `selected_company_ids` 移除并 toast「已取消关注企业：…」；未关注时添加并更新 `recent_company_ids`（≤12）并 toast「已关注企业：…」；取消时保留最近企业列表（与详情页取消关注一致）；
  - tech 既有切换逻辑不变；焦点保持由既有 renderAll 卡片操作焦点逻辑覆盖。
- 验证：
  - `tests/test_my_radar.py` **97 passed**（新增 `test_card_company_and_tech_aria_pressed`、`test_card_company_toggle_off`）。
  - Chrome CDP 卡片切换专项 **5/5 通过**（首行 idx 2）：
    - 初始 fav/tech aria-pressed=false、文本「关注企业」；
    - focus fav 点击 → aria-pressed=true、文本「已关注企业」、activeElement 仍为 fav、非 body；再点击 → aria-pressed=false、文本「关注企业」；
    - focus tech 点击 → aria-pressed=true、文本「已关注技术」、activeElement 仍为 tech、非 body；再点击 → aria-pressed=false、文本「关注技术」。
  - 回归：每日 29/29、follow 跨页 4/4、上限 UI 4/4 通过。
  - 生产部署待 ROLE03。
