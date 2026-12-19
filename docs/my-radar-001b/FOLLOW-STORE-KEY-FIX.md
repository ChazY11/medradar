# MY-RADAR-001B · 修复企业/产品详情页关注写入错误 localStorage key

- 问题（真实跨页缺陷）：
  - 主应用 `SCRIPT` 的 STORE 为 `medradar.myradar.v1`（19 字符）；
  - `company_follow_html`（pages.py 公司详情页）与 `product_follow_html`（flagship_pages.py 产品页）注入的 `COMPANY_FOLLOW_SCRIPT` / `PRODUCT_FOLLOW_SCRIPT` 却使用 `medaradar.myradar.v1`（20 字符，`medaradar` 多一个 a）；
  - 结果：详情页点「关注企业 / 关注该产品」写入错误 key 的偏好，返回每日情报后 My Radar 读不到，关注丢失；既有单测也断言了错误 key，因而未暴露。
- 修复：
  - `COMPANY_FOLLOW_SCRIPT`、`PRODUCT_FOLLOW_SCRIPT` 的 STORE 改为与主应用一致的 `medradar.myradar.v1`；不涉及主 `SCRIPT`/STYLE 逻辑变化；
  - 更新既有单元测试断言（原断言错误 key）并新增 `test_follow_scripts_use_same_store_as_main`：断言三个脚本 STORE 完全一致且错误 key 不存在；
  - 更新 `COMPANY-FOLLOW.md`、`PRODUCT-FOLLOW.md` 中的 key 说明。
- 验证：
  - `tests/test_my_radar.py` **71 passed**。
  - 本地 follow 单页 Chrome 测试：`company_follow_test` failed=[] 4 场景、`product_follow_test` failed=[] 4 场景（after/reload/off 状态正常）。
  - 新增 Chrome 跨页专项 **4/4 通过**（本地同源 server：company-follow.html / product-follow.html / daily.html）：
    - 企业详情页点关注：正确 key 写入 `selected_company_ids=['philips']`、`default_view='my'`、`onboarded=true`；错误 20 字符 key 为 null；
    - 打开每日情报：My 模式、摘要「已保存关注：企业 1」、无溢出；
    - 产品详情页点关注：写入 `selected_products=['farawave']` 且保留 `selected_company_ids=['philips']`；
    - 再开每日情报：My 模式、摘要「企业 1」+「产品/型号 1」、无溢出。
  - 生产部署待 ROLE03（当前生产尚未包含本修复）。
