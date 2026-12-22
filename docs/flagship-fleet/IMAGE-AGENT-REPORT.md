# MedRadar Fleet 200 官方产品图补齐报告（首轮收口）

- 生成时间：2026-12-22T14:49:17+08:00
- 工作区：`D:\DEPPSKK\medradar`；任务清单：`D:\DEPPSKK\flagship_work\image-agent-TASKS.json`
- 方法：可见 Chrome（独立 D 盘 profile，通过浏览器自动化单标签顺序访问）逐页审计 + 官方 PDF 抽取 + FDA 510(k) 原文核验；非纯 HTTP 猜测。

## 1. 总量统计

| 状态 | 数量 | 说明 |
|---|---:|---|
| official_image_found | 24 | 已核验制造商官方产品页/官方手册图（A/B 级） |
| regulatory_image_found | 1 | FDA 510(k) Summary 中明确标注 Device Photo（C 级） |
| needs_review | 14 | 有官方候选图，但型号/版本/附件性质需 Founder 复核 |
| no_official_image | 161 | 未找到与具体型号明确匹配的可靠官方产品图 |

- 已落盘图片总数：**47 张**；资产总大小：**16259951 字节（约 15.51 MB）**。
- 来源等级分布：**A=43 张，B=2 张，C=2 张，D/E=0**。
- 200 份单品 manifest 已全部生成：`docs/flagship-fleet/<slug>/media-index.json`。总索引：`docs/flagship-fleet/MEDIA-INDEX.json`。

## 2. 已找到图片的产品清单

### 2.1 official_image_found（24 款，29 张）

- **acist-pro-diagnostic-019304-processing-k252653** — ACIST Pro Diagnostic System（K252653）— 1 张
  - `docs/flagship-fleet/acist-pro-diagnostic-019304-processing-k252653/assets/acist-pro-diagnostic-019304-processing-k252653-official-01.png` — 930×841，230351 B，A级，ACIST Pro 诊断系统官方产品图（ACIST 意大利官网产品页）
- **lithovue-elite-digital-flexible-ureteroscope-k261153** — LithoVue Elite Digital Flexible Ureteroscope System（K261153）— 2 张
  - `docs/flagship-fleet/lithovue-elite-digital-flexible-ureteroscope-k261153/assets/lithovue-elite-digital-flexible-ureteroscope-k261153-official-01.jpg` — 1400×788，21430 B，A级，LithoVue Elite 一次性数字柔性输尿管镜系统官方产品图
  - `docs/flagship-fleet/lithovue-elite-digital-flexible-ureteroscope-k261153/assets/lithovue-elite-digital-flexible-ureteroscope-k261153-official-02.png` — 700×525，265122 B，A级，LithoVue Elite 官方页面术中肾内压监测界面图
- **memo-4d-curve-semirigid-mitral-k261707** — Memo 4D Curve（K261707）— 2 张
  - `docs/flagship-fleet/memo-4d-curve-semirigid-mitral-k261707/assets/memo-4d-curve-semirigid-mitral-k261707-official-01.jpeg` — 1244×888，213212 B，B级，CORCYM MEMO 4D Curve 官方产品手册图（第10页）
  - `docs/flagship-fleet/memo-4d-curve-semirigid-mitral-k261707/assets/memo-4d-curve-semirigid-mitral-k261707-official-02.jpeg` — 2546×2150，148100 B，B级，CORCYM MEMO 4D Curve 官方产品手册图（第11页）
- **4k-camera-head-olympus-ch-k262079** — 4K Camera Head OLYMPUS CH-S700-08-LB（K262079）— 1 张
  - `docs/flagship-fleet/4k-camera-head-olympus-ch-k262079/assets/4k-camera-head-olympus-ch-k262079-official-01.jpg` — 1900×1400，1276982 B，A级，奥林巴斯 4K 摄像头 CH-S700-08-LB 官方产品图
- **clearsafe-closed-k261041** — ClearSafe Closed System（K261041）— 1 张
  - `docs/flagship-fleet/clearsafe-closed-k261041/assets/clearsafe-closed-k261041-official-01.jpg` — 2560×1734，345571 B，A级，ClearSafe Comfort 封闭式静脉留置系统官方产品图
- **collagen-wound-powder-k260596** — Collagen Wound Powder（K260596）— 1 张
  - `docs/flagship-fleet/collagen-wound-powder-k260596/assets/collagen-wound-powder-k260596-official-01.png` — 1672×941，877942 B，A级，Ventris Medical Connext 胶原伤口粉末官方产品图
- **cxrdetectai-k253751** — CXRDetectAI（K253751）— 1 张
  - `docs/flagship-fleet/cxrdetectai-k253751/assets/cxrdetectai-k253751-official-01.png` — 1920×852，720110 B，A级，CXRDetectAI 官方产品界面图
- **danumed-stomameter-k262038** — danumed StomaMeter（K262038）— 2 张
  - `docs/flagship-fleet/danumed-stomameter-k262038/assets/danumed-stomameter-k262038-official-01.jpg` — 1280×917，51615 B，A级，danumed StomaMeter 官方产品整机图
  - `docs/flagship-fleet/danumed-stomameter-k262038/assets/danumed-stomameter-k262038-official-02.jpg` — 1280×917，49705 B，A级，danumed StomaMeter 官方产品细节图（球囊端）
- **dexcom-g7-continuous-glucose-monitoring-k261402** — Dexcom G7 Continuous Glucose Monitoring System;Dexcom G7 15 Day Continuous Glucose Monitoring System（K261402）— 2 张
  - `docs/flagship-fleet/dexcom-g7-continuous-glucose-monitoring-k261402/assets/dexcom-g7-continuous-glucose-monitoring-k261402-official-01.png` — 1920×1189，475773 B，A级，Dexcom G7 配套应用官方界面图（非传感器实物照）
  - `docs/flagship-fleet/dexcom-g7-continuous-glucose-monitoring-k261402/assets/dexcom-g7-continuous-glucose-monitoring-k261402-official-02.png` — 1920×1920，3064191 B，A级，Dexcom G7 配套应用预测警报官方界面图（非传感器实物照）
- **elecsys-phospho-tau-217p-plasma-k261686** — Elecsys Phospho-Tau (217P) Plasma（K261686）— 1 张
  - `docs/flagship-fleet/elecsys-phospho-tau-217p-plasma-k261686/assets/elecsys-phospho-tau-217p-plasma-k261686-official-01.jpg` — 896×504，38398 B，A级，Elecsys Phospho-Tau (217P) Plasma 官方试剂包装图
- **empatica-health-monitoring-platform-parkinso-k260374** — Empatica Health Monitoring Platform for Parkinson's Disease Monitoring; EmbracePlus; EmbraceMini; Empatica Care; PKG Monitor by Empatica; Care Portal（K260374）— 1 张
  - `docs/flagship-fleet/empatica-health-monitoring-platform-parkinso-k260374/assets/empatica-health-monitoring-platform-parkinso-k260374-official-01.png` — 1200×1200，402363 B，A级，Empatica 健康监测平台官方界面与可穿戴设备组合图
- **enobio-dx-enobio-dx-8-k261604** — Enobio Dx (Enobio Dx 8);Enobio Dx (Enobio Dx 20);Enobio Dx (Enobio Dx 32)（K261604）— 1 张
  - `docs/flagship-fleet/enobio-dx-enobio-dx-8-k261604/assets/enobio-dx-enobio-dx-8-k261604-official-01.jpg` — 2537×1005，167268 B，A级，Enobio Dx 无线脑电系统官方页面使用图（官方页面标注 K261604）
