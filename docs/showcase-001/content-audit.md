# 36 份研究报告结构审计数据（机读内容）

生成时间：2026-12-19；2026-12-19 12:05 增量：manifest 的 155 个唯一监管/试验编号全部在 openFDA/ClinicalTrials.gov 查到（存在性核验；非全文核验）。来源：`radar/library_data/manifest.json` 与 36 份 HTML 链接检查。

| ID | Track | 来源数 | 缺 source_id | HTML 外链数 | 未直链来源数 | structural | 质量标签 |
|---|---|---:|---:|---:|---:|---|---|
| A01 | A | 27 | 0 | 23 | 4 | pass | structural_pass_claim_spotcheck_pending |
| A02 | A | 21 | 0 | 12 | 9 | pass | structural_pass_claim_spotcheck_pending |
| A03 | A | 13 | 0 | 10 | 3 | pass | structural_pass_claim_spotcheck_pending |
| A04 | A | 17 | 0 | 12 | 5 | pass | structural_pass_claim_spotcheck_pending |
| A05 | A | 16 | 0 | 8 | 8 | pass | structural_pass_claim_spotcheck_pending |
| A06 | A | 16 | 0 | 8 | 8 | pass | structural_pass_claim_spotcheck_pending |
| B01 | B | 32 | 32 | 38 | 0 | warn | structural_warn_source_link_check_pending |
| B02 | B | 38 | 38 | 42 | 0 | warn | structural_warn_source_link_check_pending |
| B03 | B | 40 | 40 | 41 | 0 | warn | structural_warn_source_link_check_pending |
| B04 | B | 42 | 42 | 37 | 6 | warn | structural_warn_source_link_check_pending |
| B05 | B | 43 | 43 | 47 | 1 | warn | structural_warn_source_link_check_pending |
| B06 | B | 42 | 42 | 37 | 6 | warn | structural_warn_source_link_check_pending |
| B07 | B | 45 | 45 | 43 | 3 | warn | structural_warn_source_link_check_pending |
| B08 | B | 44 | 44 | 41 | 4 | warn | structural_warn_source_link_check_pending |
| B09 | B | 46 | 46 | 41 | 6 | warn | structural_warn_source_link_check_pending |
| B10 | B | 48 | 48 | 35 | 14 | warn | structural_warn_source_link_check_pending_missing_method |
| D01 | D | 15 | 15 | 14 | 1 | warn | structural_warn |
| D02 | D | 14 | 14 | 12 | 2 | warn | structural_warn |
| D03 | D | 14 | 14 | 11 | 3 | warn | structural_warn |
| D04 | D | 17 | 17 | 13 | 4 | warn | structural_warn |
| D05 | D | 14 | 14 | 12 | 2 | warn | structural_warn |
| D06 | D | 13 | 13 | 12 | 2 | warn | structural_warn |
| D07 | D | 14 | 14 | 13 | 1 | warn | structural_warn |
| D08 | D | 13 | 13 | 13 | 0 | warn | structural_warn |
| D09 | D | 13 | 13 | 11 | 4 | warn | structural_warn |
| D10 | D | 15 | 15 | 13 | 2 | warn | structural_warn |
| E01 | E | 24 | 24 | 19 | 7 | warn | structural_warn |
| E02 | E | 24 | 24 | 20 | 7 | warn | structural_warn |
| E03 | E | 22 | 22 | 14 | 11 | warn | structural_warn |
| E04 | E | 22 | 22 | 21 | 2 | warn | structural_warn |
| E05 | E | 24 | 24 | 17 | 7 | warn | structural_warn |
| E06 | E | 24 | 24 | 15 | 8 | warn | structural_warn |
| E07 | E | 28 | 28 | 20 | 10 | warn | structural_warn |
| E08 | E | 26 | 26 | 24 | 3 | warn | structural_warn |
| E09 | E | 27 | 27 | 19 | 10 | warn | structural_warn |
| E10 | E | 27 | 27 | 17 | 11 | warn | structural_warn |

## 原始 JSON（可复现）

