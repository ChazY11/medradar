# MY-RADAR-001B · 首次引导切换步骤时的焦点回退

- 背景：首次引导第 2 步点击岗位模板按钮（`data-template`）会自动进入第 3 步（企业选择）。此前 `_restorePanelFocus` 只按 data-* 查找或按 `secId` 回退；模板按钮所在 `.mr-sec` 无 id，原目标消失后不聚焦任何控件，焦点落到 document/body 或保留旧位置，键盘用户迷路。
- 改进：
  - `_restorePanelFocus` 在 `pf.attr` 目标未找到、且 `pf.secId` 无可用控件（或为空）后，追加回退：在 `#mr-panel-body` 内查找首个**可见且可聚焦**控件并 focus；
  - 原有 id / data-* 精确恢复、同 section 回退、`pf.fallback` 逻辑不变；
  - 真实用户点击模板（先 focus 后 click）→ 第 3 步后焦点落到面板内首个可见控件（实测 `INPUT#mr-co-q`）。
- 验证：
  - `tests/test_my_radar.py` **77 passed**（新增 `test_attr_fallback_focuses_first_visible_body_control`）。
  - Chrome CDP 首次引导焦点专项 **2/2 通过**：
    - 打开设置我的雷达 → 第 1 步跳过本步 → 第 2/4 步；
    - focus 第一个模板按钮并点击 → 标题第 3/4 步；activeElement 为 `INPUT#mr-co-q`、位于 `#mr-panel-body` 内、非 body、非面板关闭按钮。
  - 每日主流程 Chrome 回归 **29/29 通过**。
  - 生产部署待 ROLE03。
