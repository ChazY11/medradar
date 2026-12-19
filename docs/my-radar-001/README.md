# MY-RADAR-001A 产业情报与推荐逻辑专项

> 负责人：产业深度 Agent。状态：首版纯逻辑/数据契约/真实样本评估已完成，待 ROLE 02 接入用户设置与前端；未部署生产。

- [现有系统基线调查](BASELINE.md)
- [数据契约 v1](DATA-CONTRACT-v1.md)
- [真实样本评估（7 天 / 15 个有效日期）](EVALUATION.md)
- [30 天窗口扩展评估](EVALUATION-30D.md)
- [100 条真实事件人工审计](AUDIT-100.md)
- [生产 daily JSON 实际字段评估](EVALUATION-PRODUCTION-JSON.md)
- [001A↔001B 已上线页面对齐](CONTRACT-ALIGNMENT-001B.md)
- [生产 /daily 只读验证（2026-12-20）](PRODUCTION-VERIFY.md)
- [001A/001B 真实数据影子对比](SHADOW-COMPARE-001B.md)
- [ROLE 02 / ROLE 03 交接](ROLE02-HANDOFF.md)

## 新增能力（第 18 轮）

- `profile.py`：profile 校验、岗位默认值/建议、显式覆盖合并；拼写错误 fail-closed。
- 复用现有 `product_families.json` / `product_catalog_zh.json`：结构化 `product_codes` 解析为产品家族与中文品类。
- 17 项单元测试全部通过。

## 第 19 轮新增

- `daily_adapter.py`：直接桥接现有 daily item → 标准事件 / `build_daily_feed`。
- profile 新增 `product_family_ids`，支持按现有产品家族（如 mon_patient 患者监护）匹配带 product_codes 的事件。
- 19 项测试通过。

## 第 20 轮新增

- `ProfileStore`：独立 SQLite 的 profile 保存/读取/更新/删除/审计参考实现，强制 profile 校验与 revision 冲突保护。
- 20 项测试通过。

## 第 21 轮新增

- `MyRadarService`：ProfileStore → daily adapter → PersonalizationEngine.feed 端到端服务层，含 preview/feed/frontend_view。
- 22 项测试通过。

## 第 22 轮新增

- 生产 daily JSON 对齐：优先 `company` 字段，透传 `product_code`/`sources`/`analysis`/`unknown`/`entity_context`/`product_code_context`/`repeat_of`/`source_kind`。
- 24 项测试通过。

## 001B 企业目录已扩充（第 27 轮）

- 001B 服务端 `COMPANY_CATALOG` 在保留原 21 个 ID 的基础上追加 88 家，达到 109 家；生产样本 curated 企业覆盖 10.29% → 47.43%。
- 新增 `medradar/radar/my_radar_companies.py` 与回归测试；001B 测试 7 项、001A 测试 26 项全部通过。

## 001B 技术域已扩充（第 28 轮）

- 001B `TECH_DOMAINS` 由 11 增至 19（新增 8 域/25 子技术）；生产 622 行样本 domain_any 35.53% → 46.62%，tech_any 5.47% → 18.33%；001B 测试 8 项、001A 测试 26 项全部通过。

## 第 29 轮新增

- 新增 8 域生产样本命中抽检；001B canonical 31 类事件经 #1546 修结果误标，本轮再修 status_change 优先于 started；真实 622 行 `clinical_trial_results` 10、`clinical_trial_started` 111、`clinical_trial_status_change` 2。
- 001B 测试 12 项、001A 26 项全部通过。

## 第 30 轮新增

- 001A↔001B 兼容层支持最新 001B：109 企业、19 技术域、31 canonical 事件、20 模板；兼容旧 17 类/6 模板 prefs，并新增 canonical prefs 双向测试（001A 27 项测试通过）。

## 第 31 轮新增

- profile 支持 `ignored_event_ids` 单条忽略；全局安全提示独立，不被个人忽略隐藏；001B 双向兼容；001A 测试 28 项通过。

## 第 33 轮新增

- 生产 CDP E2E：设置面板/保存/localStorage/刷新恢复/Discovery 全部验证；发现并修复 `default_view` 写入顺序导致刷新回退“全部”的 bug；001B 测试 13 项通过。

## 第 34 轮新增

- 001A 区分中国 NMPA 注册证获批（regulatory_clearance_other）与变更/延续（regulatory_change_other）；生产唯一事件 clearance_other 3→11、change_other 24→16；001A 测试 29 项通过。

## 第 35 轮新增

- 100 条真实事件审计 v2：修复 8 类误匹配；001A 测试 30 项、001B 测试 16 项通过；详见 `AUDIT-100-v2.md`。

## 第 36 轮新增

- 生产部署后 E2E 复测通过：default_view 修复生效，刷新默认进入“我的情报”；偏好保留，发现 3 条，全部 50 条。
- 001B 企业目录同步 `yuwell`（鱼跃医疗）；001B 测试 17 项通过。

## 第 37 轮新增

- 001A 安全通道纳入高重要性 `adverse_event_signal` 且独立于个人过滤/not_interested；新增测试；001A 测试 31 项通过。
- 记录 001A 高严重度安全通道（19 唯一事件）与 001B 全量安全提醒（112 行）的口径差异。

## 第 38 轮新增

- 001B payload 增加 `product_codes / product_family_ids / product_family_matches`；生产 622 行中 164 行带产品码、163 行解析到产品家族；001B 测试 19 项通过；UI 暂未消费。

## 第 39 轮新增

- 修复企业多别名“首命中锁定”导致繁简企业名被误判 mentioned_only 的问题；企业直接命中原 29.30%（唯一）/45.82%（行级）→ **31.64% / 51.45%**；001A 测试 32 项通过。

## 第 40 轮新增

- 结构化 company_names 参与别名匹配，并补 B.Braun 变体别名；企业直接命中 33.98%（唯一）/53.22%（行级）；001A 测试 33 项、001B 测试 22 项通过。

## 第 41 轮新增

- 补齐 44 家生产高频商业企业（Senseonics、Brainlab、Coloplast、凯普生物、九州通等）；001A canonical 154、001B curated 154；企业直接命中 51.17%（唯一）/62.22%（行级）；001A 测试 34、001B 测试 23 通过。

## 第 42 轮新增

- 001B 同步 NMPA 注册证获批/变更分类；生产 622 行 clearance_other 48→42、change_other 36→42；001B 测试 25 项、001A 测试 34 项通过。

## 第 43 轮新增

- 生产已部署：162 企业（154 curated + 8 daily）、19 域、31 事件、20 模板；产品家族 UI 已呈现 `产品码：HAW · 产品族：神经调控与神经外科`；当日 16 条带产品码、1 条未细分。

## 第 44 轮新增

- 通过 `/daily/2026-12-10` payload 确认生产 NMPA 修复生效：延续注册→regulatory_change_other；取得注册证→regulatory_clearance_other；历史页企业 165=154 curated+11 daily。

## 第 45 轮新增

- 收紧 001B 并购/财务辅助标签，消除普门科技注册证条目的 acquisition/financial_report 误标签；001B 测试 27 项通过。

## 当前企业覆盖

- 001A curated 121 家 + 自动合并 `config/companies_device.json`（51 家）后共 **154 家 canonical 企业**；001B 目录已同步 154 家 curated；生产已验证 154 curated + 8 daily = 162 家。


## 快速验证

```bash
PYTHONPATH=. python -m pytest -q tests/test_my_radar_personalization.py
PYTHONPATH=. python tools/my_radar_evaluate.py <daily-7d.json>
```

