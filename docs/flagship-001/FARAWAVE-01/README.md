# FLAGSHIP-001-01 · Boston Scientific FARAWAVE 1.0 脉冲电场消融导管（31 mm）纵向深度研究

**产品**: FARAWAVE 1.0 Pulsed Field Ablation Catheter, 31 mm
**REF**: M004PF41M401 · **UDI-DI**: 00191506043148 · **PMA**: P230030 · **FDA Product Code**: QZI · **召回**: Z-2278-2025 · **临床**: ADVENT, NCT04612244
**版本状态**: v0.6（2026-12-19，新增 Abbott Volt 竞争者档案）；本档案不替代完整监管申报文件与法律意见。

> **证据等级**: A=具体型号原始文件直接确认；B=准确型号或明确适用产品的可靠直接证据；C=同系列/同平台/明确关联的系统级证据；D=企业/领域背景；E=未证实候选。
> **状态**: fact=已公开事实；conflict=来源冲突保留；unknown=公开资料未披露；candidate=候选线索。

## 0. 给研发负责人的 90 秒结论

1. **身份明确**：31 mm FARAWAVE 导管的 REF 为 M004PF41M401，UDI-DI 为 00191506043148；UDI 记录显示单次使用、环氧乙烷灭菌、QZI 产品码。 [S03]
2. **系统级架构**：导管并非独立使用；IFU 明确与 FARASTAR 连接线和 FARASTAR 发生器配套，并兼容 FARADRIVE 可调弯鞘。 [S05][S01]
3. **设计特征**：5 条 spline、每条 4 个电极、共 20 个电极；部分展开为 basket、完全展开为 flower；31/35 mm 指完全展开直径；轴径 12F，OTW，0.035" 导丝，可用长度 115 cm。 [S05][S01]
4. **临床证据**：ADVENT（NCT04612244）为系统级随机对照非劣效研究，706 例入组（80 roll-in + 626 randomized）；主要安全 CSE 6/305 vs 4/302（非劣效界值 8%），12 个月治疗成功 73.3% vs 71.3%（贝叶斯后验均值；粗计数 204/305 vs 194/302；非劣效界值 15%）。 [S04][S08]
5. **原始批准为 PAF，S007 原文确认后续扩展**：2025-07-03 S007 批准信/SSED 明确 FARAWAVE/NAV 用于 PAF 的 PVI，以及症状性持续性 AF（episode duration <1 year）的 PVI+后壁消融；ADVANTAGE AF Phase 1（NCT05443594）为主要依据（260 Treatment，主要有效性 63.5%，LCL 57.3% vs 目标 40%；主要安全 2.3%，UCL 5.1% vs 目标 12%）。 [S04][S06][S15][S16]
6. **质量风险重点**：Z-2278-2025（cfres 214843）召回涉及 M004PF41M401/UDI 00191506043148 的电极带潜在裂纹；根因字段为 Nonconforming Material/Component，公开信息只到这里，不能推断未披露的内部制造细节。 [S07]
7. **不可编造的空缺**：完整 BOM、电极合金/厚度、波形与软件算法、生产成本/公差、内部质量记录均未公开；后续工程交流应作为待验证问题提出。

## 1. 产品精确身份

| 字段 | 值 | 来源/等级 |
|---|---|---|
| 制造商/召回公司 | Boston Scientific Corporation | S07 / A |
| PMA 申请人 | Farapulse, Inc.（Boston Scientific） | S06 / A |
| 品牌/系统 | FARAWAVE™；FARAPULSE™ Pulsed Field Ablation System | S06/S01 / A |
| 产品系列与型号 | FARAWAVE 1.0 PFA Catheter，31 mm | S05/S03 / A |
| REF / 版本型号 | M004PF41M401 | S03/S05/S07 / A |
| UDI-DI | 00191506043148（GS1 Primary） | S03/S07 / A |
| PMA / 产品码 | P230030 / QZI | S06/S14 / A |
| 原始批准 | 2024-01-30 | S06 / A |
| 临床研究 | ADVENT，NCT04612244 | S08 / A |
| 召回 | Z-2278-2025（cfres 214843，res event 97207） | S07 / A |

