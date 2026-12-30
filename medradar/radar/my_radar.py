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
from pathlib import Path
_PF_INDEX = None
_PF_LOADED = False

def _product_family_index() -> dict[str, dict[str, Any]]:
    global _PF_INDEX, _PF_LOADED
    if _PF_LOADED: return _PF_INDEX or {}
    _PF_LOADED = True; idx: dict[str, dict[str, Any]] = {}
    root = Path(__file__).resolve().parents[2]
    try:
        fam = json.loads((root / 'config' / 'product_families.json').read_text(encoding='utf-8'))
        cat = json.loads((root / 'config' / 'product_catalog_zh.json').read_text(encoding='utf-8'))
        for f in fam.get('families') or []:
            for code in f.get('codes') or []:
                c = str(code).upper(); ci = (cat.get(c) or {}) if isinstance(cat, dict) else {}
                idx[c] = {'product_code': c, 'family_id': f.get('id'), 'family_name_zh': f.get('name_zh'), 'family_name_en': f.get('name_en'), 'category': f.get('category'), 'catalog_name_zh': ci.get('name_zh'), 'provenance': 'structured_product_code'}
    except Exception:
        idx = {}
    _PF_INDEX = idx
    return idx

def product_family_matches_for_item(item: Mapping[str, Any]) -> list[dict[str, Any]]:
    raw = item.get('product_code') if item.get('product_code') is not None else item.get('product_codes')
    if raw is None: return []
    codes = [str(x).strip().upper() for x in (raw if isinstance(raw, (list, tuple, set)) else [raw]) if str(x).strip()]
    idx = _product_family_index(); out=[]
    for code in codes:
        m = idx.get(code) or {'product_code': code, 'family_id': None, 'family_name_zh': None, 'family_name_en': None, 'category': None, 'catalog_name_zh': None, 'provenance': 'structured_product_code'}
        if 'resolved' not in m: m = dict(m); m['resolved'] = bool(m.get('family_id'))
        out.append(m)
    return out
from .my_radar_companies import EXTRA_COMPANY_CATALOG
from .my_radar_products import PRODUCTS
from .my_radar_domains import EXTRA_TECH_DOMAINS

DATA_SCHEMA = "medradar.myradar.data.v1"
PREFS_SCHEMA_VERSION = 1

_UUID_SHAPE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.I)
_READER_ID_SHAPE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9._-]{0,62}[A-Za-z0-9])?$")
_LOWER_SLUG_SHAPE = re.compile(r"^[a-z][a-z0-9]*(?:-[a-z0-9]+)+$")


def _display_identifier(value: Any) -> str:
    """A compact, reader-meaningful record key for the safety badge (None: no badge).

    The payload's identifier is a namespaced source field; for some channels it is a
    surrogate key (random UUID) or a search descriptor (manufacturer:product). Printing
    those in the same monospace badge as Z-0739-2027 makes internal plumbing look like an
    official number. Keep the raw identifier for data/debug use, but render only a
    record-like ref: no whitespace, no nested namespace, bounded length, and either a
    digit (recall numbers, MDR keys, BfArM numbers) or a lowercase agency slug.
    """
    raw = str(value or "").strip()
    if not raw:
        return ""
    ref = raw.split(":", 1)[1].strip() if ":" in raw else raw
    if not ref or ":" in ref or len(ref) > 64 or _UUID_SHAPE.fullmatch(ref):
        return ""
    if not _READER_ID_SHAPE.fullmatch(ref):
        return ""
    if not (re.search(r"\d", ref) or _LOWER_SLUG_SHAPE.fullmatch(ref)):
        return ""
    return ref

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

# PHASE II (2026-12-23): the daily/my-radar company catalog now shares the unified entity registry
# with /search, /company, /compare and /discover, so 科曼/德尔格/GE医疗 resolve the same way everywhere.
try:
    from .entity_registry import entities as _registry_entities
    _known_ids = {str(item.get("id") or "") for item in COMPANY_CATALOG}
    def _norm_alias(v: str) -> str:
        return "".join(ch for ch in str(v or "").lower() if ch.isalnum())
    _known_alias = {_norm_alias(a) for item in COMPANY_CATALOG
                    for a in ([item.get("zh"), item.get("en")] + list(item.get("aliases") or [])) if a}
    for _record in _registry_entities():
        if _record["id"] in _known_ids:
            continue
        _aliases = list(_record["zh"]) + list(_record["en"])
        # A registry record whose name already belongs to a catalog company (e.g. 贝朗 / B. Braun →
        # b_braun) must not become a second company: map_company_ids would answer two ids for one name.
        if any(_norm_alias(a) in _known_alias for a in _aliases):
            continue
        _known_alias.update(_norm_alias(a) for a in _aliases)
        COMPANY_CATALOG.append({
            "id": _record["id"],
            "zh": _record["zh"][0],
            "en": _record["en"][0],
            "aliases": list(dict.fromkeys(list(_record["zh"]) + list(_record["en"]))),
            "sector": _record.get("sector") or "其他领域",
        })
