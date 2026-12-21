# 首批新增目标研究看板（2026-12-22 更新）

说明：首批20款中的10个新增目标均已建立独立研究卡；另有盲测/额外目标 Canon Aplio i800 单列。等级按证据深度，不按页数/字数；未取得IFU/数值规格者保持待补，不编造。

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
- **Hamilton HAMILTON-C6**（B，盲测目标研究卡 `docs/data/scale-001/P1-C6-RESEARCH-2026-12-22.json`）：UDI-DI 07630002808590 / model 160021 / GMDN 42411；FDA K201658（2020-12-11，SESE，CBK，21 CFR 868.5895 Class II，predicate HAMILTON-C3 K161450）；官方技术规格 PDF 12页（**仅 SW 1.2.x**）：模式全表、Vt 20–2000/2–300 mL、Pinsp 0–100 cmH2O、峰值吸气流 260 L/min、电池 90/180 min；缺口：完整操作手册/IFU、SW 1.2.x 以外版本、NMPA/CE 证书原件；K201658 date_received（openFDA 2020-06-18 vs FDA letter 2020-11-13）未解。
- **Canon Aplio i800**（B）：NMPA国械注进20183060381；FDA K252074（Aplio i900/i800/i700 V9.0，9页）；官方中国页定性技术点（iBeam/iDMS/22–33MHz探头/SWE/ATI/SMI/ADF/CVI/Smart Fusion）；完整数值规格/IFU/UDI仍待补（Canon全球404/美国空白/ANVISA 403）。

## 外部阻塞记录
- Newhost工程仓库仍为旧提交 a7e453e1，未见实际scale-001自动抽取流水线产物；交接文件通过Newhost exec从GitHub raw下载同步。
- ANVISA操作手册（A9/Aplio）在tc、本地Chrome、Newhost均返回403；Canon全球页404/美国页空白；不绕过访问控制。
- 所有未取得项保持unverified；不填造UDI/页码/参数。