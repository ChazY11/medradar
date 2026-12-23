#!/usr/bin/env python3
"""Build the Philips IntelliVue MX430 dossier and research package idempotently."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "docs/data/flagship/12-PHILIPS-MX430.json"
PACKAGE = ROOT / "docs/data/flagship/12-PHILIPS-MX430.research-package-v1.json"
MEDIA = ROOT / "docs/data/flagship/12-PHILIPS-MX430.media-index.json"
NOW = "2026-12-23T07:00:00+08:00"
CUTOFF = "2026-12-23"

SOURCES = [
    {"id": "P01", "title": "FDA recall Z-3249-2024 — IntelliVue MX400/MX430/MX450/MX500/MX550", "url": "https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfres/res.cfm?id=209932", "publisher": "FDA", "grade": "A", "evidence_grade": "A", "type": "recall_original", "note": "MX430 866061，UDI-DI 00884838057562。2024-08-30发起，Open, Classified；545台。仅2024-04-26后出货设备，接地螺栓断裂导致接地丧失；FDA determined cause Nonconforming Material/Component。"},
    {"id": "P02", "title": "FDA K161531 original 510(k) — IntelliVue Rev.M.0 Alarm Advisor", "url": "https://www.accessdata.fda.gov/cdrh_docs/pdf16/K161531.pdf", "publisher": "FDA", "grade": "A", "evidence_grade": "A", "type": "regulatory_original", "note": "2016-07-01决定，含MX430。Rev.M.0新增Alarm Advisor与可配置QRS音源；Alarm Advisor不自动推荐或修改限值。功能/回归测试通过，无重大技术特性变化。"},
    {"id": "P03", "title": "FDA K182979 original 510(k) — IntelliVue X3 and MX100 platform", "url": "https://www.accessdata.fda.gov/cdrh_docs/pdf18/K182979.pdf", "publisher": "FDA", "grade": "A", "evidence_grade": "A", "type": "regulatory_original", "note": "2019-11-19决定，含MX430与Multi-Measurement Module X3。用于平台代际区分，不把X3或MX850的变化直接归到M.04.00-149。"},
    {"id": "P04", "title": "PMC11096657 — six-monitor arrhythmia alarm comparison, IntelliVue MX430", "url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC11096657/", "publisher": "Journal of Clinical Monitoring and Computing / PubMed Central", "grade": "B", "evidence_grade": "B", "type": "exact_model_bench_study", "note": "MX430 M.04.00-149；QRS threshold 0.15 mV、ASY max 4 s、VT rate 100 bpm、VT length 6 PVCs。43/57 VT（75%）；304次高优先级假报警/205患者小时=1.48/h。GE资助及作者利益冲突；同步ECG回放。"},
    {"id": "P05", "title": "PMC12007952 — NIBP range and determination-time comparison, IntelliVue MX430", "url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC12007952/", "publisher": "Medical Devices: Evidence and Research / PubMed Central", "grade": "B", "evidence_grade": "B", "type": "exact_model_bench_study", "note": "MX430 determination time 48.88±3.03 s，median 50.56 [45.38–50.70]。30 mmHg收缩压和240 bpm各有一次失败。每型号仅一台、仿真研究、未评价准确性；GE资助。"},
    {"id": "P06", "title": "FDA MAUDE MDR 21112041 — MX430 speaker malfunction", "url": "https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfmaude/detail.cfm?mdrfoi__id=21112041&pc=MWI", "publisher": "FDA", "grade": "A", "evidence_grade": "A", "type": "maude_case_original", "note": "866061，UDI 00884838057562。扬声器故障并显示speaker malfunction；厂商确认iv2-flex mechasy loudspeaker assembly需更换。事件时未用于患者，无不良事件报告。"},
    {"id": "P07", "title": "openFDA MAUDE exact-brand query INTELLIVUE MX430 PATIENT MONITOR", "url": "https://api.fda.gov/device/event.json?search=device.brand_name:%22INTELLIVUE%20MX430%20PATIENT%20MONITOR%22&limit=1", "publisher": "FDA openFDA", "grade": "B", "evidence_grade": "B", "type": "maude_query", "note": "2026-12-09快照total=23。总数不是故障率，需逐条按UDI/型号/软件复核；扬声器个案是其中一条。"},
    {"id": "P08", "title": "Pioneer Biomedical MX430 technical specifications (third-party aftermarket page)", "url": "https://patientmonitors.prescottsmed.com/product/mx430-intellivue-monitor/", "publisher": "Pioneer Biomedical（非原厂）", "grade": "D", "evidence_grade": "D", "type": "aftermarket_specification_candidate", "note": "第三方规格候选：12英寸1280×800、约6.6 kg、<70 W、0–40°C、IP21、fanless、DVI-I/Ethernet/USB 2.0。仅作线索，未替代Philips原始IFU。"},
]


def param(claim_id: str, name: str, value: str, source_id: str, section: str,
          excerpt: str, explanation: str, relevance: str, grade: str,
          status: str = "fact", page: int | None = None, uncertainty: str = "") -> dict:
    source = next(s for s in SOURCES if s["id"] == source_id)
    return {
        "parameter": name, "value": value, "applies_to": "IntelliVue MX430" if source_id not in {"P04", "P08"} else ("MX430 / M.04.00-149" if source_id == "P04" else "Third-party specification candidate"),
        "condition": source["title"] + (f"，物理页{page}" if page else ""), "source_ids": [source_id],
        "evidence_grade": grade, "status": status, "claim_id": claim_id,
        "parameter_name_en": section, "applicable_model": "Philips IntelliVue MX430" if source_id != "P04" else "MX430 M.04.00-149 only",
        "applicable_conditions": f"{source_id}" + (f" p{page}" if page else "") + f"；{section}",
        "primary_source_id": source_id, "primary_source_url": source["url"] + (f"#page={page}" if page else ""),
        "source_type": source["type"], "document_title": source["title"],
        "document_version": "2016 / K161531" if source_id == "P02" else ("2019 / K182979" if source_id == "P03" else "M.04.00-149" if source_id == "P04" else None),
        "page_number": page, "section": section, "original_excerpt": excerpt,
        "chinese_explanation": explanation, "verification_status": "verified" if status == "fact" else "verified_with_limitations",
        "verified_at": CUTOFF, "secondary_sources": [], "uncertainty": uncertainty, "engineering_relevance": relevance,
    }


def main() -> None:
    base = {
        "schema_version": "flagship-001.product.v1", "generated_at": NOW,
        "product_id": "FLAGSHIP-001-12", "title_zh": "Philips IntelliVue MX430 模块化患者监护仪",
        "title_en": "Philips IntelliVue MX430 Modular Patient Monitor",
        "status": "New dossier: exact model 866061 and UDI locked; Rev.M.0/X3/M.04.00-149 separated; arrhythmia/NIBP bench studies, recall and speaker case recorded",
        "identity": {
            "manufacturer": "Philips Medizin Systeme Boeblingen GmbH / Philips",
            "brand": "IntelliVue MX430", "product_family": "IntelliVue MX patient monitors",
            "specific_model": "866061", "catalog_number": "866061", "udi_di": "00884838057562",
            "product_code": "MWI", "regulatory_chain": ["K161531 Rev.M.0", "K182979 X3"],
            "paper_tested_configuration": {"model": "866061", "software": "M.04.00-149", "source_ids": ["P04"]},
            "source_ids": ["P01", "P02", "P03", "P04"],
        },
        "regulatory": {
            "current_identity": {"catalog": "866061", "udi_di": "00884838057562", "source_ids": ["P01"]},
            "rev_m0": {"k": "K161531", "changes": ["Alarm Advisor", "configurable QRS tone source"], "source_ids": ["P02"]},
            "x3": {"k": "K182979", "source_ids": ["P03"]},
            "boundary": "K161531/K182979是监管版本链；M.04.00-149是论文受试软件，不与Rev.M.0、X3或MX850混写。MAUDE中的K090785字段不作为MX430专属清除依据。",
        },
        "sources": SOURCES,
        "open_items": [
            "M.04.00-149原始IFU、发布说明和报警默认值/全部设置",
            "论文受试MX430的序列号、导联、附件、原始事件与漏检记录",
            "NIBP原始数据、袖带型号和多台设备重复验证；准确性而非仅出值",
            "M.04与Rev.M.0/X3的实际技术变更和V&V资料",
            "MAUDE按UDI/软件版本逐条审计、召回序列映射、专利和同口径竞品",
        ],
        "postmarket": {
            "maude": {"query": "device.brand_name:\"INTELLIVUE MX430 PATIENT MONITOR\"", "total": 23, "case": {"mdr_report_key": "21112041", "topic": "iv2-flex mechasy loudspeaker assembly defective; replaced; no patient adverse event", "source_ids": ["P06"]}, "caveat": "23条为品牌查询快照，不是故障率；单例无患者不良事件不代表无风险"},
            "recalls": [{"number": "Z-3249-2024", "initiated": "2024-08-30", "posted": "2024-09-25", "status": "Open, Classified", "quantity": 545, "scope": "仅2024-04-26后出货MX400–550；接地螺栓断裂，非所有M.04设备", "fda_cause": "Nonconforming Material/Component", "source_ids": ["P01"]}],
            "source_ids": ["P01", "P06", "P07"],
        },
        "recalls": [{"number": "Z-3249-2024", "quantity": 545, "status": "Open, Classified", "source_ids": ["P01"]}],
        "postmarket_maude": {"query": "device.brand_name:\"INTELLIVUE MX430 PATIENT MONITOR\"", "total": 23, "caveat": "report counts not incidence; case review required", "source_ids": ["P07"]},
        "research_package_ref": "docs/data/flagship/12-PHILIPS-MX430.research-package-v1.json",
        "media_index_ref": "docs/data/flagship/12-PHILIPS-MX430.media-index.json",
        "conflicts": [
            {"topic": "M.04.00-149与Rev.M.0/X3", "detail": "论文软件为M.04.00-149；K161531为Rev.M.0，K182979为X3。不能用Rev.M.0或X3变化解释论文结果，也不能把MX850规格移植到MX430。"},
            {"topic": "MAUDE K090785字段", "detail": "P06事件页含K090785，但该文件是另一MRI监护系统，不作为MX430专属清除依据；身份以866061/UDI及K161531/K182979为准。"},
        ],
    }

    params = [
        param("PHILIPS-MX430-C001", "精确型号与UDI", "866061；UDI-DI 00884838057562；MWI；Product Code MWI", "P01", "Model / UDI identity", "IntelliVue Patient Monitor MX430, 866061, UDI-DI: 00884838057562", "型号和UDI由FDA召回原件直接确认，不依赖经销商页面。", "用于产品主数据、召回匹配和配置追溯。", "A"),
        param("PHILIPS-MX430-C002", "Rev.M.0 Alarm Advisor", "K161531：Alarm Advisor结合趋势与限值窗口，支持试用新限值和查看既有违规；不自动推荐或自动修改限值；可配置QRS音源", "P02", "Software modifications", "Alarm Advisor shows the effect the new alarm limit would have had on the occurred alarm limit violations ... does not propose any specific alarm limit values ... does not make any automatic alarm limit changes", "Alarm Advisor是辅助评估工具，不是自动报警优化算法。K161531功能/回归测试通过。", "用于报警工作流、临床决策支持和版本差异分析。", "A", page=103),
        param("PHILIPS-MX430-C003", "X3平台身份", "K182979于2019-11-19决定，覆盖MX430与Multi-Measurement Module X3；与M.04.00-149及MX850分别处理", "P03", "X3 regulatory platform", "IntelliVue Patient Monitors MX100, MX400, MX430, MX450, MX500, MX550, MX700, MX800, MP5, MP5SC, Multi-Measurement Module X3", "X3是后续平台证据，但论文软件为M.04.00-149。版本关系不能靠名称推断。", "用于平台代际、模块兼容和监管变更分析。", "A"),
        param("PHILIPS-MX430-C004", "第三方物理规格候选", "12英寸TFT XGA 1280×800、最多6波形；约6.6 kg（含电池）；<70 W；0–40°C、15–95%RH、IP21；fanless", "P08", "Aftermarket specification candidate", "12-inch TFT LCD, XGA (1280×800), up to six simultaneous waveform displays; weight approx. 6.6 kg; power 100–240 VAC, <70 W; operating environment 0–40 °C; 15–95% RH; IP21 splash-resistant housing", "这是第三方售后规格，不是Philips原始IFU。仅作待核参数，不能升级为A级。", "用于结构、散热、便携与维护调研，待原厂TDS/IFU复核。", "D", "aftermarket specification candidate", uncertainty="未取得Philips原始规格书，数值需复核。"),
        param("PHILIPS-MX430-C005", "论文受试配置", "M.04.00-149；QRS threshold 0.15 mV；ASY delay最大4 s；VT rate 100 bpm；VT length 6 PVCs", "P04", "Tested software and alarm settings", "IntelliVue MX430 with software version M.04.00-149; asystole duration maximum value 4 seconds; VT rate 100; VT length 6", "ASY延时在MX430上最大只能设4秒，与其他设备5秒不同，比较时不能忽略。", "用于台架复现、报警设置和跨设备可比性。", "B", "exact-model test condition"),
        param("PHILIPS-MX430-C006", "VT检出表现", "43/57次VT事件检出，灵敏度约75.4%（论文显示75%）；14次未检出", "P04", "VT sensitivity", "IntelliVue MX430 detected 43 of 57 VT events; sensitivity 75%", "这是M.04.00-149在同步回放中的事件级检出，不能归给MX850或其他软件版本。", "用于算法台架、漏检分析和版本差异验证。", "B", "exact-model bench result"),
        param("PHILIPS-MX430-C007", "高优先级假报警", "304次/205患者小时=1.48/h；VT 5、VF/VT 1、NSVT 117、AVR 180、Asystole 1、VRUN 0", "P04", "High-severity false alarms", "IntelliVue MX430: 304 high-priority false alarms over 205 patient-hours = 1.48 per patient-hour; VT 5, VF/VT 1, NSVT 117, AVR 180, Asystole 1, VRUN 0", "假报警数和暴露量保持原文口径，仅属M.04.00-149在该回放集与设置的表现。", "用于误报分型、噪声鲁棒性与阈值验证。", "B", "exact-model bench result"),
        param("PHILIPS-MX430-C008", "研究设计与外推限制", "六款设备同步ECG回放；GE资助并存在作者利益关系；不能归到MX850或真实临床结局", "P04", "Study design and limitations", "The study used synchronized ECG playback and a patient-monitor test system; GE funded the study and author conflicts were declared", "回放条件、设置和利益关系均需保留，不能把结果写成MX430临床安全性或MX850性能。", "用于证据分级、试验设计和独立复验。", "B", "bench-study limitation"),
        param("PHILIPS-MX430-C009", "NIBP测定时间", "48.88±3.03 s；median 50.56 s [45.38–50.70]；与B125参照比较p=0.0002", "P05", "Determination time", "IntelliVue MX430: 48.88±3.03 s; median 50.56 [45.38–50.70]; p=0.0002", "这是仿真条件下出值时间，不是临床响应时间，也不等于测量准确性。", "用于NIBP工作流、测定速度与报警响应评估。", "B", "exact-model bench result"),
        param("PHILIPS-MX430-C010", "NIBP极值可靠性", "30 mmHg收缩压一次失败；240 bpm一次失败；其他中区间表现依原文；未评价准确性", "P05", "Range reliability", "IntelliVue MX430 (one failure at 30 mmHg); one failure at 240 bpm; the analysis did not assess/validate accuracy as an outcome", "只记录出值成功/失败，不把结果写成测量误差或全人群可靠性。每型号仅一台。", "用于极值仿真、失败模式与重复验证设计。", "B", "exact-model bench result"),
        param("PHILIPS-MX430-C011", "NIBP研究限制", "每型号一台设备、仿真研究、无准确性结局；GE资助；数据未公开", "P05", "Study limitations", "This analysis included measurements from one NIBP device for each model rather than an average from multiple devices; did not assess/validate accuracy; study funded by GE Healthcare", "不能把出值可靠性当准确度，也不能把单台结果外推到所有MX430。", "用于证据等级、独立重复和准确度研究设计。", "B", "bench-study limitation"),
        param("PHILIPS-MX430-C012", "接地螺栓召回", "Z-3249-2024；545台；仅2024-04-26后出货；接地螺栓断裂导致接地丧失；Nonconforming Material/Component", "P01", "Recall scope and root cause", "Only MX400-550 devices shipped after 26-April-2024 are affected; one IntelliVue power supply with a broken ground bolt; loss of electrical grounding; FDA determined cause Nonconforming Material/Component", "召回是特定出货批次的制造/组件问题，不是所有M.04.00-149设备或软件性能结论。", "用于电源接地、生产质量、EMC安全和批次追溯。", "A"),
        param("PHILIPS-MX430-C013", "MAUDE扬声器个案与总数", "品牌快照total=23；一例iv2-flex扬声器组件缺陷并更换；事件时未用于患者，无不良事件报告", "P06", "MAUDE case and query", "A good faith effort attempt confirmed that the device did not produce sound and speaker malfunction inop was displayed; iv2-flex mechasy loudspeaker assembly was defective and needed to be replaced; there was no adverse event reported", "个案与总数都需保留；无患者事件不等于无设备问题，23条也不等于故障率。", "用于扬声器、报警可用性、备件和上市后审查。", "A"),
        param("PHILIPS-MX430-C014", "软件版本与证据分层", "K161531 Rev.M.0、K182979 X3、论文M.04.00-149、MX850不得混作同一软件配置", "P02", "Regulatory-versus-tested versions", "K161531 Rev.M.0; K182979 X3; PMC11096657 M.04.00-149", "监管版本链和论文测试版本分层，不能用版本名猜测技术关系或把MX850结果移植到MX430。", "用于证据绑定、版本管理和跨型号审查。", "A"),
        param("PHILIPS-MX430-C015", "模块化与显示/运输", "第三方候选：支持MMS/X2及扩展、内置手柄、可选电池约4h、DVI-I/Ethernet/USB 2.0、被动无风扇散热", "P08", "Modular flexibility and transport", "Supports Multi-Measurement Modules (MMS), IntelliVue X2 transport servers, Measurement Server Extensions; built-in handle; optional rechargeable battery approx. 4-hour runtime; fanless passive cooling", "模块和电池选项不是默认随附，且来自第三方售后页，需原厂配置和兼容性清单复核。", "用于模块BOM、运输、感染控制和接口设计调研。", "D", "aftermarket specification candidate"),
        param("PHILIPS-MX430-C016", "未解决证据缺口", "M.04.00-149原始IFU、完整设置、序列号、原始事件、V&V、准确度、MAUDE版本分层和专利仍缺", "P04", "Open evidence gaps", "Need original M.04.00-149 IFU, unit serial/configuration, raw events, validation documents and model-specific evidence", "现有论文和监管材料不能替代M.04.00-149原始IFU和独立验证；未知项不填猜测值。", "用于后续研究队列和证据完整性管理。", "B", "open research gap"),
    ]

    package = {
        "schema": "flagship-002.research-package.v1",
        "contract_compatibility": {"contract_version": "flagship-001.contract.v1", "ui_schema": "flagship-001.ui.v1", "note": "New evidence-traceable dossier for Philips IntelliVue MX430"},
        "product_id": "FLAGSHIP-001-12", "slug": "philips-mx430", "generated_at": NOW,
        "title_zh": base["title_zh"], "title_en": base["title_en"],
        "executive_summary_zh": "MX430（866061，UDI 00884838057562）新档区分Rev.M.0、X3和论文M.04.00-149。论文VT检出43/57=75.4%，高优先级假报警304/205h=1.48/h，仅属同步ECG回放。NIBP测定48.88s，30 mmHg与240 bpm各一次失败。召回545台为特定出货批次；MAUDE总数23及扬声器个案均不作故障率。",
        "technical_intro_zh": [
            "MX430是IntelliVue模块化患者监护仪。精确型号866061和UDI由FDA召回原件确认。K161531给出Rev.M.0 Alarm Advisor，K182979覆盖X3，论文则使用M.04.00-149。",
            "论文的43/57和1.48/h必须绑定软件、设置和同步ECG回放，不能归到MX850或真实临床结局。NIBP研究提供出值时间和极值可靠性，但未评价准确性。",
            "召回、MAUDE总数和扬声器组件个案分别按原始来源保存。第三方物理规格只作D级候选，不冒充Philips原始IFU。",
        ],
        "identity": base["identity"],
        "key_parameters": params,
        "components": [
            {"component": "MX430 host 866061", "role": "显示、报警、数据管理和网络；M.04.00-149为论文软件", "source_ids": ["P01", "P04"], "grade": "A/B"},
            {"component": "X2 / MMS and extensions", "role": "可选测量模块与运输扩展，非默认配置", "source_ids": ["P03", "P08"], "grade": "A/D"},
            {"component": "iv2-flex mechasy loudspeaker assembly", "role": "报警扬声器组件；个案确认缺陷并更换", "source_ids": ["P06"], "grade": "A"},
            {"component": "Power supply / ground bolt", "role": "2024-04-26后出货的特定召回批次", "source_ids": ["P01"], "grade": "A"},
        ],
        "technology_timeline": [
            {"date": "2016-07-01", "event": "K161531 Rev.M.0 Alarm Advisor与QRS音源", "source_ids": ["P02"], "grade": "A"},
            {"date": "2019-11-19", "event": "K182979 X3平台", "source_ids": ["P03"], "grade": "A"},
            {"date": "2024-02-12", "event": "M.04.00-149台架论文发表", "source_ids": ["P04"], "grade": "B"},
            {"date": "2024-08-30", "event": "Z-3249-2024接地螺栓召回发起", "source_ids": ["P01"], "grade": "A"},
            {"date": "2025-04-13", "event": "NIBP range/determination-time论文发表", "source_ids": ["P05"], "grade": "B"},
        ],
        "fda_documents": [
            {"doc_id": "K161531", "type": "regulatory_original", "url": SOURCES[1]["url"], "key_pages": [{"page": 103, "excerpt": "Alarm Advisor trial limits and no automatic recommendation/change"}, {"page": 107, "excerpt": "Functional/regression tests and alarm standard verification"}], "source_id": "P02"},
            {"doc_id": "K182979", "type": "regulatory_original", "url": SOURCES[2]["url"], "key_pages": [{"page": 1, "excerpt": "X3 and MX100/MX430 platform identity"}], "source_id": "P03"},
            {"doc_id": "Z-3249-2024", "type": "recall_original", "url": SOURCES[0]["url"], "key_pages": [{"page": None, "excerpt": "545 devices after 2024-04-26; ground bolt; nonconforming material/component"}], "source_id": "P01"},
            {"doc_id": "MDR 21112041", "type": "maude_case_original", "url": SOURCES[5]["url"], "key_pages": [{"page": None, "excerpt": "Speaker assembly defect confirmed and replaced; no patient adverse event"}], "source_id": "P06"},
        ],
        "clinical_evidence": {
            "direct_model_bench_arrhythmia": {"source_ids": ["P04"], "software": "M.04.00-149", "detected_vt": 43, "missed_vt": 14, "sensitivity": "43/57 = 75.4% (paper displays 75%)", "false_alarms": 304, "patient_hours": 205, "false_alarms_per_patient_hour": 1.48, "false_alarm_types": {"VT": 5, "VF_VT": 1, "NSVT": 117, "AVR": 180, "Asystole": 1, "VRUN": 0}, "boundary": "Synchronized ECG playback; GE-funded; not MX850 or clinical outcome"},
            "direct_model_bench_nibp": {"source_ids": ["P05"], "determination_time_s": 48.88, "determination_time_sd_s": 3.03, "median_s": 50.56, "median_range_s": [45.38, 50.70], "low_systolic_failure_mmHg": 30, "high_pr_failure_bpm": 240, "accuracy_evaluated": False, "devices_per_model": 1, "boundary": "Simulation and one device per model; not accuracy or clinical validation"},
            "direct_clinical_outcomes": [],
        },
        "publications": {
            "direct": [
                {"pmcid": "PMC11096657", "title": "Performance comparison of 6 in-hospital patient monitoring systems in the detection and alarm of ventricular cardiac arrhythmias", "type": "exact-model bench study", "relation": "M.04.00-149 only; not MX850", "source_ids": ["P04"], "url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC11096657/"},
                {"pmcid": "PMC12007952", "title": "Systolic Pressure and Pulse Rate Range Performance Comparison of Seven Non-Invasive Blood Pressure Monitors", "type": "exact-model simulation study", "relation": "MX430 NIBP range/time; not accuracy validation", "source_ids": ["P05"], "url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC12007952/"},
            ],
            "background": [],
            "status": "Two exact-model bench papers; no direct clinical outcome study established",
        },
        "postmarket": base["postmarket"],
        "competitor_comparison": [{"status": "pending; no same-configuration head-to-head clinical comparison", "note": "Six-monitor paper and NIBP comparison are simulations with funding links; do not rank MX850 or claim clinical superiority"}],
        "rd_questions": [
            {"question": "43/57和1.48/h能证明MX430临床性能吗？", "core_finding": "只能证明M.04.00-149在指定回放中的表现。需要原始事件、设置和独立验证，不能归到MX850或临床结局。", "source_ids": ["P04"]},
            {"question": "Rev.M.0/X3与M.04.00-149如何区分？", "core_finding": "K161531和K182979提供监管版本证据，论文是M.04.00-149。不能把Alarm Advisor、X3或MX850功能直接归到论文配置。", "source_ids": ["P02", "P03", "P04"]},
            {"question": "NIBP出值时间/极值失败与准确度是什么关系？", "core_finding": "研究只评价出值与速度，不评价准确性；每台型号一台、仿真、GE资助，需要多台与准确度研究。", "source_ids": ["P05"]},
            {"question": "MAUDE总数与扬声器个案如何解释？", "core_finding": "23条是品牌查询快照，扬声器组件个案确认并更换，均不是故障率。召回另为特定出货批次的接地组件问题。", "source_ids": ["P01", "P06", "P07"]},
        ],
        "presentation_tiers": {
            "executive_30s": "MX430身份866061/UDI已锁定。论文为M.04.00-149：43/57 VT、304/205h=1.48/h，属回放。NIBP 48.88s，极值各一次失败。召回545台、MAUDE 23与扬声器个案均不作故障率。",
            "technical_5min": "读Rev.M.0/X3/M.04版本、VT/假报警分型、NIBP时间/极值、第三方物理候选、接地召回与扬声器个案。",
            "deep_20min": "展开监管与软件版本、研究设计、准确率与出值区别、召回批次、MAUDE个案及后续IFU/验证任务。完整深读见 docs/flagship-001/12-PHILIPS-MX430/deep-read-20min.md",
        },
        "unknowns": list(base["open_items"]),
        "conflicts": base["conflicts"],
        "boundaries": [
            "M.04.00-149、Rev.M.0、X3和MX850不得混用。",
            "43/57与1.48/h仅为指定ECG回放设置，不是临床发生率或MX850性能。",
            "NIBP研究评价出值与速度，不评价准确性。",
            "召回按2024-04-26后出货批次；MAUDE总数和个案均不是故障率。",
            "第三方物理规格仅作D级候选，不冒充Philips原始IFU。",
            "当前更新不代表生产部署、线上发布或PDF重生成。",
        ],
        "media_index_ref": base["media_index_ref"],
        "evidence_claims_ref": "evidence-claims-v1.json",
        "phase-ii-agent02_upgrade": {
            "evidence_cutoff": CUTOFF,
            "baseline": {"sources": 0, "key_parameters": 0, "direct_model_publications": 0},
            "current": {"sources": len(SOURCES), "key_parameters": len(params), "direct_model_publications": 2},
            "resolved": ["精确UDI", "Rev.M.0/X3监管链", "M.04.00-149论文配置", "VT/假报警分型", "NIBP时间/极值", "召回与MAUDE边界"],
            "not_claimed": ["生产部署", "MX430临床性能已由论文证明", "M.04.00-149原始IFU已取得", "召回覆盖所有M.04设备", "全部未知项关闭"],
        },
    }

    media = {
        "schema": "flagship-002.media-index.v1", "product_id": "FLAGSHIP-001-12", "slug": "philips-mx430",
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
