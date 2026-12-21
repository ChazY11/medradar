# Syngo Carbon Space (VA4) — 医疗器械技术档案

> 质量状态：verified · Founder 2026-12-22 批量批准；自动质检 draft_passed；证据等级 C；非独立临床复核

## 摘要
本文件为 K263048 的 510(k) 许可函及摘要节选，涉及器械为 Siemens Healthineers AG 的 Syngo Carbon Space（VA4），属于 21 CFR 892.2050 项下的医用图像管理与处理系统（Class II，产品代码 LLZ）。该器械为纯软件医疗器械，安装于经验证的通用 IT 硬件上，用于在医疗机构内（如放射学、核医学、心脏病学）显示、渲染和/或后处理医疗数据。该软件基于客户端-服务器架构，服务器负责处理与渲染来自连接模态设备的数据，客户端提供交互式图像查看与处理的用户界面。FDA 认为该器械与已上市 predicate（Syngo Carbon Space VA30A，K230561）实质等同。

## 预期用途
Syngo Carbon Space 为纯软件医疗器械，预期安装于推荐的通用 IT 硬件上（硬件本身不属于医疗器械），用于支持受训医疗专业人员对医学图像进行审阅与分析；软件在放射学中用于阅片，并在医疗机构内用于图像与结果的分发。

## 技术说明
Syngo Carbon Space 为纯软件医疗器械，仅以下载方式交付并安装于满足最低软硬件要求的通用 IT 硬件上；基于客户端-服务器架构，服务器处理并渲染来自连接模态设备的数据，提供图像处理与临时存储等中心服务，客户端提供交互式图像查看与处理的用户界面，可安装于任何与服务器网络连接的工作场所。软件提供放射学阅片工作区，支持医学图像数据与文档的显示，连接诊断性与非诊断性智能工作工具，支持 DICOM 与非 DICOM 对象，并可与放射信息系统（RIS）互操作以支持客户特定工作流程；支持多种显示器配置，可通过连接不同显示器类型适配多种图像类型。主题器械与 predicate 共享相同的基础科学技术。

## 关键参数
- 当前公开 510(k) Summary 未提供可逐字核验的数值参数。

## 组成部分
- Server（服务器）：处理并渲染来自所连接模态设备的数据，提供图像处理与临时存储等中心服务。
- Client（客户端）：提供用于交互式图像查看与处理的用户界面，可安装在并启动于任何与该服务器有网络连接的工作场所。
- Intelligent work tools（智能工作工具）：由诊断性与非诊断性软件元素组成，用于便于访问所需数据、访问外部工具并生成可执行的结果。
- Lesion Quantification Algorithm（病灶量化算法）：在 predicate 设备中接受过体模与阅片者研究；本研究评估其在本器械中的适用性，结论是经少量设计缓解措施可整合入本器械，算法及其性能无变更。

## 原始依据
- [K263048 510(k) Summary (FDA public PDF)](https://www.accessdata.fda.gov/cdrh_docs/pdf26/k263048.pdf)（C）
- [openFDA 510(k) K263048 监管记录](https://api.fda.gov/device/510k.json?search=k_number:%22K263048%22&limit=1)（C）
- [openFDA UDI 查询 Syngo Carbon Space (VA4)](https://api.fda.gov/device/udi.json?search=Syngo+Carbon+Space+(VA4))（C）
- [openFDA 召回查询层（K263048）](https://api.fda.gov/device/recall.json?search=k_numbers%3A%22K263048%22&limit=5)（C）
- [openFDA MAUDE查询层（K263048）](https://api.fda.gov/device/event.json?search=device.k_number%3A%22K263048%22&limit=3)（C）

## 未知与边界
- 节选中未给出任何带数值与单位的定量器械规格（如分辨率、显示器规格、数据容量、处理速度等），故 key_parameters 为空。
- 具体的“最低硬件与软件要求”内容未在节选中列出。
- Predicate 设备上体模与阅片者研究的样本量、结果数值及所述“ drawbacks/limitations”具体内容未提供。
- 未提供软件验证与确认测试项目清单、接受准则及具体测试结果数值。
- 网络安全考虑均在提交文件的 Section B 中，节选未包含其内容。
- 文本中第 4 页为空白，第 3 页仅为许可函结尾与签署信息，未提供器械技术信息。
- 适应证书（Indications for Use enclosure）本身未在节选中完整出现，仅在第 6 页以“Indications for Use”条目给出表述。
- 未进行独立临床/工程复核；本案为公开 510(k) Summary 自动抽取 + Founder 批量人工批准（C 级证据）