except Exception:  # noqa: BLE001 - a missing registry must not take the catalog down
    pass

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
from .my_radar_events import EVENT_TYPES, TEMPLATES, LEGACY_EVENT_MAP
EVENT_LABEL = {e["id"]: e["label"] for e in EVENT_TYPES}



RECALL_RE = re.compile(r"\brecalls?\b|\brecalled\b|\brecalling\b|召回|field safety notice|\bFSN\b|early alert[^\n]*(removes|recall)|removes[^\n]{0,80}\b(devices?|products?|catheters?|bloodlines?|systems?|models?|software|monitors?|pumps?)\b|撤除|停用|撤市", re.I)
SAFETY_RE = re.compile(r"安全警示|安全警告|field safety|early alert|警示|warning|更正|correction|警告勿用|do not use[^\n]{0,120}\brisk\b|stop using affected", re.I)
ADVERSE_RE = re.compile(r"不良事件|adverse event report|\bMAUDE\b|\bMDR\b|malfunction|injury report|death report|死亡事件|死亡病例|伤害事件|故障", re.I)
PATENT_RE = re.compile(r"专利|patent|权利要求", re.I)
PAPER_RE = re.compile(r"论文|paper|journal|doi|文献|pubmed|nejm|lancet|jama", re.I)
TRIAL_RE = re.compile(r"临床试验|clinical trial|nct\d|study|试验|入组|终点|临床研究", re.I)
TRIAL_RESULT_RE = re.compile(r"结果|\bresults?\b|primary endpoint|met (the )?primary endpoint|topline|readout|达到主要终点|试验结果|研究结果", re.I)
TECH_RE = re.compile(r"技术|工艺|材料|结构|设计|算法|平台|software|firmware|硅胶|传感器|钛|涂层|可降解|absorbable", re.I)
PERF_RE = re.compile(r"性能|参数|精度|灵敏度|分辨率|准确|accuracy|sensitivity|specificity|续航|battery|latency|吞吐", re.I)
STANDARD_RE = re.compile(r"标准|standard|iso\s*\d|iec\s*\d|指南|guideline|共识|规范", re.I)
MNA_RE = re.compile(r"收购|并购|合并|acquisition|acquire|merger|buyout|takeover", re.I)
FINANCE_RE = re.compile(r"融资|投资|募资|增发|\braises\b|\bfunding\b|\bfinancing\b|\binvestment\b|\bseries\s+[a-e]\b|\bIPO\b", re.I)
PARTNER_RE = re.compile(r"合作|战略合作|partnership|collaborat|license|授权|合资|joint venture", re.I)
FINANCIAL_RE = re.compile(r"财报|营收|收入|利润|股息|业绩|revenue|earnings|dividend|profit|guidance|亏损", re.I)
PRODUCT_RE = re.compile(r"launch|introduc|unveil|new product|新产品|(?:发布|推出)[^。；;，,]{0,24}(?:产品|设备|器械|系统|平台|软件|型号|方案|功能|疗法|导管|支架|起搏器|传感器|监护仪|超声|内镜|呼吸机|影像|试剂|耗材|药物|疫苗|芯片|算法|新品)", re.I)
MODEL_RE = re.compile(r"新型号|新一代|升级版|new model|next[- ]gen|next generation|版本更新|型号", re.I)
APPROVAL_RE = re.compile(r"批准|获批|获准|注册证|approval|approved|clearance|510\(k\)|pma|ce mark|mdr|authori[sz]", re.I)
REG_CHANGE_RE = re.compile(r"变更注册|延续注册|注册证变更|注册变更|延续注册证|注销注册|撤销注册|注册证注销|注册证撤销|注销.{0,6}注册证|撤销.{0,6}注册证", re.I)
KIND_TO_EVENT = {"approval": "regulatory_approval", "clearance": "regulatory_approval", "regulatory": "other_news", "trial": "trial_result", "clinical": "research_paper", "merger": "merger", "other": "other_news"}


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


