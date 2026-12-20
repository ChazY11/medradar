# MY-RADAR-001B · 卡片动作存储写入失败时也提示失败

- 背景：#1810 已让 settings/temp/reset 按存储结果 toast 并在 note 显示 storageOk 警告，但卡片动作（关注企业/关注技术/收藏/不感兴趣/减少推荐）仍在写入失败时 toast 成功文案（如「已收藏本条」），与 note 警告矛盾（且当时 localStorage 未更新，刷新后丢失）。
- 改进：
  - 卡片 company/tech/bookmark 共用的 `savePrefs(prefs);renderAll();return;`：保存后若 `!storageOk` 覆盖 toast 为「浏览器无法保存设置，本次操作仅在当前页面生效」；
  - ignore：`savePrefs` 后 `!storageOk` 用失败 toast 替代「已标记/已取消不感兴趣」toast（不显示无效撤销按钮）；
  - reduce：`savePrefs` 后 `!storageOk` 用失败 toast 替代「已减少此类推荐…」toast；主按钮/计数/上限逻辑不变；成功路径 toast 与撤销行为不变；
  - 失败时仍执行 renderAll，因此 #mr-note 的存储失败警告与当前会话状态可见；成功保存后警告清除。
- 验证：
  - `tests/test_my_radar.py` **110 passed**（新增 `test_card_actions_warn_on_storage_failure`；修复旧 `test_settings_save_persists_default_view_before_writing_prefs` 的锚点——新失败文案包含「保存设置」导致旧 index 命中错误位置）。
  - Chrome CDP 卡片存储故障注入专项 **2/2 通过**（覆盖 setItem 对 STORE 抛错）：
    - 点击首行收藏：toast「浏览器无法保存设置，本次操作仅在当前页面生效」、note 含存储写入失败警告、aria-pressed=true、文本已收藏（内存状态生效）；
    - 恢复 setItem 后再次点击：toast「已取消收藏」、note 警告消失、aria-pressed=false、文本收藏。
  - 回归：每日 29/29、设置存储失败 3/3、卡片 aria 5/5 通过。
  - 生产部署待 ROLE03。
