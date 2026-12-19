# MY-RADAR-001B · 详情页关注脚本遵守偏好上限

- 背景：主应用 `MR_LIMITS` 限制 `selected_company_ids` 200、`selected_products` 50；设置/卡片操作遵守上限，但详情页注入的 `COMPANY_FOLLOW_SCRIPT` / `PRODUCT_FOLLOW_SCRIPT` 直接 push 不看上限。达上限时：详情页会把新条目追加到第 201/51 项，按钮暂时显示已关注；返回每日情报加载 sanitize slice 会截掉末尾新条目，关注静默丢失（详情页先显示成功）。
- 修复：
  - `COMPANY_FOLLOW_SCRIPT`：`var LIMIT=200;`；新增关注前若 `i<0 && arr.length>=LIMIT`，不写偏好，note 显示「关注企业已达上限 200 家，请在「我的雷达」设置中调整。」并返回（paint 保持未关注状态）；取消关注不受限；未满时照常 push。
  - `PRODUCT_FOLLOW_SCRIPT`：`var LIMIT=50;`；同上，note 为「关注产品已达上限 50 个，请在「我的雷达」设置中调整。」。
  - 继续使用统一正确 STORE `medradar.myradar.v1`（#1719）。
- 验证：
  - `tests/test_my_radar.py` **72 passed**（新增 `test_follow_scripts_respect_limits`）。
  - 本地 follow fixtures 已用新脚本重建；Chrome CDP follow 上限专项 **6/6 通过**：
    - 企业页 200 个已选 → 点击关注 philips：被拒，长度仍 200 且不含 philips，note「关注企业已达上限 200 家…」，按钮「关注企业」aria-pressed=false；
    - 199 个已选 → 点击新增成功：长度 200 含 philips，按钮「已关注（点击取消）」；
    - 200 个（含 philips）→ 点击取消：长度 199、不含 philips、按钮「关注企业」、note 已取消关注；
    - 产品页 50 个已选 → 关注 farawave 被拒，长度仍 50 不含 farawave，note「关注产品已达上限 50 个…」；
    - 49 个已选 → 新增成功长度 50 含 farawave；
    - 50 个（含 farawave）→ 取消成功长度 49 不含 farawave。
  - 回归：company_follow_test / product_follow_test failed=[]（4 场景各）；follow 跨页专项 4/4 通过。
  - 生产部署待 ROLE03。
