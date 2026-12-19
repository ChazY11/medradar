# MY-RADAR-001B · 偏好导出 / 导入（手动跨浏览器迁移）

- 设置面板新增「备份与跨浏览器迁移（可选）」区：生成偏好 JSON 文本（导出设置）与从粘贴文本导入（导入设置）；导入后仍需点击「保存设置」才生效。
- 用于微信内置浏览器与系统浏览器存储相互独立时的**手动迁移**；不提供/不承诺云同步，不上传任何偏好，不写 URL、不调用第三方；界面明确提示备份文本包含关注偏好、请勿公开分享。
- 导出内容为当前设置草稿的完整偏好 schema（selected_company_ids/selected_products/selected_domains/selected_technologies/selected_keywords/selected_event_types/priority_rules/role_template/default_view/sort_preference 等）。
- 导入通过 `sanitize()` 校验并清理未知字段/事件 ID；非法 JSON 或格式错误显示「备份文本格式不正确，未修改当前设置」，不破坏现有偏好。
- 导入后保存会按偏好更新默认视图/排序（如 default_view=my、sort_preference=latest），刷新后保持。
- 验证：`tests/test_my_radar.py` **18 passed**（最新 main 测试含 Yuwell）；Chrome CDP 导出/导入专项 **4/4 通过**（导出 JSON、导入保存+刷新保持、非法 JSON 安全、390px 无溢出）；每日情报 Chrome 回归 **29/29 通过**。
- 生产尚未包含本 PR，待部署后复验。
