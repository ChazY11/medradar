#!/usr/bin/env python3
"""Apply the 2026-12-23 TriClip G4 IFU, approval and trial-mix upgrade."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "docs/data/flagship/03-TRICLIP-G4.json"
PACKAGE = ROOT / "docs/data/flagship/03-TRICLIP-G4.research-package-v1.json"
NOW = "2026-12-23T05:20:00+08:00"
CUTOFF = "2026-12-23"

SOURCES = [
    {
        "id": "T13",
        "title": "FDA P230007C — TriClip G4 System Instructions for Use EL2140056",
        "url": "https://www.accessdata.fda.gov/cdrh_docs/pdf23/P230007C.pdf",
        "publisher": "FDA / Abbott",
        "grade": "A",
        "evidence_grade": "A",
        "type": "original_ifu",
        "note": "2026-12-23通过网页原文通道读取，56页，EL2140056（2024-03-28）。覆盖型号、尺寸、工作长度、禁忌证、MRI章节、灭菌包装、抓握/释放和临床数据。命令行直接下载返回404 HTML，未将错误页作为PDF或哈希证据。",
    },
    {
        "id": "T14",
        "title": "FDA P230007A — TriClip G4 approval letter and post-approval conditions",
        "url": "https://www.accessdata.fda.gov/cdrh_docs/pdf23/P230007A.pdf",
        "publisher": "FDA",
        "grade": "A",
        "evidence_grade": "A",
        "type": "approval_letter_original",
        "note": "2024-04-01批准信。确认12个月TDS/18个月TSGC有效期、处方和培训限制、年度报告需按型号提供销售/分销数量，以及premarket cohort每年随访至5年等PAS要求。",
    },
    {
        "id": "T15",
        "title": "CMS NCD CAG-00468N — T-TEER decision memorandum and TRILUMINATE evidence tables",
        "url": "https://www.cms.gov/medicare-coverage-database/view/ncacal-decision-memo.aspx?proposed=N&ncaid=316",
        "publisher": "US Centers for Medicare & Medicaid Services",
        "grade": "A",
        "evidence_grade": "A",
        "type": "government_evidence_review",
        "note": "2025-07-02。区分主分析350例与全随机队列572例，并列明TriClip/G4混合比例；全队列T-TEER 281例中G4 197、legacy 84。KCCQ、TR、MAE和1年事件按队列记录。NCD要求CED研究有主动对照及至少24个月死亡/住院结局。",
    },
    {
        "id": "T16",
        "title": "HAS CNEDIMTS 7766 — TriClip G4 assessment, dimensions and MRI conditions",
        "url": "https://www.has-sante.fr/upload/docs/evamed/CNEDIMTS-7766_TRICLIP_G4_17%20juin%202025_7766_avis.pdf",
        "publisher": "Haute Autorité de santé",
        "grade": "B",
        "evidence_grade": "B",
        "type": "government_hta_report",
        "note": "2025-06-17。转述CE IFU的MRI条件：1.5/3 T、40 T/m、全身SAR 2 W/kg、15分钟连续扫描温升≤3.1°C、3T一对clip伪影约40 mm。属于法国HTA对CE标签的转述，不冒充美国P230007C原文。",
    },
]


def upsert(rows: list[dict], row: dict, key: str) -> None:
    for i, old in enumerate(rows):
        if old.get(key) == row[key]:
            rows[i] = {**old, **row}
            return
    rows.append(row)


def param(claim_id: str, name: str, value: str, source_id: str, page: int | None,
          section: str, excerpt: str, explanation: str, relevance: str,
          grade: str, status: str = "fact", uncertainty: str = "") -> dict:
    source = next(s for s in SOURCES if s["id"] == source_id)
    return {
        "parameter": name,
        "value": value,
        "applies_to": "TriClip G4 System",
        "condition": source["title"] + (f"，物理页{page}" if page else ""),
        "source_ids": [source_id],
        "evidence_grade": grade,
        "status": status,
        "claim_id": claim_id,
        "parameter_name_en": section,
        "applicable_model": "TriClip G4 System",
        "applicable_conditions": f"{source_id}" + (f" p{page}" if page else "") + f"；{section}",
        "primary_source_id": source_id,
        "primary_source_url": source["url"] + (f"#page={page}" if page else ""),
        "source_type": source["type"],
        "document_title": source["title"],
        "document_version": "EL2140056 / 2024-03-28" if source_id == "T13" else ("2024-04-01" if source_id == "T14" else ("2025-07-02" if source_id == "T15" else "2025-06-17")),
        "page_number": page,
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
    base["status"] = "G4 delivery UDI and full 56-page IFU verified; dimensions/working lengths/contraindications added; approval-letter PAS and CMS trial device mix recorded; separate implant UDI remains unverified"
    for source in SOURCES:
        upsert(base["sources"], source, "id")
    base["identity"]["g4_clip_implant_status"] = "P230007C confirms the implant is a component of the TriClip G4 Delivery System; no separate implant REF/UDI was found in the executed openFDA TriClip/MitraClip queries. This is not proof that no standalone identifier exists."
    base["device_description"] = "TriClip G4 is a next-generation transcatheter edge-to-edge repair system; SSED states TriClip G4 implant is identical to MitraClip G4 implant in formulation, geometry, sterilization and manufacturing; G4 System added two additional implant sizes; same TriClip steerable guide catheter used across generations. P230007C adds controlled simultaneous or independent gripper actuation, repeated open/close and repositioning before deployment."
    base["regulatory"]["approval_letter"] = {
        "source_id": "T14",
        "prescription_and_training_restricted": True,
        "annual_model_level_distribution_data_required": True,
        "continued_followup_through_years": 5,
        "boundary": "PAS要求不等于5年结果已经发表。",
    }
    base["open_items"] = [
        "独立TriClip G4 clip implant REF/UDI；IFU只证明植入物是TDS组成部分",
        "SSED与NEJM主要终点数值差异的统计分析集/定义原因",
        "TRILUMINATE 5年结果及CMS要求的长期主动对照证据",
        "G4与旧代/G5的完整工程差异、专利与同口径竞品矩阵",
        "MAUDE UDI/REF级逐条审计与各地区召回批次核对",
    ]
    upsert(base.setdefault("conflicts", []), {
        "topic": "TRILUMINATE并非全G4",
        "detail": "CMS证据表显示主分析350例的器械组中TriClip 81、G4 91；全随机队列T-TEER 281例中G4 197、legacy 84。不能把整个试验写成G4-only临床研究。",
    }, "topic")

    additions = [
        param("TRICLIP-G4-C009", "完整IFU文档与型号", "P230007C；EL2140056（2024-03-28）；56页；TCDS0301与TSGC0201；植入物为TDS组成部分", "T13", 1, "Cover / Instructions for Use", "TriClip G4 Delivery System REF TCDS0301; TriClip Steerable Guide Catheter REF TSGC0201; INSTRUCTIONS FOR USE; EL2140056 (2024-03-28)", "旧档的原始IFU缺口已补。IFU没有给独立植入物REF，反而明确植入物包含在TDS内，不能把未找到独立UDI误写成器械不存在。", "用于精确建档、BOM、UDI边界和版本追溯。", "A"),
        param("TRICLIP-G4-C010", "四种clip精确尺寸", "NT：臂宽4 mm、长度9 mm；NTW：臂宽6 mm、长度9 mm；XT：臂宽4 mm、长度12 mm；XTW：臂宽6 mm、长度12 mm。120°最小抓握宽度NT/NTW 17 mm、XT/XTW 22 mm；180°标称植入宽度NT/XT 20 mm、NTW/XTW 25 mm", "T13", 4, "Table 2 — TriClip G4 System Dimensions", "Arm Width maximum mm: 4, 6, 4, 6; Maximum Arm (Coaptation) Length: 9, 12 mm; Grasping Area at 120 degrees minimum: 17, 22 mm; Implant Width at 180 degrees nominal: 20, 25 mm", "把旧档仅有4/6 mm片段升级为完整四维尺寸表。17/22、20/25、4/6、9/12是不同角度和定义，不能合并为一个尺寸。", "用于clip尺寸选型、解剖匹配、夹合区域和工程图纸对标。", "A"),
        param("TRICLIP-G4-C011", "输送系统与导引鞘工作尺寸", "TDS工作长度109.5 cm、远端轴外径5.3 mm/16 Fr；TSGC工作长度80.0 cm、轴外径8.4 mm/25 Fr", "T13", 4, "Table 2 — Delivery System and Guide dimensions", "TriClip G4 Delivery System: Working Length 109.5 cm; Catheter Distal Shaft Outer Diameter 5.3 mm (16 Fr). TriClip Steerable Guide Catheter: Working Length 80.0 cm; Catheter Shaft Outer Diameter 8.4 mm (25 Fr)", "分别记录TDS和TSGC，避免把16 Fr远端轴与25 Fr导引鞘混写。", "用于股静脉入路、导管/导引鞘兼容和机械设计。", "A"),
        param("TRICLIP-G4-C012", "抓握与重新定位能力", "植入物可锁定/解锁并重复开合以重新定位；双侧Gripper可同时或分别操作，IFU建议先尝试同时抓握；释放前需影像确认双叶插入和TR", "T13", 16, "20.0 Grasping the leaflets and verifying the grasp", "Simultaneous leaflet capture with both Grippers should be attempted first ... Raising and lowering the Gripper(s) can be done simultaneously or independently.", "把Controlled Gripper Actuation落实到IFU操作步骤，而非只保留营销名称。重复开合不代表可无限操作或在任意位置安全回收。", "用于抓握状态机、SLDA风险、影像验证和操作流程设计。", "A"),
        param("TRICLIP-G4-C013", "禁忌证与材料", "抗凝不耐受/不可治疗过敏；对镍钛合金或钴铬合金不可治疗超敏；活动性心内膜炎或三尖瓣活动感染", "T13", 5, "3.0 Contraindications", "Intolerance, including allergy or untreatable hypersensitivity, to procedural anticoagulation; Untreatable hypersensitivity to Implant components (nickel-titanium alloy, cobalt-chromium alloy); Active endocarditis or other active infection of the tricuspid valve", "材料禁忌和感染/抗凝条件直接来自完整IFU，不再依赖摘要。", "用于材料选型、患者筛查和禁忌证数据模型。", "A"),
        param("TRICLIP-G4-C014", "患者选择与手术救援条件", "需多学科团队；应有即时心血管外科支持；钙化抓握区、>2 cm严重对合缺损、严重瓣叶缺损和Ebstein anomaly需评估；妊娠/哺乳、<18岁等人群安全性有效性未建立", "T13", 5, "5.0 Precautions / 8.0 Patient Selection", "The TriClip G4 System should be implanted ... in a facility with immediate access to cardiovascular surgery ... severe coaptation defect (>2 cm) ... The safety and effectiveness ... has not been established ... Pregnant or lactating women; Pediatric patients less than 18 years old", "适应证之外还需保留解剖和救援条件。IFU的>2 cm是严重对合缺损评估条件，不与其他综述的7–10 mm预测阈值混用。", "用于中心准入、患者选择、外科救援和临床评价。", "A", "fact", "该参数综合p5与p8；两页均需回查。"),
        param("TRICLIP-G4-C015", "灭菌与附件状态", "TDS与TSGC分别包装、环氧乙烷灭菌；硅胶垫和紧固件随TSGC无菌提供且一次性；Stabilizer/Lift/Support Plate为非无菌提供，每次使用前需清洁/消毒/灭菌", "T13", 9, "10.0 Sterilization and Packaging", "The TriClip G4 Delivery System and TriClip Steerable Guide Catheter are individually packaged and sterilized with ethylene oxide gas ... The Stabilizer, Lift, and Support Plate are provided separately as non-sterile ... prior to each use.", "主机耗材与可复用附件不能统一写成全部无菌一次性；附件处理进入流程验证。", "用于灭菌、包装、附件复用和医院感染控制。", "A"),
        param("TRICLIP-G4-C016", "MRI条件与伪影（法国HTA转述CE IFU）", "1.5/3 T；最大空间梯度40 T/m；全身SAR 2 W/kg正常模式；15分钟连续扫描温升≤3.1°C；3T下一对clip伪影约40 mm", "T16", None, "IRM compatibilité", "Champ magnétique statique de 1,5 T ou 3 T; Gradient spatial ... 40 T/m; DAS ... 2 W/kg; augmentation maximale de la température ... 3,1°C après 15 minutes; artefact ... 40 mm ... 3 T", "这是HAS对CE标签的转述，提供可用工程参数，但不冒充美国IFU原文；额外植入物可能增大伪影。", "用于MRI条件、热安全、伪影和影像判读设计。", "B", "government HTA report of CE labeling", "需以目标地区最新IFU确认；不将法国HTA转述写成FDA原文。"),
        param("TRICLIP-G4-C017", "批准信与上市后义务", "处方及培训限制；年度报告按型号列销售/分销数量；premarket cohort每年随访至5年，KCCQ和TR级别每年完整率至少75%", "T14", 2, "Post-approval requirements", "Annual Report ... separately for each model number ... number of devices sold and distributed ... Continued Follow-up of the Premarket Cohort ... annually through 5 years ... KCCQ score and TR severity grade ... minimum of 75% completeness", "批准信给出长期证据和分母建设要求。PAS义务不等于结果已经公开；按型号销量可为不良事件解释提供分母。", "用于PMS、长期随访、型号级销售分母和证据完整性设计。", "A"),
        param("TRICLIP-G4-C018", "TRILUMINATE器械代际混合", "主分析350例器械组：legacy TriClip 81、G4 91；全随机队列T-TEER 281例：G4 197、legacy 84；全随机总队列572例", "T15", None, "TRILUMINATE evidence tables", "Primary 350: TriClip 81 (47.1%), TriClip G4 91 (52.9%). Full randomized cohort: 572; T-TEER 285/MT 287; among 281 T-TEER with device detail, TriClip 84/281 (29.9%), TriClip G4 197/281 (70.1%)", "把试验从“G4专属”纠正为混合代际证据。主分析和全随机队列的分母及器械比例分别保存。", "用于临床证据归因、代际亚组分析和宣传审查。", "A"),
        param("TRICLIP-G4-C019", "全随机队列一年结果与NCD研究要求", "全队列KCCQ改善16.5 vs 3.3；30天TR≤moderate 92.4% vs 6.3%；30天MAE自由率98.9%；1年死亡8.6% vs 8.0%、HFH 12.0% vs 13.2%。CMS CED要求主动对照和至少24个月死亡/住院结局", "T15", None, "Full randomized cohort and CED criteria", "KCCQ improvement 16.5 vs 3.3; TR moderate or less 92.4% vs 6.3%; freedom from MAEs 98.9%; all-cause mortality 8.6% vs 8.0%; HF hospitalization 12.0% vs 13.2%. CED: active comparator; primary outcomes ... through a minimum of 24 months.", "全队列结果不能与350例主分析或NEJM数值混合。死亡/HFH只是列示，不据此声称优效；NCD要求强调长期主动对照。", "用于长期临床研究、硬终点和证据缺口设计。", "A", "government evidence review", "CMS为证据综述，需与Tang等全队列论文原文进一步核对。"),
    ]
    for row in additions:
        upsert(package["key_parameters"], row, "claim_id")

    package["executive_summary_zh"] = "TriClip G4（P230007）已补入56页完整IFU、批准信、CMS全队列和HAS MRI证据。四种clip的尺寸、109.5 cm/80 cm工作长度及禁忌证可页级回查。TRILUMINATE不是G4-only：主分析器械组含81例legacy/91例G4，全随机T-TEER含84例legacy/197例G4。独立植入物UDI、SSED-vs-NEJM差异和5年结果仍待补。"
    package["technical_intro_zh"] = package["technical_intro_zh"][:2] + [
        "2026-12-23新增T13–T16：P230007C完整IFU、P230007A批准信、CMS NCD证据表和HAS法国HTA。尺寸、工作长度、禁忌证、灭菌和抓握流程按IFU物理页记录；MRI来自HAS对CE标签的转述；TRILUMINATE按主分析/全队列和legacy/G4比例拆分。"
    ]
    package["identity"]["g4_clip_implant_status"] = base["identity"]["g4_clip_implant_status"]
    upsert(package["fda_documents"], {
        "doc_id": "P230007C",
        "type": "original_ifu",
        "url": "https://www.accessdata.fda.gov/cdrh_docs/pdf23/P230007C.pdf",
        "pages": 56,
        "key_pages": [
            {"page": 1, "excerpt": "EL2140056 2024-03-28; REF TCDS0301 and TSGC0201"},
            {"page": 3, "excerpt": "System components; implant positions; repeated open/close and repositioning"},
            {"page": 4, "excerpt": "Four implant dimension sets; TDS 109.5 cm/16 Fr; TSGC 80 cm/25 Fr"},
            {"page": 5, "excerpt": "Indications, contraindications, warnings and precautions"},
            {"page": 8, "excerpt": "Patient selection and anatomical cautions"},
            {"page": 9, "excerpt": "EO sterilization and non-sterile reusable accessories"},
            {"page": 16, "excerpt": "Simultaneous or independent gripper operation; leaflet grasp verification"},
        ],
        "source_id": "T13",
    }, "doc_id")
    for document in package["fda_documents"]:
        if document.get("doc_id") == "P230007A":
            document["source_id"] = "T14"
    package["clinical_evidence"]["triluminate_pivotal"]["device_generation_mix"] = {
        "source_ids": ["T15"],
        "primary_350_device_arm": {"legacy_triclip": 81, "g4": 91},
        "full_randomized_cohort": {"total": 572, "tteer": 285, "medical_therapy": 287, "tteer_with_device_detail": 281, "legacy_triclip": 84, "g4": 197},
        "boundary": "TRILUMINATE is mixed-generation evidence, not a G4-only trial; keep analysis cohorts separate.",
    }
    package["clinical_evidence"]["full_randomized_cohort_cms"] = {
        "source_ids": ["T15"],
        "n": 572,
        "kccq_improvement": "16.5 vs 3.3",
        "tr_moderate_or_less_30d": "92.4% vs 6.3%",
        "mae_freedom_30d": "98.9%",
        "all_cause_mortality_1y": "8.6% vs 8.0%",
        "hfh_1y": "12.0% vs 13.2%",
        "boundary": "Government evidence-review table; do not mix with the 350-patient primary analysis or NEJM win-ratio values; verify against the full-cohort paper when available.",
    }
    package["unknowns"] = list(base["open_items"])
    upsert(package["conflicts"], next(x for x in base["conflicts"] if x["topic"] == "TRILUMINATE并非全G4"), "topic")
    package["boundaries"] = list(dict.fromkeys(package["boundaries"] + [
        "P230007C为56页完整IFU；命令行404 HTML未作为PDF证据。",
        "植入物是TDS组成部分；未找到独立UDI不等于不存在独立REF/UDI。",
        "17/22 mm、20/25 mm、4/6 mm、9/12 mm及16/25 Fr分别绑定角度、部件与定义。",
        "HAS MRI参数是CE标签的法国HTA转述，不冒充美国IFU原文。",
        "TRILUMINATE主分析和全队列均混合legacy TriClip与G4，不能写成G4-only临床证据。",
        "批准信的5年PAS要求不等于5年结果已公开。",
    ]))
    package["phase-ii-agent02_upgrade"] = {
        "evidence_cutoff": CUTOFF,
        "baseline": {"sources": 12, "key_parameters": 8, "direct_model_publications": 4},
        "current": {"sources": len(base["sources"]), "key_parameters": len(package["key_parameters"]), "direct_model_publications": len(package["publications"]["direct"])},
        "resolved": ["56页完整IFU", "四种clip精确尺寸", "TDS/TSGC工作长度", "禁忌证/灭菌/抓握", "批准信PAS", "试验代际混合比例"],
        "not_claimed": ["生产部署", "独立植入物UDI已锁定", "SSED与NEJM差异原因已解决", "TRILUMINATE 5年结果已公开", "G4-only临床试验", "HAS MRI转述等同FDA原文"],
    }
    BASE.write_text(json.dumps(base, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    PACKAGE.write_text(json.dumps(package, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(package["phase-ii-agent02_upgrade"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
