#!/usr/bin/env python3
"""Apply the 2026-12-23 Evita V800 FDA-original and flow-boundary upgrade."""
from __future__ import annotations
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "docs/data/flagship/07-EVITA-V800.json"
PACKAGE = ROOT / "docs/data/flagship/07-EVITA-V800.research-package-v1.json"
NOW = "2026-12-23T02:00:00+08:00"
CUTOFF = "2026-12-23"
SOURCES = [
    {"id": "V13", "title": "FDA K253647 original 510(k) clearance and summary — Evita V800/V600", "url": "https://www.accessdata.fda.gov/cdrh_docs/pdf25/K253647.pdf", "publisher": "FDA", "grade": "A", "evidence_grade": "A", "type": "regulatory_original", "note": "20页：3页决定函+1页Indications for Use+16页summary。物理页4为人群/固定与院内转运；物理页5-6（summary pp1-2）为器械描述和变更；物理页20为测试与无需临床数据。取代V12镜像作为这些结论的主证据。"},
    {"id": "V14", "title": "FDA K222024 original 510(k) clearance and summary — Evita V800/V600", "url": "https://www.accessdata.fda.gov/cdrh_docs/pdf22/K222024.pdf", "publisher": "FDA", "grade": "A", "evidence_grade": "A", "type": "regulatory_original", "note": "17页：2页决定函+1页Indications for Use+14页summary。物理页3为人群与用途；物理页4-5（summary pp1-2）为Infinity Acute Care System predicate、PC cockpit向嵌入式ECD迁移及可选GS500/PS500；物理页17为非临床测试与结论。"},
]


def upsert(rows: list[dict], row: dict, key: str) -> None:
    for i, old in enumerate(rows):
        if old.get(key) == row[key]:
            rows[i] = {**old, **row}
            return
    rows.append(row)


def make_param(claim_id: str, name: str, value: str, page: int, section: str, excerpt: str, explanation: str, relevance: str, uncertainty: str = "", source_id: str = "V13") -> dict:
    source = next(s for s in SOURCES if s["id"] == source_id)
    return {
        "parameter": name, "value": value, "applies_to": "Evita V800/V600",
        "condition": f"FDA {source_id}原始PDF物理页{page}", "source_ids": [source_id], "evidence_grade": "A", "status": "fact", "claim_id": claim_id,
        "parameter_name_en": section, "applicable_model": "Evita V800/V600", "applicable_conditions": f"FDA {source_id}物理页{page}；{section}",
        "primary_source_id": source_id, "primary_source_url": source["url"] + f"#page={page}", "source_type": "regulatory_original", "document_title": source["title"],
        "document_version": ("K222024 / 2023-05-16" if source_id == "V14" else "K253647 / 2026-05-07"),
        "page_number": page, "section": section, "original_excerpt": excerpt, "chinese_explanation": explanation,
        "verification_status": "verified", "verified_at": CUTOFF, "secondary_sources": [], "uncertainty": uncertainty, "engineering_relevance": relevance,
    }