PRODUCT_UPGRADE_RE = re.compile(r"升级|upgrade|next[- ]gen|next generation|新一代|版本迭代", re.I)
DISCONTINUE_RE = re.compile(r"停产|停售|discontinu|withdraw from market|phase[- ]out", re.I)
INVEST_RE = re.compile(r"投资|investment|invests|invested|参投|领投", re.I)
PEOPLE_RE = re.compile(r"高管|任命|人事|首席执行官|首席财务官|appoint|names ceo|\bceo\b|\bcfo\b", re.I)
MANUF_RE = re.compile(r"生产制造|生产许可证|生产许可|工厂|产能|制造基地|manufactur|plant|factory", re.I)
SUPPLY_RE = re.compile(r"供应链|短缺|断供|supply chain|shortage|shortage of|recall supply", re.I)
CONF_RE = re.compile(r"展会|会议|峰会|conference|summit|expo|symposium", re.I)
GRANT_RE = re.compile(r"专利授权|授权公告|patent grant|granted patent", re.I)
RESULT_RE = re.compile(r"结果|results?|outcome|主要终点|达到终点|topline|top-line", re.I)
STATUS_RE = re.compile(r"暂停|终止|恢复|状态变更|status change|paused|terminated|resumed", re.I)
GUIDELINE_RE = re.compile(r"指南|guideline|共识|consensus", re.I)
CANON_ORDER = ["product_recall", "safety_alert", "adverse_event_signal", "fda_pma_approval", "fda_510k_clearance", "fda_de_novo", "regulatory_clearance_other", "regulatory_change_other", "acquisition", "investment", "financing", "partnership", "financial_report", "clinical_trial_results", "clinical_trial_status_change", "clinical_trial_started", "patent_grant", "patent_publication", "paper_publication", "new_product_launch", "new_model", "product_upgrade", "product_discontinuation", "guideline_update", "standard_update", "new_technology_disclosure", "organization_people_change", "manufacturing_change", "supply_chain_change", "conference_market", "other"]


def classify_event(item: Mapping[str, Any]) -> tuple[str, list[str]]:
    """Classify a daily item into MY-RADAR-001A canonical event types (heuristic, disclosed to users)."""
    kind = str(item.get("kind") or "other")
    text = " ".join(str(item.get(k) or "") for k in ("title", "summary", "source"))
    ident = str(item.get("identifier") or "").upper()
    source = str(item.get("source") or "")
    tags: list[str] = []

    def add(value: str) -> None:
        if value and value not in tags:
            tags.append(value)

    if RECALL_RE.search(text): add("product_recall")
    if SAFETY_RE.search(text): add("safety_alert")
    if ADVERSE_RE.search(text): add("adverse_event_signal")
    if PATENT_RE.search(text): add("patent_grant" if GRANT_RE.search(text) else "patent_publication")
    if PAPER_RE.search(text) or source in ("PubMed", "PubMed Central"): add("paper_publication")
    clinical_record = bool(kind in ("trial", "clinical") or TRIAL_RE.search(text) or ident.startswith("NCT") or source == "ClinicalTrials.gov")
    result_signal = bool(TRIAL_RESULT_RE.search(text))
    if clinical_record:
        if result_signal: add("clinical_trial_results")
        elif STATUS_RE.search(text): add("clinical_trial_status_change")
        elif kind == "trial" or ident.startswith("NCT") or source == "ClinicalTrials.gov": add("clinical_trial_started")
        else: add("other")
    if TECH_RE.search(text): add("new_technology_disclosure")
    if PRODUCT_UPGRADE_RE.search(text): add("product_upgrade")
    if MODEL_RE.search(text): add("new_model")
    if PRODUCT_RE.search(text): add("new_product_launch")
    if DISCONTINUE_RE.search(text): add("product_discontinuation")
    if STANDARD_RE.search(text): add("guideline_update" if GUIDELINE_RE.search(text) else "standard_update")
    if MNA_RE.search(text) or kind == "merger": add("acquisition")
    if INVEST_RE.search(text): add("investment")
    if FINANCE_RE.search(text): add("financing")
    if PARTNER_RE.search(text): add("partnership")
    if FINANCIAL_RE.search(text): add("financial_report")
    if PEOPLE_RE.search(text): add("organization_people_change")
    if MANUF_RE.search(text): add("manufacturing_change")
    if SUPPLY_RE.search(text): add("supply_chain_change")
    if CONF_RE.search(text): add("conference_market")
    low = text.lower()
    if "510(k)" in low or kind == "clearance": add("fda_510k_clearance")
    if re.search(r"\bpma\b|premarket approval", low): add("fda_pma_approval")
    if re.search(r"\bde[- ]novo\b", low): add("fda_de_novo")
    _reg_change = bool(REG_CHANGE_RE.search(text))
    if _reg_change: add("regulatory_change_other")
    if (APPROVAL_RE.search(text) or kind in ("approval", "clearance")) and not _reg_change: add("regulatory_clearance_other")
    _pre_reg_tags = set(tags)
    if kind == "regulatory" and not tags: add("regulatory_change_other")
    base = {"approval": "regulatory_clearance_other", "clearance": "fda_510k_clearance", "regulatory": "regulatory_change_other", "trial": "clinical_trial_started", "clinical": "paper_publication", "merger": "acquisition", "other": "other"}.get(kind, "other")
    add(base)
    _is_8k = bool(re.search(r"\b8-k\b", text, re.I))
    if _is_8k and "financial_report" not in tags and not (_pre_reg_tags - {"other"}):
        tags.append("financial_report")
        if "regulatory_change_other" in tags and not _reg_change and set(tags) <= {"other", "regulatory_change_other", "financial_report"}:
            tags.remove("regulatory_change_other")
    ordered = [t for t in CANON_ORDER if t in tags] + [t for t in tags if t not in CANON_ORDER]
    _prod_license = bool(re.search(r"生产许可证|生产许可", text)) and not bool(REG_CHANGE_RE.search(text))
    if _prod_license and "manufacturing_change" in ordered:
        ordered = ["manufacturing_change"] + [t for t in ordered if t != "manufacturing_change"]
    generic_primary = {"new_product_launch", "new_model", "product_upgrade", "new_technology_disclosure", "standard_update", "guideline_update", "manufacturing_change", "supply_chain_change", "conference_market", "paper_publication", "patent_publication", "patent_grant"}
    _trial_registry = bool(kind == "trial" or ident.startswith("NCT") or source == "ClinicalTrials.gov")
    if clinical_record and not result_signal and "guideline_update" in ordered and not _trial_registry:
        ordered = ["guideline_update"] + [t for t in ordered if t != "guideline_update"]
    if clinical_record and not result_signal and ordered and ordered[0] in generic_primary and ordered[0] != "guideline_update":
        preferred = ("clinical_trial_started" if _trial_registry
                     else ("clinical_trial_status_change" if STATUS_RE.search(text) else "other"))
        ordered = [preferred] + [t for t in ordered if t != preferred]
    return ordered[0], ordered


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




