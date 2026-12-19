# FLAGSHIP-001 · 其余九款候选监管身份初筛（更新 2026-12-19）

> 目标：为每款候选锁定“地区 + 具体版本 + 型号/REF + UDI + 监管身份”。本页只完成监管锚点初筛，**监管锚点不等于完整产品身份**；具体配置、UDI/REF、临床/技术证据仍需后续锁定。openFDA 查询为 2026-12-19 时点；无结果不等于不存在。

| # | 候选产品 | 方向 | 已核实监管锚点 | 状态/下一步 |
|---|---|---|---|---|
| 02 | Medtronic Micra AV2 | 无导线起搏 | PMA **P150033**；S161（2023-04-20）；型号 **MC2AVR1**；UDI-DI **00763000078645**；Micra™ AV2 / Medtronic；PNJ（Leadless pacemaker）；MR Conditional、single use、Rx | **具体型号/UDI 已锁定，初始档案见 02-MICRA-AV2/**；补地区配置、20维证据、IFU/MRI 条件原文 |
| 03 | Abbott TriClip G4 | 三尖瓣 TEER | PMA **P230007** 原始批准 2024-04-01（TriClip G4 System）；Product Code NPS；openFDA 24 条记录 | 监管锚点已锁定；补 G4 Clip Delivery System 型号/REF/UDI、SSED 适应证/临床 |
| 04 | Edwards EVOQUE | 三尖瓣置换 | PMA **P230013** 原始批准 2024-02-01（EVOQUE Tricuspid Valve Replacement System）；S004（2024-10-03）新增 56 mm valve size；Product Code NPW；34 条记录 | 监管锚点已锁定；补具体尺寸/型号/REF/UDI、适应证与临床 |
| 05 | GE HealthCare Voluson Signature 20 | 妇产超声 | 510(k) **K233692**（2024-03-07，Voluson Signature 20/18）；**K262393**（2026-11-17，Signature 16/18/20）；Product Code IYN | 监管锚点已锁定；补系统/探头配置、REF/UDI |
| 06 | Philips IntelliVue MX850 | 患者监护 | 510(k) **K210906**（2021-10-07）、**K231671**（2023-12-19）、**K221348**（2023-02-03）、**K251702**（2025-11-10）；记录型号 **866470**；申请人 Philips Medizin Systeme Boeblingen | 监管锚点已锁定；补 REF/UDI 与模块配置 |
| 07 | Dräger Evita V800 | 呼吸机 | 510(k) **K222024**（2023-05-16，Evita V800/V600）；Draegerwerk AG & Co KGaA；Product Code CBK | 监管锚点已锁定；补呼吸机配置/软件版本/REF/UDI |
| 08 | Medtronic Hugo RAS | 手术机器人 | 510(k) **K250725**（2025-12-03）、**K261444**（2026-11-13），Hugo RAS System；Covidien, LLC；Product Code SCV | 监管锚点已锁定；补机械臂/器械配置/REF/UDI与临床 |
| 09 | Ethicon HARMONIC 1100 | 外科能量 | 510(k) **K254196**（2026-09-17），HARMONIC 1100 Shears **HAR1120 / HAR1136**；Ethicon Endo-Surgery, LLC；Product Code GEI | 监管锚点已锁定；补刀头长度/发生器兼容/REF/UDI |
| 10 | Masimo Root | 患者监护平台 | 510(k) **K151644**（2016-02-12）、**K142394**（2014-11-25），Masimo Root Monitoring System；Masimo Corporation | 监管锚点已锁定；补 Root 具体型号/模块/REF/UDI |

## 覆盖方向
电生理（01 FARAWAVE、02 Micra AV2）、结构性心脏（03 TriClip G4、04 EVOQUE）、影像（05 Voluson Signature 20）、监护（06 IntelliVue MX850、10 Masimo Root）、呼吸（07 Evita V800）、手术机器人（08 Hugo RAS）、外科能量（09 HARMONIC 1100）。

## 方法
- openFDA PMA/510(k) API，按 trade_name / device_name 检索；查询 URL 见机器可读文件；
- 只把返回记录中明确的 PMA/K 号、日期、申请人、型号字符串作为监管锚点；
- 具体型号/REF/UDI、地区版本与临床证据另列 open_items，不在本轮推断。