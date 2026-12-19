# SHOWCASE-001 · PubMed 引用错链审计（2026-12-19）

## 发现
前一轮 102 个 PMID 的“存在性”核验通过并不代表引用正确。本轮将 manifest 来源标题与 NCBI 返回论文标题做词重合比对，发现 **22 个低相似度条目**：
- A05 `27606394`：记录不完整（title 为空），与报告标注一致，不计错链；
- B05 `37407110`、`39466903`：manifest 标题是描述性简写（SAPIEN 3 TAVR vs SAVR / EARLY TAVR asympt severe AS），NCBI 标题语义对应，判断为同一论文；
- **B06–B10 共 19 个 PMID 指向完全无关的论文**（如 MitraClip 引用指向结肠癌 survivin、IVUS 试验指向植物生长素、RADIANCE II 指向锂电池）。这是严重的引用错链，不是存在性问题。

## 已修正（5 个，均以 NCBI esummary 标题精确匹配确认）
| 报告 | source_id | 旧 PMID（错） | 新 PMID（正确） | 正确论文 |
|---|---|---|---|---|
| B08 | B08-S16 | 32052724 | 32499026 | BIOFLOW-V 3-Year Outcomes (JACC Cardiovasc Interv 2020) |
| B09 | B09-S26 | 31929139 | 31918944 | IVUS-XPL 5-Year Follow-Up (JACC Cardiovasc Interv 2020) |
| B09 | B09-S27 | 27773568 | 27806900 | ILUMIEN III: OPTIMIZE PCI (Lancet 2016) |
| B10 | B10-S04 | 36180018 | 36130612 | SYMPLICITY HTN-3 final follow-up (Lancet 2022) |
| B10 | B10-S06 | 36848173 | 36853250 | RADIANCE II Randomized Clinical Trial (JAMA 2023) |

## 仍待修复的 14 个错链（下一轮用 PubMed 精确标题检索逐条修复；不得猜测）
| 报告 | 旧 PMID | manifest 来源标题 | 当前指向的错误论文（NCBI） |
|---|---|---|---|
| B06 | 21855041 | Percutaneous Repair or Surgery for Mitral Regurgitation | Expression of the antiapoptotic protein survivin in colon cancer. |
| B06 | 30216990 | Transcatheter Mitral-Valve Repair in Patients with Heart Failure | Measurement and Analysis of Thermal Conductivity of Ti₃C₂T(x) MXene Films. |
| B06 | 30152768 | Percutaneous Repair or Medical Treatment for Secondary MR | Comparison of Selective Local and Global Muscle Thicknesses in Females with and without Chronic Low Back Pain. |
| B06 | 36178950 | CLASP IID randomized PASCAL versus MitraClip | CYP2D6 and CYP2C8 pharmacogenetics and pharmacological interactions to predict imatinib plasmatic exposure in  |
| B06 | 31611145 | MitraClip learning curve and institutional experience | Research in adolescent healthcare: The value of qualitative methods. |
| B07 | 30190063 | Device-related thrombus after LAA closure | Incidence, Management, and Associated Clinical Outcomes of New-Onset Atrial Fibrillation Following Transcathet |
| B08 | 30437928 | EVOLVE first human use five-year | Exophthalmic Goitre. |
| B08 | 28861241 | BIOFLOW-V randomized trial | Evaluation of an automated protocol for efficient and reliable DNA extraction of dietary samples. |
| B08 | 29728389 | TARGET All Comers one-year randomized trial | Insight into Energy Conservation via Alternative Carbon Monoxide Metabolism in Carboxydothermus pertinax Revea |
| B09 | 30468926 | ULTIMATE randomized IVUS trial | Clinical Outcomes of Atlantoaxial Dislocation Combined with High-Riding Vertebral Artery Using C2 Translaminar |
| B10 | 34414182 | RADIANCE-HTN TRIO randomized trial | Non-coding RNA Regulated Cross-Talk Between Mitochondria and Other Cellular Compartments. |
| B10 | 38608458 | Drug-Eluting Resorbable Scaffold versus Angioplasty | Degeneration in Nucleus basalis of Meynert signals earliest stage of Alzheimer's disease progression. |
| B10 | 37014645 | Transcatheter Repair of Tricuspid Regurgitation | Trends in Telehealth Visits During Pregnancy, 2018 to 2021. |
| B10 | 39214957 | Tricuspid TEER in complex anatomy | Establishment and characterization of two novel patient-derived cell lines from myxofibrosarcoma: NCC-MFS7-C1  |

