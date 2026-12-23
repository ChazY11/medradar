#!/usr/bin/env python3
"""Apply the verified 2026-12-23 MX850 evidence upgrade; safe to rerun."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "docs/data/flagship/06-INTELLIVUE-MX850.json"
PACKAGE = ROOT / "docs/data/flagship/06-INTELLIVUE-MX850.research-package-v1.json"
NOW = "2026-12-22T17:39:39Z"
CUTOFF = "2026-12-23"

SOURCES = [
    {"id": "X10", "title": "FDA K221348 510(k) clearance and summary — MX750/MX850", "url": "https://www.accessdata.fda.gov/cdrh_docs/pdf22/K221348.pdf", "publisher": "FDA", "grade": "A", "evidence_grade": "A", "type": "regulatory_original", "note": "13页。物理页6为器械描述；物理页8（summary p4）为867184/867185/867186隔离数字接口及Masimo O3、IRMA/ISA CO2、SedLine兼容；物理页12-13为标准、非临床测试和无需新临床试验的边界。"},
    {"id": "X11", "title": "FDA K231671 510(k) clearance and summary — IntelliVue Software P.01", "url": "https://www.accessdata.fda.gov/cdrh_docs/pdf23/K231671.pdf", "publisher": "FDA", "grade": "A", "evidence_grade": "A", "type": "regulatory_original", "note": "13页。物理页8（summary p4）列P.01、Philips 2021报警音、Visual Patient、报警设置授权；物理页9称无新硬件且测量性能不变；物理页12-13列测试通过与无需临床试验。"},
    {"id": "X12", "title": "FDA K251702 510(k) clearance and summary — IntelliVue Software R.00.01 and FloTrac", "url": "https://www.accessdata.fda.gov/cdrh_docs/pdf25/K251702.pdf", "publisher": "FDA", "grade": "A", "evidence_grade": "A", "type": "regulatory_original", "note": "13页。物理页9-11（summary pp4-6）列R.00.01、FloTrac 867409、报警/日志/中央站变更及M1019A/M1013A/M1014A停止支持。物理页5的Indications for Use表与物理页9的摘要对院内转运表述冲突，原样保留。"},
    {"id": "X13", "title": "Philips IntelliVue MX750/850 Instructions for Use — Version P, P.0x.xx (French)", "url": "https://www.documents.philips.com/assets/Instruction%20for%20Use/20230125/a99d62a1c34246dbb4fbaf9500b943fa.pdf?feed=ifu_docs_feed", "publisher": "Philips", "grade": "A", "evidence_grade": "A", "type": "manufacturer_ifu", "note": "Philips官方文档服务器，598页，文档号453564967321，法文。物理页508：MX850最大11kg、544×388×217mm；p510：环境与IP21；p515：电源；p520-521：主机接口、NFC与MSL；p525：显示。页码均为PDF物理页。"},
    {"id": "X14", "title": "Philips IntelliVue MX750 and MX850 Technical Data Sheet — Release N.01", "url": "https://santair.gr/wp-content/uploads/2021/01/MX750-MX850-Technical-Data-Sheet.pdf", "publisher": "Philips（文件作者）；Santair（第三方镜像）", "grade": "B", "evidence_grade": "B", "type": "manufacturer_tds_mirror", "note": "20页，文档号4522 991 51321，SEP 2019，Release N.01。p1-3功能与适应证；p4-8模块；p11物理/电源/环境/显示；p12接口。第三方镜像不是Philips官方主机，已与官方P版IFU交叉核对关键物理规格。"},
    {"id": "X15", "title": "Performance comparison of 6 in-hospital patient monitoring systems in the detection and alarm of ventricular cardiac arrhythmias", "url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC11096657/", "publisher": "Cardiovascular Digital Health Journal / PMC", "grade": "C", "evidence_grade": "C", "type": "adjacent_model_bench_study", "note": "PMCID PMC11096657；PMID 38765622；DOI 10.1016/j.cvdhj.2024.02.002。研究对象是IntelliVue MX430（M.04.00-149），不是MX850。43/57（75%）VT事件检出，205患者小时中304次高严重度假报警（1.48/患者小时）；GE资助且有作者利益关系，不可外推至MX850。"},
    {"id": "X16", "title": "Philips IntelliVue XDS Software Instructions for Use — 453665102911", "url": "https://www.documents.philips.com/assets/Instruction%20for%20Use/20250103/316a7c72c55548b39b93b25a007e5574.pdf?feed=ifu_docs_feed", "publisher": "Philips", "grade": "A", "evidence_grade": "A", "type": "manufacturer_ifu", "note": "40页。物理页7-10：MX850 N.01+最多两路XDS远程显示；XDS Database（X40）只保存数值、不保存波形，采样间隔2秒至1小时；安装和变更后需执行配置与系统验证测试。"},
]


def upsert(rows: list[dict], row: dict, key: str) -> None:
    for i, old in enumerate(rows):
        if old.get(key) == row[key]:
            rows[i] = {**old, **row}
            return
    rows.append(row)


def param(claim_id: str, name: str, value: str, source: str, page: int, section: str, excerpt: str, explanation: str, relevance: str, grade: str = "A", uncertainty: str = "") -> dict:
    source_row = next(s for s in SOURCES if s["id"] == source)
    return {
        "parameter": name, "value": value, "applies_to": "MX850",
        "condition": f"{source_row['title']}，PDF物理页{page}",
        "source_ids": [source], "evidence_grade": grade, "status": "fact", "claim_id": claim_id,
        "parameter_name_en": section, "applicable_model": "IntelliVue MX850 (866470)",
        "applicable_conditions": f"PDF物理页{page}；{section}",
        "primary_source_id": source, "primary_source_url": source_row["url"] + f"#page={page}",
        "source_type": source_row["type"], "document_title": source_row["title"],
        "document_version": source_row["note"].split("。")[0], "page_number": page,
        "section": section, "original_excerpt": excerpt, "chinese_explanation": explanation,
        "verification_status": "verified", "verified_at": CUTOFF, "secondary_sources": [],
        "uncertainty": uncertainty, "engineering_relevance": relevance,
    }


def main() -> None:
    base = json.loads(BASE.read_text(encoding="utf-8"))
    package = json.loads(PACKAGE.read_text(encoding="utf-8"))
    base["generated_at"] = NOW
    package["generated_at"] = NOW
    base["status"] = "specific model/UDI/510(k) locked; official P.0x IFU and N.01 TDS page-level evidence recorded; direct MX850 algorithm validation not found"
    for source in SOURCES:
        upsert(base["sources"], source, "id")
    base["identity"]["source_ids"] = ["X01", "X02", "X08", "X10", "X11", "X12", "X13"]

    regulatory = {
        "K210906": {"predicate": "MX800/FMS-4", "changes": "新电子元件、GUI、Electronic Strip Recording、Remote Applications HTML5/PDF；预期用途和基础技术不变", "source_id": "X08"},
        "K221348": {"predicate": "K210906 MX750/MX850；参考K162603/K123043/K171121/K172890", "changes": "新增O3 867184、CO2 867185、SedLine 867186三个隔离数字接口插件；主机硬件不变；兼容Masimo O3、IRMA/ISA CO2和SedLine；测量原理与详细性能不变", "source_id": "X10"},
        "K231671": {"predicate": "K221348 MX750/MX850/FMX-4", "changes": "IntelliVue Software P.01；Philips 2021报警音、Visual Patient、报警设置授权、QRS/Pulse Tone、ECG导联图、Global Alarm Off视觉增强；无新硬件，测量性能不变", "source_id": "X11"},
        "K251702": {"predicate": "K231671 MX750/MX850/FMX-4；参考K180881 HemoSphere/FloTrac", "changes": "R.00.01；新增FloTrac插件867409；应用快捷访问、更多报警日志、禁用AlarmsOffAtStart配置、NBP默认值调整、扬声器故障视觉指示、更多报警限值传至中央站、临床分析框架；停止支持M1019A/M1013A/M1014A", "source_id": "X12"},
    }
    for row in base["regulatory"]["k_numbers"]:
        row.update(regulatory[row["k"]])

    base["specifications"].update({
        "dimensions": "544 × 388 × 217 mm（含线缆管理；IFU p508）", "weight": "最大11 kg（含线缆管理；IFU p508）",
        "power": "平均功耗<200 W；100–240 V；1.9–0.9 A；50/60 Hz（IFU p515）",
        "environment": "工作0–40°C，安装iPC时0–35°C；15–95%RH无凝露；IP21（IFU p510）",
        "display_active_area": "476.6 × 268.1 mm；像素0.248 × 0.248 mm（IFU p525）",
        "evidence_grade": "A/B混合：精确型号官方IFU、FDA原件与TDS镜像逐项分级；详见research package",
    })
    base["ifu"] = {"status": "official_full_text_acquired", "language": "French", "version": "Version P / P.0x.xx", "document_number": "453564967321", "pages": 598, "source_id": "X13", "note": "官方全文为法文；中文内容为辅助翻译，英文原文/法文原件优先。"}
    base["open_items"] = ["英文版最新IFU及各市场配置差异", "R.00.03+实际修复验证、发布状态与医院装机版本", "MX850型号级独立算法/临床验证", "完整BOM、专利与竞品同口径矩阵", "K251702院内转运表述冲突需厂商澄清"]
    base["unknowns"] = list(base["open_items"])
    upsert(base["conflicts"], {"topic": "K251702院内转运适用性内部冲突", "detail": "物理页5 Indications for Use表写‘additionally intended for use in transport situations within hospital environments’，物理页9 510(k) Summary却写‘not intended for use in transport situations’；同一文件两处冲突，未获厂商澄清前不得写成可转运或不可转运的确定结论。"}, "topic")
    upsert(base["conflicts"], {"topic": "PMC11096657型号边界", "detail": "论文研究IntelliVue MX430 M.04.00-149，不是MX850；其75%灵敏度与1.48次/患者小时假报警仅能关联MX430，不能外推至MX850。"}, "topic")
    base["coverage_matrix"] = [
        {"source": "身份/UDI", "status": "connected_with_sources", "result": "866470 / 00884838070790 / MHX", "source_ids": ["X01", "X02"]},
        {"source": "完整IFU", "status": "connected_with_sources", "result": "官方P.0x法文598页；页级参数", "source_ids": ["X13"]},
        {"source": "监管变更", "status": "connected_with_sources", "result": "K210906/K221348/K231671/K251702原始PDF", "source_ids": ["X08", "X10", "X11", "X12"]},
        {"source": "上市后", "status": "connected_with_sources", "result": "MAUDE品牌级计数、召回与两份FSN；非发生率", "source_ids": ["X04", "X05", "X06", "X07"]},
        {"source": "型号级论文", "status": "absent_with_adjacent_model", "result": "MX850直接算法验证未找到；PMC11096657仅MX430", "source_ids": ["X15"]},
        {"source": "专利", "status": "unknown", "result": "本轮未做产品级专利检索", "source_ids": []},
    ]

    package["technical_intro_zh"] = [
        package["technical_intro_zh"][0],
        "标准接口包括100BaseT LAN、RS232、4个USB、护士呼叫继电器、模拟ECG同步输出和2个MSL连接器；前置RFID/NFC识别通信。2026-12-23已取得Philips官方P.0x法文完整IFU（598页，453564967321）及N.01英文TDS（20页，4522 991 51321）镜像。IFU p508/p510/p515/p520-521/p525分别支持尺寸重量、环境、电源、接口和显示参数。",
        "后续监管演进已按原件补齐：K221348新增Masimo O3/IRMA/ISA CO2/SedLine隔离数字接口；K231671引入P.01、Philips 2021报警音、Visual Patient与报警授权；K251702引入R.00.01、FloTrac 867409和报警日志/中央站改进，同时停止支持M1019A/M1013A/M1014A。K251702对院内转运的两处表述互相冲突，单列待厂商澄清。",
    ]
    dimensions = param("MX850-C004", "尺寸与重量", "最大11 kg（24.3 lb）；544×388×217 mm（21.4×15.3×8.5 in）", "X13", 508, "Physical specifications / Caractéristiques physiques", "Moniteur MX850 — Poids maximum 11 kg — LxHxP 544 x 388 x 217 mm — avec gestion des câbles", "官方P.0x IFU明确最大重量11kg、宽×高×深544×388×217mm，条件为含线缆管理；N.01 TDS p11给出相同数值与英制换算。", "用于台车、吊臂、机柜、安装和运输结构设计。", uncertainty="IFU原文为法文；中文为辅助翻译。TDS来自第三方镜像，已与官方IFU交叉核对。")
    dimensions["source_ids"] = ["X13", "X14"]
    dimensions["secondary_sources"] = [{"source_id": "X14", "url": SOURCES[4]["url"] + "#page=11", "section": "Physical specifications", "excerpt": "MX850 Monitor 11 kg (24.3 lb), 544 x 388 x 217 mm (21.4 x 15.3 x 8.5 in)"}]
    upsert(package["key_parameters"], dimensions, "claim_id")

    additions = [
        param("MX850-C012", "电源", "平均功耗<200 W；100–240 V；1.9–0.9 A；50/60 Hz", "X13", 515, "Performance specifications — monitor / Alimentation", "Consommation électrique < 200 W en moyenne; Tension 100 à 240 V; 1,9 à 0,9 A; Fréquence 50/60 Hz", "官方IFU给出主机平均功耗、电压、电流和频率范围。", "用于电源、UPS、热设计和医院配电评估。"),
        param("MX850-C013", "使用环境", "工作0–40°C；安装iPC时0–35°C；工作15–95%RH无凝露；IP21；工作海拔−500至3000 m", "X13", 510, "Environmental specifications / Caractéristiques environnementales", "Fonctionnement 0 à 40 °C; 0 à 35 °C si équipé de l’iPC; 15 à 95 % HR sans condensation; IP21; -500 m à 3 000 m", "环境规格随是否安装iPC变化；组合系统的有效范围取各组成设备范围的交集。", "用于环境可靠性、散热、防护等级和安装条件验证。"),
        param("MX850-C014", "显示有效区域与像素", "有效区域476.6×268.1 mm；像素0.248×0.248 mm", "X13", 525, "Display specifications / Caractéristiques de l’écran", "22” Full HD MX850: 547 mm active matrix colour LCD (TFT); 1920 x 1080; Ecran utile 476,6 mm x 268,1 mm; Taille des pixels 0,248 mm x 0,248 mm", "在既有22英寸、1920×1080基础上补充有效显示区域和像素尺寸。", "用于显示选型、像素密度、波形可读性和界面布局验证。"),
        param("MX850-C015", "主机有线网络", "IEEE 802.3 10Base-T/100Base-TX，自协商，全/半双工；RJ45；基本隔离", "X13", 520, "MX750/850 interface specifications — Réseau", "IEEE802.3 10Base-T et 100Base-TX, auto-négociation, full duplex et half duplex, IEE802.3af; Connecteur RJ45; isolation principale 250 V / test 1 500 V", "官方IFU给出主机网络标准、连接器与隔离参数；不是千兆主机网口声明。", "用于医院网络接口、电气隔离与EMC设计。"),
        param("MX850-C016", "主机USB与iPC USB边界", "主机USB 2.0 full-speed嵌入式主机；所有端口合计最大500 mA；无隔离。可选iPC另有6个USB（2×USB 2.0、4×USB 3.0）", "X13", 520, "Interface USB; PC intégré (iPC)", "Interface USB: USB 2.0 full-speed (hôte embarqué), charge max. pour tous les ports 500 mA, Isolation Aucune. iPC p524: 6 ports externes; 2 USB 2.0 and 4 USB 3.0", "UDI的4个主机USB与可选iPC的6个USB不是同一组接口；数量和供电不可混算。", "用于外设供电、隔离、接口资源和选配配置管理。"),
        param("MX850-C017", "NFC近场通信", "13.56 MHz；支持NFCIP-1/2、ISO/IEC 14443A/B、FeliCa PCD、MIFARE PCD、NFC Forum tags 1–4、ISO/IEC 15693/ICODE；106–848 kbit/s", "X13", 521, "Interface NFC (CCP)", "Bande 13,56 MHz; NFCIP-1, NFCIP-2; ISO/CEI 14443A/B; FeliCa PCD; MIFARE PCD; NFC Forum tags 1 à 4; ISO/CEI 15693/ICODE; 106/212/424/848 kbit/s", "官方IFU补充了UDI未披露的NFC协议、频段与速率；仍未给出具体安全实现。", "用于身份识别、配件识别和近场互操作设计。"),
        param("MX850-C018", "MSL测量链路", "专有MSL输出；56 V±10%；45 W；5 V CMOS 78.125 kHz典型同步；10Base-T/100Base-TX与RS-422", "X13", 521, "Liaison de mesure (MSL)", "Sortie MSL (propriétaire); Tension 56 V ±10 %; Alimentation 45 W; 5 V CMOS 78,125 kHz; 10Base-T/100Base-TX; RS-422", "MSL兼具专有连接、供电、网络与串行信号，不应简化为普通以太网接口。", "用于模块架供电预算、连接器、电气和通信兼容设计。"),
        param("MX850-C019", "R.00.01测量模块兼容变化", "新增FloTrac插件867409；M1019A、M1013A、M1014A不再受支持", "X12", 10, "K251702 Summary — Physiological Parameters", "newly added plug-in module for FloTrac (P/N 867409); M1019A (Gas Module), M1013A (Gas Module), M1014A (Spirometry Module) are no longer supported", "R.00.01在新增FloTrac的同时移除三个旧模块支持；不能用‘向后兼容所有模块’概括升级。", "用于模块兼容清单、升级影响评估、注册变更与库存配套。"),
        param("MX850-C020", "XDS Database数据边界", "X40选件；只保存数值、不保存波形；可配置间隔2秒至1小时；写入外部SQL数据库", "X16", 9, "XDS Database", "numeric data only, for example HR or NBP - no waveforms; stored at configurable intervals (from 2 seconds to 1 hour); SQL database", "XDS Database不是波形数据库；X40为选件，数据类型和采样间隔必须进入接口需求。", "用于数据中心、科研采集与医院系统集成边界。"),
    ]
    for row in additions:
        upsert(package["key_parameters"], row, "claim_id")

    for component in [
        {"component": "Masimo接口插件867184/867185/867186", "role": "分别连接O3、IRMA/ISA CO2、SedLine；提供电源与通信隔离的数字接口，不改变传输数据内容", "source_ids": ["X10"], "grade": "A"},
        {"component": "FloTrac插件867409", "role": "R.00.01新增；连接Edwards FloTrac并由MX750/MX850显示数据", "source_ids": ["X12"], "grade": "A"},
        {"component": "XDS Software / X40 Database", "role": "远程显示与数值型SQL数据采集；不保存波形；安装/维护后需配置与系统验证", "source_ids": ["X16"], "grade": "A"},
    ]:
        upsert(package["components"], component, "component")
    for component in package["components"]:
        if component["component"] == "AD75/AD85 Active Display":
            component["source_ids"] = ["X07", "X14"]
            component["role"] = "可选独立显示/报警单元；N.01 TDS注明其不在美国及依赖FDA准入的地区销售；FSN 2026-069533限定R.00.01/R.00.02风险"

    events = {
        "2023-02-03": "K221348：新增867184/867185/867186隔离数字接口，接入Masimo O3、IRMA/ISA CO2、SedLine；主机硬件不变",
        "2023-12-19": "K231671：IntelliVue P.01；Philips 2021报警音、Visual Patient、报警授权与Global Alarm Off视觉增强；无新硬件",
        "2024-12-20": "MX850 UDI public version (MR Unsafe)",
    }
    for event in package["technology_timeline"]:
        if event["date"] in events:
            event["event"] = events[event["date"]]
        if event["date"] == "2023-02-03": event["source_ids"] = ["X02", "X10"]
        if event["date"] == "2023-12-19": event["source_ids"] = ["X02", "X11"]
    upsert(package["technology_timeline"], {"date": "2025-11-10", "event": "K251702：R.00.01、FloTrac 867409、报警日志/中央站增强；M1019A/M1013A/M1014A停止支持", "source_ids": ["X02", "X12"], "grade": "A"}, "date")

    docs = [
        {"doc_id": "K221348", "type": "510k_clearance_summary", "url": "https://www.accessdata.fda.gov/cdrh_docs/pdf22/K221348.pdf", "pages": 13, "key_pages": [{"page": 6, "excerpt": "Device description; MX750 19-inch versus MX850 22-inch; measurement list"}, {"page": 8, "excerpt": "867184/867185/867186 isolated digital interfaces; Masimo O3/IRMA/ISA/SedLine; unchanged measurements"}, {"page": 12, "excerpt": "Recognized standards and non-clinical tests"}, {"page": 13, "excerpt": "No new clinical trials required; measurement technologies unchanged"}]},
        {"doc_id": "K231671", "type": "510k_clearance_summary", "url": "https://www.accessdata.fda.gov/cdrh_docs/pdf23/K231671.pdf", "pages": 13, "key_pages": [{"page": 8, "excerpt": "P.01; Philips 2021 alarm sounds; Visual Patient; configurable alarm management"}, {"page": 9, "excerpt": "No new hardware; measurement performance unchanged; Global Alarm Off presentation enhanced"}, {"page": 12, "excerpt": "Electrical safety/EMC/wireless/software/essential performance/human factors PASSED"}, {"page": 13, "excerpt": "No clinical trials required"}]},
        {"doc_id": "K251702", "type": "510k_clearance_summary", "url": "https://www.accessdata.fda.gov/cdrh_docs/pdf25/K251702.pdf", "pages": 13, "key_pages": [{"page": 5, "excerpt": "IFU form says additionally intended for transport within hospital environments"}, {"page": 9, "excerpt": "Summary says not intended for transport; FloTrac indication added; internal conflict"}, {"page": 10, "excerpt": "R.00.01; FloTrac 867409; M1019A/M1013A/M1014A no longer supported"}, {"page": 11, "excerpt": "Alarm logging, AlarmsOffAtStart disabled, speaker malfunction indication, more alarm limits to central station"}, {"page": 12, "excerpt": "Recognized standards"}, {"page": 13, "excerpt": "No clinical trials required"}]},
        {"doc_id": "MX750-MX850-IFU-P0x-FR", "type": "manufacturer_ifu", "url": SOURCES[3]["url"], "pages": 598, "key_pages": [{"page": 508, "excerpt": "MX850 11 kg; 544 x 388 x 217 mm; cable management"}, {"page": 510, "excerpt": "Operating/storage environment; iPC temperature condition; IP21"}, {"page": 515, "excerpt": "<200 W average; 100–240 V; 1.9–0.9 A; 50/60 Hz"}, {"page": 520, "excerpt": "LAN, USB, RS232 and nurse-call interfaces"}, {"page": 521, "excerpt": "NFC protocols/band/rates; MSL voltage/power/signals"}, {"page": 524, "excerpt": "Optional iPC six USB ports and DisplayPort outputs"}, {"page": 525, "excerpt": "MX850 547 mm, 1920 x 1080, active area and pixel size"}]},
        {"doc_id": "MX750-MX850-TDS-N01", "type": "manufacturer_tds_mirror", "url": SOURCES[4]["url"], "pages": 20, "key_pages": [{"page": 1, "excerpt": "866471/866470; Release N.01; modular measurement architecture"}, {"page": 4, "excerpt": "XDS/iPC/Active Display and RFID/NFC functions"}, {"page": 7, "excerpt": "Up to two FMX-4; eight plug-in modules; specific simultaneous module limits"}, {"page": 11, "excerpt": "Physical, power, environmental and display specifications"}, {"page": 12, "excerpt": "Alarm pause; network; RS232; USB 2.0"}, {"page": 20, "excerpt": "Document 4522 991 51321; SEP 2019"}]},
        {"doc_id": "XDS-IFU-453665102911", "type": "manufacturer_ifu", "url": SOURCES[6]["url"], "pages": 40, "key_pages": [{"page": 7, "excerpt": "MX850 N.01+ supports up to two remote displays"}, {"page": 9, "excerpt": "X40 numeric-only SQL database; no waveforms; 2 seconds to 1 hour"}, {"page": 10, "excerpt": "Compatibility and security responsibilities"}]},
    ]
    for doc in docs:
        upsert(package["fda_and_safety_documents"], doc, "doc_id")

    package["clinical_evidence"]["adjacent_model_benchmark"] = {
        "pmcid": "PMC11096657", "pmid": "38765622", "doi": "10.1016/j.cvdhj.2024.02.002",
        "studied_model": "Philips IntelliVue MX430", "software_version": "M.04.00-149", "target_model": "Philips IntelliVue MX850",
        "association": "same_brand_adjacent_model_not_target_evidence",
        "test": "回放ECG台架研究；57个真实VT事件（29人）测灵敏度；41人各5小时、合计205患者小时的无VT记录测高严重度假报警",
        "mx430_result": {"detected_vt_events": 43, "total_vt_events": 57, "sensitivity": 0.75, "false_alarms": 304, "false_alarms_per_patient_hour": 1.48},
        "limits": "默认设置为主的同步回放，非MX850、非临床前瞻试验；Life Scope VT长度9而其他多数为6，IntelliVue心搏停止延迟4秒而其他为5秒；GE资助且多位作者为GE雇员；4条高噪声记录贡献多数假报警。",
        "source_ids": ["X15"], "data_ref": "research/phase-ii-agent02/pmc11096657-monitor-benchmark-v1.json",
    }
    package["publications"]["adjacent_model"] = ["PMC11096657（MX430 M.04.00-149台架研究；非MX850）"]
    package["publications"]["status"] = "MX850直接产品级算法验证仍未识别；新增PMC11096657仅作MX430相邻型号证据，不外推。六款设备完整型号、软件、设置与结果见独立增量数据集。"

    for question in [
        {"question": "R.00.01相对P.01改变了哪些报警与兼容能力？", "core_finding": "K251702列出更多报警日志、禁用AlarmsOffAtStart配置、NBP默认值调整、扬声器故障视觉指示、更多报警限值传至中央站，并新增FloTrac 867409；同时M1019A/M1013A/M1014A不再支持。", "evidence": ["K251702 PDF物理页10-11"], "reasoning": "这些是软件/配置和接口兼容变更，不是新测量原理；升级评估必须同时看新增能力与旧模块退出。", "limitations": "公开摘要没有逐项给出报警日志字段、默认NBP具体值或临床分析框架内容。", "rd_implication": "把软件升级验证拆成报警行为、中央站协议、故障提示、模块兼容和回退五组测试。", "source_ids": ["X12"]},
        {"question": "PMC11096657能否证明MX850的VT报警性能？", "core_finding": "不能。该研究使用MX430 M.04.00-149；43/57（75%）与304/205患者小时只属于该受试配置。", "evidence": ["PMC11096657 Table 1-5"], "reasoning": "型号、软件和测试条件均不同；研究又是GE资助的同步回放台架比较。", "limitations": "无MX850同条件臂，不能计算MX850相对其他设备的灵敏度或假报警率。", "rd_implication": "若要评价MX850，应按同一批已注释ECG、相同报警条件、软件版本和重复次数重测，并预注册统计口径。", "source_ids": ["X15"]},
    ]:
        upsert(package["rd_questions"], question, "question")

    package["unknowns"] = list(base["open_items"])
    upsert(package["conflicts"], next(x for x in base["conflicts"] if x["topic"] == "K251702院内转运适用性内部冲突"), "topic")
    upsert(package["conflicts"], next(x for x in base["conflicts"] if x["topic"] == "PMC11096657型号边界"), "topic")
    package["boundaries"] = [x for x in package["boundaries"] if "完整IFU仍待取得" not in x and "所有C级规格" not in x]
    package["boundaries"] = list(dict.fromkeys(package["boundaries"]))
    for boundary in [
        "官方完整IFU为法文P.0x版；N.01英文TDS来自第三方镜像。不同软件版本不可混写，关键参数已用官方IFU交叉核对。",
        "K251702同一PDF内对院内转运存在冲突表述，未获澄清前保持conflict，不做选择。",
        "PMC11096657是MX430 M.04.00-149的GE资助回放台架研究；不是MX850直接证据，也不是床旁前瞻临床验证。",
        "XDS Database只保存数值、不保存波形；可选iPC的6个USB与主机4个USB分开计数。",
    ]:
        if boundary not in package["boundaries"]:
            package["boundaries"].append(boundary)
    package["phase-ii-agent02_upgrade"] = {
        "evidence_cutoff": CUTOFF,
        "baseline": {"sources": 9, "key_parameters": 11, "direct_model_papers": 0},
        "current": {"sources": len(base["sources"]), "key_parameters": len(package["key_parameters"]), "direct_model_papers": 0, "adjacent_model_benchmarks": 1},
        "resolved": ["后续三次510(k)变更", "完整IFU与页码", "尺寸重量未核实状态", "电源/环境/接口", "R.00.01模块兼容变化", "六监护仪论文型号隔离"],
        "not_claimed": ["生产部署", "MX850直接算法验证", "产品级专利覆盖", "院内转运结论", "R.00.03修复验证"],
    }

    BASE.write_text(json.dumps(base, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    PACKAGE.write_text(json.dumps(package, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(package["phase-ii-agent02_upgrade"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
