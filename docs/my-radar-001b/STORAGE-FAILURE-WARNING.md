# MY-RADAR-001B · 浏览器存储写入失败的可见提示

- 背景：`savePrefs` 失败时把 `storageOk=false`、返回 false，但 `storageOk` 从未被读取；settings 保存先 toast「浏览器无法保存设置…」又被紧随其后的无条件 toast「设置已保存，我的情报已更新」覆盖；临时筛选「保存为我的关注」/「重置全部偏好」/卡片动作也不提示写入失败。用户会误以为偏好已保存，刷新后丢失。
- 改进：
  - `renderAll` 的 `#mr-note`：当 `!storageOk` 时追加「浏览器存储写入失败：本次更改仅在当前页面有效，刷新或关闭后不会保留」；一旦有成功写入（storageOk=true）后再次 renderAll 警告自动消失；
  - settings 保存：先取 `_saved=savePrefs(prefs)`，toast 根据结果显示「已保存…」或「浏览器无法保存设置，本次设置仅在当前页面生效」；
  - 临时筛选「保存为我的关注」与「重置全部偏好」同样按 savePrefs 结果 toast（失败文案「…本次操作仅在当前页面生效」），重置合并为一次保存；
  - 卡片动作/其它路径失败时通过 `#mr-note` 警告可见（其成功 toast 文案未改）。
- 验证：
  - `tests/test_my_radar.py` **108 passed**（新增 `test_storage_failure_warning_and_toasts`；更新旧 `test_reset_all_requires_second_click` 的 toast token）。
  - Chrome CDP 存储故障注入专项 **3/3 通过**（覆盖 Storage.prototype.setItem 对 STORE 抛错）：
    - 初始 note 无写入失败警告；
    - 打开设置点击保存：toast 为「浏览器无法保存设置，本次设置仅在当前页面生效」（非已保存）、note 含「浏览器存储写入失败…刷新或关闭后不会保留」、面板关闭；
    - 恢复 setItem 后点击首行收藏：toast「已收藏本条」、note 中警告消失、收藏 aria-pressed=true。
  - 回归：每日 29/29、重置确认 4/4、上限 UI 4/4、清空分区 5/5 通过。
  - 生产部署待 ROLE03。
