# FLAGSHIP-002 · 生产整合探针报告（ROLE02）

- 时间: 2026-12-19T13:07:18Z · 端点: https://medradar.icu · 耗时: 17828.98 ms
- 工具: `tools/flagship_live_check.py`（只读 GET，含 502/503/504 有限重试）

- 结果: **15/15 通过**

| 检查 | 通过 | 详情 |
|---|---|---|
| flagship_api_200 | ✅ | http=200 status=resolved |
| farawave_identity | ✅ | udi_di |
| farawave_counts | ✅ | {"specifications": 15, "sources": 29, "clinical_trials": 2, "recalls": 1} |
| maude_scopes_distinct | ✅ | [21, 28, 862, 5665] |
| research_package_merged | ✅ | docs=6 bench=9 rq=4 |
| media_index_present | ✅ | 12 |
| portfolio_conflict_recorded | ✅ | conflicts=1 |
| audit_api_200 | ✅ | http=200 count=10 |
| audit_ten_slugs | ✅ | slugs=10 |
| audit_all_research_packages | ✅ | packages=10/10 |
| audit_all_identity_resolved | ✅ |  |
| products_api_200 | ✅ | http=200 count=10 |
| radar_device_api_has_flagship | ✅ | http=200 |
| device_page_p230030_flagship_block | ✅ | http=200 bytes=58760 |
| farawave_page_200_content | ✅ | http=200 bytes=71821 |

- 顶层 API 路由: HTTP 404；Production reverse proxy may route /api/* to the legacy workbench; canonical deployed endpoints are /api/radar/flagship* and /api/radar/device.
