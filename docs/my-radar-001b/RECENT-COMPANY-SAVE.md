# MY-RADAR-001B · 设置保存/引导完成时更新最近选择企业

- 背景：`recent_company_ids` 之前只在卡片「关注企业」、设置内「保存为我的关注」与导入时更新；用户在设置面板手动勾选企业并「保存设置」，或在首次引导完成时选择企业，都不会进入最近选择列表。
- 改进：
  - 设置面板「保存设置」：`prefs.recent_company_ids = uniq(panel.draft.selected_company_ids.concat(prefs.recent_company_ids||[])).slice(0,12)`；最近选中的企业排在最前（去重、最多 12）。
  - 首次引导第 4 步「完成设置」：同样在 sanitize 后合并 `panel.draft.selected_company_ids` 到 recent（去重、最多 12）。
  - 不改 schema；不改变已选企业/关注结果；仅让「最近选择」企业 chips 更符合用户实际操作。
- 验证：
  - `tests/test_my_radar.py` **50 passed**：新增 `test_recent_companies_updated_on_setting_and_onboarding_save`。
  - Chrome CDP 最近保存专项 **2/2 通过**：
    - 预置 recent=['philips']，打开设置勾选 mindray 并保存 → prefs.recent_company_ids=['mindray','philips']、selected_company_ids=['mindray']；
    - 重新打开设置 → 最近选择 chips 顺序为 mindray、philips。
  - 原最近企业专项 **4/4**、每日 Chrome 回归 **29/29** 通过。
  - 生产部署待 ROLE03。
