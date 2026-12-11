# 自主进化循环（`evo_loop.py`）

一台机器、无人值守、连续做**可验证的小改动**：改代码 → 跑测试 → 提交 → 开 PR → 等 CI → squash 合并 → 部署 → 记账，然后下一轮，直到 N 轮。

这不是「让模型随便写代码」。每一轮都必须过和人工一样的门：

| 门 | 谁守 |
|---|---|
| 不许删测试、删断言、动凭据 | `guard_edits()` |
| 改动必须能落到真实文件上（`find` 唯一命中） | `apply_edits()` |
| 语法 + `check_licence` + 相关测试 | `verify()` |
| 不许直推 main；必须 PR 且 CI 全绿 | `open_pr()` / `wait_ci()` |
| 合并后才部署；部署失败重试三次 | `one_round()` 尾部 |
| 一轮要么合并要么记失败，不许自称成功 | `evolution.jsonl` |

## 为什么它在服务器上、而不是在开发机上

开发机会关。这台机器（或任何一台常开的机器）由 Windows 计划任务在开机时拉起，进程死了 60 秒后自恢复，
不依赖任何人的会话。

## 一台新机器上怎么装（PowerShell，管理员）

```powershell
# 1) 工具链（便携，不动系统环境）
#    Python embeddable + pip + pytest + MinGit → C:\evo
powershell -File tools\ops\evo\bootstrap.ps1

# 2) 凭据（不入库）
#    C:\evo\.deepseek  ← DeepSeek API key（一行）
#    C:\evo\.ghtoken   ← GitHub token（fine-grained，repo 权限；一行）

# 3) 仓库与部署通道
#    clone 到 C:\evo\repo，生成 C:\evo\.ssh\evo_deploy，
#    把公钥追加到部署主机的 ~/.ssh/authorized_keys，写 ~/.ssh/config 的 Host 段

# 4) 起循环
schtasks /Create /TN MedRadarEvoLoop /TR "C:\evo\run_loop.cmd" /SC ONSTART /RU SYSTEM /RL HIGHEST /F
schtasks /Run /TN MedRadarEvoLoop
```

## 计划任务以 SYSTEM 运行时，凭据要放在 SYSTEM 的 profile 下

第 298 轮实测：循环的每一轮都合并成功、部署却全部失败，报

```
scp -q C:\Windows\TEMP\tmpXXXX\release.tgz tc:/tmp/medradar-release-XXXX.tgz
scp: Connection closed
```

链路是好的（同一台机器、同样的 28 MB 文件，手工 `scp` 27 秒传完，`exit 0`）。原因是**运行身份**：

`schtasks /RU SYSTEM` 下 `%USERPROFILE%` 是 `C:\Windows\System32\config\systemprofile`，
而 `Host tc` 的 `~/.ssh/config` 与部署私钥都在 `smb` 的 profile 里——SYSTEM 找不到这个 Host，
`scp` 连握手都没做就关闭，于是报「Connection closed」。

修法（一次性）：

```powershell
$sys = 'C:\Windows\System32\config\systemprofile\.ssh'
New-Item -ItemType Directory -Force -Path $sys | Out-Null
Copy-Item 'C:\Users\<你>\.ssh\evo_deploy'     "$sys\evo_deploy" -Force
Copy-Item 'C:\Users\<你>\.ssh\evo_deploy.pub' "$sys\evo_deploy.pub" -Force
@"
Host tc
  HostName <部署主机>
  User root
  IdentityFile C:\Windows\System32\config\systemprofile\.ssh\evo_deploy
  IdentitiesOnly yes
  StrictHostKeyChecking accept-new
"@ | Set-Content "$sys\config" -Encoding ascii
```

验证（务必用 SYSTEM 身份，而不是自己的会话）：

```powershell
# 一次性任务跑 ssh + scp + tools/deploy.py，看 exit=0 与 deploy_release 行
schtasks /Create /TN EvoDeployProbe /TR C:\evo\sys_deploy.cmd /SC ONCE /ST 23:58 /RU SYSTEM /RL HIGHEST /F
schtasks /Run    /TN EvoDeployProbe
```

**教训的一般形状**：`systemctl is-enabled` 之于 Linux，等于 `schtasks /Query` + 一次真跑之于
Windows——「装好了、启用了、计划里有」都不证明它能跑起来（AGENTS.md 的第 6 条）。

## 状态在哪

```
C:\evo\state.json        round / merged / failed / last_outcome
C:\evo\evolution.jsonl   每轮一行：outcome、title、why、pr、ci、tests、deploy
C:\evo\evo.log           人类可读的时间线
C:\evo\queue.md          待办队列（每轮都会读；往里写就是在指挥它）
```

## 一轮的判定词（账本里的 `outcome`）

| outcome | 含义 | 需要人做什么 |
|---|---|---|
| `merged` | 合并 + 部署都成功 | 无 |
| `merged-deploy-failed` | 合并成功、部署三次都没过 | 看 `deploy` 字段；通常链路瞬断 |
| `tests-red` | 本地测试没过，已回滚 | 无（它自己换题） |
| `edits-rejected` / `patch-rejected` | 改动落不到文件上 | 无 |
| `ci-failed` / `ci-stuck` / `ci-timeout` | CI 红 / 卡住 / 超时 | PR 会留着，需人工看 |
| `refused-*` | 守卫拦下（删测试、动凭据等） | 无 |
| `crash` | 循环自己出错 | 看 `evo.log`，修脚本 |

## 已知边界（写在这里，免得下一个人以为它会魔法）

* 模型挑的题目质量决定产出；`queue.md` 里写清楚的题最容易被做对。
* 一轮 10–20 分钟；一周大约 400–800 轮，不保证正好跑满。
* 它**不会**改产品定位、视觉、业务范围，也不会开付费服务。
* 合并率在 30% 上下（第 296 轮实测 11/38）——失败的多数是「模型写的测试断言不符合真实行为」，
  这是被正确的门挡住的，不是事故。
