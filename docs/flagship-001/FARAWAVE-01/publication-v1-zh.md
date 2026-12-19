# FARAWAVE 1.0 31 mm 脉冲电场消融导管 · 专业出版稿 v1

> 稿件性质：产业深度研究（ROLE 01）。面向研发、产品与投资读者；所有重要事实附来源与证据等级，详细数据见 [研究包 JSON](../../data/flagship/FARAWAVE-01.research-package-v1.json)。日期：2026-12-19。

## 30 秒管理层摘要
Boston Scientific FARAWAVE 1.0 31 mm 是经股静脉、5支条20电极的脉冲电场消融导管，PMA P230030；S007（2025-07-03）将适应证扩至持续 AF（episode <1 年）的肺静脉+后壁隔离。ADVENT 是系统级随机非劣效研究，31 mm 无独立临床；召回 Z-2278-2025（电极带潜在裂纹）仍在 Open, Classified。

## 5 分钟技术概览
FARAWAVE 1.0 是一次性使用、环氧乙烷灭菌的 12F（4 mm）多电极导管，远端完全展开直径有 31 mm 与 35 mm 两种。远端由五条支条组成，每条支条 4 个电极（共 20 个）；手柄滑块控制未展开、部分展开 basket 与完全展开 flower 三种形态。导管经 0.035 英寸导丝送入，配套 FARADRIVE 可调弯鞘（74 cm，REF M004PF21M402）、FARASTAR 连接电缆与 FARASTAR 发生器。IFU 还披露材料含钴（CAS 7440-48-4）、CF 型除颤防护，标签无 MRI Safety 信息。

工程验证来自 FDA SSED P230030B：导管 Table 1 的目视、尺寸、使用条件（可通过 13.1 Fr sheath、部署、无扭结/扭转）、电气、屈曲、压降、拉伸等测试全部 PASS；发生器和电缆完成电气安全（IEC 60601-1 Ed3.2）、EMC（IEC 60601-1-2 Ed4.1）、系统验证/确认；12 项生物相容性测试全部 PASS；EO 灭菌 ISO 11135:2014，SAL ≥10⁻⁶；12 项猪研究共 49 头，所有验收标准达标。一个需要研发注意的口径差异是：IFU 标称 12F，而 bench 使用条件验收写“fits in a 13.1 Fr sheath”，两者来源不同、不能合并改写。

临床部分是系统级证据：ADVENT（NCT04612244）随机、盲法、贝叶斯适应性非劣效，706 入组（80 roll-in + 626 random），PFA 与 RFA/CBA 对比；MITT 复合安全终点为 6/305 vs 4/302，12 个月治疗成功 73.3% vs 71.3%（贝叶斯后验均值；粗计数 204/305 vs 194/302），非劣效界值分别 8% 与 15%。**这些结果属于 FARAPULSE 系统，不能写成 31 mm 单一型号的独立临床结果。** S007 的 ADVANTAGE AF Phase 1 为前瞻、单臂、开放、多中心，355 入组、260 Treatment，主要有效性 63.5%（单侧 97.5% LCL 57.3% > 目标 40%），CSAE 6/260（2.3%），支持持续 AF（episode <1 年）PVI+后壁标签。

## 20 分钟以上深入研究
### 1. 标签与时间线
- 2021-03-01：ADVENT 开始入组（NCT04612244）。
- 2024-01-30：PMA P230030 原始批准（PAF 适应证）；Product Code QZI。
- 2025-06-25：召回 Z-2278-2025 发起；2025-08-08 FDA 发布。
- 2025-07-03：PMA S007 批准持续 AF（episode <1 年）PVI+后壁；同次标签包含 FARAWAVE NAV 导管。
- 2026-12-19：本档案数据核验时点。

### 2. FDA 原始资料与页码
| 文件 | 关键页 | 事实 |
|---|---|---|
| P230030A 审批函 | p1 | 2024-01-30；Re P230030；Boston Scientific；QZI |
| P230030B SSED（40 页） | p2, p5–9, p37 | p2 原始 PAF 适应证；p5 Table 1 bench；p6 Table 2/3/4 与动物研究开始；p9 灭菌 SAL 10⁻⁶；p37 ADVENT 结论 |
| P230030C IFU（65 页） | p2, p3, p7, p9, p38 | p2 12F/31/35mm/适应证；p3 禁忌/WARNINGS；p7 PRECAUTIONS；p9 临床研究；p38 发生器适应证 |
| P230030S007A 审批函 | p1 | 2025-07-03；2024-11-25 提交、2025-04-04 修订；持续 AF <1 年 PVI+后壁；含 FARAWAVE NAV |
| P230030S007B SSED（32 页） | p6, p15 | p6 ADVANTAGE AF 设计；p15 年龄基线 66.2±9.3（中位67.5，范围35–87） |
| P230030S007D IFU | p2 等 | 持续 AF 适应证；18 岁以上 adult cardiac arrhythmia patients；6 类禁忌与原版一致 |

**冲突保留**：P230030B 页脚显示 P240030（审批函与 openFDA 为 P230030，P240030A URL 404），视为源文异常；原版 IFU 有“>75 岁数据有限”，S007 全文无该句，ADVANTAGE AF SSED 未报告 >75 亚组——不推断安全性。详见 [PMA/鞘核实](pma-sheath-reconciliation.md)、[S007 标签对比](s007-label-comparison.md)、[S007 注意事项差异](s007-precautions-diff.md)。

