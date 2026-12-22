"""Chinese R&D product-line navigation (PHASE II, 2026-12-23).

The founder's product lines are how a Chinese R&D engineer describes their own work
(「患者监护」「呼吸与麻醉」「心血管介入」), while the register is organised by FDA product codes.
This module is the explicit bridge: ten product lines, each listing verified FDA product codes
and FDA medical specialties. No inference: every code here was confirmed against
product_code_class in the production reference store on 2026-12-23.
"""
from __future__ import annotations

import html as _html
from typing import Any

PRODUCT_LINES: tuple[dict[str, Any], ...] = (
    {"id": "surgical_equipment", "zh": "外科设备与耗材", "en": "Surgical equipment & disposables",
     "desc": "超声刀、吻合器、电外科与血管闭合等开放与腔镜手术能量及闭合器械。",
     "codes": ["LFL", "GAG", "GDW", "GEI"], "specialties": ["General, Plastic Surgery"],
     "aliases": ("外科设备", "外科耗材", "手术器械")},
    {"id": "patient_monitoring", "zh": "患者监护", "en": "Patient monitoring",
     "desc": "床旁及中央监护仪、生理参数监护与报警系统。",
     "codes": ["MHX", "MWI", "KMI"], "specialties": [],
     "aliases": ("监护", "患者监护仪")},
    {"id": "respiratory_anesthesia", "zh": "呼吸与麻醉", "en": "Respiratory & anesthesia",
     "desc": "重症呼吸机、麻醉机与呼吸治疗设备（对应 FDA 麻醉学专业与呼吸机产品码）。",
     "codes": ["CBK", "BZD", "BTM", "MNS", "MNT"], "specialties": ["Anesthesiology"],
     "aliases": ("呼吸麻醉", "麻醉与呼吸")},
    {"id": "emergency_life_support", "zh": "急救与生命支持", "en": "Emergency & life support",
     "desc": "除颤器、体外起搏、急救呼吸与生命支持设备。",
     "codes": ["MKJ", "LDD", "DRO", "BTM"], "specialties": [],
     "aliases": ("急救", "生命支持")},
    {"id": "neonatal", "zh": "新生儿", "en": "Neonatal",
     "desc": "新生儿培养箱、转运培养箱、辐射保暖台与经皮氧分压监护。",
     "codes": ["FMZ", "FPL", "FMT", "KLK"], "specialties": ["Obstetrics/Gynecology"],
     "aliases": ("新生儿科",)},
    {"id": "ecg", "zh": "心电", "en": "ECG",
     "desc": "心电图机、动态心电与心电电极。",
     "codes": ["DPS", "DRX", "MWJ"], "specialties": [],
     "aliases": ("心电图", "心电监护")},
    {"id": "operating_room", "zh": "手术室设备", "en": "Operating room equipment",
     "desc": "手术无影灯、手术床与手术室照明。",
     "codes": ["FSY", "FTD", "FNL"], "specialties": [],
     "aliases": ("手术室",)},
    {"id": "ultrasound_imaging", "zh": "超声与影像", "en": "Ultrasound & imaging",
     "desc": "超声诊断系统、超声换能器、CT、磁共振与放射影像设备。",
     "codes": ["IYO", "IYN", "ITX", "JAK", "LNH"], "specialties": ["Radiology"],
     "aliases": ("影像", "超声影像")},
    {"id": "cardiovascular_intervention", "zh": "心血管介入", "en": "Cardiovascular intervention",
     "desc": "心脏消融导管、冠脉药物洗脱支架、血管成形导管与经皮导管。",
     "codes": ["LPB", "NIQ", "LIT", "DQY"], "specialties": ["Cardiovascular"],
     "aliases": ("心血管", "介入")},
    {"id": "ivd", "zh": "体外诊断", "en": "In-vitro diagnostics",
     "desc": "血糖检测、葡萄糖传感器、特异性分析试剂与临床检验专业。",
     "codes": ["NBW", "MDS", "MVU"], "specialties": ["Clinical Chemistry", "Hematology", "Microbiology", "Immunology", "Pathology", "Clinical Toxicology"],
     "aliases": ("IVD", "诊断试剂")},
)

_BY_ID = {line["id"]: line for line in PRODUCT_LINES}
_CODE_TO_LINE: dict[str, str] = {}
for _line in PRODUCT_LINES:
    for _code in _line["codes"]:
        _CODE_TO_LINE.setdefault(_code, _line["id"])


def line_for_code(code: str) -> str:
    """Product-line id for a verified FDA product code ('' when the code is not in a line)."""
    return _CODE_TO_LINE.get(str(code or "").strip().upper(), "")

#: FDA medical specialty → product line (only the unambiguous ones; Neurology, Dental, Ophthalmic,
#: Orthopedic, ENT, Gastro/Urology etc. intentionally stay outside the ten lines).
_SPECIALTY_TO_LINE = {
    "General, Plastic Surgery": "surgical_equipment",
    "Anesthesiology": "respiratory_anesthesia",
    "Cardiovascular": "cardiovascular_intervention",
    "Radiology": "ultrasound_imaging",
    "Clinical Chemistry": "ivd", "Hematology": "ivd", "Microbiology": "ivd",
    "Immunology": "ivd", "Pathology": "ivd", "Clinical Toxicology": "ivd",
}

