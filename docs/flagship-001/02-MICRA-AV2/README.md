# FLAGSHIP-001-02 · Medtronic Micra AV2 初始身份档案（v0.1）

**状态**: 具体型号/UDI/PMA 身份锁定；20 维纵向研究尚未开始。

## 1. 精确身份（已核实）
| 字段 | 值 | 来源/等级 |
|---|---|---|
| 制造商 | Medtronic, Inc. | openFDA PMA/UDI，A |
| 品牌/型号 | Micra™ AV2 / MC2AVR1 | UDI，A |
| UDI-DI | 00763000078645（GS1 Primary） | openFDA UDI，A |
| 描述 | TPS MC2AVR1 MICRA AV2 US | openFDA UDI，A |
| PMA | P150033；S161 2023-04-20 批准 Micra VR2/AV2 新型号 | openFDA PMA，A |
| Product Code / 分类 | PNJ / Leadless pacemaker；regulation 870.3610；class 3 | openFDA PMA，A |
| UDI 属性 | Sterile、single use、Rx、MR Conditional | openFDA UDI，A |
| 公开版本日期 | 2026-05-06 | openFDA UDI，A |

注：openFDA UDI 记录 is_combination_product=true；这是原始字段值，需结合 IFU/法规文件解释，当前不据此下结论。

## 2. 已发现的临床试验入口（非批准试验）
- NCT07356505：Efficacy and Safety of Micra AV2 Transcatheter Pacing System；RECRUITING；150 例；KU Leuven 申办。
- NCT07344961：Determinates of Atrial Tracking and Prevalence of Atrial Fibrillation in the Micra AV2 (DANCE AFIB)；RECRUITING；50 例；Northwell Health 申办。
- 这两项是 CT.gov 检索到的研究，不等同于 PMA 批准所依据的临床证据。

## 3. 尚未核验
- 20 维纵向内容仍在补齐：适应证/IFU、bench/工程验证、MAUDE、召回、专利、竞争产品、商业战略等；临床证据现状见 clinical-evidence-status.md（2026-12-20 PubMed 已核实 AV2 专属综述/建模/病例报告，仍无已完成的大规模 AV2 专属随机/长期对照结果；P150033 原始 SSED 为前代 Micra TPS，不可外推）。
- 需取得 P150033 原始 SSED 与 S161 补充文件、Micra AV2 IFU、厂商官方产品页。
- 需确认美国以外地区型号/配置与参考编号（UDI 描述含 US，当前仅锁定 US UDI）。
- 需核对 is_combination_product 原始字段含义。

## 4. 上市后（2026-12-19 更新）
- MAUDE 品牌 `Micra AV2` total 3,438：Death 200、Injury 1,358、Malfunction 1,880；不是故障率/因果；抽样前100条型号 MC2AVR1 89/MC2AVR1-DELSYS 11。
- 召回命中 Z-2127-2025/Z-2128-2025 为 SmartSync 软件错误 electrical reset 显示更正（组件含 Micra VR2 AV2 application D00U022），不是 AV2 植入本体召回。详见 postmarket-maude-recall.md。

## 5. IFU/规格（2026-12-19 片段）
- 官方产品页片段：体积 0.8mL、质量1.75g、长度25.9mm、外径6.7mm/20.1Fr、电池Lithium-hybrid CFx silver vanadium oxide；官方规格片段：SureScan ≤3T incl low-field MRI；完整 IFU PDF 获取被 403/1105 拒绝，C级待人工复核。详见 ifu-specs.md。

## 6. 下一轮
优先取得 P150033/S161 FDA 原始文件与 Micra AV2 IFU，建立适应证、临床与工程验证证据链；然后补齐 MAUDE/召回/专利/竞品。

## 竞品补充（2026-12-19）
- Abbott AVEIR VR/AR/DR 为无导线起搏器同领域竞品（VR 2022、AR/DR 2023 公开信息）；AVEIR VR 代表 UDI 05415067034472、AR 05415067051189；不做跨试验疗效比较。详见 competitor-aveir.md。


## FLAGSHIP-002 第4轮前端交付（2026-12-19）
- [research-package-v1.json](../../data/flagship/02-MICRA-AV2.research-package-v1.json)、[media-index.json](../../data/flagship/02-MICRA-AV2.media-index.json)、[publication-v1-zh.md](publication-v1-zh.md)、[publication-v1-en-summary.md](publication-v1-en-summary.md)。

## 6.1 20 分钟深读
- 完整深读稿：[deep-read-20min.md](deep-read-20min.md)（S161、规格/寿命声明、legacy vs AV2 临床、MAUDE/软件召回边界、研发问题与未知项）。

## 7. AV2 文献复核（2026-12-20）
- PubMed E-utilities 检索（Micra AV2 / Micra AV II / MC2AVR1）核对到 AV2 专属文献：
  - 2024 Heart International 综述：Advancements in Leadless Pacemakers: What the Second-generation Micra AV2 Brings to Cardiac Care（PMID 39885931；DOI 10.17925/HI.2024.18.2.3）
  - 2025 Cardiovascular Engineering and Technology 虚拟患者建模：Atrioventricular Synchrony Algorithm Modeling of a Leadless Pacemaker Family（PMID 40425938；DOI 10.1007/s13239-025-00783-0）
  - 2025 Future Cardiology 装置寿命建模：Device longevity of a leadless pacemaker family（PMID 40671373；DOI 10.1080/14796678.2025.2527466）
  - 2025 HeartRhythm Case Reports 病例：Atrioventricular synchronous pacing using a transvenous right atrial lead and an atrial mechanical sensing leadless pacemaker（2025;11(7):621–625；DOI 10.1016/j.hrcr.2025.04.003；PMC12432903）
  - 2026 Journal of Cardiology Cases：Leadless pacemaker tine fracture resulting in device migration to the pulmonary artery（PMID 42395938；DOI 10.1016/j.jccase.2026.04.003）
  - 2026 EHJ Case Reports：In vivo endoscopic visualization of the Micra AV2 retrieval interface（PMID 42281567；DOI 10.1093/ehjcr/ytag399）
- 结论边界：以上为综述、建模或单例病例报告，不能证明临床优效或计算发生率；未见已完成 AV2 专属大规模随机/长期前瞻性对照结果；正在进行的 NCT07356505 / NCT07344961 仍为 RECRUITING（注册不等于结果）；legacy Micra TPS 结果不外推。