def technology_catalog_001a() -> list[dict[str, Any]]:
    """Load 001A unified technology catalog (26 cross-cutting technologies) with matching keywords."""
    root = Path(__file__).resolve().parents[2]
    try:
        raw = json.loads((root / 'config' / 'my_radar' / 'technologies.json').read_text(encoding='utf-8'))
    except Exception:
        return []
    out = []
    for t in raw.get('technologies') or []:
        tid = str(t.get('id') or '').strip()
        if not tid:
            continue
        label = str(t.get('label_zh') or t.get('label_en') or tid)
        keys = []
        for k in [t.get('label_zh'), t.get('label_en')] + list(t.get('synonyms') or []):
            if k and str(k) not in keys:
                keys.append(str(k))
        out.append({'id': tid, 'label': label, 'keywords': keys})
    return out


def match_technologies_001a(item: Mapping[str, Any]) -> tuple[list[str], list[str]]:
    text = " ".join(str(item.get(k) or "") for k in ("title", "summary", "company", "entity_name", "source"))
    ids: list[str] = []
    labels: list[str] = []
    for tech in technology_catalog_001a():
        if any(_alias_hit(k, text) for k in tech.get('keywords') or []):
            ids.append(tech['id'])
            labels.append(tech['label'])
    return list(dict.fromkeys(ids)), list(dict.fromkeys(labels))




ROLE_DOMAIN_MAP_001A_001B = {
    'patient_monitoring': 'patient_monitoring',
    'medical_software_ai': 'medical_software_ai',
    'surgical_robotics': 'surgical_robotics',
    'cardiovascular_intervention': 'cardiovascular',
    'respiratory_support': 'respiratory_anesthesia',
    'medical_sensors': 'sensors',
    'surgical_instruments': 'surgical',
    'materials_implants': 'materials_implants',
    'electrophysiology_ablation': 'electrophysiology',
    'ecg_diagnosis': 'ecg_diagnostics',
    'endoscopy_minimally_invasive': 'endoscopy_minimally_invasive',
    'ultrasound_imaging': 'ultrasound',
}


def role_default_catalog_001a() -> dict[str, dict[str, list[str]]]:
    """001A role templates mapped onto 001B-supported 001A technologies and exactly-overlapping domains (soft suggestions only)."""
    root = Path(__file__).resolve().parents[2]
    try:
        raw = json.loads((root / 'config' / 'my_radar' / 'role_templates.json').read_text(encoding='utf-8'))
    except Exception:
        return {}
    tech_ids = {t['id'] for t in technology_catalog_001a()}
    dom_ids = {d.get('id') for d in TECH_DOMAINS}
    out: dict[str, dict[str, list[str]]] = {}
    for role in raw.get('roles') or []:
        rid = str(role.get('id') or '').strip()
        if not rid:
            continue
        mapped_domains = []
        for src_dom in role.get('default_domains') or []:
            dst_dom = ROLE_DOMAIN_MAP_001A_001B.get(str(src_dom), str(src_dom))
            if dst_dom in dom_ids and dst_dom not in mapped_domains:
                mapped_domains.append(dst_dom)
        out[rid] = {
            'technologies': [x for x in (role.get('default_technologies') or []) if x in tech_ids],
            'domains': mapped_domains,
        }
    if 'regulatory_affairs' in out:
        out['regulatory'] = out['regulatory_affairs']
    return out


