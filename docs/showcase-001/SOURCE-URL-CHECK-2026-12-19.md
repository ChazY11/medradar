# SHOWCASE-001 · 来源 URL 可达性检查（2026-12-19）

范围：36 份 library 报告中，未在正文 HTML href 中直链的 **169 个唯一 URL**（manifest 中所有来源共 920 条，其中 174 条未直链、去重后 169 个 URL）。
方法：HTTP HEAD（跟随重定向，10 秒超时；对 400/405/501 回退 GET Range bytes=0-0）；UA 为普通浏览器字符串。**不是全文/内容核验**；403/429/网络错误可能是站点策略/限流，不能直接断言链接失效；404 已用 GET 复核了 5 个典型例子，确认返回 404 HTML。

## 汇总
- 总 URL：169；2xx/3xx：90；非 2xx/3xx：79
- 状态分布：{"200":68,"203":22,"403":34,"404":35,"429":2,"ERR":8}

## 非 2xx/3xx 清单（下一轮修复/复核清单）
| 报告 | source_id | HTTP | URL |
|---|---|---:|---|
| A02 | A02-S16 | ERR | https://patents.google.com/patent/US6650917B1/en |
| A02 | A02-S21 | 429 | https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?db=pubmed&term=pulse%20oximetry%20skin%20pigmentation%20accuracy%20oxygen%20saturation&retmode=json |
| A03 | A03-S10 | ERR | https://patents.google.com/patent/US8752544B2/en |
| A04 | A04-S10 | ERR | https://patents.google.com/patent/US6770028B1/en |
| A04 | A04-S14 | 404 | https://www.masimo.de/siteassets/de/documents/pdf/plm-14192b-brochure-radius-vsm-german.pdf |
| A05 | A05-S13 | 403 | https://www.nice.org.uk/advice/mib49/resources/earlysense-for-heart-and-respiratory-monitoring-and-predicting-patient-deterioration-pdf-63499174459333 |
| A05 | A05-S14 | ERR | https://www.hillrom.com/en/products/contact-free-continuous-monitoring/ |
| A06 | A06-S08 | ERR | https://patents.google.com/patent/US12246187B2/en |
| A06 | A06-S09 | ERR | https://patents.google.com/patent/US10912709B2/en |
| B04 | B04-S38 | 404 | https://www.mdpi.com/2308-3425/9/4/94/pdf |
| B04 | B04-S40 | 404 | https://api.fda.gov/device/recall.json?search=product_description:%22PulseSelect%22&limit=100 |
| B05 | B05-S04 | 404 | https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfpma/pma.cfm?id=P140031S141 |
| B06 | B06-S02 | 404 | https://www.accessdata.fda.gov/cdrh_docs/pdf10/P100009c.pdf |
| B06 | B06-S41 | 403 | https://www.jacc.org/doi/10.1016/j.jcin.2020.10.033 |
| B07 | B07-S03 | 404 | https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfpma/pma_pas.cfm?sb=dtnd&s=t&d=U2VhcmNo |
| B08 | B08-S42 | 403 | https://www.ahajournals.org/doi/10.1161/circulationaha.117.028479 |
| B09 | B09-S41 | 403 | https://www.jacc.org/doi/10.1016/j.jacasi.2025.01.009 |
| B09 | B09-S43 | 403 | https://recalls-rappels.canada.ca/en/alert-recall/dragonfly-opstar-imaging-catheter |
| B09 | B09-S44 | 403 | https://www.aha.org/news/headline/2022-05-26-fda-announces-recall-abbott-imaging-catheter |
| B10 | B10-S37 | 403 | https://www.sciencedirect.com/science/article/pii/S0828282X24003123 |
| B10 | B10-S38 | 403 | https://www.jacc.org/doi/10.1016/j.jcin.2024.11.012 |
| B10 | B10-S39 | 403 | https://www.medscape.com/viewarticle/952671 |
| B10 | B10-S45 | 403 | https://www.jacc.org/doi/10.1016/j.jcin.2024.05.005 |
| B10 | B10-S47 | 403 | https://www.jacc.org/doi/10.1016/j.jcin.2024.08.020 |
| D01 | D01-S09 | 403 | https://investor.gehealthcare.com/news-releases/news-release-details/ge-healthcare-unveils-enhanced-voluson-expert-series-womens |
| D02 | D02-S04 | 404 | https://www.accessdata.fda.gov/cdrh_docs/pdf23/K232381.pdf |
| D02 | D02-S07 | 404 | https://www.accessdata.fda.gov/cdrh_docs/pdf26/K260398.pdf |
| D03 | D03-S06 | 404 | https://www.accessdata.fda.gov/cdrh_docs/pdf21/K213709.pdf |
| D03 | D03-S14 | 403 | https://radiologybusiness.com/topics/medical-imaging/magnetic-resonance-imaging-mri/ge-healthcares-new-signatm-petmr-pending-510k |
| D04 | D04-S12 | 403 | https://investor.gehealthcare.com/news-releases/news-release-details/ge-healthcares-photonova-spectra-photon-counting-ct-receives-fda |
| D04 | D04-S14 | 403 | https://www.sec.gov/Archives/edgar/data/1932393/000193239326000007/gehc-20251231.htm |
| D05 | D05-S03 | 404 | https://www.accessdata.fda.gov/cdrh_docs/pdf22/K220068.pdf |
| D06 | D06-S02 | 404 | https://www.accessdata.fda.gov/cdrh_docs/pdf8/P080003B.pdf |
| D07 | D07-S03 | 404 | https://www.accessdata.fda.gov/cdrh_docs/pdf17/K170316.pdf |
| D09 | D09-S02 | 404 | https://www.fda.gov/medical-devices/artificial-intelligence-enabled-medical-devices/list-artificial-intelligence-enabled-medical-devices |
| D09 | D09-S03 | 404 | https://www.fda.gov/medical-devices/premarket-submissions-selecting-and-preparing-correct-submission/predetermined-change-control-plans |
| D09 | D09-S08 | 404 | https://www.accessdata.fda.gov/cdrh_docs/pdf25/K253560.pdf |
| D10 | D10-S05 | 404 | https://www.accessdata.fda.gov/cdrh_docs/pdf16/P160045S029B.pdf |
| D10 | D10-S06 | 404 | https://www.accessdata.fda.gov/cdrh_docs/pdf16/P160045S046B.pdf |
| E01 | E01-S03 | 404 | https://abbott.mediaroom.com/2023-02-08-Abbott-to-Acquire-Cardiovascular-Systems-Inc |
| E01 | E01-S06 | 429 | https://investors.stryker.com/press-releases/news-details/2025/Stryker-announces-definitive-agreement-to-acquire-Inari-Medical-Inc.-providing-entry-into-high-growth-peripheral-vascular-segment/default.aspx |
| E01 | E01-S18 | 403 | https://www.sec.gov/Archives/edgar/data/1800/0001628280-26-010185-index.html |
| E01 | E01-S19 | 403 | https://www.sec.gov/Archives/edgar/data/310764/0000310764-26-000010-index.html |
| E01 | E01-S20 | 403 | https://www.sec.gov/Archives/edgar/data/885725/0000885725-26-000010-index.html |
| E01 | E01-S23 | 403 | https://www.investopedia.com/danaher-buys-abcam-to-expand-its-product-offerings-7866818 |
| E02 | E02-S20 | 404 | https://www.accessdata.fda.gov/SCRIPTS/cdrh/devicesatfda/index.cfm?db=pmn&id=K233655 |
| E02 | E02-S21 | 404 | https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfPMN/pmn.cfm?ID=K233861 |
| E02 | E02-S22 | 404 | https://abbott.mediaroom.com/2022-05-31-Abbotts-FreeStyle-Libre-R-3-Receives-U-S-FDA-Clearance-Features-Worlds-Smallest |
| E02 | E02-S24 | 404 | https://www.morningstar.com/news/business-wire/20250410304660/dexcom-g7-15-day-receives-fda-clearance-the-longest-lasting-wearable-and-most-accurate-cgm-system |
| E03 | E03-S06 | 404 | https://news.bostonscientific.com/2025-01-08-Boston-Scientific-Announces-Agreement-to-Acquire-Bolt-Medical |
| E03 | E03-S10 | 404 | https://news.bostonscientific.com/2024-11-15-Boston-Scientific-Closes-Acquisition-of-Axonics-Inc |
| E03 | E03-S11 | 404 | https://news.bostonscientific.com/2024-06-18-Boston-Scientific-Announces-Agreement-to-Acquire-Silk-Road-Medical |
| E03 | E03-S12 | 404 | https://news.bostonscientific.com/2025-10-17-Boston-Scientific-Announces-Agreement-to-Acquire-Nalu-Medical |
| E03 | E03-S17 | 404 | https://www.morningstar.com/news/pr-newswire/20250723ne35649/boston-scientific-announces-results-for-second-quarter-2025 |
| E03 | E03-S18 | 404 | https://news.bostonscientific.com/2024-11-04-Boston-Scientific-Announces-Agreement-to-Acquire-Cortex |
| E03 | E03-S21 | 404 | https://news.bostonscientific.com/2023-09-19-Boston-Scientific-Announces-Agreement-to-Acquire-Relievant-Medsystems-Inc |
| E03 | E03-S22 | ERR | https://www.nasdaq.com/articles/ma-strategy-strengthens-boston-scientifics-growth-prospects |
| E05 | E05-S02 | 403 | https://investor.gehealthcare.com/static-files/9fa0239c-d0eb-484d-a632-7b8410b38b3a |
| E05 | E05-S06 | 403 | https://investor.gehealthcare.com/news-releases/news-release-details/ge-healthcare-acquire-intelerad-advancing-cloud-enabled |
| E05 | E05-S23 | 403 | https://investor.gehealthcare.com/static-files/5baf90ea-64d0-4ec1-ba22-505912df8e07 |
| E05 | E05-S24 | 403 | https://investor.gehealthcare.com/news-releases/news-release-details/ge-healthcare-reports-third-quarter-2025-financial-results |
| E06 | E06-S03 | 403 | https://www.sec.gov/Archives/edgar/data/10795/000162828026070511/ex9919302026.htm |
| E06 | E06-S12 | 404 | https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfRES/res.cfm?id=216847 |
| E06 | E06-S20 | 403 | https://www.bd.com/en-us/products-and-solutions/products/product-families/hypak-for-biotech-glass-prefillable-syringe |
| E07 | E07-S02 | 404 | https://www.fda.gov/media/190779/download |
| E07 | E07-S11 | 403 | https://investor.gehealthcare.com/news-releases/news-release-details/ge-healthcare-completes-intelerad-acquisition-accelerating-shift |
| E07 | E07-S14 | 404 | https://news.medtronic.com/2021-05-27-Compatibility-of-UNiD-Rods-with-Medtronic-Spinal-Systems-Enables-the-Integration-of-AI-Driven-Surgical-Planning |
| E07 | E07-S18 | 403 | https://www.jnjmedtech.com/en-US/products/digital/polyphonic-digital-ecosystem/overview/ |
| E07 | E07-S23 | 403 | https://www.fiercebiotech.com/medtech/boston-scientific-bolsters-pulsed-field-ablation-business-cortex-buy |
| E07 | E07-S28 | 403 | https://www.sec.gov/Archives/edgar/data/1035267/000103526726000025/a2025_annualreportxv4.pdf |
| E09 | E09-S02 | 404 | https://www.accessdata.fda.gov/cdrh_docs/pdf23/P230030B.pdf |
| E09 | E09-S08 | 403 | https://www.nejm.org/doi/full/10.1056/NEJMoa2608571 |
| E09 | E09-S15 | 403 | https://www.novartis.com/us-en/news/media-releases/psmaddition-data-show-novartis-pluvictotm-delays-progression-end-stage-prostate-cancer |
| E09 | E09-S18 | 404 | https://news.medtronic.com/2026-11-30-Medtronic-announces-FDA-approval-for-Symplicity-Spyral-TM- |
| E09 | E09-S25 | ERR | https://www.businesswire.com/news/home/20240930983760/en/Synchron-Announces-Positive-Results-from-US-COMMAND-Trial-for-Permanent-Brain-Computer-Interface-Implant |
| E10 | E10-S04 | 404 | https://www.stryker.com/us/en/smart-care/news/building-a-connected-smart-hospital.html |
| E10 | E10-S12 | 403 | https://www.sec.gov/Archives/edgar/data/310764/000031076426000061/syk-20260930.htm |
| E10 | E10-S18 | 403 | https://investor.gehealthcare.com/news-releases/news-release-details/ge-healthcare-drives-growth-investment-ai-enabled-medical |
| E10 | E10-S27 | 403 | https://investor.gehealthcare.com/static-files/d5cdecf9-caa9-4828-9a6d-3346d434bcb6 |

