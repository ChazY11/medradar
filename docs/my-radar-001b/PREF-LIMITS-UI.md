# MY-RADAR-001B · 偏好上限即时校验（收藏/忽略/关键词）

- 背景：MR_LIMITS 上限（收藏 200、忽略 200、自定义关键词 50、关键词 60 字）此前主要在加载与保存设置时的 `sanitize()` 中裁剪；卡片「收藏」「不感兴趣」直接 `push` 后 `savePrefs`，关键词添加未即时限制，用户可短暂/持久写入超限数据（重载才被截断）。
- 改进：
  - 收藏：当 `prefs.bookmarks.length >= MR_LIMITS.bookmarks(200)` 且为新收藏时，toast「收藏已达上限 200 条」，不 push、不保存、按钮不变成已收藏；取消收藏不受限。
  - 不感兴趣：当 `prefs.ignored_event_ids.length >= 200` 且新标记时，toast「已标记不感兴趣达上限 200 条」，不 push、不隐藏；取消可照常。
  - 关键词输入：`#mr-kw-input` 增加 `maxlength="60"`；添加处理 trim 后 `slice(0,60)`；若为新增且已有 50 个，toast「自定义关键词最多 50 个」，不新增；保存前即可避免超限。
  - 不改 MR_LIMITS 数值/schema；sanitize 仍然兜底。
- 验证：
  - `tests/test_my_radar.py` **59 passed**（新增 `test_pref_limits_enforced_immediately`）。
  - Chrome CDP 上限 UI 专项 **4/4 通过**：
    - 预置 bookmarks=198 → 收藏第 1、2 条后=200；点第 3 条：toast「收藏已达上限 200 条」，长度仍 200，按钮保持「收藏」；
    - 预置 ignored=199 → 标记第 1 条=200；点第 2 条：toast「已标记不感兴趣达上限 200 条」，长度仍 200、行未隐藏；
    - 关键词输入 maxlength=60；已有 50 个时添加：toast「自定义关键词最多 50 个」，数量保持 50；
    - 49 个关键词时添加 70 字输入：保存后共 50 个，新 chip 长度 60（截断）。
  - 回归：每日主流程 29/29、偏好上限 2/2、导出导入 4/4 通过。
  - 生产部署待 ROLE03。
