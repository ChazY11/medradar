# ORCA INTEGRATION-001 · 第 5/5 轮：无人值守预演与最终结论

五轮验证到此收口。本轮只做三件事：**演练故障恢复**、**量成本**、**给三选一结论**。

## 一、无人值守预演（实测）

### 1. 进程被杀 → 自愈

```
kill -9 <agent_loop pid>
40 秒后：medradar-agent = active · 进程 1 个 · NRestarts = 1
日志：step 7: calling model（已在跑新的一轮）
```

**结论**：`Restart=always` + linger 真的管用；不需要人在旁边。

### 2. 网络不可达 → 每轮优雅失败，不空转、不崩循环

```
DEEPSEEK_BASE_URL=http://127.0.0.1:9/v1  （故意指向死端口）
round 1 → round failed: URLError: Connection refused · verified=False · crashed: URLError
round 2 → 同上，随后按 --sleep 继续
退出码 0
```

**结论**：失败被 `run_round` 的 try/except 接住，记日志、进下一轮；不会把 systemd 拖进崩溃重启风暴。

### 3. 成本台账（这就是「一直跑」的账单）

```
logs/agent/usage.jsonl  2 轮
累计 tokens: in 679,294 / out 13,084 · verified 1/2
  19:59:04  steps=5  tools=8  verified=True   in=47,189      ← 轻轮
  20:52:18  steps=21 tools=33 verified=False  in=632,105     ← 撞上 600k 上限被收口
```

**一半的轮次撞到了默认预算上限（600k）**。这不是 bug，是参数需要按真实轮次调——
下一轮应把 `AGENT_MAX_TOKENS_PER_ROUND` 提到 900k，或把"一次只做一件小事"写得更硬。

### 4. 两套台账没有交叉（第 8 条红线）

```
Orca run-list: run_9b6a94a820d5 / run_e98f530e0f19 / run_legacy_local（全部是我造的探针）
research_task: 生产库里的研究任务队列，与 Orca 完全分离
```

**没有任何任务同时挂两套调度**，因此不存在双领。

## 二、最终结论：**HYBRID**

| 能力 | 交给谁 | 依据 |
|---|---|---|
| 无人值守执行（改代码 / 跑测试 / 开 PR） | **`agent_loop.py` + systemd** | 杀进程能自愈；断网优雅失败；每轮记账 |
| 合并（受控） | **`agent_merge` 闸门** | 已合并 2 个真实 PR（#417、#430），逐条过 CI/受保护路径/规模/删测试/配额 |
| worktree 隔离 + 任务/消息台账 | **Orca**（headless serve，1.4.304） | 第 2–3 轮实测：worktree、Run、Task、send/check/inbox 全部可用 |
| 自动派发到自研 agent | **不使用** | `dispatch --inject` 只喂它认得的 CLI（`inject_rejected`） |
| 部署 | **仍是手动**（等你授权） | 生产写权限没有交给模型 |

**为什么不是 ADOPT**：Orca 的自动派发对我们不可用，且标注 Experimental、当日仍在发版；
把它当主调度器，等于把 48 小时押在一个每两周可能变形的能力上。

**为什么不是 REJECT**：它确实解决了我们缺的两件事——worktree 隔离（多 worker 不互相污染）
与任务/消息台账（谁在做什么、做到哪）。这两件正好是人类回来时最需要看的东西。

## 三、启动方式（一条命令一条命令，照抄）

```bash
# 执行者（无人值守的核心）
systemctl --user enable --now medradar-agent.service
loginctl enable-linger medradar            # 不登录也会跑
journalctl --user -u medradar-agent -f     # 观察

# Orca（隔离与台账，可选；不启动不影响执行者）
systemctl --user enable --now orca-serve.service
/home/medradar/orca/orca-ide status --json

# 查看这一轮花了多少
tail -3 /home/medradar/medradar/logs/agent/usage.jsonl
```

## 四、回退方案

```bash
# 只退 Orca（执行者不受影响）
systemctl --user disable --now orca-serve.service
rm -rf /home/medradar/orca

# 只退执行者（站点与情报服务不受影响）
systemctl --user disable --now medradar-agent.service
```

两套互不依赖：**停掉任一，生产站点与情报管道照常**。

## 五、剩余风险（如实）

1. **Orca 是实验态功能 + 日更仓库**：版本钉在 1.4.304，不自动升级；升级前重跑第 2–3 轮的探针；
2. **单轮成本可能很高**：实测有一轮 632k tokens（21 步、33 次工具调用）才收口。
   额度虽无限，但「无限」不等于「无成本」——`usage.jsonl` 是唯一账单；
3. **合并权限的边界**：闸门允许自动合并，但**不碰** `.github/`、`deploy/`、`tools/deploy.py`、
   `CONSTITUTION.md`、`docs/DATA_STRATEGY.md`，diff > 800 行不合、删测试不合、每天 ≤ 6 次。
   这些限制是我们主动加的，不是 Orca 给的；
4. **部署仍是手动**：自动合并已经在跑，自动部署等你一句话；
5. **新机 MCP 配置仍指向失效 Tailscale IP**（100.72.235.55），当前靠局域网 `192.168.1.134` 驱动；
6. 本轮**没有**验证跨主机派发（Remote Server 是 Beta），也不建议在 48 小时窗口内启用。

## 六、五轮回顾（每轮都有可核对的编号）

| 轮 | 结论 | 关键证据 |
|---|---|---|
| 1 | 环境兼容，orchestration 需活终端 | `orca serve --help`、"without opening a desktop window" |
| 2 | 隔离安装 + 七个动作全通 | `repo add` → worktree → terminal → run → task → dispatch |
| 3 | 消息层可用，注入层不可用 | `inject_rejected` / `consumer_fenced` 原文 |
| 4 | 交付闭环成立（闸门合并 PR #430） | `{"merged": true}` + `merges.jsonl` |
| 5 | **HYBRID**，故障可自愈、成本可记账 | kill→NRestarts 1；断网优雅失败；679k/13k tokens |
