# ORCA INTEGRATION-001 · 第 3/5 轮：真实协同（含三条被协议挡回来的路）

承接第 2 轮（`docs/radar/ORCA_ROUND2_INSTALL.md`）。本轮目标：**协调者派活、worker 在独立 worktree 干活、结果回到台账**。
结论先行：**消息层可用，派发注入层对自研 agent 不可用**——这决定了我们的 HYBRID 形态。

## 一、跑通的链路（实测证据）

```
协调者终端 A  term_ded8eeb4-…（在仓库主目录）
  ├─ run-create  --from A            → run_9b6a94a820d5
  ├─ task-create --from A --run …    → task_3417b3008fbc（status ready）
  ├─ send --from A --to W            → msg_f240792ec6bc
worker 终端 W  term_3ad092ae-…（在 ~/orca/workspaces/medradar/orca-probe-2）
  └─ check --terminal W              → {"messages":[{"type":"status","from":"term_ded8eeb4-…",
                                        "subject":"roundtrip task",
                                        "body":"task task_3417b3008fbc: write marker, commit, report"}]}
协调者 inbox                          → 同上一条，且 "handled": true
```

**这是我们自己的 Python 进程**（`tools/ops/orca_worker_v2.py`），不是 Orca 认识的任何 agent CLI——
它靠 `ORCA_TERMINAL_HANDLE` 与 `check/send` 完成了任务接收与回报。

## 二、被协议挡回来的三条路（每条都有原文）

### 1. `dispatch --inject` 只喂「Orca 认得的 agent」

```
{"ok":false,"error":{"code":"inject_rejected",
 "message":"Cannot dispatch --inject to terminal term_3ad092ae-…: no recognized agent detected.
            Orca detects these agent CLIs (ac…"}}
```

即：要让 Orca 把任务**推进**终端（像人打字），那个面板里跑的必须是 Claude Code / Codex / opencode 这类它认识的 CLI。
我们的自研 loop 不在名单里 —— 这是本轮最重要的一条限制。

### 2. `check` 带 `--run` 会被「绑定」挡住

```
{"code":"consumer_fenced",
 "message":"This caller is not bound to Run run_e98f530e0f19, which is bound to term_40ba9fe4-…"}
```

Run 绑定**创建它的那个终端**；worker 不是它的 consumer。正确用法：**worker 不带 `--run` 查自己的信箱**
（实测通过），协调者才用 `--run` 管任务。

### 3. `terminal send/read` 不带选择器时找不到「活动终端」

```
{"ok":false,"error":{"code":"no_active_terminal"}}
```

它们按当前目录解析活动 worktree；在脚本里必须显式给 `--worktree`。

## 三、退回消息层之后，协同真的成立

```
send --to <terminal>   → {"ok":true,"result":{"messageId":"msg_f240792ec6bc",
                          "warnings":["…is a live terminal-only mailbox. Delivery is not durable
                                       after that terminal closes; prefer run:<id> or dispatch:<id>."]}}
check --terminal <W>   → 收到正文与 task id
inbox                  → handled: true
```

**含义**：Orca 可以当我们的**消息总线 + 任务台账 + worktree/终端监督**，
但它不会替我们把任务"点"进自研 agent 的界面里——那一步得由我们的 loop 自己 `check`。

## 四、对架构的结论（第 3 轮定稿）

```
可用：Run / Task / 消息（send·check·inbox）/ worktree 隔离 / 终端监督 / 句柄注入
不可用：dispatch --inject 到非 agent CLI 面板（需要 opencode/codex/claude 之类）
结论：HYBRID —— Orca 做「协调台账 + 隔离」，agent_loop 做「执行 + 自检 + 合并」
```

这也解释了为什么第 1 轮看到「orchestration Experimental」并不致命：
**我们只用它的消息与隔离，不用它的自动派发**，实验态风险被隔离在最小的那一层。

## 五、代价与风险（实测数字）

```
orcad 133 MB + orca-agents 81 MB + AppImage 17 MB ≈ 231 MB（3%）
两个 worktree：~/orca/workspaces/medradar/{orca-probe, orca-probe-2}（各含 .git，占磁盘）
token 成本：Orca 不统计我们的 DeepSeek key —— 实际花费仍只看 logs/agent/usage.jsonl
非持久信箱：终端关掉后消息不再投递（Orca 自己的警告），所以 worker 必须尽早 check
```

## 六、第 4 轮要交付什么（受控合并闭环）

把本轮的消息层接进真流程：协调者（我们的 loop）建任务 → worker（另一个 loop 进程，独立 worktree）执行
→ 回报 → **由现有 `agent_merge` 闸门合并 PR**，全程留 `logs/agent/*` 与 Orca 台账两份证据。
不做的话，这一层就只是"能通信"，还不是"能交付"。

## 七、回退

```
systemctl --user disable --now orca-serve.service
rm -rf /home/medradar/orca            # AppImage + data-root + 两个探针 worktree
```

现有 `medradar-agent.service` 与生产链路全程未改动。
