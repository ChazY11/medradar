"""SCHOLAR-001A query understanding: Chinese/English medical terms, safe abbreviations, identifiers.

The expander returns an explicit, deterministic explanation. It never silently expands short
abbreviations outside the concept lexicon (US/RF/CT/AI are deliberately absent as standalone triggers).
"""
from __future__ import annotations

import re
from typing import Any

# Each concept: triggers (zh/en phrases) -> allowed terms (zh/en/aliases).
CONCEPTS = [
    {"id": "pfa", "triggers": ["脉冲电场消融", "脉冲电场", "pulsed field ablation", "pulsed-field ablation", "pulse field ablation", "pfa"], "terms": ["pulsed field ablation", "pulsed-field ablation", "pfa"], "note": "PFA 在 MedRadar 医疗器械语境按 pulsed field ablation 解释"},
    {"id": "farawave", "triggers": ["farawave", "farapulse"], "terms": ["FARAWAVE", "FARAPULSE"]},
    {"id": "oximetry", "triggers": ["脉搏血氧饱和度", "血氧饱和度", "血氧", "pulse oximetry", "pulse oximeter", "photoplethysmography", "ppg", "spo2"], "terms": ["pulse oximetry", "pulse oximeter", "photoplethysmography", "PPG", "SpO2"]},
    {"id": "motion_artifact", "triggers": ["运动伪影", "运动假影", "motion artifacts", "motion artefacts", "motion artifact", "motion artefact", "motion compensation"], "terms": ["motion artifact", "motion artefact", "motion artifacts", "motion artefacts", "motion compensation"]},
    {"id": "low_perfusion", "triggers": ["低灌注", "low perfusion index", "low perfusion", "hypoperfusion"], "terms": ["low perfusion", "hypoperfusion", "low perfusion index"]},
    {"id": "ventilation", "triggers": ["机械通气", "呼吸机", "mechanical ventilation", "ventilator", "ventilation"], "terms": ["mechanical ventilation", "ventilator", "ventilation"]},
    {"id": "asynchrony", "triggers": ["人机不同步", "patient-ventilator asynchrony", "ventilator dyssynchrony", "asynchrony"], "terms": ["patient-ventilator asynchrony", "ventilator dyssynchrony", "asynchrony"]},
    {"id": "anesthesia_depth", "triggers": ["麻醉深度监测", "麻醉深度", "depth of anesthesia", "depth of anaesthesia", "anesthesia depth", "bispectral index"], "terms": ["depth of anesthesia", "depth of anaesthesia", "bispectral index", "BIS", "EEG monitoring"]},
    {"id": "nibp", "triggers": ["无创连续血压", "无创血压", "连续血压", "noninvasive blood pressure", "non-invasive blood pressure", "cuffless blood pressure", "nibp"], "terms": ["noninvasive blood pressure", "non-invasive blood pressure", "continuous blood pressure", "cuffless blood pressure", "NIBP"]},
    {"id": "electrode", "triggers": ["电极", "electrode", "electrodes"], "terms": ["electrode", "electrodes"]},
    {"id": "ultrasonic", "triggers": ["超声手术刀", "超声刀", "超声剪", "ultrasonic surgical instrument", "ultrasonic scalpel", "ultrasonic shears", "harmonic scalpel", "harmonic shears"], "terms": ["ultrasonic scalpel", "ultrasonic shears", "ultrasonic surgical instrument", "harmonic scalpel", "harmonic shears"]},
    {"id": "thermal_injury", "triggers": ["热损伤", "热伤害", "thermal injury", "thermal damage", "heat damage"], "terms": ["thermal injury", "thermal damage", "heat damage"]},
    {"id": "stapler", "triggers": ["吻合器", "缝合器", "surgical stapler", "stapler", "stapling"], "terms": ["surgical stapler", "stapler", "stapling"]},
    {"id": "anastomotic_leak", "triggers": ["吻合口漏", "吻合口瘘", "anastomotic leak", "anastomotic leakage"], "terms": ["anastomotic leak", "anastomotic leakage"]},
    {"id": "patient_monitoring", "triggers": ["患者监护", "监护仪", "patient monitoring", "patient monitor", "monitoring"], "terms": ["patient monitoring", "patient monitor", "monitoring"]},
    {"id": "ecg", "triggers": ["心电监测", "心电图", "心电", "electrocardiography", "electrocardiogram", "ecg", "ekg"], "terms": ["electrocardiogram", "electrocardiography", "ECG", "EKG"]},
    {"id": "ultrasound", "triggers": ["超声影像", "医学超声", "超声", "ultrasound", "ultrasonography", "sonography"], "terms": ["ultrasound", "ultrasonography", "sonography"]},
    {"id": "minimally_invasive", "triggers": ["微创外科", "微创手术", "minimally invasive surgery", "minimally invasive"], "terms": ["minimally invasive surgery", "minimally invasive"]},
    {"id": "clinical_validation", "triggers": ["临床验证", "临床评价", "clinical validation", "clinical evaluation"], "terms": ["clinical validation", "clinical evaluation", "clinical trial"]},
    {"id": "reliability", "triggers": ["可靠性", "稳健性", "reliability", "robustness"], "terms": ["reliability", "robustness"]},
    {"id": "signal_processing", "triggers": ["信号处理", "signal processing"], "terms": ["signal processing"]},
    {"id": "medical_material", "triggers": ["医疗材料", "生物材料", "medical material", "biomaterials", "biomaterial"], "terms": ["medical material", "biomaterial", "biomaterials"]},
    {"id": "medical_imaging_algorithm", "triggers": ["医学影像算法", "影像算法", "medical imaging algorithm", "imaging algorithm"], "terms": ["medical imaging", "imaging algorithm", "deep learning", "segmentation"]},
    {"id": "medical_sensor", "triggers": ["医疗传感器", "传感器", "medical sensor", "sensors", "sensor"], "terms": ["medical sensor", "sensor", "sensors"]},
    {"id": "philips", "triggers": ["飞利浦", "philips"], "terms": ["Philips"]},
    {"id": "medtronic", "triggers": ["美敦力", "medtronic"], "terms": ["Medtronic", "美敦力"]},
    # PHASE II (2026-12-23): 取栓/血栓清除 — 「胸腔取栓器」式中文复合词此前整词进 FTS 命中 0。
    {"id": "thrombectomy", "triggers": ["取栓", "血栓清除", "血栓取出", "thrombectomy", "embolectomy", "clot retrieval"], "terms": ["thrombectomy", "embolectomy", "thrombus removal", "clot retrieval"]},
]

