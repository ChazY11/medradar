# MedRadar 缺陷、研究工具与改进建议

## 实测缺陷与边界

| 编号 | 实测现象 | 研究影响 | 可复用改进建议 | 状态 |
|---|---|---|---|---|
| MR-B-001 | `/api/radar/health` 返回 502，研究目录和部分档案 200 | 不能用健康接口证明系统状态，也不能因局部可用推断全站健康 | 研究元数据分别记录页面状态和健康接口状态；部署后复验 | 已记录，未改生产 |
| MR-B-002 | EnSite、Affera、MitraClip、WATCHMAN、XIENCE、IVUS 在研究目录无直接命中 | 站内无法独立支撑十篇产品级研究 | 建立品牌/别名到 K/P 号的人工审核种子表，优先补已有 FDA 原件的产品档案 | 已记录，候选身份已外补 |
| MR-B-003 | MAUDE 以 PMA 号查询可能无匹配，品牌查询有记录 | 只用 PMA 字段会形成“无安全记录”的假空结果 | 安全检索并行 PMA、品牌、型号、UDI、厂商与 product code，展示查询式和覆盖限制 | R01 已应用 |
| MR-B-004 | accessdata 直取 PDF 被反自动化拦截；浏览通道可读原件 | 批量归档与正文抽取不稳定 | 保留真实 HTTP 状态和浏览通道来源，禁止把 404 Apology 当文件不存在；增加有界、可审计的后备提取器 | 已记录，未绕爬 |
| MR-B-005 | 不同公开摘要对 FARAPOINT 电极参数存在冲突 | 自动参数抽取可能串代际或串产品 | 参数必须绑定型号、补充批准、当前 IFU、原文页码；冲突同时展示而非择一静默覆盖 | 待当前 IFU 复核 |
| MR-B-006 | 开放检索中公司营销、监管事实和临床结论容易混写 | 可能夸大技术优效 | 元数据固定 `regulatory_clearance`、`clinical_effectiveness`、`engineering_metric`、`commercial_outcome` 四类 claim，分别验收 | 本研究模板已应用 |

## 已形成可复用资产

- `tools/acquire_regulatory.py`：产品级 PMA/510(k) 身份、补充记录与 MedRadar 档案快照采集，保留请求 URL、时间和错误。
- `tools/acquire_clinical_safety.py`：按产品获取 ClinicalTrials.gov、文献与安全记录；PMA 空结果不解释为无事件。
- `tools/render_echarts.js`：关闭动画的确定性 ECharts PNG 渲染，避免首帧近似零值被截图。
- `tools/build_pdf.py`：完整 Markdown → 内嵌 CSS 的 HTML → PDF → 全页联系表，解决本地 CSS CORS 导致的 Paged.js 空输出。
- `verifier/v1/`：十篇交付、证据、图表、PDF、元数据与隔离边界验收；每次结果追加保存。

## 后续产品建议

1. 为深度报告建立 `external_research_report` 只读接入层，字段复用本批 `medradar.research.metadata.v1`，不要在现有九节档案里塞入长文。
2. 证据链接应保存产品 ID、补充号、原文页码/字符区间、访问通道和快照哈希；原始 PDF 未保存时不得伪造 SHA。
3. 研究页增加“监管批准 / 临床有效性 / 工程指标 / 商业成功”四分法及企业自述标记。
4. 建立品牌—型号—提交号—UDI 的别名审核工作台，优先解决本批零命中主题。