```json
{
  "schema": "showcase-001-content-audit/1",
  "generated_at": "2026-12-19T02:55:00+08:00",
  "library_manifest": {
    "generated_at": "2026-12-19T07:35:00+08:00",
    "edition": "US-MEDTECH-001",
    "reports": 36
  },
  "summary": {
    "reports": 36,
    "by_track": {
      "A": 6,
      "B": 10,
      "D": 10,
      "E": 10
    },
    "sources": 920,
    "missing_source_id": 810,
    "unlinked_sources": 174,
    "evidence_verified_true": 0
  },
  "reports": [
    {
      "id": "A01",
      "track": "A",
      "title": "GE HealthCare CARESCAPE：从模块化监护仪到可重组临床采集平台",
      "html": "reports/A01.html",
      "pdf": "pdf/A01.pdf",
      "source_count": 27,
      "missing_source_id": 0,
      "html_link_count": 23,
      "unlinked_source_count": 4,
      "unlinked_examples": [
        "https://api.fda.gov/device/recall.json?search=product_res_number:%22Z-0096-2019%22&limit=1",
        "https://api.fda.gov/device/event.json?search=device.brand_name:CARESCAPE&limit=5",
        "https://www.gehealthcare.com/en-us/products/patient-monitoring/patient-monitors/carescape-canvas"
      ],
      "qc": {
        "structural": "pass",
        "evidence_verified": false,
        "flags": [
          "rebuilt_by_hermes",
          "claim_spotcheck_pending"
        ]
      },
      "quality_label": "structural_pass_claim_spotcheck_pending",
      "evidence_label": "partial_independent_verification",
      "verification_scope": "FDA 510(k) 8/8 (K190008,K191106,K192972,K200494,K213234,K223531,K260343,K260656) via openFDA live",
      "verification_limits": "other clinical/patent/spec claims not full-text verified"
    },
    {
      "id": "A02",
      "track": "A",
      "title": "Masimo SET：运动、低灌注与肤色差异下的无创血氧工程",
      "html": "reports/A02.html",
      "pdf": "pdf/A02.pdf",
      "source_count": 21,
      "missing_source_id": 0,
      "html_link_count": 12,
      "unlinked_source_count": 9,
      "unlinked_examples": [
        "https://api.fda.gov/device/classification.json?search=product_code:DQA&limit=1",
        "https://api.fda.gov/device/classification.json?search=product_code:MWI&limit=1",
        "https://api.fda.gov/device/recall.json?search=product_res_number:%22Z-1983-2023%22&limit=1"
      ],
      "qc": {
        "structural": "pass",
        "evidence_verified": false,
        "flags": [
          "rebuilt_by_hermes",
          "claim_spotcheck_pending"
        ]
      },
      "quality_label": "structural_pass_claim_spotcheck_pending",
      "evidence_label": "partial_independent_verification",
      "verification_scope": "FDA 510(k) 4/4 (K080238,K170168,K180046,K191059) via openFDA live",
      "verification_limits": "PubMed/clinical claims not re-verified in this pass"
    },
    {
      "id": "A03",
      "track": "A",
      "title": "GE Aisys CS² / Avance CS²：从数字气体输送到受限闭环麻醉",
      "html": "reports/A03.html",
      "pdf": "pdf/A03.pdf",
      "source_count": 13,
      "missing_source_id": 0,
      "html_link_count": 10,
      "unlinked_source_count": 3,
      "unlinked_examples": [
        "https://patents.google.com/patent/US8752544B2/en",
        "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?db=pubmed&term=end-tidal%20control%20anesthesia%20Aisys%20closed-loop%20fresh%20gas&retmode=json",
        "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?db=pubmed&term=automated%20end-expiratory%20target%20control%20anesthesia%20Et%20Control&retmode=json"
      ],
      "qc": {
        "structural": "pass",
        "evidence_verified": false,
        "flags": [
          "rebuilt_by_hermes",
          "claim_spotcheck_pending"
        ]
      },
      "quality_label": "structural_pass_claim_spotcheck_pending",
      "evidence_label": "not_independently_verified",
      "verification_scope": "structural inspection only; no independent claim verification in this pass",
      "verification_limits": "all facts/claims pending independent verification"
    },
    {
      "id": "A04",
      "track": "A",
      "title": "Masimo Root / rainbow / Radius：多参数平台、可穿戴与医院自动化生态",
      "html": "reports/A04.html",
      "pdf": "pdf/A04.pdf",
      "source_count": 17,
      "missing_source_id": 0,
      "html_link_count": 12,
      "unlinked_source_count": 5,
      "unlinked_examples": [
        "https://api.fda.gov/device/event.json?search=mdr_report_key:8991876&limit=1",
        "https://patents.google.com/patent/US6770028B1/en",
        "https://www.masimo.de/siteassets/de/documents/pdf/plm-14192b-brochure-radius-vsm-german.pdf"
      ],
      "qc": {
        "structural": "pass",
        "evidence_verified": false,
        "flags": [
          "rebuilt_by_hermes",
          "claim_spotcheck_pending"
        ]
      },
      "quality_label": "structural_pass_claim_spotcheck_pending",
      "evidence_label": "not_independently_verified",
      "verification_scope": "structural inspection only; no independent claim verification in this pass",
      "verification_limits": "all facts/claims pending independent verification"
    },
    {
      "id": "A05",
      "track": "A",
      "title": "Baxter / Hillrom：智慧病房、EarlySense 非接触监测与 Voalte 护理闭环",
      "html": "reports/A05.html",
      "pdf": "pdf/A05.pdf",
      "source_count": 16,
      "missing_source_id": 0,
      "html_link_count": 8,
      "unlinked_source_count": 8,
      "unlinked_examples": [
        "https://pubmed.ncbi.nlm.nih.gov/34740876/",
        "https://pubmed.ncbi.nlm.nih.gov/35197529/",
        "https://pubmed.ncbi.nlm.nih.gov/34541771/"
      ],
      "qc": {
        "structural": "pass",
        "evidence_verified": false,
        "flags": [
          "rebuilt_by_hermes",
          "claim_spotcheck_pending"
        ]
      },
      "quality_label": "structural_pass_claim_spotcheck_pending",
      "evidence_label": "not_independently_verified",
      "verification_scope": "structural inspection only; no independent claim verification in this pass",
      "verification_limits": "all facts/claims pending independent verification"
    },
    {
      "id": "A06",
      "track": "A",
      "title": "ZOLL：RBW 除颤、Real CPR Help 与院前复苏闭环",
      "html": "reports/A06.html",
      "pdf": "pdf/A06.pdf",
      "source_count": 16,
      "missing_source_id": 0,
      "html_link_count": 8,
      "unlinked_source_count": 8,
      "unlinked_examples": [
        "https://patents.google.com/patent/US12246187B2/en",
        "https://patents.google.com/patent/US10912709B2/en",
        "https://pubmed.ncbi.nlm.nih.gov/28115027/"
      ],
      "qc": {
        "structural": "pass",
        "evidence_verified": false,
        "flags": [
          "rebuilt_by_hermes",
          "claim_spotcheck_pending"
        ]
      },
      "quality_label": "structural_pass_claim_spotcheck_pending",
      "evidence_label": "not_independently_verified",
      "verification_scope": "structural inspection only; no independent claim verification in this pass",
      "verification_limits": "all facts/claims pending independent verification"
    },
    {
      "id": "B01",
      "track": "B",
      "title": "FARAPULSE 脉冲电场消融系统：五瓣导管、波形平台与产业化门槛",
      "html": "reports/B01.html",
      "pdf": "pdf/B01.pdf",
      "source_count": 32,
      "missing_source_id": 32,
      "html_link_count": 38,
      "unlinked_source_count": 0,
      "unlinked_examples": [],
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": [
          "source_link_check_pending"
        ]
      },
      "quality_label": "structural_warn_source_link_check_pending",
      "evidence_label": "not_independently_verified",
      "verification_scope": "structural inspection only; no independent claim verification in this pass",
      "verification_limits": "all facts/claims pending independent verification"
    },
    {
      "id": "B02",
      "track": "B",
      "title": "Abbott EnSite 三维标测平台：磁电融合、全极信号与开放式工作流",
      "html": "reports/B02.html",
      "pdf": "pdf/B02.pdf",
      "source_count": 38,
      "missing_source_id": 38,
      "html_link_count": 42,
      "unlinked_source_count": 0,
      "unlinked_examples": [],
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": [
          "source_link_check_pending"
        ]
      },
      "quality_label": "structural_warn_source_link_check_pending",
      "evidence_label": "not_independently_verified",
      "verification_scope": "structural inspection only; no independent claim verification in this pass",
      "verification_limits": "all facts/claims pending independent verification"
    },
    {
      "id": "B03",
      "track": "B",
      "title": "Johnson & Johnson CARTO 与电生理技术生态：磁定位、能量闭环与系统间风险",
      "html": "reports/B03.html",
      "pdf": "pdf/B03.pdf",
      "source_count": 40,
      "missing_source_id": 40,
      "html_link_count": 41,
      "unlinked_source_count": 0,
      "unlinked_examples": [],
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": [
          "source_link_check_pending"
        ]
      },
      "quality_label": "structural_warn_source_link_check_pending",
      "evidence_label": "not_independently_verified",
      "verification_scope": "structural inspection only; no independent claim verification in this pass",
      "verification_limits": "all facts/claims pending independent verification"
    },
    {
      "id": "B04",
      "track": "B",
      "title": "Medtronic PulseSelect 与 Affera：固定环单能量和晶格双能量的路线选择",
      "html": "reports/B04.html",
      "pdf": "pdf/B04.pdf",
      "source_count": 42,
      "missing_source_id": 42,
      "html_link_count": 37,
      "unlinked_source_count": 6,
      "unlinked_examples": [
        "https://clinicaltrials.gov/study/NCT05120193",
        "https://www.mdpi.com/2308-3425/9/4/94/pdf",
        "https://api.fda.gov/device/recall.json?search=product_description:%22Sphere-9%22&limit=100"
      ],
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": [
          "source_link_check_pending"
        ]
      },
      "quality_label": "structural_warn_source_link_check_pending",
      "evidence_label": "not_independently_verified",
      "verification_scope": "structural inspection only; no independent claim verification in this pass",
      "verification_limits": "all facts/claims pending independent verification"
    },
    {
      "id": "B05",
      "track": "B",
      "title": "Edwards SAPIEN 经导管心脏瓣膜：球囊框架、组织处理与全生命周期管理",
      "html": "reports/B05.html",
      "pdf": "pdf/B05.pdf",
      "source_count": 43,
      "missing_source_id": 43,
      "html_link_count": 47,
      "unlinked_source_count": 1,
      "unlinked_examples": [
        "https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfpma/pma.cfm?id=P140031S141"
      ],
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": [
          "source_link_check_pending"
        ]
      },
      "quality_label": "structural_warn_source_link_check_pending",
      "evidence_label": "not_independently_verified",
      "verification_scope": "structural inspection only; no independent claim verification in this pass",
      "verification_limits": "all facts/claims pending independent verification"
    },
    {
      "id": "B06",
      "track": "B",
      "title": "Abbott MitraClip：夹合机构、瓣叶管理与 TEER 临床证据的边界",
      "html": "reports/B06.html",
      "pdf": "pdf/B06.pdf",
      "source_count": 42,
      "missing_source_id": 42,
      "html_link_count": 37,
      "unlinked_source_count": 6,
      "unlinked_examples": [
        "https://www.accessdata.fda.gov/cdrh_docs/pdf10/P100009c.pdf",
        "https://pubmed.ncbi.nlm.nih.gov/21855041/",
        "https://clinicaltrials.gov/study/NCT04177394"
      ],
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": [
          "source_link_check_pending"
        ]
      },
      "quality_label": "structural_warn_source_link_check_pending",
      "evidence_label": "not_independently_verified",
      "verification_scope": "structural inspection only; no independent claim verification in this pass",
      "verification_limits": "all facts/claims pending independent verification"
    },
    {
      "id": "B07",
      "track": "B",
      "title": "Boston Scientific WATCHMAN：封堵结构、受控愈合与抗栓净获益",
      "html": "reports/B07.html",
      "pdf": "pdf/B07.pdf",
      "source_count": 45,
      "missing_source_id": 45,
      "html_link_count": 43,
      "unlinked_source_count": 3,
      "unlinked_examples": [
        "https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfpma/pma_pas.cfm?sb=dtnd&s=t&d=U2VhcmNo",
        "https://pmc.ncbi.nlm.nih.gov/articles/PMC11014679/",
        "https://pmc.ncbi.nlm.nih.gov/articles/PMC7769662/"
      ],
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": [
          "source_link_check_pending"
        ]
      },
      "quality_label": "structural_warn_source_link_check_pending",
      "evidence_label": "not_independently_verified",
      "verification_scope": "structural inspection only; no independent claim verification in this pass",
      "verification_limits": "all facts/claims pending independent verification"
    },
    {
      "id": "B08",
      "track": "B",
      "title": "冠脉支架材料及结构演进：XIENCE、SYNERGY、Resolute Onyx 与 Orsiro 的系统比较",
      "html": "reports/B08.html",
      "pdf": "pdf/B08.pdf",
      "source_count": 44,
      "missing_source_id": 44,
      "html_link_count": 41,
      "unlinked_source_count": 4,
      "unlinked_examples": [
        "https://www.cardiovascular.abbott/us/en/hcp/products/percutaneous-coronary-intervention/xience-family/xience-skypoint/ordering-information.html",
        "https://pmc.ncbi.nlm.nih.gov/articles/PMC5942828/",
        "https://pubmed.ncbi.nlm.nih.gov/26009986/"
      ],
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": [
          "source_link_check_pending"
        ]
      },
      "quality_label": "structural_warn_source_link_check_pending",
      "evidence_label": "not_independently_verified",
      "verification_scope": "structural inspection only; no independent claim verification in this pass",
      "verification_limits": "all facts/claims pending independent verification"
    },
    {
      "id": "B09",
      "track": "B",
      "title": "美国血管内影像 IVUS、OCT 技术竞争格局：传感器、工作流与临床决策链",
      "html": "reports/B09.html",
      "pdf": "pdf/B09.pdf",
      "source_count": 46,
      "missing_source_id": 46,
      "html_link_count": 41,
      "unlinked_source_count": 6,
      "unlinked_examples": [
        "https://www.acc.org/Latest-in-Cardiology/Articles/2023/08/23/19/16/sun-336am-octivus-combo-esc-2023",
        "https://pubmed.ncbi.nlm.nih.gov/33703857/",
        "https://www.jacc.org/doi/10.1016/j.jacasi.2025.01.009"
      ],
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": [
          "source_link_check_pending"
        ]
      },
      "quality_label": "structural_warn_source_link_check_pending",
      "evidence_label": "not_independently_verified",
      "verification_scope": "structural inspection only; no independent claim verification in this pass",
      "verification_limits": "all facts/claims pending independent verification"
    },
    {
      "id": "B10",
      "track": "B",
      "title": "美国心血管介入下一代技术与并购方向：RDN、IVL、可吸收支架与三尖瓣",
      "html": "reports/B10.html",
      "pdf": "pdf/B10.pdf",
      "source_count": 48,
      "missing_source_id": 48,
      "html_link_count": 35,
      "unlinked_source_count": 14,
      "unlinked_examples": [
        "https://www.acc.org/latest-in-cardiology/clinical-trials/2024/10/29/03/32/triscend-ii",
        "https://pubmed.ncbi.nlm.nih.gov/40878717/",
        "https://www.sciencedirect.com/science/article/pii/S0828282X24003123"
      ],
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": [
          "missing_method",
          "source_link_check_pending"
        ]
      },
      "quality_label": "structural_warn_source_link_check_pending_missing_method",
      "evidence_label": "not_independently_verified",
      "verification_scope": "structural inspection only; no independent claim verification in this pass",
      "verification_limits": "all facts/claims pending independent verification"
    },
    {
      "id": "D01",
      "track": "D",
      "title": "GE HealthCare 高端超声平台及 Voluson 技术演进",
      "html": "reports/D01.html",
      "pdf": "pdf/D01.pdf",
      "source_count": 15,
      "missing_source_id": 15,
      "html_link_count": 14,
      "unlinked_source_count": 1,
      "unlinked_examples": [
        "https://investor.gehealthcare.com/news-releases/news-release-details/ge-healthcare-unveils-enhanced-voluson-expert-series-womens"
      ],
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": []
      },
      "quality_label": "structural_warn",
      "evidence_label": "partial_independent_verification",
      "verification_scope": "FDA 510(k) 5/5 (K192159,K250543,K252328,K261933,K262393) via openFDA live; PubMed 2/2 (26664006,37202178) via NCBI esummary",
      "verification_limits": "remaining sources/claims not full-text verified"
    },
    {
      "id": "D02",
      "track": "D",
      "title": "GE HealthCare LOGIQ 超声系统及人工智能应用",
      "html": "reports/D02.html",
      "pdf": "pdf/D02.pdf",
      "source_count": 14,
      "missing_source_id": 14,
      "html_link_count": 12,
      "unlinked_source_count": 2,
      "unlinked_examples": [
        "https://www.accessdata.fda.gov/cdrh_docs/pdf23/K232381.pdf",
        "https://www.accessdata.fda.gov/cdrh_docs/pdf26/K260398.pdf"
      ],
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": []
      },
      "quality_label": "structural_warn",
      "evidence_label": "not_independently_verified",
      "verification_scope": "structural inspection only; no independent claim verification in this pass",
      "verification_limits": "all facts/claims pending independent verification"
    },
    {
      "id": "D03",
      "track": "D",
      "title": "GE HealthCare SIGNA 磁共振技术与平台演进",
      "html": "reports/D03.html",
      "pdf": "pdf/D03.pdf",
      "source_count": 14,
      "missing_source_id": 14,
      "html_link_count": 11,
      "unlinked_source_count": 3,
      "unlinked_examples": [
        "https://www.accessdata.fda.gov/cdrh_docs/pdf21/K213709.pdf",
        "https://www.gehealthcare.com/en-us/products/magnetic-resonance-imaging/signa-mr-vision/effortless-imaging-ai-mri-solutions/sonic-dl",
        "https://radiologybusiness.com/topics/medical-imaging/magnetic-resonance-imaging-mri/ge-healthcares-new-signatm-petmr-pending-510k"
      ],
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": []
      },
      "quality_label": "structural_warn",
      "evidence_label": "not_independently_verified",
      "verification_scope": "structural inspection only; no independent claim verification in this pass",
      "verification_limits": "all facts/claims pending independent verification"
    },
    {
      "id": "D04",
      "track": "D",
      "title": "GE HealthCare 高端 CT 与光子计数技术布局",
      "html": "reports/D04.html",
      "pdf": "pdf/D04.pdf",
      "source_count": 17,
      "missing_source_id": 17,
      "html_link_count": 13,
      "unlinked_source_count": 4,
      "unlinked_examples": [
        "https://research.gehealthcare.com/in-the-device/photon-counting-ct-the-deep-silicon-revolution/",
        "https://investor.gehealthcare.com/news-releases/news-release-details/ge-healthcares-photonova-spectra-photon-counting-ct-receives-fda",
        "https://content.e-bookshelf.de/media/reading/L-25927372-6e1a7f7572.pdf"
      ],
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": []
      },
      "quality_label": "structural_warn",
      "evidence_label": "not_independently_verified",
      "verification_scope": "structural inspection only; no independent claim verification in this pass",
      "verification_limits": "all facts/claims pending independent verification"
    },
    {
      "id": "D05",
      "track": "D",
      "title": "Butterfly Network 半导体超声技术路线",
      "html": "reports/D05.html",
      "pdf": "pdf/D05.pdf",
      "source_count": 14,
      "missing_source_id": 14,
      "html_link_count": 12,
      "unlinked_source_count": 2,
      "unlinked_examples": [
        "https://www.accessdata.fda.gov/cdrh_docs/pdf22/K220068.pdf",
        "https://pubmed.ncbi.nlm.nih.gov/32736998/"
      ],
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": []
      },
      "quality_label": "structural_warn",
      "evidence_label": "not_independently_verified",
      "verification_scope": "structural inspection only; no independent claim verification in this pass",
      "verification_limits": "all facts/claims pending independent verification"
    },
    {
      "id": "D06",
      "track": "D",
      "title": "Hologic 乳腺影像与数字断层成像技术",
      "html": "reports/D06.html",
      "pdf": "pdf/D06.pdf",
      "source_count": 13,
      "missing_source_id": 13,
      "html_link_count": 12,
      "unlinked_source_count": 2,
      "unlinked_examples": [
        "https://www.accessdata.fda.gov/cdrh_docs/pdf8/P080003B.pdf",
        "https://www.hologic.com/hologic-products/breast-health-solutions/selenia-dimensions-mammography-system"
      ],
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": []
      },
      "quality_label": "structural_warn",
      "evidence_label": "not_independently_verified",
      "verification_scope": "structural inspection only; no independent claim verification in this pass",
      "verification_limits": "all facts/claims pending independent verification"
    },
    {
      "id": "D07",
      "track": "D",
      "title": "Abbott Alinity 体外诊断平台",
      "html": "reports/D07.html",
      "pdf": "pdf/D07.pdf",
      "source_count": 14,
      "missing_source_id": 14,
      "html_link_count": 13,
      "unlinked_source_count": 1,
      "unlinked_examples": [
        "https://www.accessdata.fda.gov/cdrh_docs/pdf17/K170316.pdf"
      ],
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": []
      },
      "quality_label": "structural_warn",
      "evidence_label": "not_independently_verified",
      "verification_scope": "structural inspection only; no independent claim verification in this pass",
      "verification_limits": "all facts/claims pending independent verification"
    },
    {
      "id": "D08",
      "track": "D",
      "title": "Beckman Coulter 全实验室自动化及诊断设备体系",
      "html": "reports/D08.html",
      "pdf": "pdf/D08.pdf",
      "source_count": 13,
      "missing_source_id": 13,
      "html_link_count": 13,
      "unlinked_source_count": 0,
      "unlinked_examples": [],
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": []
      },
      "quality_label": "structural_warn",
      "evidence_label": "not_independently_verified",
      "verification_scope": "structural inspection only; no independent claim verification in this pass",
      "verification_limits": "all facts/claims pending independent verification"
    },
    {
      "id": "D09",
      "track": "D",
      "title": "美国医疗影像人工智能技术、监管及商业化格局",
      "html": "reports/D09.html",
      "pdf": "pdf/D09.pdf",
      "source_count": 13,
      "missing_source_id": 13,
      "html_link_count": 11,
      "unlinked_source_count": 4,
      "unlinked_examples": [
        "https://medradar.icu/research?q=GE+HealthCare&kind=device",
        "https://www.fda.gov/medical-devices/artificial-intelligence-enabled-medical-devices/list-artificial-intelligence-enabled-medical-devices",
        "https://www.fda.gov/medical-devices/premarket-submissions-selecting-and-preparing-correct-submission/predetermined-change-control-plans"
      ],
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": []
      },
      "quality_label": "structural_warn",
      "evidence_label": "not_independently_verified",
      "verification_scope": "structural inspection only; no independent claim verification in this pass",
      "verification_limits": "all facts/claims pending independent verification"
    },
    {
      "id": "D10",
      "track": "D",
      "title": "美国下一代精准诊断设备与技术融合趋势",
      "html": "reports/D10.html",
      "pdf": "pdf/D10.pdf",
      "source_count": 15,
      "missing_source_id": 15,
      "html_link_count": 13,
      "unlinked_source_count": 2,
      "unlinked_examples": [
        "https://www.accessdata.fda.gov/cdrh_docs/pdf16/P160045S029B.pdf",
        "https://www.accessdata.fda.gov/cdrh_docs/pdf16/P160045S046B.pdf"
      ],
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": []
      },
      "quality_label": "structural_warn",
      "evidence_label": "not_independently_verified",
      "verification_scope": "structural inspection only; no independent claim verification in this pass",
      "verification_limits": "all facts/claims pending independent verification"
    },
    {
      "id": "E01",
      "track": "E",
      "title": "美国医疗器械巨头并购地图：资本流向、技术兑现与失败样本（2021—2026）",
      "html": "reports/E01.html",
      "pdf": "pdf/E01.pdf",
      "source_count": 24,
      "missing_source_id": 24,
      "html_link_count": 19,
      "unlinked_source_count": 7,
      "unlinked_examples": [
        "https://abbott.mediaroom.com/2023-02-08-Abbott-to-Acquire-Cardiovascular-Systems-Inc",
        "https://investors.stryker.com/press-releases/news-details/2025/Stryker-announces-definitive-agreement-to-acquire-Inari-Medical-Inc.-providing-entry-into-high-growth-peripheral-vascular-segment/default.aspx",
        "https://www.edwards.com/sg/newsroom/news/2024-07-24-edwards-lifesciences-expands-structural-heart-port"
      ],
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": []
      },
      "quality_label": "structural_warn",
      "evidence_label": "not_independently_verified",
      "verification_scope": "structural inspection only; no independent claim verification in this pass",
      "verification_limits": "all facts/claims pending independent verification"
    },
    {
      "id": "E02",
      "track": "E",
      "title": "Abbott 与 Dexcom：CGM 竞争从传感器精度走向多指标、闭环与支付",
      "html": "reports/E02.html",
      "pdf": "pdf/E02.pdf",
      "source_count": 24,
      "missing_source_id": 24,
      "html_link_count": 20,
      "unlinked_source_count": 7,
      "unlinked_examples": [
        "https://abbott.mediaroom.com/2024-01-08-Tandem-Diabetes-Cares-t-slim-X2-Insulin-Pump-is-the-First-Automated-Insulin-Delivery-System-to-Integrate-with-Abbotts-New-FreeStyle-Libre-2-Plus-Sensor",
        "https://www.dexcom.com/en-us/all-access/dexcom-cgm-explained/dexcom-g7-vs-freestyle-libre-3-and-libre-3-plus-choosing-the-right-cgm",
        "https://abbott.mediaroom.com/2023-04-17-Abbotts-FreeStyle-Libre-R-Continuous-Glucose-Monitoring-Systems-Obtain-Significantly-Expanded-Coverage-for-Medicare-Beneficiaries"
      ],
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": []
      },
      "quality_label": "structural_warn",
      "evidence_label": "not_independently_verified",
      "verification_scope": "structural inspection only; no independent claim verification in this pass",
      "verification_limits": "all facts/claims pending independent verification"
    },
    {
      "id": "E03",
      "track": "E",
      "title": "Boston Scientific：从连续并购到心血管平台组合的商业化验收",
      "html": "reports/E03.html",
      "pdf": "pdf/E03.pdf",
      "source_count": 22,
      "missing_source_id": 22,
      "html_link_count": 14,
      "unlinked_source_count": 11,
      "unlinked_examples": [
        "https://news.bostonscientific.com/2025-01-08-Boston-Scientific-Announces-Agreement-to-Acquire-Bolt-Medical",
        "https://news.bostonscientific.com/2024-11-15-Boston-Scientific-Closes-Acquisition-of-Axonics-Inc",
        "https://news.bostonscientific.com/2024-06-18-Boston-Scientific-Announces-Agreement-to-Acquire-Silk-Road-Medical"
      ],
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": []
      },
      "quality_label": "structural_warn",
      "evidence_label": "not_independently_verified",
      "verification_scope": "structural inspection only; no independent claim verification in this pass",
      "verification_limits": "all facts/claims pending independent verification"
    },
    {
      "id": "E04",
      "track": "E",
      "title": "J&J MedTech：OTTAVA 获批后的机器人与数字外科战略",
      "html": "reports/E04.html",
      "pdf": "pdf/E04.pdf",
      "source_count": 22,
      "missing_source_id": 22,
      "html_link_count": 21,
      "unlinked_source_count": 2,
      "unlinked_examples": [
        "https://www.jnj.com/media-center/press-releases/johnson-johnson-medtech-announces-completion-of-first-cases-with-ottava-robotic-surgical-system",
        "https://www.jnj.com/media-center/press-releases/johnson-johnson-submits-ottava-robotic-surgical-system-to-the-u-s-food-and-drug-administration"
      ],
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": []
      },
      "quality_label": "structural_warn",
      "evidence_label": "not_independently_verified",
      "verification_scope": "structural inspection only; no independent claim verification in this pass",
      "verification_limits": "all facts/claims pending independent verification"
    },
    {
      "id": "E05",
      "track": "E",
      "title": "GE HealthCare 独立上市后：从影像设备商到精准诊疗与经常性收入平台",
      "html": "reports/E05.html",
      "pdf": "pdf/E05.pdf",
      "source_count": 24,
      "missing_source_id": 24,
      "html_link_count": 17,
      "unlinked_source_count": 7,
      "unlinked_examples": [
        "https://investor.gehealthcare.com/static-files/9fa0239c-d0eb-484d-a632-7b8410b38b3a",
        "https://investor.gehealthcare.com/news-releases/news-release-details/ge-healthcare-acquire-intelerad-advancing-cloud-enabled",
        "https://www.gehealthcare.com/en/about/newsroom/press-releases/ge-healthcare-s-photonova-spectra-gains-ce-mark-expanding-international-access"
      ],
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": []
      },
      "quality_label": "structural_warn",
      "evidence_label": "not_independently_verified",
      "verification_scope": "structural inspection only; no independent claim verification in this pass",
      "verification_limits": "all facts/claims pending independent verification"
    },
    {
      "id": "E06",
      "track": "E",
      "title": "BD：高频耗材、输注装机与药物递送构成的长期商业壁垒",
      "html": "reports/E06.html",
      "pdf": "pdf/E06.pdf",
      "source_count": 24,
      "missing_source_id": 24,
      "html_link_count": 15,
      "unlinked_source_count": 8,
      "unlinked_examples": [
        "https://www.sec.gov/Archives/edgar/data/10795/000162828026070511/ex9919302026.htm",
        "https://investors.bd.com/news-events/press-releases/detail/875/bd-announces-intent-to-separate-biosciences-and-diagnostic-solutions-business-to-enhance-focus-drive-growth-and-unlock-value",
        "https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfRES/res.cfm?id=216847"
      ],
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": []
      },
      "quality_label": "structural_warn",
      "evidence_label": "not_independently_verified",
      "verification_scope": "structural inspection only; no independent claim verification in this pass",
      "verification_limits": "all facts/claims pending independent verification"
    },
    {
      "id": "E07",
      "track": "E",
      "title": "美国医疗器械巨头的 AI 投资：从授权数量到临床使用与持续收入",
      "html": "reports/E07.html",
      "pdf": "pdf/E07.pdf",
      "source_count": 28,
      "missing_source_id": 28,
      "html_link_count": 20,
      "unlinked_source_count": 10,
      "unlinked_examples": [
        "https://www.fda.gov/media/190779/download",
        "https://www.gehealthcare.com/es/about",
        "https://www.gehealthcare.com/en-us/about/newsroom/press-releases/ge-healthcare-unveils-2025-ai-innovation-lab-research-projects-aimed-at-accelerating-healthcare-solutions"
      ],
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": []
      },
      "quality_label": "structural_warn",
      "evidence_label": "not_independently_verified",
      "verification_scope": "structural inspection only; no independent claim verification in this pass",
      "verification_limits": "all facts/claims pending independent verification"
    },
    {
      "id": "E08",
      "track": "E",
      "title": "专利、研发人才与技术迁移：从创业团队到巨头平台的可验证路径",
      "html": "reports/E08.html",
      "pdf": "pdf/E08.pdf",
      "source_count": 26,
      "missing_source_id": 26,
      "html_link_count": 24,
      "unlinked_source_count": 3,
      "unlinked_examples": [
        "https://news.bostonscientific.com/2025-01-08-Boston-Scientific-Announces-Agreement-to-Acquire-Bolt-Medical",
        "https://www.knobbe.com/blog/medtronic-completes-acquisition-cardiac-mapping-company-affera/",
        "https://news.bostonscientific.com/2024-11-04-Boston-Scientific-Announces-Agreement-to-Acquire-Cortex"
      ],
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": []
      },
      "quality_label": "structural_warn",
      "evidence_label": "not_independently_verified",
      "verification_scope": "structural inspection only; no independent claim verification in this pass",
      "verification_limits": "all facts/claims pending independent verification"
    },
    {
      "id": "E09",
      "track": "E",
      "title": "美国医疗器械下一代技术平台：证据强度、进入障碍与失败路径",
      "html": "reports/E09.html",
      "pdf": "pdf/E09.pdf",
      "source_count": 27,
      "missing_source_id": 27,
      "html_link_count": 19,
      "unlinked_source_count": 10,
      "unlinked_examples": [
        "https://www.accessdata.fda.gov/cdrh_docs/pdf23/P230030B.pdf",
        "https://www.nejm.org/doi/full/10.1056/NEJMoa2608571",
        "https://www.jnj.com/media-center/press-releases/johnson-johnson-announces-first-commercial-installation-of-the-ottava-robotic-surgical-system-at-memorial-hermann-health-system"
      ],
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": []
      },
      "quality_label": "structural_warn",
      "evidence_label": "not_independently_verified",
      "verification_scope": "structural inspection only; no independent claim verification in this pass",
      "verification_limits": "all facts/claims pending independent verification"
    },
    {
      "id": "E10",
      "track": "E",
      "title": "中国医疗器械企业未来五至十年研发优先级：从热门赛道到可交付平台",
      "html": "reports/E10.html",
      "pdf": "pdf/E10.pdf",
      "source_count": 27,
      "missing_source_id": 27,
      "html_link_count": 17,
      "unlinked_source_count": 11,
      "unlinked_examples": [
        "https://investors.bd.com/sec-filings/all-sec-filings/content/0000010795-26-000039/bdx-20260930.htm",
        "https://www.stryker.com/us/en/smart-care/news/building-a-connected-smart-hospital.html",
        "https://news.bd.com/2026-01-13-BD-Announces-110-Million-to-Support-U-S-Pharmaceutical-Supply-Chain-for-Biologic-Drugs"
      ],
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": []
      },
      "quality_label": "structural_warn",
      "evidence_label": "not_independently_verified",
      "verification_scope": "structural inspection only; no independent claim verification in this pass",
      "verification_limits": "all facts/claims pending independent verification"
    }
  ]
}
```
