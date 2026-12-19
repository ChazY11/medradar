"""MY-RADAR-001B: structured metadata and user-facing catalogs for "My Radar".

Read-only, server-side helpers used by the daily brief page. No user preferences are stored here;
preferences live only in the browser localStorage. This module maps each visible daily item to
stable company IDs (explicit alias catalog + day entities), user-facing event types and technology
domains, and embeds no hidden scoring beyond the item's existing importance value."""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from typing import Any, Iterable, Mapping, Sequence
from .my_radar_companies import EXTRA_COMPANY_CATALOG
from .my_radar_domains import EXTRA_TECH_DOMAINS

DATA_SCHEMA = "medradar.myradar.data.v1"
PREFS_SCHEMA_VERSION = 1

# Curated user-facing company aliases. Only explicit names/aliases of the same legal brand are listed;
# subsidiaries are never merged automatically. Unknown daily companies are added as day entities.
COMPANY_CATALOG: list[dict[str, Any]] = [
    {"id": "mindray", "zh": "迈瑞医疗", "en": "Mindray", "aliases": ["迈瑞", "迈瑞医疗", "Mindray", "Shenzhen Mindray", "深圳迈瑞"], "sector": "患者监护"},
    {"id": "philips", "zh": "飞利浦", "en": "Philips", "aliases": ["飞利浦", "Philips", "Royal Philips", "皇家飞利浦"], "sector": "影像/超声"},
    {"id": "ge_healthcare", "zh": "GE 医疗", "en": "GE HealthCare", "aliases": ["GE", "GE医疗", "GE 医疗", "GE HealthCare", "GE Healthcare", "通用电气医疗"], "sector": "影像/超声"},
    {"id": "medtronic", "zh": "美敦力", "en": "Medtronic", "aliases": ["美敦力", "Medtronic"], "sector": "心血管介入"},
    {"id": "boston_scientific", "zh": "波士顿科学", "en": "Boston Scientific", "aliases": ["波科", "波士顿科学", "Boston Scientific", "BSC"], "sector": "心血管介入"},
    {"id": "abbott", "zh": "雅培", "en": "Abbott", "aliases": ["雅培", "Abbott", "Abbott Laboratories"], "sector": "心血管介入"},
    {"id": "dexcom", "zh": "德康医疗", "en": "Dexcom", "aliases": ["德康", "德康医疗", "Dexcom"], "sector": "患者监护"},
    {"id": "draeger", "zh": "德尔格", "en": "Dräger", "aliases": ["德尔格", "Dräger", "Draeger", "Draegerwerk"], "sector": "呼吸与麻醉"},
    {"id": "edwards", "zh": "爱德华生命科学", "en": "Edwards Lifesciences", "aliases": ["爱德华", "爱德华生命科学", "Edwards", "Edwards Lifesciences"], "sector": "心血管介入"},
    {"id": "stryker", "zh": "史赛克", "en": "Stryker", "aliases": ["史赛克", "Stryker"], "sector": "外科器械"},
    {"id": "siemens_healthineers", "zh": "西门子医疗", "en": "Siemens Healthineers", "aliases": ["西门子医疗", "Siemens Healthineers"], "sector": "影像/超声"},
    {"id": "bd", "zh": "碧迪医疗", "en": "BD", "aliases": ["碧迪", "碧迪医疗", "BD", "Becton Dickinson", "Becton, Dickinson"], "sector": "其他领域"},
    {"id": "baxter", "zh": "百特", "en": "Baxter", "aliases": ["百特", "Baxter"], "sector": "其他领域"},
    {"id": "fresenius", "zh": "费森尤斯", "en": "Fresenius", "aliases": ["费森尤斯", "Fresenius", "Fresenius Medical Care"], "sector": "其他领域"},
    {"id": "masimo", "zh": "迈心诺", "en": "Masimo", "aliases": ["迈心诺", "Masimo"], "sector": "患者监护"},
    {"id": "terumo", "zh": "泰尔茂", "en": "Terumo", "aliases": ["泰尔茂", "Terumo"], "sector": "心血管介入"},
    {"id": "asahi_int_ecc", "zh": "朝日英达科", "en": "Asahi Intecc", "aliases": ["朝日英达科", "Asahi Intecc"], "sector": "心血管介入"},
    {"id": "microport", "zh": "微创医疗", "en": "MicroPort", "aliases": ["微创医疗", "微創醫療", "MicroPort"], "sector": "心血管介入"},
    {"id": "nihon_kohden", "zh": "日本光电", "en": "Nihon Kohden", "aliases": ["日本光电", "Nihon Kohden"], "sector": "患者监护"},
    {"id": "venus_medtech", "zh": "启明医疗", "en": "Venus Medtech", "aliases": ["启明医疗", "Venus Medtech"], "sector": "心血管介入"},
    {"id": "peijia", "zh": "沛嘉医疗", "en": "Peijia Medical", "aliases": ["沛嘉医疗", "Peijia"], "sector": "心血管介入"},
]

