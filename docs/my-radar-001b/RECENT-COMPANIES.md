# MY-RADAR-001B · 设置面板「最近选择」企业快捷 chips

- 背景：`prefs.recent_company_ids` 已由卡片「关注企业」与「保存为我的关注」维护（最多 12/20 限制），并用于企业列表排序；但设置面板没有显式的最近选择快捷入口。
- 改进：企业选择区（`panelSectionCompanies`，用于设置与临时企业筛选）在企业搜索框上方新增 `#mr-co-recent`：
  - 只展示 `prefs.recent_company_ids` 中仍存在 `COMPANIES` 目录的有效 ID（无效/历史未知 ID 自动忽略）。
  - 每个最近企业为按钮 `data-recent-co`，当前已选时带 `mr-on` 高亮；点击切换选中（同步 selected_company_ids 与 chips/checkbox 并重渲染）。
  - 不新增偏好字段/schema；最近选择由关注企业/保存为我的关注维护，保存设置不会清空。
- 验证：
  - `tests/test_my_radar.py` **45 passed**（新增 mr-co-recent/data-recent-co/最近选择/点击 token 测试）。
  - Chrome CDP 最近选择专项 **4/4 通过**：
    - recent=['bogus-id','mindray','philips'] →仅显示 mindray/philips 两个 chips（labels 迈瑞医疗（Mindray）/飞利浦（Philips）），无溢出；
    - 点击 mindray chip → 对应 checkbox checked、chip 高亮 mr-on、已选 chips 含迈瑞；
    - 保存设置 → prefs.selected_company_ids=['mindray']、My 模式（当前日报无迈瑞条目时 rows=0 属真实数据，不伪造）；
    - 刷新再开设置 → 仍显示 2 个最近选择 chips。
  - 每日情报 Chrome 回归 **29/29 通过**。
  - 生产部署待 ROLE03。
