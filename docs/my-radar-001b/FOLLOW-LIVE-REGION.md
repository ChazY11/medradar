# MY-RADAR-001B · 详情页关注反馈 note 设为 live region

- 背景：企业/产品详情页的 `.mr-follow-note` / `.mr-product-follow-note` 初始为静态隐私提示，但 follow 脚本点击后会将其改为动态结果（已关注/已取消/已达上限/无法保存）。此前 span 无 ARIA live 语义，读屏用户点击关注按钮后听不到结果反馈；主应用 toast 已是 `role=status aria-live=polite`。
- 改进：
  - `company_follow_html` 的 `.mr-follow-note` span 加 `role="status" aria-live="polite"`；
  - `product_follow_html` 的 `.mr-product-follow-note` span 加 `role="status" aria-live="polite"`；
  - 不改按钮行为/store/上限；脚本写 note.textContent 后由 live region 播报。
- 验证：
  - `tests/test_my_radar.py` **73 passed**（新增 `test_follow_notes_are_live_regions`，直接调用两个 HTML 生成函数断言属性）。
  - 本地 follow fixtures 更新属性；Chrome CDP 属性检查：company note role=status/aria-live=polite；product note role=status/aria-live=polite（2/2）。
  - 本地 follow 单页 Chrome 测试 company_follow_test / product_follow_test 均 failed=[]。
  - 生产部署待 ROLE03。