COMPANY_CATALOG.extend(EXTRA_COMPANY_CATALOG)

# First-version user-facing technology taxonomy. Domain IDs are stable; keywords are matched against
# the daily item text (title/summary/analysis/unknown) and are intentionally transparent to explain.
TECH_DOMAINS: list[dict[str, Any]] = [
    {"id": "patient_monitoring", "label": "患者监护", "keywords": ["监护", "监测", "monitor", "multi-parameter", "多参数", "报警", "alarm", "血压", "血氧", "心电"], "children": [
        {"id": "spo2", "label": "血氧监测", "keywords": ["血氧", "SpO2", "SpO₂", "PPG", "低灌注", "运动伪影", "oxygen saturation", "pulse oxim"]},
        {"id": "ecg_monitoring", "label": "心电监测", "keywords": ["心电", "ECG", "EKG", "心律失常", "arrhythmia", "植入式心脏监测", "cardiac monitor"]},
        {"id": "nibp", "label": "无创血压", "keywords": ["无创血压", "NIBP", "无创连续血压", "cuffless", "示波法"]},
        {"id": "ibp", "label": "有创血压", "keywords": ["有创血压", "IBP", "动脉压", "arterial pressure", "pressure transducer"]},
        {"id": "etco2", "label": "呼气末二氧化碳", "keywords": ["呼气末二氧化碳", "EtCO2", "capnography", "二氧化碳监测"]},
        {"id": "alarms", "label": "报警系统", "keywords": ["报警", "alarm", "alert fatigue", "警报"]},
        {"id": "fusion", "label": "多参数融合", "keywords": ["多参数", "multi-parameter", "fusion", "数据融合"]},
        {"id": "signal", "label": "信号处理", "keywords": ["信号处理", "signal processing", "滤波", "运动伪影", "算法"]},
    ]},
    {"id": "respiratory_anesthesia", "label": "呼吸与麻醉", "keywords": ["呼吸", "麻醉", "ventilat", "anesthesia", "气道", "气管插管", "呼吸机"], "children": [
        {"id": "ventilator", "label": "呼吸机", "keywords": ["呼吸机", "ventilator", "机械通气"]},
        {"id": "airway", "label": "气道管理", "keywords": ["气道", "airway", "气管插管", "endotracheal", "trub"]},
        {"id": "anesthesia", "label": "麻醉设备", "keywords": ["麻醉", "anesthesia", "麻醉机"]},
    ]},
    {"id": "neonatal", "label": "新生儿医疗", "keywords": ["新生儿", "neonat", "婴儿", "infant", "新生儿监护", "黄疸"], "children": []},
    {"id": "ecg_diagnostics", "label": "心电诊断", "keywords": ["心电图", "ECG", "EKG", "心电诊断", "electrocardiogra"], "children": []},
    {"id": "ultrasound", "label": "超声影像", "keywords": ["超声", "ultrasound", "echo", "超声影像", "探头", "transducer"], "children": []},
    {"id": "ivd", "label": "体外诊断", "keywords": ["体外诊断", "IVD", "检测", "diagnostic test", "assay", "免疫", "分子诊断", "血糖", "CGM"], "children": []},
    {"id": "cardiovascular", "label": "心血管介入", "keywords": ["心血管", "cardiac", "heart", "瓣膜", "valve", "TAVR", "二尖瓣", "mitral", "左心耳", "封堵", "导管", "catheter", "支架", "stent"], "children": []},
    {"id": "electrophysiology", "label": "电生理与消融", "keywords": ["电生理", "消融", "ablation", "PFA", "脉冲电场", "pulsed field", "导管电极", "electrode", "起搏"], "children": [
        {"id": "pfa", "label": "脉冲电场消融", "keywords": ["PFA", "脉冲电场", "pulsed field", "FARAWAVE"]},
        {"id": "catheter_electrode", "label": "导管电极", "keywords": ["导管电极", "electrode", "电极"]},
    ]},
    {"id": "surgical", "label": "外科器械", "keywords": ["手术", "surgical", "外科", "内镜", "endoscop", "吻合", "机器人", "robot", "止血", "forceps"], "children": []},
    {"id": "sensors", "label": "医疗传感器", "keywords": ["传感器", "sensor", "wearable", "可穿戴", "监测贴片", "柔性电子"], "children": []},
    {"id": "other_domain", "label": "其他领域", "keywords": [], "children": []},
]

