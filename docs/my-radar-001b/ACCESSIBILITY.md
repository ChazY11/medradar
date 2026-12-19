# MY-RADAR-001B · 无障碍与触控目标

- 设置面板打开时自动聚焦「关闭」按钮（30ms 后），键盘用户可立即使用；Esc 关闭保持不变。
- 增加 Tab 焦点循环：在面板首/尾可聚焦元素间循环，避免焦点跑出模态对话框（仍可用 Shift+Tab 反向循环）。
- 关闭面板后将焦点归还触发打开的元素；若打开时 activeElement 为 body（程序化触发等），回退聚焦「我的关注 / 重要性设置」按钮。
- 移动端（≤768px）将可由标签移除按钮（×）与推荐原因按钮触控高度提升到 44px：`.mr-tagchip`/`.mr-tagchip button`/`.mr-reason` 至少 44px。
- 验证：`tests/test_my_radar.py` **20 passed**；Chrome CDP 无障碍专项 **4/4 通过**（打开聚焦关闭、Tab 焦点循环、关闭后焦点归还、chip 移除 44×44）；每日情报 Chrome 回归 **29/29 通过**。
- 生产有待 ROLE03 部署本 PR；未实测真机 Safari/微信。