## 正确性状态
- 修复后 102/102 PMID 仍存在；但仍有 14 个引用链错误（B06 5、B07 1、B08 2、B09 1、B10 5? 见上表），在这些被修正前，**B06–B10 报告的 PubMed 来源不得标记 independent verification 通过**。
- 相关报告的 claim spotcheck 仍 pending；`evidence_verified` 保持 false。

## 方法
- 词重合规则：manifest 标题（去除 'PubMed <id> —' 前缀）与 NCBI 标题归一化后，实词重合度 < 0.6 列人工复核；
- 修正前用 NCBI esummary 确认新 PMID 的标题与年份精确匹配；
- 本次仅审计 manifest 中 PubMed 链接的直接 PMID，不含 PubMed 检索 query 结果或其他 DOI/网页链接。

## 14:10 追加修复 2 个（NCBI 标题精确验证）
| 报告 | source_id | 旧 PMID | 新 PMID | 正确论文 |
|---|---|---|---|---|
| B06 | B06-S14 | 30152768 | 30145927 | Percutaneous Repair or Medical Treatment for Secondary Mitral Regurgitation (2018-12-13) |
| B10 | B10-S21 | 38608458 | 37888915 | Drug-Eluting Resorbable Scaffold versus Angioplasty for Infrapopliteal Artery Disease (2024-01-04) |

- 累计已修复 7/19 个错链（上一轮 5 + 本轮 2）；**剩余 12 个错链**：21855041、30216990、36178950、31611145、30190063、30437928、28861241、29728389、30468926、34414182、37014645、39214957。
- 先前的 5 个修复不变。

## 14:25 批量修复 11 个（PubMed 标题级匹配 + NCBI esummary 复核）
| 报告 | source_id | 旧 PMID | 新 PMID | 正确论文 |
|---|---|---|---|---|
| B06 | B06-S11 | 21855041 | 26718672 | Randomized Comparison of Percutaneous Repair and Surgery for Mitral Regurgitation: 5-Year Results of EVEREST II |
| B06 | B06-S12 | 30216990 | 30280640 | Transcatheter Mitral-Valve Repair in Patients with Heart Failure |
| B06 | B06-S28 | 36178950 | 37962288 | One-Year Outcomes From the CLASP IID Randomized Trial for Degenerative Mitral Regurgitation |
| B06 | B06-S39 | 31611145 | 27696544 | The Learning Curve for Transcatheter Mitral Valve Repair With MitraClip |
| B07 | B07-S26 | 30190063 | 30858891 | Device-Related Thrombus After Left Atrial Appendage Closure |
| B08 | B08-S06 | 30437928 | 28923786 | Final five-year clinical outcomes in the EVOLVE trial |
| B08 | B08-S15 | 28861241 | 28851504 | Ultrathin bioresorbable polymer sirolimus-eluting stents versus thin durable polymer everolimus-eluting stents (BIOFLOW V): a randomised trial |
| B09 | B09-S25 | 30468926 | 30261237 | Intravascular Ultrasound Versus Angiography-Guided Drug-Eluting Stent Implantation: The ULTIMATE Trial |
| B10 | B10-S07 | 34414182 | 34010611 | Ultrasound renal denervation for hypertension resistant to a triple medication pill (RADIANCE-HTN TRIO) |
| B10 | B10-S27 | 37014645 | 31655080 | Transcatheter repair of tricuspid regurgitation with MitraClip |
| B10 | B10-S46 | 39214957 | 39663056 | Transcatheter Edge-to-Edge Repair in Patients With Complex Tricuspid Valve Anatomy |

- 累计已修复 **18/19** 个错链；仅剩 1 个：B08 `29728389`（manifest 标题 “TARGET All Comers one-year randomized trial”）尚未定位到主试验论文，继续待查证；不得猜测。
- 修复后未重跑完整标题审计；下一轮应重跑 102 条标题比对确认 0 个明显错链。