TECH_DOMAINS.extend(EXTRA_TECH_DOMAINS)

# User-facing event types (natural Chinese, no internal enum exposed to the user).
EVENT_TYPES: list[dict[str, str]] = [
    {"id": "competitor_new_product", "label": "竞争对手发布新产品"},
    {"id": "new_product_model", "label": "关注产品出现新型号"},
    {"id": "regulatory_approval", "label": "产品获得监管许可或批准"},
    {"id": "recall", "label": "产品发生召回"},
    {"id": "safety_warning", "label": "出现安全警告"},
    {"id": "adverse_signal", "label": "出现值得核查的不良事件信号"},
    {"id": "patent", "label": "公开新的技术专利"},
    {"id": "research_paper", "label": "发表新的研究论文"},
    {"id": "trial_result", "label": "出现临床试验结果"},
    {"id": "technology_change", "label": "核心技术发生变化"},
    {"id": "performance_change", "label": "性能参数发生变化"},
    {"id": "standards", "label": "行业标准发生变化"},
    {"id": "merger", "label": "企业并购"},
    {"id": "financing", "label": "融资和投资"},
    {"id": "strategic_partnership", "label": "战略合作"},
    {"id": "financial_news", "label": "财务动态"},
    {"id": "other_news", "label": "其他行业新闻"},
]
EVENT_LABEL = {e["id"]: e["label"] for e in EVENT_TYPES}

# Templates set only user-facing priority levels; the browser may edit them afterwards.
TEMPLATES: list[dict[str, Any]] = [
    {"id": "platform_default", "label": "平台默认", "rules": {}},
    {"id": "rd_engineer", "label": "研发工程师", "rules": {"patent": "must", "research_paper": "high", "trial_result": "high", "technology_change": "must", "performance_change": "high", "competitor_new_product": "high", "new_product_model": "high"}},
    {"id": "regulatory", "label": "注册法规", "rules": {"regulatory_approval": "must", "recall": "must", "safety_warning": "must", "standards": "must", "adverse_signal": "high"}},
    {"id": "product_manager", "label": "产品经理", "rules": {"competitor_new_product": "must", "new_product_model": "must", "merger": "high", "financing": "high", "strategic_partnership": "high", "trial_result": "high", "patent": "high"}},
    {"id": "rd_management", "label": "研发管理", "rules": {"merger": "high", "financing": "high", "strategic_partnership": "high", "financial_news": "high", "standards": "high", "technology_change": "high", "competitor_new_product": "high", "recall": "must", "safety_warning": "must"}},
    {"id": "custom", "label": "完全自定义", "rules": {}},
]

