# 首批新增目标研究看板（2026-12-22 更新）

说明：200清单中全部20个P1新增目标均已建立独立研究卡（第一梯队10 + 第二梯队10）；另有盲测/额外目标 Canon Aplio i800 单列。等级按证据深度，不按页数/字数；未取得IFU/数值规格者保持待补，不编造。

## 首批10个新增目标
| 目标 | 身份/UDI | 已核实资料 | 剩余缺口 | 等级 |
|---|---|---|---|---|
| Philips IntelliVue MX750 | UDI 00884838083332; catalog 866471; K210906/K251702 | Philips BE官方页：19" 1920×1080 PCAP、12波形、8槽/2×FMX-4、原生web app、LAN加密视频/报警、1 Active Display或2 XDS、RFID/证书/加密、Citrix | 重量/尺寸/端口/电池/完整IFU | B |
| Dräger Evita V600 | UDI 04048675548744; model 8422300 | 官方8页datasheet：患者/模式/压力/FiO2/RR/流量/15.6"1366×768/16.5kg通气/5kg显示/标称56.5kg/最大150kg/电池功耗 | 成人VT原文100–300mL异常待核实；完整IFU/软件/报警 | B |
| Dräger Perseus A500 | UDI 04048675253600; model MK06000 | 官方2页技术数据：150kg、148×115×79cm、电池30min最短/150min典型、新鲜气体0.2–15L/min、O2 21–100%（Air）/25–100%（N2O）、O2 flush 25–75L/min、VT 20–2000mL、Pinsp 3–80、Pmax 7–80、RR 3–100、最大吸气流180L/min | 完整IFU/软件/报警/模式全表 | B |
| Masimo Radical-7 | UDI 9183:00843997005357; 9500:00843997008358 | 官方168页手册：SpO2/PR/Pi+SpHb/SpCO/SpOC/SpMet/PVi/RRa/RRp；手持22.3×8.9×4.3cm/独立26.7×8.9×19.5cm；电池4h/充电6h；0–50°C；非apnea monitor；除颤显示恢复≤15s | accuracy表；9183/9500配置映射 | B |
| Medtronic PulseSelect PSCC100 | PMA P230017; UDI 00763000617554; PSG100 00763000897215 | 官方导管3页/发生器6页规格；FDA P230017B SSED 43页(p1/p2/p20/p25/p28-29)；9电极/25mm/170°/9.8Fr阵列/9Fr轴/145/99cm/3.75mm间距；PSG100 1500V双相/250V输入/<25kg/28.73×43.10×60.33cm | 完整IFU；厂商摘要与SSED临床差异已并列保留 | A |
| Mindray A9 | UDI 06936415912284; K201957 | Brochure 7页；K201957 19页(p5/p6/p8-9/p16)：HFNC成人自主呼吸≤10min、A9电子蒸发器、ACA/VE/HFNC、数值范围/模式、精确UDI | 完整IFU/操作手册（ANVISA 403） | B |
| GE Corometrics 250cx Series | K072976; UDI系列内259CX 00840682116367 | K072976（2007-12-20）确认250CX Series；UDI brand=COROMETRICS 250CX SERIES、model=259CX（配置，不是基础250cx单一UDI） | 官方页403；数值参数/259CX配置映射/IFU | C |
| GE Voluson E10 | UDI 6个BT版本（BT16–BT21）；K201768/K152567家族 | 精确company+model查询得到6个UDI：BT16 00840682100144、BT17 00840682117951、BT18 00840682123938、BT19 00840682139151、BT20 00840682144353、BT21 00195278016812；K201768 E10 | 官方规格/IFU；BT版本与性能对应关系；不得用Signature 20/E8/E6 | C |
| BD Alaris 8015 | UDI查询404；K091308/K211218/K221327/K250325 | K091308 PC Unit 8000/8015（2009-07-09）；K211218系统软件Guardrails MX v12.1.2（2023-07-21）；泵用输液器K221327/K250325 | 精确UDI、官方页/手册数值规格、泵模块/输液器分开 | C |
| Philips HeartStart Intrepid | HC867172；无FDA 510k找到；官方页注明Not available for sale in the USA | Philips SE官方页：8.4"1024×768/32亮度、5h电池、24.6×29×21cm、≤7kg、0–45°C、湿度15–95% | 精确UDI；除颤模式/能量、SpO2/NBP/EtCO2选项、区域认证/完整IFU | C |
| Ethicon ENSEAL X1 Curved Jaw | K201066（25/37/45cm，2021-01-22）；UDI NSLX137C/NSLX145C/NSLX120L | UDI精确型号（Ethicon Endo-Surgery）：NSLX137C 20705036015465/10705036015468；NSLX145C 20705036015496/10705036015499；NSLX120L 10705036015024/20705036015021 | J&J/Ethicon官方页/fact sheet 403；jaw尺寸/轴径/闭合时间/发生器兼容/IFU | C |

