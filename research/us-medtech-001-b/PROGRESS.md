# US MEDTECH DEEP RESEARCH 001-B 进度台账

基线：`main` / `a19ab3567dca376c8d0d5b42b377760709a24362`  
隔离分支：`research/us-medtech-001-b`  
工作边界：只写 `research/us-medtech-001-b/`；未改生产系统、未部署、未覆盖其他 Agent 成果。

## 已完成

- 读取项目历史、产品战略、数据战略、宪法与交付约束；实测生产研究目录和健康接口。生产 `/research` 200，`/api/radar/health` 502，仅只读使用。
- 对十一类检索词实测站内覆盖：FARAPULSE、CARTO、PulseSelect、SAPIEN 有直接档案；EnSite、Affera、MitraClip、WATCHMAN、XIENCE、IVUS 无直接命中，记为覆盖缺口而非产品不存在。
- 复用 `medradar.radar.fda_documents` 的文件身份、SHA-256、章节定位与证据分级设计，建立本地研究证据目录。沙箱直取 accessdata 被 Akamai 反自动化拦截，停止批量重试，改用浏览通道读原件；openFDA 结构化记录正常。
- 完成十二轮主题检索及补充核查，建立 openFDA、ClinicalTrials.gov、PubMed、MedRadar 快照。修正初筛编号：Esprit BTK=P230036、Paradise=P220023。
- R01 FARAPULSE：完成 7,485 汉字正文、59 个文内链接、9 张表、4 幅图、32 条结构化证据、研究元数据与 13 页 PDF。PDF 联系表逐页自审通过。

## 当前发现

1. FARAPULSE 技术血缘必须按原始 PMA、S003、S007、S012 分开，FARAPOINT 不得倒填到 2024 原始批准。
2. ADVENT 主要安全与有效性均为非劣效，次要有效性优效未达到阈值。
3. FARAWAVE 电极带裂纹与 FARASTAR 标签/配置召回分别证明制造一致性和平台配置管理是产品壁垒。
4. Sphere-9 与 Biotronik ICD/CRT-D 相互作用、VARIPULSE 神经血管事件趋势说明新能量平台需要系统级安全评价。
5. 中国 IVUS-OCT 的公开 PANOVISION 研究提供同步配准、回撤速度与制造公差的具体研究样本。

## 下一步

按 R02 EnSite、R03 CARTO、R04 PulseSelect/Affera、R05 SAPIEN、R06 MitraClip、R07 WATCHMAN、R08 冠脉支架、R09 IVUS/OCT、R10 下一代技术与并购顺序完成报告。每篇执行正文规模、证据比例、图表、PDF 逐页和元数据验收。最终生成总览、共享证据登记册、SHA-256 清单与完整压缩包。

本轮为自审，不宣称独立验收。
