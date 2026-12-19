# MY-RADAR-001B · 产品族元数据 UI 接入

- 数据层：在 `build_payload` 已解析的 `product_codes / product_family_ids / product_family_matches` 基础上，将产品码与产品族中文/英文名、目录名、类别追加进 `search_text`（小写规范化），使现有搜索可直接按产品码/产品族查找。
- 卡片 UI：每条带有产品码的日报卡片显示 `产品码：… · 产品族：…`（最多 3 个码、2 个产品族；未解析族时诚实显示「产品族未细分（仅产品码）」）；无产品码的条目不显示占位。
- 推荐原因：当用户关注/本次筛选了 10 个旗舰产品之一且条目命中的产品族已解析时，原因显示「你关注了产品：XXX（关联产品族：患者监护…）。」；未解析不编造。
- 不修改 schema、不新增偏好字段、不引入外部请求；使用现有 `config/product_families.json` + `config/product_catalog_zh.json`。
- 验证：`tests/test_my_radar.py` **23 passed**（含 DRS→mon_patient 与 search_text 断言、UI token 断言）；Chrome CDP 产品族专项 **2/2 通过**（真实日报条目显示 产品码 HAW · 产品族 神经调控与神经外科；搜索 haw 命中 1 条与预期一致、390px 无溢出）；每日情报 Chrome 回归 **29/29 通过**。
- 生产部署待 ROLE03；生产中数据来自 001A 真实 `product_code`，无码条目保持为空。
