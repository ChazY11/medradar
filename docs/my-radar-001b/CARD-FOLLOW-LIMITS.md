# MY-RADAR-001B · 卡片关注企业/技术方向遵守偏好上限

- 背景：设置保存/加载会经 sanitize 按 MR_LIMITS 截断（企业 200、产品 50、技术方向 50 等）；详情页 follow 脚本也有 200/50 上限。但卡片动作 `company`（关注企业）与 `tech`（关注技术方向）直接 `prefs.selected_* .push(...)`，没有检查上限，可在当前会话/持久化中超过 200/50（刷新 sanitize 才被截断），且无提示。
- 改进：
  - 卡片 company 新增关注分支：若 `selected_company_ids.length >= MR_LIMITS.selected_company_ids` → `toast('关注企业已达上限 200 家')` 并 return（不改 prefs、不 renderAll）；取消关注分支不受限；
  - 卡片 tech 新增关注分支：若 `selected_domains.length >= MR_LIMITS.selected_domains` → `toast('关注技术方向已达上限 50 个')` 并 return；取消关注分支不受限；
  - 收藏/不感兴趣/关键词/详情页 follow 的既有上限逻辑不变。
- 验证：
  - `tests/test_my_radar.py` **104 passed**（新增 `test_card_company_and_tech_follow_limits`）。
  - Chrome CDP 卡片上限专项 **3/3 通过**（all 模式，动态选行 idx 2 company=day:f42b371ff683 / domain=materials_implants）：
    - 预置 200 企业 + 50 技术方向：focus 关注企业点击 → toast「关注企业已达上限 200 家」、localStorage 企业数仍 200、目标企业未加入、aria-pressed=false、文本仍「关注企业」；
    - focus 关注技术点击 → toast「关注技术方向已达上限 50 个」、localStorage 领域数仍 50、目标未加入、aria-pressed=false、文本仍「关注技术」；
    - 预置 200 企业（含当前企业）：点击 → toast「已取消关注企业：宜安科技（300328）」、企业数 200→199、当前企业移除。
  - 回归：每日 29/29、卡片切换 aria 5/5、上限 UI 4/4 通过。
  - 生产部署待 ROLE03。
