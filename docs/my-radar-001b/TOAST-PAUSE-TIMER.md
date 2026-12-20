# MY-RADAR-001B · Toast 自动消失计时在聚焦/悬停时暂停

- 背景：操作 toast 含「撤销」按钮，此前 4.5 秒固定 `setTimeout` 自动移除；即使键盘用户已把焦点移入「撤销」按钮或鼠标悬停，toast 仍会被计时器移除（计时不可控，WCAG 2.2.1 风险；4.5s 内无法及时操作）。前一轮 #1747 只在移除时把焦点移回选中 tab，并未保住可操作时间。
- 改进（toast 函数）：
  - 抽 `_removeToast` 函数：到点时若 `box.contains(document.activeElement)`（焦点仍在 toast 内）→ 不删除，改为 1.5s 后重查，直到焦点离开；
  - `focusin` / `mouseenter`：清除当前计时器，暂停自动消失；
  - `focusout`：若 toast 仍在且焦点不在 toast 内，重启 4.5s 计时；
  - `mouseleave`：若 toast 仍在且焦点不在 toast 内，重启 4.5s 计时；
  - 点击「撤销」逻辑不变（执行 undo、移除 toast、焦点移到选中 tab）。
- 验证：
  - `tests/test_my_radar.py` **88 passed**（新增 `test_toast_timer_pauses_on_focus_or_hover`；同步更新旧 `test_toast_removal_restores_tab_focus` token）。
  - Chrome CDP toast 计时专项 **2/2 通过**：
    - 仅选 001A clinical_validation → 发现点减少：toast 含撤销；programmatic focus 撤销按钮 → 等待 5.2s 后 toast 仍存在、撤销按钮仍在、activeElement 仍为该按钮（旧实现会在 4.5s 消失）；
    - 再 focus 并点击撤销：muted=[]、toast 移除、activeElement=选中 tab、非 body。
  - 回归：toast 撤销焦点专项 2/2、每日 29/29 通过。
  - 生产部署待 ROLE03。
