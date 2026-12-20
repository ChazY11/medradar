# Medtronic Hugo RAS 机器人辅助手术系统 · 专业出版稿 v1

> FLAGSHIP-002 第7轮 · 2026-12-19。研究包：[research-package-v1.json](../../data/flagship/08-HUGO-RAS.research-package-v1.json)；媒体索引：[media-index.json](../../data/flagship/08-HUGO-RAS.media-index.json)。

## 30秒管理层摘要
Medtronic Hugo RAS 是模块化机器人手术系统（K250725，2025-12-03，SCV；K261444，2026-11-13）。K250725以 Versius Surgical System（DEN230078）为predicate；510(k) summary 对比表列7自由度、510°机械臂运动范围和open console架构。Expand URO 144例/6中心单臂，摘要片段报告手术成功率98.5%。MAUDE 2,164为整机品牌级报告数；已执行召回查询无匹配。

## 5分钟技术概览
Hugo RAS由软件操作、机电、线缆连接的设备与兼容器械/附件组成；主要组件包括 Surgeon Console（开放架构）、Arm Cart Assembly、System Tower（120V）、Sterile Interface Module、Endoscope Adapter、3D眼镜，以及 MRASI0001 单极弯剪、MRASI0004 双极开孔抓钳、MRASI0005 双极Maryland镊、MRASI0006/0007 持针器、MRASI0010 Secure Cadiere、MRASI0011 Cadiere、MRASI0012 双开孔抓钳、MRASI0016 齿状抓钳等。已审阅30条UDI记录，同型号多个UDI变体，单一市场配置未定。
K250725适应证：用于准确控制器械与附件（刚性内镜、钝/锐性内镜分离器、剪刀、镊/抓钳、持针器、电外科工具等），进行抓取、切割、钝/锐性分离、对合、结扎、电外科及缝合等微创泌尿外科手术；成人、经培训医师、手术室环境，并按Hugo RAS Indications Document执行。

## 20分钟以上深入研究
### 1. 监管路径（K250725）
- 510(k) K250725：决定2025-12-03；提交/收件2025-10-31/11-03；申请人Covidien, LLC；Product Code SCV；21 CFR 878.4964，Class II。
- Summary p9/20：predicate为 **Versius Surgical System（DEN230078）**；Hugo与Versius同预期用途、相似技术特性；p10对比表：open console架构、**7自由度**、510°机械臂运动范围。
- p20结论：Hugo对Versius在预期用途、技术特性和性能测试方面实质等同；差异（泌尿外科适应证）由Expand URO临床数据支持。**SE不是与da Vinci的临床优效，也不是优于Versius。**
- K261444（2026-11-13）：openFDA另列510(k)，需后续文件核实具体变更。
- 官方用户指南片段（p25）：Surgeon Console高度max140cm、Arm Cart 150–304.8cm、System Tower高197cm；本轮到访问该PDF返回访问拒绝（1105字节），仅为C级片段。

### 2. Expand URO IDE（NCT05696444）
- 前瞻、多中心（6个美国中心）、单臂泌尿外科IDE；根治性前列腺切除、部分/根治性肾切除、根治性膀胱切除；ACTIVE_NOT_RECRUITING；入组144；启动2022-12-14；主要完成2024-10-10；申办Medtronic - MITG。
- K250725 p14：治疗基线总N=137（膀胱29、肾53、前列腺55）；与CT.gov入组144需区分分析人群。
- 摘要/新闻片段：手术成功率 **98.5%**（95%CI 94.8–99.8）vs 目标85%（p<0.0001）；30天grade≥3并发症：前列腺 **3.7%**（95%CI 0.5–12.7 vs目标20%）、肾 **1.9%**（vs20%）、膀胱 **17.9%**（vs45%）。这些为摘要/公司片段，需完整论文复核；单臂vs性能目标，不能与da Vinci历史/单臂数据直接比较。
- K250725 p18：文献系统综述（SLR）转化率1.78%（95% PI 0.23–12.60）；p19：器械相关转化率性能目标15%每术式；SLR平均住院日等；这些是benchmark，不等于Hugo实际转化率。

### 3. 上市后
- MAUDE品牌 `Hugo RAS`：2,164条（Injury 50 / Malfunction 2,114 / Death 0）；抽样前100条 Malfunction 96/Injury4，型号MRASC0002 34、MRASC0001 16、MRASI0004 13、MRASI0005 10、MRASA0003 9等；为整机品牌层、混合组件，报告数不是发生率/故障率。
- openFDA召回查询 product_description Hugo/Hugo RAS、recalling_firm Covidien AND Hugo 无匹配；只是已执行查询阴性，不证明不存在召回，需组件UDI/国际数据库追查。

### 4. 竞品与研发问题
**竞品da Vinci 5**：Intuitive IS5000，K232610（2024-03-14，NAY），后续K251739/K250442/K251213；无头对头研究，不做临床优劣比较。Versius是K250725的监管predicate，不是临床头对头比较。
1. **predicate Versius代表什么？** K250725 SE基于Versius（DEN230078），非da Vinci；FDA cleared不是临床优效，也不能用于贬低竞品。
2. **Expand URO单臂数据怎么用？** 144入组/137治疗；98.5% vs85%目标；grade≥3 3.7/1.9/17.9 vs20/20/45目标；仅用于支持适应证与性能目标，不能与da Vinci直接比。
3. **MAUDE/召回阴性如何解读？** 2,164条为品牌级混合组件；召回查询无匹配不代表不存在；需组件级统计和全球监管数据库。

### 5. 未知与缺口
K250725完整临床表/论文；K261444具体变更；单一市场配置/完整BOM；官方用户指南完整页级规格（403）；独立临床/工程验证；MAUDE组件UDI级统计；专利与竞品同口径矩阵。

## 2026-12-20 Expand URO 主论文与 K261444
- BJU International 2026 Jul（PMID 42132526；DOI 10.1111/bju.70314）：144 例入组/137 例手术（55 RP/29 RC/53 肾切除），转换率1.5%，手术成功率98.5%；30天≥CD III并发症 RP 3.7%/RC 17.9%/肾切除1.9%；切缘阳性21.8%/7.1%/2.4%；主要终点达标。单臂6中心IDE，非与da Vinci随机比较。
- K261444（2026-11-13）：摘要镜像（B级）显示适应证扩展至泌尿外科、上腹部所有普外科、腹壁疝、腹股沟疝修补及阑尾切除；证据含PSR普外研究（487总/递交子集259：173胆囊+86 RYGB）与系统文献综述；非RCT；官方FDA PDF待复核。


---

## 来源与可追溯性

- 本文所依据的完整来源表见 [产品主档 sources](../../data/flagship/08-HUGO-RAS.json)（12 条，含 A–E 证据等级与链接）；研究包见 [research-package](../../data/flagship/08-HUGO-RAS.research-package-v1.json)；媒体索引见 [media-index](../../data/flagship/08-HUGO-RAS.media-index.json)。
- 本文的数字、证据类型与适用边界以 research-package 与主档来源为准；本文不替代医学、法律或投资判断。

- 20 分钟深读：[deep-read-20min.md](deep-read-20min.md)
