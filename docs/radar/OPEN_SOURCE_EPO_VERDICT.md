# OPEN SOURCE ACCELERATION — 第一项验收：EPO 欧洲专利公布服务器

**日期**：2026-12-10
**来源**：本仓库自身的历史分支，`18a75808`（HORIZON-001，PR #29），文件
`research/horizon/CONNECTORS/patents/epo_publication_server.py`（**1,000 行**）
**判定**：**通道真实可用，但要重写解析层，不能照搬那个 connector。**
**状态**：只做了验证，**未引入任何代码**。下面记录的是验证结论与下一步。

---

## 一、为什么查它

`device_view.py` 现在的专利一节只会说两件事：`patent_assignee_not_fetched`（没抓过）和
`patent_source_needs_credential`（要凭据）。`reference_slim.db` 的 `bulk_patent` 只有 991 行、4 列
（`patent_id · title · patent_date · patent_type`）—— 只有标题，没有摘要、没有权利要求、没有附图。

指令 §4 说「尤其优先复查 PR #29 中的 EPO 欧洲专利公布服务器及其他开放专利数据通道」。那份 connector 的
docstring 声称：

> 每个大专利 API（EPO OPS、USPTO Open Data Portal、PatentsView、Lens、Espacenet）都要 API key 或账号，
> 而 keyless 的老端点已被 WAF 退役。European Publication Server 是例外：EPO 在自己的 `robots.txt` 里
> 公布了一个 **sitemap index**……**无 key、无注册、无登录**。

如果这句话成立，那是我们专利线断掉的直接解法。

---

## 二、实测结果：这句话成立

四个阶段，全部用 `urllib` + 标准库，**没有引入任何依赖**：

```
1. robots.txt       https://data.epo.org/robots.txt                 200 · 1,220 B
    真的公布了 sitemap，并明确列出 Disallow: /linked-data/{id,doc,data,def,representation}/
2. sitemap index    .../publication-server/sitemap.xml              200 · 361,646 B
    2,443 个周 sitemap，从 sitemap.1978-12-20.xml.gz 到 sitemap.2026-12-09.xml.gz
    —— 48 年，每周一份
3. 一周的 sitemap   sitemap.2026-12-09.xml.gz                       200 · 298,095 B
    gzip 解压后 9,872,757 B  ·  这一周 9,626 条 <loc>  =  4,813 份文件（每份 pdf+html 两条）
4. 一份文件         .../EP4595857NWB1/document.xml                   200 · 83,985 B
    .../EP4595857NWB1/document.html                                  200 · 116,307 B
    .../EP4595857NWB1/document.pdf                                   200 · 538,334 B
```

**无 key、无注册、无登录，与 docstring 一致。**

## 三、`document.xml` 比 docstring 描述的 `document.html` 更好

docstring 说「每份的前页（`document.html`）带完整 INID 书目数据」。实测 `document.html` 的 INID **确实都在**：

```
(11) EP 4 595 857 B1
(21) Application number: …
(22) Date of filing: …
(43) Date of publication of application:
(54) WASTEWATER TANK AND CLEANING DEVICE
(72) Inventors:
```

但同目录下的 **`document.xml` 才是真正值钱的那个**。它是 EPO 自己的
`ep-patent-document v1.7.1` 格式，一份 83,613 字符的文档里有：

| 内容 | 实测 |
| --- | --- |
| 完整说明书正文 | `<description>` 里 **108 个 `<p>`**，逐段编号 `num="0001"` |
| 完整权利要求 | `<claim>` **36 个**，`<claim-text>` **52 个** |
| 附图 | `<figure>` 6 个、`<img>` 6 个 |
| 分类 | `<classification-ipc>` 2 条 |
| 引证 | `<patcit dnum="CN116269082A">` |
| 申请人 | `<snm>Domestic Electrical Appliance Co., Ltd.</snm>` |
| 文档身份 | `<ep-patent-document id="EP25153733B1" country="EP" doc-number="4595857" kind="B1">` |

