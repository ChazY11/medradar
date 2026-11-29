# 收尾记录 — 第 200 轮，四条目标的证据

写于 2026-11-29。每一条都是**当场实测的数字**，不是设计意图。

## ① 公网可达，且从中国境内可用

**两条入口，各有各的网络，各自实测**：

```
localhost.run   https://61059e51d37fac.app.lhr.life          （出站 ssh；中国境内可达）
Cloudflare      https://ranking-figures-presents-holiday.trycloudflare.com   （海外可达，中国境内不可达）
```

两条入口 × 七个关键页，全部 200：

| 页面 | localhost.run | Cloudflare |
| --- | --- | --- |
| `/` | 200 / 0.69 s | 200 / 0.78 s |
| `/device?q=INFINITY` | 200 / 0.74 s | 200 / 0.54 s |
| `/sources` | 200 / 0.87 s | 200 / 0.60 s |
| `/ops` | 200 / 1.43 s | 200 / 0.46 s |
| `/areas` | 200 / 0.82 s | 200 / 0.45 s |
| `/map` | 200 / 0.95 s | 200 / 0.56 s |
| `/compare` | 200 / 0.61 s | 200 / 0.49 s |

选型过程与代价写在 `DECISIONS.md` 第一节：这台机器只对外开 22（80/443 四条组合实测超时），trycloudflare 的
anycast 在中国取不到，所以中国境内那条必须是出站 ssh。

## ② 口令门禁与只读约束

```
无凭据访问 /            401
错误口令                401
POST/PUT/DELETE/PATCH   405（全部方法）
数据库以 mode=ro 打开    attempt to write a readonly database
```

8791 只绑 `127.0.0.1`，对外只经隧道。第 193 轮发现的两个 root 身份 `http.server`（0.0.0.0:9000 / 8888）已终止，
`tools/host_audit.py` 现在白名单外即失败；当前 4 个非环回监听全部有理由（ssh、腾讯 agent ×2）。

## ③ 每轮一个产品能力，每轮都验证、部署、跑测、提交推送

```
207 轮区间内提交      每条都跑全量测试（当前 2081 passing, 2 skipped, 297 subtests）
19 次自我审计        docs/radar/AUDIT_01.md … AUDIT_19.md
部署                  每一轮覆盖解包 → 重启 → HTTP 实测；戳记 f210f26
```

审计留下的最有价值的三条（其余见各 AUDIT 文件）：

1. **审计十七**：`field_trend` 与现场计算用两个阈值，页面彼此矛盾 → 一个阈值一份表；
2. **审计十八**：物化计数冻结而实时计数在旁边，同一事实两个数 → 实时覆盖物化，且由数据自己说明年龄；
3. **审计十九**：让产品"公网+每晚更新"的两个单元只存在于服务器上；`DEPLOYED_SHA` 停在 37 个提交之前；一个拼错
   的重名单元与正确的那个同时抢一个地址文件。

## ④ 诚实规则

- **缺口带原因**：`没有数据` / `没抓` / `集团级` 三种字样，各带原因码（`DECISIONS.md` 第三节）。
- **搜索来源不冒充申请人记录**：`/sources` 专利行写明「另有 19 个组织只是检索命中，申请人字段写的不是它，按口径不计」。
- **集团级匹配标注**：同一名字下多个 DUNS 与多个法人的两种情形分别措辞，且拒绝相加（第 176–183 轮）。
- **上限要说**：510(k) 语料显示 `≥60,000（只数到这里）`，不是"60,000 个文件"。
- **跑不起来就说跑不起来**：自检六项，工作机上的主机专属项报 `skip + 原因`，从不报 pass。

## 当前机器状态（一次命令）

```
[ok] deploy drift   18 files checked, 0 drifted
[ok] deploy stamp   release 目录 25.4 小时前更新
[ok] ops doc        生成段与来源一致
[ok] host audit     4 个非环回监听，0 个没有解释
[ok] store probe    0 silent of 4 pages · 2 silent of 4 helpers（helper 返回空是文档化行为）
[ok] quiet report   pipeline ok
```

## 这一轮自己修掉的最后一个缺陷

`/device?q=INFINITY` 返回 200 与介绍页、无结果、无解释——参数名其实是 `query`，而 `q` 是人的直觉（`/search` 与
`/compare` 都用 `q`）。现在 `q` 是别名，实测同一 URL 返回档案页：`Vibrance® Pelvic Trainer`，8 行，含 DUNS，
0.74 s。

**发现它纯属运气**：收尾核对时我自己打错了参数。这说明"静默忽略未知参数"这类行为仍然是最难被测试抓住的一类，
下一个维护者应当优先用真实 URL 而不是生成的 URL 做核对。
