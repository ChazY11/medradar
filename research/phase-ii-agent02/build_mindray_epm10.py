#!/usr/bin/env python3
"""Build the Mindray ePM10 dossier and research package idempotently."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "docs/data/flagship/13-MINDRAY-EPM10.json"
PACKAGE = ROOT / "docs/data/flagship/13-MINDRAY-EPM10.research-package-v1.json"
MEDIA = ROOT / "docs/data/flagship/13-MINDRAY-EPM10.media-index.json"
NOW = "2026-12-23T07:30:00+08:00"
CUTOFF = "2026-12-23"

SOURCES = [
    {"id": "E01", "title": "openFDA UDI ePM 10 Patient Monitor — 06936415927196", "url": "https://api.fda.gov/device/udi.json?search=identifiers.id:06936415927196&limit=1", "publisher": "FDA openFDA", "grade": "A", "evidence_grade": "A", "type": "udi_registry", "note": "ePM 10；UDI-DI 06936415927196；MHX；MR Unsafe；非无菌、非一次性；公开版本2021-11-10。"},
    {"id": "E02", "title": "FDA K191769 original 510(k) — ePM Series Patient Monitors", "url": "https://www.accessdata.fda.gov/cdrh_docs/pdf19/K191769.pdf", "publisher": "FDA", "grade": "A", "evidence_grade": "A", "type": "regulatory_original", "note": "2019-10-31决定，覆盖ePM 10/ePM 12/ePM 15/ePM 10M/ePM 12M/ePM 15M。监测ECG、Resp、Temp、SpO2、PR、NIBP、IBP、PAWP、C.O.、CO2、O2和AG；PAWP仅成人/儿科，C.O.仅成人。"},
    {"id": "E03", "title": "FDA K200015 original 510(k) — ePM Series V2", "url": "https://www.accessdata.fda.gov/cdrh_docs/pdf20/K200015.pdf", "publisher": "FDA", "grade": "A", "evidence_grade": "A", "type": "regulatory_original", "note": "2020-06-08决定，与论文first approval date一致。增加新生儿心律失常适应证，保留PAWP/C.O.人群限制和医疗环境要求；非直升机运输、医院救护车或家庭使用。"},
    {"id": "E04", "title": "PMC11096657 — six-monitor arrhythmia alarm comparison, Mindray ePM10", "url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC11096657/", "publisher": "Journal of Clinical Monitoring and Computing / PubMed Central", "grade": "B", "evidence_grade": "B", "type": "exact_model_bench_study", "note": "ePM10 V2；QRS 0.15 mV、ASY 5 s、VT rate 100 bpm、VT length 6 PVCs。44/57 VT（77%）；324次高优先级假报警/205患者小时=1.58/h。GE资助及作者利益冲突；同步ECG回放。"},
    {"id": "E05", "title": "Mindray ePM 10M/12M/15M official product family page", "url": "https://www.mindray.com/na/products/patient-monitoring/continuous-patient-monitoring/mid-low-acuity/epm-12m-10m/", "publisher": "Mindray (vendor)", "grade": "C", "evidence_grade": "C", "type": "official_product_family_page", "note": "当前ePM 10M/12M/15M系列：3/5导联ECG、Masimo SpO2、NIBP、respiration、temperature；插拔式模块、IP44、 concealed handle、灵活安装。用于区分ePM10M与论文ePM10 V2，不能把当前家族配置直接套到论文。"},
    {"id": "E06", "title": "openFDA MAUDE exact-brand query ePM 10", "url": "https://api.fda.gov/device/event.json?search=device.brand_name:%22ePM%2010%22&limit=1", "publisher": "FDA openFDA", "grade": "B", "evidence_grade": "B", "type": "maude_query_negative", "note": "精确品牌查询无匹配。查询阴性不是不存在证明，也不证明V2或其他版本无不良事件。"},
    {"id": "E07", "title": "FDA K260098 — ePM Series Patient Monitor current supplement", "url": "https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfpmn/pmn.cfm?ID=K260098", "publisher": "FDA", "grade": "A", "evidence_grade": "A", "type": "regulatory_record", "note": "当前ePM系列补充记录，含ePM 10/ePM 10A/ePM 10C/Guardian plus等。用于区分K200015 V2与后续系列，不用于解释V2论文结果。"},
]


def param(claim_id: str, name: str, value: str, source_id: str, section: str,
          excerpt: str, explanation: str, relevance: str, grade: str,
          status: str = "fact", page: int | None = None, uncertainty: str = "") -> dict:
    source = next(s for s in SOURCES if s["id"] == source_id)
    return {
        "parameter": name, "value": value, "applies_to": "Mindray ePM10" if source_id != "E05" else "ePM 10M/12M/15M family, not V2",
        "condition": source["title"] + (f"，物理页{page}" if page else ""), "source_ids": [source_id],
        "evidence_grade": grade, "status": status, "claim_id": claim_id,
        "parameter_name_en": section, "applicable_model": "Mindray ePM10" if source_id != "E05" else "ePM 10M/12M/15M family",
        "applicable_conditions": f"{source_id}" + (f" p{page}" if page else "") + f"；{section}",
        "primary_source_id": source_id, "primary_source_url": source["url"] + (f"#page={page}" if page else ""),
        "source_type": source["type"], "document_title": source["title"],
        "document_version": "2019 / K191769" if source_id == "E02" else ("2020 / K200015 / V2" if source_id == "E03" else "V2" if source_id == "E04" else None),
        "page_number": page, "section": section, "original_excerpt": excerpt,
        "chinese_explanation": explanation, "verification_status": "verified" if status == "fact" else "verified_with_limitations",
        "verified_at": CUTOFF, "secondary_sources": [], "uncertainty": uncertainty, "engineering_relevance": relevance,
    }


def main() -> None:
    base = {
        "schema_version": "flagship-001.product.v1", "generated_at": NOW,
        "product_id": "FLAGSHIP-001-13", "title_zh": "Mindray ePM10 模块化患者监护仪",
        "title_en": "Mindray ePM10 Modular Patient Monitor",
        "status": "New dossier: ePM10 UDI and V2 locked; paper settings/results isolated; current family and later supplements separated; exact-brand MAUDE query negative",
        "identity": {
            "manufacturer": "Shenzhen Mindray Bio-Medical Electronics Co., Ltd.",
            "brand": "ePM 10", "product_family": "ePM Series Patient Monitors",
            "specific_model": "ePM 10", "udi_di": "06936415927196", "product_code": "MHX",
            "mri_safety": "MR Unsafe", "sterile": False, "single_use": False,
            "paper_tested_configuration": {"model": "ePM 10", "software": "V2", "source_ids": ["E04"]},
            "source_ids": ["E01", "E02", "E03", "E04"],
        },
        "regulatory": {
            "current_identity": {"udi_di": "06936415927196", "source_ids": ["E01"]},
            "v2": {"k": "K200015", "decision_date": "2020-06-08", "source_ids": ["E03"]},
            "later_supplement": {"k": "K260098", "source_ids": ["E07"]},
            "boundary": "K200015 V2是论文版本；K260098与当前ePM 10M/12M/15M为后续或并行产品，不能互相证明性能。",
        },
        "sources": SOURCES,
        "open_items": [
            "ePM10 V2原始IFU、发布说明和完整报警默认值",
            "论文受试序列号、导联、附件、原始事件与漏检记录",
            "V2与K260098/ePM 10M的实际技术变更和V&V资料",
            "MAUDE按UDI/软件版本逐条复核与召回地区核对",
            "产品级专利、同口径竞品与原始物理规格",
        ],
        "postmarket": {
            "maude": {"query": "device.brand_name:\"ePM 10\"", "result": "no matches in executed exact-brand query; not proof of absence", "source_ids": ["E06"]},
            "source_ids": ["E06"],
        },
        "postmarket_maude": {"query": "device.brand_name:\"ePM 10\"", "result": "no matches in executed exact-brand query; not proof of absence", "source_ids": ["E06"]},
        "research_package_ref": "docs/data/flagship/13-MINDRAY-EPM10.research-package-v1.json",
        "media_index_ref": "docs/data/flagship/13-MINDRAY-EPM10.media-index.json",
        "conflicts": [
            {"topic": "V2与当前ePM系列", "detail": "K200015 V2与论文绑定；K260098和ePM 10M/12M/15M为后续或并行配置，不能用当前家族页面参数解释V2论文结果。"},
            {"topic": "MAUDE阴性", "detail": "精确品牌查询无匹配仅说明该次查询结果，不证明无不良事件或无召回。"},
        ],
    }

    params = [
        param("MINDRAY-EPM10-C001", "精确UDI身份", "ePM 10；UDI-DI 06936415927196；MHX；MR Unsafe；非无菌、非一次性", "E01", "UDI identity", "version_or_model_number: ePM 10; identifiers Primary GS1 06936415927196; product code MHX; mri_safety MR Unsafe", "UDI直接确认ePM 10身份，不能把ePM 10M或iPM12混作同一型号。", "用于产品主数据、注册身份和配置追溯。", "A"),
        param("MINDRAY-EPM10-C002", "K191769基础平台", "2019-10-31清除，含ePM 10/ePM 12/ePM 15/ePM 10M/ePM 12M/ePM 15M；PAWP仅成人/儿科，C.O.仅成人", "E02", "Base platform and patient limitations", "The PAWP monitoring is intended for adult and pediatric patients only; C.O. monitoring is intended for adult patients only", "基础平台的人群限制来自原件，不能从家族名称推断全部人群或参数。", "用于适应证、患者分层和平台代际分析。", "A"),
        param("MINDRAY-EPM10-C003", "K200015 V2适应证与使用边界", "2020-06-08；增加新生儿心律失常适应证；保留PAWP/C.O.限制；非直升机运输、医院救护车或家庭使用", "E03", "V2 indications and environment", "The indications for use statement of the subject devices include Arrhythmia Detection used on neonatal patients ... not intended for helicopter transport, hospital ambulance, or home use", "V2与论文日期一致，同时保留使用环境限制，不能把监护仪泛化为全场景随身设备。", "用于适应证、运输、医疗环境和监管审查。", "A"),
        param("MINDRAY-EPM10-C004", "论文受试配置", "V2；QRS threshold 0.15 mV；ASY delay 5 s；VT rate 100 bpm；VT length 6 PVCs", "E04", "Tested software and alarm settings", "ePM10 V2; QRS threshold 0.15 mV; Asystole delay 5 s; VT rate 100 bpm; VT length 6 PVCs", "结果必须绑定V2与设置，不能迁移到当前ePM 10M或iPM12。", "用于台架复现和版本匹配。", "B", "exact-model test condition"),
        param("MINDRAY-EPM10-C005", "VT检出表现", "44/57次VT事件检出，灵敏度约77.2%（论文显示77%）；13次未检出", "E04", "VT sensitivity", "ePM10 detected 44 of 57 VT events; sensitivity 77%", "这是V2在同步回放中的事件级检出，不是临床结局或所有版本灵敏度。", "用于算法台架、漏检分析和版本比较。", "B", "exact-model bench result"),
        param("MINDRAY-EPM10-C006", "高优先级假报警", "324次/205患者小时=1.58/h；VT 36、VF/VT 106、NSVT 173、AVR 0、Asystole 9、VRUN 0", "E04", "High-severity false alarms", "ePM10: 324 high-priority false alarms over 205 patient-hours = 1.58 per patient-hour; VT 36, VF/VT 106, NSVT 173, AVR 0, Asystole 9, VRUN 0", "保留暴露量和分型，仅属V2指定回放设置，不能写成临床报警发生率或iPM12结果。", "用于误报分型、噪声鲁棒性和阈值验证。", "B", "exact-model bench result"),
        param("MINDRAY-EPM10-C007", "研究设计与外推限制", "六款设备同步ECG回放；GE资助并存在作者利益关系；不能归到iPM12或真实临床结局", "E04", "Study design and limitations", "The study used synchronized ECG playback and a patient-monitor test system; GE funded the study and author conflicts were declared", "回放条件、设置和利益关系均需保留，不能把结果写成V2或iPM12的临床安全性。", "用于证据分级、试验设计和独立复验。", "B", "bench-study limitation"),
        param("MINDRAY-EPM10-C008", "后续补充记录隔离", "K260098覆盖ePM 10/ePM 10A/ePM 10C/Guardian plus等后续或并行配置，不用于解释V2论文结果", "E07", "Later supplement boundary", "ePM Series Patient Monitor (ePM 10/ePM 10A/ePM 10C/Guardian plus/ePM 12/ePM 12A/ePM 12C/ePM 15/ePM 15A/ePM 15C...)", "后续监管记录证明系列存在变化，不反向证明V2论文结果或当前配置相同。", "用于监管代际和配置追踪。", "A"),
        param("MINDRAY-EPM10-C009", "当前家族页面边界", "当前ePM 10M/12M/15M页面列3/5导联ECG、Masimo SpO2、NIBP、respiration、temperature、IP44和插拔模块；与V2分开", "E05", "Current family page boundary", "ePM 10M, 12M and 15M Monitors: 3 and 5-lead ECG, Masimo SpO2, NIBP, respiration, temperature; plug-and-play module structure; IP44", "当前家族参数不能套到V2，插拔模块也不等于论文设备已装全部功能。", "用于当前产品配置、模块和兼容调研，非V2证据。", "C", "official family-page boundary"),
        param("MINDRAY-EPM10-C010", "MAUDE精确品牌查询阴性", "精确品牌查询无匹配；不是不存在证明，也不证明V2或其他版本无不良事件", "E06", "Negative query boundary", "No matches in executed exact-brand query; not proof of absence", "查询阴性只说明该次执行结果，不能用来宣称V2无召回或无不良事件。", "用于上市后检索口径和未知项保留。", "B", "maude negative query"),
        param("MINDRAY-EPM10-C011", "监管与论文版本链", "K191769基础平台、K200015 V2、K260098后续补充和当前ePM 10M家族分层，不能互相替代", "E03", "Regulatory and tested versions", "K191769; K200015; K260098; current ePM 10M/12M/15M", "监管链存在不等于实际技术代际相同；论文只绑定K200015 V2。", "用于证据绑定、版本管理和后续研究设计。", "A"),
        param("MINDRAY-EPM10-C012", "未解决证据缺口", "V2原始IFU、完整设置、序列号、原始事件、V&V、准确度、版本级MAUDE和专利仍缺", "E04", "Open evidence gaps", "Need original V2 IFU, unit serial/configuration, raw events, validation documents and model-specific evidence", "现有论文和监管材料不能替代V2原始IFU与独立验证；未知项不填猜测值。", "用于后续研究队列和证据完整性管理。", "B", "open research gap"),
    ]

    package = {
        "schema": "flagship-002.research-package.v1",
        "contract_compatibility": {"contract_version": "flagship-001.contract.v1", "ui_schema": "flagship-001.ui.v1", "note": "New evidence-traceable dossier for Mindray ePM10"},
        "product_id": "FLAGSHIP-001-13", "slug": "mindray-epm10", "generated_at": NOW,
        "title_zh": base["title_zh"], "title_en": base["title_en"],
        "executive_summary_zh": "ePM10新档锁定UDI 06936415927196与K200015 V2。论文VT检出44/57=77.2%，高优先级假报警324/205h=1.58/h，仅属同步ECG回放。当前ePM 10M/12M/15M和K260098后续补充不用于解释V2。精确品牌MAUDE查询无匹配，只作查询阴性。",
        "technical_intro_zh": [
            "ePM10是Mindray模块化患者监护仪。K191769给出基础平台，K200015与论文V2一致，UDI确认身份和MR Unsafe。",
            "论文的44/57与1.58/h必须绑定V2、设置和同步ECG回放，不能归到当前ePM 10M或iPM12。",
            "当前家族页面、K260098后续补充和精确品牌MAUDE阴性分别记录。V2原始IFU和独立验证仍是主要缺口。",
        ],
        "identity": base["identity"],
        "key_parameters": params,
        "components": [
            {"component": "ePM10 host", "role": "显示、报警、数据管理和网络；V2为论文软件", "source_ids": ["E01", "E04"], "grade": "A/B"},
            {"component": "ePM 10M/12M/15M current family", "role": "当前系列和插拔模块，非V2证明", "source_ids": ["E05"], "grade": "C"},
            {"component": "Power supply / battery", "role": "当前家族可选电池与运输配置，具体订单待核", "source_ids": ["E05"], "grade": "C"},
        ],
        "technology_timeline": [
            {"date": "2019-10-31", "event": "K191769基础平台清除", "source_ids": ["E02"], "grade": "A"},
            {"date": "2020-06-08", "event": "K200015 V2决定，与论文日期一致", "source_ids": ["E03"], "grade": "A"},
            {"date": "2024-02-12", "event": "V2台架论文发表", "source_ids": ["E04"], "grade": "B"},
            {"date": "2026-05-20", "event": "K260098后续补充记录", "source_ids": ["E07"], "grade": "A"},
        ],
        "fda_documents": [
            {"doc_id": "K191769", "type": "regulatory_original", "url": SOURCES[1]["url"], "key_pages": [{"page": 1, "excerpt": "Base platform, indications and patient limitations"}], "source_id": "E02"},
            {"doc_id": "K200015", "type": "regulatory_original", "url": SOURCES[2]["url"], "key_pages": [{"page": 3, "excerpt": "V2 indications and environment; neonatal arrhythmia; not helicopter/ambulance/home"}], "source_id": "E03"},
            {"doc_id": "K260098", "type": "regulatory_record", "url": SOURCES[6]["url"], "key_pages": [{"page": None, "excerpt": "Later ePM-series supplement, not V2 evidence"}], "source_id": "E07"},
        ],
        "clinical_evidence": {
            "direct_model_bench": {"source_ids": ["E04"], "software": "V2", "detected_vt": 44, "missed_vt": 13, "sensitivity": "44/57 = 77.2% (paper displays 77%)", "false_alarms": 324, "patient_hours": 205, "false_alarms_per_patient_hour": 1.58, "false_alarm_types": {"VT": 36, "VF_VT": 106, "NSVT": 173, "AVR": 0, "Asystole": 9, "VRUN": 0}, "boundary": "Synchronized ECG playback; GE-funded; not iPM12 or clinical outcome"},
            "direct_clinical_outcomes": [],
        },
        "publications": {"direct": [{"pmcid": "PMC11096657", "title": "Performance comparison of 6 in-hospital patient monitoring systems in the detection and alarm of ventricular cardiac arrhythmias", "type": "exact-model bench study", "relation": "ePM10 V2 only; not iPM12 or current ePM 10M", "source_ids": ["E04"], "url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC11096657/"}], "background": [], "status": "One exact-model bench paper; no direct clinical outcome study established"},
        "postmarket": base["postmarket"],
        "competitor_comparison": [{"status": "pending; no same-configuration head-to-head clinical comparison", "note": "Do not compare V2 with iPM12 or current family as if software/settings were identical"}],
        "rd_questions": [
            {"question": "44/57和1.58/h能证明ePM10临床性能吗？", "core_finding": "只能证明V2在指定回放中的表现。需要原始事件、设置和独立验证，不能归到iPM12或临床结局。", "source_ids": ["E04"]},
            {"question": "K191769/K200015/K260098与当前家族如何区分？", "core_finding": "基础平台、V2、后续补充和当前ePM 10M分别记录，不能用当前家族页面解释V2论文结果。", "source_ids": ["E02", "E03", "E05", "E07"]},
            {"question": "MAUDE无匹配是否证明无事件？", "core_finding": "不是。精确品牌查询无匹配只是该次阴性结果，不证明无不良事件或召回。", "source_ids": ["E06"]},
        ],
        "presentation_tiers": {
            "executive_30s": "ePM10身份和V2已锁定。论文为V2：44/57 VT、324/205h=1.58/h，属回放。当前ePM 10M和后续补充另列；MAUDE无匹配仅作查询阴性。",
            "technical_5min": "读UDI、K191769/K200015/K260098、论文设置与结果、家族页面边界、MAUDE阴性及后续IFU需求。",
            "deep_20min": "展开监管与软件版本、研究设计、V2与当前家族差异、查询阴性和后续验证任务。完整深读见 docs/flagship-001/13-MINDRAY-EPM10/deep-read-20min.md",
        },
        "unknowns": list(base["open_items"]),
        "conflicts": base["conflicts"],
        "boundaries": [
            "V2、当前ePM 10M/12M/15M和K260098不得混用。",
            "44/57与1.58/h仅为指定ECG回放设置，不是临床发生率或iPM12性能。",
            "NIBP或其他模块没有直接论文证据时不推断。",
            "MAUDE无匹配不是不存在证明。",
            "第三方或当前家族规格不能替代V2原始IFU。",
            "当前更新不代表生产部署、线上发布或PDF重生成。",
        ],
        "media_index_ref": base["media_index_ref"],
        "evidence_claims_ref": "evidence-claims-v1.json",
        "phase-ii-agent02_upgrade": {
            "evidence_cutoff": CUTOFF,
            "baseline": {"sources": 0, "key_parameters": 0, "direct_model_publications": 0},
            "current": {"sources": len(SOURCES), "key_parameters": len(params), "direct_model_publications": 1},
            "resolved": ["精确UDI", "V2监管身份", "论文设置与结果", "当前家族隔离", "MAUDE阴性边界"],
            "not_claimed": ["生产部署", "ePM10临床性能已由论文证明", "V2原始IFU已取得", "MAUDE无匹配即无事件", "全部未知项关闭"],
        },
    }

    media = {
        "schema": "flagship-002.media-index.v1", "product_id": "FLAGSHIP-001-13", "slug": "mindray-epm10",
        "generated_at": NOW, "status": "no_verified_product_image_in_this_round", "images": [],
        "boundary": "No manufacturer image was extracted and verified in this round; do not invent image URLs or reuse another model's image.",
    }
    BASE.parent.mkdir(parents=True, exist_ok=True)
    BASE.write_text(json.dumps(base, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    PACKAGE.write_text(json.dumps(package, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    MEDIA.write_text(json.dumps(media, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(package["phase-ii-agent02_upgrade"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
