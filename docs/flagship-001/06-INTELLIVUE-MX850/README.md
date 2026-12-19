# FLAGSHIP-001-06 · Philips IntelliVue MX850 初始身份与规格档案（v0.1）

## 1. 精确身份（A 级）
- 制造商：Philips Medizin Systeme Böblingen GmbH。
- 品牌/型号：IntelliVue Patient Monitor MX850；510(k) 型号 **866470**。
- UDI-DI：**00884838070790**（GS1 Primary）。
- FDA 510(k)：K210906（2021-10-07）、K231671（2023-12-19）、K221348（2023-02-03）、K251702（2025-11-10）；Product Code **MHX**。
- UDI 属性：public version 2024-12-20；MR Unsafe；非无菌；非 single-use；Rx。

## 2. UDI 描述（A 级）
- 光学贴合 22 英寸（547 mm）LCD (TFT) 宽屏，投射电容触摸；
- 兼容多种测量模块与测量服务器；
- 标配：100BaseT LAN、RS232、4 个 USB、基本护士呼叫继电器、模拟 ECG 同步输出；
- 2 个 MSL 连接器，可连接最多两个 FMX-4 模块架（并行或串行）；
- 显示屏前方内置 RFID Contactless ID and Communication 模块。

## 3. 官方页面规格片段（C 级）
| 参数 | 数值 |
|---|---|
| 显示屏 | 22 英寸宽屏，1920×1080，Full HD pCAP |
| 波形数 | 最大 16 |
| 模块架插槽 | 最多 8（配 2 个 FMX-4） |
| 最大重量 | 11 kg（24.3 lb） |
| 尺寸（宽×高×深） | 544×388×217 mm（21.4×15.3×8.5 in） |
| 端口 | 100BaseT LAN、RS232、4×USB、护士呼叫、模拟 ECG 同步、2×MSL |

## 3.0 20 分钟深读
- 完整深读稿：[deep-read-20min.md](deep-read-20min.md)（基于 X01/X03/X05/X06/X07/X08/X09；含两条风险链、规格、K210906变更、研发问题与未知项）。

## 3.1 2026-12-20 官方页面与宣传册核验
- 核验官网：原 `acc.philips.co.uk` 链接返回 not-found 模板；改用并抓取 `https://acc.philips.no/healthcare/product/HC866470`（HTTP 200），Specifications 区块确认 22 英寸/1920×1080/Full HD pCAP、16 waves max、Up to 8 module rack slots with 2 FMX-4 racks、2 independent displays（混合 Active Display/XDS，LAN 加密）、cybersecurity measures。
- 取得 Philips 官方 2 页宣传册《Patient monitors IntelliVue MX750 IntelliVue MX850 — Build the foundations for cybersecure remote monitoring and diagnosis》（Apr 2022，文档号 4522 991 72911；2,827,270 bytes）：p1–2 声明与 PIC iX 端到端加密、PIC iX Web/Mobile、XDS、Active Display、Philips Medical Tablet 远程连接、IntelliBridge/Capsule 互操作、iPC Windows 应用。上述均为 C 级厂商声明，不等同独立安全/临床验证。

## 4. 待办
- 取得 Philips IFU/技术数据原文页码并升级 C 级规格为 A级；
- 测量模块/FMX-4 配置、报警/软件版本；
- MAUDE/召回、专利/竞品、临床/工程验证、商业战略。

## 5. 上市后（2026-12-19 更新）
- MAUDE MX850 total 23：Injury 1 / Malfunction 22 / Death 0；不是故障率。
- 召回 Z-0870-2026：866470/UDI00884838070790，全部序列号，监测仪未报警风险，Use error，1,913,441 units，Open Classified；详见 postmarket-maude-recall.md。


## FLAGSHIP-002 第2轮前端交付（2026-12-19）
- [research-package-v1.json](../../data/flagship/06-INTELLIVUE-MX850.research-package-v1.json)：系统规格、K210906换代变更、Z-0870-2026、FSN 2025/2026两条风险链、3层展示、3个研发问题。
- [media-index.json](../../data/flagship/06-INTELLIVUE-MX850.media-index.json)：官方页、K210906、召回与FSN PDF、IFU链接（403）、原创重绘建议。
- [publication-v1-zh.md](publication-v1-zh.md) / [publication-v1-en-summary.md](publication-v1-en-summary.md)。

## 3.2 PubMed 检索复核（2026-12-20）
- 精确查询 IntelliVue MX850：47 条；主要为临床研究将 MX850 作为监护/数据采集设备（如报警激活、围术期低血压、脉搏血氧研究），不是产品级诊断/算法验证。
- 查询 IntelliVue AND MX750：0 条。
- 结论不变：无 IntelliVue MX850 产品级独立临床/算法验证；K210906 为安全/实质等同 510(k)，不等于临床优效；MAUDE/召回/FSN 仍是独立安全信息，不能被使用性研究替代。

## 2026-12-20 官方产品页补充
- 官方 Philips HC866470 页面（HTTP 200）确认：最多2路独立显示（Active Display/XDS，LAN 加密）；视频/报警可经 LAN 加密传输；原生 web app（有无 iPC 均可）；RFID 用户认证、证书节点认证、网络数据/报告/文件系统加密、原生 Citrix 客户端。
- 已以 X03（C 级）新增 2 条 key_parameters；未改变既有 A 级监管/召回证据。