#: Keyword fallback for items without a mapped product code (daily brief rows).
_LINE_KEYWORDS = (
    ("patient_monitoring", ("patient monitor", "监护仪", "患者监护", "physiological monitor")),
    ("respiratory_anesthesia", ("ventilator", "呼吸机", "anesthesia machine", "麻醉机", "mechanical ventilation")),
    ("emergency_life_support", ("defibrillator", "除颤", "life support", "心肺复苏", "resuscit")),
    ("neonatal", ("neonatal", "新生儿", "incubator", "infant warmer")),
    ("ecg", ("electrocardiograph", "ecg ", "ekg", "心电图", "心电")),
    ("ultrasound_imaging", ("ultrasound", "超声", "mri", "magnetic resonance", "ct scanner", "x-ray", "radiolog")),
    ("cardiovascular_intervention", ("ablation catheter", "消融导管", "drug-eluting stent", "冠脉支架", "coronary stent", "pulsed field ablation", "脉冲电场消融", "tavi", "tavr")),
    ("surgical_equipment", ("ultrasonic surgical", "超声刀", "surgical stapler", "吻合器", "electrosurgical", "电外科", "ligasure")),
    ("ivd", ("in vitro diagnostic", "体外诊断", "glucose meter", "血糖仪", "immunoassay", "免疫分析", "reagent", "试剂")),
)


def line_for_item(item: Any) -> str:
    """Best product-line id for a daily-brief row: verified code → specialty → explicit keywords."""
    if not isinstance(item, dict):
        return ""
    code = str(item.get("product_code") or "").strip().upper()
    if code in _CODE_TO_LINE:
        return _CODE_TO_LINE[code]
    ctx = item.get("product_code_context")
    if isinstance(ctx, str):
        try:
            import json as _json
            ctx = _json.loads(ctx)
        except Exception:  # noqa: BLE001
            ctx = {}
    if isinstance(ctx, dict):
        lid = _SPECIALTY_TO_LINE.get(str(ctx.get("medical_specialty") or "").strip())
        if lid:
            return lid
    text = " ".join(str(item.get(k) or "") for k in ("title", "summary", "company", "source")).lower()
    for lid, words in _LINE_KEYWORDS:
        if any(w in text for w in words):
            return lid
    return ""



def by_id(line_id: str) -> dict[str, Any] | None:
    return _BY_ID.get(str(line_id or ""))


def match_line(text: str) -> dict[str, Any] | None:
    """Exact match on a product-line name or its short alias (no substring guessing)."""
    key = " ".join(str(text or "").split()).lower()
    if not key:
        return None
    for line in PRODUCT_LINES:
        for name in (line["zh"], line["en"]) + tuple(line.get("aliases") or ()):
            if key == str(name).lower():
                return line
    return None


def _e(value: Any) -> str:
    return _html.escape("" if value is None else str(value), quote=True)


def lines_directory_html() -> str:
    """The ten-line 「按产品线浏览」 card grid for /directory."""
    cards = []
    for line in PRODUCT_LINES:
        codes = " / ".join(line["codes"][:4])
        cards.append(
            '<a class="dir-tile" href="/line?id=' + _e(line["id"]) + '">'
            '<span class="tag">产品线 · ' + _e(codes) + '</span>'
            '<b>' + _e(line["zh"]) + '</b><span>' + _e(line["desc"][:46]) + '</span></a>')
    return '<div class="dir-grid">' + "".join(cards) + '</div>'


def line_page_html(line: dict[str, Any]) -> str:
    """Body for /line?id=<id>: description, FDA codes as real links, FDA specialties, next steps."""
    codes = "".join(
        '<a class="dir-tile" href="/code?code=' + _e(code) + '&from_category=' + _e(line["zh"]) + '">'
        '<span class="tag">FDA 产品码</span><b>' + _e(code) + '</b>'
        '<span>查看该产品码下的器械、厂家与记录 →</span></a>'
        for code in line["codes"])
    specs = "".join(
        '<a class="chip" href="/area?name=' + _e(spec) + '">' + _e(spec) + ' 领域页 →</a>'
        for spec in (line.get("specialties") or ()))
    spec_block = ('<div class="showcase-section-kicker">按 FDA 医学专业</div><p>' + specs + '</p>') if specs else ""
    return (
        '<div class="dir-head">'
        '<div class="kicker">Product line · 产品线</div>'
        '<h1>' + _e(line["zh"]) + ' <span class="muted" style="font-weight:400;font-size:16px">' + _e(line["en"]) + '</span></h1>'
        '<p class="lede">' + _e(line["desc"]) + '</p>'
        '<form class="dir-search" method="get" action="/search" role="search">'
        '<input type="search" name="q" placeholder="在「' + _e(line["zh"]) + '」里查企业、型号、K 号或技术词" aria-label="检索">'
        '<button type="submit">检索</button></form>'
        '</div>'
        '<div class="showcase-section-kicker">代表 FDA 产品码（已对照 product_code_class 核验）</div>'
        '<div class="dir-grid">' + codes + '</div>'
        + spec_block +
        '<div class="showcase-section-kicker">继续研究</div>'
        '<div class="dir-note">'
        '<a href="/search?q=' + _e(line["zh"]) + '">统一检索「' + _e(line["zh"]) + '」</a> · '
        '<a href="/answer?q=' + _e(line["en"]) + '">四条线一起查</a> · '
        '<a href="/company?q=">查看企业档案</a> · '
        '<a href="/daily">每日情报</a> · '
        '<a href="/directory">← 全部产品线与品类</a>'
        '</div>'
        '<p class="small muted">产品线是本页维护的中文导航分类，不是 FDA 官方分类；每个代表产品码都来自 FDA 产品分类库，点开即可核对。</p>'
    )