def _classify_with_001a(item: Mapping[str, Any]):
    """Use the MY-RADAR-001A engine as the single classification source, mapped to 001B UI ids.

    Returns (classified, compat) or None when 001A is unavailable so the daily page can
    still render with its legacy local heuristics.
    """
    try:
        from ..myradar import load_catalogs, classify_event as _classify_001a
        from ..myradar.daily_adapter import daily_item_to_event
        from ..myradar import compat_001b as _compat
    except Exception:
        return None
    global _MY_RADAR_001A_CATALOGS
    try:
        if _MY_RADAR_001A_CATALOGS is None:
            _MY_RADAR_001A_CATALOGS = load_catalogs()
        return _classify_001a(daily_item_to_event(item), _MY_RADAR_001A_CATALOGS), _compat
    except Exception:
        return None

_MY_RADAR_001A_CATALOGS = None


def build_payload(*, date: str, shown: Sequence[Mapping[str, Any]], day_total: int, visible_total: int, only: str, dates: Sequence[str], generated_at: str | None = None) -> dict[str, Any]:
    catalog = build_company_catalog(shown)
    _company_by_id = {str(c.get('id')): c for c in catalog if isinstance(c, Mapping) and c.get('id')}
    _domain_label = {str(d.get('id')): str(d.get('label') or '') for d in TECH_DOMAINS if isinstance(d, Mapping)}
    items: list[dict[str, Any]] = []
    _tech_catalog_001a = {str(t.get("id")): str(t.get("label") or "") for t in technology_catalog_001a()}
    _valid_domains_001a = {str(d.get("id")) for d in TECH_DOMAINS}
    _parent_of_child_001a = {str(ch.get("id")): str(dom.get("id")) for dom in TECH_DOMAINS for ch in (dom.get("children") or []) if isinstance(ch, Mapping)}
    for idx, item in enumerate(shown):
        cids = map_company_ids(item, catalog)
        event_type, event_tags = "", []
        domain_ids, tech_ids, tech_labels = match_domains(item)
        tech_a_ids, tech_a_labels = [], []
        _c001a = _classify_with_001a(item)
        if _c001a is not None:
            _cl001a, _compat001b = _c001a
            _a_events = [str(x) for x in (_cl001a.get('event_type_ids') or []) if str(x) in EVENT_LABEL]
            if _a_events:
                event_type = _a_events[0]
                event_tags = _a_events
            else:
                event_type, event_tags = classify_event(item)
            _mapped_domains = [str(_compat001b.A_DOMAIN_TO_B.get(str(x), str(x))) for x in (_cl001a.get('domain_ids') or [])]
            domain_ids = list(dict.fromkeys(x for x in _mapped_domains if x in _valid_domains_001a))
            _kept_tech = [(tid, lab) for tid, lab in zip(tech_ids, tech_labels) if _parent_of_child_001a.get(str(tid)) in domain_ids]
            tech_ids = [t for t, _ in _kept_tech]
            tech_labels = [l for _, l in _kept_tech]
            tech_a_ids = list(dict.fromkeys(str(x) for x in (_cl001a.get('technology_ids') or []) if str(x) in _tech_catalog_001a))
            tech_a_labels = [_tech_catalog_001a.get(tid, '') or tid for tid in tech_a_ids]
            _mapped_companies = [str(_compat001b.A_COMPANY_TO_B_LEGACY.get(str(x), str(x))) for x in (_cl001a.get('company_ids') or [])]
            _catalog_ids = {str(c.get('id')) for c in catalog}
            _day_or_duns = [str(x) for x in cids if str(x).startswith('duns:') or str(x).startswith('day:')]
            cids = list(dict.fromkeys([x for x in _mapped_companies if x in _catalog_ids] + _day_or_duns))
        else:
            event_type, event_tags = classify_event(item)
            tech_a_ids, tech_a_labels = match_technologies_001a(item)
        company_names = [str(x).strip() for x in (item.get("company"), item.get("entity_name")) if str(x or "").strip()]
        sources = [{"name": str(s.get("name") or ""), "url": str(s.get("url") or "")} for s in (item.get("sources") or []) if isinstance(s, Mapping)] if isinstance(item.get("sources"), list) else []
        url = str(item.get("url") or "")
        if not url:
            for s in sources:
                if s["url"]: url = s["url"]; break
        text = " ".join(str(item.get(k) or "") for k in ("title", "summary", "analysis", "unknown", "company", "entity_name", "source", "identifier"))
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
            # PHASE III (2026-12-29): the safety list must show the recall / event identifier (Z-0739-2027).
            "identifier": str(item.get("identifier") or ""),
            "display_identifier": _display_identifier(item.get("identifier")),
            "domain_ids": domain_ids, "tech_ids": tech_ids, "tech_labels": tech_labels,
            "technology_ids_001a": tech_a_ids, "technology_labels_001a": tech_a_labels,
            "product_ids": product_ids_for_text(text),
            "search_text": _norm(text),
            "product_codes": [],
            "product_family_ids": [],
            "product_family_matches": [],
        })
        pfm = product_family_matches_for_item(item)
        items[-1]['product_codes'] = [m['product_code'] for m in pfm]
        items[-1]['product_family_ids'] = list(dict.fromkeys(m['family_id'] for m in pfm if m.get('family_id')))
        items[-1]['product_family_matches'] = pfm
        _meta_tokens = []
        for _m in pfm:
            for _k in ('product_code', 'family_name_zh', 'family_name_en', 'catalog_name_zh', 'category'):
                _v = _m.get(_k)
                if _v:
                    _meta_tokens.append(str(_v))
        for _cid in cids:
            _c = _company_by_id.get(str(_cid)) or {}
            for _k in ('zh', 'en', 'aliases'):
                _v = _c.get(_k)
                if isinstance(_v, (list, tuple)):
                    _meta_tokens.extend(str(_x) for _x in _v if _x)
                elif _v:
                    _meta_tokens.append(str(_v))
        _meta_tokens.append(str(EVENT_LABEL.get(event_type) or ''))
        for _did in domain_ids:
            _meta_tokens.append(_domain_label.get(str(_did), ''))
        _meta_tokens.extend(str(_x) for _x in tech_labels if _x)
        _meta_tokens.extend(str(_x) for _x in tech_a_labels if _x)
        _meta_tokens = [x for x in _meta_tokens if str(x).strip()]
        if _meta_tokens:
            items[-1]['search_text'] = _norm(str(items[-1]['search_text']) + ' ' + ' '.join(_meta_tokens))
    return {
        "schema": DATA_SCHEMA, "prefs_schema_version": PREFS_SCHEMA_VERSION, "date": str(date),
        "day_total": int(day_total), "visible_total": int(visible_total), "folded_total": max(0, int(day_total) - int(visible_total)),
        "only": str(only or ""), "generated_at": generated_at or "", "dates": list(dates)[:14],
        "items": items, "companies": catalog, "domains": TECH_DOMAINS, "products": PRODUCTS,
        "technologies_001a": [{"id": t["id"], "label": t["label"]} for t in technology_catalog_001a()],
        "role_defaults": role_default_catalog_001a(), "event_types": EVENT_TYPES,
        "templates": TEMPLATES, "legacy_event_map": LEGACY_EVENT_MAP,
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


def _compact(value: Any) -> str:
    return re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "", _norm(value))


