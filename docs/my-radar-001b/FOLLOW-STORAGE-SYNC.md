# MY-RADAR-001B · 详情页 follow 脚本监听 storage 事件跨标签同步按钮

- 背景：#1811 在主日报脚本实现同源多标签页 storage 同步，但公司/旗舰产品详情页的独立 follow 脚本未监听 `storage`：用户在另一个标签页取消/新增关注后，已打开的详情页按钮仍显示旧状态。
- 改进（`COMPANY_FOLLOW_SCRIPT` 与 `PRODUCT_FOLLOW_SCRIPT`）：IIFE 末尾添加 `window.addEventListener('storage',function(e){if(e.key===STORE||e.key===LEGACY_STORE)paint();});`——同源其它标签页修改新 key 或 legacy key 时重新执行 `paint()` 更新按钮文本与 aria-pressed；点击逻辑/上限/note/持久化 key 与 legacy 迁移行为不变。
- 验证：
  - `tests/test_my_radar.py` **113 passed**（新增 `test_follow_scripts_sync_on_storage_event`）。
  - Chrome CDP 双标签 follow 专项 **4/4 通过**（本地 fixtures 内联最新 follow 脚本，公司页 data-mr-follow=philips、产品页 data-mr-follow-product=farawave）：
    - 公司页按钮初始「关注企业」aria-pressed=false；另一同源标签写入 selected_company_ids=['philips'] → 公司页按钮自动变为「已关注（点击取消）」、aria-pressed=true；
    - 外部移除 philips → 按钮回到「关注企业」false；
    - 产品页初始读取含 farawave 的 prefs → 按钮「已关注（点击取消）」true；
    - 外部移除 farawave → 按钮回到「关注该产品」false。
  - 回归：每日 29/29、company_follow_test、product_follow_test、follow 跨页 4/4、上限 6/6、follow 同步 4/4 通过。
  - 生产部署待 ROLE03。
