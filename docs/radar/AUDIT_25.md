# Audit 25 — rounds 50–59 of the second 200

Sixth audit. AUDIT_20 (1–9), 21 (10–19), 22 (20–29), 23 (30–39), 24 (40–49).

## 1. The defect this audit fixed — and it is the worst of the series

**The nightly acquisition script could not be parsed by `/bin/sh` since round 52, and every deploy in rounds 53–59 reported
success anyway.**

```
$ sh -n /srv/medradar/intel/preprint_nightly.sh
/srv/medradar/intel/preprint_nightly.sh: 94: Syntax error: word unexpected (expecting "do")
```

Last run that actually executed: **Nov 30 04:31**, on the pre-round-52 copy. Everything after that was writing a broken file
into the release and copying it to `/srv/medradar/intel/`, while the round report said 「夜间 --pages 12」 and 「markn 8 处」
— both true statements about a file that could not run.

Two causes, and both are mine:

| 原因 | 后果 |
| --- | --- |
| Windows 文本工具写入了 **CRLF**（424 行） | dash 读到 `}\r`，把 `}` 当成坏 token，报 "expecting }" |
| 我把注释插进了**续行**里（`... --pages 8 \\` 后的 `# 实测…`） | 续行被注释吞掉，`for ... do` 的循环体断掉 |

修复：脚本转为 LF；注释移到命令之外；整块重写；`sh -n` 通过（服务器上实测）；再加一条**测试守卫**——文件不得含
`\r`，并且必须能被真实的 shell 解析。

**为什么七轮都没发现**：每轮我都验证了页面、测试与抓取器，却没有一次验证**定时器会执行的那个文件**。
验证的是「我改的代码」，不是「会跑的东西」。

## 2. 同一轮发现的第二个缺陷：演练的步骤不像演练

第一次真跑 dry 时，账本里 `_start` 是 `dry=true`，而 `preprints`、`patents:1` 是 `dry=false`——`markn` 没有把
`DRY_FLAG` 传下去。于是**一次演练的步骤看起来和真夜的步骤完全一样**，而脚本注释里写着「页面不会把演练当成夜里的
工作」。已修（三处都带 `$DRY_FLAG`），测试断言恰好三处。

## 3. AUDIT_24 的四个问题

**Q1 — 截断当全部，这十轮出现了几次？** 三次，但性质变了：52 的「40 条上限」和 53 的「26 次请求后 503」都是
**机制**的限制，不是我们的切片；56 的 `assignee_id` 是被 schema 挡住。真正的切片只剩 50 的「971 vs 365」——
而它已经在页面上分成两个人群。**这一类缺陷正在从「我们算错」变成「源有限制」。**

**Q2 — 第三态只有一项在用？** 部分成立。测到的分布：

| 检查 | 输入从哪来 | 「读不到」时会怎样 |
| --- | --- | --- |
| `stall_audit` | `MEDRADAR_RADAR_DIR` | exit 3，明说「说不了」 |
| `store_probe` | **自带夹具**（自测 good/broken 两份库） | 每条路径都有 verdict：honest / silent / crash |
| `gap_audit` | 扫仓库源码 | 不依赖数据库 |
| `export_audit` / population | 活服务 + 凭据 | 服务不可达时算 skip，不算 pass |

所以「读不到冒充没发现」只剩一处真正的空白：**`export_audit` 在服务可达但导出目录为空时会报「0 份导出，0 份问题」**
——那读起来像通过。记入下一次审计的待办，本轮不动它（改它会动到交付报告的口径，需要一次单独的设计）。

**Q3 — 时间分配还合理吗？** 十轮里九轮在条款 (1)，一轮（58）在条款 (3)。现在看是对的：条款 (1) 从一个「够不着的
目标」变成了三条**各有成本与状态**的路；条款 (3) 缺的是人的一次点击，代码侧能做的只剩把判断自动化（58 做了）。
（2）已是 285/285，无事可做。

**Q4 — `patent_fetch_attempt` 会不会被裁剪，让冷却失效？** 不会，也没有裁剪代码：8 行，全是 2026-11-30 的真实尝试。
**反过来才是问题**——这张表没有上界，一次突发会写进几千行，而 `cooldown()` 每次渲染都对全表 `ORDER BY at DESC`。
现在的量级（每晚 2 家）无所谓，但没有一行代码保证它。记为已知项，不是本轮修复项。

## 4. 这十轮产出了什么

| 轮 | 类型 | 结果 |
| --- | --- | --- |
| 50 | 审计 | 修掉「说不了」与「你调错了」共用 exit 2 |
| 51 | 能力 | 目标变成算式：还差 2,635 条 / 371 家 |
| 52 | 测量 | 4 页 40 条 → 18 页 174 条；推翻「503 是永久封锁」 |
| 53 | 真跑 | 4 家全 503，+0 条；量出 26 次请求的突发上限 |
| 54 | 能力 | 冷却期，从抓取记录推导 |
| 55 | 修正 | 阶梯退避；**三个调用方三个默认值**收敛为一 |
| 56 | 验证 | 离线 bulk 导入端到端跑通；三个格式事实 |
| 57 | 能力 | 三条路对比表，按速度排序 |
| 58 | 能力 | 入口可引用性从文档变成裁决 |
| 59 | 修正 | `delta_view`：一个判定，两种措辞 |

**四轮是测量或修正，不是加功能**——比例比上一段高，因为这一段开始「验证已经写下的说法」。审计 25 的两个缺陷都是
这么来的。

## 5. 下一次审计该问什么

1. **`export_audit` 的「0 份导出」**：它现在读起来像通过（见 Q2）。这是本轮记下但没修的那一条。
2. **`patent_fetch_attempt` 无上界**，而冷却每次渲染全表扫描。要不要在写入时按公司保留最近 N 条？
3. **`sh -n` 之外**：还有哪些「会跑的东西」只被读过、没被执行过？`ops_history` 的裁剪、`nightly_log.py` 的 `start`
   都是。办法是给每个部署脚本一条「真的跑一次」的验证，而不是 `bash -n`——本轮证明过 `bash -n` 不够。