身份核对说明：Founder 给出的 UDI 链接在本地访问返回 HTTP 202 空页面 [S02]，同一 UDI 在 openFDA UDI API 返回唯一记录，召回记录同时绑定 M004PF41M401 与 00191506043148；交叉一致。AccessGUDID 人工浏览器复核列入待办。

## 2. 产品外观与形态（可链接资源清单）

- 官方产品页展示 FARAWAVE 的两种形态：部分展开 basket 与完全展开 flower，以及 20 电极布局；图片/视频版权归 Boston Scientific，本项目只记录链接、不复制图片，公开展示/出版前需授权或使用监管文件图。 [S01]
- IFU 器件说明包含分解图：远端 splines、部署机构、flush port、导丝 hub、电缆连接器、不透 X 线标记、5 splines × 4 electrodes、radiopaque tip、basket/flower 示例。 [S05]
- SSED 含试验设计与结果表（如 Table 12 主要安全），可作为公共监管图表引用；引用时注明 FDA PMA P230030 SSED 页码/表号。 [S04]
- **图片资产清单**：S01 产品页 hero/技术图（版权受限，仅链接）；S05 IFU 器件分解图（FDA 标签文件，标注来源/页码）；S04 SSED Tables/Figures（公共监管文件）；本档案未将图片二进制复制进仓库。

## 3. 产品功能与临床需求

FARAWAVE 用于肺静脉隔离（PVI）治疗药物难治性、复发性、症状性阵发性心房颤动；通过将导管置于肺静脉口/前庭并送达脉冲电场，使目标心肌产生不可逆电穿孔，阻断异常电传导。 [S04][S14] 公开资料显示 OTW 路径、可调弯鞘辅助，basket/flower 双构型适应不同肺静脉解剖。 [S01][S05] 原始 FDA 适应证为 PAF；后续 S007 标签补充与媒体报道指向持续性 AF 扩展（见第 12 节冲突/时间线）。 [S04][S06][S13]

局限：公开资料未给出 31 mm 单一型号的独立临床结果；ADVENT 为系统级研究，且不能外推到真实世界所有中心/术者。 [S04][S08]

## 4. 技术原理（通用 vs 厂商披露）

- **通用原理**：脉冲电场消融（PFA）通过高压短脉冲造成心肌细胞膜不可逆电穿孔，属于非热能主导的消融方式；FDA 产品码 QZI 的通用名称明确含 with Irreversible Electroporation。 [S14]
- **已披露的器件实现**：OTW 导管，12F，5 条 spline 各 4 个电极（共 20），basket/flower 展开；适配 FARASTAR 发生器和连接线。 [S05][S04]
- **未披露**：输出电压/脉宽/脉间间隔/脉冲串数与相位算法；不能根据物理一般原理猜造具体波形。列入 unknowns 与专利待验证。 [S04][S05]

## 5. 系统架构

| 组件 | 角色 | 证据级别 |
|---|---|---|
| FARAWAVE PFA Catheter（31/35 mm） | 目标导管，20 电极，OTW | A [S05] |
| FARASTAR PFA Generator | 能量发生器，IFU 要求配套 | A [S05][S04] |
| FARASTAR Catheter Connection Cable | 导管-发生器连接线 | A [S05][S04] |
| FARADRIVE Steerable Sheath（74 cm，REF M004PF21M402） | 可调弯鞘，兼容组件 | B/C [S01][S05] |
| FARASTAR Recording System / Stimulation 模块与电缆 | 系统级记录/刺激模块 | B [S04][S06] |
| FARAWAVE NAV 导管 | 后续/并行系统成员（非同一型号） | B [S06] |

## 6. 公开参数表（每项附单位、来源、等级）

