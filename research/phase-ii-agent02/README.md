# MedRadar Phase II · Research Agent 02 接续点

> 分支：`kimi/medical-device-flagships`。首个可交付批次：Philips IntelliVue MX850 既有档案升级。证据截止：2026-12-23。未合并 main，未部署生产，未刷新生产研究库。

## ROUND / TASK

接管旗舰研究体系并升级责任范围内的 MX850；不重造生成引擎，不修改公共核心代码，不碰生产环境。

## 当前盲区

- Founder 报告的“约 200 款旗舰”不能直接当库存数。
- MX850 旧档把后续三次 510(k) 仅列为编号，尺寸重量仍标 unverified，完整 IFU、接口、电源和软件兼容变化缺失。
- 六监护仪论文容易被摘要中的“IntelliVue”误挂到 MX850。
- 研究包把“具体测量模块清单与完整 IFU 参数需 GE/Philips 原文核实”写成 GE/Philips，GE 是误写，已纠正。

## 计划来源与验收

FDA K221348/K231671/K251702 原件、Philips 官方 P.0x 法文 IFU、Philips N.01 TDS 镜像、Philips XDS IFU、PMC11096657 全文。验收要求来源 ID 可解析、PDF 页码可回查、数值可复算、型号/软件/地区不混用。

## 实际数据源与采集结果

| 来源 | 用途 | 结果 |
|---|---|---|
| FDA K221348，13 页 | Masimo O3/IRMA/ISA/SedLine 接口 | 867184/867185/867186，隔离数字接口，主机硬件不变 |
| FDA K231671，13 页 | P.01 软件演进 | 报警音、Visual Patient、报警授权、Global Alarm Off 视觉增强，无新硬件 |
| FDA K251702，13 页 | R.00.01、FloTrac、报警与模块变化 | 867409；旧模块退出；转运表述冲突 |
| Philips IFU 453564967321，598 页 | 物理、环境、电源、接口、显示 | 官方全文，法文 P.0x；p508/510/515/520-521/524/525 |
| Philips TDS 4522 991 51321，20 页 | N.01 英文规格与配置 | 第三方镜像；与官方 IFU 交叉核对，不冒充官方托管 |
| Philips XDS IFU 453665102911，40 页 | 远程显示和数据库边界 | MX850 N.01+ 两路远程显示；X40 仅数值、无波形 |
| PMC11096657 全文 | 六款监护仪 VT 灵敏度与假报警 | 六型号、软件、设置、结果、局限和利益关系结构化 |

## 真实事件样本与证据判断

1. R.00.01 新增 FloTrac 867409，同时停止支持 M1019A/M1013A/M1014A。升级不是纯新增，必须做旧模块退出评估。
2. K251702 物理页 5 允许院内转运，物理页 9 又写不用于转运。保留冲突，等待厂商澄清。
3. PMC11096657 的 Philips 设备是 MX430 M.04.00-149；43/57、75%、304 次和 1.48/患者小时均不得归给 MX850。
4. 论文正文 338 次累计报警与 Table 3 合计 282 不一致。282+60=6×57，数据集以表格复算并保留正文差异。
5. XDS Database 不是波形库；主机 USB 与可选 iPC USB 不是同一组接口。

## 对覆盖的改善

- MX850 来源：9 → 16。
- MX850 关键参数：11 → 20。
- 后续 510(k) 变更：0 → 3 份原件级变更摘要；含 K210906 共 4 份。
- 原始说明书：旧档待取得 → 官方 P.0x 法文 598 页全文与页级定位。
- 尺寸重量：unverified → verified，官方 IFU p508 + TDS p11 交叉一致。
- 论文关联：新增 1 篇相邻型号直接台架研究；MX850 直接型号论文仍为 0。
- 新增可复用数据集：六款受试监护仪的完整研究表，支持后续 B125M、ePM10、iPM12、Life Scope BSM-3000、Efficia CM120、MX430 建档。

## 第二款：Dräger Evita V800（2026-12-23）

- 来源 12 → 14；关键参数 20 → 26。
- 读取 K222024/K253647 的 FDA 原始 PDF，新增 V14/V13，不再用 V12 镜像作为主证据。
- K222024：Infinity K093633、PC-based Cockpit → Embedded Control Display、可选 GS500/PS500。
- K253647：SmartCare/PS Java → MATLAB/Simulink、报警来源/Autoset/驱动压/PEEP-FiO2、NTP/服务器更新、PS500 更换周期 4 → 6 年。
- 流量分为吸气设置、性能最大 180 L/min BTPS、波形显示 −180 至 180 L/min、O2 治疗流量；修复旧档把 180 仅当波形误读的二次错误。
- 维护周期与单次续航分开；直接型号临床论文仍为 0。
- `python3 verifier/v20/verify.py`：17/17 通过。升级脚本重复执行哈希一致。
- 回归完整轨迹包含一次配置缺失导致的 12 失败（工具链失效，不当作产品回归）以及恢复后的 82/8/6，与受控基线一致。

