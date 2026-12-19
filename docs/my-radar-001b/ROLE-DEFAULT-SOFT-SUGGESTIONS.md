# MY-RADAR-001B · 岗位模板默认技术方向软建议（001A role_default 对齐）

- 目标：对齐 001A `role_templates` 的 `default_domains/default_technologies` 与 `RELEVANCE_WEIGHTS['role_default']=5`，作为**非过滤软建议**，不改变筛选条件与计数。
- 数据：payload 新增 `role_defaults`：读取 `config/my_radar/role_templates.json`，技术默认仅保留已接入的 001A 26 技术 ID；领域默认仅保留与 001B 19 领域精确重叠的 ID（medical_software_ai/patient_monitoring/surgical_robotics/endoscopy_minimally_invasive/materials_implants）；`regulatory` 别名映射 `regulatory_affairs`；无对应旧模板不猜测。
- 前端：仅「我的情报」且用户已选择岗位模板（非 platform_default/custom）时：
  - 若条目命中模板默认且用户未明确选择对应 001A 技术/领域，相关度 +5（`REL_W.role_default=5`）；不参与 filter/count。
  - 推荐原因新增「你的岗位模板（算法工程师）默认关注技术方向：临床验证（模板建议，不代表你的关注）。」；领域同理。
  - 不展示为已关注，不写入 selected_* 偏好，不产生虚假计数。
- 验证：
  - `tests/test_my_radar.py` **38 passed**（role_defaults 目录/别名/领域合法性/UI token；REL_W 断言更新为含 role_default:5）。
  - Chrome CDP 岗位软建议专项 **3/3 通过**：真实样本 JRAS Medical 条目（clinical_validation）在选中企业偏好下，platform_default 与 algorithm_engineer 两模式下可见行数均 1（计数不变）；后一模式原因显示模板建议且非「你关注」；My 模式、390px 无溢出。
  - 每日情报 Chrome 回归 **29/29 通过**。
  - 生产部署待 ROLE03。
