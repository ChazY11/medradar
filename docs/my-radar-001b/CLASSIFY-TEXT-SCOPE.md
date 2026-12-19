# MY-RADAR-001B · 事件分类文本范围对齐 001A（title/summary/source）

- 问题：001A `_text(event)` 只使用 title/title_zh/summary/raw_text/description 等事实字段（daily_adapter 不传 analysis/unknown）；001B `classify_event` 却把 `analysis`（模型分析）与 `unknown`（待查项）拼入分类文本，推测词会污染事件类型与辅助标签。
- 实例（2026-12-19 真实/生产）：
  - Valion Bio 提交 8-K 仅提示重大事项；`analysis` 中“是否牵涉…融资”使主类型被误判为 `financing`（001A financial_report）。
  - Quest 与 Apple Health 合作文章，推测性分析导致误判 `partnership`（001A other）。
  - Nyra Medical raises $77M，辅助顺序导致主类型 investment（001A financing）。
  - 生产普门科技取得注册证公告的 `analysis`“合并范围”与 `unknown`“业绩”曾产生 acquisition/financial_report 等辅助标签（#1596 另从词面收紧）。
- 修复：`classify_event` 的事实分类文本改为仅 `title + summary + source`；`analysis`/`unknown` 不再参与事件类型/标签判定。
- 保留范围：`match_domains`（领域/技术匹配）、`search_text`（搜索）、卡片展示仍保留既有字段；本次不改筛选口径、schema、计数或 UI。
- 验证：
  - `tests/test_my_radar.py` **27 passed**（新增测试：普门注册证 + analysis/unknown 含合并/融资/业绩时不产生 acquisition/financial_report/financing/investment；年度业绩预告仍 financial_report）。
  - 51 条真实样本影子对比：主类型差异 **20 → 18**；剩余 18 条为 trial 默认口径 10、early alert 2、clinical 覆盖指南 1、Grail 1、Valion 8-K 1、其余顺序差异 3。
  - 生产部署待 ROLE03。
