"""Unified company/product entity registry for MedRadar search.

One data file instead of per-page translations: /search, /company, /compare, /device,
/discover, /answer and the daily personalization catalog all resolve names through here.

Each company record carries:
  id        stable slug (matches my_radar company ids where one exists)
  zh        Chinese names a reader may type (brand, short, full, former)
  en        English names / aliases (brand, legal name, subsidiary)
  search_as the term the UDI register company query resolves (English, distinctive)
  pinyin    lower-case pinyin without tone marks, no spaces
  sector    Chinese product-line label
  group     optional groups.GROUPS key when the company belongs to a registered group

The register is data, not an inference engine: a hit says which alias matched so the
page can state the reason. A miss stays a miss.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Any

COMPANY_ENTITIES: tuple[dict[str, Any], ...] = (
    {"id": "mindray", "zh": ("迈瑞", "迈瑞医疗", "深圳迈瑞"), "en": ("Mindray", "Mindray Bio-Medical", "Shenzhen Mindray"), "search_as": "Mindray", "pinyin": ("mairui", "mairuiyiliao"), "sector": "患者监护"},
    {"id": "philips", "zh": ("飞利浦", "皇家飞利浦", "飞利浦医疗"), "en": ("Philips", "Royal Philips", "Philips Medical"), "search_as": "Philips", "pinyin": ("feilipu", "feilipuyiliao"), "sector": "影像/超声"},
    {"id": "medtronic", "zh": ("美敦力",), "en": ("Medtronic",), "search_as": "Medtronic", "pinyin": ("meidunli",), "sector": "心血管介入"},
    {"id": "boston_scientific", "zh": ("波士顿科学", "波科"), "en": ("Boston Scientific", "BSC"), "search_as": "Boston Scientific", "pinyin": ("boshidunkexue", "boke"), "sector": "心血管介入"},
    {"id": "johnson", "zh": ("强生", "强生医疗", "强生医疗科技", "强生公司"), "en": ("Johnson", "Johnson & Johnson", "J&J"), "search_as": "Johnson", "pinyin": ("qiangsheng",), "sector": "外科设备与耗材"},
    {"id": "ethicon", "zh": ("爱惜康",), "en": ("Ethicon",), "search_as": "Ethicon", "pinyin": ("aixikang",), "sector": "外科设备与耗材"},
    {"id": "abbott", "zh": ("雅培", "雅培医疗"), "en": ("Abbott", "Abbott Laboratories"), "search_as": "Abbott", "pinyin": ("yapei",), "sector": "心血管介入"},
    {"id": "stryker", "zh": ("史赛克",), "en": ("Stryker",), "search_as": "Stryker", "pinyin": ("shisaike",), "sector": "外科设备与耗材"},
    {"id": "zimmer", "zh": ("捷迈", "捷迈邦美", "邦美"), "en": ("Zimmer", "Zimmer Biomet", "Biomet"), "search_as": "Zimmer", "pinyin": ("jiemai", "jiemaibangmei", "bangmei"), "sector": "外科设备与耗材"},
    {"id": "smith_nephew", "zh": ("施乐辉",), "en": ("Smith & Nephew",), "search_as": "Smith & Nephew", "pinyin": ("shilehui",), "sector": "外科设备与耗材"},
    {"id": "bd", "zh": ("碧迪", "碧迪医疗", "巴德"), "en": ("Becton", "Becton Dickinson", "BD"), "search_as": "Becton", "pinyin": ("bidi",), "sector": "外科设备与耗材"},
    {"id": "baxter", "zh": ("百特", "百特医疗"), "en": ("Baxter",), "search_as": "Baxter", "pinyin": ("baite",), "sector": "急救与生命支持"},
    {"id": "fresenius", "zh": ("费森尤斯", "费森尤斯医疗"), "en": ("Fresenius", "Fresenius Medical Care"), "search_as": "Fresenius", "pinyin": ("feisenyousi",), "sector": "体外诊断"},
    {"id": "braun", "zh": ("贝朗", "贝朗医疗"), "en": ("B. Braun", "B Braun"), "search_as": "B. Braun", "pinyin": ("beilang",), "sector": "外科设备与耗材"},
    {"id": "covidien", "zh": ("柯惠", "柯惠医疗", "泰科医疗", "威力"), "en": ("Covidien", "Tyco", "Valleylab"), "search_as": "Covidien", "pinyin": ("kehui", "taike", "weili"), "sector": "外科设备与耗材"},
    {"id": "terumo", "zh": ("泰尔茂",), "en": ("Terumo",), "search_as": "Terumo", "pinyin": ("taiermao",), "sector": "心血管介入"},
    {"id": "nihon_kohden", "zh": ("日本光电",), "en": ("Nihon Kohden",), "search_as": "Nihon Kohden", "pinyin": ("ribenguangdian",), "sector": "患者监护"},
    {"id": "masimo", "zh": ("迈心诺", "马斯莫"), "en": ("Masimo",), "search_as": "Masimo", "pinyin": ("maixinnuo", "masimo"), "sector": "患者监护"},
    {"id": "omron", "zh": ("欧姆龙",), "en": ("Omron",), "search_as": "Omron", "pinyin": ("oumulong",), "sector": "患者监护"},
    {"id": "edwards", "zh": ("爱德华", "爱德华生命科学"), "en": ("Edwards", "Edwards Lifesciences"), "search_as": "Edwards", "pinyin": ("aidehua",), "sector": "心血管介入"},
    {"id": "dexter", "zh": ("德康", "德康医疗"), "en": ("Dexcom",), "search_as": "Dexcom", "pinyin": ("dekang",), "sector": "患者监护"},
    {"id": "comen", "zh": ("科曼", "科曼医疗", "深圳科曼", "深圳科曼医疗"), "en": ("COMEN", "Comen Medical", "Shenzhen Comen", "Shenzhen Comen Medical Instruments"), "search_as": "Comen", "pinyin": ("keman",), "sector": "患者监护"},
    {"id": "draeger", "zh": ("德尔格", "德尔格医疗", "德尔格医疗设备"), "en": ("Dräger", "Draeger", "Drägerwerk", "Draegerwerk", "Drager Medical"), "search_as": "Dräger", "pinyin": ("deerge", "dege"), "sector": "呼吸与麻醉"},
    {"id": "ge_healthcare", "zh": ("GE医疗", "GE 医疗", "通用电气医疗", "通用医疗"), "en": ("GE HealthCare", "GE Healthcare", "GE Medical Systems"), "search_as": "GE HealthCare", "pinyin": ("geyiliao", "tongyongdianqiyiliao"), "sector": "影像/超声", "group": "GE 医疗"},
    {"id": "siemens_healthineers", "zh": ("西门子医疗", "西门子"), "en": ("Siemens Healthineers", "Siemens Medical Solutions"), "search_as": "Siemens Healthineers", "pinyin": ("ximenziyiliao", "ximenzi"), "sector": "影像/超声", "group": "西门子医疗"},
    {"id": "united_imaging", "zh": ("联影", "联影医疗", "上海联影"), "en": ("United Imaging", "United Imaging Healthcare"), "search_as": "United Imaging", "pinyin": ("lianying", "lianyingyiliao"), "sector": "影像/超声"},
    {"id": "microport", "zh": ("微创", "微创医疗", "微创医疗器械"), "en": ("MicroPort", "MicroPort Scientific"), "search_as": "MicroPort", "pinyin": ("weichuang",), "sector": "心血管介入"},
    {"id": "lepu", "zh": ("乐普", "乐普医疗"), "en": ("Lepu", "Lepu Medical"), "search_as": "Lepu", "pinyin": ("lepu",), "sector": "心血管介入"},
    {"id": "weigao", "zh": ("威高", "威高医疗", "威高集团"), "en": ("Weigao", "Shandong Weigao"), "search_as": "Weigao", "pinyin": ("weigao",), "sector": "外科设备与耗材"},
    {"id": "yuwell", "zh": ("鱼跃", "鱼跃医疗"), "en": ("Yuwell", "Jiangsu Yuyue"), "search_as": "Yuwell", "pinyin": ("yuyue",), "sector": "急救与生命支持"},
    {"id": "sinocare", "zh": ("三诺", "三诺生物"), "en": ("Sinocare",), "search_as": "Sinocare", "pinyin": ("sannuo",), "sector": "体外诊断"},
    {"id": "sonoscape", "zh": ("开立", "开立医疗", "深圳开立"), "en": ("SonoScape", "SonoScape Medical"), "search_as": "SonoScape", "pinyin": ("kaili",), "sector": "超声与影像"},
    {"id": "edan", "zh": ("理邦", "理邦仪器"), "en": ("Edan", "Edan Instruments"), "search_as": "Edan Instruments", "pinyin": ("libang",), "sector": "患者监护"},
    {"id": "maccura", "zh": ("迈克生物", "迈克"), "en": ("Maccura",), "search_as": "Maccura", "pinyin": ("maike", "maikeshengwu"), "sector": "体外诊断"},
    {"id": "autobio", "zh": ("安图", "安图生物"), "en": ("Autobio",), "search_as": "Autobio", "pinyin": ("antu",), "sector": "体外诊断"},
    {"id": "snibe", "zh": ("新产业", "新产业生物", "深圳新产业"), "en": ("Snibe", "Snibe Diagnostic"), "search_as": "Snibe", "pinyin": ("xinchanye",), "sector": "体外诊断"},
    {"id": "bgi", "zh": ("华大", "华大基因", "华大智造"), "en": ("BGI", "MGI"), "search_as": "BGI", "pinyin": ("huada", "huadajiyin"), "sector": "体外诊断"},
    {"id": "dirui", "zh": ("迪瑞", "迪瑞医疗"), "en": ("Dirui",), "search_as": "Dirui", "pinyin": ("dirui",), "sector": "体外诊断"},
    {"id": "wondfo", "zh": ("万孚", "万孚生物"), "en": ("Wondfo",), "search_as": "Wondfo", "pinyin": ("wanfu",), "sector": "体外诊断"},
    {"id": "intco", "zh": ("英科", "英科医疗"), "en": ("Intco", "Intco Medical"), "search_as": "Intco", "pinyin": ("yingke",), "sector": "外科设备与耗材"},
    {"id": "double_medical", "zh": ("大博医疗", "大博"), "en": ("Double Medical",), "search_as": "Double Medical", "pinyin": ("dabo", "daboyiliao"), "sector": "外科设备与耗材"},
    {"id": "micro_tech", "zh": ("南微医学", "南微"), "en": ("Micro-Tech", "Micro-Tech Nanjing"), "search_as": "Micro-Tech", "pinyin": ("nanweiyixue", "nanwei"), "sector": "外科设备与耗材"},
    {"id": "chison", "zh": ("祥生", "祥生医疗"), "en": ("Chison", "Chison Medical"), "search_as": "Chison", "pinyin": ("xiangsheng",), "sector": "超声与影像"},
    {"id": "neusoft", "zh": ("东软", "东软医疗", "东软医疗系统"), "en": ("Neusoft", "Neusoft Medical"), "search_as": "Neusoft Medical", "pinyin": ("dongruan",), "sector": "超声与影像"},
    {"id": "lifetech", "zh": ("先健", "先健科技"), "en": ("Lifetech", "Lifetech Scientific"), "search_as": "Lifetech", "pinyin": ("xianjian",), "sector": "心血管介入"},
    {"id": "venus_medtech", "zh": ("启明医疗", "启明"), "en": ("Venus Medtech",), "search_as": "Venus Medtech", "pinyin": ("qiming", "qimingyiliao"), "sector": "心血管介入"},
    {"id": "peijia", "zh": ("沛嘉医疗", "沛嘉"), "en": ("Peijia Medical", "Peijia"), "search_as": "Peijia", "pinyin": ("peijia",), "sector": "心血管介入"},
    {"id": "zylox", "zh": ("归创通桥", "归创"), "en": ("Zylox-Tonbridge", "Zylox"), "search_as": "Zylox", "pinyin": ("guichuangtongqiao", "guichuang"), "sector": "心血管介入"},
    {"id": "biolight", "zh": ("宝莱特", "宝莱特医疗"), "en": ("Biolight", "Guangdong Biolight"), "search_as": "Biolight", "pinyin": ("baolaite",), "sector": "患者监护"},
    {"id": "olympus", "zh": ("奥林巴斯",), "en": ("Olympus", "Olympus Medical"), "search_as": "Olympus", "pinyin": ("aolinbasi",), "sector": "外科设备与耗材"},
    {"id": "fujifilm", "zh": ("富士胶片", "富士", "富士能"), "en": ("Fujifilm",), "search_as": "Fujifilm", "pinyin": ("fushijiaopian", "fushi"), "sector": "超声与影像"},
    {"id": "pentax", "zh": ("宾得", "宾得医疗"), "en": ("Pentax", "Pentax Medical"), "search_as": "Pentax", "pinyin": ("binde",), "sector": "外科设备与耗材"},
    {"id": "hologic", "zh": ("豪洛捷",), "en": ("Hologic",), "search_as": "Hologic", "pinyin": ("haoluojie",), "sector": "超声与影像"},
    {"id": "beckman", "zh": ("贝克曼", "贝克曼库尔特"), "en": ("Beckman", "Beckman Coulter"), "search_as": "Beckman", "pinyin": ("beikeman",), "sector": "体外诊断"},
    {"id": "roche", "zh": ("罗氏", "罗氏诊断"), "en": ("Roche", "Roche Diagnostics"), "search_as": "Roche", "pinyin": ("luoshi",), "sector": "体外诊断"},
    {"id": "sysmex", "zh": ("希森美康",), "en": ("Sysmex",), "search_as": "Sysmex", "pinyin": ("xisenmeikang",), "sector": "体外诊断"},
    {"id": "biorad", "zh": ("伯乐", "伯乐生命医学"), "en": ("Bio-Rad", "Biorad"), "search_as": "Bio-Rad", "pinyin": ("bole",), "sector": "体外诊断"},
    {"id": "canon_medical", "zh": ("佳能医疗", "佳能"), "en": ("Canon Medical",), "search_as": "Canon Medical", "pinyin": ("jianengyiliao", "jianeng"), "sector": "影像/超声"},
    {"id": "elekta", "zh": ("医科达",), "en": ("Elekta",), "search_as": "Elekta", "pinyin": ("yikeda",), "sector": "影像/超声"},
    {"id": "varian", "zh": ("瓦里安", "瓦里安医疗"), "en": ("Varian",), "search_as": "Varian", "pinyin": ("walian",), "sector": "影像/超声"},
    {"id": "intuitive", "zh": ("直觉外科", "达芬奇", "达芬奇手术机器人"), "en": ("Intuitive", "Intuitive Surgical", "da Vinci"), "search_as": "Intuitive", "pinyin": ("zhijuewaike", "dafenqi"), "sector": "手术室设备"},
    {"id": "zeiss", "zh": ("蔡司", "卡尔蔡司"), "en": ("Carl Zeiss", "ZEISS"), "search_as": "Carl Zeiss", "pinyin": ("caisi", "kaercaisi"), "sector": "影像/超声"},
    {"id": "alcon", "zh": ("爱尔康",), "en": ("Alcon",), "search_as": "Alcon", "pinyin": ("aierkang",), "sector": "影像/超声"},
    {"id": "bausch", "zh": ("博士伦",), "en": ("Bausch", "Bausch & Lomb"), "search_as": "Bausch", "pinyin": ("boshilun",), "sector": "影像/超声"},
    {"id": "erbe", "zh": ("爱尔博",), "en": ("Erbe", "Erbe Elektromedizin"), "search_as": "Erbe Elektromedizin", "pinyin": ("aierbo",), "sector": "外科设备与耗材"},
    {"id": "cook", "zh": ("库克", "库克医疗"), "en": ("Cook Medical", "Cook Incorporated"), "search_as": "Cook", "pinyin": ("kuke",), "sector": "心血管介入"},
    {"id": "nmpa_others", "zh": ("奥林巴斯医疗",), "en": ("Olympus Medical",), "search_as": "Olympus", "pinyin": ("aolinbasimedical",), "sector": "外科设备与耗材", "hidden": True},
)

#: Product/model shortcuts into the curated flagship archives. The names are how people type them.
PRODUCT_ENTITIES: tuple[dict[str, Any], ...] = (
    {"id": "evita-v800", "names": ("evita v800", "evita 800", "德尔格 evita v800", "evita infinity v800"), "zh": "德尔格 Evita V800 重症监护呼吸机", "href": "/flagship/evita-v800"},
    {"id": "micra-av2", "names": ("micra av2", "micra av 2", "micra"), "zh": "美敦力 Micra AV2 无导线起搏器", "href": "/flagship/micra-av2"},
    {"id": "triclip-g4", "names": ("triclip g4", "triclip"), "zh": "雅培 TriClip G4 经导管三尖瓣缘对缘修复系统", "href": "/flagship/triclip-g4"},
    {"id": "evoque", "names": ("evoque", "edwards evoque"), "zh": "爱德华 EVOQUE 经导管三尖瓣置换系统", "href": "/flagship/evoque"},
    {"id": "voluson-signature-20", "names": ("voluson signature 20", "voluson signature", "voluson"), "zh": "GE HealthCare Voluson Signature 20 妇产超声系统", "href": "/flagship/voluson-signature-20"},
    {"id": "intellivue-mx850", "names": ("mx850", "intellivue mx850", "飞利浦 mx850"), "zh": "Philips IntelliVue MX850 床旁患者监护仪", "href": "/flagship/intellivue-mx850"},
    {"id": "hugo-ras", "names": ("hugo ras", "hugo", "美敦力 hugo"), "zh": "美敦力 Hugo RAS 机器人辅助手术系统", "href": "/flagship/hugo-ras"},
    {"id": "harmonic-1100", "names": ("harmonic 1100", "harmonic", "爱惜康 harmonic"), "zh": "Ethicon Harmonic 1100 超声刀", "href": "/flagship/harmonic-1100"},
    {"id": "masimo-root", "names": ("masimo root", "root monitor", "马斯莫 root"), "zh": "Masimo Root 患者监护平台", "href": "/flagship/masimo-root"},
)

_DROP = re.compile(r"[\s\-_/·,.，。()（）\[\]【】]+")


def fold(text: Any) -> str:
    """Lower-case, NFKC-normalised, separator-free form used for matching."""
    s = unicodedata.normalize("NFKC", str(text or "")).strip().lower()
    return _DROP.sub("", s)


def _visible(record: dict[str, Any]) -> bool:
    return not record.get("hidden")


def entities() -> tuple[dict[str, Any], ...]:
    return tuple(r for r in COMPANY_ENTITIES if _visible(r))


def match_company(text: str) -> list[dict[str, Any]]:
    """Resolve a typed query to company entities with a stated match reason.

    Order of evidence: exact Chinese alias, Chinese alias contained in the query,
    exact/contained English name, exact pinyin, then a one-edit-away pinyin or
    English spelling for queries of >= 4 latin letters.
    """
    raw = str(text or "").strip()
    folded = fold(raw)
    if not folded:
        return []
    hits: list[dict[str, Any]] = []
    seen: set[str] = set()

    def add(record: dict[str, Any], reason: str, matched: str, score: int) -> None:
        if record["id"] in seen:
            return
        seen.add(record["id"])
        hits.append({
            "entity_id": record["id"],
            "chinese": record["zh"][0],
            "english": record["en"][0],
            "search_as": record.get("search_as") or record["en"][0],
            "sector": record.get("sector") or "",
            "group": record.get("group") or "",
            "matched_by": reason,
            "matched_text": matched,
            "score": score,
            "length": len(record["zh"][0]),
        })

    for record in entities():
        for zh in record["zh"]:
            fz = fold(zh)
            if folded == fz:
                add(record, "中文名精确匹配", zh, 100)
            elif len(fz) >= 2 and fz in folded:
                add(record, "中文名包含匹配", zh, 80)
    for record in entities():
        for en in record["en"]:
            fe = fold(en)
            if folded == fe:
                add(record, "英文名精确匹配", en, 90)
            elif len(fe) >= 4 and fe in folded:
                add(record, "英文名包含匹配", en, 70)
    for record in entities():
        for py in record.get("pinyin") or ():
            if folded == py:
                add(record, "拼音匹配", py, 85)
    if not hits and folded.isascii() and len(folded) >= 4:
        for record in entities():
            names = [fold(x) for x in record["zh"] + record["en"]] + list(record.get("pinyin") or ())
            for name in names:
                if len(name) >= 4 and abs(len(name) - len(folded)) <= 1 and _edit_distance(folded, name) == 1:
                    add(record, "拼写近似匹配", name, 40)
                    break
    return sorted(hits, key=lambda h: -h["score"])


def _edit_distance(a: str, b: str) -> int:
    if a == b:
        return 0
    if abs(len(a) - len(b)) > 1:
        return 2
    # one insert/delete/substitute (Damerau-lite)
    if len(a) == len(b):
        return sum(1 for x, y in zip(a, b) if x != y)
    if len(a) > len(b):
        a, b = b, a
    i = j = diff = 0
    while i < len(a) and j < len(b):
        if a[i] == b[j]:
            i += 1
            j += 1
        else:
            diff += 1
            if diff > 1:
                return 2
            j += 1
    return 1 if diff + (len(b) - j) <= 1 else 2


def match_product(text: str) -> list[dict[str, Any]]:
    """Resolve a model name to a curated flagship product page."""
    folded = fold(text)
    if not folded:
        return []
    out: list[dict[str, Any]] = []
    for record in PRODUCT_ENTITIES:
        for name in record["names"]:
            if folded == fold(name) or (len(fold(name)) >= 4 and fold(name) in folded):
                out.append({"product_id": record["id"], "zh": record["zh"], "href": record["href"], "matched_by": "型号匹配", "matched_text": name})
                break
    return out


__all__ = ["COMPANY_ENTITIES", "PRODUCT_ENTITIES", "entities", "match_company", "match_product", "fold"]
