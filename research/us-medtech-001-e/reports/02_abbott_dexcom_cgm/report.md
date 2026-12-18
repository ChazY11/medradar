# Abbott 与 Dexcom：CGM 竞争从传感器精度走向多指标、闭环与支付

**项目：US MEDTECH DEEP RESEARCH 001-E｜研究基准日：2026-12-18**

## 执行摘要

Abbott 与 Dexcom 的竞争已经不能概括为“谁的传感器更准”。2025 年 Abbott 的 CGM 销售额为 **76 亿美元**，剔除汇率影响同比增长 17.4%；Dexcom 公司总收入为 **46.62 亿美元**，同比增长约 15.6%。前者是 CGM 产品线销售，后者是公司总收入，二者不能直接换算市场份额，但足以说明两家公司都已形成大规模、持续更换传感器的商业系统。Abbott 的 Diabetes Care 分部总收入更高，为 79.98 亿美元，也不能与 CGM 销售额混用([SEC/Abbott](https://www.sec.gov/Archives/edgar/data/1800/0001628280-26-010185-index.html), [SEC/Dexcom](https://www.sec.gov/Archives/edgar/data/1093557/000109355726000027/dxcm-20251231.htm))。

真正的竞争分为四层。底层是电化学传感、工厂校准、佩戴时长与首日性能；第二层是低血糖报警、数据共享和 AID 闭环兼容；第三层是 OTC 产品、消费软件与教练服务；第四层是临床证据、报销和制造质量。Dexcom G7 15 Day 把标称佩戴延长到 15.5 天并报告 8.0% MARD，Abbott Libre Plus 系列则通过一分钟数据、15 天佩戴和越来越多的泵端合作保持竞争力。2026 年 Abbott Libre Duo 10 Day 又增加了连续酮体监测，把竞争从“血糖读数”推进到“急性风险预警”([SEC/Dexcom](https://www.sec.gov/Archives/edgar/data/1093557/000109355726000027/dxcm-20251231.htm), [FDA/Libre Duo](https://www.fda.gov/news-events/press-announcements/fda-authorizes-first-wearable-device-continuously-monitors-both-ketone-levels-and-blood-sugar))。

本报告的核心判断是：**Abbott 当前更像规模化、多人群、多指标的生物传感平台，Dexcom 更像以闭环生态和临床证据驱动支付的专科平台**。这个判断不是永久排名。Libre Duo 尚未证明真实世界商业与临床价值，Dexcom 的 CONNECT 研究也不等于 OTC Stelo 或健康人群获益；两家公司同时面临严重的质量与真实世界可靠性考验。对中国企业而言，单纯复制一个 15 天传感器很难形成长期优势，必须同时解决低值高频制造、算法兼容、临床证据、支付路径和全生命周期质量监测。

## 1. 产品边界：同叫 CGM，适应证与商业角色并不相同

![主要 CGM 产品的标称佩戴与已披露 MARD](assets/r02_product_comparison.png)

| 产品 | 监管与人群 | 标称佩戴 | 数据与使用边界 | 战略角色 |
|---|---|---:|---|---|
| Dexcom G7 | 处方 iCGM，2 岁及以上糖尿病 | 10 天 + 12 小时宽限 | 30 分钟预热；处方报警和多种 AID 集成 | 儿童、泵用户与既有 Dexcom 生态核心 |
| Dexcom G7 15 Day | 处方 iCGM，18 岁及以上糖尿病 | 15 天 + 12 小时宽限 | 60 分钟预热；MARD 8.0%；兼容需按泵逐项确认 | 降低更换频率，强化成人与 Medicare 渠道 |
| Libre 2 Plus / 3 Plus | 处方 iCGM，2 岁及以上 | 15 天 | 每分钟数据；可选报警；Plus 传感器降低部分电活性干扰 | 大规模处方平台与 AID 扩张 |
| Dexcom Stelo | OTC，初始为 18 岁以上非胰岛素人群；2026 扩至 2 岁以上 | 最长 15 天 | 不用于问题性低血糖，不用于胰岛素剂量决策 | 非胰岛素糖尿病、糖尿病前期与消费健康入口 |
| Abbott Lingo | OTC，18 岁以上非胰岛素健康消费者 | 14 天 | 个性化教练，不用于疾病诊断 | 健康消费与行为习惯服务 |
| Abbott Libre Rio | OTC，18 岁以上非胰岛素 2 型糖尿病 | 15 天 | 40–400 mg/dL 测量范围；获批不等于已规模销售 | 处方与消费之间的糖尿病患者入口 |
| Abbott Libre Duo 10 Day | De Novo，2 岁及以上糖尿病 | 10 天 | 同时监测葡萄糖与酮体；iCGM/iCGK 标准 | 多指标急性风险管理平台 |

产品信息来自 FDA、SEC 与厂商标签。Stelo 2024 年初始批准明确不面向使用胰岛素或有问题性低血糖者，2026 年儿科扩展仍然限定非胰岛素人群；Libre Duo 则是面向糖尿病患者的处方类双指标平台，不能把两者放在同一个“OTC 消费 CGM”篮子里([FDA/Stelo](https://www.fda.gov/news-events/press-announcements/fda-clears-first-over-counter-continuous-glucose-monitor), [FDA/Stelo Children](https://www.fda.gov/news-events/press-announcements/fda-clears-first-over-counter-continuous-glucose-monitor-children), [FDA/Libre Duo](https://www.fda.gov/news-events/press-announcements/fda-authorizes-first-wearable-device-continuously-monitors-both-ketone-levels-and-blood-sugar))。

这一分层决定了研发与商业指标不同。处方端要证明低血糖和快速变化场景下的准确性、报警性能、数据连续性以及与泵的安全交互；OTC 端要证明用户能否理解曲线、是否改变行为、是否持续复购，并防止将健康信息误当诊断。多指标端还要增加第二分析物的校准、交叉干扰、报警阈值和临床行动路径。把“每分钟一个读数”或“佩戴 15 天”跨层级比较，会掩盖真正决定产品风险的标签和软件约束。

## 2. 精度与佩戴：MARD 不是跨研究排名表

Dexcom 2025 年 10-K 报告 G7 15 Day 的整体 MARD 为 8.0%，94.2% 读数位于对照值 ±20%/±20 mg/dL 内；用户指南则列出 130 名受试者、20,255 个配对读数及 94.3% 的相应比例。Libre Plus 的多中心研究在 149 名成人中得到 8.2% MARD 和 94.2% 的 ±20%/±20 mg/dL 比例，在 124 名 6–17 岁受试者中得到 8.1% 和 94.0%。两个数字接近，但研究人群、血糖操纵、比较方法、分析子组和传感器型号并不完全相同，不能据此宣布 8.0% 对 8.2% 构成有意义的临床胜负([SEC/Dexcom](https://www.sec.gov/Archives/edgar/data/1093557/000109355726000027/dxcm-20251231.htm), [G7 User Guide](https://www.usmed.com/wp-content/uploads/2025/12/G7-15-CGM-Users-Guide-compressed.pdf), [Alva et al.](https://pmc.ncbi.nlm.nih.gov/articles/PMC11977615/))。

更有决策价值的是分时段和真实佩戴。Libre Plus 研究中，成人首日 MARD 为 12.8%，显著高于总体 8.2%；成人与儿童 15 天传感器生存概率估计分别为 83.1% 和 76.8%，未存活主要来自脱落。该研究由 Abbott 资助，且部分作者为 Abbott 员工，这不使数据失效，但要求将其视为厂商支持证据并等待独立真实世界复核。对采购者而言，标称 15 天只能计算理论年用量，实际成本应按提前失效、替换、皮肤反应和数据缺口修正([Alva et al.](https://pmc.ncbi.nlm.nih.gov/articles/PMC11977615/))。

### 2.1 研发验收应从总体均值转向失败分布

平均 MARD 会掩盖最需要安全性的场景。低血糖读数偏低可能导致过量补碳或延迟胰岛素，偏高则可能导致错误追加胰岛素；首日、快速变化、极端血糖、维生素 C 等干扰、传感器脱落和蓝牙断连都可能形成不同失败机制。Dexcom 的 FDA 警告信涉及制造过程中葡萄糖浓度监测、低氧与对乙酰氨基酚测试以及风险评估方法，说明精度不仅是实验室算法问题，也是产线过程控制问题([FDA/Dexcom Warning](https://www.fda.gov/inspections-compliance-enforcement-and-criminal-investigations/warning-letters/dexcom-inc-700835-03042025))。

因此，新产品的技术尽调应索取按佩戴日、血糖区间、变化速率、年龄、传感器批次和临床中心分层的数据，并核查报警检出率与真实报警率。对儿童、孕妇、胰岛素泵用户和低血糖无知觉者，不能用健康成人的总体均值替代。MedRadar 的监测也应把 510(k) 补充、标签变更、警告信、召回和不良事件聚类放在同一产品代际下，避免只追踪首次获批日期。

## 3. Libre Duo：第二分析物改变了什么

Libre Duo 10 Day 是 2026 年最重要的 CGM 新变量。FDA 通过 De Novo 授权其用于 2 岁及以上糖尿病患者，既是美国首个连续酮体监测可穿戴设备，也是首个在同一装置中连续监测葡萄糖与酮体的产品。FDA 的临床项目包含六项研究、600 多名受试者，结果显示设备能在 10 天佩戴期内跟踪具有临床意义的酮体差异，包括在 DKA 发生前识别酮体升高。授权同时建立特殊控制，这意味着后来者可围绕新标准开发，但也意味着第二分析物的性能与标签要求成为明确监管对象([FDA/Libre Duo](https://www.fda.gov/news-events/press-announcements/fda-authorizes-first-wearable-device-continuously-monitors-both-ketone-levels-and-blood-sugar))。

其临床价值不是给 App 多一条曲线，而是填补“葡萄糖看起来并未极端升高，但酮体正在快速上升”的决策盲区，尤其可能涉及 SGLT2 抑制剂相关正常血糖性 DKA、儿童、胰岛素缺乏和疾病状态。不过，FDA 授权并不证明所有人群都能减少住院或死亡，也不证明连续酮体报警不会造成焦虑与过度就医。真实世界验收应关注预警提前量、阳性后采取行动的比例、假阳性、急诊利用、DKA 发生率、用户理解以及泵端兼容，而不是只记录“全球首创”。

### 3.1 多指标平台的技术与商业门槛

第二分析物会增加传感化学、选择性、漂移、校准和算法复杂度。葡萄糖与 β-羟丁酸需要分别验证测量范围、干扰物和临床阈值，系统还要处理两种数据流不同步、趋势冲突和传感器提前失效。Abbott 官方称 Libre Duo 可与最新 Libre App 和数字生态结合，并面向主流 AID 兼容设计，但具体泵端使用仍需逐项监管和合作方验证，不能将“设计兼容”写成“所有 AID 已兼容”([Abbott/Libre Duo](https://finance.yahoo.com/healthcare/articles/abbott-receives-fda-authorization-worlds-184900767.html))。

商业上，多指标可能形成更高临床价值与差异化定价，也可能增加成本并缩窄最受益人群。若 Abbott 能把酮体预警转化为内分泌医生和支付方可接受的急性风险管理，其竞争位置将从低价规模平台进一步上移；若真实世界提前量不足、报警疲劳或价格不被接受，Libre Duo 也可能成为小众高端产品。当前对“多指标将取代单一葡萄糖”的置信度仅为中低，对“多指标会成为重要差异化分支”的置信度为中高。

## 4. AID 生态：护城河在接口与验证，不在品牌总数

Dexcom G7 已公开支持 iLet Bionic Pancreas、Omnipod 5、Tandem Mobi 和 t:slim X2；G7 15 Day 的兼容 rollout 则需要按具体泵逐步完成。Dexcom 官方患者升级信息仍提醒，部分 Tandem 用户应继续使用 G7，儿童也应按具体兼容说明选择。Abbott 在 2023 年取得 Libre 2/3 修改传感器用于 AID 的 FDA 许可，Libre 2 Plus 随后与 t:slim X2 集成；Libre 3 Plus 也已进入 iLet、twiist、t:slim X2 等生态，Omnipod 5 则必须区分 Libre 2 Plus 与其他 Libre 型号([Dexcom/AID](https://www.dexcom.com/en-us/all-access/managing-diabetes/automated-insulin-delivery-aid-system), [Abbott/AID Clearance](https://abbott.mediaroom.com/2023-03-06-U-S-FDA-Clears-Abbotts-FreeStyle-Libre-R-2-and-FreeStyle-Libre-R-3-Sensors-for-Integration-with-Automated-Insulin-Delivery-Systems), [Abbott/Pump Compatibility](https://www.freestyle.abbott/us-en/products/insulin-pump-compatibility.html))。

AID 的进入壁垒包括临床责任、通信可靠性、网络安全、算法状态管理和上市后变更协调。传感器每更新一代，泵厂商可能需要重新验证读数格式、预热、报警、断连和失效行为；泵算法更新也可能反向影响传感器标签。用户看到的是一个“可连接”图标，背后是两家的质量系统和监管文件必须同步。因而，合作伙伴名单只有在对应型号、软件版本、地区和商业上线时间明确时才具有意义。

### 4.1 Dexcom 的生态优势正在受到挑战，但没有消失

Dexcom 的先发优势来自更广泛的泵端合作、Dexcom Share/Follow、Clarity 和直接手表连接。Abbott 则利用 Libre 的大规模用户基础、低成本和一分钟数据吸引泵厂商，已经从“没有 AID”转为多平台可选。竞争正在从“是否有集成”转为“是否保留全部功能”：是否支持同时连接接收器、手机与泵，是否允许照护者远程查看，是否可在泵工作时保留报警，是否能在新传感器上市首日就兼容。

对中国企业而言，封闭接口短期能降低工程复杂度，长期会把产品排除在闭环生态之外。更可行的策略是先与一家泵或笔厂商完成深度联合验证，建立可复用的数据字典、失效状态、版本兼容和网络安全契约，再逐步扩展。没有联合临床和售后责任划分的“开放 API”不是真正生态。

## 5. OTC 与消费健康：扩大人群不等于扩大临床价值

Abbott 将 OTC 拆成 Lingo 与 Libre Rio：前者面向希望改善健康与保健的成人，强调个性化教练且明确不用于疾病诊断；后者面向不使用胰岛素、主要通过生活方式管理的 2 型糖尿病成人，测量范围为 40–400 mg/dL。Dexcom Stelo 则面向非胰岛素人群，2024 年首个 OTC 适应证不包括问题性低血糖，2026 年通过既有临床与真实世界证据扩展到 2 岁及以上非胰岛素人群。三者共同说明，OTC 创新很大部分是产品标签、软件解释、渠道与教练服务的创新，而不是传感器原理的突然改变([Abbott/Lingo-Rio](https://abbott.mediaroom.com/2024-06-10-Abbott-Receives-U-S-FDA-Clearance-for-Two-New-Over-the-Counter-Continuous-Glucose-Monitoring-Systems), [FDA/Stelo Children](https://www.fda.gov/news-events/press-announcements/fda-clears-first-over-counter-continuous-glucose-monitor-children))。

OTC 商业难点是留存。用户初次看到餐后曲线可能产生强烈兴趣，但几周后信息边际价值下降，若没有教练、复查、家庭成员、医生或支付方持续参与，传感器可能从医疗耗材变成一次性体验。Dexcom 2025 年直接渠道收入为 7.03 亿美元，高于 2024 年 6.029 亿美元，但该渠道不等于 Stelo 收入，不能把增长全部归因于 OTC。Libre Rio 获批也不等于实际规模化上市，研究数据库必须把 `clearance`、`launch`、`first_reorder` 和 `covered_lives` 分开([SEC/Dexcom](https://www.sec.gov/Archives/edgar/data/1093557/000109355726000027/dxcm-20251231.htm))。

### 5.1 CONNECT 支持非胰岛素糖尿病管理，不是“人人都该戴”

CONNECT 是 Dexcom 推动非胰岛素人群证据的重要一步。该多中心随机试验纳入 283 名非胰岛素治疗的 2 型糖尿病成人，在 22 个以上基层医疗点随访 26 周，CGM 组 A1C 改善比常规护理组多约 0.9 个百分点；约 40% 受试者使用 GLP-1，提供了联合管理背景。研究由 Dexcom 资助，试验提供传感器且随访接触较多，真实世界依从性与效果可能更低，延长阶段和支付方研究仍然必要([NEJM/CONNECT](https://www.nejm.org/doi/full/10.1056/NEJMoa2608571), [Dexcom/CONNECT Design](https://provider.dexcom.com/patient-outcomes/emerging-data))。

该试验使用的是处方 Dexcom G7，不是直接验证 Stelo，也不是无糖尿病人群的随机试验。它支持“在合适的非胰岛素 2 型糖尿病患者中，连续数据结合管理可改善血糖”，不支持“健康人长期佩戴必然改善代谢”。支付方还会问效果能否持续、是否减少并发症与总成本、哪些亚组最受益。CMS 2026 年 12 月拟议 LCD 也没有全面放开，而是聚焦至少三个月非胰岛素药物治疗后仍未达标的人群；截至基准日仍是拟议政策，不能写成 Medicare 已全面覆盖([CMS/Proposed LCD](https://www.cms.gov/medicare-coverage-database/view/lcd.aspx?lcdid=40282&ver=13))。

## 6. 商业模式：规模、渠道与研发投入相互强化

![2025 年商业规模与增长口径](assets/r02_commercial_scale.png)

Abbott 的 CGM 业务具有更大的销售规模，Dexcom 则保持纯血糖生物传感公司的聚焦。Abbott 2025 年 CGM 销售 76 亿美元，2024 年为 64 亿美元；Dexcom 2025 年收入 46.62 亿美元，2024 年为 40.33 亿美元。Abbott 公司研发支出为 29.42 亿美元，Dexcom 为 5.991 亿美元，前者还包括其他医疗器械、诊断、营养与药品业务，不能据此推断 CGM 单项投入。真正值得观察的是 CGM 销售增长能否继续覆盖新传感化学、产线、临床和数字生态投入([SEC/Abbott](https://www.sec.gov/Archives/edgar/data/1800/0001628280-26-010185-index.html), [SEC/Dexcom](https://www.sec.gov/Archives/edgar/data/1093557/000109355726000027/dxcm-20251231.htm))。

渠道也是壁垒。Abbott 通过 Libre 的全球覆盖、药房与报销体系扩大处方基本盘，再用 Lingo 进入消费健康；Dexcom 通过 DME、药房、泵合作伙伴和直接渠道形成组合。G7 15 Day 先通过 DME 上市并突出 Medicare 覆盖，说明新产品发布首先服务支付路径，而不仅是零售曝光。对于后来者，若只获得 FDA 许可而没有经销、替换、报销编码、客服与临床培训，标称产品优势很难转化为持续收入([Dexcom/G7 15 Day Launch](https://secure.businesswire.com/news/home/20251120288721/en/Dexcom-G7-15-Day-Continuous-Glucose-Monitoring-System-to-Launch-on-Dec.-1-in-the-United-States))。

## 7. 质量与制造：增长越快，失效的绝对人数越大

Abbott 部分 Libre 3 和 Libre 3 Plus 传感器因读数低于真实血糖，在 2026 年 2 月被 FDA 列为 Class I 召回。FDA 页面称，截至 2026 年 1 月 7 日，Abbott 报告 860 起严重伤害和 7 起死亡与该问题相关；这些数字是相关报告，不是发生率，也不能在缺少暴露人数时与其他产品直接比较。公司表示问题与多条产线中的一条有关，已识别并解决制造原因，且不影响其他 Libre 产品。后续监测应验证受影响批次是否受控、同类偏低读数是否重复，以及 CAPA 是否经 FDA 关闭([FDA/Abbott Recall](https://www.fda.gov/medical-devices/medical-device-recalls-and-early-alerts/glucose-monitor-sensor-recall-abbott-diabetes-care-removes-certain-freestyle-libre-3-and-freestyle), [FDA/Abbott Company Notice](https://www.fda.gov/safety/recalls-market-withdrawals-safety-alerts/abbott-initiates-medical-device-correction-certain-freestyle-librer-3-and-freestyle-libre-3-plus))。

Dexcom 也不是无质量负担。FDA 2025 年警告信要求公司充分回应 G6/G7 制造与风险评估问题；同年部分 G6、G7、ONE、ONE+ 接收器因扬声器可能失效而召回，FDA 页面列出至少 56 起受伤报告、无死亡报告。传感器本身准确并不能弥补接收器不发声、App 不推送或用户收不到报警。全系统风险应按“传感—传输—显示—声音—照护者”链条评估，而非只评估传感器本体([FDA/Dexcom Warning](https://www.fda.gov/inspections-compliance-enforcement-and-criminal-investigations/warning-letters/dexcom-inc-700835-03042025), [FDA/Dexcom Receiver Recall](https://www.fda.gov/medical-devices/medical-device-recalls/continuous-glucose-monitor-receiver-recall-dexcom-inc-removes-certain-dexcom-g6-g7-one-and-one))。

## 8. 竞争壁垒评分：谁在哪一层更强

| 能力层 | Abbott 当前优势 | Dexcom 当前优势 | 主要不确定性 |
|---|---|---|---|
| 规模与制造 | CGM 销售规模更大，全球 Libre 基本盘 | 纯 CGM 聚焦，收入持续增长 | 大规模召回与产线偏差可能放大品牌损伤 |
| 多指标 | Libre Duo 已取得双葡萄糖—酮体 De Novo | 多指标布局缺少同等级已授权产品 | 真实世界临床效用、成本与商业上市 |
| AID 生态 | Libre Plus 合作快速增加，一分钟数据 | 合作历史、Clarity、Share/Follow 与多设备连接 | 新型号兼容不同步，合作方自我平台化 |
| OTC 分层 | Lingo 与 Libre Rio 双人群设计 | Stelo 先发、儿科扩展与 App 迭代 | 复购、教练效果、非糖尿病获益证据不足 |
| 临床与支付 | 大规模真实使用与既有报销 | CONNECT 随机试验强化非胰岛素证据 | CMS 最终覆盖范围、真实世界持续性 |
| 质量与可靠性 | 新传感器设计和广泛标签覆盖 | 新 G7 15 Day 精度与佩戴提升 | 双方均有召回、警告或失效风险 |

这个评分不是静态榜单。Abbott 的多指标领先可能在 2026 年后改变竞争重心，但 Dexcom 可通过 CONNECT、支付扩围和 AID 深耕巩固非胰岛素及闭环人群。若 Libre Duo 的真实世界效果不佳，Abbott 的“平台领先”会退回“产品首创”；若 CMS 最终覆盖比拟议更窄，Dexcom 的支付催化也会后移。对中国企业的启示是，应选择一个能够形成完整证据链的层级建立优势，而不是每一层都做但每层都缺关键验证。

### 8.1 董事会应按人群拆分经营指标

CGM 业务不能用一组公司总指标管理。处方胰岛素人群应跟踪活跃传感器数、与 AID 连接的活跃用户比例、报警链完整率、每千传感器严重投诉、首日与低血糖性能和泵端留存；非胰岛素糖尿病人群应跟踪医生推荐率、六个月持续佩戴率、A1C 与目标范围内时间变化、支付覆盖和单用户年成本；消费健康人群则应跟踪首月完成率、90 天复购率、教练功能使用率、退货与客服成本，而不是把 App 下载当活跃患者。Libre Duo 还应单列酮体报警后的复核率、提前量、急诊与 DKA 结局。只有按人群拆分，管理层才能判断增长来自临床价值、渠道铺货还是短期消费热度。

| 经营层级 | 核心指标 | 不应使用的替代指标 | 触发复核的条件 |
|---|---|---|---|
| 处方与 AID | 有效连接率、报警链完整率、严重投诉率、持续使用 | 合作伙伴数量、累计注册用户 | 新型号兼容延迟、报警失败或关键人群流失 |
| 非胰岛素糖尿病 | 26 周持续使用、临床改善、覆盖人数、实际支付 | 医生试用、免费样本、单次 A1C | 效果不能持续或报销条件显著收紧 |
| OTC 消费 | 90 天复购、每次有效佩戴天数、服务成本、退货 | 下载量、首次购买、媒体曝光 | 复购低、客服成本高或健康误导投诉增加 |
| 多指标 | 酮体预警提前量、复核行动、假阳性、临床结局 | 第二曲线数量、首创宣传 | 预警不能改变行动或增加不必要急诊 |
| 制造与质量 | 批次性能分布、提前失效、CAPA 周期、替换成本 | 平均良率、总出货量 | 批次异常、重复召回或警告信未关闭 |

这些指标需要进入年度预算与产品退出机制。若 OTC 复购和教练效果不达标，应缩减消费投放而不是用更多免费试用掩盖；若某 AID 配对长期不能完成，应停止把该合作计入可服务用户；若多指标只能增加读数却不能改善行动，项目应回到临床问题定义。对中国企业尤其重要的是，提前把真实世界数据系统作为研发资产建设，使每一代传感器都能比较批次、地区和人群，而不是等产品规模扩大后再补售后数据库。这样形成的证据连续性会比单次发布会参数更难复制，也更能支持国际注册、支付谈判和医院采购。

## 9. 中国企业的研发与商业路线

第一，处方 CGM 应把临床安全场景置于标称参数之前。研发计划应覆盖首日、低血糖、快速变化、儿童、孕妇、干扰物、不同皮肤与活动环境，并公开提前失效和报警性能。15 天佩戴只有在生存率、数据完整性和实际替换成本上成立才有意义。若目标用户是胰岛素泵人群，必须在产品定义期就引入泵合作伙伴，而不是获批后再寻找接口。

第二，多指标要避免“能测”替代“能行动”。连续酮体、乳酸、尿酸或其他分析物都应先回答测量结果会改变什么临床决策，再设计传感器。需要预先定义报警后用户做什么、医生如何复核、是否增加不必要急诊、哪些人群获益最大，并以临床终点而非曲线数量验收。Libre Duo 提供了一个监管与证据模板，但中国企业仍需独立解决化学选择性、漂移、批量校准和实际临床路径。

第三，OTC 应被当作服务产品而非低配医疗器械。必须设计首月教育、复购提醒、饮食和运动实验、医生转介、异常数据处理与饮食失调风险提示。没有这些服务，消费 CGM 可能只产生短期好奇心和数据焦虑。对非糖尿病人群，应限制夸大宣传，避免把单次餐后升高解释成疾病，也避免用未经验证的 AI 建议替代医生。

第四，质量体系需要与销量同步扩张。产线偏差、接收器扬声器、蓝牙连接和云端通知都可能成为临床安全节点。企业应在量产前建立批次级性能分布、在线过程监测、投诉聚类、替换成本、CAPA 和跨供应商追溯。MedRadar 可把 FDA 警告信、召回、MAUDE 和产品代际关联，作为研发与采购的连续信号，而不是在危机发生后才查看。

## 10. 未来判断、置信度与监测信号

| 判断 | 支持证据 | 反面证据 | 置信度 | 可证伪信号 |
|---|---|---|---|---|
| 多指标成为 CGM 重要分支 | Libre Duo 获 De Novo，覆盖 2 岁以上糖尿病患者 | 真实世界提前量、支付和用户理解不足；成本上升 | 中高（分支）/低（全面替代） | 商业上市、DKA 结局、报警疲劳、AID 兼容 |
| 非胰岛素糖尿病证据继续增强 | CONNECT 随机试验显示 A1C 改善 | 厂商资助、短期、较高随访强度；Stelo 并非试验产品 | 中高 | 延长阶段、独立队列、指南和最终 LCD |
| Medicare 扩围将分步而非全面发生 | CMS 拟议 LCD 设定治疗和未达标条件 | 评论后可能放宽，也可能缩窄或延迟 | 高（当前未最终）/中（方向） | 最终文本、实施日期、DME 指引 |
| AID 兼容继续扩大但型号更碎片化 | 双方合作伙伴增加，新型号逐项上线 | 软件版本、地区与监管差异导致功能不完整 | 高 | 新配对、上市时间、功能保留与撤配 |
| 质量将成为竞争核心变量 | 双方均发生严重召回或警告 | CAPA 有效可恢复信任，不能据单次事件判定长期劣势 | 高 | FDA 关闭、重复批次、伤害报告和投诉趋势 |

详细领先指标、监测频率和证伪条件见 `signals.csv`。建议 MedRadar 将产品身份拆为 `product_model / regulatory_class / intended_user / insulin_use / wear_label / cleared_aid_pairing / launch_region / reimbursement_status`，防止把 Stelo、G7、Lingo、Libre Rio 和 Libre Duo 的错误属性互相拼接。财务数据按 Abbott CGM 销售、Abbott Diabetes Care 分部、Dexcom 总收入和 Dexcom 直接渠道分列，临床数据按处方 G7 与 OTC Stelo 分列。

## 结论

Abbott 与 Dexcom 的竞争已经从单一传感器性能，演化为规模制造、临床证据、闭环兼容、消费服务和支付政策的系统竞争。Abbott 以 Libre 的规模、人群分层和 Libre Duo 的多指标取得新攻势，Dexcom 以 AID 生态、G7 15 Day 和 CONNECT 证据巩固专科与支付路径。双方最强的资产也都是最大的风险敞口：数千万级传感器使用意味着任何产线或报警链缺陷都可能影响大量患者。后来者若不能同时建立可靠性、证据与渠道，就不可能仅靠一项 MARD 或佩戴天数指标复制成功。

本报告仅供产业研究与战略规划参考，不构成投资、法律、财务或临床专业建议。