- **fujifilm-processor-ep-8000-balloon-k261880** — FUJIFILM Processor EP-8000;Balloon Controller PB-30;Endoscopy Support Program EW10-VM01（K261880）— 1 张
  - `docs/flagship-fleet/fujifilm-processor-ep-8000-balloon-k261880/assets/fujifilm-processor-ep-8000-balloon-k261880-official-01.jpg` — 1400×438，56694 B，A级，FUJIFILM ELUXEO 8000 系统（Processor EP-8000）官方产品图
- **id-now-influenza-a-b-k262747** — ID NOW Influenza A & B 2; ID NOW RSV; ID NOW Strep A 2; ID NOW COVID-19 2.0（K262747）— 1 张
  - `docs/flagship-fleet/id-now-influenza-a-b-k262747/assets/id-now-influenza-a-b-k262747-official-01.jpeg` — 1457×550，76218 B，A级，Abbott ID NOW 分析仪官方产品图（K262747 为该平台系统软件更新）
- **karl-storz-tipcam1-rubina-k262547** — KARL STORZ TIPCAM1 Rubina（K262547）— 1 张
  - `docs/flagship-fleet/karl-storz-tipcam1-rubina-k262547/assets/karl-storz-tipcam1-rubina-k262547-official-01.jpg` — 1280×960，54781 B，A级，KARL STORZ TIPCAM1 RUBINA 30° 官方产品图
- **pediatric-nailing-platform-femur-k261345** — Pediatric Nailing Platform  Femur（K261345）— 1 张
  - `docs/flagship-fleet/pediatric-nailing-platform-femur-k261345/assets/pediatric-nailing-platform-femur-k261345-official-01.png` — 680×550，55797 B，A级，OrthoPediatrics Pediatric Nailing Platform | Femur 官方产品图
- **peerbridge-cor-mdx-cor-mdx-k253529** — Peerbridge COR MDx (Cor MDx)（K253529）— 1 张
  - `docs/flagship-fleet/peerbridge-cor-mdx-cor-mdx-k253529/assets/peerbridge-cor-mdx-cor-mdx-k253529-official-01.png` — 546×704，73185 B，A级，Peerbridge Cor MDx 官方产品图
- **perfadex-plus-k261644** — Perfadex Plus（K261644）— 1 张
  - `docs/flagship-fleet/perfadex-plus-k261644/assets/perfadex-plus-k261644-official-01.png` — 396×396，138711 B，A级，PERFADEX Plus 官方产品图
- **ponto-5-mini-ponto-5-k261142** — Ponto 5 Mini; Ponto 5 Superpower（K261142）— 2 张
  - `docs/flagship-fleet/ponto-5-mini-ponto-5-k261142/assets/ponto-5-mini-ponto-5-k261142-official-01.png` — 1200×800，252439 B，A级，Oticon Medical Ponto 5 Mini 官方产品图
  - `docs/flagship-fleet/ponto-5-mini-ponto-5-k261142/assets/ponto-5-mini-ponto-5-k261142-official-02.png` — 1200×800，175067 B，A级，Oticon Medical Ponto 5 Mini 官方产品图（另一角度）
- **pulmonex-ii-xenon-132-503-k253942** — Pulmonex II Xenon System (132-503)（K253942）— 1 张
  - `docs/flagship-fleet/pulmonex-ii-xenon-132-503-k253942/assets/pulmonex-ii-xenon-132-503-k253942-official-01.jpg` — 2488×1696，141060 B，A级，Mirion Pulmonex II Xenon System（132-503）官方产品图
- **stratafix-symmetric-pds-plus-knotless-k252047** — STRATAFIX Symmetric PDS Plus Knotless Tissue Control Devices（K252047）— 1 张
  - `docs/flagship-fleet/stratafix-symmetric-pds-plus-knotless-k252047/assets/stratafix-symmetric-pds-plus-knotless-k252047-official-01.png` — 2000×1400，1537936 B，A级，ETHICON STRATAFIX Symmetric PDS Plus 无结组织控制装置官方产品图
- **tetric-plus-fill-tetric-plus-k261485** — Tetric plus Fill;Tetric plus Flow（K261485）— 1 张
  - `docs/flagship-fleet/tetric-plus-fill-tetric-plus-k261485/assets/tetric-plus-fill-tetric-plus-k261485-official-01.jpg` — 1600×1600，380569 B，A级，Ivoclar Tetric plus Fill 官方产品图（通过可见 Chrome 获取）
- **uangio-aviva-cx-k253726** — uAngio AVIVA CX（K253726）— 1 张
  - `docs/flagship-fleet/uangio-aviva-cx-k253726/assets/uangio-aviva-cx-k253726-official-01.jpg` — 1920×1080，211967 B，A级，联影 uAngio AVIVA CX 官方产品图
- **yumizen-h550-k260781** — Yumizen H550（K260781）— 1 张
  - `docs/flagship-fleet/yumizen-h550-k260781/assets/yumizen-h550-k260781-official-01.png` — 800×979，404333 B，A级，HORIBA Yumizen H550 全自动血液分析仪官方产品图
### 2.2 regulatory_image_found（1 款，2 张）

- **aperio-gt-450-dx-aperio-k253554** — Aperio GT 450 DX; Aperio GT 180 DX（K253554）— 2 张
  - `docs/flagship-fleet/aperio-gt-450-dx-aperio-k253554/assets/aperio-gt-450-dx-aperio-k253554-regulatory-01.jpeg` — 378×430，40086 B，C级，Aperio GT 450 DX 510(k) Summary 第9页 Device Photo（设备正视）
  - `docs/flagship-fleet/aperio-gt-450-dx-aperio-k253554/assets/aperio-gt-450-dx-aperio-k253554-regulatory-02.jpeg` — 410×342，14579 B，C级，Aperio GT 450 DX 510(k) Summary 第14页 Device Photo（设备斜视）

## 3. 需 Founder 复核的图片（needs_review）

- **cochlear-osia-3-i-sound-k260902** — Cochlear® Osia® 3 Sound Processor Cover Petrol（K260902）— 1 张；已找到官方来源候选图，但身份/版本/附件性质需要 Founder 复核：图片为 FDA 记录 brand 字段对应的保护套附件，不是 Osia 3 声音处理器整机；需 Founder 确认页面是否接受附件图。
  - manifest：`docs/flagship-fleet/cochlear-osia-3-i-sound-k260902/media-index.json`
- **jada-jada-2002-k253642** — JADA System（K253642）— 1 张；已找到官方来源候选图，但身份/版本/附件性质需要 Founder 复核：图片为 Organon 官方媒体资料包中的操作示意组图，含线稿与示意元素，不是清晰整机产品照；需复核是否适合页面。
  - manifest：`docs/flagship-fleet/jada-jada-2002-k253642/media-index.json`
- **symbia-pro-specta-q3-11364751-k261315** — Symbia Pro.specta X3（K261315）— 1 张；已找到官方来源候选图，但身份/版本/附件性质需要 Founder 复核：官方产品页为 Symbia Pro.specta 通用页面，页面文本未明确标出 K261315 对应的 X3 配置；需确认具体配置。
  - manifest：`docs/flagship-fleet/symbia-pro-specta-q3-11364751-k261315/media-index.json`
- **ceribell-neurology-review-software-k260998** — Ceribell Neurology Review Software（K260998）— 1 张；已找到官方来源候选图，但身份/版本/附件性质需要 Founder 复核：官方页面为 EEG Portal 通用界面，未明确与 K260998 Neurology Review Software 当前版本一致；需复核。
  - manifest：`docs/flagship-fleet/ceribell-neurology-review-software-k260998/media-index.json`
