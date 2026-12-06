# 分支准入裁决（leader 决策记录）

**规则**：分支进主库不是"能不能合"，是"值不值得让 400 轮之后的人读到它"。三条硬门槛，缺一条就打回：

1. **不碰生产代码的旧基线**：`medradar/`、`tools/ops/`、`deploy/` 的改动，必须基于当前 main 重做并跑通全量测试。落后 1200 个提交的旧代码合进来等于回滚。
2. **数据文件要有许可分类**：`json/jsonl/csv/sqlite` 新增会被 `check_licence` 拦下，自动登记会标 `unclassified/RED`——那等于给仓库埋一堆来源不明的数据。要么逐条分类，要么不带。
3. **历史数字必须标日期**：文档里的测试数、行数、哈希、耗时是**当时**的实测值。不标日期就合进来，下一个人会把它当现状（本仓库已经因为"旧数字被当成现状"踩过）。

## 裁决（2026-12-07，main `9d05c56f`）

| 分支 | 改动 | 裁决 | 理由 |
| --- | --- | --- | --- |
| `refoundation/phase2-acceptance` | 5 md（纯新增） | **合入**（已加历史横幅） | 阶段验收记录，有出处、可追溯；补日期后无害 |
| `docs/grand-question-001-agent-kk-opinion` | 2 md | **已吸收**（PR #243） | 内容已进 main，分支可删 |
| `docs/community-files-001` | 4 新 + 5 改 | **取新增，弃改写** | 新增的 `CODE_OF_CONDUCT/SECURITY/DATA_NOTICE` 有用；但它同时删 LICENSE 的数据声明、把测试徽章改回旧数字 |
| `maintenance/repository-consolidation` | 3 新 md + 改 README×2 + 改 test | **打回** | 改 README（旧数字）与改 `tests/test_release.py`——后者是"让测试适应文档"的方向 |
| `publish/refoundation-001` | 121 md + 20 数据 | **打回** | 1206 落后；文档描述的是 11 月状态，且含未分类数据文件 |
| `research/horizon-001` | 691 文件（506 数据，约 69 万行） | **打回** | 仓库不能被数据快照撑大；需要许可分类，且没有证据表明这些数据现在还有用 |
| `research/phoenix-002-h8-validation` · `phoenix-001-round2` · `phoenix-003-early-evidence` · `local-llm-foundation` · `full-history-v1` · `phoenix-001-external-methods` · `overnight-qlora-s030` · `early-signal-ai-review` · `data-expansion-001` | 各含 9–80 个数据/脚本文件 | **打回** | 同上：数据未分类 + 旧基线；且这些是研究过程产物，不是产品 |
| `feat/medradar-2.0-mvp` · `feat/frontier-device-radar` · `feat/live-observatory-v1` · `feat/observatory-reliability-v1` · `foundation/atlas-001` · `integration/*` · `rescue/phoenix-001-local` · `research/s028-*` · `s029-*` · `s031-*` · `innovation-signals-observatory` | **碰生产代码**（15–51 个 `medradar/`/`tools/`/`deploy/` 文件） | **打回** | 落后 1206–1360 个提交；合进来会把我们已经修好的东西改回去。这类分支只能由作者 rebase 到当前 main、全量测试与门禁通过后重新提 |
| `audit/science-002r-independent-review` · `research/science-002-cross-source` | 2 改 + 数据 | 打回 | 同上（含 governance 文件改动） |

## 打回之后：什么时候可以再提

对每条被打回的分支，重新提交前必须做到：

```
git fetch origin && git rebase origin/main          # 而不是 merge
python -m pytest                                    # 全量绿，不许删测试、不许放宽断言
python tools/governance/check_licence.py            # 新增数据文件已在清单里
python tools/governance/check_frozen.py
python tools/governance/check_rule_audit.py --base origin/main
```

数据文件若必须带：在 `docs/governance/DATA_INVENTORIES/*.yaml` 里写清来源、许可、是否可再分发，**不接受 `unclassified`**。

## 为什么这条规则值得写下来

11 月的 30 多条分支里，真正"现在还能直接用"的只有 5 篇文档。其余的价值在于**它们的结论**（做过什么、发现什么），不在于它们的**文件**。
把结论摘出来写进 `docs/` 比把 69 万行数据快照搬进主库便宜得多，也不会让下一个人误以为那些数字是今天的。
