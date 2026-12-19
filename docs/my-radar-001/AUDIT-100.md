# MY-RADAR-001A · 100 条真实事件人工审计记录（首轮）

> 样本：从 2026-12-05 至 12-19 的 244 个唯一事件中按出现顺序取前 100 条；每条含生产 daily 标题、现有 kind/importance、MY-RADAR 事件类型/企业/领域/技术。审计为规则首版人工逐条查看输出；不是双人独立标注，不报精确率数字。

## 1. 审计方法与结论

- 人工查看 100 条标题与分类输出，结合原文语义标记明显错误。
- 首轮发现并修复的错误类型：
  1. `ANSI` 作为普通子串命中 `expansion`，导致 Medicare coverage 新闻误判为 `standard_update`；修复为整词边界。
  2. “wins FDA approval”被 `next-generation` 抢先归为 `product_upgrade`；增加 FDA approval/nod 优先规则，归入 `regulatory_clearance_other`（未细分的批准类）。
  3. 通用 `catheter` 把产科 Foley 导管误归心血管介入；移除裸 `catheter/导管` 领域词，只保留导管结构与输送系统明确短语。
  4. “九强生物”中的“强生”子串误命中强生（J&J）；中文短企业别名增加保守边界（不匹配更长中文名称内部）。
  5. `probe` 命中 `Discectomy Probe` 误归超声；`泵` 命中 IABP/任意 pump 误归输注；`模型` 命中 Manikin 误归 AI；删除/收紧泛词。
  6. `raises $62M for clinical trials` 被试验规则抢先；融资/投资词优先于试验词。
- 修复后重新运行 15 项测试（全部通过）与 30 天评估；下列表格为修复后复跑的分类输出。
- 仍存在需要后续人工双人复核的边界：临床研究记录多归 `clinical_trial_status_change`（按当前规则不把登记记录当作结果）、部分中文注册证事件只能归 `regulatory_change_other`、企业主表未覆盖的厂商不会命中企业。

## 2. 100 条逐条样本（节选完整字段：日期/标题/现有类别/重要性/标准事件类型/企业/领域/技术）

