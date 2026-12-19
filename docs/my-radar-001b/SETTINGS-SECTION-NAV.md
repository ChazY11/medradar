# MY-RADAR-001B · 设置面板分区快捷导航

- 设置面板较长（产品/产品族、19 领域+41 子技术+26 个 001A 技术+关键词、154+ 企业、31 事件+20 模板、备份），移动端滚动定位成本高。
- 新增顶部 sticky 分区导航 `#mr-sec-nav`：产品 / 技术 / 企业 / 事件 / 备份 五个按钮（`data-sec-nav`，`aria-controls` 指向对应分区）。
- 点击调用 `scrollSettingsSection(key)`：按分区与 `#mr-panel-body` 的 `getBoundingClientRect()` 差值直接设置 `scrollTop`（复用推荐原因定位的精确滚动），分区顶部对齐面板视口；不依赖不可靠的 scrollIntoView。
- 样式：`.mr-sec-nav` 在面板内 `position:sticky; top:0;` 白色背景，按钮换行不溢出；不改筛选/计数/偏好/schema。
- 验证：
  - `tests/test_my_radar.py` **42 passed**（新增导航按钮/函数/点击绑定/CSS token 断言）。
  - Chrome CDP 设置导航专项 **6/6 通过**：5 个按钮齐全；企业 scrollTop 4749、备份 7231、产品 69、技术 838、事件 5389 均可见；390px 无横向溢出。
  - 每日情报 Chrome 回归 **29/29 通过**。
  - 生产部署待 ROLE03。
