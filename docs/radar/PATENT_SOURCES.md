# 专利线：全部候选源的实测结论

写于 2026-11-30（第 200 轮之后的新一段，round 1）。目的：把专利覆盖从 **365 条真实申请人记录 / 129 个受让人**
提上去，先弄清**哪些源在这台机器上真的能用**——否则"扩量"只是换一种方式卡住。

复现：`python3 tools/patent_sources.py`

## 实测表

| 源 | 判定 | 需要 | 依据 |
| --- | --- | --- | --- |
| Google Patents (`xhr/query`) | **blocked** | — | HTTP 503 + Google "Sorry" 页：它拒绝这台机房 |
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