## 注意
- 404：优先核对 FDA 文档路径（pdfXX 年份目录）或原始来源链接；不可用未知 URL 代替，需查证后替换。
- 403/429/超时：可能是访问策略或限流，保留来源但需换公开存档或注明访问限制。
- 本次仅检查未在正文 HTML 直链的子集；正文已直链的 746 个来源 URL 尚未全量 HTTP 检查。

## 2026-12-19 13:05 修复更新
- 首轮已将 14 个 404 URL 替换为经验证 HTTP 200 的 openFDA 记录 URL；另有 2 个（B04-S38、E09-S18）于 13:20 替换为 HTTP 200 的 MDPI 文章页/Medtronic 完整新闻稿；共修复 16 个，明细见 `SOURCE-404-FIXES-2026-12-19.md`。
- 13:35 再修复 7 个 Boston Scientific 新闻稿 URL（E03-S06/S10/S11/S12/S17/S18/S21，全部 200）；13:50 再修复 B07-S03（openFDA P130013/S057 精确查询，200/1 条）、E02-S22（Abbott 新闻稿 200）、E10-S04（Stryker 完整参数 URL 200）；累计修复 26 个。
- 剩余 404 条目 9 个：4 个为 fda.gov/accessdata 的 abuse-detection 反爬跳转（D09-S02、D09-S03、E07-S02、E06-S12，不能判坏链）；B04-S40 为 openFDA 无匹配查询边界返回 404；其余 4 个待查证（A04-S14、E01-S03、E02-S24、E07-S14；其中 E01-S03 官方页可达但本机 403、E02-S24 官方页 429 限流，暂未替换）。403/429/网络错误未改。

## 13:55 更新
- A04-S14（Masimo 替代产品信息 PDF，206）、E01-S03（Abbott 官方投资者页，本机 403 反爬）、E02-S24（Dexcom 官方新闻稿，本机 429 限流）已从旧 404 替换为官方/权威新 URL；E01/E02 未获得 HTTP 200 本机验证，需浏览器复核。
- 剩余 404 条目：6 个 = 4 个 fda.gov/accessdata 反爬跳转（D09-S02、D09-S03、E07-S02、E06-S12）+ 1 个 openFDA 无匹配查询边界（B04-S40）+ 1 个 E07-S14 待查证。

## 14:10 更新
- E07-S14 已替换为 Medtronic 官方 2021-06-03 UNiD 新闻稿（HTTP 200），并同步标题/日期/supports。
- 剩余 404 条目 5 个，全部为访问/查询边界：4 个 fda.gov/accessdata 反爬跳转（D09-S02、D09-S03、E07-S02、E06-S12）+ 1 个 openFDA 无匹配查询边界（B04-S40）。原 35 个 404 条目中 30 个已替换/修复（28 个 200/206 验证，2 个官方页 403/429 待浏览器复核）。