| 参数 | 数值 | 单位/条件 | 来源 | 等级 |
|---|---|---|---|---|
| REF（31 mm） | M004PF41M401 | — | S03/S05/S07 | A |
| UDI-DI | 00191506043148 | GS1 Primary | S03/S07 | A |
| 轴外径 | 12F | French | S05/S01 | A |
| 完全展开直径 | 31 / 35 | mm；31 mm 目标型号 M004PF41M401（IFU 列出两 REF，需结合型号/UDI 使用） | S05/S01 | A |
| 可用长度 | 115 | cm | S01（厂商规格表） | C |
| 电极数 | 20 | 5 splines × 4 electrodes | S05/S01 | A |
| 导丝 | 0.035"，最小 180 | inch / cm | S01（厂商） | C |
| 鞘管 | FARADRIVE 74 cm，REF M004PF21M402 | cm | S01/S05 | B/C |
| 展开形态 | basket（部分）/ flower（完全） | — | S05 | A |
| 灭菌 | STERILE EO | 单次使用 | S05/S03 | A |
| 储存温度 | -29 至 60 | °C | S05 Handling and Storage | A |
| MRI | 标签无 MRI Safety 信息 | — | S03 | A |
| 电气分类 | CF 型，除颤防护 | 应用部分 | S05 | A |
| 材料披露 | 含钴（Cobalt, CAS 7440-48-4, EC 231-158-0） | — | S05 | A |
| BOM/公差/波形 | UNKNOWN | — | — | E |

> 页码/追溯说明：规格取自 IFU 的 Device Description / Device Details / Handling and Storage 章节 [S05] 与官网技术参数表 [S01]；正式出版版将在每一数值旁补 IFU 页码和 SSED 表号。SSED/IFU 原始 PDF 已下载至本地临时研究目录并在服务器端完成 pdftotext 提取。

## 7. 核心组件与材料

- **已披露**：20 电极（5 splines × 4）、basket/flower 双形态、12F 轴、含钴材料、radiopaque marker/tip、flush port、导丝腔/连接器；单次使用、ETO 灭菌。 [S05][S03]
- **仅作为行业背景（不应写成产品事实）**：PFA 电极常用的铂铱合金、聚合物绝缘层、脉冲发生器拓扑等，本档案未在公开 IFU 中取得具体材料牌号；不得猜造。 [S05]
- **完整 BOM、电极厚度/合金比例、绝缘层、软件算法**：unknown。

## 8. 技术演进

- 已确认：2024-01-30 原始批准；2024-10-18 S003 涉及 FARAWAVE Catheter 等组件更新；2024-10-24 S006 更新导管轴制造工艺；2025-07-03 S007 标签/适应证变更；2026-01-12 S012 标签变更。 [S06]
- 同期/后续名称：FARAWAVE NAV 导管（S003/S007 列出）与 FARAPOINT（S012）是系统/家族成员线索；不能未经验证就等同于目标型号的前代或继任。 [S06]
- 需下一轮补：FARAWAVE 1.0→NAV/其他型号的型号、参数、监管文件差异；精确代际命名需制造/监管文件。

## 9. 专利研究（候选，非确认）

- **WO2018201037A1**：公开检索片段标题为 *Systems, devices, and methods for delivery of pulsed electric field ablative energy to endocardial tissue*；受让人线索 Farapulse, Inc.；发明人线索 Raju Viswanathan、Allan Zingeler、Gary Long、Jean-Luc Pageard、Brittney Hachey；Founder 链接。[S10]
- **全文获取状态**：Google Patents 503；WIPO Patentscope 页面可打开但为 JS 动态内容无法提取正文；FPO 连接重置；Espacenet 403；Justia 403。仅在搜索片段层面取得书目线索，权利要求/附图/同族全文尚未取得。
- **关联等级 E（维持）**：不能确认该专利族的具体权利要求被 M004PF41M401 采用；只能作为技术背景和后续检索起点。下一轮需继续通过 EPO/WIPO 官方检索或人工查阅取得全文。

## 10. 学术论文

