# MY-RADAR-001B · 产品关注（稳定产品 ID）

- 新增 `medradar/radar/my_radar_products.py`：内嵌 MY-RADAR-001A 的 10 个旗舰产品稳定 ID（farawave、micra_av2、triclip_g4、evoque、voluson_signature20、intellivue_mx850、evita_v800、hugo_ras、harmonic_1100、masimo_root）及中英文名/别名/company_id。
- `my_radar.py`：每条每日情报生成 `product_ids`（按产品显式别名压缩匹配，不猜产品）；payload 下发 `products`（10 个稳定 ID）。
- 每日情报 UI：
  - 关注产品使用稳定 product ID 写入 `selected_products`（旧版关键词仍按关键词匹配并保留）；
  - 设置/临时筛选增加「关注产品（稳定 ID）」多选；
  - 产品筛选：稳定产品按 `item.product_ids` 匹配，旧关键词仍按全文匹配（同维度 OR）；
  - 推荐原因显示「你关注了产品：FARAWAVE 1.0 31 mm。」等真实命中原因；chip 显示产品中文名。
- 旗舰产品页（`flagship_pages.py: product_html`）在能匹配稳定产品 ID 时注入「关注该产品」按钮与脚本：读写同一 localStorage `medradar.myradar.v1` 的 `selected_products`，设置 `default_view='my'`、`onboarded=true`，再次点击取消；明确提示仅当前浏览器保存。
- 验证：`tests/test_my_radar.py` **14 passed**；Chrome CDP 产品关注小页面（320px）关注→刷新保持→取消全部通过；每日情报完整 Chrome 验收 **29/29 通过**；本地筛选平均 0.49ms，My Radar 数据 JSON 110,476 bytes。
- 生产当时部署尚未包含本 PR；部署后需复验 `/flagship/farawave-31mm` 与每日情报产品筛选。


## 上限（follow 脚本上限）
- 详情页关注脚本遵守主应用 `MR_LIMITS`：`selected_products` 上限 50。满额时新增关注被拒并在 note 提示「关注产品已达上限 50 个，请在「我的雷达」设置中调整。」；取消关注不受上限限制。
