# FLAGSHIP-002 · 生产整合探针报告（ROLE02）

- 工具: `tools/flagship_live_check.py`（只读 GET；curl 优先、urllib fallback；502/503/504/连接失败有限重试）
- 当前共 **17 项检查**（新增 `/flagship` 首页与 `audit_api_links_canonical`）。
- 最近一次实测（生产 `0f4729f9`）: **16/17 通过**，唯一失败 `audit_api_links_canonical`（生产尚未部署 #1492 的 canonical `/api/radar/*` 审计链接；部署后应转绿）。
- 生产规范端点: `/api/radar/flagship?query=...`、`/api/radar/flagship/products`、`/api/radar/flagship/audit`、`/api/radar/device?query=...`。顶层 `/api/flagship/*` 与 `/api/devices*` 被反向代理分流到旧 workbench（8787），当前 404；需要 ROLE03 将顶层路径代理到新雷达服务（8791）。
- 页面：`/flagship` 200；`/flagship/farawave-31mm` 200（冷启动曾短时 502，约 7.2s 后恢复）；`/device?query=P230030` 200 含旗舰证据区块；`/device?query=00191506043148` 303 到 FARAWAVE 档案页。
- 其他九款产品 `/flagship/<slug>` 目前 404（#1491 使渲染器可复用，尚未发布）；统一数据 API 与审计已覆盖 10/10。

## 性能观测（2026-12-19 21:38 CST，生产 a30f2f71）

- live-check 现记录每请求耗时/尝试次数并输出 `slowest_requests`。
- 单次 17/17 通过，总耗时约 20.0s；最慢请求：`farawave_page_200_content` 5.38s、`flagship_api_200` 4.33s、`device_page_p230030_flagship_block` 2.89s、`flagship_index_200` 2.29s、`radar_device_api_has_flagship` 2.08s。
- 说明：live-check 每请求独立 curl、无 keep-alive，耗时包含网络/TLS 与服务器生成；本地服务级 15 查询合计约 30ms（2ms/查询），生产延迟主要需与部署/网络/缓存一起观察，暂不从该数据推断应用算法瓶颈。


## 2026-12-19 21:50 更新

- live-check 增至 **18 项**：新增 `audit_portfolio_images_metadata`（portfolio priority tier / publication flag / official image status 对 10/10 存在性检查）。生产 f2a68104 实测 **18/18 通过**。


## 2026-12-19 22:10 更新

- live-check 增至 **19 项**：新增 `flagship_api_etag_304`（检查 ETag、Cache-Control public 与 If-None-Match → 304）。
- 当前生产 9fa4d458 尚未部署 #1508：实测 18/19，仅该检查提示 `no ETag header (pending deployment of #1508)`；部署 #1508 后应转绿。
