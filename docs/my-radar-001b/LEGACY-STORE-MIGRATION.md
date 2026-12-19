# MY-RADAR-001B · 迁移旧错误 key 的关注偏好

- 背景：#1719 修复了详情页 follow 脚本写入 `medaradar.myradar.v1`（20 字符，错误）的问题；但在该 bug 存在期间，已有用户可能在错误 key 下保存过收藏/关注偏好。修复上线后，主应用与 follow 脚本只读正确 key `medradar.myradar.v1`，这部分旧数据将被忽略。
- 改进（一次性兼容迁移，不伪造数据）：
  - 主应用 `SCRIPT`：新增 `LEGACY_STORE='medaradar.myradar.v1'`；`loadPrefs()` 在正确 key 缺失时读取 legacy key，经既有 `sanitize()` 后写入正确 key 并 `removeItem(LEGACY_STORE)`；若 legacy 无效 JSON 则按原逻辑回退 defaults。
  - `COMPANY_FOLLOW_SCRIPT` / `PRODUCT_FOLLOW_SCRIPT`：新增同样的 `LEGACY_STORE`；`read()` 在正确 key 缺失时读取 legacy、写入正确 key 并删除 legacy，再作为基础数据合并本次关注（不会覆盖旧 key 里的已有选择）。
  - 正常已有正确 key 的用户不触发迁移；仅迁移一次。
- 验证：
  - `tests/test_my_radar.py` **74 passed**（新增 `test_legacy_store_migrates_to_main_store`；更新同 store 测试允许 LEGACY_STORE 兼容常量）。
  - Chrome CDP legacy 迁移专项 **3/3 通过**：
    - 每日情报：仅预置旧 20 字符 key（selected_company_ids=['philips']、default_view='my'）→ 加载后正确 key 得到 philips、旧 key=null、mode=my、摘要「企业 1」、无溢出；
    - 企业详情页：旧 key 含 mindray → 点击关注 philips 后正确 key 为 ['mindray','philips']、旧 key=null、按钮已关注；
    - 产品详情页：旧 key 含 mindray → 点击关注 farawave 后正确 key 保留 mindray 且 products=['farawave']、旧 key=null、按钮已关注。
  - 回归：follow 单页 failed=[]、跨页 4/4、follow 上限 6/6、每日主流程 29/29 通过。
  - 生产部署待 ROLE03。