- **PMID 40412875**：*Catheters and Tools with Pulsed Field Ablation: Pentaspline Farawave.* Card Electrophysiol Clin. 2025 Jun;17(2):267-272；作者 Oates CP, Turagam MK。与目标技术直接相关，但属于导管/工具综述，不等同于 ADVENT 主报告或 31 mm 独立临床证据。 [S09]
- 其余 PFA 背景文献与本产品特异文献的区分列入后续：Europe PMC/Crossref/OpenAlex 尚未做针对性检索。不得把领域背景论文算作本产品临床证据。

## 11. 临床试验

**ADVENT（NCT04612244）** [S08][S04]

- 设计：前瞻性、多中心、随机、单盲（participant）、平行、贝叶斯自适应非劣效；对照组为 Force Sensing RFA 或 Cryoballoon 热消融。
- 样本：706 入组；80 roll-in + 626 randomized（PFA 313 vs thermal 313）；MITT 分析 305 vs 302。
- 时间：启动 2021-03-01；主要完成 2023-05-15；状态 COMPLETED。
- 主要安全：CSE 6/305 vs 4/302；非劣效界值 8%，SSED 报告后验概率 >0.999（预设阈值 0.966）。
- 主要有效性：12 个月 Treatment Success 73.3% vs 71.3%（贝叶斯后验均值；可信区间 68.1–78.1 vs 66.0–76.3）；粗计数 204/305 vs 194/302；非劣效界值 15%。
- **解释边界**：FARAPULSE 系统级研究；不能直接当作单一 31 mm 型号的独立临床表现；不能混用不同终点定义。

## 12. 监管技术资料与适应证冲突

- 原始 PMA P230030 批准 2024-01-30；原始 SSED 适应证为 PAF；ADVENT 支持其安全有效性结论。 [S04][S06]
- 之后共 27 条 PMA 记录（原始+补充）；关键补充：S002 PAS 协议（2024-06-18）、S003 组件更新（2024-10-18）、S007 标签/适应证（2025-07-03）、S012 标签（2026-01-12）。 [S06]
- **已解决的时间线/适应证差异**：原始 SSED 仅 PAF；S007 原始批准信和 SSED（2025-07-03）确认持续 AF（episode duration <1 year）的 PVI+后壁消融；商业产品页与扩展一致，但必须保留“原始 PAF”与“后续 PsAF（<1年）”时间线，不能把 <1 年扩大到全部持续性 AF。 [S01][S04][S06][S15][S16]
- **OCR/页脚冲突**：P230030B.pdf 提取文本页脚多次出现 PMA P240030；文件身份与 FDA 批准/召回均为 P230030。按 OCR/排版差异记录，待人工查原 PDF。 [S04]

## 11b. 持续性 AF 补充研究（ADVANTAGE AF Phase 1，NCT05443594）

- 来源：FDA P230030/S007 批准信与 SSED（2025-07-03，S007）；前瞻性、单臂、开放标签、多中心、无活性对照。 [S15][S16]
- 样本：355 入组；79 Roll-in；16 未做 index；260 Treatment 进入主要分析。
- 主要有效性：Treatment Success（急性成功+慢性成功，至 Day 360）63.5%，单侧 97.5% 下限 57.3% > 预设目标 40%（主要终点达标）；急性程序成功 259/260（99.6%）；93/260（35.8%）出现至少一种慢性失败模式，94 例主要有效性失败。
- 主要安全：6/260（2.3%）发生 device/procedure-related CSAE；单侧 97.5% 上限 5.1% < 预设目标 12%（主要安全终点达标）；无死亡、无未预期不良器械效应。
- 限制：单臂、无活性对照；不能外推到 episode duration >=1 年或其他人群；与 ADVENT PAF 试验不可混用。

## 13. 上市前工程验证

- SSED 对非临床/灭菌/包装等有章节；公开文本确认灭菌研究满足 SAL 10^-6，EO 残留处于可接受范围。 [S04]
- 公开文本对机械、电气、软件、生物相容性等具体测试数值未在本次提取中完整读出；列为 partial，不编造数值。
- 监管历史显示多次 30-day notice（cage formation、导管轴工艺、冲洗 luer、手柄供应商、电极 subassembly 产线、灭菌等）；这些是工艺/质量体系变更记录，不是临床效能证据。 [S06]

