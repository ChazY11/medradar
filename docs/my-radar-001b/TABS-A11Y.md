# MY-RADAR-001B · 标签页无障碍与键盘导航

- 三个标签页（我的情报 / 全部情报 / 雷达发现）保持 `role=tablist/tab`，新增 `aria-controls="daily-list"`，列表设置 `role=tabpanel` 与 `aria-label="情报列表"`。
- Roving tabindex：仅当前选中标签 `tabindex=0`，其余 `-1`；随 `renderAll()` 与选中状态同步（隐藏的雷达发现同样为 -1）。
- 键盘导航：在标签上按 `ArrowRight`/`ArrowLeft` 循环切换，`Home`/`End` 跳到首/尾可见标签；自动激活并同步 `aria-selected`、`prefs.default_view` 与焦点；隐藏的雷达发现不参与循环。
- Toast 增加 `role="status"` 与 `aria-live="polite"`，收藏/偏好提示可被读屏播报；统计区域原有 `aria-live="polite"` 保持。
- 未改动筛选/计数/schema；无外部请求。
- 验证：`tests/test_my_radar.py` **26 passed**；Chrome CDP 标签专项 **3/3 通过**（ARIA/roving tabindex、ArrowLeft→我的情报、ArrowRight→全部情报 + 焦点 + default_view 同步 + 无溢出、toast role=status）；每日情报 Chrome 回归 **29/29 通过**。
- 生产部署待 ROLE03。
