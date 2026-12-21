# Newhost 200 款批量生产交付契约

状态机（现有等价状态映射）：`queued` → `identity_resolved` → `sources_collected` → `extracted` → `draft` → `verification_required` → `verified` → `published`；任何阶段失败进入 `failed`，保留失败原因与可重试输入。

只有 `verified` 可进入 `published`；`draft` / `verification_required` / `failed` 不得自动成为已核实旗舰。

## 每条档案提交前自动检查
1. 产品身份：必须至少有 REF / UDI-DI 之一；记录 manufacturer、family、model、PMA/K、product_code。
2. 重复型号：同批 REF、UDI-DI、slug、product_id 唯一；同系列其他型号保持在 `other_variants`，不得合并。
3. 数据字段：中文标题、英文标题、来源列表、关键参数或明确缺失原因。
4. 原始文件存在性：本地原始文件/缓存路径必须存在且可读；外部 URL 必须记录来源等级。
5. 证据覆盖：来源数量、已绑定 claim 数、missing/gap 列表。
6. 数值与单位：带数值的参数必须有单位；无单位的文本值保留原文。
7. 来源等级：A-E 或 explicit unknown；无来源不得写作已确认事实。
8. 缺失字段：逐项列 missing；不允许用空字符串伪装完成。
9. 技术推断边界：有推断的字段必须写 inference_boundary，禁止把推断写成事实。
10. 图片与型号一致性：image_model 必须等于目标 REF / 变体；不确定图片不得绑定。
11. 中文用户界面：title_zh 与用户文案含中文；内部枚举不出现在公开文案。
12. PDF 可读性：PDF 路径存在、可解析、无空白正文页、正文长度达标。
13. 关联论文及专利：记录论文 PMID/DOI 与专利号，未找到时说明未找到，不伪造。
14. 页面路由：slug 唯一且满足 `/flagship/{slug}`；已验证页面才允许进入公开目录。

## 交付物
- 批次 manifest：`schema=medradar.flagship.batch.v1`，含 200 条记录与每条状态、身份、来源、检查结果。
- 质量统计：按状态计数、已核实数量、已发布数量、失败清单（product_id + 失败检查 + 原因）。
- 工具：`tools/ops/flagship_batch_qa.py --manifest <manifest.json> --root <repo>` 校验并输出 JSON。
- 禁止：未审核 draft 自动转 published；重复旧数据制造新增；将失败写成官方没有更新。