**那正是指令 §5 要的「原始技术文献资产」**——不是摘要，是逐段正文加权利要求。

## 四、能定向拿医疗器械，不是只能随机抽

抽 8 份 `document.xml`，IPC 全部读出：

```
EP4595857  A47L 11/30  清洁设备
EP4410786  C07D 401/12 + A61P 11/00   医药用途
EP4568123  H04B 5/00
EP4407077  C30B 29/36
EP4597338  G06F 18/214
EP4408548  A63B 60/02
EP4328506  F24F 11/00
EP4603318  B60K 35/81

A61* 命中 1/8 = 12.5%
```

**筛 A61* 是可行的**，12.5% 的底率意味着每周 4,813 份里约 600 份与医疗相关。注意 `A61P` 是「医药用途」
（化合物用途），`A61B` 才是诊断/手术器械 —— **`MEDTECH_IPC` 那张表必须按用途分开，不能一律当器械。**

## 五、判定：不能照搬那 1,000 行

那个 connector 依赖 `hz.http` / `hz.schema` / `hz.timeq`（635 行）和 `hz/` 其余 13 个文件。它整体是
HORIZON-001 的证据流水线的一部分，带自己的一套 record schema 和 CLI，**与 `medradar.radar` 的
`observation`/`ledger` 模型不兼容**。指令 §4「禁止直接整体合并陈旧分支，必须选择性移植」正是指这种情况。

**要移植的是它的知识，不是它的代码：**

| 移植 | 不移植 |
| --- | --- |
| sitemap index 是唯一入口 | `hz.*` 那 16 个文件 |
| `document.xml` 才是数据源（它不知道） | 它自己的 record schema |
| A 文件用 INID 43、B 授权用 INID 45 —— **用 43 给 B 授权，会让 2024 的授权看起来像 2012 观测，差好几年** | `hz.timeq` 的 `classify_record` |
| `robots.txt` 明确禁止 `/linked-data/*`，必须绕开 | 它的 CLI |
| 许可证是 `open_no_explicit_licence`：只存派生书目记录，不镜像语料 | —— |

**另外 docstring 有一处与实际不符**：它说「前页 `document.html` 带完整书目数据」，而真正的结构化数据在
`document.xml`。照搬会拿到一个需要再解析一遍 HTML 的实现。

## 六、许可证

- **代码**：本仓库自己的历史文件，无第三方代码。
- **数据**：`open_no_explicit_licence` —— 官方公开专利公布，受
  [EPO 使用条款](https://www.epo.org/en/legal/terms-of-use)约束。**只存派生的书目与技术字段，不镜像语料，
  不再分发 PDF。**
- `robots.txt` 要求的礼貌：不建索引、只采样、不请求被禁路径。

## 七、下一步（写进 BACKLOG，不在这轮做）

1. **把 `document.xml` 的解析写成 `medradar/radar/patents_epo.py`**，输出进现有的 `observation`
   台账（`record_type="patent_grant"` 已经在 `RECORD_TYPES` 里），**不建平行库**。
2. **先只做 A61B / A61F / A61M 三类**（器械本体），`A61P`（医药用途）单独标记，不混进器械谱系。
3. **时间语义按 docstring 那条**：A 文件取 INID 43，B 授权取 45。
4. **回滚**：新模块单独一个文件，加一个 `--dry-run` 只解析不入库；生产走定时任务时与现有
   `scan_patents.py` 并存，出问题停 timer 即可。
5. **验收对象**：用 `FARADRIVE+ K263827`（Boston Scientific，2026-11-23）的申请人名去 EPO 检索，
   看能否找到它的欧洲同族。**这一条要等第 2 步做完才能测。**

## 八、本轮没有做的事

- 没有写那 1,000 行的移植版本。
- 没有测 `MEDTECH_IPC` 那张表的准确性（8 份抽样里 1 份 A61P，不足以判断）。
- 没有验证 `document.xml` 对 **A 文件**（申请公布）和 **B 授权**的结构差异 —— 只看了 B1。
- 没有接入生产。