- **electric-wheelchair-d03-k261354** — Electric wheelchair (D03)（K261354）— 1 张；已找到官方来源候选图，但身份/版本/附件性质需要 Founder 复核：官方页面为 A03D Electric Wheelchair，但图片文件名为 Power-Wheelchair-B 且 alt 为空，未确认与 D03 一致。
  - manifest：`docs/flagship-fleet/electric-wheelchair-d03-k261354/media-index.json`
- **embrace-vision-neonatal-mri-k261758** — Embrace Vision Neonatal MRI System（K261758）— 1 张；已找到官方来源候选图，但身份/版本/附件性质需要 Founder 复核：图片及文件名指向 Embrace Neonatal MRI System，未出现 Vision 标识，可能是同名系列不同版本；需确认是否 K261758 的 Embrace Vision。
  - manifest：`docs/flagship-fleet/embrace-vision-neonatal-mri-k261758/media-index.json`
- **ifuse-granite-onyx-implant-k262067** — iFuse Granite Onyx Implant System（K262067）— 1 张；已找到官方来源候选图，但身份/版本/附件性质需要 Founder 复核：官方图片 alt 与文件名匹配 iFuse Granite Onyx，但原始分辨率仅 220×921，短边低于 500px 建议值。
  - manifest：`docs/flagship-fleet/ifuse-granite-onyx-implant-k262067/media-index.json`
- **magnetom-free-max-magnetom-free-k260758** — MAGNETOM Free.Max; MAGNETOM Free.Star（K260758）— 1 张；已找到官方来源候选图，但身份/版本/附件性质需要 Founder 复核：图片标注 RT Pro Edition，而 K260758 品牌字段为 MAGNETOM Free.Max / Free.Star；需确认版本配置对应关系。
  - manifest：`docs/flagship-fleet/magnetom-free-max-magnetom-free-k260758/media-index.json`
- **mpact-3d-metal-foam-k253630** — Mpact 3D Metal Foam（K253630）— 2 张；已找到官方来源候选图，但身份/版本/附件性质需要 Founder 复核：官方页面为 MPACT 系统通用页；图片 alt 为 Mpact 3D Metal Two-hole，未明确 Foam 子型号；需确认 K253630 对应 Cup/Apricot/F-Cage。 同上，需确认 Foam 子型号。
  - manifest：`docs/flagship-fleet/mpact-3d-metal-foam-k253630/media-index.json`
- **quickvision-ultimate-rtms-k261228** — QuickVision Ultimate rTMS（K261228）— 1 张；已找到官方来源候选图，但身份/版本/附件性质需要 Founder 复核：官方页面未出现 QuickVision 或 rTMS 字样；图片 alt 为 Brain Ultimate Neuronavigation cart；需确认与 QuickVision Ultimate rTMS 的对应关系。
  - manifest：`docs/flagship-fleet/quickvision-ultimate-rtms-k261228/media-index.json`
- **single-use-digital-hysteroscope-gyut-k254294** — Single-use Digital Hysteroscope (GYUT-A 12.6- 0,  GYUT-A12.6- 12, GYUT-A 12.6- 22, GYUT-A 12.6- 30,  GYUT-A 14.4- 0, GYUT-A 14.4- 12,GYUT-A 14.4- 22,  GYUT-A 14.4- 30, GYUT-B 15- 0, GYUT-B 15- 12,  GYUT-B 15-22, GYUT-B 15- 30)（K254294）— 1 张；已找到官方来源候选图，但身份/版本/附件性质需要 Founder 复核：图片来自制造商区域站点，alt 仅为 Single-use Hysteroscope，未出现 GYUT 具体型号/REF；需确认型号一致。
  - manifest：`docs/flagship-fleet/single-use-digital-hysteroscope-gyut-k254294/media-index.json`
- **smartct-r3-0-l10-k253670** — SmartCT (R3.0 (L10))（K253670）— 1 张；已找到官方来源候选图，但身份/版本/附件性质需要 Founder 复核：页面为 SmartCT Angio 产品页，图片为软件界面；未明确标出 R3.0 L10 版本，需确认版本一致。
  - manifest：`docs/flagship-fleet/smartct-r3-0-l10-k253670/media-index.json`
- **uv-phototherapy-kn-4001a-kn-k261775** — Uv Phototherapy (KN-4001A,KN-4001B,KN-4001AB)（K261775）— 2 张；已找到官方来源候选图，但身份/版本/附件性质需要 Founder 复核：官方页面与图片标注 KN-4001，而 K261775 品牌字段包含 KN-4001A 等型号；需确认具体变体。 同上，需确认 KN-4001A 变体。
  - manifest：`docs/flagship-fleet/uv-phototherapy-kn-4001a-kn-k261775/media-index.json`
- **xpert-respiratory-panel-k261336** — Xpert Respiratory Panel（K261336）— 1 张；已找到官方来源候选图，但身份/版本/附件性质需要 Founder 复核：图片来自 Cepheid 官方新闻资料，含宣传排版和病原体列表，分辨率 400×400，且未展示单一试剂盒型号；需复核。
  - manifest：`docs/flagship-fleet/xpert-respiratory-panel-k261336/media-index.json`

## 4. 未找到官方图的产品清单及真实原因（no_official_image，161 款）

