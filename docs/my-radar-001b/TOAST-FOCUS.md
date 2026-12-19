# MY-RADAR-001B · Toast 撤销/自动移除时恢复焦点到选中 tab

- 背景：操作 toast（如发现「减少此类推荐」→「撤销」）内含「撤销」按钮；此前点击撤销后 `undo(); box.remove();` 直接把当前聚焦的撤销按钮移除，activeElement 落到 body，键盘用户丢失位置；toast 4.5s 自动移除时若焦点仍在 toast 内也有同样问题。
- 改进：
  - 撤销点击：执行 `undo()` 并移除 toast 后，聚焦当前选中的 mode tab（`#mr-tabs button[aria-selected="true"]`）；
  - 超时移除：若 `box.contains(document.activeElement)`，先将焦点移到选中 tab 再移除；焦点不在 toast 时不干预；
  - 不改任何 undo 数据/渲染逻辑。
- 验证：
  - `tests/test_my_radar.py` **81 passed**（新增 `test_toast_removal_restores_tab_focus`）。
  - Chrome CDP toast 焦点专项 **2/2 通过**：
    - 预置仅 001A `clinical_validation` → 发现视图点减少：muted 写入 `['clinical_validation']`，toast 含撤销；
    - focus 撤销并点击：muted=[]、toast 移除、activeElement 为当前选中「全部情报」tab、发现 tab 恢复可见。
  - 回归：每日 29/29、001A 发现 reduce 5/5、发现 7/7 通过。
  - 生产部署待 ROLE03。
