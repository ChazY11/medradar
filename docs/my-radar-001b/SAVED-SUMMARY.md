# MY-RADAR-001B · 我的情报「已保存关注」摘要与去设置入口

- 背景：我的情报顶部此前只显示临时筛选 chips；用户长期保存在 prefs 的关注维度（企业/产品/产品族/技术方向/001A技术/关键词/重点事件/重要性规则）没有摘要，需要打开设置才能确认当前关注；跳过首次引导且无保存偏好时也不明显。
- 新增 `#mr-saved-summary`（仅在 ui.mode==='my' 显示，其余模式 hidden）：
  - 有保存偏好（hasSavedPrefs）：显示「已保存关注：企业 N · 产品/型号 N · 产品族 N · 技术方向 N（domains+technologies）· 001A技术 N · 关键词 N · 重点事件 N · 重要性规则 N」；非 platform_default 岗位模板追加「岗位模板 算法工程师（仅参考）」。
  - 没有保存偏好：显示「尚未保存关注条件；当前“我的情报”显示全部情报。」（如有岗位模板则注明仅参考），提供「去设置」按钮。
  - 有保存偏好时提供「修改关注」按钮，点击 openPanel('settings')。
  - 只读展示，不改变筛选/计数或任何偏好；全部/雷达发现模式隐藏。
- 验证：
  - `tests/test_my_radar.py` **51 passed**（新增 `test_saved_preferences_summary`）。
  - Chrome CDP 摘要专项 **5/5 通过**：
    - 全部模式 summary hidden；
    - 无保存偏好的我的情报：提示「尚未保存关注条件；当前“我的情报”显示全部情报。」+ 去设置，点击打开设置面板；
    - 保存偏好示例（mindray、patient_monitoring、001A clinical_validation、product_recall、algorithm_engineer）刷新后：摘要显示「已保存关注：企业 1 · 技术方向 1 · 001A技术 1 · 重点事件 1 · 岗位模板 算法工程师（仅参考）」+ 修改关注，mode=my，无溢出；点击修改关注打开设置；
  - 每日情报 Chrome 回归 **29/29 通过**。
  - 生产部署待 ROLE03。