def main() -> None:
    base = json.loads(BASE.read_text(encoding="utf-8"))
    package = json.loads(PACKAGE.read_text(encoding="utf-8"))
    base["generated_at"] = NOW
    package["generated_at"] = NOW
    for source in SOURCES:
        upsert(base["sources"], source, "id")
    base["status"] = "specific model/UDI locked; K222024 and K253647 FDA originals read; official datasheet page-level evidence; flow setting/performance/display domains separated; direct model clinical validation not found"
    base["specifications"]["flow_domain_boundary"] = {
        "inspiratory_flow_setting": "成人2–120 L/min；儿童/新生儿2–30 L/min（datasheet p2）",
        "performance_max_inspiratory_flow": "Max. 180 L/min, BTPS（datasheet p5 Performance data）",
        "displayed_waveform_flow": "Flow(t) −180至180 L/min（datasheet p5 Waveform displays）",
        "o2_therapy_constant_flow": "成人2–80、儿童2–30、新生儿2–15 L/min（datasheet p3）",
        "source_ids": ["V05"],
        "note": "三者不是同一参数；不能因p5有波形范围就否认同页Performance data的180 L/min最大吸气流量。",
    }
    base["specifications"]["ps500_battery_exchange_interval"] = "K253647：由4年延至6年（依据测试数据）；datasheet p6为6年"
    base["specifications"]["battery_runtime"] = {"internal_nimh": "无GS500 30分钟；带GS500 15分钟", "ps500_lfp": "无GS500 240分钟；带GS500 120分钟", "condition": "满电、新电池、典型通气；实际随配置与使用变化", "source_ids": ["V05"]}
    base["open_items"] = ["各地区/配置差异与Evita最新正式IFU；当前3.1n全文来自越南MOH镜像", "SmartCare/PS迁移后独立算法/临床性能研究", "MAUDE型号/UDI级逐条裁定、产品级专利与同口径竞品矩阵", "官方页面18.3英寸与IFU/datasheet 18.5英寸差异的厂商澄清"]
    base["unknowns"] = list(base["open_items"])
    upsert(base["conflicts"], {"topic": "180 L/min流量口径", "detail": "不是简单误读：datasheet p5同时含Performance data的Inspiratory flow Max. 180 L/min BTPS与Waveform displays的Flow(t) −180至180 L/min；p2另有成人2–120 L/min吸气设置。三者分开记录。"}, "topic")
    upsert(base["conflicts"], {"topic": "screen size", "detail": "官方产品页概述曾写18.3英寸；datasheet p7和3.1n IFU为18.5英寸/469.9 mm。采用18.5作为有页码规格，同时保留页面差异。"}, "topic")
    base["coverage_matrix"] = [x for x in base["coverage_matrix"] if "openFDA" in str(x.get("source", ""))]
    base["coverage_matrix"].extend([
        {"source": "FDA原始K222024/K253647", "status": "connected_with_sources", "result": "平台演进、适用人群、软件/报警/电池变化", "source_ids": ["V14", "V13"]},
        {"source": "官方datasheet", "status": "connected_with_sources", "result": "模式、流量、电源、电池与重量页级规格", "source_ids": ["V05"]},
        {"source": "型号级临床论文", "status": "absent_after_exact_search", "result": "2026-12-20精确PubMed检索0条；不等于临床无效", "source_ids": []},
    ])
    for claim in package["key_parameters"]:
        if claim.get("primary_source_id") == "V12":
            claim["primary_source_id"] = "V13"
            claim["primary_source_url"] = SOURCES[0]["url"] + (f"#page={claim['page_number']}" if claim.get("page_number") else "")
            claim["source_type"] = "regulatory_original"
            claim["document_title"] = SOURCES[0]["title"]
            claim["evidence_grade"] = "A"
            claim["status"] = "fact (FDA original)"
            if "V13" not in claim["source_ids"]:
                claim["source_ids"].append("V13")
    for doc in package["fda_documents"]:
        if doc.get("doc_id") == "K253647":
            doc["source_id"] = "V13"
            doc["key_pages"] = [
                {"page": 4, "excerpt": "Indications for Use: adults/pediatrics/neonates >=0.4 kg; stationary or intrahospital transport; trained personnel"},
                {"page": 5, "excerpt": "Summary p1: K222024 predicate; Servo-U K180098 reference; basic display+ventilation unit"},
                {"page": 6, "excerpt": "Summary p2: decelerating-flow setting; MV alarm source; Autoset; driving-pressure procedure; PEEP/FiO2 view; SmartCare Java→MATLAB/Simulink; PS500 4→6 years"},
                {"page": 20, "excerpt": "Summary p16: non-clinical testing; no clinical performance data required; substantial equivalence, not clinical superiority"},
            ]
    upsert(package["fda_documents"], {"doc_id": "K222024", "type": "510k_clearance_summary_original", "url": SOURCES[1]["url"], "pages": 17, "key_pages": [
        {"page": 3, "excerpt": "Indications for Use: adults/pediatrics/neonates >=0.4 kg; stationary or intrahospital transport"},
        {"page": 4, "excerpt": "Summary p1: device description and configuration"},
        {"page": 5, "excerpt": "Summary p2: Infinity K093633 predicate; PC-based cockpit to embedded control display; reduced hardware complexity; optional GS500/PS500"},
        {"page": 17, "excerpt": "Summary p14: non-clinical tests and substantial-equivalence conclusion"},
    ], "source_id": "V14"}, "doc_id")
    additions = [
        make_param("EVITA-C021", "K222024平台演进", "由Infinity Acute Care System Workstation Critical Care（K093633）的PC-based Cockpit转为Embedded Control Display；减少硬件复杂度；GS500与PS500可作为选项", 5, "K222024 Summary — Device changes", "functional integration of the Infinity series C cockpit ... changing PC based Cockpit technology to an Embedded Control Display (ECD) technology ... hardware complexity has been reduced ... Gas supply Unit ... Power supply Unit as an option", "K222024把Evita V800/V600的技术演进锚定到Infinity K093633，说明从PC cockpit到嵌入式显示控制的架构变化；这不是临床优效证据。", "用于监护/呼吸设备的计算平台、显示控制与硬件复杂度评估。", source_id="V14"),
        make_param("EVITA-C022", "VC减速流量设置", "VC模式新增decelerating-flow设置；只是设置项，不是新通气模式；参照Servo-U/n 2.1（K180098）", 6, "K253647 Summary — Ventilation/Functions", "Decelerating-flow setting in VC modes (setting only; no new mode; comparable to SERVO-U/n 2.1, K180098)", "K253647明确减速流量是VC设置，不应作为新模式计数；Servo-U是参照设备而非Evita的前代。", "用于通气波形、控制参数与注册对照设计。"),
        make_param("EVITA-C023", "SmartCare/PS实现迁移", "SmartCare/PS从Java迁移到MATLAB/Simulink；算法行为、报警、阈值与IFU保持不变；以软件V&V验证等同", 6, "K253647 Summary — Software implementation", "SmartCare/PS migrated from Java to MATLAB/Simulink; algorithm behavior, alarms, thresholds, and IFU remain unchanged; equivalence verified by software V&V", "这是实现技术迁移，不是临床算法升级；公开摘要没有给出模型覆盖率、数值容差或独立临床验证。", "用于算法工程化、模型迁移、回归测试与软件配置管理。", "公开摘要未给测试用例数、数值容差与覆盖率，不能由‘V&V通过’推导临床等同。"),
        make_param("EVITA-C024", "PS500 LFP电池更换周期", "由4年延至6年；依据测试数据；datasheet p6同样列6年", 6, "K253647 Summary — Hardware/Labeling/Accessories", "PS500 LFP battery replacement interval extended from 4 to 6 years based on test data", "K253647提供电池维护周期变化及其测试依据；维护周期不是单次续航，续航仍是datasheet中的120/240分钟（视GS500配置）。", "用于电池寿命、维护计划、备件与全生命周期成本评估。"),
        make_param("EVITA-C025", "报警与临床决策支持增强", "可选吸气/呼气/泄漏校正分钟通气量报警源（默认呼气）；MV/RR/VT限值Autoset；自动驱动压程序计算Pplat/Pdrive/Cstat；PEEP/FiO2视图仅显示", 6, "K253647 Summary — Ventilation/Functions and Alarms", "selectable minute-volume alarm source ... default expiratory; simultaneous adjustment of alarm limits for MV/RR/VT (Autoset); automated driving-pressure procedure ... display/decision-support only; PEEP/FiO2 view (display-only, no therapy)", "报警来源和Autoset改变配置工作流；驱动压与PEEP/FiO2为显示/决策支持，不自动改变治疗；摘要另称底层报警检测逻辑、阈值和时序不变。", "用于报警来源、默认配置、决策支持与治疗控制边界验证。"),
        make_param("EVITA-C026", "校准、更新与时间同步", "O2传感器可经GS500校准（算法不变）；除服务PC外支持服务器触发更新；新增NTP时间同步（不影响治疗）", 6, "K253647 Summary — Infrastructure/Maintenance", "O2-sensor calibration additionally possible via GS500 (same algorithm as predicate); server-triggered software update available in addition to local service-PC; NTP time synchronization added (no therapy impact)", "服务器触发更新与NTP扩大网络依赖，但摘要将NTP标为不影响治疗；不能据此省略更新失败、回退和时钟异常测试。", "用于网络化运维、传感器校准、更新签名/回退与时间数据一致性设计。"),
    ]
    for row in additions:
        upsert(package["key_parameters"], row, "claim_id")
    for claim in package["key_parameters"]:
        if claim.get("claim_id") == "EVITA-C005":
            claim["value"] = "O2-therapy恒定流量：成人2–80、儿童2–30、新生儿2–15 L/min；Pmax 4–55 cmH2O；FiO2 21–100%。180 L/min性能/波形字段不属于本行O2治疗。"
            claim["chinese_explanation"] = "官方技术数据p3只用于本行O2治疗流量、压力与FiO2；p5的180 L/min性能最大值和−180至180 L/min波形范围另存，不作为本行治疗设置上限。"
            claim["uncertainty"] = "HFNC命名与各模式限制需以最新IFU核对；本行只采纳p3的O2治疗值。"
        if claim.get("claim_id") == "EVITA-C018":
            claim["value"] = "VT成人100–3000mL、儿童20–300mL、新生儿2–100mL；RR成人0.5–98/min、儿童/新生儿0.5–150/min；吸气设置成人2–120、儿童/新生儿2–30 L/min；性能最大吸气流量180 L/min BTPS；波形显示Flow(t) −180至180 L/min"
            claim["original_excerpt"] = "p2: Inspiratory flow Adults 2 to 120 L/min, Pediatric/Neonates 2 to 30 L/min; p5 Performance data: Inspiratory flow Max. 180 L/min, BTPS; p5 Waveform displays: Flow(t) -180 to 180 L/min"
            claim["chinese_explanation"] = "吸气设置范围、性能最大吸气流量和波形显示范围分开记录。p5确实同时含180 L/min性能上限与−180至180波形范围；旧‘只是波形误读’的纠正过度，已修正。"
            claim["uncertainty"] = "不得将性能最大值180 L/min写成所有患者模式的默认设置上限；具体模式/配置需按IFU。"
            claim["secondary_sources"] = [
                {"source_id": "V05", "page": 5, "section": "Performance data", "excerpt": "Inspiratory flow Max. 180 L/min, BTPS"},
                {"source_id": "V05", "page": 5, "section": "Waveform displays", "excerpt": "Flow(t) -180 to 180 L/min"},
            ]
        if claim.get("claim_id") == "EVITA-C019":
            claim["chinese_explanation"] = "官方技术数据第6页逐项列出电源输入、功耗、NiMH内部电池与PS500 LFP电池类型及续航；与旧记录一致。K253647另将PS500 LFP更换周期由4年延至6年，维护周期不能与单次续航混用。"
            if "V13" not in claim["source_ids"]:
                claim["source_ids"].append("V13")
    package["technical_intro_zh"] = [
        package["technical_intro_zh"][0],
        "K222024原始FDA摘要把平台演进锚定为Infinity K093633的PC-based Cockpit向Embedded Control Display迁移，并降低硬件复杂度。K253647原始摘要进一步确认：VC减速流量只是设置项；SmartCare/PS从Java迁移至MATLAB/Simulink而算法行为不变；PS500 LFP更换周期由4年延至6年；新增报警来源、Autoset、驱动压程序、PEEP/FiO2视图、NTP和服务器触发更新。",
        "流量必须按四个口径阅读：p2吸气设置（成人2–120、儿童/新生儿2–30 L/min）、p5性能最大吸气流量180 L/min BTPS、p5波形显示−180至180 L/min，以及p3 O2治疗恒定流量（成人2–80、儿童2–30、新生儿2–15 L/min）。这些数字可同时为真，不互相替代。",
    ]
    for event in package["technology_timeline"]:
        if event["date"] == "2023-05-16":
            event["event"] = "K222024：由Infinity K093633的PC cockpit迁移到嵌入式ECD；Evita V800/V600获准"
            event["source_ids"] = ["V02", "V14"]
        if event["date"] == "2026-05-07":
            event["event"] = "K253647：SmartCare Java→MATLAB/Simulink、报警/决策支持、NTP/服务器更新、PS500更换周期4→6年"
            event["source_ids"] = ["V11", "V13"]
    upsert(package["engineering_verification"], {"test": "K253647非临床V&V与临床数据边界", "acceptance": "电气/EMC/报警/软件/网络安全/附件/可用性等测试支撑实质等同；SmartCare迁移以软件V&V验证行为等同", "result": "K253647 summary p16（PDF物理页20）：临床性能数据无需用于本次实质等同；不是临床优效证明", "doc": "K253647", "page": 20, "grade": "A"}, "test")
    upsert(package["engineering_verification"], {"test": "K222024平台与非临床验证", "acceptance": "与Infinity K093633比较；覆盖软件、电气、EMC、报警、波形、附件与可用性", "result": "K222024 summary p14（PDF物理页17）：非临床测试支撑实质等同；不构成独立临床验证", "doc": "K222024", "page": 17, "grade": "A"}, "test")
    for question in [
        {"question": "SmartCare/PS从Java迁移到MATLAB/Simulink是否等于算法升级？", "core_finding": "不等于。K253647明确算法行为、报警、阈值和IFU不变，迁移以软件V&V验证等同。", "evidence": ["K253647 PDF物理页6"], "reasoning": "实现语言与工具链变化不等同临床功能变化；应重点验证数值一致性和运行时行为。", "limitations": "摘要未公开测试覆盖率、数值容差和独立临床结果。", "rd_implication": "建立模型/代码双基准、边界患者状态和回归测试，记录编译器与运行时版本。", "source_ids": ["V13"]},
        {"question": "Evita V800的180 L/min是否只是波形范围误读？", "core_finding": "不是。datasheet p5的Performance data同时给出Inspiratory flow Max. 180 L/min BTPS，Waveform displays另列Flow(t) −180至180 L/min；p2还有成人2–120 L/min设置范围。", "evidence": ["官方datasheet p2/p5"], "reasoning": "设置、性能上限和显示范围是三个字段；不能拿一个否定另一个。", "limitations": "不同通气模式与配置的限制仍需IFU核对。", "rd_implication": "参数模型必须携带measurement_domain和mode/configuration，避免同名字段合并。", "source_ids": ["V05"]},
    ]:
        upsert(package["rd_questions"], question, "question")
    package["unknowns"] = list(base["open_items"])
    upsert(package["conflicts"], next(x for x in base["conflicts"] if x["topic"] == "180 L/min流量口径"), "topic")
    upsert(package["conflicts"], next(x for x in base["conflicts"] if x["topic"] == "screen size"), "topic")
    package["boundaries"] = ["2026-12-23已读取K253647原始FDA PDF（V13）；V12仅保留历史镜像记录；非临床测试与无需临床数据不等于临床优效。" if "官方 FDA PDF 本环境未下载" in x else x for x in package["boundaries"]]
    package["boundaries"] = list(dict.fromkeys(package["boundaries"] + [
        "K253647的实质等同与软件V&V不等于临床优效；SmartCare迁移不改变算法行为的声明仅来自监管摘要。",
        "180 L/min性能上限、−180至180波形范围与2–120/2–30设置范围必须按字段分开；不与O2治疗流量混算。",
        "PS500更换周期4→6年不是电池单次续航；续航仍按配置为120/240分钟。",
    ]))
    package["phase-ii-agent02_upgrade"] = {
        "evidence_cutoff": CUTOFF, "baseline": {"sources": 12, "key_parameters": 20, "direct_model_papers": 0},
        "current": {"sources": len(base["sources"]), "key_parameters": len(package["key_parameters"]), "direct_model_papers": 0},
        "resolved": ["K222024/K253647 FDA原件", "SmartCare实现迁移", "PS500维护周期", "流量设置/性能/显示边界", "报警与网络运维变化"],
        "not_claimed": ["生产部署", "Evita直接临床验证", "SmartCare独立算法等同验证", "官方IFU官方主机获取", "专利覆盖"],
    }
    BASE.write_text(json.dumps(base, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    PACKAGE.write_text(json.dumps(package, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(package["phase-ii-agent02_upgrade"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