## 盲测/额外目标
- **Canon Aplio i800**（B）：NMPA国械注进20183060381；FDA K252074（Aplio i900/i800/i700 V9.0，9页）；官方中国页定性技术点（iBeam/iDMS/22–33MHz探头/SWE/ATI/SMI/ADF/CVI/Smart Fusion）；完整数值规格/IFU/UDI仍待补（Canon全球404/美国空白/ANVISA 403）。

## 外部阻塞记录
- Newhost工程仓库仍为旧提交 a7e453e1，未见实际scale-001自动抽取流水线产物；交接文件通过Newhost exec从GitHub raw下载同步。
- ANVISA操作手册（A9/Aplio）在tc、本地Chrome、Newhost均返回403；Canon全球页404/美国页空白；不绕过访问控制。
- 所有未取得项保持unverified；不填造UDI/页码/参数。

## 第二梯队P1（10个新增目标，全部已建卡）
| 目标 | 等级 | 已核实 | 剩余缺口 |
|---|---|---|---|
| Abbott Volt PFA | C | PMA P250022（13条openFDA记录）；官方页8-spline balloon-in-basket、AutoMark/eField、Current PFA Generator集成接触显示；适应证PAF/持续<1年 | UDI、官方完整规格/SSED/IFU |
| Masimo Radius-7 | B | UDI 9903/9916/9664；120页官方手册：可穿戴连续SpO2/PR/Pi/PVi+可选SpHb/SpCO/SpOC/SpMet、Bluetooth to Root、802.11 a/b/g、126.2×63.2×27.2mm、电池93g/仪表67g、5–35°C | accuracy表、UDI型号映射、报警限制 |
| Dräger Evita V500 | B | UDI未确认；4页2010官方datasheet：成人/儿童/新生儿；VT成人0.1–3.0L/儿童0.02–0.3L/新生儿0.002–0.1L；Pinsp1–95/Pmax2–100/PEEP0–50/FiO2 21–100%；V500约16kg、C500 17"触屏约7kg | 精确UDI、当前IFU/软件、2010资料时效 |
| Dräger Apollo | B | UDI未确认；4页SW V4.5官方资料：165kg、59.1×31.5×31.5in、100–127VAC/12.8A、电池30min最短/90max、新鲜气体0–12L/min、VT20–1400mL（高级5–1400）、PEEP0–20、Pinsp/Pmax≤70、RR3–100、I:E max5:1、Tinsp0.2–6.7s、吸气流150L/min | 精确UDI、当前IFU/软件版本、报警 |
| Philips HeartStart XL+ | C | K110825（2012-02-16）、K133659（2015-01-23 ETCO2）；官方页HCNOCTN88 HTTP200但规格JS；UDI查询仅SLA电池附件（已排除） | 整机UDI、官方数值规格、IFU |
| GE Voluson E8 | C | UDI 4版本：BT16 00840682100137、BT17 00840682117944、BT18 00840682123945、BT21 00195278016829；K142472/K112213家族 | 官方数值规格/IFU、BT版本性能、不得混用E10/Signature |
| Covidien/Medtronic LigaSure Maryland | C | 品牌纠错落地（非Ethicon）；K170869/K181085/K223158/K261070；官方Medtronic页/技术表线索 | UDI（需Covidien/Medtronic字段）、官方数值规格；区分标准/Thoracic/XP/RAS |
| Philips IntelliVue MX700 | C | UDI 00884838029088（catalog865241）；MR Unsafe；K161531；官方中国页：15"宽屏、iPC集成平台 | 数值规格/IFU；与MX750/850分开 |
| GE Corometrics 259cx | C | UDI 00840682116367（brand COROMETRICS 250CX SERIES/model259CX）；K072976；与250cx基础分列 | GE官方页403；数值规格/IFU、259CX配置差异 |
| BD Alaris 8100 Pump Module | C | 8100是Pump Module非PC Unit；K243855系统级（2025-04-24）；FDA 2025召回记录id214407(Class1)/216847(Class2)作为安全信号 | 精确UDI、BD官方规格/手册、召回归因/纠正、模块独立许可 |
