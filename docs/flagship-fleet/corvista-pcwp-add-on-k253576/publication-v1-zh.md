# CorVista System® with PCWP Add-On — 医疗器械技术档案

> 质量状态：verified · Founder 2026-12-22 批量批准；自动质检 draft_passed；证据等级 C；非独立临床复核

## 摘要
CorVista System 是由硬件、固件和软件组成的系统，可采集、传输、存储和处理数据，并在安全网页门户中生成报告。本次提交聚焦于 PCWP Add-On，该附加模块使用机器学习检测算法分析传感器采集的生理信号，以指示肺毛细血管楔压（PCWP）升高的可能性。

## 预期用途
CorVista System with PCWP Add-on 分析出现心血管症状（如胸痛、呼吸困难、疲劳）且无 PCWP 升高病史或既往右心导管检查史患者的传感器采集生理信号，提供二元输出并指示 PCWP 升高的可能性（定义为右心导管检查测得 >18 mmHg）。分析结果供医疗保健提供者结合其临床判断、患者体征、症状和临床病史进行解读，作为诊断辅助。

## 技术说明
CorVista Base System 的架构允许与适应症特定的“Add-Ons”集成，这些附加模块使用机器学习检测算法进行数据分析，以指示特定疾病的可能性。PCWP Add-On 分析传感器采集的生理信号，提供二元输出。

## 关键参数
- PCWP 升高阈值：>18 mmHg（预期用途中定义 PCWP 升高为右心导管检查测得 >18 mmHg。）
- 临床验证样本量：255 subjects（前瞻性、多中心、非随机、repository 研究纳入的男女受试者总数。）
- 敏感性：82 %（在广泛症状人群中诊断性能的敏感性，95% 置信区间 74%–89%。）
- 特异性：83 %（在广泛症状人群中诊断性能的特异性，95% 置信区间 76%–89%。）
- AUC-ROC：0.91（在广泛症状人群中诊断性能的 AUC-ROC。）
- PPV：13.0 %（假设人群疾病患病率为 3% 时的阳性预测值。）
- NPV：>99 %（假设人群疾病患病率为 3% 时的阴性预测值。）
- 似然比计算验证的 PCWP 评分值数量：60 PCWP score values（计算验证与确认将手动计算的似然比值与网页门户软件生成的值进行比较，覆盖 60 个 PCWP 评分值。）

## 组成部分
- CorVista Base System：由硬件、固件和软件组件组成，具备采集、传输、存储和处理数据并在安全网页门户中生成报告的功能。
- PCWP Add-On：使用机器学习检测算法进行数据分析，指示肺毛细血管楔压（PCWP）升高的可能性。
- CorVista Capture：用于从受试者采集传感器生理信号的硬件。

## 原始依据
- [K253576 510(k) Summary (FDA public PDF)](https://www.accessdata.fda.gov/cdrh_docs/pdf25/k253576.pdf)（C）
- [openFDA 510(k) K253576 监管记录](https://api.fda.gov/device/510k.json?search=k_number:%22K253576%22&limit=1)（C）
- [openFDA UDI 查询 CorVista System® with PCWP Add-On](https://api.fda.gov/device/udi.json?search=CorVista+System®+with+PCWP+Add-On)（C）
- [openFDA 召回查询层（K253576）](https://api.fda.gov/device/recall.json?search=k_numbers%3A%22K253576%22&limit=5)（C）
- [openFDA MAUDE查询层（K253576）](https://api.fda.gov/device/event.json?search=device.k_number%3A%22K253576%22&limit=3)（C）

## 未知与边界
- 文本未提供 PCWP Add-On 算法的具体模型结构、输入信号类型或特征细节。
- 文本未提供完整的组件清单及各部件的详细规格。
- 文本未提供临床研究中各亚组的具体人数分布。
- 文本未提供 Capture 2 硬件的具体性能测试数值。
- 文本未提供似然比计算验证的具体通过标准或结果数值。
- 未进行独立临床/工程复核；本案为公开 510(k) Summary 自动抽取 + Founder 批量人工批准（C 级证据）
