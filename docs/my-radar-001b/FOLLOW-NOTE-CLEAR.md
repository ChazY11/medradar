# MY-RADAR-001B · 外部跨标签变更时清除详情页 follow 残留 note

- 背景：#1815 给详情页 follow 脚本加了 storage 监听 `paint()`；但用户先在详情页点击「关注企业/关注该产品」，note 显示「已关注该企业…」后，另一标签页取消关注时按钮已变回未关注，note 仍停留在旧的成功文案（与按钮状态矛盾）。
- 修复：`COMPANY_FOLLOW_SCRIPT` / `PRODUCT_FOLLOW_SCRIPT` 的 storage 监听改为：收到 `STORE` 或 `LEGACY_STORE` 变更时 `paint(); if(note)note.textContent='';`——外部状态变化后重绘按钮并清空本页旧 note；本页点击仍然正常写入成功/失败 note；legacy 迁移与上限逻辑不变。
- 验证：
  - `tests/test_my_radar.py` **113 passed**（`test_follow_scripts_sync_on_storage_event` 更新为新监听 token）。
  - Chrome CDP 双标签 follow 专项 **5/5 通过**（新增 `external_change_clears_stale_follow_note`）：
    - 公司页点击关注 → note 为「已关注该企业；返回每日情报查看『我的情报』。」；
    - 另一同源标签移除 `selected_company_ids` 中的 philips → 公司页按钮变回「关注企业」aria=false，note 清空为 ''。
    - 原 4 项同步检查（公司外部关注/取消、产品初始状态/外部取消）继续通过。
  - 回归：每日 29/29、company_follow_test、product_follow_test、follow 跨页 4/4、上限 6/6 通过。
  - 生产部署待 ROLE03。
