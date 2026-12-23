#!/usr/bin/env python3
"""Apply the 2026-12-23 Masimo Root 9695 configuration and module-evidence upgrade."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "docs/data/flagship/10-MASIMO-ROOT.json"
PACKAGE = ROOT / "docs/data/flagship/10-MASIMO-ROOT.research-package-v1.json"
NOW = "2026-12-23T03:20:00+08:00"
CUTOFF = "2026-12-23"

SOURCES = [
    {
        "id": "R09",
        "title": "Masimo Product Catalog Q3 2019 — Root 9695, modules, sensors and software (manufacturer document mirror)",
        "url": "https://nda.ru/media/product/catalog/masimo/masimo%20product%20catalog%20q3%202019.pdf",
        "publisher": "Masimo（文件作者）；NDA（第三方镜像）",
        "grade": "C",
        "evidence_grade": "C",
        "type": "manufacturer_catalog_mirror",
        "note": "第三方镜像的Masimo 2019产品目录。列9695 Root NIBP/Temp、SedLine 9513、RD SedLine cable 4298、Sketch 9899、Trace 9853及Trace Renewal 4330。只作配置/部件候选，不能替代各模块最新IFU。",
    },
    {
        "id": "R10",
        "title": "FDA K142394 original 510(k) clearance and summary — Masimo Root Monitoring System",
        "url": "https://www.accessdata.fda.gov/cdrh_docs/pdf14/K142394.pdf",
        "publisher": "FDA",
        "grade": "A",
        "evidence_grade": "A",
        "type": "regulatory_original",
        "note": "决定函2页+Indications 2页+summary 11页。summary p3（其页脚为原提交PDF总页47）记录K140188 predicate与新增Radius-7；p4-7为模块和系统操作；p10-11为非临床测试、无临床试验与结论。K142394不是Root最早起点，K140188才是该文件的直接predicate。",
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
          grade: str = "A", uncertainty: str = "") -> dict:
    source = next(s for s in SOURCES if s["id"] == source_id)
    return {
        "parameter": name,
        "value": value,
        "applies_to": "Root 9695" if claim_id == "ROOT-C014" else "Root system",
        "condition": f"{source['title']}" + (f"，页{page}" if page else ""),
        "source_ids": [source_id],
        "evidence_grade": grade,
        "status": "fact",
        "claim_id": claim_id,
        "parameter_name_en": section,
        "applicable_model": "Root 9695 with NIBP and Temperature" if claim_id == "ROOT-C014" else "Masimo Root Monitoring System",
        "applicable_conditions": f"{source_id}" + (f" p{page}" if page else "") + f"；{section}",
        "primary_source_id": source_id,
        "primary_source_url": source["url"] + (f"#page={page}" if page else ""),
        "source_type": source["type"],
        "document_title": source["title"],
        "document_version": "Q3 2019" if source_id == "R09" else "K142394 / 2014-11-25",
        "page_number": page,
        "section": section,
        "original_excerpt": excerpt,
        "chinese_explanation": explanation,
        "verification_status": "verified",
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
    base["title_zh"] = "Masimo Root 9695 多参数患者监护与连接平台"
    base["title_en"] = "Masimo Root 9695 Patient Monitoring and Connectivity Platform"
    package["title_zh"] = base["title_zh"]
    package["title_en"] = base["title_en"]
    for source in SOURCES:
        upsert(base["sources"], source, "id")
    base["status"] = "Root 9695 target configuration locked; K142394/K151644 FDA originals read; operator-manual page-level evidence; external SpO2 source and module boundaries recorded; direct platform clinical validation not found"
    target = {
        "model": "9695",
        "name": "Root with noninvasive blood pressure and temperature",
        "udi_dis": ["00843997011907", "00843997013666"],
        "integrated_functions": ["NIBP", "Temperature"],
        "not_integrated_by_default": ["SpO2", "SpCO", "SpMet", "SpHb", "RRa", "CO2/麻醉气体", "EEG/PSI"],
        "external_signal_sources": ["Radical-7", "Radius-7", "ISA/MOC-9 modules", "SedLine MOC-9"],
        "evidence": ["R01", "R05", "R07", "R09"],
        "boundary": "9695的NIBP与温度是内置；血氧及其他测量来自外接模块/传感器。套装内容、软件与地区仍按订单和最新IFU核对。",
    }
    base["target_configuration"] = target
    package["target_configuration"] = target
    base["open_items"] = [
        "9695实际订单配置、软件版本、地区和随附传感器/线缆清单",
        "各外接模块最新IFU、性能证据与独立临床研究",
        "180 VA与65 W、3.37与3.63 kg、0–50与10–40°C的版本/配置澄清",
        "产品级专利、同口径竞品及MAUDE UDI/配置级逐条审计",
    ]
    base["unknowns"] = list(base["open_items"])
    upsert(base["conflicts"], {
        "topic": "Root 9695内置与外接测量边界",
        "detail": "NIBP/温度为内置；SpO2/SpCO/SpMet/SpHb/RRa来自Radical-7或Radius-7等外接设备，CO2与EEG/PSI来自ISA或SedLine/MOC-9。不能写成9695内置全部测量。",
    }, "topic")
    upsert(base["conflicts"], {
        "topic": "ISA模块与Root系统道路救护车用途",
        "detail": "K142394允许ISA CO2模块本身用于道路救护车，但K151644与Root手册限制Root+ISA系统组合不用于道路救护车；模块能力与系统适应证必须分开。",
    }, "topic")

    additions = [
        param("ROOT-C014", "Root 9695精确目标配置", "Root with NIBP and Temperature；UDI 00843997011907/00843997013666；内置NIBP和温度；外接Radical-7/Radius-7/MOC-9提供其他测量", "R09", None, "Monitoring Devices — PN 9695", "Root With Noninvasive Blood Pressure and Temperature. For use with Radical-7, Radius-7 and MOC-9 modules. Integrated Blood Pressure Module. Integrated Temperature Module", "以9695作为本档案的精确目标配置；UDI身份由R01、监管变化由R05、操作手册由R07交叉支持。SpO2等不是9695默认内置测量。", "用于精确产品建档、采购配置、模块兼容与证据归集。", "C", "目录为第三方镜像；实际订单、软件、地区与随附物料仍需确认。"),
        param("ROOT-C015", "K142394相对K140188的新增", "直接predicate为K140188；K142394新增可连接Radius-7；保留Radical-7、ISA、SedLine和Patient SafetyNet网络能力", "R10", 7, "K142394 Summary p3（原提交页脚47）", "The predicate device, Masimo Root Monitoring System (Root) was cleared in K140188 ... The main difference is that the subject device includes the addition of the optionally connected Masimo Radius-7 Pulse Oximeter", "K142394不是无起点的基础档案：其直接predicate为K140188，新增Radius-7。后续K151644再增加内部温度/NIBP，形成K140188→K142394→K151644监管链。", "用于产品代际、模块接入与监管变更链分析。"),
        param("ROOT-C016", "K151644内部模块的技术来源", "内部温度模块技术见Welch Allyn Spot Ultra/LXi（K101680）；内部NIBP模块技术见Zoll R Series（K090989）；均为既有技术整合", "R10", None, "K151644 Summary p2 — Module predicates", "Internal temperature module ... Welch Allyn Spot Ultra Vital Signs/Welch Allyn Spot Vital Signs LXi per K101680; Internal non-invasive blood pressure (NIBP) module ... integrated in Zoll R Series per K090989", "K151644明确内部温度和NIBP的既有模块来源：温度对应Welch Allyn K101680，NIBP对应Zoll R Series K090989；这是既有技术整合，不是Root整机获得这些平台的全部功能或临床证据。", "用于模块级技术血缘、供应商/既有平台整合与等同性研究。", "A", "温度与NIBP的既有平台来源不代表Root整机获得这些平台的全部功能或临床证据。"),
        param("ROOT-C017", "外接血氧与模块/传感器边界", "SpO2、SpCO、SpMet、SpHb、RRa由Radical-7或Radius-7等外接设备提供；SedLine使用MOC-9模块与RD SedLine线缆/传感器；9695不默认内置这些测量", "R09", None, "Root modules and SedLine accessories", "9695 for use with Radical-7, Radius-7 and MOC-9 modules; 9513 SedLine Kit includes SedLine MOC-9 Module and RD SedLine Patient Cable; 4298 RD SedLine Patient Cable", "把主机、测量模块、线缆和传感器分层。SedLine 9513等只作部件候选，具体传感器需按年龄、地区与最新IFU选择。", "用于模块BOM、线缆/传感器兼容、备件与配置验证。", "C", "目录镜像不提供2026年最新兼容清单；不把部件号写成当前订单必然随附。"),
        param("ROOT-C018", "软件与数据工具", "Masimo Sketch 9899用于网络配置；Masimo Trace 9853用于数据下载/报告且需激活、许可1年；Trace Renewal 4330为续期", "R09", None, "Software — Sketch and Trace", "9899 Masimo Sketch Configuration Software ... Compatible with Root and Root NIBPT; 9853 Masimo Trace Data Analysis and Reporting Tool (USB) ... Licensing: Requires license activation. License duration 1 year; 4330 Masimo Trace Renewal License", "数据下载与报告不是Root本体无限期内置能力；Trace存在激活和一年许可边界，采购和科研数据流程需计入。", "用于配置管理、趋势数据导出、软件许可和科研数据管道评估。", "C", "目录只说明工具与许可，不证明数据格式、波形完整性或当前版本兼容。"),
        param("ROOT-C019", "ISA道路救护车用途的系统边界", "ISA CO2模块本身可用于道路救护车；但Root与可选ISA组合在K151644/Root手册中不用于道路救护车", "R10", 4, "K142394 Indications p2（原提交页脚44）/ K151644 Indications", "ISA CO2 is also intended to be used in road ambulances; K151644: Root Monitoring System, when used with optional ISA module, is not intended to be used in road ambulances", "模块本身的用途与Root+模块组合的系统用途不同。即使传感器/模块支持移动环境，也不能绕过Root系统标签限制。", "用于移动监护、院前急救和系统级标签风险分析。"),
    ]
    # Correct the source-id typo embedded in the narrative before adding rows.
    additions[2]["source_ids"] = ["R05"]
    additions[2]["primary_source_id"] = "R05"
    additions[2]["primary_source_url"] = "https://www.accessdata.fda.gov/cdrh_docs/pdf15/K151644.pdf"
    additions[2]["source_type"] = "regulatory_original"
    additions[2]["document_title"] = "FDA K151644 original 510(k) clearance and summary — Masimo Root"
    additions[2]["document_version"] = "K151644 / 2016-02-12"
    for row in additions:
        upsert(package["key_parameters"], row, "claim_id")

    package["technical_intro_zh"] = [
        package["technical_intro_zh"][0],
        "本档案将Root 9695（NIBP+Temperature）作为精确目标配置。NIBP和温度为内置；SpO2/SpCO/SpMet/SpHb/RRa来自Radical-7或Radius-7等外接设备，ISA与SedLine经MOC-9接入。监管链为K140188→K142394（新增Radius-7）→K151644（新增内部温度/NIBP），不再把K142394当作无predicate的起点。",
        "K151644还给出内部温度模块的Welch Allyn K101680来源与内部NIBP的Zoll R Series K090989来源。ISA CO2模块本身可用于道路救护车，但Root+ISA系统组合不用于该场景。模块、主机、线缆、传感器和软件许可均分层记录。",
    ]
    upsert(package["fda_documents"], {
        "doc_id": "K142394",
        "type": "510k_clearance_summary_original",
        "url": "https://www.accessdata.fda.gov/cdrh_docs/pdf14/K142394.pdf",
        "pages": 15,
        "key_pages": [
            {"page": 3, "excerpt": "Indications: Root monitoring, remote viewing/alarming; Radical-7/Radius-7/ISA/SedLine populations and environments"},
            {"page": 6, "excerpt": "Summary p2: module technologies; Root as alternative user interface and Patient SafetyNet connection"},
            {"page": 7, "excerpt": "Summary p3: K140188 predicate and Radius-7 addition; pass-through data channel"},
            {"page": 10, "excerpt": "Summary p10: non-clinical electrical/EMC/alarm/wireless/software/mechanical/environmental testing"},
            {"page": 15, "excerpt": "Summary p11: no clinical testing; substantial-equivalence conclusion"},
        ],
        "source_id": "R10",
    }, "doc_id")
    upsert(package["engineering_verification"], {
        "test": "K142394原始非临床与临床边界",
        "acceptance": "电气、EMC、报警、生物相容、可用性、无线、软件、机械/环境与清洁验证",
        "result": "K142394 summary pp10-11：要求与性能规格满足；未做临床试验；实质等同不是Root平台独立临床结局",
        "doc": "K142394",
        "page": 15,
        "grade": "A",
    }, "test")
    for question in [
        {"question": "Root 9695是否内置SpO2/CO2/EEG等全部测量？", "core_finding": "不是。9695内置NIBP和温度；血氧来自Radical-7/Radius-7，CO2与EEG/PSI分别来自ISA和SedLine/MOC-9模块。", "evidence": ["UDI 9695", "K151644", "Root Operator Manual", "Masimo Q3 2019 catalog"], "reasoning": "K151644和手册把Root定义为主机/界面/数据通道，各测量由连接模块提供。", "limitations": "实际订单与地区配置需另核；目录镜像不是最新兼容清单。", "rd_implication": "产品数据模型必须把主机、测量模块、传感器、线缆和软件许可分开，避免参数归属错误。", "source_ids": ["R01", "R05", "R07", "R09"]},
        {"question": "ISA CO2能用于道路救护车，为什么Root+ISA不能？", "core_finding": "K142394允许ISA CO2模块本身用于道路救护车；K151644和Root手册对Root+ISA系统组合另有禁止。模块用途与系统标签不能互相覆盖。", "evidence": ["K142394 Indications", "K151644 Indications", "Root Operator Manual p12"], "reasoning": "系统组合需要自己的环境、供电、报警与机械验证；模块能力不自动转移给主机系统。", "limitations": "具体地区/配置和最新标签需核对。", "rd_implication": "院前/转运产品需按系统组合而非单模块做标签和环境验证。", "source_ids": ["R05", "R07", "R10"]},
    ]:
        upsert(package["rd_questions"], question, "question")
    package["unknowns"] = list(base["open_items"])
    upsert(package["conflicts"], next(x for x in base["conflicts"] if x["topic"] == "Root 9695内置与外接测量边界"), "topic")
    upsert(package["conflicts"], next(x for x in base["conflicts"] if x["topic"] == "ISA模块与Root系统道路救护车用途"), "topic")
    package["boundaries"] = list(dict.fromkeys(package["boundaries"] + [
        "Root 9695内置NIBP/温度，不默认内置SpO2/CO2/EEG；外接模块的测量与临床证据不归为Root整机独立证据。",
        "K140188→K142394→K151644为监管变更链；K142394新增Radius-7，K151644新增内部温度/NIBP。",
        "ISA CO2模块可用于道路救护车，不代表Root+ISA组合获得相同用途。",
        "Sketch/Trace与许可信息来自第三方托管的厂商目录；不证明当前版本、数据完整性或订单随附。",
    ]))
    package["phase-ii-agent02_upgrade"] = {
        "evidence_cutoff": CUTOFF,
        "baseline": {"sources": 8, "key_parameters": 13, "direct_model_papers": 0},
        "current": {"sources": len(base["sources"]), "key_parameters": len(package["key_parameters"]), "direct_model_papers": 0},
        "resolved": ["Root 9695精确配置", "K142394原始文件与K140188前代", "内置/外接测量边界", "ISA系统级用途", "模块/传感器/软件许可分层"],
        "not_claimed": ["生产部署", "Root直接临床验证", "最新模块兼容清单", "产品级专利覆盖", "当前订单配置确认"],
    }
    BASE.write_text(json.dumps(base, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    PACKAGE.write_text(json.dumps(package, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(package["phase-ii-agent02_upgrade"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
