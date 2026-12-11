# 待办队列（循环每轮从这里挑，也可以自己找更真的问题）

## 立刻可做（低风险、可验证、只加不改）
1. 给 `tools/ops/quantity_census.py` 的 `disambiguated()` 补一条边界测试：同一句里出现两个数但没有对比词时返回空串（文件 tests/test_quantity_census.py 里已有开头）。
2. 给 `medradar/radar/source_health.py` 的 `networks_of()` 补测试：未知源返回空列表、六个网络名各能查到至少一个源。
3. 给 `tools/refresh_fts.py` 的 `in_sync` 补测试：rows==expected 时为 True，任一表有 gap 时为 False（用假表 or monkeypatch）。
4. 给 `tools/stall_audit.py` 的 `in_sync` 分支补测试：gap=0 不进 stalled，gap>0 进 stalled（已有类似，可补「多晚混合」）。
5. 给 `tools/patent_sources.py` 的 `render_markdown()` 补测试：没有可用源时页首写「0 个可用」。

## 需要先读代码才能做（中等风险）
- `medradar/radar/coverage.py` 的 `source_health()` 里 `failure_kind` 是否覆盖「上游 5xx 但状态仍 OK」的情形。
- `tools/ops/quantity_census.py` 的 `checked_nouns()` 只读 basis_check.py；若检查器改名，这里会静默归零——加一条「名词数 < 5 就报错」的护栏。

## 已做完（不要重复）
- 「census 列名：文档数不是文件数」已合并（PR #569）。
- `/map` 图注「条主题间连线」已合并（PR #567）。
- 「集团级 = 单个查询名」已合并（PR #554/#562）。