# Scholar 检索相关性评测 30 组（2026-12-20）

评测对象：生产 `https://medradar.icu` 的 `/api/scholar/search?scope=local&limit=5`。
固定评测集：`docs/scholar/SEARCH-EVAL-30.json`（30 组真实医疗器械研发关键词）。
基线：`docs/scholar/SEARCH-EVAL-BEFORE-2026-12-20.json`；调优后：`docs/scholar/SEARCH-EVAL-AFTER-2026-12-20.json`。

## 总体

- 30 组查询均成功返回，基线/调优后错误数均为 0。
- 排名发生变化：**8 组**；未变化：22 组。
- 规则：核心概念分组 AND；优先标题/摘要核心概念和设备性能、传感器、算法、验证、测量误差等技术信号；全文仅偶发提及的论文保留在结果集但不领先。
- 未硬编码单篇论文排名；未无条件过滤动物研究。

## 改变排名的 8 组 Top1 前后

| 查询 | 调优前 Top1 | 调优后 Top1 | 人工抽检 |
|---|---|---|---|
| 低灌注血氧 | Feasibility of a SOFA-Derived Organ Dysfunction Score in Cats with Systemic Inflammatory Response Syndrome. | Invasive and Non-Invasive Remote Patient Monitoring Devices for Heart Failure: A Comparative Review of Technical Maturity and Clinical Readiness. | 见下 |
| 血氧运动伪影 | Agreement of consumer wearable pulse oximeters across activity conditions and skin pigmentation | Agreement of consumer wearable pulse oximeters across activity conditions and skin pigmentation | 见下 |
| 呼吸机人机不同步 | Patient-ventilator asynchrony during critical care transport: evidence and framework. | Patient-ventilator asynchrony during critical care transport: evidence and framework. | 见下 |
| 无创连续血压 | Intraoperative Peripheral Intravenous Catheter Fracture During Modified Radical Neck Dissection. | Current Approaches to Sedation and Anesthesia in Endoscopy Units: Integrating Pharmacology, Monitoring, and Patient Safety. | 见下 |
| 心电运动伪影 | Wearable Arrhythmia Detection: Moving from your Watch to your Shirt? | Wearable Arrhythmia Detection: Moving from your Watch to your Shirt? | 见下 |
| 心电信号处理 | Wearable Arrhythmia Detection: Moving from your Watch to your Shirt? | Wearable Arrhythmia Detection: Moving from your Watch to your Shirt? | 见下 |
| 吻合器吻合口漏 | Robotic vs. Laparoscopic Stapling in Robotic Total Mesorectal Excision: A Prospective Cohort Study. | Robotic vs. Laparoscopic Stapling in Robotic Total Mesorectal Excision: A Prospective Cohort Study. | 见下 |
| 超声刀热损伤 | A Comparison of Harmonic Scalpel and Conventional Techniques for Thyroidectomy. | Comparing Thermal Damage Using Monopolar Hook Versus Harmonic Scalpel in Total Laparoscopic Hysterectomy; A Double-Blind Randomized Controlled Trial. | 见下 |

## 人工抽检

- **低灌注血氧**：调优前 Top1 是猫 SOFA 器官功能评分（全文限制段提到 pulse oximetry/hypoperfusion）；调优后 Top1 为《Invasive and Non-Invasive Remote Patient Monitoring Devices for Heart Failure》技术成熟度/临床就绪度综述，Top2 为可穿戴传感器连续监测系统综述；猫 SOFA 排第 3，未被过滤。改善。
- **无创连续血压**：调优前 Top1 是外周静脉导管断裂病例，调优后 Top1 是麻醉监测综述；调优后 Top2 出现《Comparison of Doppler and automated cuff blood pressure measurements with invasive monitoring in HeartMate 3 patients》，Top3 为 ICU 监护报警算法。相关性提升但 Top1 仍需人工检索进一步优化。
- **超声刀热损伤**：调优后 Top1 为《Comparing Thermal Damage Using Monopolar Hook Versus Harmonic Scalpel... Double-Blind Randomized Controlled Trial》，直接比较热损伤；较前更贴合。
- **血氧运动伪影**：Top1 保持《Agreement of consumer wearable pulse oximeters across activity conditions and skin pigmentation》。
- 其余 4 组排名发生顺序变化但 Top1 不变（呼吸机人机不同步、心电运动伪影、心电信号处理、吻合器吻合口漏），抽检 Top1 均保持主题相关。

## 边界

- 这是本地 Scholar 索引的本地检索评测；外部 PubMed/Europe PMC/Crossref 的检索排序不在本表的同口径内。
- 本地语料对“低灌注血氧”只有 16 条命中，缺少直接的脉搏血氧低灌注准确性研究；调优只改善已有语料排序，不生成缺失研究。
- 评测集是固定查询与候选排序记录，不等同于临床证据质量评级。
