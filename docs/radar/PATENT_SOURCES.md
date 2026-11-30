# 专利线：全部候选源的实测结论

写于 2026-11-30（第 200 轮之后的新一段，round 1）。目的：把专利覆盖从 **365 条真实申请人记录 / 129 个受让人**
提上去，先弄清**哪些源在这台机器上真的能用**——否则"扩量"只是换一种方式卡住。

复现：`python3 tools/patent_sources.py`

## 零、这一页的结论先说：卡住了，需要一次运营动作

八个候选源在这台机器上逐条实测过（`tools/patent_sources.py`），全部被拒或在解析层面不通，因此**专利申请人口令记录停在
365 条、受让人 129 个**，从第 19 轮到第 31 轮一条没动。这不是进度慢，是源头没开。

三条路任选一条走通，覆盖就会开始增长：

1. **EPO OPS 的 OAuth key**（最接近可用）：在其开发者门户注册应用、拿到 consumer key / secret，填进部署环境的
   `OPS_CONSUMER_KEY` 与 `OPS_CONSUMER_SECRET`。这个域名从这里可解析、有免费档，目前只缺凭据。
2. **换一台能访问 patents.google.com 的机器**跑一次抓取，把结果库带回：被拒的是这个机房的出口，不是代码。
3. **一份离线专利数据**（USPTO bulk 或任何带申请人字段的导出）：导入脚本已经能读，缺的只是数据本身。

**2026-11-30 的变化，两次都记下**：上午复测 Google Patents 正常（单家 18 页 174 条、35 秒），说明"这个数字不会变"
不准确；同日 14:09 再跑，**26 次翻页后开始 503，连上午成功的名字也被拒，25 分钟后仍未恢复**——所以它可抓但有突发上限，
不是"永久封"，也不是"随便抓"。夜间因此改成 2 家 × 12 页、失败即停（24 次请求/晚，仍低于实测 26 次的突发阈值）。第 73 轮复测：12 页单家写入 120 条、23 秒；同一家重跑时 `net_applicant_rows` 为 0，因为写入计的是写操作、不是新增——这也是账本现在同时记 `written` 与 `net` 的原因。

这也是为什么 EPO OPS 的 key 仍然值得要：它是有配额的正式接口，不需要靠猜对方什么时候会拦。

在任一条走通之前，页面上的数字不会变；`/sources` 的专利块现在把这件事写成「卡住了，需要你做一件事」，而不是「还在补」。

## 离线路径：已验证（2026-11-30）

"给一份全量导出就能吃下"这句话，在验证之前只是建议。用两份最小样例（3 行专利、3 行申请人，打成 zip）跑通：

```
import_tables(store, g_patent.tsv.zip, g_assignee_disambiguated.tsv.zip)
  → bulk_patent 2 行（缺 patent_id 的那行被跳过并计数，不是静默丢弃）
  → bulk_patent_assignee 3 行，重复导入后仍是 3 行（主键 patent_id + assignee_id）
  → 读取端 patents_for_assignee("Zimmer Biomet") 返回 2 件
```

跑通时撞到三个**格式事实**，不跑就不会知道：

| 事实 | 后果 |
| --- | --- |
| 文件是 **TSV**，不是 CSV | 用逗号写会被 schema 直接拒绝（`missing required column(s) ['patent_id']`） |
| 申请人表必须有 `assignee_id` | 主键是 (patent_id, assignee_id)，缺列同样被拒 |
| `assignee_type` 是**数字码**（1=申请人、2=受让人） | 页面用的判定是 `<> 'query_matched'`，对数字码与 Google 那一路的单词都成立，两条来源因此落在同一人群里 |

挂上真实导出即可导入，无需改代码。

## 实测表

| 源 | 判定 | 需要 | 依据 |
| --- | --- | --- | --- |
| Google Patents (`xhr/query`) | **可用但会突发限流** | 无凭据 | 11-29：HTTP 503。11-30 上午复测正常，单家 18 页 → 174 条 / 35 秒（0.5 rps）。**同日 14:09 再跑：26 次翻页之后开始 503，连上午成功的名字也一样，25 分钟后仍 503。** 结论：能抓，但一个突发不能超过约 20–26 次请求，之后要降温 |
| PatentsView（`search.patentsview.org`） | **no-dns** | key **且**能解析 | NXDOMAIN：本机 resolver、1.1.1.1、8.8.8.8、DoH 一致 |
| PatentsView legacy（`api.patentsview.org`） | **no-results** | — | 200 但返回官网 Angular 页（2025 年 5 月已退役） |
| EPO OPS（`ops.epo.org`） | **needs-key** | OAuth key | 403 Fair Use；**域名可解析（34.120.53.27）** |
| WIPO PATENTSCOPE | **no-results** | — | 200 是搜索表单（JSF 需 POST + viewstate），不是结果页 |
| Espacenet | **needs-key** | 会话 | 403 |
| Lens.org | **unreachable** | token | 405 |
| USPTO bulkdata | **no-dns** | A 记录 + 多 GB 文件 | NODATA：名字存在，这里没有地址 |

**八个源，现在零个可用。**

## 为什么这条结论重要

`needs-key`、`blocked`、`no-dns`、`no-results` 是四种不同的问题，修法完全不同：

- **needs-key**（EPO OPS）：拿到一个 key 就能用，是**运营动作**；
- **blocked**（Google）：买什么都不能用，换 IP 或换源才行；
- **no-dns**（PatentsView / USPTO bulkdata）：**即使有 key 也不通**，因为域名在这里解析不出来——所以"申请一个
  PatentsView key"在这台机器上是无效动作，必须先解决解析；
- **no-results**（legacy / PATENTSCOPE）：接口形状变了，需要构造 JSF POST 或已退役。

把它们混成一句"抓取失败"，就会去做一件无用的事（花钱拿 key，仍然不通）。

## 下一步该选哪条

**首选 EPO OPS**：唯一"域名可解析 + 有公开免费档（约 4 GB/月）+ 提供 `pa=` 申请人检索"的源。需要运营方在 EPO
注册后提供 `OPS_CONSUMER_KEY` 与 `OPS_CONSUMER_SECRET`（OAuth2 client credentials）。仓库里已有
`tools/ops_patents.py` 与 `medradar/radar/patents_ops.py` 的骨架，接上 key 即可跑。

**备选 USPTO bulkdata**：需要先确认它在本网络的可达 IP（NODATA 说明名字在，只是没有 A 记录），且是 GB 级全量
文件——一次性投入大，但不需要额度。

**不选**：PatentsView（no-dns，key 无用）；Google Patents（blocked）。

## 在拿到 key 之前，这条线怎么诚实

- `/sources` 与 `/ops` 继续显示真实数字：394 件专利 / 1,046 条受让人记录 / **365 条 applicant** / 681 条
  `query_matched`（检索命中，按口径不计）——**这个区分已经在代码里，不在文档里**。
- 受让人覆盖 129 / 12,537 labeler ≈ **1.0%**，页面必须照实写。
- 不因为"想更好看"而把 `query_matched` 算进申请人记录。

## 复现命令

```
python3 tools/patent_sources.py          # 表格
python3 tools/patent_sources.py --json   # 机器可读
```

判定与依据来自 `tools/patent_sources.py` 的 `verdict()`，它对 **200 但无记录** 的响应不会给 `ok`——这道判断是
2026-11-30 加的，因为 `api.patentsview.org` 与 PATENTSCOPE 都会回 200 却不是数据。
