# SCALE-001 五款盲测自动流水线运行（2026-12-22）

- 运行方式：`tools/scale_001_blind_pipeline.py` 调用通用只读探针 `tools/flagship_blind_probe.py`；输入为 5 个公开 FDA 510(k) 编号。
- 数据源：只读 reference DB（`/srv/medradar/reference_slim.db`）；不使用旗舰 JSON 或人工预填结论。
- 汇总：本地探针身份解析 0/5；openFDA 510(k) 身份解析 5/5；有文档 0/5；文档总数 0；启发式参数候选 0（未审核，不作发布值）；错误 0。

| 编号 | 产品 | 查询 | 本地身份 | openFDA身份 | 文档数 | 参数候选 | 错误/人工干预 |
|---|---|---|---|---|---|---|---|
| SCALE-001-022 | Mindray BeneVision N17 | K182075 | False | True | 0 | 0 | identity_not_resolved_requires_manual_query |
| SCALE-001-037 | Hamilton C6 | K201658 | False | True | 0 | 0 | identity_not_resolved_requires_manual_query |
| SCALE-001-068 | Mindray A9 | K201957 | False | True | 0 | 0 | identity_not_resolved_requires_manual_query |
| SCALE-001-104 | Philips Avalon FM30 | K111083 | False | True | 0 | 0 | identity_not_resolved_requires_manual_query |
| SCALE-001-132 | Canon Aplio i800 | K252074 | False | True | 0 | 0 | identity_not_resolved_requires_manual_query |

## 限制

- 自动参数为正则启发式，verification_status=heuristic_auto_unreviewed，需人工抽查；未解析或零文档不得当作已完成。
- UDI 宽口径候选可能混入同产品码其他品牌；必须型号精确复核。
- 该流水线只生成证据候选，不修改产品等级；等级升级需人工/独立审核。
