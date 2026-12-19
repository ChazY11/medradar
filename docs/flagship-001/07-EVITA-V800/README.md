# FLAGSHIP-001-07 · Dräger Evita V800 初始身份与规格档案（v0.1）

## 1. 精确身份（A 级）
- 制造商：Drägerwerk AG & Co. KGaA。
- 品牌/型号：Evita V800 / **8422500**。
- UDI-DI：**04048675542148**（GS1 Primary）。
- FDA 510(k)：**K222024**，决定日期 2023-05-16；Device Name: Evita V800, Evita V600；Product Code **CBK**；Advisory Committee Anesthesiology。
- 后续 FDA 510(k)：**K253647**，决定日期 **2026-05-07**；Device Name: Evita (V800); Evita (V600)；Product Code CBK；Advisory Committee Anesthesiology；Traditional；openFDA 记录为 A 级，摘要通过 Innolitics 镜像（B 级）读取。
- UDI 记录：public version date 2026-07-20；MR Unsafe；非无菌；非 single-use。

## 2. 通气模式与治疗类型（Dräger 官方技术资料检索片段，C 级）
- 容量控制模式：VC-CMV、VC-SIMV、VC-AC、VC-MMV。
- 压力控制模式：PC-CMV、PC-BIPAP1/SIMV+、PC-SIMV、PC-AC、PC-APRV、PC-PSV。
- 治疗类型：有创通气（tube）、无创通气（NIV）、O2 治疗。

## 3. 关键参数（官方技术资料片段）
| 参数 | 数值 | 来源/等级 |
|---|---|---|
| 呼吸频率（成人） | 0.5–98 /min | Dräger technical data 片段，C |
| 呼吸频率（儿童/新生儿） | 0.5–150 /min | 同上 |
| 潮气量（成人） | 0.1–3.0 L（100–3000 mL） | 同上 |
| 潮气量（儿童） | 0.02–0.3 L（20–300 mL） | 同上 |
| 潮气量（新生儿） | 0.002–0.1 L（2–100 mL） | 同上 |
| 显示屏 | TFT LCD，18.5 in（469.9 mm），1366×768 | 中文 IFU 片段，C |
| 最大功耗 | 300 W | 中文 IFU 片段，C |
| 100V 最大电流 | 3.0 A；浪涌约 8–24 A peak | 中文 IFU 片段，C |
| 通气单元重量 | 约 16.5 kg（US 技术数据片段）；约 16 kg（中文 IFU 片段） | 冲突/版本差异保留 |
| 显示操作单元 | 约 7 kg | 中文 IFU 片段，C |
| 单元+显示 | 约 23 kg | 中文 IFU 片段，C |
| 台车 | 约 33–34 kg（不同文档） | 来源差异保留 |

注：重量数值在不同官方文档版本中略有差异，保留原文差异，不擅自选择；所有规格来自 Dräger 官方 PDF 的公开搜索片段而非完整原文（服务器请求 PDF 返回 HTTP 403）。

## 4. 已取得的原始来源
- openFDA UDI：型号 8422500、UDI 04048675542148、公司 Drägerwerk AG & Co. KGaA、产品码 CBK、MR Unsafe。
- openFDA 510(k)：K222024、2023-05-16、Evita V800/Evita V600、申请人 Draegerwerk AG & Co KGaA、Anesthesiology。
- Dräger 官方 IFU/技术数据 PDF（IFU_2680105_03_zh_delivery.pdf、evita-v800-pi-dmc-100381-en-us.pdf 等）：公开搜索片段已引用；完整 PDF 服务器 403，未取得原文页码。

## 5. 上市后（2026-12-19 更新）
- MAUDE 品牌 Evita V800 total 167：Injury 15 / Malfunction 152 / Death 0；不是故障率。
- 召回 Z-1691-2021（cfres187114/res87819）：Catalog 8422500，Software design，三类问题（重启、FiO2 报警、SmartCare/PS 暂停撤机），18 台，Terminated。详见 postmarket-maude-recall.md。

## 6. 待办
- 取得官方 IFU/技术数据 PDF 原文（浏览器/替代渠道）并升级为 A 级；
- 补体重/身高/管路配置、软件版本、附件与报警；
- MAUDE/召回、专利、竞品、临床/工程验证、商业战略；
- 确认型号/地区配置与非美国版差异。

## 7. IFU 技术数据升级（2026-12-19）
- 已下载 Evita V800/V600 SW 3.1n IFU 公开镜像 PDF（7.4MB，785KB 文本）；技术数据章节确认：通气单元约 16.5kg、显示单元约7kg、组合约23.5kg、台车约34kg；屏幕18.5in(469.9mm) 1366×768 电容触摸；O2 供压2.7–6.0 bar，峰值输入流量180 L/min，O2治疗入口流量最大10 L/min；GS500配置约180W。
- 旧中文片段16kg/23kg/33kg视为四舍五入或版本差异；以IFU 3.1n数值为准。


## FLAGSHIP-002 第3轮前端交付（2026-12-19）
- [research-package-v1.json](../../data/flagship/07-EVITA-V800.research-package-v1.json)、[media-index.json](../../data/flagship/07-EVITA-V800.media-index.json)、[publication-v1-zh.md](publication-v1-zh.md)、[publication-v1-en-summary.md](publication-v1-en-summary.md)。

## 7.1 20 分钟深读
- 完整深读稿：[deep-read-20min.md](deep-read-20min.md)（IFU 3.1n、V01–V12、K253647、召回/报警边界、研发问题与未知项）。

## 8. K253647 更新（2026-12-20）

- openFDA A 级记录：K253647，decision 2026-05-07，Evita (V800)/Evita (V600)，Draegerwerk AG & CO Kgaa，CBK，Anesthesiology，Traditional，510(k) Summary。
- 摘要镜像（Innolitics，B 级）Indications for Use：成人、儿童及新生儿（最小体重 0.4 kg）；需临时或长期呼吸支持；医院/医疗房间固定使用或院内患者转运；由合格受训医护人员使用。
- 摘要列出的增强：自动驱动压计算、可选分钟通气量报警来源、NTP 时间同步、软件更新支持服务器触发交付。
- 摘要称 K253647 的实质等同性依据为 bench testing（电气安全、EMC、报警系统、生物相容性、软件验证/确认等），未要求临床数据；这只是监管摘要事实，不代表临床优效。
- 官方 FDA K253647 PDF 本环境未下载；摘要采用 Innolitics 镜像（B 级）；原始 PDF 链接：https://www.accessdata.fda.gov/cdrh_docs/pdf25/K253647.pdf（需后续复核）。

## 8.1 PubMed 检索复核（2026-12-20）
- 精确查询 Evita V800 以及 Evita V600 OR Evita V800：均 0 条。
- 未识别 Evita V800 产品级独立临床/算法验证；K222024/K253647 仍为监管/bench testing 证据，K253647 摘要称未要求临床数据，不代表临床优效。

## 2026-12-20 官方 datasheet 页级补充
- 已下载并解析 Dräger Evita V800 datasheet（8 页，392,636 字节）：p2 模式/RR/VT/最大流量；p3 Pinsp/Pmax/PEEP/Psupp/FiO2；p5 最大流量180 L/min；p6 电源/电池（最大300W、内部电池30/15min等）；p7 屏幕1366×768、重量16.5/7/34kg等。
- V05 由 snippet-only 升级为官方 PDF 页级证据（仍为厂商资料 C 级）；新增 5 条 key_parameters（source_ids V05）。
