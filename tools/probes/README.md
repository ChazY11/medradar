# tools/probes — 测量脚本

这些脚本**只测量，不写库**。它们存在的理由：每一个都在回答一个「这个数据源到底能不能用」的问题，而答案不能靠读代码得到。

| 脚本 | 回答什么 | 怎么跑 |
| --- | --- | --- |
| `audit-modules.py` | 指令点名的模块在仓库里的真实规模、import 次数、死代码 | `python -X utf8`，仓库根 |
| `probe-fda-metadata.py` | openFDA 的 510(k) / PMA / classification / udi 各端点能不能用，命中总数多少 | `python`，需出网 |
| `probe-fda-pdf.py` | FDA 技术文件 PDF 能不能下载，目录规则是什么，字节数与页数 | `python`，需出网 |
| `probe-pdf-text.py` | 下载的 PDF 能不能提取正文，十二个技术段落命中几个 | `python` + `gs` |
| `probe-510k-gap.py` | 按年问 openFDA：每一年有多少 510(k)，与我们已有的差多少 | `python`，需出网 |
| `probe-510k-dates.py` | 能不能一次把 129,462 个编号的 decision_date 全拉下来（分页上限多少） | `python`，需出网 |
| `probe-pma-batch.py` | PMA 的 SSED 批量下载可行性 | `python`，需出网 |
| `probe-epo-publication-server.py` | EPO 欧洲专利公布服务器的 sitemap 通道是否真的无凭据可用 | `python`，需出网 |
| `probe-epo-url-shapes.py` | 同一份 EP 文件有几种 URL 形态，哪一种带书目数据 | `python`，需出网 |
| `probe-epo-xml.py` | `document.xml` 里到底有说明书、权利要求、附图还是只有书目 | `python`，需出网 |
| `probe-epo-medtech.py` | EPO 的通道能不能按 IPC 定向筛医疗器械，底率多少 | `python`，需出网 |
| `probe-epo-frontpage.py` | 第一次踩坑的记录：`document.html` 曾经是个 PDF 查看器包装页 | `python`，需出网 |

## 2026-12-10 的读数

### openFDA 元数据

```
510k 按申请人 Boston Scientific   total=880
510k 全库（1990-2026）             total=129,462
PMA  按申请人 Boston Scientific   total=6,813
分类                               total=7,106
UDI  查 FARAPULSE                  404（openFDA 的 udi 索引不含它）
```

`skip` 上限是 **25,000**（第 27 页返回 400），所以拉全量必须按年分片。

### FDA 技术文件

```
PDF 下载 4/4 成功，目录规则 pdf<YY>/<K号>.pdf
P230035 (PMA,  49 页)  提取 251,066 字符 · 技术段落命中 7/12
K263827 (510k,  8 页)  提取  22,329 字符 · 技术段落命中 8/12

用 gs -sDEVICE=txtwrite 提取，不需要装 Python PDF 库。
服务器有 gs(Ghostscript) 和 tesseract 5.3.4；没有 pypdf/PyPDF2/fitz/pdfminer/pdfplumber。
```

### EPO 欧洲专利公布服务器

```
robots.txt 公布 sitemap index，明确 Disallow: /linked-data/{id,doc,data,def,representation}/
sitemap index  2,443 个周 sitemap，1978-12-20 → 2026-12-09（48 年）
一周           4,813 份文件（每份在 sitemap 里占 pdf+html 两条 loc）
一份           document.xml 83,985 B —— 108 段正文 + 36 条权利要求 + 6 张附图引用

无 key、无注册、无登录。只存派生字段，不镜像语料。
IPC 可读可筛，8 份抽样里 A61* 命中 1 份（12.5%）。
```

完整判定见 [`docs/radar/OPEN_SOURCE_EPO_VERDICT.md`](../../docs/radar/OPEN_SOURCE_EPO_VERDICT.md)。

## 边界

**不要**把这些脚本接进定时任务或生产路径。它们的作用是留证据，不是干活。

**不要**把它们的输出当成产品数据。它们证明「这条路走得通」，不证明「已经走了」。
