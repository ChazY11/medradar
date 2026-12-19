# MY-RADAR-001B · 重置全部偏好：两段确认防误触

- 背景：临时筛选面板的「重置全部偏好」单击会立即清空并保存 prefs（企业/技术/关键词/收藏/忽略等全部丢失）；移动端误触风险高。
- 改进：该按钮改为两段确认：
  - 第 1 次点击：按钮文字变为「再点一次确认重置」，`resetAll.dataset.armed='1'`，**不改任何偏好/存储**；
  - 4 秒内无第二次点击：按钮恢复「重置全部偏好」并清除 armed；
  - 第 2 次点击（armed 状态）：执行原重置逻辑（defaults → onboarded=true → savePrefs → clearTemp → mode=all → default_view=all → 关闭面板 → renderAll → toast「已重置全部偏好」）。
  - 设置面板内的「恢复默认」只改草稿、需保存才生效，保持原行为不变。
- 验证：
  - `tests/test_my_radar.py` **55 passed**（新增 `test_reset_all_requires_second_click`）。
  - Chrome CDP 重置确认专项 **4/4 通过**：
    - 临时筛选面板存在重置按钮；
    - 首次点击：按钮为确认态，localStorage 中 selected_company_ids=['mindray']、selected_keywords=['ppg']、bookmarks=['bm1'] 均保持不变；
    - 等待 4.2 秒：按钮恢复「重置全部偏好」，偏好仍保持不变；
    - 再次两步点击：companies/keywords/bookmarks 全空、mode=all、面板关闭、无横向溢出。
  - 每日情报 Chrome 回归 **29/29 通过**。
  - 生产部署待 ROLE03。
