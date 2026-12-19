# MY-RADAR-001B · 已保存关注摘要：维度可点击直达设置分区

- 背景：#1656 的 `#mr-saved-summary` 仅文本展示各维度计数 + 「修改关注」按钮；用户想调整某个维度仍需打开设置后再找。
- 改进：摘要中每个非零维度改为按钮（`data-summary-sec`），点击调用 `openPanel('settings', sec)` 复用 `scrollSettingsSection` 精确定位：
  - 企业 N → companies | 产品/型号 N、产品族 N → products
  - 技术方向 N（domains+technologies）、001A技术 N、关键词 N → domains
  - 重点事件 N、重要性规则 N、岗位模板 X（仅参考）→ events
  - 「修改关注」保留（默认打开设置）；未保存状态仍显示「去设置」。
- 不改筛选/计数/schema；与原摘要语义一致，仅增强可操作性。
- 验证：
  - `tests/test_my_radar.py` **52 passed**（新增 `test_saved_summary_clickable_sections`）。
  - Chrome CDP 摘要点击专项 **5/5 通过**：
    - 9 个维度按钮分区均正确：企业→companies；产品/型号、产品族→products；技术方向、001A技术、关键词→domains；重点事件、重要性规则、岗位模板→events；
    - 点击 企业/产品族/技术方向/重点事件 → 设置面板打开并分别滚动到 `mr-sec-companies`（scrollTop 4806）、`mr-sec-products`（69）、`mr-sec-domains`（867）、`mr-sec-events`（5588），目标分区在面板视口内；无溢出；
  - 原摘要专项 **5/5**（全部隐藏、未保存提示+去设置、保存计数+修改关注）通过；每日 Chrome 回归 **29/29** 通过。
  - 生产部署待 ROLE03。
