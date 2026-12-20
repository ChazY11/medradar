# MY-RADAR-001B · Toast focusout 在鼠标悬停时不重启自动移除计时

- 背景：#1773 引入 toast 自动消失暂停：focusin/mouseenter 清除计时，focusout/mouseleave 在焦点不在 toast 内时重启 4.5s。但 `focusout` 未检查悬停状态：用户鼠标悬停在 toast 上、焦点从「撤销」移到别处（blur）时，focusout 会重启计时，即使仍在 hover 也会 4.5s 后移除。
- 修复：`focusout` 重启条件增加 `&&!box.matches(':hover')`；鼠标离开（mouseleave）路径保持原逻辑（焦点不在 toast 内才重启）；focusin/mouseenter 清除计时与 `_removeToast` 焦点重排守卫不变。
- 验证：
  - `tests/test_my_radar.py` **101 passed**（新增 `test_toast_focusout_does_not_restart_while_hovered`；同步更新旧 `test_toast_timer_pauses_on_focus_or_hover` focusout token）。
  - Chrome CDP toast 悬停专项 **3/3 通过**：
    - 仅选 001A clinical_validation → 发现减少生成 toast（rect x195 y789 w195 h73）；CDP Input.dispatchMouseEvent mouseMoved 到中心后 `:hover=true`；
    - focus 撤销再 blur（activeElement=body），等待 5.2s → toast 仍存在（悬停保护生效）；
    - 鼠标移到 (4,4) 后等待 5s → toast 被移除（悬停结束后计时恢复）。
  - 回归：toast 计时暂停 2/2、toast 撤销焦点 2/2、toast 替换焦点 2/2、每日 29/29 通过。
  - 生产部署待 ROLE03。
