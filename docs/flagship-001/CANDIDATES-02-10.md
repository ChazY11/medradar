# FLAGSHIP-001 · 其余九款候选轻量可行性初筛（2026-12-19）

> 目标：锁定“地区+具体版本+REF/型号+UDI+监管身份”后再进入纵向研究；当前仅是启动可行性调查，不把候选名当成已核实产品身份。openFDA 一次轻量查询对多数候选未返回 exact match；这不能解释为产品不存在，只说明需要换用商品名/申请人/地区数据库继续锁定。禁止在身份未定时编造 PMA/K号/UDI。

| # | 候选产品 | 方向 | 当前核实线索 | 下一步身份锁定 | 状态 |
|---|---|---|---|---|---|
| 02 | Medtronic Micra AV2 | 无导线起搏 | 待查 | 查 Medtronic 官方型号/REF/UDI；FDA PMA supplement（Micra 家族） | 未锁定 |
| 03 | Abbott TriClip G4 | 三尖瓣 TEER | 待查 | 查 Abbott 官方型号/REF/UDI；FDA PMA 家族/补充；区分 TriClip vs TriClip XT/G4 | 未锁定 |
| 04 | Edwards EVOQUE | 三尖瓣置换 | openFDA PMA 命中：P230013，Edwards EVOQUE Tricuspid Valve Replacement System（2024-02-01；另有 2026-04-29 loading/trimmer 记录，按 openFDA 查询时点） | 锁定具体尺寸/型号/地区/UDI；核实 EVOQUE 各型号与证据 | 有初步监管锚点 |
| 05 | GE HealthCare Voluson Signature 20 | 妇产超声 | 待查 | 查 GE 官方型号/配置/UDI；区分系统与探头；核对 FDA 510(k)/CE | 未锁定 |
| 06 | Philips IntelliVue MX850 | 患者监护 | 待查 | 查 Philips 官方 REF/UDI；核对 FDA 510(k)/PMA或地区注册 | 未锁定 |
| 07 | Dräger Evita V800 | 呼吸机 | 待查 | 查 Dräger 官方型号/配置/UDI；核对 FDA 510(k)/地区注册 | 未锁定 |
| 08 | Medtronic Hugo RAS | 手术机器人 | 待查 | 查 Medtronic 官方型号/器械臂/视觉系统/地区注册与临床 | 未锁定 |
| 09 | Ethicon HARMONIC 1100 | 超声刀 | 待查 | 查 Ethicon 官方型号/刀头/发生器配套/UDI；核对 510(k) | 未锁定 |
| 10 | Masimo Root | 患者监护平台 | openFDA 510(k) 命中 6 条：[K151644](https://api.fda.gov/device/510k.json?search=device_name:%22Masimo%20Root%22&limit=2)（Masimo Root Vital Signs Monitoring System and Accessories，2016-02-12）、K142394（2014-11-25）；A04 报告已有相关研究 | 锁定 Root 具体型号、模块、地区配置与 UDI；区分 Root 平台与其他 Masimo 监护仪 | 有初步监管锚点 |

## 覆盖方向检查

电生理（01 FARAWAVE、02 Micra AV2）、结构性心脏（03 TriClip G4、04 EVOQUE）、影像（05 Voluson Signature 20）、监护（06 IntelliVue MX850、10 Masimo Root）、呼吸（07 Evita V800）、手术机器人（08 Hugo RAS）、外科能量（09 HARMONIC 1100）——覆盖电生理、心血管介入、超声、监护、呼吸、手术与传感器，方向满足要求；如候选资料不足需记录替换理由。

## 方法说明
- openFDA查询：对每个候选名尝试 `device/pma.json?search=trade_name:"..."` 与 `device/510k.json?search=device_name:"..."`；未返回 exact match 的候选继续通过厂商官网/地区数据库锁定，不猜测。
- 原始查询日志与后续锁定结果将写入 `docs/data/flagship/candidates-02-10.json` 的 schema 后续版本。