RECALL_RE = re.compile(r"召回|recall|removes|removal|撤除|停用|撤市", re.I)
SAFETY_RE = re.compile(r"安全警示|安全警告|field safety|early alert|警示|warning|更正|correction", re.I)
ADVERSE_RE = re.compile(r"不良事件|maude|死亡|伤害|injury|death|故障|malfunction", re.I)
PATENT_RE = re.compile(r"专利|patent|权利要求", re.I)
PAPER_RE = re.compile(r"论文|paper|journal|doi|文献|pubmed|nejm|lancet|jama", re.I)
TRIAL_RE = re.compile(r"临床试验|clinical trial|nct\d|study|试验|入组|终点|临床研究", re.I)
TRIAL_RESULT_RE = re.compile(r"结果|\bresults?\b|primary endpoint|met (the )?primary endpoint|topline|readout|达到主要终点|试验结果|研究结果", re.I)
TECH_RE = re.compile(r"技术|工艺|材料|结构|设计|算法|平台|software|firmware|硅胶|传感器|钛|涂层|可降解|absorbable", re.I)
PERF_RE = re.compile(r"性能|参数|精度|灵敏度|分辨率|准确|accuracy|sensitivity|specificity|续航|battery|latency|吞吐", re.I)
STANDARD_RE = re.compile(r"标准|standard|iso\s*\d|iec\s*\d|指南|guideline|共识|规范", re.I)
MNA_RE = re.compile(r"收购|并购|合并|acquisition|acquire|merger|buyout|takeover", re.I)
FINANCE_RE = re.compile(r"融资|投资|募资|增发|raises|funding|financing|investment|series\s+[a-z]|ipo", re.I)
PARTNER_RE = re.compile(r"合作|战略合作|partnership|collaborat|license|授权|合资|joint venture", re.I)
FINANCIAL_RE = re.compile(r"财报|营收|收入|利润|股息|业绩|revenue|earnings|dividend|profit|guidance|亏损", re.I)
PRODUCT_RE = re.compile(r"发布|推出|launch|introduc|unveil|new product|新产品", re.I)
MODEL_RE = re.compile(r"新型号|新一代|升级版|new model|next[- ]gen|next generation|版本更新|型号", re.I)
APPROVAL_RE = re.compile(r"批准|获批|获准|注册证|生产许可证|生产许可|approval|approved|clearance|510\(k\)|pma|ce mark|mdr|authori[sz]", re.I)
KIND_TO_EVENT = {"approval": "regulatory_approval", "clearance": "regulatory_approval", "regulatory": "other_news", "trial": "other_news", "clinical": "other_news", "merger": "merger", "other": "other_news"}


def _norm(value: Any) -> str:
    text = unicodedata.normalize("NFKC", str(value or "")).lower()
    return re.sub(r"\s+", " ", text).strip()


def _alias_hit(alias: str, text: str) -> bool:
    a = _norm(alias)
    t = _norm(text)
    if not a or not t:
        return False
    if re.fullmatch(r"[\x00-\x7f]+", a):
        return re.search(r"(?<![a-z0-9])" + re.escape(a) + r"(?![a-z0-9])", t) is not None
    return a in t


def _day_company_id(name: str) -> str:
    return "day:" + hashlib.sha1(_norm(name).encode("utf-8")).hexdigest()[:12]


