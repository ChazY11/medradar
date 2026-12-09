# 工程优化专项 · 30 轮计划（2026-12-09 起）

创始人指令：**删掉一半代码、保留全部功能；在可测量路径上把性能提升 100 倍；以顶级工程师标准重审方案。**
完成 30 轮后回到 400 轮情报感知与数据源建设。

---

## 0. 先立度量，再谈减半

没有度量，「删一半」「快 100 倍」都只是形容词。基线工具：`tools/ops/code_metrics.py`，
基线快照：`docs/radar/CODE_BASELINE.md`（本轮写入，后续每轮 `--compare` 对比）。

### 基线（第 181 轮，2026-12-09）

```
product   266 个文件 · 118,797 行
tools     223 个文件 ·  39,240 行
tests     318 个文件 ·  70,926 行        ← 不计入"要减半"的分母，删测试凑数被 QUALITY_GATES 禁止
产品+工具合计            158,050 行      ← 减半目标线 79,018 行
```

最大的五个文件：

```
13,325  medradar/radar/pages.py      193 个函数 · 210 处 <p class="small muted"> · 12 个 body = f""" 分支
 4,157  medradar/report.py
 2,842  medradar/replay.py
 2,335  medradar/product/brief.py
 2,180  medradar/radar/ledger.py
```

性能读数：

```
两小时扫描链（12 个源）     139 s
company_index --top 1       129 ms
latency_report             126 ms
页面 /  /sources           3 ms / 2 ms       ← 已经很快，这里没有 100 倍可拿
import medradar + pages   163 ms
radar.db                   687 MB · observation 67,836 · observation_facet 110,514
```

### 一个必须先说清的事实

**按"仓库内无 import"这个口径，死模块 = 0 行（0.0%）。**

也就是说，这个仓库不是靠"里面躺着一堆没人用的文件"变臃肿的。**减半不能靠删死代码，只能靠合并重复的代际**：
同一件事被写了两三遍（三套报告渲染、两套 HTTP API、210 处同样的 HTML 包裹），以及同一段逻辑在多个模块里各抄一份
（`esc` 3 处、`sha256_hex` 3 处、`utc_now` 2 处、`render_json` 2 处、`window` 2 处、`normalise_applicant` 2 处）。

这也决定了 30 轮的**打法**：不是"扫一遍找垃圾"，而是**逐个部件替换成唯一的实现，每换一个就验证功能等价**。

---

## 1. 「100 倍」的诚实边界

| 路径 | 基线 | 100 倍是否可达 | 依据 |
|---|---|---|---|
| 扫描链（12 源串行） | 139 s | **不可达**（网络 I/O 为主，天花板约 20–30 s，即 5–7 倍） | 每个源一次 HTTP，串行是主要成本；并行化能压到最慢源 |
| 账本/索引工具 | 126–129 ms | **可达**（预计算 + 索引，目标 ≤1.5 ms） | 每轮都在全表扫 observation（67,836 行）+ JSON 解析 |
| 页面渲染 | 2–3 ms | 不可达（已经接近进程内下限） | 再快也只是噪声 |
| 事件去重/写库 | 未单独计时 | 待测（写入 300 条量级） | 需先加计时再加索引 |

**结论**：我会把 100 倍花在有存量的地方（账本类工具、去重、SQL 全表扫），并把扫描链的并行化写清成
"5–7 倍、受最慢源限制"。虚构一个全站 100 倍是自欺。

---

## 2. 30 轮的打法（每轮一个可验证的替换）

### 批次 A（1–8 轮）重复代际合并 —— 目标 −35,000 行
1. **HTML 组件库**：`pages.py` 的 210 处 `<p class="small muted">` 与 12 个 `body = f"""` 分支抽成一个渲染原语；页面 HTML 快照前后对比必须一致。
2. **三套报告渲染合一**：`report.py` / `replay.py` / `product/brief.py` 找出共同部分，只保留一份。
3. **两套 HTTP API 合一**：`product/api.py` 与 `radar/api.py` 的路由层合并，保留对外 URL 不变。
4. **公共小工具收口**：`esc` / `sha256_hex` / `utc_now` / `render_json` / `window` / `normalise_applicant` 各留一处。

### 批次 B（9–16 轮）数据访问与索引 —— 目标工具类 ≤1.5 ms
5. `latency_report` / `company_index` 改为预计算表 + 索引；每轮扫描结束时增量更新。
6. `observation_facet`（110,514 行）与 `spec_counts`（40,731 行）的读写路径重审；687 MB 库的 VACUUM/索引策略。
7. `observation_version` / `observation_change` / `observation_status_history` 三张历史表是否各留一份就够。

### 批次 C（17–24 轮）扫描链并行化与 I/O
8. 12 个源并行（有界并发 + 每源超时），目标 ≤30 s；失败隔离与台账语义不变。
9. 去重与 event_id 计算的热点剖析（先测再改）。

### 批次 D（25–30 轮）收口
10. 全量回归 + 页面快照全站对比 + 性能复核；写工程审计（与情报审计同一口径）。
11. 剩余差距如实列出：哪些没减掉、哪些没快、为什么。

---

## 3. 每轮的硬性交付

1. **LOC 变化**：`python tools/ops/code_metrics.py --compare docs/radar/CODE_BASELINE.md`
2. **性能读数变化**：同一命令的 `--perf`
3. **功能等价的证据**：全量 pytest 通过数 + 被改动部件的行为对比（页面 HTML 快照 / 输出逐字节 diff）
4. **回滚方案**：每轮一个 PR，单个 PR 不跨批次，出问题可单独 revert

## 4. 进度表（每轮追加一行）

| 轮次 | 做了什么 | 产品+工具行数 | 相对基线 | 性能读数 | 测试 |
|---|---|---|---|---|---|
| 181 | 立度量：`code_metrics.py` + 基线快照 + 本计划 | 158,050 | 基线 | 扫描链 139 s · 工具 126–129 ms · 页面 2–3 ms | 3,857 passed |
