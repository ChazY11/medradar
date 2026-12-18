# 美国医疗器械巨头的 AI 投资：从授权数量到临床使用与持续收入

**项目：US MEDTECH DEEP RESEARCH 001-E｜研究基准日：2026-12-18**

## 执行摘要

截至 2026 年 9 月，FDA 已记录 **1,600+** AI/SI 医疗器械授权；2025 年 CDRH 年报的口径为 1,300+。授权扩张证明 AI 已进入常规监管体系，却不证明每个算法都有临床价值或商业回报。GE HealthCare 披露 2025 年 100 项、2026 年 110+ 项授权，AIR Recon DL 自 2020 年上市以来的患者扫描估计超过 5,000 万例，后者比授权总数更能说明实际使用([FDA/FY26](https://www.fda.gov/about-fda/fdas-public-health-pillars-fy26-action), [GE HealthCare/100](https://investor.gehealthcare.com/news-releases/news-release-details/ge-healthcare-drives-growth-investment-ai-enabled-medical))。

美国巨头形成三种主要路线。第一是设备内嵌：GE HealthCare 的重建、定位、引导和定量，Medtronic 的 AccuRhythm、GI Genius、UNiD，BD 的 HemoSphere Alta，Dexcom 的 Smart Basal。第二是治疗路径与工作流：Abbott/Laralab 的结构心 CT 规划、Boston Scientific/Cortex 的房颤标测、Stryker 的 SmartHospital。第三是开发者生态：GI Genius AI Access、J&J Polyphonic AI Fund、Danaher/NVIDIA 自主科学。三者的监管、证据和收入模式不同，不能用“AI 投资”一个指标排名。

集团总研发费不能直接当作 AI 投资。J&J MedTech、Medtronic、GE HealthCare、Intuitive 的年度研发费用分别为 31.22 亿、28.73 亿、12.60 亿、13.118 亿美元，但均不是 AI 专项。更可靠的代理变量是收购对价、已授权产品、合作开发、实际部署、临床效果、持续使用和软件或耗材收入。对 中国企业而言，当前最值得复制的不是再做一个通用模型，而是把算法嵌入一个已付费的临床动作，并持续证明它减少错误、时间或成本。

## 1. 研究方法：先把 AI、机器人与数字化分开

本报告把 AI 限定为机器学习、深度学习或公司明确披露的预测/生成式模型，不把自动控制、无线连接、云端视频、机械臂和规则算法自动归为 AI。da Vinci、Hugo、Mako 的机器人功能本身不等于自主智能；POLYPHONIC 的视频和培训功能不等于生成式 AI；CGM 的趋势箭头也不等于机器学习。只有在官方资料明确说明算法类型或 FDA 将其纳入 AI 清单时，才列入 AI 案例。

证据分四层：L1 为技术或合作披露，L2 为 FDA/其他监管授权，L3 为实际部署与使用，L4 为临床工作流、结局或持续收入。L4 又细分为工作流效果和患者结局，因为减少扫描时间、减少误报、降低漏诊与改善死亡或住院不是同一证据等级。对于公司披露的使用量，如 AIR Recon DL 的 5,000 万扫描，保留其估算属性，不当作独立审计结果。

![代表性 AI 项目的证据阶梯](assets/r07_evidence_ladder.png)

| 案例 | L1 技术/资本 | L2 监管 | L3 使用 | L4 当前最强证据与缺口 |
|---|---|---|---|---|
| GE AIR Recon DL | 内部研发 | 已有授权 | 公司估计 >5,000 万扫描 | 工作流规模强；独立结局与收入贡献未拆 |
| Medtronic AccuRhythm | 内部算法 | FDA 已清除 | 云端部署于 LINQ | 减少误报有临床数据；漏报和跨中心泛化仍需监测 |
| Medtronic GI Genius AI Access | Cosmo/NVIDIA 合作 | 平台与具体应用分开 | 第三方开发生态 | 开发转化和活跃应用数量待核 |
| Dexcom Smart Basal | 内部软件 | 2025 年 FDA 清除 | 商业导入 | 给药安全、医嘱设置、低血糖和持续使用待核 |
| BD HemoSphere Alta | Edwards Critical Care 收购 | 平台已上市 | APM 收入增长 | 预测算法与 APM 总收入的独立贡献不清 |
| J&J Polyphonic AI Fund | J&J/NVIDIA/AWS | 具体项目需各自路径 | 选择医院 early access | 研究项目到部署和采购未兑现 |
| Stryker care.ai | 2024 收购，金额未披露 | 按具体功能判断 | SmartHospital 组合 | 护理工作量、跌倒、隐私与续费待核 |
| Abbott Laralab | 2025 收购，金额未披露 | heart.ai 510(k) | 整合初期 | 规划时间与器械采用待核 |
| Boston Cortex OptiMap | 2024 收购，金额未披露 | 2023 年 510(k) | OPTIMIZE 入组 | FLOW-AF 支持，联合 FARAPULSE 结果待出 |
| Danaher/NVIDIA | 2026 合作 | 公告不对应临床产品 | 首批优先仪器 | 实验周期、重复性与客户采用待核 |

这个矩阵直接否定两种常见误判：有 FDA 授权不等于有使用，有使用不等于改善患者结局。它也防止把机器人主机收入、设备总收入或合作医院数量直接归因于 AI。

## 2. GE HealthCare：授权、装机和扫描量构成最强设备内嵌样本

GE HealthCare 的 AI 覆盖 CT、MR、PET/CT、超声、监护和影像工作流。AI-based Auto Positioning 用深度学习识别解剖标志，AIR Recon DL 做 MR 重建，Precision DL 处理 PET/CT，Caption Guidance 引导新手采集心脏超声，MIM 和 icometrix 提供跨模态与神经定量。公司 2022 年披露 42 项、2023 年 58 项、2025 年 100 项、2026 年页面为 110+，同时提出 2028 年超过 200 项目标。授权数量的连续性证明产品化能力，但也可能包含同一平台上的多个版本或功能([GE HealthCare/2022](https://www.gehealthcare.com/en-us/about/newsroom/press-releases/ge-healthcare-tops-list-with-highest-number-of-ai-enabled-device-authorizations), [GE HealthCare/2023](https://www.gehealthcare.com/en-us/about/newsroom/press-releases/ge-healthcare-tops-list-with-highest-number-of-ai-enabled-medical-device-authorizations), [GE HealthCare/100](https://investor.gehealthcare.com/news-releases/news-release-details/ge-healthcare-drives-growth-investment-ai-enabled-medical))。

![GE AI 授权与 FDA 总体扩张](assets/r07_authorization_trend.png)

公司估计 AIR Recon DL 已超过 5,000 万患者扫描，基于装机、工作日和估算扫描量，不是逐患者注册。这个估算仍比授权数更有商业意义，因为它说明算法已嵌入日常检查，而不是只存在于 510(k) 文件。下一步应追踪每台设备启用率、缩短扫描时间、重扫率、图像质量、报告时间和设备更新，而不是继续累加授权。

### 2.1 收购提高速度，但整合类型不同

Caption Health 以 1.27 亿美元首付等条款收购，六个月内进入 Venue；MIM Software 以 2.59 亿美元净现金及或有付款收购，首年对集团收入不重大；icometrix 以 9,800 万美元首付和最高 3,500 万美元销售里程碑收购；Intelerad 以 23 亿美元基础现金对价收购，则转向云 PACS 与经常性收入。四笔交易对应设备内嵌、跨模态定量、疾病管理和云平台，不应只按金额排列“AI 实力”([SEC/Caption](https://investor.gehealthcare.com/static-files/9fa0239c-d0eb-484d-a632-7b8410b38b3a), [SEC/MIM](https://investor.gehealthcare.com/static-files/f5879d73-ab6b-446f-bf05-bf6bc93ef322), [SEC/icometrix](https://investor.gehealthcare.com/static-files/d5cdecf9-caa9-4828-9a6d-3346d434bcb6))。

GE 的优势是既有装机、设备和临床路径能把算法迅速分发，弱点是授权与总收入之间难以建立独立因果。采购者应要求按具体功能评价，而不是接受“110+ 授权”作为所有产品的统一背书。对竞争者而言，GE 的壁垒是设备数据、分发和验证体系，不是单个模型不可复现。

## 3. Medtronic：从单点算法到监护、手术和开发者平台

AccuRhythm AI 是设备内嵌价值的清晰案例。2021 年披露的验证中，AF 算法减少 74.1% 假 AF 报警并保留 99.3% 真 AF 报警，Pause 算法减少 97.4% 假 pause 报警并保留 100% 真 pause 报警，训练数据库超过 100 万条心电事件。其价值在于减少长期植入监测的审查负担，让临床团队扩大患者管理而不等比例增加人员([Pharmaphorum/Medtronic](https://pharmaphorum.com/news/fda-clears-medtronic-ai-algorithms-for-cardiac-monitoring))。

但误报下降不能以漏报为代价。不同研究、时间和产品的数值会变化，AccuRhythm 仍可能误分类真实异常。Reuters 对 FDA 报告的调查也发现至少 16 起 LINQ 漏识别异常节律或暂停的报告，未提及患者伤害，Medtronic 复核后认为只有一起漏掉异常，部分与显示或用户混淆有关。这些自发报告不能计算发生率，却提醒监测系统必须同时观察真报警保留与漏报([Reuters/AI Reports](https://www.tbsnews.net/bangladesh/health/ai-enters-operating-room-reports-arise-botched-surgeries-and-misidentified-body))。

### 3.1 GI Genius AI Access 把产品变成平台

GI Genius 原是用于结肠镜息肉辅助检测的 AI 产品，2023 年 Medtronic、Cosmo 与 NVIDIA 宣布 AI Access，利用 Holoscan 和 IGX 让第三方开发者在云端训练、验证模型，并计划通过 GI Genius 分发。这个模式从卖一台设备扩展为软件定义器械和应用生态，理论上能降低新算法开发成本([Medtronic/AI Access](https://news.medtronic.com/2023-03-22-Medtronic-to-boost-AI-innovation-with-new-platform-introduction))。

平台真正的验收不是合作方品牌，而是第三方应用是否完成各自监管、是否部署、医生是否使用、是否产生收入，以及算法之间如何管理版本和错误。Medtronic 还在 UNiD 中把 AI 规划与患者定制脊柱植入物及机器人执行连接，展示“规划—植入—导航”的路径。与 GI Genius 类似，其价值依赖完整临床工作流，而不是 AI 标签。

## 4. Dexcom 与 BD：算法开始影响治疗决策

Dexcom Smart Basal 于 2025 年 11 月获 FDA 清除，面向 18 岁以上、使用 glargine U-100 长效胰岛素的 2 型糖尿病患者。系统结合 G7 15 Day 的 CGM 数据和用户记录剂量，给出每日个性化基础胰岛素建议，初始剂量由医务人员设置。它从“显示数据”前进到“建议治疗”，因此证据要求高于普通消费 App([Dexcom/Smart Basal](https://www.businesswire.com/news/home/20251119356019/en/Dexcom-Smart-Basal-Receives-FDA-Clearance-Becoming-the-First-and-Only-CGM-integrated-Basal-Insulin-Dosing-Optimizer-for-Type-2-Diabetes))。

Smart Basal 的商业意义是增强 G7 15 Day 的处方价值和用户留存，而不是立即形成独立 AI 收入。临床验收应包括低血糖、剂量偏差、建议接受率、医生覆盖、患者是否能理解调整、不同胰岛素依从性和停用时恢复。若用户盲目跟随、漏记剂量或传感器数据中断，算法可能放大错误，不能把个性化等同于自动安全。

BD HemoSphere Alta 则把预测算法用于血流动力学不稳定预警，结合 Acumen IQ 等传感器支持临床提前干预。FY2026 APM 收入增长 12.2%，证明监护平台商业扩展，但不能把全部增长归因于 AI。其关键问题是预测提前量、假阳性、不同手术与 ICU 人群的泛化、医生是否响应，以及预测是否真正改善结局([BD/HemoSphere](https://investors.bd.com/news-events/press-releases/detail/885/bd-reports-second-quarter-fiscal-2025-financial-results))。

### 4.1 治疗型算法的风险分级应高于识别型算法

影像重建或工作流自动化错误可能影响效率和图像质量，给药建议错误则可能直接造成低血糖或剂量过高。企业应按输出对临床行动的影响分级，而不是统一用“AI 医疗器械”管理。治疗建议需要更严格的医嘱约束、异常数据检测、人工确认、失败降级和真实世界安全监测。

对中国企业而言，从识别走向治疗是最有价值也最危险的升级。应先定义哪些建议允许自动执行、哪些必须医生确认、哪些仅作提示，并把每次覆盖、接受和人工修改记录为证据。

## 5. 手术与医院：数字平台不自动等于自主智能

J&J Polyphonic AI Fund 由 J&J、NVIDIA 和 AWS 支持，2025 年首轮 QuickFire 吸引 29 个国家的申请，Mayo Clinic 的手术部位感染识别和 QAS.AI 的术中血管影像决策支持获奖。该基金提供资金、导师和计算资源，试图把外部研究接入 POLYPHONIC。当前 POLYPHONIC 仍是选择医院 early access，不能把申请数量当成获批产品或商业收入([J&J/AI Fund](https://www.jnjmedtech.com/en-US/news/press-releases/johnson-johnson-advances-polyphonic-ai-fund-surgery-data-driven-healthcar/))。

Stryker 的 care.ai 于 2024 年收购，与 2022 年 Vocera、连接床、环境传感器和虚拟指挥中心组成 SmartHospital Platform。其 AI 主要用于环境感知、临床沟通、工作流和护理运营，不属于 Mako 自主手术。价值应以护士中断、响应时间、跌倒、患者安全、人员负担和续费衡量，同时评估视频与环境监控带来的隐私和员工接受问题([Stryker/SmartHospital](https://www.stryker.com/us/en/smart-care/news/building-a-connected-smart-hospital.html))。

### 5.1 机器人平台需要逐功能证明 AI，而不是整体冠名

da Vinci、Hugo、Mako、MONARCH、VELYS 都是复杂机电和软件平台，可能包含图像、规划、导航和数据分析，但“机器人辅助”不等于 AI 自主决策。FDA 2026 年机器人辅助外科器械草案也单独讨论 AI 功能、数据管理、性能验证和 PCCP，说明监管会根据具体软件功能而非整机名称判断([FDA/RASD Draft](https://www.fda.gov/media/194987/download))。

对研发和采购者而言，应要求企业逐项回答：哪个功能使用模型，输入是什么，输出改变哪个动作，谁承担责任，错误如何降级，模型更新是否改变已验证状态。若这些问题无法回答，机器人的 AI 宣传不应进入估值溢价。

## 6. Abbott、Boston Scientific 与 Danaher：规划、标测和自主科学

Abbott 2025 年收购 Laralab，heart.ai 已于当年 4 月取得 510(k)，可自动完成主动脉、二尖瓣、三尖瓣和心腔 CT 分析，支持 TAVR、TMVR、TTVR 规划。它与 Abbott 结构心器械形成“影像筛查—术前规划—器械选择”的路径，可能减少手工分割和规划时间。交易金额未披露，整合后应看医生使用、规划一致性、术前时间和器械采用，而不是只记一次收购([CB Insights/Laralab](https://www.cbinsights.com/company/laralab))。

Boston Scientific 的 Cortex OptiMap 以 64 电极篮状导管和算法识别房颤来源，FLOW-AF 随机试验报告一年无房颤改善 51%。2025 年 OPTIMIZE 进一步把 OptiMap 与 FARAPULSE 联合，检验 EGF 引导下肺静脉外消融是否优于传统解剖路径。该项目代表从诊断算法到治疗策略的升级，但联合试验结果尚未完成，不能把 FLOW-AF 的结论直接套到 FARAPULSE([Boston Scientific/OPTIMIZE](https://www.morningstar.com/news/pr-newswire/20260204ne78107/boston-scientific-announces-results-for-fourth-quarter-and-full-year-2025))。

Danaher/NVIDIA 2026 年合作则属于科研而非临床产品。目标是把仪器、自动化、实验数据和 BioNeMo 等模型连成“预测—实验—模型更新”闭环，先用于优先仪器。其价值应以实验周期、重复性、失败减少和客户采用衡量，不应把“autonomous science”写成自动临床诊断，也不需要强行寻找并不存在的 FDA 产品([Danaher/NVIDIA](https://investors.danaher.com/2026-10-14-Danaher-Collaborates-with-NVIDIA-to-Advance-Autonomous-Science))。

## 7. 商业模式：AI 最终通过四条路径获得回报

| 回报路径 | 代表案例 | 可量化指标 | 主要失败方式 |
|---|---|---|---|
| 设备销售与更新 | AIR Recon DL、Photonova、超声 AI | 新装机、替换、启用率、设备毛利 | 算法成为免费标配，不能拉动更新 |
| 耗材与使用 | AccuRhythm、HemoSphere、Smart Basal、Cortex | 传感器、导管、探头、活跃使用与复购 | 使用低、报销不足、误报或安全限制 |
| 软件订阅与服务 | Intelerad、CareIntellect、SmartHospital、POLYPHONIC | ARR、净留存、活跃医生、实施与服务成本 | 试点不转付费、接口和隐私成本高 |
| 开发者与应用生态 | GI Genius AI Access、AI Fund、Danaher/NVIDIA | 第三方应用、监管转化、分发与平台分成 | 开发者不来、审批慢、应用无人使用 |

这四条路径决定研发估值。设备内嵌算法可以提高整机竞争力和更新率，却不一定独立收费；耗材算法能增加临床使用与复购，但必须控制安全和支付；SaaS 要证明持续使用和留存；生态则需要吸引第三方并解决监管分发。把集团总收入增长全部归为 AI，会掩盖真正的回报机制。

对投资委员会，建议为每个 AI 项目分别建立 `device_pull_through / consumable_reorder / software_arr / developer_apps` 四列。若四列都为空，项目只能算研究或营销成本，不能按平台收入估值。若只有设备更新，应该按硬件项目评价；若有耗材复购，才能按持续收入评价。

### 7.1 AI 投资收益公式与评分卡

AI 项目的年度净收益可简化为：年有效病例量 ×［单例节省时间 × 人员全成本 + 单例减少错误 × 错误期望成本 + 新增设备或耗材贡献毛利］− 实施集成 − 培训与变更管理 − 云与网络安全 − 验证和上市后监测 − 质量与责任期望成本。这个公式最重要的不是得到精确金额，而是强迫团队定义病例量来自哪里、节省是否真的兑现、错误成本由谁承担，以及持续监测需要多少钱。若算法只提高模型指标却没有改变病例量、时间、错误或复购，净收益为零；若它增加点击、审查或接口维护，净收益可能为负。

| 评分维度 | 权重 | 高分证据 | 降档或否决情形 |
|---|---:|---|---|
| 临床问题与输出行动 | 25 | 输出直接改变明确动作，目标人群和替代路径清楚 | 只有模型展示，不知道谁根据输出做什么 |
| 监管与临床证据 | 20 | 外部验证、目标人群、真实世界性能和安全边界完整 | 只用回顾性单中心、授权后无使用或亚组失效 |
| 工作流与采用 | 20 | 启用率、节省时间、人工覆盖、复购和跨中心一致性 | 需要额外审查抵消收益，试点后无人使用 |
| 经济与支付 | 20 | 设备拉动、耗材复购、ARR 或减少总成本可核验 | 只有免费试点、集团总收入或未验证 TAM |
| 生命周期与责任 | 15 | 版本、漂移、回滚、网络安全、PCCP 和不良事件闭环 | 无法定位模型版本、更新无验证、数据权属不清 |

建议设置三项一票否决。第一，治疗建议若缺少医嘱、异常输入处理或人工降级，不得进入患者使用；第二，训练、测试和真实世界数据无法隔离或存在严重权属问题，不得用高性能结果推进；第三，无法识别线上模型版本或无法回滚，不得进行自动更新。总分高不能抵消这些红线。对 Smart Basal 这类给药功能，还应把低血糖和漏记剂量列为独立安全指标，对 SmartHospital 这类环境感知，则要把隐私、员工接受和误报警列为采用约束。

评分卡还应分阶段使用。立项时只允许临床问题、数据和工作流得分，不能用未来 FDA 或收入填满分；获批后补充真实世界性能和启用率；商业一年后补充复购、服务成本和净收益；发生模型更新时重新评价漂移和亚组表现。MedRadar 可以自动收集授权、版本、临床、招聘、合作和不良事件，但医院启用、节省和毛利需企业或客户补证。未知项保持未知，避免用行业平均值把项目推过投资线。这样，AI 项目才能在同一预算内与传统硬件、耗材和临床服务竞争，而不是凭技术标签获得特殊豁免。

评分结果还应直接连接停止条件。临床问题成立但数据不足的项目，应先补数据而非扩大功能；监管通过但启用率低的项目，应检查接口、培训和医院支付，而非继续申请更多授权；使用广泛但净收益为负的项目，应重新定价或停止；真实世界出现亚组失效的项目，应限制人群、回滚或退出。管理层可以每季度比较同类项目的单位净收益和安全性，把资源从“高授权、低使用”转向“少功能、高复购”。这套纪律也适用于收购：Caption 和 Laralab 的价值在嵌入现有设备，MIM 的价值在跨模态工作流，AI Access 和 AI Fund 的价值在第三方转化，不能都按模型数量或交易热度估值。

## 8. 生命周期：模型更新、漂移与安全证据必须持续

FDA 2025 年 AI 生命周期草案强调数据管理、模型描述、独立验证、偏倚、透明度、网络安全和上市后性能监测，2026 年 QMSR 生效后风险管理进一步嵌入质量体系。PCCP 则由修改说明、修改协议和影响评估组成，允许在预先批准边界内变更，而不是让企业自由在线学习([FDA/Lifecycle Draft](https://www.fda.gov/media/184856/download), [FDA/PCCP](https://www.fda.gov/media/189833/download))。

Reuters 对 FDA 报告的分析发现，2021 年至 2025 年 10 月至少 1,401 份报告涉及其 AI 清单产品，其中至少 115 份提到软件、算法或编程问题。清单不完整、事件可能重复、缺乏暴露分母，这些数字不能计算故障率或证明 AI 比传统器械更危险，但足以说明上市后监测必须记录具体模型和版本([Reuters/AI Reports](https://www.tbsnews.net/bangladesh/health/ai-enters-operating-room-reports-arise-botched-surgeries-and-misidentified-body))。

### 8.1 真实世界监测需要最小数据契约

每个 AI 产品应保存模型版本、训练与验证人群、输入设备、医院、输出、人工覆盖、临床行动、软件更新和不良事件。漂移不仅是患者变化，还包括 CT/MR 机型、探头、导管、电子病历、医院协议和用户习惯变化。仅监测平均准确率会掩盖某家医院或某类人群性能突然下降。

MedRadar 可把 FDA 清单、PCCP、510(k) 补充、软件版本、召回、MAUDE 和临床研究连接，形成授权后时间线。无法公开获得的医院启用率、人工覆盖和模型漂移应标为未知，不用公司宣传值补齐。

## 9. 对中国企业的投资与研发路线

第一，从临床动作而不是模型能力立项。先确定被减少的错误、时间、耗材或人员成本，再决定是否需要机器学习。若规则算法更稳定，就不必使用 AI。每个项目立项时应写清目标用户、输入、输出、行动、替代方案和经济指标。

第二，把 FDA 授权当作风险压缩节点，而不是终点。获批后要预设启用率、真实世界性能、人工覆盖、复购和临床结局指标。对治疗和给药建议，必须增加医嘱、异常输入、失败降级和人群分层，不能复制消费互联网快速迭代。

第三，优先建立设备数据与分发优势。GE 和 Medtronic 的案例说明，算法能嵌入既有装机和耗材体系时，商业化远比独立 App 快。中国企业可以围绕监护、影像、超声、内镜和慢病传感建立设备数据契约，避免每个 AI 项目都从零寻找客户。

第四，开放生态要有治理前提。第三方开发需要数据权限、模型验证、网络安全、版本、责任、支付和退出机制。没有这些，AI 基金、应用商店和合作发布会只会产生研究项目，不会形成持续收入。

## 10. 未来判断、置信度与监测信号

| 判断 | 支持证据 | 反面证据 | 置信度 | 可证伪信号 |
|---|---|---|---|---|
| 设备内嵌 AI 继续最先规模化 | GE 装机、AccuRhythm、Caption 和 APM | 授权不等于启用，算法可能免费化 | 高 | 活跃装机、启用率、扫描与耗材复购 |
| 治疗决策型 AI 增长快于普通工具 | Smart Basal、预测监护、EGF 引导 | 临床责任、低血糖、假阳性和泛化 | 中 | 真实世界安全、接受率、结局和支付 |
| 开放生态成为下一道竞争焦点 | AI Access、AI Fund、Danaher/NVIDIA | 第三方监管、数据权属、活跃应用不足 | 中 | 第三方授权、部署、平台收入 |
| 授权数量的解释力下降 | FDA 1,600+、企业 100+ | 早期装机和临床数据仍有价值 | 高 | 每项授权的使用、结局和收入 |
| 生命周期能力成为新壁垒 | FDA 草案、PCCP、漂移和报告 | 中小企业监测成本、跨医院数据难获取 | 高 | 版本记录、漂移、回滚、亚组性能 |

详细指标见 `signals.csv`。MedRadar 应保存 `authorization / version / deployment / active_use / override / clinical_outcome / recurring_revenue` 七层字段，并把公司估计与独立证据分开。对未披露的 AI 专项投入，应写未知，不用集团研发费估算。

## 结论

美国医疗器械巨头的 AI 竞争已从“有没有算法”进入“能否持续使用并负责”的阶段。GE 的设备内嵌、Medtronic 的监护与平台、Dexcom 的治疗建议、J&J 和 Stryker 的医院生态、Abbott 与 Boston 的术前规划、Danaher 的自主科学，都在用不同方式寻找回报。真正拉开差距的不是授权数量或模型名称，而是设备分发、临床证据、工作流集成、复购和生命周期治理。中国企业若能把一个临床动作做得更可靠、更便宜并持续验证，AI 才是研发资产；否则只是产品叙事。管理层还应允许失败项目尽早退出，把节省下来的数据、临床和工程资源转向真正被医生使用的功能。能持续创造价值的 AI 不一定最复杂，它通常只在正确的时间提供可理解、可追溯、能行动的信息，并在错误时明确降级为人工流程。后续评估还应把患者和一线医务人员的实际体验纳入验收：是否增加焦虑、误报警或操作负担，是否让资源不足的医院承担更多基础设施成本。若 AI 只让大型示范中心受益，规模化价值仍需降级。对供应商的考核也应包括能否在普通医院稳定运行，而不是只展示顶级中心的专家流程。只有这些中心也能以可承受成本持续使用，平台价值才算真正成立、可复制并值得持续投入与稳步扩展真实的常规临床应用。

本报告仅供产业研究与战略规划参考，不构成投资、法律、财务或临床专业建议。
