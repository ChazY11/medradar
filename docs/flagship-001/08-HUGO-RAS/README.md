# FLAGSHIP-001-08 · Medtronic Hugo RAS 初始系统档案（v0.1）

## 1. 监管与制造商
- 制造商/申请人：Covidien, LLC（Medtronic）；UDI 公司 Covidien LP。
- 510(k)：**K250725**（2025-12-03，Hugo RAS System）；**K261444**（2026-11-13，Hugo RAS System）；Product Code **SCV**；Advisory Committee General, Plastic Surgery；Summary。

## 2. 已锁定系统组件（UDI 代表值）
| 组件 | 型号 | UDI（代表） |
|---|---|---|
| Surgeon Console | MRASC0001 | 10884521850859 |
| Arm Cart Assembly | MRASC0002 | 10884521850880 |
| Tower, 120 V | MRASC0003 | 10884521850866 |
| Sterile Interface Module | MRASA0003 | 10884521851030 |
| Endoscope Adapter | MRASA0002 | 10884521851047 |
| 3D Glasses, Observer | MRASA0005 | 10884521827684 |
| 3D Glasses, Surgeon | MRASA0004 | 10884521826571 |

代表器械（每个型号存在多个 UDI 变体）：
- Monopolar Curved Shears：MRASI0001
- Bipolar Maryland Forceps：MRASI0005（10884521850965）
- Large Needle Driver：MRASI0006（10884521850972）
- Extra Large Needle Driver：MRASI0007（10884521850989）
- Secure Cadiere Forceps：MRASI0010
- Cadiere Forceps：MRASI0011（10884521851024）
- Double Fenestrated Grasper：MRASI0012（10884521851016）
- Bipolar Fenestrated Grasper：MRASI0004（10884521850958）
- Toothed Grasper：MRASI0016（10884521851023）

注：openFDA 返回 30 条 Hugo RAS UDI 记录，同型号存在多个 UDI 变体；本档案列代表值，完整组件/BOM 与单一市场配置尚未选定。

## 3. 上市后（2026-12-19 更新）
- MAUDE 品牌 Hugo RAS total 2,164：Injury 50 / Malfunction 2,114 / Death 0；采样前100条以 MRASC0002/MRASC0001/MRASI* 为主；不是故障率。
- openFDA 召回查询暂无 Hugo 匹配（不是不存在证明）；详见 postmarket-maude-recall.md。

## 4. 待办
- 选定目标配置与地区，获取完整组件 BOM 和官方 IFU/技术规格；
- 临床试验/结果、bench/工程验证、MAUDE/召回、专利/竞品、商业战略。

## 5. 临床证据（2026-12-19 更新）
- Expand URO IDE NCT05696444：144 例、6 个美国中心、单臂；手术成功率 98.5%（95%CI94.8-99.8）对目标85%；30天 grade3+ 并发症 3.7%/1.9%/17.9%（前列腺/肾/膀胱）；来自摘要/新闻稿片段，待全文复核。详见 clinical-evidence.md。


## 6. 竞争格局
- da Vinci 5（IS5000，K232610，2024-03-14，NAY；后续 K251739/K250442/K251213）为同领域主要竞争系统；不做跨研究疗效比较。详见 competitor-davinci.md。


## FLAGSHIP-002 第7轮前端交付（2026-12-19）
- [research-package-v1.json](../../data/flagship/08-HUGO-RAS.research-package-v1.json)、[media-index.json](../../data/flagship/08-HUGO-RAS.media-index.json)、[publication-v1-zh.md](publication-v1-zh.md)、[publication-v1-en-summary.md](publication-v1-en-summary.md)。

## 6.1 20 分钟深读
- 完整深读稿：[deep-read-20min.md](deep-read-20min.md)（K250725/K261444、Expand URO 单臂结果、PSR 子集、MAUDE/竞品边界、研发问题与未知项）。

## 7. 2026-12-20 同行评议与 K261444 更新
- **Expand URO 主论文**：BJU International 2026 Jul，The first United States prospective trial using the Hugo robot-assisted surgery system，PMID 42132526，DOI 10.1111/bju.70314。144 例入组、137 例手术（55 RP/29 RC/53 肾切除）；转换率 1.5%、手术成功率 98.5%；30 天 ≥CD III 并发症 RP 3.7%、RC 17.9%、肾切除 1.9%；切缘阳性 21.8%/7.1%/2.4%；主要终点达标。单臂、6 中心、对照为性能目标，非与 da Vinci 随机比较。
- **K261444（2026-11-13，SCV，Traditional）**：Innolitics 镜像的 FDA 摘要（B 级；官方 PDF 未下载）显示适应证从 K250725 的泌尿外科扩展至：上腹部所有普外科、腹壁疝、腹股沟疝修补/阑尾切除等下腹部手术；成人、受训医师、手术室使用。临床证据含 Product Surveillance Registry 普外研究（487 例总；本次递交子集 259：173 胆囊切除+86 RYGB）与系统文献综述；非随机对照。