def build_company_catalog(items: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    catalog: list[dict[str, Any]] = []
    seen: set[str] = set()
    for entry in COMPANY_CATALOG:
        row = {"id": entry["id"], "zh": entry["zh"], "en": entry["en"], "aliases": list(entry["aliases"]), "sector": entry["sector"], "source": "curated"}
        catalog.append(row); seen.add(row["id"])
    for item in items:
        names = [str(item.get("company") or "").strip(), str(item.get("entity_name") or "").strip()]
        duns = str(item.get("entity_duns") or "").strip()
        for name in names:
            if not name:
                continue
            matched = any(_alias_hit(alias, name) for entry in catalog for alias in entry.get("aliases", []))
            if matched:
                continue
            cid = ("duns:" + duns) if duns else _day_company_id(name)
            if cid not in seen:
                catalog.append({"id": cid, "zh": name, "en": "", "aliases": [name], "sector": "当日情报企业", "source": "daily"})
                seen.add(cid)
    return catalog


def map_company_ids(item: Mapping[str, Any], catalog: Sequence[Mapping[str, Any]]) -> list[str]:
    ids: list[str] = []
    names = [str(item.get("company") or "").strip(), str(item.get("entity_name") or "").strip()]
    duns = str(item.get("entity_duns") or "").strip()
    for entry in catalog:
        if duns and entry.get("id") == "duns:" + duns:
            ids.append(entry["id"]); continue
        if entry.get("source") == "daily" and any(_norm(entry.get("zh")) == _norm(n) for n in names if n):
            ids.append(entry["id"]); continue
        if entry.get("source") == "curated" and any(_alias_hit(alias, n) for n in names if n for alias in entry.get("aliases", [])):
            ids.append(entry["id"])
    return list(dict.fromkeys(ids))


def classify_event(item: Mapping[str, Any]) -> tuple[str, list[str]]:
    kind = str(item.get("kind") or "other")
    text = " ".join(str(item.get(k) or "") for k in ("title", "summary", "analysis", "unknown", "source"))
    tags: list[str] = []
    if RECALL_RE.search(text): tags.append("recall")
    if SAFETY_RE.search(text): tags.append("safety_warning")
    if ADVERSE_RE.search(text): tags.append("adverse_signal")
    if PATENT_RE.search(text): tags.append("patent")
    if PAPER_RE.search(text) or str(item.get("source") or "") in ("PubMed", "PubMed Central"): tags.append("research_paper")
    clinical_record = bool(TRIAL_RE.search(text) or kind in ("trial", "clinical") or str(item.get("identifier") or "").upper().startswith("NCT"))
    result_signal = bool(TRIAL_RESULT_RE.search(text))
    if clinical_record and result_signal: tags.append("trial_result")
    if TECH_RE.search(text): tags.append("technology_change")
    if PERF_RE.search(text): tags.append("performance_change")
    if STANDARD_RE.search(text): tags.append("standards")
    if MNA_RE.search(text) or kind == "merger": tags.append("merger")
    if FINANCE_RE.search(text): tags.append("financing")
    if PARTNER_RE.search(text): tags.append("strategic_partnership")
    if FINANCIAL_RE.search(text): tags.append("financial_news")
    if PRODUCT_RE.search(text): tags.append("competitor_new_product")
    if MODEL_RE.search(text): tags.append("new_product_model")
    if APPROVAL_RE.search(text) or kind in ("approval", "clearance"): tags.append("regulatory_approval")
    base = KIND_TO_EVENT.get(kind, "other_news")
    tags.append(base)
    if not tags: tags = ["other_news"]
    order = ["recall", "safety_warning", "adverse_signal", "regulatory_approval", "merger", "financing", "strategic_partnership", "financial_news", "trial_result", "patent", "research_paper", "competitor_new_product", "new_product_model", "standards", "technology_change", "performance_change", "other_news"]
    uniq = [t for t in order if t in tags] + [t for t in tags if t not in order]
    if clinical_record and not result_signal and uniq and uniq[0] in ("technology_change", "performance_change", "new_product_model", "standards", "competitor_new_product"):
        if "other_news" in uniq: uniq.remove("other_news")
        uniq.insert(0, "other_news")
    return uniq[0], list(dict.fromkeys(uniq))


def match_domains(item: Mapping[str, Any]) -> tuple[list[str], list[str], list[str]]:
    text = " ".join(str(item.get(k) or "") for k in ("title", "summary", "analysis", "unknown", "company", "entity_name", "source"))
    dom_ids: list[str] = []; tech_ids: list[str] = []; tech_labels: list[str] = []
    for dom in TECH_DOMAINS:
        hits = [k for k in dom.get("keywords", []) if _alias_hit(k, text)]
        child_hits = []
        for child in dom.get("children", []) or []:
            if any(_alias_hit(k, text) for k in child.get("keywords", [])):
                child_hits.append(child); tech_ids.append(child["id"]); tech_labels.append(f"{dom['label']} · {child['label']}")
        if hits or child_hits:
            dom_ids.append(dom["id"])
    return list(dict.fromkeys(dom_ids)), list(dict.fromkeys(tech_ids)), list(dict.fromkeys(tech_labels))


def build_payload(*, date: str, shown: Sequence[Mapping[str, Any]], day_total: int, visible_total: int, only: str, dates: Sequence[str], generated_at: str | None = None) -> dict[str, Any]:
    catalog = build_company_catalog(shown)
    items: list[dict[str, Any]] = []
    for idx, item in enumerate(shown):
        cids = map_company_ids(item, catalog)
        event_type, event_tags = classify_event(item)
        domain_ids, tech_ids, tech_labels = match_domains(item)
        company_names = [str(x).strip() for x in (item.get("company"), item.get("entity_name")) if str(x or "").strip()]
        sources = [{"name": str(s.get("name") or ""), "url": str(s.get("url") or "")} for s in (item.get("sources") or []) if isinstance(s, Mapping)] if isinstance(item.get("sources"), list) else []
        url = str(item.get("url") or "")
        if not url:
            for s in sources:
                if s["url"]: url = s["url"]; break
        text = " ".join(str(item.get(k) or "") for k in ("title", "summary", "analysis", "unknown", "company", "entity_name", "source"))
        items.append({
            "index": idx, "id": str(item.get("event_id") or f"item-{idx}"),
            "kind": str(item.get("kind") or "other"),
            "event_type": event_type, "event_type_label": EVENT_LABEL.get(event_type, "其他行业新闻"), "event_tags": event_tags,
            "importance": int(item.get("importance") or 0) if str(item.get("importance") or "").isdigit() else 0,
            "fresh": not bool(item.get("repeat_of")), "repeat_of": str(item.get("repeat_of") or ""),
            "company_ids": cids, "company_names": company_names, "company": company_names[0] if company_names else "",
            "entity_duns": str(item.get("entity_duns") or ""),
            "title": str(item.get("title") or ""), "summary": str(item.get("summary") or ""),
            "analysis": str(item.get("analysis") or ""), "unknown": str(item.get("unknown") or ""),
            "published_raw": str(item.get("published_raw") or ""), "url": url, "sources": sources,
            "domain_ids": domain_ids, "tech_ids": tech_ids, "tech_labels": tech_labels,
            "search_text": _norm(text),
        })
    return {
        "schema": DATA_SCHEMA, "prefs_schema_version": PREFS_SCHEMA_VERSION, "date": str(date),
        "day_total": int(day_total), "visible_total": int(visible_total), "folded_total": max(0, int(day_total) - int(visible_total)),
        "only": str(only or ""), "generated_at": generated_at or "", "dates": list(dates)[:14],
        "items": items, "companies": catalog, "domains": TECH_DOMAINS, "event_types": EVENT_TYPES,
        "templates": TEMPLATES,
    }


def json_for_script(payload: Mapping[str, Any]) -> str:
    """Serialize for a <script type="application/json"> block safely."""
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def scope_note(day_total: int, visible_total: int) -> str:
    folded = max(0, int(day_total) - int(visible_total))
    if not folded:
        return f"<p class=\"small muted mr-scope\" id=\"daily-scope-note\">口径说明：当日采集 {int(day_total)} 条，本页 {int(visible_total)} 条全部参与筛选与搜索（不是只筛前 50 条）。</p>"
    return (f"<p class=\"small muted mr-scope\" id=\"daily-scope-note\">口径说明：当日采集 <b>{int(day_total)}</b> 条，本页可筛 <b>{int(visible_total)}</b> 条；"
            f"另有 <b>{int(folded)}</b> 条“仅公告重大事项、无正文”的 8-K 被折叠在说明段中，不进入筛选列表。筛选计数以本页全部 {int(visible_total)} 条为准。</p>")


def render_root(date: str, payload: Mapping[str, Any]) -> str:
    return ("<style>" + STYLE + "</style>"
            "<div id=\"my-radar-root\" class=\"mr-root\" hidden></div>"
            "<script type=\"application/json\" id=\"my-radar-data\">" + json_for_script(payload) + "</script>")


from .my_radar_assets import SCRIPT, STYLE  # noqa: E402  (kept at end to keep data defs readable)