def product_ids_for_text(text: Any) -> list[str]:
    """Stable 001A product ids mentioned by a title/summary/slug; explicit aliases only."""
    compact = _compact(text)
    if not compact:
        return []
    out: list[str] = []
    for prod in PRODUCTS:
        for alias in prod.get("aliases", []):
            a = _compact(alias)
            if len(a) >= 4 and a in compact:
                out.append(str(prod["id"]))
                break
    return list(dict.fromkeys(out))


def product_id_for_text(text: Any) -> str:
    ids = product_ids_for_text(text)
    return ids[0] if ids else ""


def product_follow_html(*, product_id: str = "", text: Any = "") -> str:
    import html as _html
    pid = str(product_id or "").strip() or product_id_for_text(text)
    if not pid:
        return ""
    prod = next((p for p in PRODUCTS if p["id"] == pid), None)
    if prod is None:
        return ""
    label = str(prod.get("label") or pid)
    return ('<div class="card mr-product-follow" data-mr-follow-product="' + _html.escape(pid, quote=True) + '"'
            ' data-mr-name="' + _html.escape(label, quote=True) + '"'
            ' style="display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin:12px 0">'
            '<button type="button" class="mr-product-follow-btn" aria-pressed="false"'
            ' style="min-height:44px;padding:8px 14px;border:1px solid #b4c8e0;border-radius:10px;background:#fff;color:#0b2545;font:inherit;cursor:pointer">关注该产品</button>'
            '<span>关注「' + _html.escape(label) + '」后，每日情报的「我的情报」会优先展示该产品动态。</span>'
            '<a href="/daily" style="min-height:44px;display:inline-flex;align-items:center">去「我的雷达」查看 →</a>'
            '<span class="mr-product-follow-note small muted" role="status" aria-live="polite" style="flex-basis:100%">使用稳定产品 ID 保存；设置保存在当前浏览器，暂不跨设备同步。</span>'
            '</div>')


def company_id_for(name: str, duns: str = "") -> str:
    """Stable company id for a company page: curated alias id when explicit, else duns: or day:."""
    nm = str(name or "").strip()
    ds = str(duns or "").strip()
    for entry in COMPANY_CATALOG:
        if any(_alias_hit(a, nm) for a in entry.get("aliases", [])):
            return entry["id"]
    if ds:
        return "duns:" + ds
    return _day_company_id(nm) if nm else ""