## 14. 上市后不良事件

openFDA MAUDE 宽口径 device.brand_name:FARAWAVE 查询时点 total = **5,665** 条；进一步用精确品牌 FARAWAVE PULSED FIELD ABLATION CATHETER, 31MM 拉取并分析 **862 条**：Malfunction 602、Injury 248、Death 12；其中 21 条 UDI-DI 精确等于 00191506043148，28 条含任一 UDI，1 条有 removal_correction_number。报告数和 product_problem 码不能当作故障数/发生率，Death=12 也不等于器械因果死亡。 [S11][S18] 详细分析见 maude-31mm-analysis.md。21 条精确目标 UDI 记录中 Injury 10 / Malfunction 8 / Death 3；与召回批号直接字符串重合 0（两套编号格式不同，不能据此证明不在召回范围）。唯一 crack 叙述为 flush port 开裂/分离（MDR 20217874），不是电极带裂纹；3 条 Death 叙述为术后心梗/血栓/心衰等，器械未返回、因果未裁定。详见 maude-udi21-crosscheck.md。 [S18]

## 15. 全球召回与安全警示（重点）

**Z-2278-2025** [S07]

- 召回公司：Boston Scientific Corporation；产品：FARAWAVE 1.0 Pulsed Field Ablation Catheter, Product ID M004PF41M401；UDI-DI 00191506043148。
- 状态：Open, Classified；事件发起 2025-06-25；FDA 发布 2025-08-08；cfres_id 214843；res_event_number 97207。
- 公开原因：部分受影响单元使用了特定设备制造，该设备可能造成导管远端 electrode bands 裂纹；root cause 字段为 Nonconforming Material/Component。
- 行动：Urgent Medical Device Removal（2025-06 信函），停止使用、隔离并退回受影响产品；批次号清单见 JSON recalls[0].batch_numbers（如 36543581 等共 19 个批次）。
- 公开边界：未披露内部制造参数/设备细节、实际发生率或现场失效统计；不得推断未公开根因。 [S07]
- 其他监管机构（BfArM/MHRA/Health Canada）本轮未完成针对性检索，列入覆盖矩阵待办；MedRadar radar.db 中命中 BfArM FARAWAVE 现场安全通告 1 条，可作为下一轮入口。 [S12]

## 16. 商业及企业战略

- 已核实：PMA 申请人为 Farapulse, Inc.，制造/召回公司为 Boston Scientific；产品页是 Boston Scientific 商业化页面。 [S01][S06][S07]
- 未核实：收购时间/对价、收入/市场份额、定价与医院渠道；SEC EDGAR、投资者材料尚未完成针对性核对。 [unknown]
- 结论：先记录已验证的公司/产品关系，不把推测的收购时间或市场份额写成事实。

## 17. 真实竞争产品对比

本轮已对 Medtronic PulseSelect 做核心身份/监管/规格/临床研究同口径核对，仍**不下跨试验疗效优劣结论**：

| 维度 | FARAWAVE 1.0 31 mm | Medtronic PulseSelect PFA loop catheter | Abbott Volt（候选） |
|---|---|---|---|
| 技术路线 | 5 splines×4 electrodes，basket/flower | loop 9 electrodes（厂商片段），固定间距 | balloon-in-basket，8 splines/电极（片段） |
| 具体型号/REF/UDI | M004PF41M401 / 00191506043148 | PSCC100 / 00763000617554；发生器 PSG100 | Volt PFA Catheter SE；UDI/REF 待锁定 |
| PMA/适应证 | P230030；PAF + 持续性 AF（<1年）S007 | P230017（2023-12-13）；PAF 或持续性 AF（<1年） | P250022（2025-12-19）；PAF/持续 AF（<1年） |
| 关键规格 | 12F、115cm、31/35mm、20 电极、OTW 0.035" | 9F 轴（bond 9.8F）、145cm、25mm loop、9 电极（厂商片段） | 12.5F OTW、balloon-in-basket、8 splines、3 磁传感器（片段） |
| 同口径临床 | ADVENT 随机对照 706；ADVANTAGE AF 单臂 260 | PULSED AF 非随机 421（PAF 66.7%，PsAF 55.3%；安全 0.7% each） | VOLT-AF IDE 单臂 392（PAF 81.1%，PeAF 63.3%；安全总体 1.9%） |

