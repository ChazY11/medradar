# ORCA INTEGRATION-001 · 第 2/5 轮：隔离安装与真实可行性

承接第 1 轮（`docs/radar/ORCA_COMPAT_AUDIT.md`）。本轮只做一件事：**在不动现有系统的前提下，
把 Orca 装起来并证明它的核心动作在无人值守环境里真的能执行**。

## 一、安装方式（隔离，不碰系统包与仓库）

```
/home/medradar/orca/orca.AppImage        273 MB · 1.4.304
/home/medradar/orca/orca-ide             一行 wrapper（exec AppImage "$@"）
/home/medradar/orca/data                 --data-root（Orca 自己的状态，不进仓库）
/home/medradar/orca/serve.log            运行日志
```

`systemd --user` 常驻（**与现有 `medradar-agent` 完全独立**）：

```ini
[Service]
ExecStart=/home/medradar/orca/orca-ide serve --port 41800 --bind 127.0.0.1 --no-pairing \
          --project-root /home/medradar/medradar --data-root /home/medradar/orca/data
Restart=on-failure
```

实测：`is-active = active`、`127.0.0.1:41800` 在听、`orca-ide status --json` → `ok: true`。

## 二、资源占用（实测，与现有 loop 并存）

```
orca-ide     133 MB RSS
orca-agents   81 MB RSS
orca.AppImage 17 MB RSS
合计         ≈ 231 MB（机器 7.0 GB 可用 → 约 3%）
medradar-agent（现有） 未受影响，仍在跑
```

## 三、核心动作逐条实测（全部 headless，无 GUI）

| 动作 | 命令 | 结果 |
|---|---|---|
| 注册仓库 | `repo add --path /home/medradar/medradar` | ✅ `repo id 38ddbc74-…`，`projectId github:chazy11/medradar` |
| 建 worktree | `worktree create --repo id:38ddbc74-… --name orca-probe` | ✅ 落在`~/orca/workspaces/medradar/orca-probe-2`（**与仓库主目录隔离**） |
| 起终端 | `terminal create --worktree path:… --command "bash -lc …"` | ✅ `handle term_40ba9fe4-…`，`processId 1861` |
| 句柄注入 | 在该终端里 `echo $ORCA_TERMINAL_HANDLE` | ✅ 子进程 environ 里确认：`ORCA_TERMINAL_HANDLE=term_40ba9fe4-…` |
| 建 Run | `orchestration run-create --from term_40ba… --objective …` | ✅ `runId run_e98f530e0f19` |
| 建 Task | `task-create --from … --run … --spec …` | ✅ `taskId task_f05516912668`，`status ready` |
| 派发 | `dispatch --from … --run … --task … --to term_40ba…` | ✅ `dispatch id ctx_689c41e1ed08`，`assignee_handle` 正确 |

## 四、两条文档没写的关键语义（本轮才量出来）

### 1. 协调者不能给自己派活

```
{"ok":false,"error":{"code":"terminal_is_coordinator",
 "message":"Terminal term_40ba… is this coordinator's own terminal.
            Dispatch to a different agent pane, or use worker-start to create one."}}
```

**这是好事**：Orca 在协议层禁止「自己派给自己」，天然避免了我们最担心的
「一个 agent 既当裁判又当运动员」。代价是必须真的开第二个面板。

### 2. `check` 在没有消息时返回空，而不是等待

```
orchestration check --terminal term_40ba… --run run_e98f530e0f19 → {"messages":[]}
```

配合文档那句「Orca wakes you when a worker reports … Do not poll」，正确用法是
**协调者派完活就结束这一轮**，由 Orca 在 worker 回报时唤醒它——而不是轮询。

## 五、对第 1 轮结论的修正

第 1 轮我写「orchestration 是实验态、面板与开关暂时不可用，不敢押」。本轮实测证明：
**CLI 这条路径是通的**，`run-create / task-create / dispatch` 在 headless 下全部成功。

所以结论从「HYBRID（有条件）」调整为：**HYBRID 可行，且 orchestration 可用**，
但仍保留两条保留意见：

1. 功能标注 Experimental、仓库当日仍在发版（12,729 open issues）→ **版本锁定**：把 1.4.304 钉住，不自动升级；
2. 派发只在同一台机器、同一 runtime 内验证过；跨主机（Remote Server，Beta）未验证。

## 六、与现有系统的边界（第 8 条红线）

```
现有 agent_loop.py           未改动，仍在跑（medradar-agent.service active）
Orca                         只新增了一个 --user 服务，端口 127.0.0.1:41800
生产写入 / 合并 / 部署        仍只走现有闸门（agent_merge）与 tools/deploy.py
任务台账                      本轮 Orca 侧只有探针 Run/Task，与 research_task **不交叉**
公网暴露                      无：--no-pairing，只绑 127.0.0.1
```

## 七、第 3 轮要验证什么（真实协同）

1. 开两个面板：A=协调者（我们自己的 loop，读战略并拆任务）、B=worker（同样的 loop，签收任务）；
2. 由 A `dispatch` 到 B，B 用 `check --terminal` 收任务 → 在**自己的 worktree** 改代码 → 回报；
3. 验证：两个 worker 并行时 worktree 不互相污染、任务状态机流转正确（pending→ready→dispatched→completed）；
4. 记录：两个 worker 并存时的 RSS/CPU 与两侧 token 消耗（Orca 侧不统计我们的 key，必须自己记）。

## 八、回退（一条命令）

```
systemctl --user disable --now orca-serve.service
rm -rf /home/medradar/orca            # AppImage + data-root + workspaces（workspaces 里是探针 worktree）
```

现有 `medradar-agent.service` 不在此回退范围内——它从未被改动。
