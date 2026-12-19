# MY-RADAR-001B · 企业详情页「关注企业」

- 企业详情页 `/company?q=...`（以及 `/company?duns=...` 解析出的法人页）新增「关注企业」按钮；复用 MY-RADAR 的稳定企业 ID 与别名目录（如 Philips Medical Systems Nederland → philips；Shenzhen Mindray … → mindray；未知法人使用 `duns:<labeler_duns>` 稳定 ID）。
- 点击按钮直接读写与每日情报相同的 localStorage `medradar.myradar.v1`：更新 `selected_company_ids`、`recent_company_ids`、`default_view='my'`、`onboarded=true`；再次点击取消关注。按钮显示“关注企业 / 已关注（点击取消）”，并带 aria-pressed。
- 提供「去『我的雷达』查看 →」进入 `/daily`；明确提示仅保存在当前浏览器、暂不跨设备同步、不上传关注信息。
- 无外部请求、无新 schema、未改企业页现有查询/统计逻辑；脚本通过 `layout(..., scripts=...)` 注入，仅企业页加载。
- 验证：`tests/test_my_radar.py` 12 passed；真实 Chrome CDP 小页面验收（320px）：关注→写入 philips/default_view=my/onboarded、刷新后保持、再次点击取消、无横向溢出；全部通过。


## 上限（follow 脚本上限）
- 详情页关注脚本遵守主应用 `MR_LIMITS`：`selected_company_ids` 上限 200。满额时新增关注被拒并在按钮下方 note 提示「关注企业已达上限 200 家，请在「我的雷达」设置中调整。」；取消关注不受上限限制。