def company_follow_html(name: str, duns: str = "") -> str:
    import html as _html
    nm = str(name or "").strip()
    ds = str(duns or "").strip()
    cid = company_id_for(nm, ds)
    label = nm
    for entry in COMPANY_CATALOG:
        if entry["id"] == cid:
            label = entry.get("zh") or entry.get("en") or nm
            break
    return ('<div class="card mr-co-follow" data-mr-follow="' + _html.escape(cid, quote=True) + '"'
            ' data-mr-name="' + _html.escape(nm, quote=True) + '"'
            ' style="display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin:8px 0 14px">'
            '<button type="button" class="mr-follow-btn" aria-pressed="false"'
            ' style="min-height:44px;padding:8px 14px;border:1px solid #b4c8e0;border-radius:10px;background:#fff;color:#0b2545;font:inherit;cursor:pointer">关注企业</button>'
            '<span class="mr-follow-label">关注「' + _html.escape(label) + '」后，每日情报的「我的情报」会优先展示该企业动态。</span>'
            '<a href="/daily" style="min-height:44px;display:inline-flex;align-items:center">去「我的雷达」查看 →</a>'
            '<span class="mr-follow-note small muted" role="status" aria-live="polite" style="flex-basis:100%">设置保存在当前浏览器，暂不跨设备同步；不上传你的关注信息。</span>'
            '</div>')


_HISTORY_CACHE: dict[tuple[str, str, str, int, str], dict[str, Any]] = {}


