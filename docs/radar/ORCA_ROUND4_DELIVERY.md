# ORCA INTEGRATION-001 · 第 4/5 轮：受控交付闭环

本轮验收项只有一条：**任务 → 开发 → 测试 → PR → CI → 受控合并** 真的走完一遍。
结论：**闭环成立**，但其中"开发"这一段**不是 Orca 终端里的 agent 完成的**——它在第 8 步消失了。两件事都要记。

## 一、闭环实际发生的顺序（含一次失败）

```
1 协调者（本会话）建任务 → 交给 Orca 隔离 worktree
2 worktree 内起终端跑 agent_loop（DeepSeek），让它按任务规格写代码
3 ✗ 该进程在 step 8 消失：无 finish_round、无 usage 记录
4 主会话按同一任务规格补齐交付物（工具 + 测试）
5 git push → gh pr create → PR #430
6 CI 15/15 全绿
7 **新机上的合并闸门执行：dry-run → apply → merged:true**
8 部署 12e07d0c 并自检
```

第 3 步的现场：

```
round-2026-12-10T212854Z.md   328 行后停住
## step 8  → 之后没有 ## finish_round
logs/agent/usage.jsonl        没有新增行
pgrep agent_loop.py --repo <worktree>   → 没有该进程
```

**判读**：Orca 的终端监督**不是可靠的保姆**。终端/面板生命周期与我们的长任务不同步，
进程消失时没有回报、没有 usage 落盘。这正是为什么**常驻执行要交给 systemd**（`medradar-agent.service`），
而不是交给一个会重开的 UI 运行时。

## 二、受控合并的实测证据（本轮核心）

```
$ .venv/bin/python tools/ops/agent_merge.py --repo . --pr 430
{"merged": false, "reason": "dry-run: would merge", "pr": 430}

$ .venv/bin/python tools/ops/agent_merge.py --repo . --pr 430 --apply
{"merged": true, "reason": "merged", "pr": 430}

logs/agent/merges.jsonl
{"at": "2026-12-10T20:21:19Z", "pr": 417}
{"at": "2026-12-10T21:45:53Z", "pr": 430}     ← 第二次，全部经闸门
```

闸门在那次合并里逐条过了：15 条检查全绿、只动 `tools/ops/orca_coord.py` 与 `tests/test_orca_coord.py`、
diff 远小于 800 行、没删测试、没碰受保护路径、当天配额未满。

## 三、本轮落地的代码（`tools/ops/orca_coord.py` + 5 条测试）

三个纯函数，全部对应我这一轮**真实踩到的**三处 JSON 形状陷阱：

| 函数 | 对应实测问题 |
|---|---|
| `parse_check(output)` | `check` 有三种「看起来像 JSON 但不是消息」的返回：非 JSON、`ok:false`（`consumer_fenced`）、缺 `messages` → 一律 `[]`，**不抛异常** |
| `extract_task_id(message)` | task id 有时只在正文里（`"body":"task task_3417…"`），结构化字段为空 |
| `format_report(task_id, workdir, received_bytes)` | 回报正文必须三值齐全，否则协调者无法复核 |

测试 5 条覆盖上述全部情形（含 `None` 输入）。**这些函数不依赖 Orca 运行时**，所以能在 CI 里稳定跑。

## 四、本轮的数字

```
PR #430 · CI 15/15 · 由新机闸门合并 · 部署 12e07d0c 已发布并通过校验
tools/ops/orca_coord.py  + tests/test_orca_coord.py   5 passed
闸门账本第 2 条（第一条是 PR #417）
```

## 五、对第 5 轮（无人值守预演）的输入

1. **执行者必须是 systemd 管的东西**，Orca 终端只用于人工观察与临时实验——
   这一条把「笔记本两个 agent 离线后能不能继续」的答案钉死在 `medradar-agent.service` 上；
2. Orca 的价值收敛为：**worktree 隔离 + 任务/消息台账**（第 3 轮已证），而不是"帮我看着进程"；
3. 第 5 轮要做的：停掉所有笔记本侧交互（本会话不再动手）→ 只留新机 → 观察它是否按
   `docs/AGENT_OBJECTIVE.md` 独立完成至少一轮 → 记录恢复行为（断网、重启、失败熔断）与资源/成本。
