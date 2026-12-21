# RadOncAI — 医疗器械技术档案

> 质量状态：verified · Founder 2026-12-22 批量批准；自动质检 draft_passed；证据等级 C；非独立临床复核

## 摘要
RadOncAI 是一款锁定式监督机器学习设备，用于成人头颈部放疗治疗计划的配置与审阅。软件接收 CT 模拟扫描、临床医生定义的靶区和危及器官数据，生成患者特异性初步剂量分布，并以 DICOM RT Dose 对象导出。AI 生成的剂量分布须由合格专业人员审阅、修改和批准后方可用于临床。

## 预期用途
由放射肿瘤科医生、医学物理师和剂量师在临床环境中使用，为患有恶性或良性头颈部疾病的成人患者配置和审阅放疗治疗计划；AI 生成的剂量分布导出为 DICOM RT Dose 对象，拟传输至兼容的放疗 TPS 或使用 DICOM-RT 兼容软件审阅后再用于临床工作流程；该设备为处方使用。

## 技术说明
锁定式监督机器学习设备，模型训练、内部验证/调优和开发测试在最终 FDA 验证前完成；最终 FDA 验证队列单独组建，仅用于评估锁定模型。软件接受 CT 模拟扫描、临床医生定义的 PTV 和 OAR 数据，生成包含 PTV 估计可达剂量覆盖和周围 OAR 估计可达保护的初步剂量分布。

## 关键参数
- 最终 FDA 验证队列患者数：500 patients（最终 500 例患者 FDA 验证队列，包括 50 例临床 QC 子集，与模型训练/开发数据集在患者层面独立。）
- CT 模拟扫描层厚：5 mm or less（设备接受层厚 5 mm 或更小的 DICOM CT 模拟扫描。）
- PTV 剂量等效性容差：+/-300 cGy（9/9 预设 PTV 测试在 +/-300 cGy 内达到剂量等效。）
- OAR 非劣效性容差：+300 cGy（21/21 预设 OAR 指标在 +300 cGy 内达到非劣效。）
- 独立审阅评估总数：150 assessments（50 例 AI 生成病例由 3 名委员会认证放射肿瘤科医生独立审阅，共 150 次评估。）
- 临床可接受性：100.0 %（独立审阅显示 100.0% 临床可接受性。）
- OAR 可达性：98.7 %（独立审阅显示 98.7% OAR 可达性。）

## 组成部分
- 当前公开摘要未列明可核验部件。

## 原始依据
- [K253050 510(k) Summary (FDA public PDF)](https://www.accessdata.fda.gov/cdrh_docs/pdf25/k253050.pdf)（C）
- [openFDA 510(k) K253050 监管记录](https://api.fda.gov/device/510k.json?search=k_number:%22K253050%22&limit=1)（C）
- [openFDA UDI 查询 RadOncAI](https://api.fda.gov/device/udi.json?search=RadOncAI)（C）
- [openFDA 召回查询层（K253050）](https://api.fda.gov/device/recall.json?search=k_numbers%3A%22K253050%22&limit=5)（C）
- [openFDA MAUDE查询层（K253050）](https://api.fda.gov/device/event.json?search=device.k_number%3A%22K253050%22&limit=3)（C）

## 未知与边界
- 文本未列出设备的具体软件组件或硬件部件清单。
- 文本未提供模型架构、训练数据集规模或算法细节。
- 文本未提供 OAR 非劣效性各指标的具体数值结果表。
- 文本未提供设备的具体性能阈值或临床终点定义之外的详细统计方法。
- 文本未提供除验证队列外的其他临床研究或上市后数据。
- 未进行独立临床/工程复核；本案为公开 510(k) Summary 自动抽取 + Founder 批量人工批准（C 级证据）