def build_history_payload(*, days: int = 7, end: str | None = None, root: Path | None = None) -> dict[str, Any]:
    """Compact, de-duplicated history for the My Radar empty state / range links.

    Preferences stay in the browser: this returns public brief items only; the client filters
    them with the same local preference predicates used for today's brief.  Classification is
    delegated to the shared MY-RADAR-001A engine, mapped to the 001B UI ids exactly as build_payload.
    """
    from . import daily as _daily
    requested = 30 if int(days or 7) >= 30 else 7
    all_dates = _daily.available_dates(root)
    if end:
        all_dates = [d for d in all_dates if str(d) <= str(end)]
    dates = all_dates[:requested]
    key = (str(root), dates[0] if dates else "", dates[-1] if dates else "", requested, str(end or ""))
    cached = _HISTORY_CACHE.get(key)
    if cached is not None:
        return cached
    base: dict[str, Any] = {
        "schema": "medaradar.myradar.history.v1", "requested_days": requested,
        "coverage_days": len(dates), "start": dates[-1] if dates else "",
        "end": dates[0] if dates else "", "truncated": len(dates) < requested,
        "dates": list(dates), "items": [],
    }
    if not dates:
        _HISTORY_CACHE[key] = base
        return base
    _domain_label = {str(d.get("id")): str(d.get("label") or "") for d in TECH_DOMAINS}
    _valid_domains = {str(d.get("id")) for d in TECH_DOMAINS}
    _parent_of_child = {str(ch.get("id")): str(dom.get("id")) for dom in TECH_DOMAINS for ch in (dom.get("children") or []) if isinstance(ch, Mapping)}
    _tech_catalog = {str(t.get("id")): str(t.get("label") or "") for t in technology_catalog_001a()}
    _company_catalog = list(COMPANY_CATALOG)
    _company_valid = {str(c.get("id")) for c in _company_catalog}
    events: dict[str, dict[str, Any]] = {}
    for date in reversed(dates):
        payload = _daily.load(date, root) or {}
        for raw in (payload.get("items") or []):
            if not isinstance(raw, Mapping):
                continue
            eid = str(raw.get("event_id") or "").strip()
            if not eid:
                eid = _norm("|".join(str(raw.get(k) or "") for k in ("title", "published_raw", "company", "entity_name")))
            if not eid:
                continue
            rec = events.get(eid)
            if rec is None:
                rec = {"id": eid, "first_date": date, "last_date": date, "occurrences": 0, "raw": raw}
                events[eid] = rec
            rec["dates"].append(date) if isinstance(rec.get("dates"), list) else rec.__setitem__("dates", [date])
            rec["last_date"] = date
            rec["occurrences"] = int(rec.get("occurrences") or 0) + 1
            rec["raw"] = raw
    out: list[dict[str, Any]] = []
    for rec in events.values():
        raw = rec["raw"]
        event_type, event_tags = classify_event(raw)
        domain_ids, tech_ids, tech_labels = match_domains(raw)
        tech_a_ids, tech_a_labels = match_technologies_001a(raw)
        c001a = _classify_with_001a(raw)
        cids = map_company_ids(raw, _company_catalog)
        if c001a is not None:
            cl, compat = c001a
            a_events = [str(x) for x in (cl.get("event_type_ids") or []) if str(x) in EVENT_LABEL]
            if a_events:
                event_type, event_tags = a_events[0], a_events
            mapped_domains = [str(compat.A_DOMAIN_TO_B.get(str(x), str(x))) for x in (cl.get("domain_ids") or [])]
            domain_ids = list(dict.fromkeys(x for x in mapped_domains if x in _valid_domains))
            kept = [(tid, lab) for tid, lab in zip(tech_ids, tech_labels) if _parent_of_child.get(str(tid)) in domain_ids]
            tech_ids = [t for t, _ in kept]
            tech_labels = [l for _, l in kept]
            tech_a_ids = list(dict.fromkeys(str(x) for x in (cl.get("technology_ids") or []) if str(x) in _tech_catalog))
            tech_a_labels = [_tech_catalog.get(tid, "") or tid for tid in tech_a_ids]
            mapped_companies = [str(compat.A_COMPANY_TO_B_LEGACY.get(str(x), str(x))) for x in (cl.get("company_ids") or [])]
            cids = list(dict.fromkeys([x for x in mapped_companies if x in _company_valid] + [str(x) for x in cids if str(x).startswith("duns:") or str(x).startswith("day:")]))
        duns = str(raw.get("entity_duns") or "").strip()
        if duns and ("duns:" + duns) not in cids:
            cids.append("duns:" + duns)
        company_names = []
        for k in ("company", "entity_name"):
            v = str(raw.get(k) or "").strip()
            if v and v not in company_names:
                company_names.append(v)
        title = str(raw.get("title") or "")
        summary = str(raw.get("summary") or raw.get("summary_zh") or "")
        text = " ".join(str(raw.get(k) or "") for k in ("title", "summary", "analysis", "unknown", "company", "entity_name", "source"))
        pfm = product_family_matches_for_item(raw)
        product_codes = [str(m.get("product_code")) for m in pfm if m.get("product_code")]
        fam_names = [str(m.get(k)) for m in pfm for k in ("family_name_zh", "family_name_en", "catalog_name_zh") if m.get(k)]
        meta = [title, summary, str(raw.get("analysis") or ""), str(raw.get("unknown") or ""), str(raw.get("identifier") or "")] + company_names + product_codes + fam_names + tech_labels + tech_a_labels
        meta += [_domain_label.get(str(x), "") for x in domain_ids] + [EVENT_LABEL.get(event_type, "")]
        sources = raw.get("sources") if isinstance(raw.get("sources"), list) else []
        url = str(raw.get("url") or "")
        if not url:
            for s in sources:
                if isinstance(s, Mapping) and s.get("url"):
                    url = str(s.get("url")); break
        importance_raw = raw.get("importance")
        try:
            importance = int(importance_raw) if str(importance_raw or "").strip().isdigit() else 0
        except Exception:
            importance = 0
        is_repeat = bool(raw.get("repeat_of"))
        occurrences = int(rec.get("occurrences") or 1)
        status = "first" if occurrences <= 1 else ("repeat" if is_repeat else "update")
        out.append({
            "id": rec["id"], "date": rec["last_date"], "first_date": rec["first_date"], "last_date": rec["last_date"],
            "occurrences": occurrences, "status": status, "repeat_of": str(raw.get("repeat_of") or ""),
            "title": title, "summary": summary, "company_names": company_names,
            "company_ids": list(dict.fromkeys(cids)), "product_ids": product_ids_for_text(text),
            "product_family_ids": list(dict.fromkeys(str(m.get("family_id")) for m in pfm if m.get("family_id"))),
            "product_codes": product_codes,
            "domain_ids": domain_ids, "tech_ids": tech_ids, "technology_ids_001a": tech_a_ids,
            "technology_labels_001a": tech_a_labels,
            "event_tags": event_tags, "event_type": event_type,
            "event_type_label": EVENT_LABEL.get(event_type, "其他行业新闻"),
            "importance": importance, "fresh": not is_repeat, "url": url, "published_raw": str(raw.get("published_raw") or ""),
            "identifier": str(raw.get("identifier") or ""),
            "display_identifier": _display_identifier(raw.get("identifier")),
            "search_text": _norm(" ".join(str(x) for x in meta if str(x).strip())),
        })
    out.sort(key=lambda x: (str(x.get("date") or ""), int(x.get("importance") or 0)), reverse=True)
    base["items"] = out
    if len(_HISTORY_CACHE) > 8:
        _HISTORY_CACHE.clear()
    _HISTORY_CACHE[key] = base
    return base


def render_root(date: str, payload: Mapping[str, Any]) -> str:
    return ("<style>" + STYLE + "</style>"
            "<div id=\"my-radar-root\" class=\"mr-root\" hidden></div>"
            "<script type=\"application/json\" id=\"my-radar-data\">" + json_for_script(payload) + "</script>")


from .my_radar_assets import COMPANY_FOLLOW_SCRIPT, PRODUCT_FOLLOW_SCRIPT, SCRIPT, STYLE  # noqa: E402  (kept at end to keep data defs readable)
