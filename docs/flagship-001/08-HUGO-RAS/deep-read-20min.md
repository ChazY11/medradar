# Medtronic Hugo RAS · 20 分钟深读稿

> 版本：2026-12-20；证据口径：`08-HUGO-RAS.research-package-v1.json` + `08-HUGO-RAS.json`。K261444 适应证/摘要镜像为 B 级；单臂试验不能当作与 da Vinci 的随机比较；MAUDE 报告数不是故障率。

## 0. 三层阅读路径

- **30 秒**：Hugo RAS 是 Medtronic/Covidien 的模块化机器人辅助手术系统，FDA K250725（2025-12-03）以 Versius 为 predicate、初始仅泌尿外科；K261444（2026-11-13，摘要镜像 B 级）把适应证扩展至普外上腹、腹壁疝、腹股沟疝修补与阑尾切除；Expand URO 单臂 144 入组/137 手术，成功率 98.5%，非随机对照。
- **5 分钟**：理解 K250725 的实质等同 vs 临床优势；Expand URO 主论文数字；K261444 新增适应证与 PSR 子集 259 例非随机证据；MAUDE 组件混杂与召回查询边界；da Vinci 5 竞品区分。
- **20 分钟**：继续读组件/配置、临床与监管证据等级、3 个研发问题与未知项。

## 1. 身份与监管

- 制造商/申请人：Covidien, LLC（Medtronic）；UDI 公司 Covidien LP。
- 510(k)：**K250725**（2025-12-03，Hugo RAS System）；**K261444**（2026-11-13，Hugo RAS System）；Product Code **SCV**；Advisory Committee General, Plastic Surgery；Traditional；Summary。
- K250725：predicate 为 Versius Surgical System（DEN230078）；open console、7 自由度；初始适应证为微创泌尿外科手术（K250725 p9/10/20，U10，A 级）。
- K261444（摘要镜像 B 级，U12；官方 FDA PDF 未下载）：适应证扩展至：
  - 微创泌尿外科手术；
  - 上腹部所有普外科手术；
  - 腹壁疝手术；
  - 下腹部腹股沟疝修补与阑尾切除术；
  - 成人、受训医师、手术室环境。

## 2. 系统组件（代表 UDI，非完整 BOM）

- Surgeon Console：MRASC0001，UDI 10884521850859；
- Arm Cart Assembly：MRASC0002，UDI 10884521850880；
- Tower, 120 V：MRASC0003，UDI 10884521850866；
- Sterile Interface Module：MRASA0003，UDI 10884521851030；
- Endoscope Adapter：MRASA0002；3D Glasses（Observer/Surgeon）MRASA0005/MRASA0004；
- 器械代表：Monopolar Curved Shears MRASI0001、Bipolar Maryland Forceps MRASI0005、Large Needle Driver MRASI0006、Extra Large Needle Driver MRASI0007、Cadiere Forceps MRASI0011、Bipolar Fenestrated Grasper MRASI0004 等。
- openFDA 返回 30 条 Hugo RAS UDI 记录；同型号存在多个 UDI 变体；本档案列代表值，完整组件/BOM 与单一市场配置尚未选定。官方用户指南 PDF 访问受限，尺寸/重量等页级规格仍待取得。

## 3. Expand URO：首个美国前瞻性试验

- BJU International 2026 Jul；PMID 42132526；DOI 10.1111/bju.70314；NCT05696444；6 个美国中心；前瞻性、单臂 IDE。
- 样本：入组 **144** 例；实际手术 **137** 例（55 根治性前列腺切除、29 根治性膀胱切除、53 肾切除）；124/137 为肿瘤患者。
- 结果：
  - 转换率 **1.5%**；手术成功率 **98.5%**（对照目标 >85%）；
  - 30 天 Clavien-Dindo ≥III 并发症：前列腺 **3.7%**、膀胱 **17.9%**、肾 **1.9%**（预设目标 20%/45%/20%）；
  - 切缘阳性：前列腺 21.8%、膀胱 7.1%、肾 2.4%；
  - 主要安全与有效性终点达标；
  - 结论称围术期特征与短期结果与文献一致。
- 边界：单臂、对照为性能目标；**不是与 da Vinci 的随机或头对头比较**；不能据此声称相对优效；不同术式风险差异大，应分层报告。

## 4. K261444 普外扩展的临床证据（B 级摘要镜像）

- 适应证扩展见上；
- 临床证据：Product Surveillance Registry（PSR）普外研究（487 例总；本次递交子集 **259 例 = 173 胆囊切除 + 86 RYGB**，多中心）；加系统文献综述；
- 设计为前瞻/回顾性观察、单臂、非随机；无头对头对照；
- 边界：非随机单臂观察/文献比较，不可当作优效证据；官方 FDA K261444 PDF 原文仍待复核。

## 5. 上市后数据与召回

- MAUDE（U03，B 级）：品牌 Hugo RAS 共 **2,164 条**：Injury 50、Malfunction 2,114、Death 0；抽样前 100 条 Malfunction 96/Injury 4；型号以 MRASC0002 34、MRASC0001 16、MRASI0004 13、MRASI0005 10、MRASA0003 9 为主；
- 报告数不是故障率/发生率；品牌查询混合整机/组件/器械，不能直接推断某组件可靠性；
- openFDA 召回查询（U04）无匹配；**阴性不等于不存在召回**；组件级/国际召回检索仍待补。

## 6. 竞品边界

- da Vinci 5（IS5000）：K232610（2024-03-14，NAY）及后续 K251739/K250442/K251213（U08）；Intuitive 发布/SAGES 资料（U09）。
- Versius 是 K250725 的 predicate（DEN230078），不是头对头比较对象。
- 边界：无头对头 RCT；不做跨平台历史数据疗效比较；监管清除不等于临床优越。

## 7. 研发问题与未知项

1. **Hugo K250725 的 predicate 是谁，这代表什么？** predicate 是 Versius（DEN230078）；SE 是实质等同结论，不是与 da Vinci 的随机优效比较，也不等于优于 Versius；K261444 适应证已扩展（摘要镜像 B 级），仍需官方 PDF 原文。
2. **Expand URO 单臂数据能怎么用？** 支持单臂性能目标下的安全/有效性，不能当随机比较；应术式分层；144 入组/137 治疗需与 K250725 表格核对；不可与 da Vinci 历史数据直接比较。
3. **MAUDE 2,164 和召回查询阴性如何解读？** 品牌报告混合整机/组件/器械，Malfunction 占绝大多数，不能当故障率；召回查询阴性不是无召回证明；需组件 UDI 级/国际检索。
- 未知项：K250725 完整临床结果表与完整论文（论文已核对 PMID 42132526，510(k)表格仍需原文）；K261444 官方 PDF 原文；单一市场配置/完整 BOM/附件；官方用户指南页级尺寸/重量；独立工程验证、长期真实世界/比较研究、MAUDE 组件 UDI 级统计、国际召回、专利与竞品同口径矩阵。

## 8. 一页结论

Hugo RAS 的监管与临床证据在 2025–2026 快速扩展：K250725 泌尿外科 SE、Expand URO 单臂结果、K261444 普外适应证摘要扩展；但关键限制是单臂/非随机、缺官方 K261444 PDF 原文、无头对头 da Vinci 比较、MAUDE 组件混杂。对外传播应严格区分监管清除、单臂性能目标结果与比较性优势声称。
