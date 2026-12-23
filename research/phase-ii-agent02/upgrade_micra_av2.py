#!/usr/bin/env python3
"""Apply the 2026-12-23 Micra AV2 regulatory, labeling and algorithm-evidence upgrade."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "docs/data/flagship/02-MICRA-AV2.json"
PACKAGE = ROOT / "docs/data/flagship/02-MICRA-AV2.research-package-v1.json"
NOW = "2026-12-23T04:30:00+08:00"
CUTOFF = "2026-12-23"

SOURCES = [
    {
        "id": "M18",
        "title": "FDA PMA original web record P150033/S161 — Micra VR2/AV2",
        "url": "https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfpma/pma.cfm?id=P150033S161",
        "publisher": "FDA",
        "grade": "A",
        "evidence_grade": "A",
        "type": "pma_original_web_record",
        "note": "原始PMA网页记录：收到2022-11-04，决定2023-04-20；Normal 180 Day Track；Labeling Change - Indications/instructions/shelf life/tradename；批准Micra VR2/AV2两个新型号；Combination Product Yes；PCCP No。此记录不是S161批准信或SSED。",
    },
    {
        "id": "M19",
        "title": "Medtronic Micra AV2 official Indications, Safety, & Warnings — MC2AVR1",
        "url": "https://www.medtronic.com/us-en/healthcare-professionals/products/cardiac-rhythm/pacemakers/micra-av2/indications-safety-warnings.html",
        "publisher": "Medtronic (vendor)",
        "grade": "C",
        "evidence_grade": "C",
        "type": "official_labeling_webpage",
        "note": "2026-12-23读取完整网页：VDD适应证、三类AV block情形、仅右心室、9项禁忌证、EOS/ encapsulation、共同植入和机械振动警告。网页不是完整IFU；MRI条件仍须查MRI technical manual。",
    },
    {
        "id": "M20",
        "title": "Garweg & Willems 2024 — Advancements in Leadless Pacemakers: What the Second-generation Micra AV2 Brings to Cardiac Care",
        "url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC11781367/",
        "publisher": "Heart International / PubMed Central",
        "grade": "B",
        "evidence_grade": "B",
        "type": "peer_reviewed_narrative_review",
        "note": "PMID 39885931；PMCID PMC11781367；DOI 10.17925/HI.2024.18.2.3。精确讨论AV2的Auto+ A3、可编程mode-switch lower rate、Auto PVAB/135 bpm与自动设置变化；相关算法效能和15.6年寿命多处明确标为Medtronic unpublished data。文章为opinion/review，无新临床数据。",
    },
    {
        "id": "M21",
        "title": "Garweg et al. 2024 — Strategies to improve atrioventricular synchrony in patients with a Micra AV leadless pacemaker",
        "url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC10936979/",
        "publisher": "EP Europace / PubMed Central",
        "grade": "B",
        "evidence_grade": "B",
        "type": "legacy_model_expert_consensus",
        "note": "PMID 38449430；PMCID PMC10936979；DOI 10.1093/europace/euae060。11名欧洲专家编程共识只适用于Micra AV MC1AVR1；文中明确AV2未被专家组讨论。仅用于隔离旧型号建议及确认AV2的Auto PVAB/Auto+ A3差异，不转成AV2临床推荐。",
    },
]


def upsert(rows: list[dict], row: dict, key: str) -> None:
    for i, old in enumerate(rows):
        if old.get(key) == row[key]:
            rows[i] = {**old, **row}
            return
    rows.append(row)


def param(claim_id: str, name: str, value: str, source_id: str, section: str,
          excerpt: str, explanation: str, relevance: str, grade: str,
          status: str, uncertainty: str = "") -> dict:
    source = next(s for s in SOURCES if s["id"] == source_id)
    return {
        "parameter": name,
        "value": value,
        "applies_to": "Micra AV2 MC2AVR1" if source_id != "M21" else "Micra AV MC1AVR1（旧型号边界）",
        "condition": source["title"],
        "source_ids": [source_id],
        "evidence_grade": grade,
        "status": status,
        "claim_id": claim_id,
        "parameter_name_en": section,
        "applicable_model": "Micra AV2 MC2AVR1" if source_id != "M21" else "Micra AV MC1AVR1; not AV2",
        "applicable_conditions": f"{source_id}；{section}",
        "primary_source_id": source_id,
        "primary_source_url": source["url"],
        "source_type": source["type"],
        "document_title": source["title"],
        "document_version": "2023-04-20 / S161" if source_id == "M18" else ("2024 / PMC11781367" if source_id == "M20" else ("2024 / PMC10936979" if source_id == "M21" else None)),
        "page_number": None,
        "section": section,
        "original_excerpt": excerpt,
        "chinese_explanation": explanation,
        "verification_status": "verified" if status == "fact" else "verified_with_limitations",
        "verified_at": CUTOFF,
        "secondary_sources": [],
        "uncertainty": uncertainty,
        "engineering_relevance": relevance,
    }


def main() -> None:
    base = json.loads(BASE.read_text(encoding="utf-8"))
    package = json.loads(PACKAGE.read_text(encoding="utf-8"))
    base["generated_at"] = NOW
    package["generated_at"] = NOW
    base["status"] = "MC2AVR1 identity locked; FDA S161 original web record and full official labeling webpage read; AV2 algorithm changes isolated from legacy Micra and vendor-unpublished performance claims; full IFU and S161 letter/SSED still pending"
    for source in SOURCES:
        upsert(base["sources"], source, "id")
    base["regulatory"]["original_web_record"] = {
        "source_id": "M18",
        "date_received": "2022-11-04",
        "decision_date": "2023-04-20",
        "supplement_type": "Normal 180 Day Track",
        "supplement_reason": "Labeling Change - Indications/instructions/shelf life/tradename",
        "combination_product": True,
        "predetermined_change_control_plan_authorized": False,
        "boundary": "原始网页记录，不是批准信或SSED；未据此推断未公开的临床数据。",
    }
    base["clinical_evidence_status"].update({
        "as_of": CUTOFF,
        "av2_specific_published_clinical_studies": "AV2-specific review/modeling/case publications exist; no completed large randomized or long-term comparative outcome study established in this review",
        "interpretation": "Use P150033B only as legacy evidence; use PMC11781367 as an AV2 narrative review with vendor-unpublished algorithm/longevity inputs; do not attribute legacy outcomes or unpublished claims to AV2 clinical efficacy",
    })
    base["indications_partial"]["status"] = "historical truncated snippet; superseded by indications_full_web from M19; full IFU still pending"
    base["indications_partial"]["superseded_by"] = "indications_full_web"
    for lane in base.get("coverage_matrix", []):
        if lane.get("intended_source") == "MAUDE/recalls/patents":
            lane.update({"status": "MAUDE/recalls connected; patents not_yet_retrieved", "source_ids": ["M08", "M09"]})
        elif lane.get("intended_source") == "official Medtronic product page":
            lane.update({"status": "official labeling webpage read; full IFU pending", "source_ids": ["M19"]})
    base["indications_full_web"] = {
        "status": "official webpage read; not a substitute for full IFU",
        "model": "MC2AVR1",
        "mode": "VDD; AV synchrony at rest and VVIR during high activity",
        "patient_conditions": [
            "Paroxysmal or permanent high-grade AV block without AF",
            "Paroxysmal or permanent high-grade AV block with paroxysmal AF",
            "Paroxysmal or permanent high-grade AV block with persistent AF when sinus-rhythm restoration is still planned",
        ],
        "implant_location": "right ventricle only",
        "source_ids": ["M19"],
    }
    base["open_items"] = [
        "S161批准信/SSED原文；当前仅取得FDA原始网页记录，常规A/B PDF路径均未取得有效文件",
        "完整IFU/Reference Manual与MRI technical manual原文；官网标签网页不能替代完整手册",
        "AV2算法变化的独立临床/真实世界验证；综述中多项底层数据为Medtronic未发表资料",
        "MC2AVR1 UDI/REF级MAUDE逐条审计与SmartSync修复版本/验证",
        "产品级专利、同口径竞品与US/OUS配置差异",
    ]
    upsert(base.setdefault("conflicts", []), {
        "topic": "legacy Micra与AV2证据边界",
        "detail": "P150033B的98.3%属于legacy Micra TPS；PMC10936979编程共识只适用于MC1AVR1且明确未讨论AV2；PMC11781367是AV2综述，多项算法/寿命声明的底层数据为厂商未发表资料，不是AV2临床结局。",
    }, "topic")

    additions = [
        param("MICRA-AV2-C009", "S161原始监管记录范围", "收到2022-11-04；决定2023-04-20；Normal 180 Day Track；Labeling Change；批准VR2/AV2；Combination Product Yes；PCCP No", "M18", "PMA supplement record", "Approval for two new models in the Micra Transcatheter Pacing System family, the Micra VR2 and the Micra AV2.", "以FDA原始网页记录补强openFDA字段；仍未取得批准信/SSED，不能从审批结论反推临床结果。", "用于PMA补充路径、变更类型和审批证据边界。", "A", "fact", "原始网页未提供S161 SSED或批准信正文。"),
        param("MICRA-AV2-C010", "完整官方适应证网页", "VDD；静息AV同步，高活动VVIR；三类高度AV block情形；仅右心室；AV同步受患者/活动/高窦率限制", "M19", "Indications (or intended use)", "The device provides AV synchrony at rest and rate responsive (VVIR) pacing during periods of high patient activity ... Device-mediated AV synchrony can vary depending on patient condition and activity levels, and it can be limited at high sinus rates ... The device is designed to be used only in the right ventricle.", "官方网页不再是截断片段；适应证和局限同时保留。VDD不等于所有活动状态持续双腔样同步。", "用于适应证引擎、患者选择、算法评价场景与宣传边界。", "C", "vendor labeling fact", "网页标签不能替代完整IFU；具体禁忌和MRI流程须结合手册。"),
        param("MICRA-AV2-C011", "禁忌证与递送/遥测边界", "包括7.8 mm/23 Fr introducer sheath或右侧植入无法 accommodated、机械三尖瓣、其他植入器械干扰、肥胖导致12.5 cm内遥测不足、肝素/材料/造影剂/激素相关禁忌", "M19", "Contraindications", "If venous anatomy is unable to accommodate a 7.8 mm (23 Fr) introducer sheath ... If morbid obesity prevents the implanted device from obtaining adequate telemetry communication within 12.5 cm (4.9 in)", "把植入入路、其他植入物和遥测条件纳入禁忌证；23 Fr是官方标签中的导入鞘条件，不是AV2本体外径。", "用于递送系统、患者筛查、遥测和共同植入风险设计。", "C", "vendor labeling fact", "完整9项以官方网页原文为准；输送导管具体型号仍未锁定。"),
        param("MICRA-AV2-C012", "EOS、包裹与共同植入警告", "EOS后可关闭并留置或在未包裹时取出；包裹后取出困难；失活Micra与主动器械共同植入的临床EMI/物理相互作用未完成临床测试，仅有台架支持", "M19", "Warnings and precautions", "Removal of the Micra device after it has become encapsulated may be difficult ... The use of deactivated Micra devices in situ and an active Micra device, or an active transvenous pacemaker or defibrillator, has not been clinically tested ... Bench testing supports ...", "EOS处理不是简单再植入一枚；包裹、取出与共同植入需单独风险管理，台架结果不冒充临床安全性。", "用于EO L策略、取出器械、共同植入和临床评价计划。", "C", "vendor labeling fact", "Post-approval studies planned是网页表述，当前完成状态未核实。"),
        param("MICRA-AV2-C013", "Auto+ A3 Threshold", "AV2以 filtered true A3 amplitudes 自动设置A3阈值，目标为高于A3且低于A7，以改善较高窦率下的感知", "M20", "Algorithm improvement 1 — Auto+ A3 threshold", "Auto+ A3 uses filtered, true A3 signal amplitudes to automatically set the A3 threshold above the A3 signal but below the A7 signal ... (Medtronic, unpublished data).", "记录算法机制和目标；底层为厂商未发表数据，不声称已独立证明更高AV同步或减少症状。", "用于A3/A7信号处理、阈值自适应和高心率测试向量设计。", "B", "review report; underlying vendor-unpublished data", "叙述性综述，无新临床数据；算法效果需独立验证。"),
        param("MICRA-AV2-C014", "AV conduction mode switch低限频率", "AV2的mode-switch lower rate可编程40–70 bpm，标称50 bpm；旧Micra AV固定40 bpm", "M20", "Algorithm improvement 2 — AV conduction mode switch", "In the new Micra AV2 device, the lower rate for this mode is programmable between 40 and 70 bpm (nominal low rate of 50 bpm) ... (Medtronic, unpublished data).", "明确新旧代际的可编程差异；不能把可能的AV同步/症状获益写成已证实临床结局。", "用于模式切换状态机、低限频率和阵发性AV block测试。", "B", "review report; underlying vendor-unpublished data", "综述称需进一步研究真实世界AV同步与症状。"),
        param("MICRA-AV2-C015", "Auto PVAB与上限跟踪频率", "AV2上限跟踪可至135 bpm，旧AV为115 bpm；Min PVAB可至425 ms；PVAB switch rate标称90 bpm；425 ms并非适合所有患者", "M20", "Algorithm improvement 3 — Auto PVAB", "A 425 ms Min PVAB setting will allow for tracking up to 135 bpm; however, it is important to note that this may not be appropriate for all patients due to individual differences in A2 signal timing.", "同时记录算法参数、名义切换率和个体化限制；需要升高心率以评估A2 blanking，不能把135 bpm当无条件保证。", "用于PVAB自适应、A2过感知、运动/临时起搏测试和上限跟踪验证。", "B", "review report; underlying vendor-unpublished data", "需按患者A2时序设置；独立临床验证未完成。"),
        param("MICRA-AV2-C016", "自动心房感知设置", "AV2更新A3/A4滤波和自动设置；综述转述首次随访手动编程需求减少>50%，底层为Medtronic未发表数据", "M20", "Algorithm improvement 4 — automatic atrial sensing setup", "The automatic atrial sensing setup was updated, reducing the need for manual programming by >50% at the first device control post-implant (Medtronic, unpublished data).", ">50%是厂商未发表声明经综述转述，不是独立临床工作流终点；保留其来源与验证缺口。", "用于自动设置算法、临床工作流和人工复核负担评价。", "B", "vendor claim reported by review", "未获得研究设计、样本、对照和统计细节，不用于优效宣称。"),
        param("MICRA-AV2-C017", "AV2预测寿命的综述口径", "综述列AV2 projected median longevity 15.6 years，旧Micra AV 10.8 years；标注Medtronic unpublished data", "M20", "Projected longevity", "The Micra AV2 has a projected median longevity of 15.6 years compared with the median projected longevity of 10.8 years for the Micra AV device (Medtronic, unpublished data).", "与M06分设置估算表分开保存；15.6年不是实测临床寿命，也不能替代具体起搏条件下的9.8–16.3年等分档值。", "用于电池模型和代际比较，但必须绑定模型假设和来源。", "B", "vendor claim reported by review; not clinical follow-up", "未发表模型假设不完整；不得写成患者中位实际使用寿命。"),
        param("MICRA-AV2-C018", "旧Micra AV专家共识的型号隔离", "PMC10936979的11人编程共识只适用于MC1AVR1；文中明确Micra AV2未被讨论", "M21", "Programming strategies scope", "The programming strategies provided by the expert panel are specific to Micra AV model MC1AVR1 ... however, Micra AV2 was not discussed by the European expert panel.", "旧型号的Auto A3 Threshold OFF等建议不能直接套用到AV2；AV2已有Auto+ A3和Auto PVAB变化。", "用于防止跨代编程建议误用，并设计AV2专属临床/台架评价。", "B", "legacy-model consensus; not AV2 guidance", "项目由Medtronic资助；无AV2专家组数据。"),
    ]
    for row in additions:
        upsert(package["key_parameters"], row, "claim_id")

    package["executive_summary_zh"] = "Micra AV2（MC2AVR1，UDI 00763000078645）由P150033/S161于2023-04-20批准；本轮补入FDA原始网页记录、完整官方适应证/禁忌证网页及AV2算法综述。Auto+ A3、40–70 bpm模式切换低限、Auto PVAB/135 bpm与自动设置属于工程变化；多项底层数据为厂商未发表资料，不是AV2临床优效证据。legacy TPS与MC1AVR1结果均不外推。"
    package["technical_intro_zh"] = [
        "Micra AV2（MC2AVR1）是经股静脉植入的右心室无导线起搏系统。M19官方标签网页已给出完整适应证和禁忌证：VDD、静息AV同步、高活动VVIR、仅右心室。体积0.8mL、质量1.75g、长度25.9mm、外径6.7mm/20.1Fr，电池为Lithium-hybrid CFx silver vanadium oxide；完整IFU与MRI条件仍未取得。",
        package["technical_intro_zh"][1],
        "2026-12-23补入M18–M21：FDA S161原始网页记录、Medtronic完整适应证/禁忌证网页、PMC11781367 AV2综述与PMC10936979旧MC1AVR1专家共识。AV2四项算法变化按综述逐项记录，但厂商未发表数据、叙述性综述、旧型号共识和临床结局严格分层。"
    ]
    package["indication_fragment"] = {
        "text": "Micra AV2 Model MC2AVR1 is indicated for VDD pacing; AV synchrony at rest and VVIR during high activity; only in the right ventricle. Full patient conditions and contraindications are recorded from M19.",
        "note": "Official full webpage read; this field name is retained for schema compatibility but the source is no longer a truncated search snippet. It is not a substitute for the complete IFU.",
        "source_ids": ["M19"],
        "grade": "C",
    }
    upsert(package["components"], {
        "component": "植入入路与导入鞘条件",
        "role": "官方禁忌证涉及7.8 mm/23 Fr introducer sheath与右侧植入；具体delivery catheter型号未由本轮证据锁定",
        "source_ids": ["M19"],
        "grade": "C",
    }, "component")
    package["clinical_evidence"]["av2_specific"] = "AV2-specific publications include a narrative review, modeling studies and case reports. PMC11781367 explicitly reports no new clinical data and identifies vendor-unpublished sources for several algorithm/longevity claims. No completed AV2-specific large randomized trial or long-term comparative outcome study was established in this review; ongoing registrations are not results. Do not attribute legacy P150033B outcomes to AV2."
    package["clinical_evidence"]["algorithm_claims"] = {
        "source_ids": ["M20"],
        "evidence_type": "peer-reviewed narrative review; no new clinical data",
        "underlying_data_boundary": "Auto+ A3, mode-switch rates, Auto PVAB/135 bpm, setup reduction and 15.6-year projected longevity rely in relevant passages on Medtronic unpublished data",
        "clinical_superiority_established": False,
    }
    package["clinical_evidence"]["legacy_programming_consensus"] = {
        "source_ids": ["M21"],
        "model": "MC1AVR1",
        "av2_discussed_by_panel": False,
        "boundary": "Do not transfer legacy Auto A3 Threshold OFF or other programming recommendations to AV2 without AV2-specific validation.",
    }
    for item in package["publications"]["direct"]:
        if item.get("pmid") == "39885931":
            item["source_ids"] = ["M20"]
            item["full_text_reviewed"] = True
            item["underlying_evidence_boundary"] = "Narrative review; several AV2 algorithm/longevity claims cite Medtronic unpublished data; no new clinical data."
    upsert(package["publications"]["background"], {
        "pmid": "38449430",
        "pmcid": "PMC10936979",
        "year": 2024,
        "title": "Strategies to improve atrioventricular synchrony in patients with a Micra AV leadless pacemaker",
        "type": "legacy-model expert consensus",
        "relation": "MC1AVR1 only; panel explicitly did not discuss AV2",
        "source_ids": ["M21"],
        "url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC10936979/",
    }, "pmid")
    package["postmarket"]["maude"]["note"] = "Micra AV2 exact-brand query snapshot; includes MC2AVR1 and MC2AVR1-DELSYS in sample; not single-UDI/REF-specific; report counts not incidence"
    for question in package["rd_questions"]:
        if question["question"] == "品牌3,438条MAUDE和SmartSync召回怎么归因？":
            question["core_finding"] = "MAUDE为Micra AV2精确品牌查询快照（Death200/Injury1358/Malfunction1880），含MC2AVR1与MC2AVR1-DELSYS，不是单UDI/REF级审计；Z-2127/Z-2128是SmartSync软件显示更正，不是植入物本体召回。"
            question["reasoning"] = "品牌查询不是单配置分母；召回原因和组件指向体外软件应用。"
    upsert(package["conflicts"], {
        "topic": "clinical evidence",
        "detail": "旧Micra TPS 98.3% PCT不是AV2结果；AV2已有综述/建模/病例出版物，但未建立大型随机或长期对照结局。",
    }, "topic")
    package["presentation_tiers"] = {
        "executive_30s": package["executive_summary_zh"],
        "technical_5min": "说明MC2AVR1/P150033-S161、VDD与VVIR、仅右心室、23 Fr导入鞘与20.1 Fr本体分界、Auto+ A3、40–70 bpm模式切换低限、Auto PVAB/135 bpm、自动设置、厂商未发表资料与旧型号隔离。",
        "deep_20min": "展开S161原始网页与缺失批准信/SSED、官方适应证/禁忌证、四项算法变化、15.6年预测寿命模型、6篇精确型号出版物、旧MC1AVR1专家共识、MAUDE与SmartSync软件召回。完整深读见 docs/flagship-001/02-MICRA-AV2/deep-read-20min.md",
    }
    package["unknowns"] = list(base["open_items"])
    upsert(package["conflicts"], {
        "topic": "clinical evidence and algorithm claims",
        "detail": "AV2专属综述/建模/病例存在，但不等于大型临床结局；PMC11781367多项算法和寿命声明的底层数据为Medtronic未发表资料；legacy P150033B和MC1AVR1专家共识均不能外推。",
    }, "topic")
    package["boundaries"] = list(dict.fromkeys(package["boundaries"] + [
        "S161原始网页记录不是批准信/SSED；未从审批结论反推临床结果。",
        "官方适应证网页已读取，但不替代完整IFU或MRI technical manual。",
        "AV2算法变化与15.6年预测寿命的综述底层资料包含Medtronic未发表数据，不作为独立临床优效证据。",
        "PMC10936979只适用于MC1AVR1；旧型号编程建议不直接转为AV2建议。",
        "23 Fr为官方禁忌证中的导入鞘条件，不与AV2本体20.1 Fr外径混写。",
    ]))
    package["phase-ii-agent02_upgrade"] = {
        "evidence_cutoff": CUTOFF,
        "baseline": {"sources": 17, "key_parameters": 8, "direct_model_publications": 6},
        "current": {"sources": len(base["sources"]), "key_parameters": len(package["key_parameters"]), "direct_model_publications": len(package["publications"]["direct"]), "large_comparative_av2_outcome_studies_established": 0},
        "resolved": ["FDA S161原始网页记录", "完整官方适应证/禁忌证网页", "AV2四项算法变化", "legacy MC1AVR1编程共识隔离", "厂商未发表资料边界"],
        "not_claimed": ["生产部署", "S161批准信/SSED已取得", "完整IFU/MRI手册已取得", "AV2算法临床优效", "厂商未发表声明已独立验证"],
    }
    BASE.write_text(json.dumps(base, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    PACKAGE.write_text(json.dumps(package, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(package["phase-ii-agent02_upgrade"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
