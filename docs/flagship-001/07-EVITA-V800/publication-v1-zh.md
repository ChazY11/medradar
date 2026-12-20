# Dräger Evita V800 重症监护呼吸机 · 专业出版稿 v1

> FLAGSHIP-002 第3轮 · 2026-12-19。研究包：[research-package-v1.json](../../data/flagship/07-EVITA-V800.research-package-v1.json)；媒体索引：[media-index.json](../../data/flagship/07-EVITA-V800.media-index.json)。

## 30秒管理层摘要
Dräger Evita V800 是成人/儿童/新生儿重症呼吸机（8422500，UDI 04048675542148，K222024）；IFU 3.1n 披露多模式通气、吸痰时报警可暂停以及新生儿专用传感器；Z-1691-2021 软件设计召回涉及重启、FiO2 报警与 SmartCare/PS 撤机，提示软件状态机是最关键的工程风险。

## 5分钟技术概览
Evita V800 面向成人、儿童和新生儿，支持有创（Tube）、无创（NIV）和 O2 治疗之间的转换。容量控制模式包括 VC-CMV、VC-SIMV、VC-AC、VC-MMV；压力控制模式包括 PC-CMV、PC-BIPAP/SIMV+、PC-SIMV、PC-AC、PC-APRV、PC-PSV。IFU 3.1n 的 O2 治疗流量范围为新生儿 2–15 L/min、儿童 2–30 L/min、成人 2–80 L/min；官方产品页宣称 HFNC 最高 80 L/min 并限制最大压力、最大流量 180 L/min。
硬件上，通气单元约16.5kg、显示单元约7kg、组合约23.5kg、台车约34kg；显示为 TFT LCD、V800 469.9mm（18.5in）、1366×768、电容触摸；V600 为396.2mm（15.6in）。O2供气正压2.7–6.0bar、峰值输入流量最大180L/min、O2治疗入口平均最大10L/min；GS500配置约180W，PS500电池约8–14kg，GS500约10.5kg。官方页搜索片段另写18.3in，与IFU 18.5in并存为待核实差异。

## 20分钟以上深入研究
### 1. 监管与上市后
- K222024（2023-05-16）：Evita V800/Evita V600；申请人 Draegerwerk AG & Co KGaA；Product Code CBK；Advisory Committee Anesthesiology。
- UDI 04048675542148，public version 2026-07-20；MR Unsafe；非无菌、非single-use、Rx。
- MAUDE 品牌 Evita V800（2026-12-19 复核）：168条（Malfunction 152 / Injury 15 / Other 1 / Death 0）；此前归档快照为167条；报告数不是发生率，Death无匹配不等于无死亡报告。
- **召回 Z-1691-2021**（cfres 187114；res 87819；状态Terminated；发起2021-04-16）：Evita V600/V800与Babylog V600/VN800三类独立软件问题：①通气单元重启；②FiO2高/低报警错误；③SmartCare/PS暂停撤机。根因字段 Software design；2021年4月Urgent Medical Device Correction；18台；2019-01-01至2019-03-31生产批次（FDA原文拼写3/31201保留）；美国多州。Terminated不代表问题没有发生。

### 1.1 2026-12-20 更新：K253647
- openFDA A 级记录：**K253647**，decision **2026-05-07**，Evita (V800)/Evita (V600)，Product Code CBK，Advisory Committee Anesthesiology，Traditional。
- K253647 510(k) Summary（Innolitics 镜像 FDA 摘要，B 级）Indications for Use：成人、儿童及新生儿（最小体重 0.4 kg）；需临时或长期呼吸支持；医院/医疗房间固定或院内转运；由合格受训医护人员使用。
- 摘要列出的增强：自动驱动压计算、可选分钟通气量报警来源、NTP 时间同步、软件更新支持服务器触发交付；实质等同性依据为 bench testing，未要求临床数据。
- 官方 FDA PDF 本环境未下载，需后续复核：https://www.accessdata.fda.gov/cdrh_docs/pdf25/K253647.pdf

## 2. 报警/传感器/运维设计
- IFU §9（p183）Alarms与§10（p202）Monitoring：包含光/声报警信号、报警限值（p190）、报警消息最大延迟；技术数据里含报警延迟表。
- IFU §7.1.4：吸痰与预氧合期间，分钟通气量报警与脱管报警会被停用，必须全程监视患者。这既是工作流效率设计，也形成隐藏风险窗口。
- 新生儿模式必须使用新生儿流量传感器；若在新生儿模式使用呼气流传感器会影响测量精度。
- O2治疗流量与供气参数显示系统在NIV/有创/氧疗之间切换的广泛适用范围；HFNC 80L/min与180L/min等为官方页面C级片段。

### 3. 工程/研发问题
1. **软件设计召回是真实失效模式**：重启、FiO2报警、SmartCare/PS暂停撤机三类问题都属于报警与治疗状态机的设计验证缺口；召回根因明确写Software design。
2. **吸痰时停用部分报警**：IFU明确吸痰/预氧合时分钟通气量与脱管报警被停用，这要求显性状态、自动恢复、限时与连续观察设计；竞品比较不能只看报警清单。
3. **屏幕18.3 vs 18.5差异**：官方页片段18.3in vs IFU 3.1n 469.9mm（18.5in）；需以测量口径/配置核对，不建议用于对比表。
4. **传感器精度依赖**：新生儿传感器、流量传感器、CO2/O2传感器/水槽等配置会影响报警与测量，需在验证矩阵中覆盖。

### 4. 未知与缺口
- 完整 IFU 3.1n 适应证/禁忌证/预期用途原文页码（本次提取Operation与Technical data章节，越南全本下载曾超时）；全部传感器/配件BOM；独立临床与工程验证；软件修复版本细节；MAUDE型号/UDI级统计；专利与竞品同口径矩阵。
- 官方产品页图像未取得（服务器403）；本稿所有数值均为已核实 A级IFU技术数据或标注C级的官方片段，未使用推测值。

## PubMed 检索复核（2026-12-20）
- Evita V800 与 Evita V600 OR Evita V800 精确查询均 0 条；无产品级独立临床/算法验证。
- K222024/K253647 为监管/bench testing 证据；K253647 摘要称未要求临床数据，不代表临床优效。


---

## 来源与可追溯性

- 本文所依据的完整来源表见 [产品主档 sources](../../data/flagship/07-EVITA-V800.json)（12 条，含 A–E 证据等级与链接）；研究包见 [research-package](../../data/flagship/07-EVITA-V800.research-package-v1.json)；媒体索引见 [media-index](../../data/flagship/07-EVITA-V800.media-index.json)。
- 本文的数字、证据类型与适用边界以 research-package 与主档来源为准；本文不替代医学、法律或投资判断。

- 20 分钟深读：[deep-read-20min.md](deep-read-20min.md)