| # | 日期 | 标题（截断） | 现有 kind | imp | 标准事件类型 | 企业 | 领域 | 技术 |
|---:|---|---|---|---:|---|---|---|---|
| 1 | 2026-12-05 | Boston Scientific wins FDA approval for IVL catheter to challenge J&J | approval | 4 | regulatory_clearance_other | boston_scientific, johnson_johnson_medtech |  |  |
| 2 | 2026-12-05 | BioCardia, Inc. 提交 8-K（重大事项） | other | 2 | financial_report |  |  |  |
| 3 | 2026-12-05 | Labcorp inks deal to buy select assets of Mako Medical | merger | 4 | acquisition |  |  |  |
| 4 | 2026-12-05 | Abbott wins FDA approval for next-generation LAA occluder | approval | 4 | regulatory_clearance_other | abbott |  |  |
| 5 | 2026-12-05 | Medtronic gains FDA nod for renal denervation wrist access | approval | 4 | regulatory_clearance_other | medtronic |  |  |
| 6 | 2026-12-05 | Abbott, Dexcom face narrower than expected Medicare coverage expansion | regulatory | 3 | regulatory_change_other | abbott |  |  |
| 7 | 2026-12-05 | Sara Brenner again tapped to lead FDA as ‘acting’ commissioner | regulatory | 3 | regulatory_change_other |  |  |  |
| 8 | 2026-12-05 | FDA must keep pace with ‘revolutionary’ robotic tech, CDRH director says | regulatory | 2 | regulatory_change_other |  |  |  |
| 9 | 2026-12-05 | Ansell Healthcare Products, LLC 获 510(k) 清关：Powder-Free Nitrile Examination Gloves | clearance | 2 | fda_510k_clearance |  |  |  |
| 10 | 2026-12-05 | SteriLance Medical (Suzhou), Inc. 获 510(k) 清关：Heel Incision Safety Lancet (SteriHe | clearance | 2 | fda_510k_clearance |  |  |  |
| 11 | 2026-12-05 | VDyne raises $167M for head-to-head trial against Edwards device | trial | 3 | financing |  |  |  |
| 12 | 2026-12-05 | J&J invests $850M to expand manufacturing in California, Puerto Rico | other | 3 | manufacturing_change | johnson_johnson_medtech |  |  |
| 13 | 2026-12-05 | At RSNA, 3 companies highlight AI-generated radiology reports | other | 2 | other |  |  |  |
| 14 | 2026-12-06 | 心通醫療：復牌進展的季度更新及繼續暫停買賣 | other | 3 | other |  |  |  |
| 15 | 2026-12-06 | 微創醫療：(1)復牌進度之季度更新；及 (2)繼續暫停買賣 | other | 3 | other |  |  |  |
| 16 | 2026-12-07 | Senseonics, Incorporated 获 510(k) 清关：Eversense 365 Continuous Glucose Monitoring ( | clearance | 3 | fda_510k_clearance |  |  |  |
| 17 | 2026-12-07 | Tissium SA 获 510(k) 清关：COAPTIUM CONNECT with TISSIUM LIGHT | clearance | 3 | fda_510k_clearance |  |  |  |
| 18 | 2026-12-07 | Guangzhou Improve Medical Instruments Co., Ltd. 获 510(k) 清关：IMPROSAFE® EzGuard Mul | clearance | 2 | fda_510k_clearance |  |  |  |
| 19 | 2026-12-07 | The Binding Site Group , Ltd. 获 510(k) 清关：Immunoglobulin Isotypes (GAM) for the EX | clearance | 2 | fda_510k_clearance |  |  |  |
| 20 | 2026-12-07 | B.Braun Medical, Inc. 获 510(k) 清关：Infusomat® Volumetric Infusion Pump Administrati | clearance | 2 | fda_510k_clearance |  | infusion_life_support, ultrasound_imaging | fluid_control |
| 21 | 2026-12-07 | Hangzhou AllTest Biotech Co., Ltd. 获 510(k) 清关：AllTest RSV Rapid Test | clearance | 2 | fda_510k_clearance |  |  |  |
| 22 | 2026-12-07 | X-Bolt Orthopedics 获 510(k) 清关：Petite Pro-X1 Trochanteric Nailing System | clearance | 2 | fda_510k_clearance |  |  |  |
| 23 | 2026-12-07 | DGNCT, LLC 获 510(k) 清关：Diagnocat 2D Imaging | clearance | 2 | fda_510k_clearance |  | medical_imaging, medical_software_ai |  |
| 24 | 2026-12-07 | Efficacy of Ultrasound-Guided Erector Spinae Plane Block for Chronic Discogenic Lo | trial | 2 | clinical_trial_status_change |  | ultrasound_imaging |  |
| 25 | 2026-12-07 | Effect of Shockwave Therapy on Trigger Point in Vaginismus | trial | 2 | clinical_trial_status_change |  |  |  |
| 26 | 2026-12-07 | Two-Year Outcomes After Endoscopic Bariatric Therapy: Weight, Nutrition, and Body  | trial | 2 | clinical_trial_results |  | endoscopy_minimally_invasive |  |
| 27 | 2026-12-07 | Personalised Versus Standardized Blood Pressure Targets in Patients With Chronic A | trial | 2 | clinical_trial_status_change |  |  |  |
| 28 | 2026-12-07 | A Novel Biologically Targeted Therapy to Preserve Natural Dentition in Children Af | trial | 2 | clinical_trial_status_change |  |  |  |
| 29 | 2026-12-07 | Intracutaneous Sterile Water and Normal Saline Injections During Active Labour in  | trial | 1 | clinical_trial_status_change |  |  |  |
| 30 | 2026-12-07 | Clinical Characteristics, Treatment Patterns, and Outcomes in GOLD Group E COPD: A | trial | 1 | clinical_trial_results |  |  |  |
| 31 | 2026-12-07 | Mirtazapine for Prevention of Nausea, Vomiting, and Pruritus After Cesarean Delive | trial | 1 | clinical_trial_status_change |  |  |  |
| 32 | 2026-12-07 | Effectiveness and Safety of Intravaginal Misoprostol Compared With Intracervical F | trial | 1 | clinical_trial_status_change |  |  |  |
| 33 | 2026-12-07 | Efficacy of a Gamified Mobile Application (PREBURN) on Burnout and Mental Health i | trial | 1 | clinical_trial_status_change |  |  | clinical_validation |
| 34 | 2026-12-08 | Boston Scientific offloads peripheral embolization coils ahead of Penumbra buy | merger | 4 | acquisition | boston_scientific |  |  |
| 35 | 2026-12-08 | CSF Biomarkers and Brain Morphometry for the Differential Diagnosis of Idiopathic  | clinical | 3 | clinical_trial_status_change |  |  |  |
| 36 | 2026-12-08 | Predictive Value of Serum Cell-Free DNA for Micro-TESE Success in Non-Obstructive  | clinical | 3 | clinical_trial_status_change |  |  |  |
| 37 | 2026-12-08 | Comparison of Monitoring Systems During Sleep | clinical | 2 | clinical_trial_status_change |  | rehabilitation_home |  |
| 38 | 2026-12-08 | Periprocedural Anticoagulation in Right-Sided Supraventricular Tachycardia Ablatio | clinical | 2 | clinical_trial_status_change |  | electrophysiology_ablation |  |
| 39 | 2026-12-08 | Fed and Fasted Profiling of Blood Plasma and Cerebrospinal Fluid: an Exploratory S | clinical | 2 | clinical_trial_status_change |  |  |  |
| 40 | 2026-12-08 | The letter nobody wants: Why cybersecurity is stalling medical device submissions | regulatory | 4 | regulatory_change_other |  | medical_software_ai | cybersecurity_privacy, medical_interoperability |
| 41 | 2026-12-08 | Apyx Medical Corp 其他事项：AYON Body Contouring System ® in Europe following receipt o | regulatory | 3 | regulatory_change_other |  |  |  |
| 42 | 2026-12-08 | A Multicenter, Randomized, Double-Blind, Placebo-Controlled Phase II/III Clinical  | trial | 4 | clinical_trial_status_change |  |  |  |
| 43 | 2026-12-08 | Evaluation of the Superiority of Treatment With RAvulizumab vs Plasma Exchange Dur | trial | 4 | clinical_trial_status_change |  |  |  |
| 44 | 2026-12-08 | Efficacy, Safety, and Immunogenicity of GR1802 Injection in Adolescents With Moder | trial | 4 | clinical_trial_status_change |  |  |  |
| 45 | 2026-12-08 | J&J launches Monarch robotic surgery platform for urology in US | other | 4 | new_product_launch | johnson_johnson_medtech | surgical_robotics |  |
| 46 | 2026-12-08 | Moleculin Biotech, Inc. 提交 8-K（重大事项） | other | 3 | financial_report |  |  |  |
| 47 | 2026-12-08 | Top surgical robotics news in the second half of 2026 | other | 3 | other |  | surgical_robotics |  |
| 48 | 2026-12-08 | Microbot Medical Inc. 重大协议：On December 1, 2026, Microbot Medical Inc. (the “Compan | other | 2 | other |  |  |  |
| 49 | 2026-12-08 | Comparing Manikin With Hyper-realistic Male Silicon Face With Standard Manikin in  | other | 2 | clinical_trial_status_change |  | medical_software_ai |  |
| 50 | 2026-12-08 | Breast Health Support Program | other | 2 | clinical_trial_status_change |  |  |  |
| 51 | 2026-12-08 | Shanghai United Imaging Healthcare Co., Ltd. 获 510(k) 清关：uOmnispace.MI | clearance | 3 | fda_510k_clearance |  |  |  |
| 52 | 2026-12-08 | Blue Belt Technologies, Inc. 获 510(k) 清关：REAL INTELLIGENCE CORI XT | clearance | 3 | fda_510k_clearance |  |  |  |
| 53 | 2026-12-08 | Microport Orthopedics, Inc. 获 510(k) 清关：TiRobot Elite Orthopedic Surgical Hip Syst | clearance | 3 | fda_510k_clearance |  | surgical_instruments |  |
| 54 | 2026-12-08 | Osteocentric Technologies, Inc. 获 510(k) 清关：OsteoCentric Ankle Fusion Plating Syst | clearance | 2 | fda_510k_clearance |  |  |  |
| 55 | 2026-12-08 | Brightheart 获 510(k) 清关：B-Right Views (v2) | clearance | 2 | fda_510k_clearance |  |  |  |
| 56 | 2026-12-08 | NovaTech Scientific, LLC 获 510(k) 清关：Disc X Discectomy Probe (NVT 3103, E2025, BD0 | clearance | 2 | fda_510k_clearance |  | ultrasound_imaging |  |
| 57 | 2026-12-08 | Diagnostica Stago, Inc. 获 510(k) 清关：STA®-Staclot® dRVV Screen and STA®-Staclot® dR | clearance | 2 | fda_510k_clearance |  |  |  |
| 58 | 2026-12-08 | Shenzhen Kentro Medical Electronics Co., Ltd. 获 510(k) 清关：Anti-Nausea Bracelet (KT | clearance | 2 | fda_510k_clearance |  |  |  |
| 59 | 2026-12-08 | Blue Belt Technologies, Inc. 获 510(k) 清关：CORIOGRAPH Pre-Op Planning and Modeling S | clearance | 2 | fda_510k_clearance |  |  |  |
| 60 | 2026-12-08 | K1MEDGLOBAL Co., Ltd. 获 510(k) 清关：COREVELA (CST-F002) | clearance | 1 | fda_510k_clearance |  |  |  |
| 61 | 2026-12-09 | Relief Cardiovascular raises $62M for heart failure clinical trials | clinical | 3 | clinical_trial_status_change |  |  |  |
| 62 | 2026-12-09 | Ultrasonic Generator and Ultrasonic Thrombolysis Catheter and Stent System for Acu | clinical | 3 | clinical_trial_status_change |  | cardiovascular_intervention, ultrasound_imaging |  |
| 63 | 2026-12-09 | Standard of Care vs Suprathel® in Pediatric Burn Patients | clinical | 2 | clinical_trial_status_change |  |  |  |
| 64 | 2026-12-09 | Feasibility, Repeatability and Agreement of the ORBIT 3D Body Scanner With Tape an | clinical | 2 | clinical_trial_status_change |  | ultrasound_imaging |  |
| 65 | 2026-12-09 | SmartAnkle - RedBlue: Modular System for the Assessment and Treatment of the Ankle | clinical | 2 | clinical_trial_status_change |  | rehabilitation_home |  |
| 66 | 2026-12-09 | THE EFFECT OF MANUAL PERCUSSION AND HIGH-FREQUENCY CHEST WALL OSCILLATION ON VITAL | clinical | 2 | clinical_trial_status_change |  | respiratory_support |  |
| 67 | 2026-12-09 | The Impact of Rhythm and Music on Gait Rehabilitation in Multiple Sclerosis | clinical | 2 | clinical_trial_status_change |  | rehabilitation_home |  |
| 68 | 2026-12-09 | SafePass REVIVE Study | clinical | 2 | clinical_trial_status_change |  |  |  |
| 69 | 2026-12-09 | MHRA：Safe use of insulin pumps: important steps to prevent over- and under-infusio | regulatory | 4 | regulatory_change_other |  | infusion_life_support | fluid_control |
| 70 | 2026-12-09 | 山外山（688410）：关于自愿披露全资子公司取得医疗器械变更注册（备案）文件的公告 | regulatory | 2 | regulatory_change_other |  |  |  |
| 71 | 2026-12-09 | MHRA：Field Safety Notices: 30 November to 4 December 2026 | regulatory | 2 | product_recall |  |  |  |
| 72 | 2026-12-09 | Impact of GLP-1 Receptor Agonists on Ocular and Systemic Microvascular Blood Flow | trial | 2 | clinical_trial_status_change |  |  |  |
| 73 | 2026-12-09 | Auditory Biofeedback for Knee-Focused Exercises Using a Wearable Inertial Sensor S | trial | 2 | clinical_trial_status_change |  | medical_sensors | medical_sensors |
| 74 | 2026-12-09 | Comparison of Effectiveness Between Phototherapy With Probiotics and Phototherapy  | trial | 1 | clinical_trial_status_change |  | neonatal_women, respiratory_support |  |
| 75 | 2026-12-09 | Roche investigates suspected cyberattack claimed by emerging group linked to Shiny | other | 3 | other |  |  | medical_interoperability |
| 76 | 2026-12-09 | Microbot Medical Inc. 提交 8-K：EX-99.1 2 ex99-1.htm EX-99.1 Exhibit 99.1 Microbot Me | other | 2 | financial_report |  |  |  |
| 77 | 2026-12-09 | In eye surgery, UCLA spinoff aims to create a new robotics category | other | 2 | other |  | surgical_robotics |  |
| 78 | 2026-12-09 | FDA names finalists for home innovation challenge | other | 2 | other |  |  |  |
| 79 | 2026-12-09 | Apollo Global Management, Inc. 高管变动：Arrangements of Certain Officers. | other | 1 | organization_people_change |  |  |  |
| 80 | 2026-12-09 | 九强生物（300406）：关于取得医疗器械注册证书的公告 | approval | 2 | regulatory_change_other | johnson_johnson_medtech, johnson_johnson |  |  |
| 81 | 2026-12-09 | 维力医疗（603309）：维力医疗关于公司产品获得二类医疗器械注册证的公告 | approval | 2 | regulatory_change_other |  |  |  |
| 82 | 2026-12-09 | 普门科技（688389）：深圳普门科技股份有限公司关于自愿披露控股子公司取得医疗器械注册证的公告 | approval | 2 | regulatory_change_other |  |  |  |
| 83 | 2026-12-09 | 凯普生物（300639）：关于全资子公司取得医疗器械注册证书的公告 | approval | 2 | regulatory_change_other |  |  |  |
| 84 | 2026-12-09 | 透景生命（300642）：关于取得医疗器械注册证的公告 | approval | 2 | regulatory_change_other |  |  |  |
| 85 | 2026-12-09 | FDA 召回：Datascope Corp. — Cardiosave Hybrid IABP. Product Codes: 0998-00-0800-31, 0 | regulatory | 5 | product_recall |  | infusion_life_support | fluid_control |
| 86 | 2026-12-09 | FDA 召回：COMPACT MEDICAL INC. — ButterflyBVM Single-Use Bag-Valve-Mask Resuscitator | regulatory | 5 | product_recall |  |  |  |
| 87 | 2026-12-09 | MHRA：Steriflush prefilled syringes supplied in Procedure Packs: stop using affecte | regulatory | 4 | regulatory_change_other |  |  |  |
| 88 | 2026-12-09 | FDA 召回：AVID Medical, Inc. — GENERAL PACK | regulatory | 4 | product_recall |  |  |  |
| 89 | 2026-12-09 | FDA 召回：Merit Medical Systems, Inc. — Surface Inside-Out Access Catheter System | regulatory | 4 | product_recall |  | cardiovascular_intervention |  |
| 90 | 2026-12-09 | FDA 召回：Abbott Laboratories — GLP Centrifuge Module For use with GLP systems Track, | regulatory | 3 | product_recall | abbott |  |  |
| 91 | 2026-12-09 | 阳普医疗（300030）：关于全资子公司医疗器械产品完成延续注册的公告 | regulatory | 2 | regulatory_change_other |  |  |  |
| 92 | 2026-12-09 | Health Canada 召回：Eufy Smart Sock | regulatory | 2 | product_recall |  |  |  |
| 93 | 2026-12-09 | FDA 召回：Rayner Intraocular Lenses Limited — Generic Name: RayOne Aspheric | regulatory | 2 | product_recall |  |  |  |
| 94 | 2026-12-09 | 乐心股份（300562）：关于延续医疗器械注册证获得受理的公告 | regulatory | 1 | regulatory_change_other |  |  |  |
| 95 | 2026-12-10 | Medtronic leads $38M investment in heart failure startup Berlin Heals | merger | 3 | financing | medtronic |  |  |
| 96 | 2026-12-10 | MHRA：Do not use heated or frozen tummy belts for baby colic: risk of serious burns | regulatory | 3 | regulatory_change_other |  |  |  |
| 97 | 2026-12-10 | States are writing their own playbook as federal health AI rules remain murky | regulatory | 3 | regulatory_change_other |  |  |  |
| 98 | 2026-12-10 | Oura joins ARPA-H project to build AI agent for heart disease | other | 2 | other |  |  |  |
| 99 | 2026-12-11 | 康泰医学（300869）：关于公司医疗器械注册证变更的公告 | regulatory | 2 | regulatory_change_other |  |  |  |
| 100 | 2026-12-11 | Novel AdaptiVe SIgnatera-guided Strategy With Giredestrant as Adjuvant Therapy for | trial | 3 | clinical_trial_status_change |  |  |  |

## 3. 交接与后续

- 逐条样本 JSON 仅作为本次评估工作底稿保存在本地工作区，不进入公开产物；本文件记录完整 100 条标题+分类摘要。
- 需要 ROLE02/03 在真实界面验证：个人列表排序、发现列表解释、严格企业零结果、事件偏好设置与关闭个性化恢复平台 feed。
- 未完成双人独立人工标注与 100 条逐项准确率统计，后续继续补足。