### 3. 工程证据：从测试类别到设计含义
- **8 类导管测试全部 PASS**（Table 1）：目视、尺寸、使用条件、电气连续性、屈曲、压降、拉伸（ISO 10555-1:2013）、腐蚀。使用条件测试通过 13.1 Fr sheath，模拟使用后无扭结或扭转损伤；不能直接当成 12F 临床兼容性的证明。
- **系统级电气/EMC/验证**：发生器 IEC 60601-1 Ed3.2、IEC 60601-1-2 Ed4.1、系统验证与用户确认均通过；这是安全与设计输入符合性证据，不等于临床优效。
- **生物相容性 12 项 PASS**：细胞毒性、致敏、皮内、急性全身毒性、热原、溶血、补体、PTT、血小板/白细胞、羊血栓形成等；EO 灭菌 ISO 11135、SAL 10⁻⁶。
- **动物研究 12 项/49 头猪全部达标**：GLP 30天慢性猪（31/35mm、nominal/upper bound）、非GLP最大输出、IVC伴食管接触21天、急性下游组织等；动物存活性与验收达标，但不能直接等同于人体长期安全性。
- **未公开**：完整 BOM、合金成分/厚度、脉冲参数、软件算法、生产公差、内部质量记录。

### 4. 上市后安全与召回
- **MAUDE 有三层口径**：宽品牌 FARAWAVE 5,665 条；精确品牌 31MM 862 条（Malfunction 602/Injury 248/Death 12）；精确 UDI 00191506043148 21 条（Injury 10/Malfunction 8/Death 3）。报告数不是故障率；Death 是报告类型，不是裁定因果。
- **21 条 UDI 逐条核验**：年份 2024：19、2026：2；13 条含批号；与召回批号直接字符串重合 0 条，但 MAUDE 批号多为 10 位内部格式、召回批号为 8 位，**0 重合不能证明不在召回范围**；唯一 crack 叙述（MDR 20217874）是 flush port 开裂/分离，不是电极带裂纹；3 条 Death（20171455、20747622、20984117）为叙述性报告，未裁定因果。详见 [MAUDE 21 条核验](maude-udi21-crosscheck.md)。
- **召回 Z-2278-2025**：cfres 214843、res 97207；产品 M004PF41M401 / UDI 00191506043148；发起 2025-06-25、发布 2025-08-08；状态 Open, Classified；原因为特定制造设备可能导致导管远端电极带裂纹；根因字段 Nonconforming Material/Component；Urgent Medical Device Removal（2025年6月信函）；20 个批号（示例 36543581、36543644、36543646、36568553）。召回记录未给发生率。

### 5. 专利与竞争
- **WO2018201037A1**（PCT/US2018/029938）：优先权 2017-04-28、申请 2018-04-27、公开 2018-11-01；受让人 Farapulse Inc；Google 状态 Ceased；摘要与权利要求 1 已提取（第一/第二导管、splines/电极、双构型）。证据等级 B；详见 [专利档案](patent-wo2018201037a1.md)。
- **US10172673B2**：优先权 2016-01-05、申请 2017-09-21、授权 2019-01-08；相关联 US15/711,266；Google 状态 Active；29 claims；权利要求 1 重点为 splines 形成非重叠 loops、三凹曲线与远端帽。详见 [专利档案](patent-us10172673b2.md)。两项均**不是 FTO/侵权结论**，需官方认证与法律分析。
- **Medtronic PulseSelect**：P230017（2023-12-13）；PSCC100/UDI 00763000617554；PULSED AF 非随机非盲，421 入组/150+150 分析，PAF 66.7%、PsAF 55.3%，安全每臂 0.7%。**Abbott Volt**：P250022（2025-12-19）；VOLT-AF 单臂 392 入组/320 治疗，PAF 81.1%、PeAF 63.3%。与 ADVENT 的设计、终点和时间点不同，**不能直接比较百分比**。

### 6. 研发启示
1. **适应证边界与证据同源**：S007 的持续 AF 仅限 <1 年，且为单臂研究支持；注册、市场与临床团队应共享同一证据边界。
2. **12F vs 13.1 Fr 口径**：标签标称与 bench 验收条件矛盾时，应追溯测试方案与工装；对外资料需标注条件。
3. **召回根因 ≠ 所有 MAUDE 同类词**：Z-2278-2025 电极带裂纹与 MDR 20217874 flush port 开裂是不同失效模式；质量分析要按组件/批次拆分。
4. **不能把系统级试验当单型号数据**：ADVENT 与 ADVANTAGE AF 均为 FARAPULSE 系统级研究，31 mm 独立临床仍是缺口。
5. **数字传播纪律**：MAUDE 报告数、关键词命中、Death 报告类型均非发生率/因果；可在演示中作为风险信号与溯源入口，不可做故障率。

## 参考与数据边界
- 研究包：[FARAWAVE-01.research-package-v1.json](../../data/flagship/FARAWAVE-01.research-package-v1.json)
- 媒体索引：[FARAWAVE-01.media-index.json](../../data/flagship/FARAWAVE-01.media-index.json)
- 工程：[bench-engineering.md](bench-engineering.md)；标签：[ifu-label-extract.md](ifu-label-extract.md)；年龄：[advantage-af-age-boundary.md](advantage-af-age-boundary.md)
- 本稿为事实综合与研发解读；不是法律、临床或投资建议。未取得完整原文的规格/图片已标注限制，不以推断替代事实。

---

## 来源与可追溯性

- 本文所依据的完整来源表见 [产品主档 sources](../../data/flagship/FARAWAVE-01.json)（29 条，含 A–E 证据等级与链接）；研究包见 [research-package](../../data/flagship/FARAWAVE-01.research-package-v1.json)；媒体索引见 [media-index](../../data/flagship/FARAWAVE-01.media-index.json)。
- 本文的数字、证据类型与适用边界以 research-package 与主档来源为准；本文不替代医学、法律或投资判断。