Evita 主档、研究包和中文文档均为分文件更新；未部署、未重生成生产 PDF。

## 第三款：Masimo Root 9695（2026-12-23）

- 来源 8 → 10；关键参数 13 → 19。
- 精确目标改为 Root 9695（NIBP＋Temperature；UDI 00843997011907/00843997013666）。
- 监管链补齐为 K140188→K142394（新增 Radius-7）→K151644（新增内部温度/NIBP）。
- 内部模块技术来源：Welch Allyn K101680（温度）与 Zoll R Series K090989（NIBP）。
- 明确 SpO2/CO2/EEG 等来自外接模块，不归为 9695 默认内置；ISA 模块与 Root 系统的道路救护车用途分开。
- 增加 Sketch/Trace/Trace Renewal 的激活、许可与当前兼容边界；目录镜像不冒充最新 IFU。
- 修正页码：K142394 的 predicate 内容用 FDA 当前文件物理页 7，不用原提交页脚 47 制造假直达链接。
- `python3 verifier/v21/verify.py`：14/14 通过；既有回归 82/8/6 与受控基线一致。

## 第四款：Medtronic Micra AV2（2026-12-23）

- 来源 17 → 21；关键参数 8 → 18；精确型号出版物 6 篇，但大型随机/长期对照结局研究仍未建立。
- M18 补入 FDA P150033/S161 原始网页记录；S161 批准信与 SSED 仍未取得，不用 P150033B 顶替。
- M19 补入 Medtronic 完整适应证/禁忌证网页：VDD、静息 AV 同步、高活动 VVIR、仅右心室、23 Fr 导入鞘与 12.5 cm 遥测等边界。
- M20 拆出 AV2 四项算法变化：Auto+ A3、40–70 bpm 模式切换低限、Auto PVAB/135 bpm、自动心房感知设置；多项底层数据为厂商未发表资料，不作为临床优效证据。
- M21 的 11 人专家共识只适用于旧 MC1AVR1，正文明确未讨论 AV2；旧编程建议不直接迁移。
- 升级脚本重复执行哈希一致；既有 Micra 边界测试的关键短语保留并单独通过。
- `python3 verifier/v22/verify.py`：17/17 通过；首次失败及修正后的运行均保留。
- 本次完整 15 个 flagship 测试文件共 223 项：当前 200 passed / 8 skipped / 15 failed；同环境原始 Micra 对照也是 200/8/15，失败节点一致。该口径与此前 96 项定向轨迹分开保存。

Micra 主档、研究包和中文文档均为分文件更新；未部署、未重生成生产 PDF。

## 第五款：Abbott TriClip G4（2026-12-23）

- 来源 12 → 16；关键参数 8 → 19；直接关联出版物 4 篇。
- T13 补入 P230007C 完整 IFU：EL2140056（2024-03-28），56 页。四种 clip 的臂宽、臂长、120° 抓握宽度、180° 植入宽度及 16 Fr/25 Fr 部件边界均按物理页记录。
- 补入禁忌证、患者选择、同时/独立抓握、灭菌与附件处理；独立 implant REF/UDI 仍未锁定，但明确植入物是 TDS 组成部分。
- T14 批准信：按型号年度销量/分销分母、premarket cohort 每年随访至 5 年；PAS 义务不等于结果公开。
- T16 HAS 转述 CE MRI 条件：1.5/3 T、40 T/m、SAR 2 W/kg、15 分钟温升≤3.1°C、3T 一对 clip 伪影约 40 mm；不冒充美国 IFU 原文。
- T15 CMS 证明试验混合代际：主分析器械组 legacy 81/G4 91；全随机 T-TEER 有器械细节 281 例中 legacy 84/G4 197。主分析、全队列与 NEJM 数值不混算。
- 升级脚本重复执行哈希一致。`python3 verifier/v23/verify.py`：18/18 通过；首次两项断言失败及最终通过均保留。
- 完整 223 项测试为 200 passed / 8 skipped / 15 failed，与含原始 TriClip 文件的受控基线失败节点一致。

TriClip 主档、研究包和中文文档均为分文件更新；未部署、未重生成生产 PDF。

## 新建款：GE HealthCare B125M（2026-12-23）

