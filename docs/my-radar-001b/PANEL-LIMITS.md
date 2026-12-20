# MY-RADAR-001B · 设置面板 checkbox 勾选遵守 MR_LIMITS 并即时提示

- 背景：设置/引导面板的 checkbox 使用 `selectedToggle` 无上限检查；超过 MR_LIMITS（企业 200、领域 50、技术 100、001A 技术 30、产品 50、产品族 50、临时事件类型 40）时，保存时 `sanitize` 会静默截断，用户不知道哪些选择被丢弃。
- 改进（bindPanelBody onchange）：
  - 新增 `_cap(arr,lim,id,msg)`：当勾选新 id 且 `arr.length>=lim` 时，将 checkbox 还原为未选 `t.checked=false`、`toast(msg+'已达上限 '+lim+' 个')` 并返回 false（不 renderPanel，焦点留在 checkbox）；允许取消勾选与重复勾选已有 id；
  - 应用于 data-co/data-dom/data-tech/data-tech-a-id/data-product-id/data-family-id/data-event-filter 七类 checkbox；消息分别为 关注企业/关注领域/关注技术/关注 001A 技术/关注产品/关注产品族/临时事件类型；
  - 保存时 sanitize 与其它上限逻辑不变。
- 验证：
  - `tests/test_my_radar.py` **106 passed**（新增 `test_panel_checkbox_limits`）。
  - Chrome CDP 面板上限专项 **3/3 通过**（all 模式预置 50 dummy 领域 + 50 dummy 产品 + 200 dummy 企业）：
    - 勾选新领域 → toast「关注领域已达上限 50 个」、checkbox 还原未选、焦点仍在该 input；
    - 勾选新产品 → toast「关注产品已达上限 50 个」、checkbox 未选、焦点保持；
    - 勾选新企业 → toast「关注企业已达上限 200 个」、checkbox 未选、焦点保持。
  - 回归：每日 29/29、上限 UI 4/4、focus 3/3、面板焦点 keys 4/4 通过。
  - 生产部署待 ROLE03。
