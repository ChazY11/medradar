# MY-RADAR-001B · 被移除控件的焦点回退到同 section

- 背景：#1676 焦点保持通过 id / data-* 恢复；但当用户点击会消失的控件（关键词 chip ×、清空已选按钮、移除产品关键词等）时，`_restorePanelFocus` 找不到原目标，且没有回退焦点，键盘用户 activeElement 落到 body、丢失当前位置（滚动可能跳顶）。
- 改进：
  - `_capturePanelFocus` 在记录 data-* 定位信息时同时记录最近 `.mr-sec` 的 `secId`（如存在）；
  - `_restorePanelFocus` 在原目标未找到且 `secId` 存在时，在该 section 内查找首个**可见且可聚焦**控件（`offsetWidth||offsetHeight`）并 focus；找不到才走原 fallback 逻辑。
  - id 焦点、checkbox、搜索框、footer 按钮等原有保持逻辑不变。
- 验证：
  - `tests/test_my_radar.py` **76 passed**（新增 `test_removed_control_focus_falls_back_to_section`；同步更新 `test_panel_focus_restored_after_render` 的 secId token）。
  - Chrome CDP 移除控件焦点专项 **2/2 通过**：
    - 预置关键词 ppg/pfa/abc + 001A clinical_validation；设置面板滚到关键词区，点击 ppg 的 ×（按钮消失）后：activeElement 为 `INPUT#mr-kw-input`、位于 `#mr-sec-keywords`、scrollTop 保持 4265、剩余 chip 2 个；
    - 滚动到清空技术区按钮并点击（按钮消失、关键词与 001A 清空）：activeElement 为 `#mr-sec-tech-a` 首个可见复选框、同 section、scrollTop 从 4333→3518（非跳顶）、001A 复现 26 项、无溢出。
  - 每日主流程 Chrome 回归 **29/29 通过**。
  - 生产部署待 ROLE03。