- 新建 8 条来源、15 项关键参数、1 篇精确型号台架论文。
- 当前美国身份：VSP4 ATO、6160000-104、UDI 00195278490247、K242562、MR Unsafe。
- 论文使用 EK-Pro v14／VSP 3.0，厂商资料明确该版本不在美国销售且未获 510(k) 清除；不得把论文归到 VSP4。
- 台架结果：56/57 VT（约98.2%）、20次高优先级假报警约0.10/患者小时；分型VT 4、NSVT 11、AVR 3、Asystole 2。Normal QRS约0.3 mV、asystole 5 s、VT 100 bpm、VT length 6 PVCs。
- 研究为同步ECG回放，GE资助并存在利益关系，不是临床结局。K242562新增E-BIS及麻醉/报警工作流，另列不用于解释论文。
- 物理规格、模块、环境差异、Z-0455-2026电池召回（7408台）和一条MAUDE记录均按原始口径保存。
- `python3 verifier/v24/verify.py`：16/16 通过；首次两项断言失败及最终通过均保留。
- 完整223项测试为205 passed / 8 skipped / 18 failed。排除B125M增量后恢复200/8/15；新增仅为3个前端索引待办节点，旧15个失败未变。未部署、未生成PDF。

## 新建款：Philips IntelliVue MX430（2026-12-23）

- 新建 8 条来源、16 项关键参数、2 篇精确型号台架论文。
- 精确身份：866061、UDI 00884838057562；K161531 Rev.M.0 Alarm Advisor、K182979 X3 与论文 M.04.00-149 分开。
- VT 检出 43/57（约75.4%），高优先级假报警 304/205h=1.48/h；分型 VT 5、VF/VT 1、NSVT 117、AVR 180、Asystole 1、VRUN 0。受试 QRS 0.15 mV、ASY 最大4 s、VT 100 bpm、6 PVCs。
- NIBP 测定 48.88±3.03 s，median 50.56 s；30 mmHg 与 240 bpm 各一次失败。每台型号一台、仿真、未评价准确性，不写成测量误差。
- 第三方物理规格只作 D 级候选；M.04.00-149 原始 IFU、序列号、附件和独立验证仍缺。
- Z-3249-2024 接地召回 545 台，限 2024-04-26 后出货；MAUDE total=23 与 iv2-flex 扬声器组件个案均不作故障率。
- `python3 verifier/v25/verify.py`：16/16 通过；首次两项断言失败及最终通过均保留。
- 完整 223 项测试为 205 passed / 8 skipped / 18 failed，与排除 MX430 后的受控基线完全相同，未新增失败节点。未部署、未生成 PDF。

## 新建款：Mindray ePM10（2026-12-23）

- 新建 7 条来源、12 项关键参数、1 篇精确型号台架论文。
- 精确身份：ePM 10、UDI 06936415927196；K191769 基础平台与 K200015 V2 一致，K260098 和当前 ePM 10M/12M/15M 分开。
- VT 检出 44/57（约77.2%），高优先级假报警 324/205h=1.58/h；分型 VT 36、VF/VT 106、NSVT 173、AVR 0、Asystole 9、VRUN 0。受试 QRS 0.15 mV、ASY 5 s、VT 100 bpm、6 PVCs。
- 同步 ECG 回放，GE 资助并存在利益关系，不是临床结局。当前家族页面的模块和 IP44 不用于解释 V2。
- 精确品牌 MAUDE 查询无匹配，只记录为查询阴性，不证明无事件。
- `python3 verifier/v26/verify.py`：16/16 通过；首次一项断言失败及最终通过均保留。
- 完整 223 项测试为 205 passed / 8 skipped / 18 failed，与排除 ePM10 后的受控基线完全相同，未新增失败节点。未部署、未生成 PDF。

## 全目录与线上口径

项目有两套不能混算的资产：

1. `docs/data/flagship/`：10 款展示型旗舰。线上 `/flagship` 公开 10 份，10 条产品路由在 2026-12-22T17:44:26Z 均 HTTP 200。FARAWAVE 为完整技术档案，其余 9 款为已核实基础档案；Agent 02 责任范围内 8 款，Hugo RAS 与 HARMONIC 1100 归 Agent 01。
2. `docs/data/flagship-fleet/`：200 款批量产品主档 + 200 个研究包 + INDEX。199 款为 `draft_passed`，1 款为 `draft_partial`；200 款全部仍是 `quality.review_status=unreviewed_draft`，不能称为 200 款深度研究完成。

200 款批量库实测：165 款有参数（82.5%），11 款有 UDI（5.5%），76 款有论文候选（38.0%），49 款有试验候选（24.5%），3 款有专利候选（1.5%）；200 款的研发问题字段均为空。200 份 FDA PDF 有读取和哈希记录，200 份 PDF 候选已生成，但 fleet 目录本身不含原始 PDF 或生成 PDF 文件，外部缓存需另行验收。产品 ID、slug、K 号和非空 UDI 的程序化重复检查均为 0；语义误识别仍需逐款复核。

