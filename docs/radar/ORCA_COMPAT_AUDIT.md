# ORCA 兼容性审计（INTEGRATION-001 · 第 1/5 轮）

**被测对象**：`stablyai/orca` · Linux AppImage **1.4.304**（`orcad 0.1.0+1e3ec3e8cccf`）
**被测环境**：新主机 WSL2 Ubuntu 26.04 · 12 核 · 7.7 GB · 952 GB 空闲
**结论先行**：**HYBRID 可行，但不能单独承担 48 小时无人值守**。理由与证据在下面，全部现场实测。

## 一、一手材料（不是官网宣传）

```
GitHub API      MIT 许可 · TypeScript/Electron · 172,464 stars · 12,729 open issues
                最近推送 2026-12-10T20:36Z（当天在发版）
官方定位        "agent IDE"：在自带订阅的 CLI agent（Claude Code / Codex / …）之上跑「一队 bot」
README 自述     Orchestrate Agents / Parallel Worktrees / Orca CLI / Remote Servers / Mobile
文档自述（关键）orchestration 标注 **Experimental**，且「Orchestration 面板与其开关**暂时不可用**」
                 Remote Orca Servers 标注 **Beta**：「把服务器和客户端放在你能控制的私有网络里」
```

## 二、逐条回答指令里的七个问题（实测）

| # | 问题 | 实测结论 |
|---|---|---|
| 1 | Windows 11 + WSL2 能否运行 | **能**。AppImage 在 WSL2 里跑通，`--version → 1.4.304`；缺 `libasound.so.2` 等 Electron 运行库，`apt install` 补齐后正常 |
| 2 | 能否兼容现有 DeepSeek Agent 与自研 loop | **部分**。README 列了 DeepSeek Harness 等 30+ CLI agent，但**我们的 `agent_loop.py` 不是它认识的 agent**；要参与只能作为「跑在 Orca 终端里的进程」 |
| 3 | 无桌面、无人值守 | **能起**。`env -u DISPLAY -u WAYLAND_DISPLAY orca.AppImage serve --port 41800 --bind 127.0.0.1 --no-pairing` → `Orca server ready`、`ws://127.0.0.1:41800`、PTY 自检通过 |
| 4 | 主 Agent 自主创建/调度/停止子 Agent | **命令齐全但被门禁挡住**：`run-create / task-create / worker-start / worker-stop / dispatch / worker-list` 全在，但**要求调用方是 Orca 活终端的句柄** |
| 5 | 跨 Agent 通信 / 任务依赖 / Worktree 隔离 | 通信＝`send/check/reply/inbox`；依赖＝task 状态机；隔离＝worktree（文档有 `--worktree new-child`）。**本轮只验证到命令存在**，未验证实际调度 |
| 6 | 断网/重启恢复、远程管理 | 文档写「terminals survive an orcad restart: yes」（实测启动横幅也这么说）；远程＝Remote Server（Beta，Tailscale/SSH 端口转发）。**未压测** |
| 7 | 复用现有模型配置与额度 | **不能自动复用**。Orca 用自己的「account」概念（`orca account add --agent …`），我们的 DeepSeek key 不在其中；它统计的用量也不会覆盖自研 loop 的花费 |

## 三、决定性证据：orchestration 需要一个「活的 Orca 终端」

不带 terminal 句柄时，`run-create` 直接拒绝（实测原文）：

```
{"ok":false,"error":{"code":"no_active_sender_terminal",
 "message":"Could not determine the calling terminal for this orchestration command.
  Pass --from with your own terminal's handle — another pane's handle would act on its mailbox —
  or run the command inside a live Orca terminal with ORCA_TERMINAL_HANDLE set."}}
```

**含义**：Orca 的协调者不是「随便一个进程」，而是**它自己终端里的 agent**。
这对我们是可用的（我们的 loop 可以被 `orca terminal create` 起来并继承句柄），
但它也意味着 **Orca 必须常驻**，否则句柄与 Run 一起消失。

## 四、资源与安全实测

```
orcad         RSS 124 MB · CPU 2.0%
orca-agents   RSS  81 MB · CPU 0.4%
合计          ≈ 205 MB · 单机空闲内存 7.0 GB → 占用可接受（约 3%）
绑定          只绑 127.0.0.1（日志原文："orcad is bound to 127.0.0.1 (local only).
              Reach it from another machine with an SSH local port-forward"）
配对          Pairing unavailable: disabled_by_operator（我用 --no-pairing 起）
凭据          日志："headless server seals credentials with a key kept beside them
              in its private credential directory"（本地密钥文件，未外传）
```

**没有任何公网暴露**：本轮没有开配对、没有改 bind、没有动 tc 的任何服务。

## 五、结论与建议（三选一）

### 结论：**HYBRID**（有条件），且**不要**在 48 小时窗口里把生产依赖交给它

理由（按权重）：

1. **orchestration 是 Experimental，且官方文档说面板与开关「暂时不可用」**——把无人值守押在一个明确标注实验态的功能上，是把风险当进度；
2. **它要求协调者活在自己的终端里**，这增加了「Orca 必须常驻 + 句柄必须存活」的耦合；
3. **无法复用我们的 DeepSeek 额度统计**，成本控制要自己再做一层；
4. 但它的**worktree 隔离 + 终端监督 + 消息/任务模型**确实是我们现在缺的，而且 headless 真能跑。

### 建议分工（第 2–3 轮验证的目标形态）

```
现有 agent_loop.py        仍是无人在场时的执行者（已被验证能跑、能记账、能过闸门合并）
Orca                      提供 worktree 隔离 + 终端监督 + 任务/消息台账
                          由 orca terminal create 起我们的 loop 并继承 ORCA_TERMINAL_HANDLE
合并与部署                仍走现有闸门（agent_merge）+ 单一部署入口，不进 Orca
```

### 明确不做（红线）

* 不把 `agent_loop.py` 停掉或删掉（指令 §8）；
* 不让两套调度同时领同一任务——Orca Run 与 `research_task` 二选一，任务台账只留一份；
* 不在本轮改任何生产服务、不开 Orca 配对、不改 tc 配置。

## 六、第 2 轮要交付什么（隔离安装 + 真实可行性）

1. 把 Orca 装到**独立目录**并以 systemd `--user` 常驻（不动现有 `medradar-agent`）；
2. 用 `orca terminal create` 起一个 worktree，在里面跑一个**只读探测型** loop（不写库、不开 PR），
   验证 `ORCA_TERMINAL_HANDLE` 是否真的能传给我们自己的进程；
3. 若第 2 条通过，第 3 轮再让它 `run-create / task-create / worker-start`；
4. 全程记录 RSS / CPU / token 消耗，与现有 loop 对比。

## 七、回退方案（已就绪）

```
停止：systemctl --user stop orca-serve（本轮尚未安装为服务，仅手工进程）
清理：rm -rf /home/medradar/work/orca.AppImage /home/medradar/work/orca-x
现有系统：medradar-agent.service 全程未改动、仍在运行
```

## 八、剩余风险（如实）

* 仓库 **12,729 个 open issue、当日仍在发版**：实验态功能的行为可能在 48 小时内变化；
* Remote Server 是 Beta，且推荐 Tailscale——新主机在家用 NAT 后，这条路未验证；
* 本轮**没有**验证真实调度（worker 起没起、任务能不能被领走），只有命令面与运行时可用性；
  第 3 轮才谈「真实协同」，本轮不宣称任何调度能力。
