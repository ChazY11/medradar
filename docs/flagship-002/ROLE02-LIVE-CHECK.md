# FLAGSHIP-002 · 生产整合探针报告（ROLE02）

- 工具: `tools/flagship_live_check.py`（只读 GET；curl 优先、urllib fallback；502/503/504/连接失败有限重试）
- 当前共 **17 项检查**（新增 `/flagship` 首页与 `audit_api_links_canonical`）。
- 最近一次实测（生产 `0f4729f9`）: **16/17 通过**，唯一失败 `audit_api_links_canonical`（生产尚未部署 #1492 的 canonical `/api/radar/*` 审计链接；部署后应转绿）。
- 生产规范端点: `/api/radar/flagship?query=...`、`/api/radar/flagship/products`、`/api/radar/flagship/audit`、`/api/radar/device?query=...`。顶层 `/api/flagship/*` 与 `/api/devices*` 被反向代理分流到旧 workbench（8787），当前 404；需要 ROLE03 将顶层路径代理到新雷达服务（8791）。
- 页面：`/flagship` 200；`/flagship/farawave-31mm` 200（冷启动曾短时 502，约 7.2s 后恢复）；`/device?query=P230030` 200 含旗舰证据区块；`/device?query=00191506043148` 303 到 FARAWAVE 档案页。
- 其他九款产品 `/flagship/<slug>` 目前 404（#1491 使渲染器可复用，尚未发布）；统一数据 API 与审计已覆盖 10/10。
