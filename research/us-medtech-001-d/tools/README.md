# 研究自动化与复用说明

本目录把 001-D 的高频工作沉淀为只读、可复现的小工具。所有脚本默认不修改 MedRadar 生产数据库、不触发 research-refresh、不部署，也不绕过付费或访问控制。

## 工具清单

| 脚本 | 用途 | 输入 | 输出 |
|---|---|---|---|
| `collect_evidence.py` | 检索 MedRadar 生产研究索引，保存命中、档案文本、链接和缺口 | 查询词列表 | `medradar-production-snapshot.json` |
| `fetch_fda.py` | 下载 FDA 510(k) PDF，使用明确研究 UA，转文本并记录哈希和失败 | K 号列表 | PDF、TXT、`manifest.json` |
| `fetch_sec.py` | 读取 SEC ticker、10-K 与 R&D XBRL 事实 | 股票代码 | `sec-rd-snapshot.json` |
| `fetch_pubmed.py` | 通过 NCBI E-utilities 保存 PMID、标题、摘要、DOI 和查询命中数 | PubMed 查询式 | `pubmed-snapshot.json` |
| `build_sources.py` | 生成每份报告的结构化来源 JSONL | 人工审核后的来源定义 | `Rxx.sources.jsonl` |
| `make_assets.py` | 生成统一风格的技术结构图、时间轴和监管分布图 | 已核对节点和日期 | 21 幅 PNG／SVG |
| `make_simple_svg.py` | 从已审核元数据生成轻量、可编辑矢量图 | 同上图表元数据 | 21 幅轻量 SVG |
| `render_reports.py` | 将完整 Markdown 投影为 HTML，再经 kimi-pdf HTML 路线生成 PDF | R01–R10 | HTML、PDF、渲染日志 |
| `build_index.py` | 生成研究索引、MedRadar 适配记录和文件哈希 | 报告与来源文件 | `research_index.json`、`research_records.jsonl` |

## 复现顺序

PDF 渲染依赖先安装到项目内，避免依赖沙箱全局环境：

```bash
python3 -m pip install --target tools/vendor markdown beautifulsoup4 requests
```

然后执行：

```bash
python3 tools/collect_evidence.py --output sources/medradar-production-snapshot.json
python3 tools/fetch_fda.py K262393 K253520 K232808 --output sources/fda
python3 tools/fetch_sec.py GEHC HOLX DHR ABT TMO BFLY --output sources/sec-rd-snapshot.json
python3 tools/fetch_pubmed.py --query 'photon counting CT deep silicon' --limit 5 --output sources/pubmed-snapshot.json
python3 tools/build_sources.py
python3 tools/make_assets.py
python3 tools/make_simple_svg.py
python3 tools/render_reports.py R01 R02 R03 R04 R05 R06 R07 R08 R09 R10
python3 tools/build_index.py
```

## 依赖与开源资源

- **FDA AccessData**：原始 510(k)／PMA 文件，是设备身份、适用范围与申报性能的主证据。
- **NCBI E-utilities**：PubMed 元数据与摘要，使用频率限制，避免把搜索命中数当系统综述样本。
- **SEC EDGAR / XBRL**：公司年报和研发事实，保留财年、 accession 和公司总额口径。
- **pdftotext**：版式保持的 PDF 文本抽取，用于定位原句；不保证表格结构完全还原。
- **Requests / BeautifulSoup**：只读网页采集与结构化。
- **Matplotlib**：确定性生成技术结构图、时间轴和统计图。
- **kimi-pdf / Playwright / Paged.js / pypdfium2**：PDF 生成和逐页视觉验收。

## 数据纪律

1. 每条来源记录 `origin=medradar|external`，站内无命中只记 `production_gap`，不写“没有”。
2. 厂商、FDA、SEC、独立论文、拆解与召回分类型，比较结论至少回到一种非厂商证据。
3. 保存下载时间、URL、状态、SHA-256 和文本抽取失败；站点拒绝访问不等于文件不存在。
4. 财务数字保留公司、财年、 accession 与公司整体／部门口径；不将公司研发总额分配给单一产品。
5. 论文保留 PMID、研究设备、样本、参考标准和用途；早期型号研究不得冒充当前型号验证。
6. 生成的图是公开证据的概念投影，不是未公开物理布局或 BOM。

## 建议沉淀为 MedRadar 研究 Skill 的固定步骤

`定义产品与版本 → 站内证据快照 → 原始监管文件 → 独立临床／物理论文 → SEC 与专利 → 证据冲突表 → 报告 → 链接与 PDF 验收 → 结构化回写候选`。

每次运行先写验收，失败记录追加保留；来源和图表由脚本生成，正文结论仍需人工审核。这样可以复用采集与验证，不复制报告结论。
