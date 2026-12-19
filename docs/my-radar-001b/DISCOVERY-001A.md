# MY-RADAR-001B · 001A 技术接入雷达发现（入口/OR 匹配/原因/权重）

- 发现真实缺口：
  1. `hasDiscovery()` 未计入 `selected_technologies_001a`：只关注 001A 技术的用户，雷达发现 tab 隐藏；
  2. `matchesBase('discovery')` 的候选 OR 未包含 001A 技术（`technology_ids_001a`）；
  3. `matchesEff` 在发现模式对保存的 `domains/tech/techA` 逐个 AND：用户同时关注领域与子技术/001A 时，结果被错误交集过滤，而发现基集本意是“任一匹配”；
  4. 发现原因只列领域/子技术，不列 001A 技术；发现相关度权重没有 001A。
- 修复：
  - `hasDiscovery()` 加入 `(prefs.selected_technologies_001a||[]).length`；
  - 发现基集 OR：`domain_ids`（activeSavedDomains）∪ `tech_ids`（activeSavedTechs）∪ `technology_ids_001a`（selected_technologies_001a）∪ keyword；企业未关注条件不变；
  - `matchesEff`：发现模式下，若对应 `temp.domains/tech/techA` 为空，则不再把保存的种子维度重复作为 AND 过滤；显式临时筛选仍 AND；
  - 发现原因：命中的 001A 技术以「001A技术 X」并入「与你关注的技术方向匹配：…；该企业尚未被你关注。」；
  - `REL_W` 新增 `discovery_tech_a:10`，发现相关度对命中的 001A 技术加分（与 discovery_tech 同权）。
- 验证：
  - `tests/test_my_radar.py` **56 passed**：更新 REL_W 精确串断言；新增 `test_discovery_integrates_001a_technologies`。
  - Chrome CDP 001A 发现专项 **2/2 通过**（2026-12-19 真实数据）：
    - 仅关注 001A 技术 `clinical_validation`：发现 tab 可见；命中 1 条=payload 中具备该技术的条目；原因「为什么与你有关？与你关注的技术方向匹配：001A技术 临床验证；该企业尚未被你关注。」；无溢出；
    - 同时关注领域 `cardiovascular` + 001A `clinical_validation`：发现 rows=10=并集（tech 1、domain 10；若误用 AND 交集只会 1 条）；无溢出。
  - 原雷达发现 Chrome 回归 **7/7 通过**；每日主流程 **29/29 通过**。
  - 生产部署待 ROLE03。
