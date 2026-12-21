# HistoSonics® Planning Tool — 医疗器械技术档案

> 质量状态：verified · Founder 2026-12-22 批量批准；自动质检 draft_passed；证据等级 C；非独立临床复核

## 摘要
HistoSonics® Planning Tool 是一款独立软件（SaMD），为 DICOM 图像查看器，可导入并显示 CT/MR 影像，叠加模拟治疗规划元素，用于辅助 HistoSonics 组织碎化（histotripsy）手术的术前规划。软件可模拟患者体位、治疗头与储液槽放置，定位靶区、定义计划治疗体积并评估声学路径。该软件不用于诊断，且与组织碎化系统不交互、不共享数据。

## 预期用途
文本未单独给出预期用途章节；适应证部分说明该软件用于辅助使用 HistoSonics Histotripsy Systems 进行的组织碎化手术，不用于诊断。

## 技术说明
独立软件（SaMD），DICOM 图像查看器，可安装于 Windows 笔记本电脑或通过安全的云端平台访问；可导入多个 DICOM 兼容 CT/MR 图像集，以轴位、冠状位、矢状位显示并渲染为 3-D 视图进行比较，提供标记和测量解剖结构的工具，并叠加由 HistoSonics Edison® System 定义的预期组织碎化声学路径。软件包含对肝脏、肾脏、肺、肋骨和皮肤进行分割的算法，除皮肤外均采用机器学习开发，模型在软件中为静态，不含自适应机器学习。

## 关键参数
- 肝脏分割模型平均 Dice 分数：93 %（肝脏分割模型在 70% 病例中超过 70% 的接受标准，平均值为 93%。）
- 肾脏分割模型平均 Dice 分数：89 %（肾脏分割模型在 70% 病例中超过 70% 的接受标准，平均值为 89%。）
- 肺分割模型平均 Dice 分数：92 %（肺分割模型在 70% 病例中超过 70% 的接受标准，平均值为 92%。）
- 肋骨分割模型平均表面距离：92 %（肋骨分割模型超过“在标注者平均表面距离 5mm 以内”的接受标准，平均为 92%。）
- 训练数据集公开扫描总数：3000 scans（六个公开数据集合计超过 3000 次扫描，CT 与 MR 比例约 6:1。）
- MR 场强：1.5T and 3.0T T（扫描参数包括 MR 采集的 1.5T 和 3.0T 场强。）
- CT 管电压：120 kVp（扫描参数包括 CT 采集的 120 kVp 管电压。）

## 组成部分
- 当前公开摘要未列明可核验部件。

## 原始依据
- [K252947 510(k) Summary (FDA public PDF)](https://www.accessdata.fda.gov/cdrh_docs/pdf25/k252947.pdf)（C）
- [openFDA 510(k) K252947 监管记录](https://api.fda.gov/device/510k.json?search=k_number:%22K252947%22&limit=1)（C）
- [openFDA UDI 查询 HistoSonics® Planning Tool](https://api.fda.gov/device/udi.json?search=HistoSonics®+Planning+Tool)（C）
- [openFDA 召回查询层（K252947）](https://api.fda.gov/device/recall.json?search=k_numbers%3A%22K252947%22&limit=5)（C）
- [openFDA MAUDE查询层（K252947）](https://api.fda.gov/device/event.json?search=device.k_number%3A%22K252947%22&limit=3)（C）

## 未知与边界
- 文本未列出具体组件/部件清单。
- 文本未提供软件版本号、硬件最低配置或云端平台的具体安全要求。
- 文本未提供除 Dice 分数和表面距离外的其他定量性能指标或置信区间。
- 文本未提供临床研究数据（明确说明未要求）。
- 文本未提供皮肤分割模型的性能数据。
- 未进行独立临床/工程复核；本案为公开 510(k) Summary 自动抽取 + Founder 批量人工批准（C 级证据）
