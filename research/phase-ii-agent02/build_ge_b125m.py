#!/usr/bin/env python3
"""Build the GE HealthCare B125M dossier and research package idempotently."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "docs/data/flagship/11-GE-B125M.json"
PACKAGE = ROOT / "docs/data/flagship/11-GE-B125M.research-package-v1.json"
MEDIA = ROOT / "docs/data/flagship/11-GE-B125M.media-index.json"
NOW = "2026-12-23T06:30:00+08:00"
CUTOFF = "2026-12-23"

SOURCES = [
    {"id": "G01", "title": "openFDA UDI B125M VSP4 ATO MODEL — catalog 6160000-104", "url": "https://api.fda.gov/device/udi.json?search=brand_name:B125M&limit=20", "publisher": "FDA openFDA", "grade": "A", "evidence_grade": "A", "type": "udi_registry", "note": "UDI-DI 00195278490247；B125M VSP4 ATO MODEL；catalog 6160000-104；K242562；MR Unsafe；Rx；非无菌、非一次性；公开版本2026-06-22。"},
    {"id": "G02", "title": "FDA K213490 original 510(k) — B1x5M/B1x5P platform", "url": "https://www.accessdata.fda.gov/cdrh_docs/pdf21/K213490.pdf", "publisher": "FDA", "grade": "A", "evidence_grade": "A", "type": "regulatory_original", "note": "2022-04-01决定。包含B125M；以K201941 B125/B105为主predicate。新增NMT及软件/网络/网络安全变化；无临床研究表明实质等同；不用于MRI。"},
    {"id": "G03", "title": "FDA K242562 original 510(k) — B1x5M/B1x5P with BIS and software changes", "url": "https://www.accessdata.fda.gov/cdrh_docs/pdf24/K242562.pdf", "publisher": "FDA", "grade": "A", "evidence_grade": "A", "type": "regulatory_original", "note": "2025-07-09决定。以K213490为主predicate。新增E-BIS及麻醉设备连接、EWS、独立低优先级报警设置、定制通知、NMT/呼吸报警UI、Venous Stasis、手势暂停、网络打印等；Trim-knob移除，显示不变。"},
    {"id": "G04", "title": "PMC11096657 — Comparative evaluation of arrhythmia alarms in six patient monitors", "url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC11096657/", "publisher": "Journal of Clinical Monitoring and Computing / PubMed Central", "grade": "B", "evidence_grade": "B", "type": "exact_model_bench_study", "note": "B125M受试配置为EK-Pro v14、VSP 3.0；Normal QRS threshold约0.3 mV、asystole delay 5 s、VT rate 100 bpm、VT length 6 PVCs。56/57 VT检出、20次高优先级假报警约0.10/患者小时。GE资助及作者利益冲突；同步ECG回放，不是临床结局。"},
    {"id": "G05", "title": "GE HealthCare B1x5M brochure JB00339XE — VSP 3.0 not available in the U.S.", "url": "https://www.anandic.com/fileadmin/files/product/B1x5M_bro_EN.pdf", "publisher": "GE HealthCare（文件作者）；Anandic（第三方镜像）", "grade": "C", "evidence_grade": "C", "type": "manufacturer_brochure_mirror", "note": "2020资料明确VSP 3.0 monitors are not available in the U.S. and are not 510(k) cleared。用于论文版本的地区/监管隔离，不把VSP3.0写成美国获批配置。"},
    {"id": "G06", "title": "GE HealthCare B1x5M official brochure JB00127XX v5", "url": "https://www.gehealthcare.com/middle-east/-/jssmedia/gehc/uae/files/brochure-b1x5m--modular-monitorsv3-jb00127xxv5_may23.pdf?rev=-1", "publisher": "GE HealthCare", "grade": "C", "evidence_grade": "C", "type": "official_brochure", "note": "B125M 12英寸、280×312×175 mm、≤4.2 kg、IP22；≤150 VA；典型配置电池>4小时；环境5–40°C；模块、显示与软件特性。厂商资料，非独立验证。"},
    {"id": "G07", "title": "FDA recall Z-0455-2026 — B1x5M/B1x5P battery population", "url": "https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfres/res.cfm?id=216583", "publisher": "FDA", "grade": "A", "evidence_grade": "A", "type": "recall_original", "note": "2025-09-26发起，2025-11-07发布；Open, Classified；7408台；部分电池失去保持电量和备电能力，可能导致监护中断；FDA determined cause Component change control；含纠正措施与运输中备用供电建议。"},
    {"id": "G08", "title": "openFDA MAUDE B125M brand query — one record snapshot", "url": "https://api.fda.gov/device/event.json?search=device.brand_name:B125M&limit=1", "publisher": "FDA openFDA", "grade": "B", "evidence_grade": "B", "type": "maude_query", "note": "2026-12-09数据库快照total=1。报告9710602-2025-03671涉及NIBP读数偏低及不必要用药叙述；无伤害；厂商未能复现且根因未确定。不是故障率，也不证明VSP3.0或VSP4的普遍性能。"},
]


def param(claim_id: str, name: str, value: str, source_id: str, section: str,
          excerpt: str, explanation: str, relevance: str, grade: str,
          status: str = "fact", page: int | None = None, uncertainty: str = "") -> dict:
    source = next(s for s in SOURCES if s["id"] == source_id)
    return {
        "parameter": name, "value": value, "applies_to": "B125M" if source_id != "G04" else "B125M / EK-Pro v14 / VSP 3.0",
        "condition": source["title"] + (f"，物理页{page}" if page else ""), "source_ids": [source_id],
        "evidence_grade": grade, "status": status, "claim_id": claim_id,
        "parameter_name_en": section, "applicable_model": "GE HealthCare B125M" if source_id != "G04" else "B125M VSP 3.0 only",
        "applicable_conditions": f"{source_id}" + (f" p{page}" if page else "") + f"；{section}",
        "primary_source_id": source_id, "primary_source_url": source["url"] + (f"#page={page}" if page else ""),
        "source_type": source["type"], "document_title": source["title"],
        "document_version": "2022 / K213490" if source_id == "G02" else ("2025 / K242562" if source_id == "G03" else ("2020 / JB00339XE" if source_id == "G05" else ("2022 / JB00127XXv5" if source_id == "G06" else None))),
        "page_number": page, "section": section, "original_excerpt": excerpt,
        "chinese_explanation": explanation, "verification_status": "verified" if status == "fact" else "verified_with_limitations",
        "verified_at": CUTOFF, "secondary_sources": [], "uncertainty": uncertainty, "engineering_relevance": relevance,
    }


def main() -> None:
    base = {
        "schema_version": "flagship-001.product.v1", "generated_at": NOW,
        "product_id": "FLAGSHIP-001-11", "title_zh": "GE HealthCare B125M 模块化患者监护仪",
        "title_en": "GE HealthCare B125M Modular Patient Monitor",
        "status": "New dossier: VSP4 UDI and K242562 identity separated from VSP 3.0 paper configuration; direct bench evidence and recall/MAUDE boundaries recorded",
        "identity": {
            "manufacturer": "GE Medical Systems Information Technologies, Inc. / GE HealthCare",
            "brand": "B125M", "product_family": "B1x5M modular patient monitors",
            "specific_model": "B125M VSP4 ATO MODEL", "catalog_number": "6160000-104",
            "udi_di": "00195278490247", "pma_510k": "K242562", "product_codes": ["MHX", "BZQ", "CCK", "CBR", "CBS", "CBQ", "CCL", "DXN", "DQA", "DRT", "DSK", "DSJ", "DSI", "MLD", "OLT", "OLW", "OMC", "ORT", "KOI"],
            "mri_safety": "MR Unsafe", "sterile": False, "single_use": False, "rx": True,
            "paper_tested_configuration": {"model": "B125M", "software": "EK-Pro v14 / VSP 3.0", "us_availability": "not available in the U.S. and not 510(k) cleared per JB00339XE", "source_ids": ["G04", "G05"]},
            "source_ids": ["G01", "G02", "G03", "G04", "G05"],
        },
        "regulatory": {
            "current_us_identity": {"catalog": "6160000-104", "udi_di": "00195278490247", "k": "K242562", "decision_date": "2025-07-09", "source_ids": ["G01", "G03"]},
            "platform_origin": {"k": "K213490", "decision_date": "2022-04-01", "predicate": "K201941 Monitor B125/B105", "clinical_studies_required": False, "source_ids": ["G02"]},
            "boundary": "K242562/VSP4当前美国身份不等于论文VSP 3.0；监管演进、厂商配置和独立台架证据分别记录。",
        },
        "sources": SOURCES,
        "open_items": [
            "论文受试B125M的序列号、完整附件/导联/参数模块与报警设置导出",
            "VSP 3.0具体销售地区与最新IFU；VSP4独立算法性能验证",
            "B125M原始IFU和K242562完整测试附件、网络安全与电池变更细节",
            "MAUDE按UDI/REF/软件版本逐条审计与召回受影响电池型号映射",
            "产品级专利、同口径竞品与B125M/VSP3.0/VSP4可比性矩阵",
        ],
        "postmarket": {
            "maude": {"query": "device.brand_name:B125M", "total": 1, "event_type": {"Injury": 1}, "case": {"report_number": "9710602-2025-03671", "topic": "NIBP低读数及不必要用药叙述；无伤害；厂商未复现；根因未确定", "source_ids": ["G08"]}, "caveat": "单条品牌报告不是发生率或普遍性能；不能归到VSP3.0论文或VSP4全部设备。"},
            "recalls": [{"number": "Z-0455-2026", "initiated": "2025-09-26", "posted": "2025-11-07", "status": "Open, Classified", "quantity": 7408, "reason": "部分电池失去保持电量和备电能力，可能导致监护中断", "fda_cause": "Component change control", "scope": "B1x5M/B1x5P多型号与批次，不自动等同VSP 3.0论文设备", "source_ids": ["G07"]}],
            "source_ids": ["G07", "G08"],
        },
        "recalls": [{"number": "Z-0455-2026", "quantity": 7408, "status": "Open, Classified", "source_ids": ["G07"]}],
        "postmarket_maude": {"query": "device.brand_name:B125M", "total": 1, "event_type": {"Injury": 1}, "caveat": "report counts not incidence; one record is not proof of absence of other events", "source_ids": ["G08"]},
        "research_package_ref": "docs/data/flagship/11-GE-B125M.research-package-v1.json",
        "media_index_ref": "docs/data/flagship/11-GE-B125M.media-index.json",
        "conflicts": [
            {"topic": "VSP4当前美国身份与VSP3.0论文", "detail": "G01/G03对应VSP4 ATO/K242562；论文G04为VSP 3.0，G05明确该版本不在美国销售且未获510(k)清除。不得把论文结果直接归到VSP4。"},
            {"topic": "环境口径", "detail": "G06厂商手册写工作5–40°C、储运−20–60°C；G01 UDI处理环境5–35°C、储存−20–70°C。按来源和版本分别保存，不合并成单一范围。"},
        ],
    }

    params = [
        param("GE-B125M-C001", "当前美国UDI身份", "B125M VSP4 ATO MODEL；catalog 6160000-104；UDI-DI 00195278490247；K242562；MR Unsafe；Rx；非无菌、非一次性", "G01", "UDI identity", "device_description B125M VSP4 ATO MODEL; catalog_number 6160000-104; identifiers Primary GS1 00195278490247; premarket_submissions K242562; mri_safety MR Unsafe", "当前美国身份明确为VSP4 ATO而非论文VSP3.0。MR Unsafe不是MR Conditional。", "用于产品主数据、注册身份、MRI禁忌和配置追溯。", "A"),
        param("GE-B125M-C002", "K213490平台起点与临床边界", "2022-04-01；主predicate K201941 B125/B105；新增NMT和软件/网络/安全特性；无临床研究表明实质等同；不用于MRI", "G02", "Device description / clinical tests", "Primary Predicate: K201941 Monitor B125/B105 ... The subject ... did not require clinical studies to support substantial equivalence ... not intended for use during MRI", "平台监管起点与临床证据边界来自原件。无临床研究表明SE不等于算法临床优效，也不等于所有后续版本性能。", "用于代际、适应证、非临床测试和临床证据分层。", "A", page=5),
        param("GE-B125M-C003", "K242562/VSP4主要变化", "新增E-BIS；麻醉设备数据连接、EWS、低优先级独立设置、定制通知、NMT/呼吸报警UI、Venous Stasis、手势暂停、自动亮度与网络打印；Trim-knob移除，显示不变", "G03", "510(k) Summary — modifications", "Provided data connection with GE HealthCare anesthesia devices; Modified Early Warning Score; Separated low priority alarms; Venous Stasis; alarm audio pause by gesture; automatic screen brightness; network laser printing; removal of the device Trim-knob; no change in display", "把VSP4的软件与硬件变化逐项列出，不把其归到VSP3.0论文配置。", "用于软件版本差异、报警工作流、麻醉集成和人机工程评估。", "A", page=6),
        param("GE-B125M-C004", "论文受试配置与地区边界", "B125M / EK-Pro v14 / VSP 3.0；该版本不在美国销售且未获510(k)清除", "G04", "Tested model and software", "GE HealthCare B125M: EK-Pro algorithm v14, VSP 3.0; JB00339XE: B105M, B125M, and B155M VSP 3.0 monitors are not available in the U.S. and are not 510(k) cleared", "论文结果只绑定VSP 3.0。G05是第三方镜像的厂商资料，用于地区边界，不把VSP4身份套到论文。", "用于研究可复现性、地区监管和版本匹配。", "B", "exact-model bench configuration", uncertainty="VSP3.0的具体销售地区与最新IFU仍需核对。"),
        param("GE-B125M-C005", "VT检出表现", "56/57次VT事件检出，灵敏度约98.2%（论文显示98%）；1次未检出", "G04", "VT sensitivity", "B125M detected 56 of 57 VT events; sensitivity 98%", "这是同步ECG回放中的事件级检出，不是患者临床结局或所有报警配置的灵敏度。", "用于算法台架复核、漏检案例分析和版本比较。", "B", "exact-model bench result"),
        param("GE-B125M-C006", "高优先级假报警", "20次，约0.10/患者小时（推算暴露约200患者小时）；VT 4、VF/VT 0、NSVT 11、AVR 3、Asystole 2、VRUN 0", "G04", "High-severity false alarms", "B125M: 20 high-priority false alarms, false alarm rate 0.10 per patient-hour; VT 4, NSVT 11, AVR 3, Asystole 2", "保留报警类型与暴露量。0.10只限本研究设置和回放数据，不能用作临床发生率或VSP4值。", "用于误报分型、噪声鲁棒性和报警阈值工程验证。", "B", "exact-model bench result", uncertainty="患者小时由20/0.10反推约200，具体以原文为准。"),
        param("GE-B125M-C007", "论文报警设置", "Normal QRS threshold约0.3 mV；asystole delay 5 s；VT rate 100 bpm；VT length 6 PVCs", "G04", "Alarm settings", "B125M: QRS threshold normal approx. 0.3 mV; Asystole delay 5 s; VT rate 100 bpm; VT length 6 PVCs", "结果必须绑定设置，不能把0.10或98%迁移到其他阈值、导联或软件。", "用于台架复现、参数化敏感性分析和实验设计。", "B", "exact-model test condition"),
        param("GE-B125M-C008", "研究设计与外推限制", "六款设备同步ECG回放；GE资助并存在作者利益关系；B125M结果为台架工程数据，不是随机临床结局", "G04", "Study design and limitations", "The study used synchronized ECG playback and a patient-monitor test system; GE funded the study and author conflicts were declared", "保留资助、同步回放和设置差异，不将结果写成真实世界报警疲劳改善或临床安全性。", "用于证据分级、试验设计和独立复验需求。", "B", "bench-study limitation"),
        param("GE-B125M-C009", "物理规格", "B125M 12英寸触控显示；280×312×175 mm；≤4.2 kg（含电池、无模块）；IP22", "G06", "Physical specifications", "B125M: 280 x 312 x 175 mm; weight with battery and without modules <=4.2 kg; 12-inch touch screen; IP22", "物理规格来自厂商当前系列资料，非独立测量；与B105M/B155M分开。", "用于结构、安装、便携和防护等级评估。", "C", "vendor specification"),
        param("GE-B125M-C010", "电源与电池", "AC 100–240 V±10%、50/60 Hz；≤150 VA；充电<4 h至90%；典型配置电池>4 h：ECG、NIBP 15 min、SpO2、亮度70%", "G06", "Power specifications", "Power consumption Monitor <=150 VA; Charging time <4h to 90%; Run time >4.0 hrs for B155M/B125M with typical configuration ECG, NIBP cycle time 15 min, SpO2, display brightness 70%", "续航必须绑定典型配置，不能写成所有模块满载保证。召回电池问题另列，不与标称续航冲突。", "用于电源、热设计、电池验证和运输供电。", "C", "vendor specification"),
        param("GE-B125M-C011", "环境规格与UDI差异", "厂商资料：工作5–40°C、15–90%RH、700–1060 hPa；储运−20–60°C。UDI：处理5–35°C、储存−20–70°C", "G06", "Environmental specifications", "Operating Temperature 5 to 40°C; Relative humidity 15 to 90% non-condensing; pressure 700 to 1060 hPa; Storage/transport -20 to 60°C", "G01与G06环境边界不同，按来源/版本保留冲突，不擅自取并集或交集。", "用于环境试验、储运和医院部署；需按目标版本IFU确认。", "C", "vendor specification with UDI conflict", uncertainty="UDI处理/储存口径与厂商手册不同，需确认版本。"),
        param("GE-B125M-C012", "模块与波形扩展", "单机框同时连接3个参数e-modules；B1x5-F2第二框可再容纳2个；最多12波形；3×USB", "G06", "Scalable platform", "Scale-up monitoring by connecting 3 parameter e-modules simultaneously with single frame; optional two-slot parameter module frame; 3x USB ports; support up to 12 waveforms", "模块数量、波形数量与具体测量技术分开，不能把可选模块写成默认配置。", "用于模块架构、接口和附件兼容性评估。", "C", "vendor specification"),
        param("GE-B125M-C013", "测量技术选项", "EK-Pro v14 ECG 4-lead；DINAMAP SuperSTAT NIBP；GE TruSignal/Masimo SET/Nellcor OxiMax SpO2选项；CO2/麻醉气体、Entropy、NMT、cardiac output", "G06", "Clinical precision", "EK-Pro v14 ECG 4-lead simultaneous arrhythmia analysis; DINAMAP SuperSTAT; Choice of SpO2 technologies; CO2 sidestream, anesthetic agents and cardiac output", "可选技术和默认测量分开；具体订单模块、传感器和患者人群限制另核。", "用于测量技术路线、传感器选型和模块BOM。", "C", "vendor specification"),
        param("GE-B125M-C014", "电池召回", "Z-0455-2026；Open, Classified；7408台；部分电池失去保持电量/备电能力，可能中断监护；FDA cause Component change control", "G07", "Recall scope and action", "Affected batteries can lose capability to hold charge and provide back up power ... cause loss of patient monitoring ... Quantity in Commerce 7408", "召回是多型号/批次问题，不自动证明论文VSP3.0受影响，也不证明VSP4全部安全。措施包括非受影响电池、市电、状态检查和运输备用方案。", "用于电池供应链、备电、运输风险和现场纠正。", "A"),
        param("GE-B125M-C015", "MAUDE单条记录边界", "品牌查询total=1：NIBP低读数和不必要用药叙述；无伤害；厂商未复现且根因未确定", "G08", "MAUDE snapshot", "The patient monitor provided incorrect NIBP readings ... patient did not sustain any injury ... unable to reproduce ... root could not be determined", "一条报告不是故障率，也不能证明VSP3.0或VSP4整体可靠性；无后续不等于无其他事件。", "用于上市后个案审查、NIBP风险与后续UDI/REF分层。", "B", "maude snapshot"),
    ]

    package = {
        "schema": "flagship-002.research-package.v1",
        "contract_compatibility": {"contract_version": "flagship-001.contract.v1", "ui_schema": "flagship-001.ui.v1", "note": "New evidence-traceable dossier for GE HealthCare B125M"},
        "product_id": "FLAGSHIP-001-11", "slug": "ge-b125m", "generated_at": NOW,
        "title_zh": base["title_zh"], "title_en": base["title_en"],
        "executive_summary_zh": "B125M新档区分VSP4 ATO美国UDI/K242562与VSP 3.0论文。论文在EK-Pro v14/VSP 3.0上取得56/57 VT检出和20次高优先级假报警（约0.10/患者小时），仅属同步ECG回放台架。VSP 3.0未在美国销售且未获510(k)清除。电池召回7408台与一条MAUDE记录均不外推。",
        "technical_intro_zh": [
            "B125M是B1x5M模块化患者监护仪，支持ECG、NIBP、SpO2、温度、呼吸及可选气体/麻醉/Entropy/NMT等测量。当前美国UDI为VSP4 ATO MODEL、6160000-104、00195278490247、K242562，MR Unsafe。",
            "K213490给出平台起点，K242562新增E-BIS、麻醉设备连接和报警/工作流变化。论文PMC11096657则使用VSP 3.0，并非当前VSP4。厂商资料明确VSP 3.0不在美国销售且未获510(k)清除。",
            "论文价值在于可复核的设置、事件和假报警分型，而非临床优效。电池召回与MAUDE单条记录分别按批次和数据库口径保存。",
        ],
        "identity": base["identity"],
        "key_parameters": params,
        "components": [
            {"component": "B125M host", "role": "12英寸显示、数据处理、报警与网络；VSP4 ATO当前美国身份", "source_ids": ["G01", "G06"], "grade": "A/C"},
            {"component": "B1x5-F2 second frame", "role": "可选第二模块框，最多2个附加模块", "source_ids": ["G06"], "grade": "C"},
            {"component": "E-BIS / NMT / respiratory / cardiac-output options", "role": "可选测量模块，不视为所有订单默认配置", "source_ids": ["G03", "G06"], "grade": "A/C"},
            {"component": "Battery population and power system", "role": "典型续航>4h；部分批次召回，需按序列和电池识别", "source_ids": ["G06", "G07"], "grade": "A/C"},
        ],
        "technology_timeline": [
            {"date": "2022-04-01", "event": "K213490平台清除；无临床研究表明实质等同", "source_ids": ["G02"], "grade": "A"},
            {"date": "2024-02-12", "event": "PMC11096657发表B125M VSP 3.0台架结果", "source_ids": ["G04"], "grade": "B"},
            {"date": "2025-07-09", "event": "K242562决定，新增E-BIS和软件/工作流变化", "source_ids": ["G03"], "grade": "A"},
            {"date": "2025-09-26", "event": "Z-0455-2026电池召回发起", "source_ids": ["G07"], "grade": "A"},
        ],
        "fda_documents": [
            {"doc_id": "K213490", "type": "regulatory_original", "url": SOURCES[1]["url"], "key_pages": [{"page": 5, "excerpt": "Platform description and K201941 predicate"}, {"page": 17, "excerpt": "No clinical studies required for substantial equivalence"}], "source_id": "G02"},
            {"doc_id": "K242562", "type": "regulatory_original", "url": SOURCES[2]["url"], "key_pages": [{"page": 6, "excerpt": "E-BIS and software/workflow modifications; Trim-knob removal; display unchanged"}], "source_id": "G03"},
            {"doc_id": "Z-0455-2026", "type": "recall_original", "url": SOURCES[6]["url"], "key_pages": [{"page": None, "excerpt": "7408 devices; battery charge/back-up loss; component change control; open classified correction"}], "source_id": "G07"},
        ],
        "clinical_evidence": {
            "direct_model_bench": {"source_ids": ["G04"], "configuration": "EK-Pro v14 / VSP 3.0", "detected_vt": 56, "missed_vt": 1, "sensitivity": "56/57 = 98.2% (paper displays 98%)", "false_alarms": 20, "false_alarms_per_patient_hour": 0.10, "false_alarm_types": {"VT": 4, "VF_VT": 0, "NSVT": 11, "AVR": 3, "Asystole": 2, "VRUN": 0}, "boundary": "Synchronized ECG playback; GE-funded with author conflicts; no direct clinical outcome or VSP4 inference"},
            "vsp4_clinical_outcomes": [],
            "boundary": "No completed direct VSP4 clinical outcome study established; paper is VSP 3.0 bench evidence only",
        },
        "publications": {"direct": [{"pmcid": "PMC11096657", "title": "Comparative evaluation of arrhythmia alarms in six patient monitors", "type": "exact-model bench study", "relation": "B125M / EK-Pro v14 / VSP 3.0; not VSP4", "source_ids": ["G04"], "url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC11096657/"}], "background": [], "status": "One exact-model bench paper; no direct VSP4 clinical outcome publication established"},
        "postmarket": base["postmarket"],
        "competitor_comparison": [{"status": "pending; no verified same-configuration head-to-head comparison", "note": "Six-monitor paper can support future exact-model comparisons but must preserve software/settings and cannot rank VSP4"}],
        "rd_questions": [
            {"question": "98%与0.10能否写成B125M临床优势？", "core_finding": "只能写为VSP 3.0在指定回放设置下的事件检出和假报警表现。当前美国VSP4不同，且研究为GE资助的同步ECG回放，不是临床结局。", "source_ids": ["G01", "G03", "G04", "G05"]},
            {"question": "VSP4与VSP 3.0如何隔离？", "core_finding": "VSP4 ATO/K242562为当前美国身份；论文为VSP 3.0且未在美国销售。K242562新增E-BIS和工作流变化，不能用于解释论文结果。", "source_ids": ["G01", "G03", "G04", "G05"]},
            {"question": "电池召回是否证明论文设备存在问题？", "core_finding": "不能。召回涉及多型号/批次的电池，原因是备电能力损失。需要序列号和电池型号映射，不能反推VSP 3.0受试设备。", "source_ids": ["G04", "G07"]},
        ],
        "presentation_tiers": {
            "executive_30s": "B125M当前美国身份为VSP4 ATO/K242562。论文VSP 3.0在指定回放中56/57 VT检出、20次高优先级假报警约0.10/患者小时，不是VSP4临床结果。VSP 3.0未在美国销售。",
            "technical_5min": "读UDI、K213490/K242562变化、四种论文设置与结果、12英寸/尺寸/IP22/电源/模块、电池召回与MAUDE边界。",
            "deep_20min": "展开监管代际、VSP3.0/VSP4隔离、56/57计算、20次假报警分型、环境冲突、召回批次和后续验证。完整深读见 docs/flagship-001/11-GE-B125M/deep-read-20min.md",
        },
        "unknowns": list(base["open_items"]),
        "conflicts": base["conflicts"],
        "boundaries": [
            "VSP4当前美国身份与VSP 3.0论文不得混用。",
            "56/57与0.10仅为指定ECG回放设置，不是临床发生率或VSP4性能。",
            "VSP 3.0未在美国销售且未获510(k)清除。",
            "电池召回按批次，不反推论文设备；MAUDE报告数不是发生率。",
            "UDI与厂商环境范围保留冲突，不合并。",
            "当前更新不代表生产部署、线上发布或PDF重生成。",
        ],
        "media_index_ref": base["media_index_ref"],
        "evidence_claims_ref": "evidence-claims-v1.json",
        "phase-ii-agent02_upgrade": {
            "evidence_cutoff": CUTOFF,
            "baseline": {"sources": 0, "key_parameters": 0, "direct_model_publications": 0},
            "current": {"sources": len(SOURCES), "key_parameters": len(params), "direct_model_publications": 1},
            "resolved": ["VSP4美国UDI", "K213490/K242562变化", "VSP 3.0论文配置", "VT与假报警分型", "物理/电源/环境", "召回与MAUDE边界"],
            "not_claimed": ["生产部署", "VSP4临床性能已由论文证明", "VSP 3.0美国获批", "召回覆盖论文设备", "全部未知项关闭"],
        },
    }

    media = {
        "schema": "flagship-002.media-index.v1",
        "product_id": "FLAGSHIP-001-11",
        "slug": "ge-b125m",
        "generated_at": NOW,
        "status": "no_verified_product_image_in_this_round",
        "images": [],
        "boundary": "No manufacturer image was extracted and verified in this round; do not invent image URLs or reuse another model's image.",
    }
    BASE.parent.mkdir(parents=True, exist_ok=True)
    BASE.write_text(json.dumps(base, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    PACKAGE.write_text(json.dumps(package, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    MEDIA.write_text(json.dumps(media, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(package["phase-ii-agent02_upgrade"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
