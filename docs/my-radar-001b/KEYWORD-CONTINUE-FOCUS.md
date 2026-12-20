# MY-RADAR-001B · 关键词添加后焦点回到输入框（连续录入）

- 背景：点击「添加」或按 Enter 添加关键词后 `renderPanel()` 重建面板，`_restorePanelFocus` 按原目标（`#mr-kw-add` 按钮或输入框？实测点击按钮时焦点回到添加按钮）恢复；键盘/连续录入需要再 Tab/点击回输入框。
- 改进：添加成功路径在 `renderPanel()` 之后显式 `focus()` `#mr-kw-input`（try/catch 兜底）；重复/超上限路径保持原有提示与输入/焦点行为不变；原有面板焦点恢复逻辑不改。
- 验证：
  - `tests/test_my_radar.py` **87 passed**（新增 `test_keyword_add_refocuses_input`）。
  - Chrome CDP 关键词回焦专项 **2/2 通过**：
    - 打开设置，输入 ppg 并点击添加 → activeElement `INPUT#mr-kw-input`、chip 1、输入值为空；
    - 直接输入 pfa 并按 Enter → 添加成功（chip 2）、输入框仍为 activeElement、值为空、无溢出。
  - 回归：每日 29/29、偏好上限 UI 4/4 通过。
  - 生产部署待 ROLE03。
