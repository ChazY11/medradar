# tools/probes — 测量脚本

这些脚本**只测量，不写库**。它们存在的理由：每一个都在回答一个「这个数据源到底能不能用」的问题，而答案不能靠读代码得到。

| 脚本 | 回答什么 | 怎么跑 |
| --- | --- | --- |
| `audit-modules.py` | 指令 §3 点名的模块在仓库里的真实规模、import 次数、死代码 | `python -X utf8`，仓库根 |
| `probe-fda-metadata.py` | openFDA 的 510(k) / PMA / classification / udi 各端点能不能用，命中总数多少 | `python`，需要出网 |
| `probe-fda-pdf.py` | FDA 技术文件 PDF 能不能下载，目录规则是什么，字节数与页数 | `python`，需要出网 |
| `probe-pdf-text.py` | 下载的 PDF 能不能提取正文，指令点名的十二个技术段落命中几个 | `python` + 服务器上的 `gs` |

## 2026-12-10 首次运行的读数

```
510k 按申请人 Boston Scientific   total=880
510k 全库                          total=176,902
PMA  按申请人 Boston Scientific   total=6,813
分类                               total=7,106
UDI  查 FARAPULSE                  404（openFDA 的 udi 索引不含它）

PDF 下载 4/4 成功，目录规则 pdf<YY>/<K号>.pdf
P230035 (PMA,  49 页)  提取 251,066 字符 · 技术段落命中 7/12
K263827 (510k,  8 页)  提取  22,329 字符 · 技术段落命中 8/12
K213506 (510k, 12 页)  目录规则对旧号同样成立
```

`probe-pdf-text.py` 找的十二个段落（指令 §4 点名）：

```
Technological Characteristics · Principles of Operation · Device Description ·
Substantial Equivalence · Performance Testing · Bench Testing · Biocompatibility ·
Sterilization · Clinical Studies · Materials · Predicate Device · Indications for Use
```

## 边界

**不要**把这些脚本接进定时任务或生产路径。它们的作用是留证据，不是干活。

**不要**把它们的输出当成产品数据。它们证明「这条路走得通」，不证明「已经走了」。
