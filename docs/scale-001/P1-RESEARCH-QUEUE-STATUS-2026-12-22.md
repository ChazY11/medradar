# 首批新增 P1 目标研究看板（2026-12-22）

说明：本看板只列首批20款中的新增目标（10款）与已完成 P1 卡；等级按证据深度，未取得IFU/数值规格者保持待补，不编造。

| 目标 | 身份/UDI | 已核实资料 | 剩余缺口 | 等级 |
|---|---|---|---|---|
| Philips IntelliVue MX750 | UDI 00884838083332; catalog 866471; K210906/K251702 | Philips BE官方页：19" 1920×1080 PCAP、12波形、8槽/2×FMX-4、原生web app、LAN加密视频/报警、1 Active Display或2 XDS、RFID/证书/加密、Citrix | 重量/尺寸/端口/电池/完整IFU | B |
| Dräger Evita V600 | UDI 04048675548744; model 8422300 | 官方8页datasheet：患者/模式/压力/FiO2/RR/流量/15.6" 1366×768/16.5kg通气单元/5kg显示/标称56.5kg/最大150kg/电池功耗 | 成人VT原文100–300mL异常待核实；完整IFU/软件/报警 | B |
| Dräger Perseus A500 | UDI 04048675253600; model MK06000 | 官方2页技术数据：150kg、148×115×79cm、电池30min最短/150min典型、新鲜气体0.2–15L/min、O2 21–100%（Air）/25–100%（N2O）、O2 flush 25–75L/min、VT 20–2000mL、Pinsp 3–80、Pmax 7–80、RR 3–100、最大吸气流180L/min | 完整IFU/软件/报警/模式全表 | B |
| Masimo Radical-7 | UDI 9183:00843997005357; 9500:00843997008358 | 官方168页手册：SpO2/PR/Pi+SpHb/SpCO/SpOC/SpMet/PVi/RRa/RRp；手持22.3×8.9×4.3cm/独立26.7×8.9×19.5cm；电池4h/充电6h；0–50°C；非apnea monitor；除颤显示恢复≤15s | 各参数accuracy表；9183/9500配置映射 | B |
| Medtronic PulseSelect PSCC100 | PMA P230017; UDI 00763000617554; PSG100 00763000897215 | 官方导管3页规格/发生器6页规格/临床摘要；FDA P230017B SSED 43页(p1/p2/p20/p25/p28-29)；PSCC100 9电极、25mm、170°、9.8Fr阵列/9Fr轴、145/99cm、3.75mm间距；PSG100 1500V双相/250V输入/<25kg/28.73×43.10×60.33cm | 完整IFU；厂商摘要与SSED临床数字差异已并列保留 | A |
| Mindray A9 | UDI 06936415912284; K201957 | 官方Brochure 7页；K201957 19页(p5/p6/p8-9/p16)：HFNC成人自主呼吸≤10min、A9电子蒸发器、ACA/VE/HFNC、数值范围/模式、精确UDI | 完整IFU/操作手册（ANVISA 403） | B |
| Canon Aplio i800 | NMPA国械注进20183060381；K252074等 | K252074 9页(p1/p4/p6)：Aplio i900/i800/i700 V9.0、移动诊断超声Track3、平面/凸阵/扇阵约2–33MHz；Canon中国官方页定性技术点（iBeam/iDMS/22–33MHz探头/SWE/ATI/SMI/ADF/CVI/Smart Fusion） | 完整数值规格表/操作手册/IFU/精确UDI（全球404、美国空白/403、ANVISA 403） | B |
| GE Corometrics 250cx | 仅匹配到259CX（UDI 00840682116367），非250cx | 无目标型号精确UDI | 官方页/510(k)/参数 | C |
| GE Voluson E10 | 未确认精确UDI | 无 | 精确UDI/官方规格；query噪声274条 | C |
| BD Alaris 8015 | UDI查询404 | 无 | 官方型号/UDI/510(k)/参数 | C |
| Philips HeartStart Intrepid | 未确认精确UDI | 无 | 精确UDI/官方规格；query噪声191条 | C |
| Ethicon ENSEAL X1 | 未确认精确UDI | 无 | 精确UDI/官方规格；query噪声994条 | C |

## 外部阻塞记录
- Newhost工程仓库仍为旧提交 a7e453e1，未见实际scale-001自动抽取流水线产物；交接文件已通过Newhost exec从GitHub raw下载同步至 C:\evo\work\showcase-scale-001（26个文件）。
- ANVISA操作手册（A9/Aplio）在tc、本地Chrome、Newhost均返回403；Canon全球页404/美国页空白；不绕过访问控制。
- 所有未取得项保持unverified；不填造UDI/页码/参数。