**结论限制**：PulseSelect 与 FARAWAVE 的研究设计不同（ADVENT 随机对照 vs PULSED AF 非随机单臂），不能直接比较成功率或宣称优劣；Abbott Volt 已核实 PMA P250022、适应证和 VOLT-AF IDE 摘要结果（PAF 81.1%、PeAF 63.3%，单臂），但仍缺 UDI/REF 与完整官方规格复核；Medtronic 厂商规格来自搜索片段且完整 PDF 抓取被拒。详见 competitor-pulseselect.md 与 competitor-volt.md。

## 18. 对中国医疗器械研发企业的启示（研究建议，不是既成事实）

1. **产品定义**：FARAWAVE 把导管形态（basket/flower）+ 可调弯鞘 + 发生器/连接线 + 系统化临床证据做成组合；立项时按系统而非单导管定义接口、兼容性与验证边界。依据 S01/S05/S04。
2. **电极/机械可靠性**：本次召回的核心信号是电极带裂纹（非符合材料/部件）；建议在 EVT/设计验证中加入电极带成型、焊接/装配、运输/展开循环后的裂纹检测与批次追溯。依据 S07（公开根因仅到该层级）。
3. **工程验证**：建立 20 电极一致性、展开形态/贴壁、能量递送和发生器闭环的测试矩阵；对公开未披露的波形参数，不要假设标准值，应自行做参数空间研究并满足注册要求。依据 S05/S04。
4. **临床策略**：先做 PAF 随机对照系统级研究，再通过追加研究与标签补充扩展持续性 AF；不要把系统级结果直接当作单一规格独立结果。依据 S04/S06/S08。
5. **质量体系**：FDA 记录的多次制造工艺/产线变更表明，PFA 导管质量体系需覆盖 cage formation、shaft、flush luer、手柄供应商、电极子装配等关键工序的变更控制和再验证。依据 S06。
6. **差异化方向**：手术流程简化、贴壁/透视需求、食管与膈神经保护、电极设计、真实世界证据；所有声明需有可重复的 bench/clinical 数据。

## 19. 未知信息与待验证问题

- 完整 BOM、电极合金/厚度、绝缘层材料、内部结构；FARASTAR 电压/脉宽/脉冲序列/总能量/算法；
- 真实成本、良率、内部公差、供应商、内部质量记录；
- 31 mm 单一型号的独立临床结果；持续性 AF 标签中 episode duration >=1 年的适应证边界（S007 仅 <1 年，S012 后续需另核）；
- 召回实际受影响批次使用数量、发生率与未披露工艺根因；
- SSED 中 bench/生物相容性/软件验证的完整数值与验收标准；
- 竞争产品同口径参数与临床结果；
- AccessGUDID 人工页面复核、BfArM/MHRA/Health Canada、SEC EDGAR 与投资者材料。

## 20. 完整参考资料与证据索引

完整来源表、覆盖矩阵与证据等级见 docs/flagship-001/FARAWAVE-01/sources.md；机器可读记录见 docs/data/flagship/FARAWAVE-01.json；参数与证据表见 docs/flagship-001/FARAWAVE-01/parameters-and-evidence.md；MAUDE 精确分析见 docs/flagship-001/FARAWAVE-01/maude-31mm-analysis.md；英文摘要见 docs/flagship-001/FARAWAVE-01/en-summary.md。

**访问日期**: 2026-12-19（UTC）。**原始文件**: SSED P230030B.pdf、IFU P230030C.pdf 已在服务器端下载并提取文本用于核验；生产服务器只读查询未写入任何数据。**未部署公共前端**。