- **accuro-3s-needle-guide-kit-k261014** — Accuro® 3S Needle Guide Kit（K261014）：已访问官方候选页 https://rivannamedical.com/rivanna-announces-fda-clearance-of-accuro-3s-needle-guide-kit/（RIVANNA announces FDA clearance of Accuro 3S Needle Guide Kit - Rivanna Medical），页面图片未出现与具体型号明确匹配的产品图（仅 logo、图示、人物场景或其他内容）。
- **concerto-versa-detachable-coil-k261866** — Concerto Versa Detachable Coil（K261866）：已访问官方候选页 https://www.medtronic.com/content/dam/medtronic-wide/public/united-states/products/cardiac-vascular/cardiovascular/peripheral-embolization/concerto-versa-detachable-coil-brochure.pdf（），页面未加载到可用型号匹配产品图（可能为 PDF/404/脚本未渲染/无产品图）。
- **dynamis-robotic-surgical-k260369** — Dynamis Robotic Surgical System（K260369）：已访问官方候选页 https://lemsurgical.com/（LEM Surgical • Next Generation Robotic Surgical Systems），页面图片未出现与具体型号明确匹配的产品图（仅 logo、图示、人物场景或其他内容）。
- **epiq-inspira-series-diagnostic-ultrasound-k262548** — EPIQ Inspira Series Diagnostic Ultrasound System; Affiniti Series Diagnostic Ultrasound System（K262548）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **inno-switch-laparoscopic-instruments-k252535** — Inno-Switch Laparoscopic Instruments（K252535）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **ligasure-ras-maryland-jaw-vessel-k261070** — LigaSure RAS Maryland Jaw Vessel Sealer/Divider, Nano-coated（K261070）：已访问官方候选页 https://www.medtronic.com/content/dam/medtronic-wide/public/canada/products/surgical-energy/vessel-sealing/ligasure-ras-maryland-info-sheet-fr-ca.pdf（），页面未加载到可用型号匹配产品图（可能为 PDF/404/脚本未渲染/无产品图）。
- **medical-monitor-40ht513d-k261213** — LG（K261213）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **millipede88-access-catheter-k253901** — Millipede88 Access Catheter（K253901）：已访问官方候选页 https://www.perfuze.com/clinical-evidence（Clinical Evidence | Perfuze），页面图片未出现与具体型号明确匹配的产品图（仅 logo、图示、人物场景或其他内容）。
- **mobilelink-acetabular-cup-40mm-id-k261009** — MobileLink Acetabular Cup System（K261009）：已访问官方候选页 https://www.link-ortho.com/for-the-physician/products/product-filter/detail/mobilelink（LINK - 404），页面图片未出现与具体型号明确匹配的产品图（仅 logo、图示、人物场景或其他内容）。
- **nd-needle-guidance-k262474** — ND Needle Guidance System（K262474）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **omnifit-20-series-i-insert-k261624** — Omnifit（K261624）：已访问官方候选页 https://ifu.stryker.com.br/documentos/download/846（LINK - 404），页面图片未出现与具体型号明确匹配的产品图（仅 logo、图示、人物场景或其他内容）。
- **sphincterotome-k260962** — Sphincterotome（K260962）：已访问官方候选页 http://www.taewoongmedical.com/data/bbsData/17459035422.pdf（），页面未加载到可用型号匹配产品图（可能为 PDF/404/脚本未渲染/无产品图）。
- **tri-staple-2-0-black-k253527** — Tri-Staple 2.0 Black Circular Reload 21mm Extra Thick (SIGCIR21XT); Tri-Staple 2.0 Black Circular Reload 25mm Extra Thick (SIGCIR25XT)（K253527）：已访问官方候选页 https://www.medtronic.com/content/dam/medtronic-wide/public/asia-pacific/japan/products/surgical-stapling/signia-circular-catalog-ja.pdf（），页面未加载到可用型号匹配产品图（可能为 PDF/404/脚本未渲染/无产品图）。
- **vivid-explorer-vivid-advanced-vivid-k261313** — Vivid Explorer/Vivid Advanced/Vivid Focus（K261313）：检索到制造商官方 PDF 候选，但未能在其中提取到与具体型号明确匹配的可用产品图。
- **4dm-k260879** — 4DM（K260879）：已访问官方候选页 https://www.inviasolutions.com/_files/ugd/4c32fd_f18e4b086b464c50ae38e8813445762f.pdf（404 Not Found），页面未加载到可用型号匹配产品图（可能为 PDF/404/脚本未渲染/无产品图）。
- **access-nt-probnp-k262109** — Access NT-proBNP（K262109）：已访问官方候选页 https://www.beckmancoulter.com/it/solutions/cardiovascular-disease（Cardiovascular Diagnostic Solutions and Assay Menu | Beckman Coulter），页面图片未出现与具体型号明确匹配的产品图（仅 logo、图示、人物场景或其他内容）。
- **ai-contouring-va10a-k261306** — AI Contouring (VA10A)（K261306）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **air-compression-massager-hy-1165-k260529** — Air Compression Massager (HY-1165)（K260529）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **alians-forearm-k262649** — Alians Forearm（K262649）：已访问官方候选页 https://newcliptechnics.es/soluciones-de-osteosintesis/miembros-superiores/（Miembros superiores - Newclip Technics），页面图片未出现与具体型号明确匹配的产品图（仅 logo、图示、人物场景或其他内容）。
- **anti-snoring-mouthpiece-l09-bb-k262104** — Anti Snoring Mouthpiece (L09-BB, L09-PP, L09-TB, L09-BT, L09-TP, L09-PT, L09-TT)（K262104）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **apro-35-swift-catheter-k262392** — APRO 35 Swift Catheter（K262392）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **aries-anterior-cervical-plate-systems-k252776** — ARIES Anterior Cervical Plate Systems（K252776）：已访问官方候选页 https://www.decansmedical.com/cervical-spine-solutions/（隐私设置错误），页面未加载到可用型号匹配产品图（可能为 PDF/404/脚本未渲染/无产品图）。
- **arm-type-fully-automatic-digital-k253425** — Arm-type Fully Automatic Digital Blood Pressure Monitor (DBP-6194-P,DBP-6294B-P,DBP-6195P,DBP-6295B-P, DBP-6196P,DBP-6296B-P,DBP-61E1-P, DBP-62E1B-P,DBP-62E3B-P,DBP-61E2-P,DBP-62E2B-P,DBP-61E3-P,DBP-6173-P,DBP-6273B-P,DBP-6179-P,DBP-6279B-P)（K253425）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **arthrex-beaming-k262975** — Arthrex Beaming System（K262975）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **arthrex-sterile-val-val-kreulock-k260809** — Arthrex Sterile VAL and VAL KreuLock Compression Screw System（K260809）：已访问官方候选页 https://www.arthrex.io/resources/surgical-technique-guide/mmEwarJ3jU2FUAFEsvY2Sw/titanium-volar-distal-radius-plating-system（Arthrex.com），页面图片未出现与具体型号明确匹配的产品图（仅 logo、图示、人物场景或其他内容）。
- **arthrotak-tendon-anchor-kit-k262809** — ArthroTAK Tendon Anchor Kit（K262809）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **atellica-ch-acetaminophen-2-actm-k261364** — Atellica CH Acetaminophen 2 (ACTM)（K261364）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **augment-off-axis-instrument-k261683** — Augment Off-Axis Instrument System（K261683）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **bariatric-heavy-duty-wheelchair-yj-k260141** — Bariatric Heavy Duty Wheelchair (YJ-010V, YJ-010C)（K260141）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **bau-mer-surgical-gowns-cop01-k260725** — BAÜMER Surgical Gowns (COP01, COP04, COP05, COP10)（K260725）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **beddot-g1-k253274** — BedDot (G1)（K253274）：已访问官方候选页 https://intelligentdots.com/（BedDot — Contactless Monitoring Made Simple | Intelligent Dots），页面图片未出现与具体型号明确匹配的产品图（仅 logo、图示、人物场景或其他内容）。
- **biowave-biowraps-k261522** — BioWave BioWraps（K261522）：已访问官方候选页 https://biowave.com/wp-content/uploads/2026/02/QRG-SILVER-Hand-Wrist-BioWrap-v5.1-240925.pdf（），页面未加载到可用型号匹配产品图（可能为 PDF/404/脚本未渲染/无产品图）。
- **bluex-cervical-expandable-cage-k262489** — BluEX Cervical Expandable Cage System（K262489）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **bp-go-bpp-855-k261061** — BP Go (BPP-855)（K261061）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **brain20-brain20-k253301** — BraiN20® (BraiN20)（K253301）：已访问官方候选页 https://www.tibtimeisbrain.com/?trk=article-ssr-frontend-pulse_little-text-block（Brain20: a real-time neurological monitoring device - Time Is Brain），页面图片未出现与具体型号明确匹配的产品图（仅 logo、图示、人物场景或其他内容）。
- **briefcase-triage-k261317** — BriefCase-Triage（K261317）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **btl-899tt-k252963** — BTL-899TT（K252963）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **careflux-h60-careflux-h70-careflux-k261267** — Careflux H60;Careflux H70;Careflux V500（K261267）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **cerasmart-forte-k262202** — Cerasmart Forte（K262202）：已访问官方候选页 http://www.gcamerica.com/lab/products/CERASMART/Canadian%20PR%20CERASMART.pdf（Dental Lab Equipment & Material Supplies Online | GC America），页面图片未出现与具体型号明确匹配的产品图（仅 logo、图示、人物场景或其他内容）。
- **cobas-ct-ng-use-on-k260917** — cobas CT/NG for use on the cobas 5800/6800/8800 systems; cobas TV/MG for use on the cobas 5800/6800/8800 systems（K260917）：已访问官方候选页 https://elabdoc-prod.roche.com/vn/vi-vn/products/PID00000154（Roche | eLabDoc），页面图片未出现与具体型号明确匹配的产品图（仅 logo、图示、人物场景或其他内容）。
- **cobas-strep-a-nucleic-acid-k260047** — cobas Strep A Nucleic acid test for use on the cobas Liat System (07341911190); cobas Strep A Quality Control Kit (07402678190)（K260047）：已访问官方候选页 https://elabdoc-prod.roche.com/eLD/api/downloads/ff765047-8f37-f111-3291-005056a772fd?countryIsoCode=es（），页面未加载到可用型号匹配产品图（可能为 PDF/404/脚本未渲染/无产品图）。
- **corra-cervical-plating-k262149** — corra® cervical plating system（K262149）：已访问官方候选页 https://carlsmed.com/（Carlsmed），页面图片未出现与具体型号明确匹配的产品图（仅 logo、图示、人物场景或其他内容）。
- **corvista-pcwp-add-on-k253576** — CorVista System® with PCWP Add-On（K253576）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **cranius-plate-k261058** — CraniUS Plate（K261058）：已访问官方候选页 https://craniustherapeutics.com/news?article=second-fda-clearance-neuropass-3-patent（News & Accolades | CraniUS Therapeutics），页面图片未出现与具体型号明确匹配的产品图（仅 logo、图示、人物场景或其他内容）。
- **cube-4d-navigation-virtueye-pro-k261540** — Cube 4D Navigation System, VirtuEye Pro（K261540）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **dentca-tru-flexible-k261474** — DENTCA Tru Flexible（K261474）：已访问官方候选页 http://legacy.dentca.com/sites/dentca/files/product/Directions%20for%20Use%20-Dentca%20Denture%20Teeth_Final.pdf（），页面未加载到可用型号匹配产品图（可能为 PDF/404/脚本未渲染/无产品图）。
- **depuy-attune-knee-k252887** — DePuy ATTUNE Knee System（K252887）：已访问官方候选页 https://www.qa.mtdx.jnjmedtech.com/en-US/products/attune-revision-knee-system（），页面未加载到可用型号匹配产品图（可能为 PDF/404/脚本未渲染/无产品图）。
- **dess-dental-smart-solutions-k260564** — DESS Dental Smart Solutions（K260564）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **discreetduo-flow-wearable-breast-pump-k260259** — DiscreetDuo Flow Wearable Breast Pump (Model S3)（K260259）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **drainage-catheter-k254179** — Drainage Catheter（K254179）：已访问官方候选页 https://en.canyonmedical.com.cn/col5/（Canyon Medical Inc.），页面图片未出现与具体型号明确匹配的产品图（仅 logo、图示、人物场景或其他内容）。
- **ds-footankle-16ch-1-5t-k262294** — dS FootAnkle 16Ch 1.5T;dS FootAnkle 16Ch 3.0T;dS HiRes Hand/Wrist 16Ch 1.5T;dS HiRes Hand/Wrist 16CH 3.0T;dS Small Extremity 16Ch 1.5T;dS Small Extremity 16Ch 3.0T（K262294）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **ecg-analysis-software-aitialvsd-k254302** — ECG Analysis Software (AiTiALVSD)（K254302）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **electric-nasal-aspirator-bc027-bc030-k260473** — Electric nasal aspirator (BC027, BC030, BC033, BC035, BC035B)（K260473）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **electric-wheelchair-xw-ly007-k261164** — Electric wheelchair (XW-LY007 )（K261164）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **eleos-nanocept-technology-limb-salvage-k253066** — ELEOS with NanoCept® Technology Limb Salvage System（K253066）：已访问官方候选页 https://onkossurgical.com/onkos-surgical-announces-500th-nanocept-case-utilizing-eleos-limb-salvage-system/（Onkos Surgical® Announces 500th NanoCept® Case Utilizing ELEOS™ Limb Salvage Sys），页面图片未出现与具体型号明确匹配的产品图（仅 logo、图示、人物场景或其他内容）。
- **evolution-am-biofoam-tibial-k253728** — EVOLUTION® AM BIOFOAM® Tibial System（K253728）：已访问官方候选页 https://www.microport.com.cn/products/newpath/newpath17495402506485/500.html（膝关节系统-微创｜微创医疗器械-微创高端医疗器械集团），页面图片未出现与具体型号明确匹配的产品图（仅 logo、图示、人物场景或其他内容）。
- **eye-recovery-pro-ph-e03-k261602** — Eye Recovery Pro (PH-e03)（K261602）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **facial-beauty-facial-mask-led-k260767** — Facial Beauty Device (Facial Mask LED Beauty Device A-901; Facial LED & EMS Beauty Device A-902; Facial Mask LED & EMS Beauty Device A-907)（K260767）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **fama-male-latex-condoms-aqueous-k262108** — FAMA Male Latex Condoms  Aqueous Lubricant (Ultra-thin);FAMA Male Latex Condoms  Aqueous Lubricant (Plain);FAMA Male Latex Condoms  Aqueous Lubricant (Ribbed);FAMA Male Latex Condoms  Aqueous Lubricant (Dotted);FAMA Male Latex Condoms  Aqueous Lubricant (Non-regular Shaped);MO Male Latex Condoms  Aqueous Lubricant (Ultra-thin);MO Male Latex Condoms  Aqueous Lubricant (Plain);MO Male Latex Condoms  Aqueous Lubricant (Ribbed);MO Male Latex Condoms  Aqueous Lubricant (Dotted);MO（K262108）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **fct-istream-phase-2-k253836** — FCT iStream Phase 2（K253836）：已访问官方候选页 https://healthcaresolutions-us.fujifilm.com/wp-content/uploads/2024/10/Fujifilm-FCT-iStream-Brochure_DOC-0061253-A.pdf（），页面未加载到可用型号匹配产品图（可能为 PDF/404/脚本未渲染/无产品图）。
- **flexitouch-plus-advanced-pneumatic-compressi-k253555** — Flexitouch® Plus Advanced Pneumatic Compression System（K253555）：已访问官方候选页 https://tactilemedical.com/wp-content/uploads/2025/11/Flexitouch-Plus-How-it-Works-Brochure-for-Head-and-Neck-Treatment_701934-001-Rev-C.pdf（），页面未加载到可用型号匹配产品图（可能为 PDF/404/脚本未渲染/无产品图）。
- **freedom-total-knee-e-poly-k261563** — Freedom Total Knee System (E-Poly Tibial Liners)（K261563）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **fule-vertebroplasty-balloon-catheter-k260203** — Fule Vertebroplasty Balloon Catheter（K260203）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **genesisx-rmn-k262744** — GenesisX RMN（K262744）：检索到官方候选 URL，但本轮未完成浏览器逐图核验；按规则不作为官方图引用。
- **geniant-cranial-navigated-neurosurgical-posi-k253856** — Geniant Cranial (Navigated Neurosurgical Positioning Robot)（K253856）：已访问官方候选页 https://geniant.kohyoung.com/geniant-cranial/（Robotic Guidance Platform | Stereotactic Accuracy），页面图片未出现与具体型号明确匹配的产品图（仅 logo、图示、人物场景或其他内容）。
- **grappler-suture-anchor-k262047** — Grappler Suture Anchor System（K262047）：已访问官方候选页 http://paragon28.com/app/uploads/2024/03/GSAA-01-Rev-A_Grappler-Suture-Anchor-System-Brochure-1.pdf（），页面未加载到可用型号匹配产品图（可能为 PDF/404/脚本未渲染/无产品图）。
- **hand-held-dental-x-ray-k260795** — Hand-held Dental X-ray System (HyperLight-M)（K260795）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **harmony-referral-harmony-oct-viewer-k253893** — Harmony Referral System with Harmony OCT Viewer (Octave)（K253893）：已访问官方候选页 https://topconhealthcare.eu/uploads/media/61eeb9b5e0101/user-quick-guide-harmony-referral-system-3-6-0-man00014en-rev-1-0.pdf（），页面未加载到可用型号匹配产品图（可能为 PDF/404/脚本未渲染/无产品图）。
- **heartfocus-k260780** — HeartFocus（K260780）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **histosonics-planning-tool-k252947** — HistoSonics® Planning Tool（K252947）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **horizon-8af-integrated-oxy-module-k261438** — HORIZON 8AF (Integrated OXY MODULE 8AF and Horizon CVR) (US5305)（K261438）：已访问官方候选页 https://www.eurosets.com/en/product/horizon/（www.eurosets.com），页面未加载到可用型号匹配产品图（可能为 PDF/404/脚本未渲染/无产品图）。
- **hoya-illumina-sorafilcon-a-daily-k261812** — HOYA Illumina (sorafilcon A) Daily Disposable Soft Contact Lens; HOYA Illumina (sorafilcon A) Toric Daily Disposable Soft Contact Lens; HOYA Illumina (sorafilcon A) Multifocal Daily Disposable Soft Contact Lens（K261812）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **ilet-dosing-decision-software-k262763** — iLet Dosing Decision Software（K262763）：已访问官方候选页 https://betabionics.com/wp-content/uploads/LA000110_F_iLet-Bionic-Pancreas-System-User-Guide.pdf（404 Not Found），页面未加载到可用型号匹配产品图（可能为 PDF/404/脚本未渲染/无产品图）。
- **inqwire-amplatz-guide-wire-k254137** — InQwire Amplatz Guide Wire（K254137）：已访问官方候选页 https://www.merit.com/wp-content/uploads/2023/11/InQwireAmplatz-SSCP0125_003.pdf（），页面未加载到可用型号匹配产品图（可能为 PDF/404/脚本未渲染/无产品图）。
- **instant-view-hcg-combo-ii-k262299** — Instant-View® hCG Combo II Cassette Test（K262299）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **intense-pulsed-light-therapy-k261204** — Intense Pulsed Light Therapy Device（K261204）：已访问官方候选页 https://www.lefisepilation.com/contact-us/（Contact Us - LEFIS），页面图片未出现与具体型号明确匹配的产品图（仅 logo、图示、人物场景或其他内容）。
- **kentrospine-viktr-mis-pedicle-screw-k252139** — Kentrospine Viktr-MIS® Pedicle screw system（K252139）：已访问官方候选页 https://rivarpmedical.com/ifu/IFU%20-%20MIS%2002.pdf（rivarpmedical.com），页面未加载到可用型号匹配产品图（可能为 PDF/404/脚本未渲染/无产品图）。
- **lancet-k262211** — Lancet（K262211）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **lancing-k262135** — Lancing device（K262135）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **laport-k252985** — Laport（K252985）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **led-light-therapy-masks-led-k261370** — LED Light Therapy Masks (LED Face Mask Pulse (FAC06NA))（K261370）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **led-therapy-qlxy-01-k261673** — LED Therapy Device (QLXY-01)（K261673）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **lipipor-nlf1a-infusion-filter-lipipor-k261403** — Lipipor NLF1A Infusion Filter, Lipipor NLF2A & NLF2NTA Infusion Filters, Lipipor TNA2A Infusion Filter（K261403）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **lixi-lxosfm1-k253662** — LIXI (LXOSFM1)（K253662）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **luja-soft-k262045** — Luja Soft（K262045）：已访问官方候选页 https://www.coloplast.dk/Global/Denmark/Kontinens/Luja%20Male_datablad_2023_FINAL.pdf（），页面未加载到可用型号匹配产品图（可能为 PDF/404/脚本未渲染/无产品图）。
- **lungflow-airway-catheter-k254037** — LungFlow Airway Catheter（K254037）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **luofucon-wound-matrix-k254256** — LUOFUCON® Wound Matrix（K254256）：已访问官方候选页 https://en.foryoumedical.com/Products_xx04/22.html（Wound Matrix-FORYOU - LUOFUCON|DIMES），页面图片未出现与具体型号明确匹配的产品图（仅 logo、图示、人物场景或其他内容）。
- **maverix-cryo-biopsy-pro-mcb-k262420** — Maverix Cryo Biopsy Pro (MCB Pro) (MCBP-1000); Maverix Cryo Cartridge (CC-1000)（K262420）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **mayumi-thrombectomy-k254035** — Mayumi Thrombectomy System（K254035）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **megalodon-dynamic-compression-k261121** — Megalodon Dynamic Compression System（K261121）：已访问官方候选页 https://paragon28.com/app/uploads/2020/01/P72-IFU-0001-REV-A.pdf（），页面未加载到可用型号匹配产品图（可能为 PDF/404/脚本未渲染/无产品图）。
- **meticuly-patient-specific-cmf-solution-k253206** — METICULY Patient-specific CMF solution（K253206）：检索到制造商官方 PDF 候选，但未能在其中提取到与具体型号明确匹配的可用产品图。
- **microlife-digital-peak-flow-meter-k253180** — Microlife Digital Peak Flow Meter, Model PF200B (PF200B)（K253180）：检索到制造商官方 PDF 候选，但未能在其中提取到与具体型号明确匹配的可用产品图。
- **millipede-k262399** — Millipede System（K262399）：检索到制造商官方 PDF 候选，但未能在其中提取到与具体型号明确匹配的可用产品图。
- **mistral-air-warming-k261437** — Mistral-Air® Warming System（K261437）：已访问官方候选页 https://www.tsc-life.com/content/uploads/2025/02/INT-R778-EN-7-1124-MA1200-QC-xx-Mistral-Air-User-Manual-English.pdf（），页面未加载到可用型号匹配产品图（可能为 PDF/404/脚本未渲染/无产品图）。
- **mowana-auto-duo-k261266** — MOWANA Auto Duo（K261266）：已访问官方候选页 https://pentamaster.listedcompany.com/misc/Investor_Presentation_Material_MAR2025_FINAL.pdf（），页面未加载到可用型号匹配产品图（可能为 PDF/404/脚本未渲染/无产品图）。
- **mpa-max-adhesive-k262252** — MPa Max adhesive（K262252）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **mucover-proposed-name-oral-wound-k253816** — MuCover (proposed name) Oral Wound Dressing（K253816）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **multifunctional-wheelchair-yj-059-k261919** — Multifunctional wheelchair (YJ-059)（K261919）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **multiple-therapy-aesthetic-treatment-bhs-k243223** — Multiple therapy aesthetic treatment device (BHS 202 UNYQUE)（K243223）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **myablation-guide-vc10a-k253264** — myAblation Guide (VC10A)（K253264）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **natural-cycles-k253694** — Natural Cycles（K253694）：已访问官方候选页 https://www.naturalcycles.com/ca/devices/garmin（Natural Cycles° x Garmin），页面图片未出现与具体型号明确匹配的产品图（仅 logo、图示、人物场景或其他内容）。
- **northstar-mapping-map01-or-map01-k261119** — NorthStar Mapping System (MAP01 or MAP01-01)（K261119）：已访问官方候选页 https://imricor.com/wp-content/uploads/2026/06/300233-Rev-A-IFU-Advantage-MR-Greek-PRINT.pdf（），页面未加载到可用型号匹配产品图（可能为 PDF/404/脚本未渲染/无产品图）。
- **noveos-specific-ige-sige-capture-k261027** — NOVEOS Specific IgE (sIgE); Capture Reagent F014, Soybean (Glycine max); Capture Reagent F017, Hazelnut (Corylus avellana); Capture Reagent F352, Ara h 8 PR-10, Peanut; Capture Reagent F423, Ara h 2, Peanut; Capture Reagent F447, Ara h 6, Peanut（K261027）：已访问官方候选页 https://www.hycorbiomedical.com/_files/ugd/389fc3_9db30cc6a796479f8450180ea96d7833.pdf（），页面未加载到可用型号匹配产品图（可能为 PDF/404/脚本未渲染/无产品图）。
- **omni-directional-multi-unit-abutment-k254145** — Omni-Directional Multi-Unit Abutment System (Trade Name: Omnibut)（K254145）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **otocompanion-version-1-0-k261725** — OtoCompanion (Version 1.0)（K261725）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **peak-flow-meter-pf-10-k252802** — Peak Flow Meter (PF-10(BR-PEF231))（K252802）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **pegavision-toufilcon-b-daily-disposable-k261299** — Pegavision (Toufilcon B) Daily Disposable Soft (Hydrophilic) Contact Lenses; Pegavision (Toufilcon B) Soft (Hydrophilic) Contact Lenses（K261299）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **pen-needle-ordinary-type-i-k262427** — Pen Needle (Ordinary Type I, Safety Type IIA, Safety Type IIB, Safety Type IIIA, Safety Type IIIB, Safety Type IV, Safety Type V, Ordinary Type VIA, Ordinary Type VIB, Ordinary Type VIC, Safety Type VII, Ordinary Type IB, Safety type VIII, Safety Type IX, Safety Type X, Ordinary Type XI, Safety Type XII)（K262427）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **permatage-flowable-settable-hemostatic-bone-k261439** — Permatage Flowable, Settable Hemostatic Bone Paste（K261439）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **picoremax-picoremax-k254199** — PicoreMax (PicoreMax)（K254199）：已访问官方候选页 https://www.bluecorecompany.com/（403 Forbidden），页面未加载到可用型号匹配产品图（可能为 PDF/404/脚本未渲染/无产品图）。
- **pinkslip-water-based-personal-lubricant-k261177** — PINKSLIP Water-Based Personal Lubricant and Moisturizer（K261177）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **powder-free-blue-nitrile-examination-k260703** — Powder Free Blue Nitrile Examination Glove - Tested for Use with Chemotherapy Drugs and Fentanyl;Powder Free Black Nitrile Examination Glove - Tested for Use with Chemotherapy Drugs and Fentanyl（K260703）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **powder-free-nitrile-examination-gloves-k261793** — Powder-free Nitrile Examination Gloves Tested for Use With Chemotherapy Drugs and Fentanyl Citrate (Blue and Black Color)（K261793）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **power-mobility-scooter-ma03-k262213** — Power Mobility Scooter (MA03)（K262213）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **precice-max-precice-ankle-salvage-k261651** — Precice Max System and Precice Ankle Salvage System（K261651）：检索到制造商官方 PDF 候选，但未能在其中提取到与具体型号明确匹配的可用产品图。
- **profoject-safety-needle-profoject-syringe-k260514** — Profoject Safety Needle; Profoject Syringe with Safety Needle; Profoject Low Dead Space Syringe with Safety Needle（K260514）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **prorib-fixation-k261892** — ProRib Fixation System（K261892）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **radical-064-reperfusion-catheter-radical-k261089** — Radical 064 Reperfusion Catheter; Radical 076 Reperfusion Catheter; Radical Aspiration Tubing Kit（K261089）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **radoncai-k253050** — RadOncAI（K253050）：已访问官方候选页 https://www.informai.com/post/informai-announces-commercial-launch-of-radoncai-at-rsna-2026（InformAI Announces Commercial Launch of RadOncAI at RSNA 2026），页面图片未出现与具体型号明确匹配的产品图（仅 logo、图示、人物场景或其他内容）。
- **remedy-poly-plus-snap-fit-k262290** — REMEDY POLY+PLUS SNAP FIT Acetabular Cup（K262290）：已访问官方候选页 https://osteoremedies.com/wp-content/uploads/2026/07/OST011_REMEDY-POLYPLUS-ACT-Cup_Surgeon-IFU_3-24-26_V2_Easy-Read-copy.pdf（），页面未加载到可用型号匹配产品图（可能为 PDF/404/脚本未渲染/无产品图）。
- **reusable-smartpeg-k261987** — Reusable SmartPeg（K261987）：已访问官方候选页 https://www.osstell.com/app/uploads/SmartPegs-Online-PDF_20594-AEN_00.pdf（），页面未加载到可用型号匹配产品图（可能为 PDF/404/脚本未渲染/无产品图）。
- **revision-2-k251417** — ReVISION 2（K251417）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **rezum-k262460** — Rezum System（K262460）：已访问官方候选页 https://www.bostonscientific.com/en-US/products/lithotripsy/rezum-water-vapor-therapy/rezum-procedure.html（Rezūm™ Water Vapor Therapy - Procedure - Boston Scientific），页面图片未出现与具体型号明确匹配的产品图（仅 logo、图示、人物场景或其他内容）。
- **rx-1-sleep-k253148** — RX-1 Sleep（K253148）：检索到制造商官方 PDF 候选，但未能在其中提取到与具体型号明确匹配的可用产品图。
- **seismiq-intravascular-lithotripsy-k260246** — SEISMIQ Intravascular Lithotripsy System（K260246）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **septalign-spln001-k260620** — SeptAlign (SPLN001)（K260620）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **sequential-circulator-sc-4004-dl-k261807** — Sequential Circulator (SC-4004-DL, SC-4008-DL)（K261807）：已访问官方候选页 http://compressionmsc.com/wp-content/uploads/2024/05/L-287-SC-4004-DL-SC-4008-DL-IFU-2-Rev-F-04-21-2023.docx.pdf（），页面未加载到可用型号匹配产品图（可能为 PDF/404/脚本未渲染/无产品图）。
- **sine-monitoring-parkinson-s-disease-k253055** — Sine Monitoring Parkinsons Disease Tremor Dyskinesia Apple Watch (SMPDTDAW)（K253055）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **single-use-video-flexible-ureterorenoscope-k262488** — Single-Use Video Flexible Ureterorenoscope (RP-U-C06R9, RP-U-C06R3, RP-U-C06S9, RP-U-C06S3)（K262488）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **sk-knee-k253961** — SK Knee System（K253961）：检索到制造商官方 PDF 候选，但未能在其中提取到与具体型号明确匹配的可用产品图。
- **smartspectra-vital-signs-monitor-1-k254169** — SmartSpectra Vital Signs Monitor 1.0（K254169）：已访问官方候选页 https://presagetech.com/?trk=public_post-text（Presage: Vital signs. Any camera.），页面图片未出现与具体型号明确匹配的产品图（仅 logo、图示、人物场景或其他内容）。
- **sofjec-single-use-needle-sofjec-k253112** — Sofjec (Single use Needle); Sofjec (Single use Syringe with or without Needle); Sofjec (Membrane Filter Syringe)（K253112）：已访问官方候选页 https://hlb-ls.com/mobile/business/medical_equipment/（HLB 생명과학），页面未加载到可用型号匹配产品图（可能为 PDF/404/脚本未渲染/无产品图）。
- **spectrum-2-k254129** — Spectrum-2（K254129）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **spinalogic-bone-growth-stimulator-k262721** — Spinalogic Bone Growth Stimulator（K262721）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **statseal-disc-k254073** — StatSeal Disc（K254073）：已访问官方候选页 https://www.merit.com/solutions/statseal-hemostatic-sealant-for-insertion-site-care/（StatSeal™ Hemostatic Sealant for Insertion-Site Care | Merit Medical），页面图片未出现与具体型号明确匹配的产品图（仅 logo、图示、人物场景或其他内容）。
- **stedi-scan-k253840** — STEDI Scan Device（K253840）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **sterile-latex-powder-free-surgical-k253060** — Sterile Latex Powder Free Surgical Gloves（K253060）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **stimelmd-ssmd-k260142** — StimelMD (SSMD) system（K260142）：已访问官方候选页 https://motioninformatics.ai/spatial-stimelmd/（Spatial StimelMD - Motion Informatics），页面图片未出现与具体型号明确匹配的产品图（仅 logo、图示、人物场景或其他内容）。
- **surgimage-sim-1000h-fluorescence-imaging-k253181** — SURGIMAGE SIM 1000H Fluorescence Imaging Platform（K253181）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **symmetrix-l-spinal-k261020** — Symmetrix L Spinal System（K261020）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **syneris-pacs-v-1-0-k261874** — Syneris PACS v.1.0.1.0（K261874）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **syngo-carbon-space-va4-k263048** — Syngo Carbon Space (VA4)（K263048）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **taurus-posterior-occipital-cervico-thoracic-k253195** — TAURUS Posterior Occipital-Cervico-Thoracic Spinal Systems（K253195）：已访问官方候选页 https://www.decansmd.com/news.aspx?t=9&page=35（公司新闻），页面图片未出现与具体型号明确匹配的产品图（仅 logo、图示、人物场景或其他内容）。
- **thermeo-i-msi-k260031** — THERMEO® I MSI（K260031）：已访问官方候选页 https://www.pro3dure.com/en/products/dental/polymers/traditional-production/thermeo?p=1（THERMEO®），页面图片未出现与具体型号明确匹配的产品图（仅 logo、图示、人物场景或其他内容）。
- **thinksono-guidance-k260338** — ThinkSono Guidance（K260338）：已访问官方候选页 https://thinksono.com/contact（ThinkSono | Buy ThinkSono Guidance），页面图片未出现与具体型号明确匹配的产品图（仅 logo、图示、人物场景或其他内容）。
- **tissue-approximation-k261484** — Tissue Approximation System（K261484）：已访问官方候选页 http://t-tas.info/corner448596/index.html（TECHNOLOGY| T-TAS），页面图片未出现与具体型号明确匹配的产品图（仅 logo、图示、人物场景或其他内容）。
- **tmini-miniature-robotic-k261024** — TMINI Miniature Robotic System（K261024）：已访问官方候选页 https://thinksurgical.com/wp-content/uploads/2026/06/TMINI-System-Brochure.pdf（），页面未加载到可用型号匹配产品图（可能为 PDF/404/脚本未渲染/无产品图）。
- **tontarra-punches-rongeurs-k260446** — Tontarra Punches and Rongeurs（K260446）：已访问官方候选页 https://tontarra.de/en/products/e-catalogues/（E-Catalogues - Tontarra），页面未加载到可用型号匹配产品图（可能为 PDF/404/脚本未渲染/无产品图）。
- **traumaguard-intra-abdominal-pressure-sensing-k260756** — TraumaGuard Intra-Abdominal Pressure-Sensing System (000-0221)（K260756）：已访问官方候选页 https://sentinelmedtech.com/wp-content/uploads/2024/04/SentinelMedTech-MRI-Specs.pdf（），页面未加载到可用型号匹配产品图（可能为 PDF/404/脚本未渲染/无产品图）。
- **tritanium-c-anterior-cervical-cage-k262061** — Tritanium® C Anterior Cervical Cage; Tritanium® PL Cage; Tritanium® TL Curved Posterior Lumbar Cage; Aero® -C Cervical Cage System; AVS® Anchor-C Cervical Cage System; AVS® TL PEEK Spacer; AVS® PL PEEK Spacers; AVS® Navigator PEEK Spacer; AVS® AS PEEK Spacer; Monterey AL Interbody System; Aleutian IBF System; Cascadia Interbody System; Chesapeake Stabilization System; Sahara Stabilization System; SANTORINI Corpectomy Cage System; MOJAVE Interbody System; VLIFT VERTEBRAL BODY REPLACEM（K262061）：已访问官方候选页 https://www.stryker.com/ie/en/spine/products/tritanium-c/index-emea.html（404 | Stryker），页面图片未出现与具体型号明确匹配的产品图（仅 logo、图示、人物场景或其他内容）。
- **trulift-expandable-k261430** — TruLift Expandable System（K261430）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **unidrive-siii-hopkins-telescope-0o-k254252** — UNIDRIVE SIII System; HOPKINS Telescope 0º (26205AMA) Operating Sheath (26205CD) Obturator (26205OC) Shaver Blade (26205SA) Shaver Blade (26205SB) Shaver Blade (091133-01/-10) Shaver Blade (091134-01/-10)（K254252）：已访问官方候选页 https://www.karlstorz.com/cps/rde/xbcr/karlstorz_assets/ASSETS/3241156.pdf（），页面未加载到可用型号匹配产品图（可能为 PDF/404/脚本未渲染/无产品图）。
- **vashe-plus-antimicrobial-solution-k253665** — Vashe Plus Antimicrobial Solution（K253665）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **velmeni-dentists-v4d-endo-perio-k252953** — Velmeni for Dentists (V4D)  Endo-Perio（K252953）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **verafeye-imaging-catheter-vf-vic-k261849** — VERAFEYE Imaging Catheter (VF-VIC-002)（K261849）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **visby-medical-flu-covid-19-k253971** — Visby Medical Flu and COVID-19 Test（K253971）：已访问官方候选页 https://www.visbymedical.com/assets/respiratory-health-test/Visby-Medical-Respiratory-Health-Test-New-Customer-Implementation.pdf（），页面未加载到可用型号匹配产品图（可能为 PDF/404/脚本未渲染/无产品图）。
- **vitek-reveal-gn-ast-assay-k260160** — VITEK REVEAL GN AST Assay and VITEK REVEAL AST System（K260160）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **watchpat-sw-k254042** — WatchPAT SW（K254042）：已访问官方候选页 https://www.itamar-medical.com/wp-content/uploads/2026/12/OM2197454-Rev2-zzzPAT-OM-Clean.pdf（），页面未加载到可用型号匹配产品图（可能为 PDF/404/脚本未渲染/无产品图）。
- **wearable-breast-pump-s32a-k261199** — Wearable Breast Pump (Model S32A)（K261199）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。
- **zoom-4s-catheter-k261176** — Zoom 4S Catheter（K261176）：已访问官方候选页 https://imperativecare.com/wp-content/uploads/2026/09/LBL002101-01.B-Zoom-4S-Access-IFU.pdf（），页面未加载到可用型号匹配产品图（可能为 PDF/404/脚本未渲染/无产品图）。
- **zsalign-cervical-interbody-k261451** — ZSAlign Cervical Interbody System（K261451）：公开检索未发现制造商官网/官方页面中与该具体型号明确匹配的产品图；结果主要来自 FDA/第三方数据库/经销或新闻来源，未用它们替代官方图。

## 5. 接入说明（lead / 页面代码）

1. 页面读取 `docs/flagship-fleet/<slug>/media-index.json`；仅当 `status` 为 `official_image_found` 或 `regulatory_image_found` 时，加载 `images[]` 中文件（相对该档案目录的 `assets/...` 路径）。
2. `needs_review` 暂不进入生产页面主图；交 Founder 复核后再决定是否升级。
3. `no_official_image` 继续使用现有 SVG 档案封面，页面文案保持“官方产品图待补”，不得称为官方产品照。
4. 图片渲染 alt 使用 `alt_zh`，图注使用 `caption_zh`，并保留 `source_page` 外链；Aperio 等 C 级图须标注“FDA 510(k) Summary 第 X 页 Device Photo”。
5. 本报告只说明资产已写入仓库；生产页面接入后需复验生产 URL 返回 HTTP 200 且浏览器实际渲染成功，才能报告“已上线”。

## 6. 提交与验证

- 分支：`feat/flagship-fleet-media-200`；未直接推送 main。
- PR：https://github.com/ChazY11/medradar/pull/2234
- 资产校验：所有 manifest 中文件存在、维度/字节数/SHA256 可在生成脚本中复算。
