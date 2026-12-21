# Geniant Cranial (Navigated Neurosurgical Positioning Robot) — 医疗器械技术档案

> 质量状态：verified · Founder 2026-12-22 批量批准；自动质检 draft_passed；证据等级 C；非独立临床复核

## 摘要
Geniant Cranial 是 Koh Young Technology 的导航神经外科定位机器人，监管分类为 21 CFR 882.4560 立体定向器械（Class II，产品代码 HAW）。本次 510(k)（K253856）针对 SW V3.2 新增的可选软件功能：在安装 Robot Tool Guide（RTG）或 Robot Tool Drive（RTD）时允许机器人移动，以提升工作流程效率。文本称其余系统功能、预期用途和既有安全特性未变。

## 预期用途
用于辅助定位解剖结构，并对器械夹持器或工具导向器进行空间定位与定向，供神经外科医生在开放或经皮手术中导航和引导兼容手术器械。

## 技术说明
软件以轴位、矢状位和冠状位显示透视方向内容；术前可创建并保存手术路径、创建和操作人体解剖 3D 模型；术中追踪特殊手术工具在患者解剖中的位置并持续更新图像中的工具位置，显示实际位置与路径同术前计划的关系并引导沿计划轨迹操作。

## 关键参数
- 当前公开 510(k) Summary 未提供可逐字核验的数值参数。

## 组成部分
- Robot Tool Guide (RTG)：机器人工具导向器，可在其安装状态下进行机器人移动（SW V3.2 新功能）。
- Robot Tool Drive (RTD)：机器人工具驱动器，可在其安装状态下进行机器人移动（SW V3.2 新功能）。

## 原始依据
- [K253856 510(k) Summary (FDA public PDF)](https://www.accessdata.fda.gov/cdrh_docs/pdf25/k253856.pdf)（C）
- [openFDA 510(k) K253856 监管记录](https://api.fda.gov/device/510k.json?search=k_number:%22K253856%22&limit=1)（C）
- [openFDA UDI 查询 Geniant Cranial (Navigated Neurosurgical Positioning Robot)](https://api.fda.gov/device/udi.json?search=Geniant+Cranial+(Navigated+Neurosurgical+Positioning+Robot))（C）
- [openFDA 召回查询层（K253856）](https://api.fda.gov/device/recall.json?search=k_numbers%3A%22K253856%22&limit=5)（C）
- [openFDA MAUDE查询层（K253856）](https://api.fda.gov/device/event.json?search=device.k_number%3A%22K253856%22&limit=3)（C）

## 未知与边界
- 未提供具体性能测试数值结果或台架测试数据。
- 未提供临床研究数据。
- 未列出具体 predicate 器械名称及详细技术对比内容（仅给出 K241333 编号）。
- 未提供机器人定位精度等量化规格参数。
- 未提供软件控制措施的具体内容。
- 未进行独立临床/工程复核；本案为公开 510(k) Summary 自动抽取 + Founder 批量人工批准（C 级证据）
