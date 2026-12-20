# 旗舰相关潜在闲置模块状态调查（2026-12-20）

范围：Founder 列出的 9 个模块；依据 main 代码引用、生产服务器 `/srv/medradar` 的 systemd/进程/CLI 可执行性、单元测试与模块文档。静态未识别不等于废弃，本调查不删除任何模块。

| 模块 | 结论 | 证据 / 实际入口 | 备注 |
|---|---|---|---|
| `medradar.nmpa` | 独立 CLI + 采集适配器 | `medradar/__main__.py` 的 collect 源与默认 sources 包含 nmpa；`config/sources.json`；`tests/test_nmpa.py` | NMPA 官网返回 WAF（412/202），仅支持用户 CSV 或演示种子；非公开 Web 路由，不伪造中国注册数据 |
| `medradar.mcp_server` | 独立 CLI / 外部 AI 接入能力（可运行） | `python -m medradar.mcp_server --radar-dir /srv/medradar/data/radar`；生产帮助命令实测可执行；只读 stdio JSON-RPC | 暴露 `radar_digest`、`radar_search`、`radar_record`、`radar_company`、`radar_sources` 五个只读工具；每次只读打开 ledger，无网络；非常驻服务，需 MCP 客户端启动 |
| `medradar.intelligence.events.cn_media` | 独立工具 / 研究原型 | `tools/ops/scan_hkex.py`、`tests/test_cn_media_*.py` | 中文行业媒体线索采集（器械之家等），线索级置信度；不进入当前公网页面主路径 |
| `medradar.intelligence.events.fda_rss` | 库组件（live 采集路径） | `medradar/live.py::poll_fda_rss` 与 `medradar-live` 测试；FDA RSS 条目采集 | 解决 openFDA 批量接口滞后；非独立 Web 路由，作为事件发现源库函数使用 |
| `medradar.radar.premarket_bridge` | 研究原型 / 尚未接入生产主路径 | 仅测试 `tests/test_radar_intel_sources.py` 引用；模块文档说明 510(k)→UDI→MAUDE 等值连接思路 | 有真实设计，但当前未发现主服务调用；需要后续参考库构建接线与端到端验证 |
| `medradar.radar.gudid` | 生产运行中（参考库/UDI 查询） | `medradar/radar/reference.py`、`flagship_pages.py`、`pages.py`、`tests/test_udi_di_link.py`、`tools/probes/audit-modules.py` | UDI/GUDID 参考库同步与查询；用于身份/型号/UDI 归一化，是关键基础能力 |
| `medradar.radar.page_cache` | 测试专用 / 已抽取未接入 router | 仅 `tests/test_page_cache_objects.py`、`tests/test_radar_intel_sources.py` 引用；模块文档明确“先建、先测，下一轮才接进 router” | PageCache/FingerprintCache 独立可测；当前页面路由未发现直接 import；接入前需基准测量与失效语义验证 |
| `medradar.tkg` | 库组件 + 独立 CLI | `python -m medradar.tkg`（demo/import/export/bench）；`radar/api.py`、`radar/graph.py`、`view_job.py`、`research_agent.py`、`forecast_registry.py`、`tools/site/build_site.py` | 时序知识图谱离线 CLI 与图查询/导出能力；API/页面/预测引用存在，属于可复用能力，不是废弃模块 |
| `medradar.product.review` | 内部审核 CLI / 服务组件 | `python -m medradar.product.review`（`__main__.py`）；`data_pipeline/pipeline.py`、`product/identity.py`、`tests/product/test_review*.py` | 产品身份/审核权威组件；非公网独立路由，不应删除 |

## MCP 能力结论

- 已有成熟可运行实现：`medradar/mcp_server.py`，无需另写第三套 MCP。
- 启动方式：`cd /srv/medradar/radar/app && /srv/medradar/radar-venv/bin/python -m medradar.mcp_server --radar-dir /srv/medradar/data/radar`。
- 协议：stdio JSON-RPC MCP；`initialize`、`tools/list`、`tools/call`；只读 ledger，无网络。
- 工具：`radar_digest`、`radar_search`、`radar_record`、`radar_company`、`radar_sources`。
- 接入路径：任何支持 stdio MCP 的研发 AI 客户端配置 command/args 即可；生产上未确认常驻 MCP 进程，属于按客户端按需启动。

## 不删除原则

- 静态分析未识别不代表废弃；本次仅分类，不删除代码。
- `page_cache` / `premarket_bridge` / `cn_media` 等需要后续接入验证；`gudid` / `tkg` / `product.review` / `fda_rss` 已有生产或库路径引用，不能按闲置处理。
