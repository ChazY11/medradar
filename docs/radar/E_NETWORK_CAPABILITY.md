# E 网络（知识产权）能力现状

生成时间：2026-12-11T06:41Z · 由 `python tools/patent_sources.py --markdown` 生成，**不要手工编辑**（下次重跑会覆盖）。

本机实测：**8 个源，0 个可用**。

| 源 | 判定 | 需要 | 依据 |
|---|---|---|---|
| Google Patents (xhr/query) | `blocked` | nothing | HTTP 503 - 源拒绝这台主机 |
| PatentsView API (api.patentsview.org) | `no-results` | an API key | HTTP 200 但没有记录（可能是表单页或跳转页） |
| PatentsView legacy api.patentsview.org | `no-results` | nothing (retired 2025) | HTTP 200 但没有记录（可能是表单页或跳转页） |
| EPO OPS | `needs-key` | an OAuth key | HTTP 403 |
| WIPO PATENTSCOPE | `no-results` | nothing (but a JSF POST form) | HTTP 200 但没有记录（可能是表单页或跳转页） |
| Espacenet | `needs-key` | a session | HTTP 403 |
| Lens.org | `needs-key` | an API token | HTTP 403 |
| USPTO data.uspto.gov | `no-results` | multi-GB files | HTTP 200 但没有记录（可能是表单页或跳转页） |

## 判定的含义

* `ok` —— 现在就能取数；
* `needs-key` —— 缺凭据，是**操作员动作**，不是我们写错；
* `blocked` —— 源主动拒绝这台主机（例如 Google 对数据中心 503）；
* `gone` —— 域名已不存在（NXDOMAIN）：**候选网址过期，要换网址**；
* `no-address` —— 名字存在但没有地址（NODATA）；
* `no-results` —— HTTP 200 但拿不到记录（表单页/跳转页/已退役）；
* `resolver-error` —— 本机解析暂时失败，稍后重试即可。
