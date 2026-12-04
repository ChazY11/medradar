# AUDIT 37 — 自审（200 轮纲领第 30 轮）

审计时间：2026-12-04 13:0x–13:4x CST · 版本 `04b6477`（本轮改动部署前）
入口：第 29 轮留下的"每次请求 0.76–1.2 秒 CPU"，以及一次自检。

## 1 · 本轮抓到的可用性缺陷：76 秒停机，看门狗没看见

**事实（journal 原文）**：

```
13:24:58  Stopping medradar-radar-web.service
13:24:58  INFO: Shutting down
13:24:58  INFO: Waiting for connections to close.
13:25:47  INFO: "GET /download?kind=trials&format=csv" 200 OK
13:25:47  INFO: Waiting for background tasks to complete.
13:26:14  Stopped medradar-radar-web.service
```

重启时有一个 1.1 MB 的导出在飞：systemd 等后台任务结束，而同步导出又占着事件循环——于是 `restart` 卡在 `deactivating` **76 秒**，
这期间站点 **000**。

**看门狗为什么没救**：它每 2 分钟查一次、连续 3 次失败才重启 → **盲区 6 分钟**。76 秒完全落在盲区里。

**修了什么（两处，都实测）**：

| 改动 | 之前 | 之后 |
|---|---|---|
| `TimeoutStopSec=20` + `KillMode=mixed` | 停机最坏 90 s（实测 76 s 卡住） | 停机有上限，实测 **3 秒**完成重启 |
| watchdog 周期 2 min → 1 min（阈值仍 3） | 盲区 6 分钟 | 盲区 **3 分钟** |

验证：`systemctl show … TimeoutStopUSec=20s · KillMode=mixed`；带导出在飞时 `restart` **3 秒**；死端口演练计数 1→2→3 正常；线上 `/healthz` 200。

## 2 · 新增测量仪器，以及它自己的两个 bug

`tools/cpu_by_path.py`：按路由拆 CPU/次（每条用不同查询串绕开页面缓存，CPU 取自 `/proc/<pid>/stat`）。

**第一次跑出的数字是荒谬的**（导出 76 s/次、多条路由 0/3 成功）——原因是我第 23 轮给扫描端点加的每客户端预算：工具从 127.0.0.1 发请求，
**所有探针共用一个桶**，第 13 个起全是 429。已改为每条请求带不同的 `X-Forwarded-For`，并统计 429。

第 29 轮的 `cpu_per_request.py` 同样先错了两次（UTC/本地时间差 8 小时；无权限被记成 0 次请求）。**三次都写进了 `LEARNINGS.md`。**

## 3 · 仍然成立的核心数字

```
medradar-radar-web · 60s 窗口 · 2 核
  CPU 28.9s = 单核 48.2% / 整机 24.1%
  该窗口内服务请求 38 次 · 每次 760.5 ms CPU
```

一小时 832 次请求、568 个不同 URL；两个"爬虫"只占 173 次（3 次/分）。**负载是全体请求的合计成本，不是爬虫打满。**

## 4 · 自审的局限

- 仍是**自审**，没有独立复核；
- 本轮只做了"停机有上限 + 看门狗更快"两件事，**没有**降低每次请求的 0.76–1.2 s CPU——那是真正的工作量，留给后续轮次；
- `cpu_by_path` 的按路由结果在本轮被 429 污染过，**修正后尚未在安静窗口跑出一份可引用的完整基线**，这是下一轮的第一件事。