_TRIGGERS = sorted(
    ((trigger.lower(), concept) for concept in CONCEPTS for trigger in concept["triggers"]),
    key=lambda item: -len(item[0]),
)
_STOP = {"and", "or", "the", "of", "in", "on", "for", "to", "with", "a", "an", "研究", "论文", "文献"}
_PMID = re.compile(r"(?:PMID[:\s]*)?(\d{5,9})", re.IGNORECASE)
_PMCID = re.compile(r"(PMC\d{6,})", re.IGNORECASE)
_DOI = re.compile(r"(10\.\d{4,9}/[^\s\]\)]+)", re.IGNORECASE)


def detect_identifier(query: str) -> dict[str, str] | None:
    q = str(query or "").strip()
    m = _PMCID.search(q)
    if m:
        return {"type": "pmcid", "value": m.group(1).upper()}
    m = _DOI.search(q)
    if m:
        return {"type": "doi", "value": m.group(1).rstrip(".,;")}
    if q.lower().startswith("pmid"):
        m = _PMID.search(q)
        if m:
            return {"type": "pmid", "value": m.group(1)}
    if q.isdigit() and 5 <= len(q) <= 9:
        return {"type": "pmid", "value": q}
    return None


def _lang(query: str) -> str:
    has_zh = bool(re.search(r"[\u4e00-\u9fff]", query))
    has_en = bool(re.search(r"[A-Za-z]", query))
    return "mixed" if has_zh and has_en else ("zh" if has_zh else ("en" if has_en else "other"))