## 2026-12-19 更新：Bench/工程验证
- 从 SSED P230030B 提取完整 bench/animal 证据：导管 8 类测试全部 PASS（含13.1Fr鞘使用条件）、电缆4项、发生器 IEC60601-1/EMC、12项生物相容性、12项猪研究/49头全部达标、EO灭菌 SAL10^-6。详见 bench-engineering.md；SSED 页脚 PMA 编号 P240030 vs openFDA P230030 的差异已标注。


## 2026-12-19 更新：PMA/鞘口径核实
- 审批函 P230030A（2024-01-30）确认 PMA P230030；SSED 页脚 P240030 属源文异常；IFU 明确 12F (4mm) 导管，bench 验收写 13.1 Fr sheath，两者并列保留。详见 pma-sheath-reconciliation.md。


## 2026-12-19 更新：原版IFU标签摘录
- P230030C PAF适应证、18+成人人群、6类禁忌、关键警告/注意事项已摘录；S007持续AF标签仍属独立增补文件。详见 ifu-label-extract.md。


## 2026-12-19 更新：S007 标签对比
- P230030S007D：新增持续AF（episode duration <1年，PVI+后壁隔离）；目标人群改为18+ adult cardiac arrhythmia patients；6类禁忌一致；新增LAPW操作章节与ADVANTAGE Phase1。详见 s007-label-comparison.md。


## 2026-12-19 更新：S007 警告差异
- S007 WARNINGS 主体沿用原版；新增 EMI 参考 FARASTAR capital equipment IFU 提示；未见专门posterior-wall警告；详见 s007-warnings-diff.md。


## 2026-12-19 更新：S007 PRECAUTIONS 差异
- S007 PRECAUTIONS 与原版一致，但原版中“>75岁数据有限”条目在 S007 全文中未出现（0次匹配）；原因未说明，不能据此宣称>75岁安全性已证实。详见 s007-precautions-diff.md。


## 2026-12-19 更新：ADVANTAGE AF 年龄边界
- 260 Treatment 平均66.2±9.3岁、中位67.5、范围35–87；SSED未报告>75岁亚组；与S007取消>75岁数据有限提示并列记录，不推断安全性。详见 advantage-af-age-boundary.md。


## 2026-12-19 更新：专利 WO2018201037A1
- Google Patents页面成功取得（990,616 bytes HTML）：申请PCT/US2018/029938、优先权2017-04-28、申请2018-04-27、公开2018-11-01、受让人Farapulse Inc；摘要与权利要求1（splines/电极/双构型）已提取；Google状态Ceased待WIPO官方复核；patent_candidates升级为B。详见 patent-wo2018201037a1.md。


## 2026-12-19 更新：US10172673B2
- 同族相关专利 US10172673B2（Farapulse；优先权2016-01-05，申请2017-09-21，授权2019-01-08；Google状态Active；29 claims）；claim1为splines/distal cap/不重叠loops；证据B；详见 patent-us10172673b2.md。


## 2026-12-19 更新：S007审批函
- P230030S007A：2024-11-25提交、2025-04-04修订、2025-07-03批准；扩展持续AF<1年PVI+后壁；包含FARAWAVE NAV；QZI。


## FLAGSHIP-002 前端研究交付（2026-12-19）
- [research-package-v1.json](../../data/flagship/FARAWAVE-01.research-package-v1.json)：20项前端包（高管摘要、技术介绍、参数、组件、时间轴、FDA页级证据、工程验证、临床、论文、专利、MAUDE 21条、召回、竞品、研发启示、未知/冲突、媒体索引引用、三层展示、4个研发问题）。
- [media-index.json](../../data/flagship/FARAWAVE-01.media-index.json)：官方页面/照片链接、IFU图1、SSED表、专利附图与原创重绘建议。
- [publication-v1-zh.md](publication-v1-zh.md) / [publication-v1-en-summary.md](publication-v1-en-summary.md)。