初轮只查 `docs/data/flagship`，漏掉 fleet 目录；受控回归中 `_SLUGS` 从 9 扩至 209 后发现并纠正。2026-12-20 的 722 条设备研究记录和 2026-12-23 首页 63,475 条全站研究记录也都不是旗舰数。

逐项数据：[portfolio-audit-v1.json](portfolio-audit-v1.json)；200 款审计摘要：[fleet-audit-summary-v1.json](fleet-audit-summary-v1.json)；线上探针：[live-flagship-probe-v1.json](live-flagship-probe-v1.json)。复现：`python3 research/phase-ii-agent02/audit_fleet.py` 会从 200 个原始分文件重新生成完整逐条 `fleet-audit-v1.json`。

## 发现延迟与证据

本轮是历史公开文件的深度补证，不宣称实时发现。K251702 决定日为 2025-11-10，PMC11096657 发表于 2024-02-12；本轮价值是把已有公开证据正确绑定到型号，而非提前量。

## 仍有限制

- 未取得英文最新版 MX850 IFU、R.00.03+ 修复验证、厂商转运澄清、产品级专利和 MX850 直接算法验证。
- TDS 是第三方镜像，证据等级 B；官方法文 IFU 为 A，中文为辅助翻译。
- FDA 官网对命令行直接下载返回 404，但网页读取通道成功取得原件内容；页码另以全文镜像的结构交叉核对。未把命令行 404 写成“文件未公开”。
- 现有 PDF 报告和线上页面尚未按新增证据重生成。

## 测试与安全

- 最终验收：`python3 verifier/v19/verify.py`，运行轨迹追加到 `verifier/runs/phase-ii-agent02-v19.log`。v18 保留发现 fleet 目录前的首轮标准与记录。
- 既有全目录 `tools/flagship_evidence_check.py` 基线为 4 fail/21 warn：4 个 fail 都是已有辅助汇总文件的 schema 未被旧检查器识别，并非本轮引入；不修改公共核心检查器，目标产品单独结构验收。
- 既有 96 项定向旗舰回归轨迹为 82 passed / 8 skipped / 6 failed；其中 5 个失败来自旧辅助 schema，另 1 个是测试仍断言 `_SLUGS == 9`，而真实 200 款目录加载后为 209。
- Micra 轮次另跑全部 15 个 `tests/test_flagship_*.py` 文件，共 223 项。当前与同环境原始 Micra 对照均为 200 passed / 8 skipped / 15 failed，失败节点一致；这组本地快照还暴露了渲染、图片和 fleet 等旧问题，不能与 96 项定向轨迹混算。
- 本轮为自审，没有独立审计 Agent。
- 无密钥、无生产写入、无部署、无合并。

## 与工程 Agent 交接

- 产品分文件已更新，未改共享大型索引。
- 论文关联增量单独在 [paper-associations-increment-v1.json](paper-associations-increment-v1.json)，由工程 Agent 审核合并。
- 原始文件候选：X10–X16 的 URL 均在产品主档；图片与文件统一由素材角色处理。
- 若要把新增内容公开，需由工程角色确认通用渲染器读取新增字段，重生成 MX850 PDF，再按项目发布流程验收。

## 下一轮任务

五款升级与 B125M、MX430、ePM10 新建档均已通过验收。下一步按 [research-queue-v1.json](research-queue-v1.json) 处理 Mindray iPM12，先锁定 FDA/UDI 与 V5.0，再绑定论文；同时保留所有既有产品的待补项，不把首轮升级写成最终完成。

## 复现

```bash
python3 research/phase-ii-agent02/audit_fleet.py
python3 research/phase-ii-agent02/upgrade_mx850.py
python3 research/phase-ii-agent02/upgrade_evita.py
python3 research/phase-ii-agent02/upgrade_masimo_root.py
python3 research/phase-ii-agent02/upgrade_micra_av2.py
python3 research/phase-ii-agent02/upgrade_triclip_g4.py
python3 research/phase-ii-agent02/build_ge_b125m.py
python3 research/phase-ii-agent02/build_philips_mx430.py
python3 research/phase-ii-agent02/build_mindray_epm10.py
python3 verifier/v19/verify.py
python3 verifier/v20/verify.py
python3 verifier/v21/verify.py
python3 verifier/v22/verify.py
python3 verifier/v23/verify.py
python3 verifier/v24/verify.py
python3 verifier/v25/verify.py
python3 verifier/v26/verify.py
```

`upgrade_mx850.py` 可重复执行，按来源 ID、claim ID、文档 ID 和问题文本幂等更新，不重复追加记录。