def expand_query(query: str) -> dict[str, Any]:
    original = " ".join(str(query or "").split())
    ident = detect_identifier(original)
    out: dict[str, Any] = {"original": original, "language": _lang(original), "identifier": ident,
                           "groups": [], "expanded_terms": [], "concepts": [], "notes": [], "excluded": []}
    if not original:
        return out
    if ident:
        out["groups"] = [[ident["value"]]]
        out["expanded_terms"] = [ident["value"]]
        out["notes"] = [f"按 {ident['type'].upper()} 标识符精确检索"]
        return out
    work = original
    low = original.lower()
    occupied = [False] * len(low)
    hits: list[tuple[int, int, dict[str, Any]]] = []
    for trigger, concept in _TRIGGERS:
        start = 0
        while True:
            idx = low.find(trigger, start)
            if idx < 0:
                break
            end = idx + len(trigger)
            if not any(occupied[idx:end]):
                for i in range(idx, end):
                    occupied[i] = True
                hits.append((idx, end, concept))
            start = end
    hits.sort(key=lambda item: item[0])
    groups: list[list[str]] = []
    concepts: list[str] = []
    notes: list[str] = []
    for _, _, concept in hits:
        if concept["id"] not in concepts:
            concepts.append(concept["id"])
            if concept.get("note"):
                notes.append(concept["note"])
        group = list(dict.fromkeys(concept["terms"]))
        if group and group not in groups:
            groups.append(group)
    # PHASE II (2026-12-23): Chinese/English company names resolve through the unified entity
    # registry — 「科曼」 → Comen, 「德尔格」 → Dräger — so Scholar finds the company's papers
    # instead of passing a Chinese token into an English FTS index.
    _entity_hits: list[dict[str, Any]] = []
    try:
        from .entity_registry import COMPANY_ENTITIES, match_company
        _entity_hits = match_company(original)
        if _entity_hits:
            _hit0 = _entity_hits[0]
            _rec = next((r for r in COMPANY_ENTITIES if r["id"] == _hit0.get("entity_id")), None)
            _terms: list[str] = []
            for _t in ([_hit0.get("search_as"), _hit0.get("english")]
                       + (list(_rec["en"]) if _rec else [])):
                if _t and str(_t) not in _terms:
                    _terms.append(str(_t))
            _terms = _terms[:4]
            _already = any(str(term).lower() == str(_hit0.get("search_as") or "").lower()
                           for g in groups for term in g)
            if _terms and not _already:
                groups.append(_terms)
                concepts.append("company:" + str(_hit0.get("entity_id") or ""))
                notes.append("企业别名：" + str(_hit0.get("matched_text") or original) + " → "
                             + str(_hit0.get("search_as") or "") + "（" + str(_hit0.get("matched_by") or "") + "）")
    except Exception:  # noqa: BLE001 - entity expansion is additive
        _entity_hits = []
    # residual tokens not covered by known concepts; keep raw language terms as their own AND group
    residual = []
    buf = []
    for i, ch in enumerate(low):
        if occupied[i]:
            if buf:
                residual.append("".join(buf)); buf = []
        else:
            buf.append(work[i])
    if buf:
        residual.append("".join(buf))
    for chunk in residual:
        for token in re.split(r"[\s,;:/()]+", chunk):
            token = token.strip(" .\t\"'“”‘’")
            if not token or token.lower() in _STOP:
                continue
            if token.startswith("-") and len(token) > 1:
                out["excluded"].append(token[1:]); continue
            if len(token) == 1 and token.isascii():
                continue
            # A token already represented by a company-entity group is not repeated; and once a
            # concept/company group exists, leftover pure-CJK fragments cannot match the English
            # index — keeping them turned 「胸腔取栓器」 into an impossible AND.
            if _entity_hits:
                try:
                    from .entity_registry import match_company as _mc_token
                    if _mc_token(token):
                        continue
                except Exception:  # noqa: BLE001
                    pass
            if groups and re.fullmatch(r"[\u3400-\u9fff]+", token):
                continue
            g = [token]
            _dim = re.fullmatch(r"(\d+)(mm|cm|fr|MHz|GHz|Hz|ml|kg|g)", token, re.IGNORECASE)
            if _dim:
                g = list(dict.fromkeys([token, _dim.group(1) + " " + _dim.group(2).lower(), _dim.group(1) + "-" + _dim.group(2).lower()]))
            if g not in groups:
                groups.append(g)
    out["groups"] = groups
    out["concepts"] = concepts
    out["notes"] = notes
    flat: list[str] = []
    for group in groups:
        for term in group:
            if term not in flat:
                flat.append(term)
    out["expanded_terms"] = flat
    return out


def fts_groups(expanded: dict[str, Any]) -> str:
    """Build a safe FTS5 MATCH expression: OR within a concept, AND across concepts."""
    parts = []
    for group in expanded.get("groups") or []:
        quoted = []
        for term in group:
            t = str(term).replace('"', " ").strip()
            if t:
                quoted.append('"' + t + '"')
        if quoted:
            parts.append("(" + " OR ".join(quoted) + ")")
    expr = " AND ".join(parts)
    for term in expanded.get("excluded") or []:
        t = str(term).replace('"', " ").strip()
        if t:
            expr += (f' NOT "{t}"' if expr else f'NOT "{t}"')
    return expr


def pubmed_query(expanded: dict[str, Any]) -> str:
    groups = expanded.get("groups") or []
    parts = []
    for group in groups:
        bits = []
        for term in group:
            t = str(term).replace('"', " ").strip()
            if not t:
                continue
            bits.append(f'"{t}"[Title/Abstract]' if " " in t else f'{t}[Title/Abstract]')
        if bits:
            parts.append("(" + " OR ".join(bits) + ")")
    q = " AND ".join(parts)
    for term in expanded.get("excluded") or []:
        q += f' NOT "{term}"[Title/Abstract]'
    return q


def eutils_query(expanded: dict[str, Any]) -> str:
    groups = expanded.get("groups") or []
    parts = []
    for group in groups:
        bits = ['"' + str(t).replace('"', " ").strip() + '"' for t in group if str(t).strip()]
        if bits:
            parts.append("(" + " OR ".join(bits) + ")")
    return " AND ".join(parts)
