"""Chinese names for the manufacturers a reader is most likely to type, and what to search instead.

The defect this fixes
--------------------
Measured in the browser: `/device?query=美敦力` and `/company?q=美敦力` both answer "没有找到「美敦力」
… 这个标识不在设备注册表里". The register stores manufacturers' English legal names as filed with the
FDA, so a Chinese name cannot match - but the page said the *identifier* was not in the register, which
reads as "this product has never heard of Medtronic". For a Chinese-speaking medical-device engineer
that is the most likely first action and it was a dead end with a misleading reason.

What this table is, and is not
------------------------------
It is a convenience: a handful of well-known companies' Chinese names next to the English name their
FDA filings use. It is **not** register data, it is not complete, and it is not a translation service.
The page says so where it is used. Anything not in the table still gets the honest advice - the
register is in English - rather than a guess.
"""

from __future__ import annotations

import re

from typing import Any

#: (Chinese name, what to search, the English name a reader will recognise)
ALIASES: tuple[tuple[str, str, str], ...] = (
    ("美敦力", "Medtronic", "Medtronic"),
    ("捷迈", "Zimmer", "Zimmer Biomet"),
    ("邦美", "Biomet", "Zimmer Biomet"),
    ("史赛克", "Stryker", "Stryker"),
    ("强生", "Johnson", "Johnson & Johnson"),
    ("德普伊", "DePuy", "DePuy Synthes"),
    ("辛迪思", "Synthes", "DePuy Synthes"),
    ("施乐辉", "Smith & Nephew", "Smith & Nephew"),
    ("百特", "Baxter", "Baxter"),
    ("贝朗", "B. Braun", "B. Braun"),
    ("费森尤斯", "Fresenius", "Fresenius"),
    ("飞利浦", "Philips", "Philips"),
    ("西门子", "Siemens", "Siemens Healthineers"),
    ("通用电气", "GE Healthcare", "GE HealthCare"),
    ("雅培", "Abbott", "Abbott"),
    ("波士顿科学", "Boston Scientific", "Boston Scientific"),
    ("碧迪", "Becton", "Becton Dickinson"),
    ("柯惠", "Covidien", "Covidien"),
    # 第 329 轮：这家公司在中文里至少有三个常用叫法，而表里只有「强生」。
    # 实测 `/search?q=爱惜康` → 没有找到，而 `/search?q=Ethicon` → 命中，说明缺的是词不是数据。
    ("爱惜康", "Ethicon", "Ethicon"),
    ("强生医疗科技", "Johnson", "Johnson & Johnson MedTech"),
    # 柯惠的前身与它的能量平台品牌：老资料、老型号、老论文都用这两个名字。
    ("泰科医疗", "Tyco", "Covidien"),
    ("威力", "Valleylab", "Covidien"),
    ("泰尔茂", "Terumo", "Terumo"),
    ("欧姆龙", "Omron", "Omron"),
    ("迈瑞", "Mindray", "Mindray"),
    ("威高", "Weigao", "Weigao"),
    ("乐普", "Lepu", "Lepu Medical"),
    ("微创", "MicroPort", "MicroPort"),
    ("联影", "United Imaging", "United Imaging"),
)


def has_cjk(text: str) -> bool:
    """True when the query contains CJK characters, i.e. it cannot be an FDA legal name."""
    return any("\u4e00" <= ch <= "\u9fff" or "\u3400" <= ch <= "\u4dbf" for ch in str(text or ""))


def lookup(text: str) -> list[dict[str, Any]]:
    """Company aliases in the query, longest Chinese match first.

    The classic ALIASES table is merged with entity_registry (Chinese short/full/former
    names, English aliases, pinyin and near-miss spellings). Every hit carries the match
    reason so the page can say why it answered with that company.
    """
    query = str(text or "")
    hits: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for chinese, search_as, english in ALIASES:
        if chinese and chinese in query:
            key = (chinese, search_as)
            if key in seen:
                continue
            seen.add(key)
            hits.append({"chinese": chinese, "search_as": search_as, "english": english,
                         "length": len(chinese), "matched_by": "中文名包含匹配"})
    try:
        from .entity_registry import match_company
        for item in match_company(query):
            key = (str(item.get("chinese") or ""), str(item.get("search_as") or ""))
            if key in seen:
                continue
            seen.add(key)
            hits.append(item)
    except Exception:  # noqa: BLE001 - the classic table must keep working without the registry
        pass
    return sorted(hits, key=lambda item: (-int(item.get("score") or 0), -int(item.get("length") or 0)))


def company_registered(store: Any, term: str) -> bool:
    """Does the UDI register hold at least one company whose legal name contains `term`?

    Used by the search router after an alias resolves: Comen, Dräger and many subsidiaries
    are registered under a single legal name, so `_company_shaped` (which needs a family of
    two prefix hits) sent them to a device page even though the company dossier existed.
    """
    text = str(term or "").strip()
    if not text:
        return False
    try:
        row = store.conn.execute(
            "SELECT 1 FROM udi_company WHERE company_name LIKE ? COLLATE NOCASE LIMIT 1",
            (f"%{text}%",)).fetchone()
    except Exception:  # noqa: BLE001 - no register, no claim
        return False
    return row is not None


#: Chinese names for the twenty-one medical specialties FDA classifies devices into. The English
#: side is the value stored in product_code_class, so a link built from it lands on a real page.
SPECIALTY_ALIASES: tuple[tuple[str, str], ...] = (
    ("骨科", "Orthopedic"),
    ("牙科", "Dental"),
    ("口腔", "Dental"),
    ("心血管", "Cardiovascular"),
    ("眼科", "Ophthalmic"),
    ("神经", "Neurology"),
    ("麻醉", "Anesthesiology"),
    ("耳鼻喉", "Ear, Nose, Throat"),
    ("放射", "Radiology"),
    ("影像", "Radiology"),
    ("妇产", "Obstetrics/Gynecology"),
    ("消化", "Gastroenterology, Urology"),
    ("泌尿", "Gastroenterology, Urology"),
    ("普外", "General, Plastic Surgery"),
    ("整形", "General, Plastic Surgery"),
    ("综合医院", "General Hospital"),
    ("血液", "Hematology"),
    ("免疫", "Immunology"),
    ("微生物", "Microbiology"),
    ("临床化学", "Clinical Chemistry"),
    ("病理", "Pathology"),
    ("毒理", "Clinical Toxicology"),
    ("康复", "Physical Medicine"),
    ("物理医学", "Physical Medicine"),
    ("遗传", "Medical Genetics"),
)


#: Chinese **category** words -> the English keyword the register and the literature actually use.
#:
#: Round 193. The company table above handles names; a reader typing 「起搏器」 is asking about a kind of device, and no lane can match Chinese
#: text against an English corpus - measured, `/device?query=起搏器` finds nothing and says "the register is in English", which is true and
#: useless. Translating the word and searching the English term works: measured on the four-lane page, pacemaker 14 hits, stent 298,
#: ventilator 104, surgical robot 113, dental implant 89.
#:
#: This is a **hand-written table of 26 entries**, not a lexicon. It covers the words I could verify; anything outside it still gets the honest
#: "the register is in English" page, and the page that uses this table says how many entries it has, so nobody mistakes coverage for
#: completeness.
CATEGORY_ALIASES: tuple[tuple[str, str], ...] = (
    # 2026-12-14：读者最可能输入的说法。纯数据追加——不改最长匹配规则，也不新增英文关键词。
    # 触发它的是一次真实反馈：「我直接在里面搜，完全搜不到任何东西」。
    ("血糖仪", "glucose meter"),
    ("连续血糖", "continuous glucose monitoring"),
    ("体温计", "thermometer"),
    ("雾化器", "nebulizer"),
    ("输液器", "infusion set"),
    ("磁共振", "magnetic resonance"),
    ("核磁", "magnetic resonance"),
    ("超声", "ultrasound"),
    ("心电图", "ecg"),
    ("起搏器", "pacemaker"),
    ("除颤器", "defibrillator"),
    ("心脏支架", "stent"),
    ("支架", "stent"),
    ("心脏瓣膜", "heart valve"),
    ("导管", "catheter"),
    ("球囊", "balloon"),
    ("人工关节", "joint replacement"),
    ("脊柱融合", "spinal fusion"),
    ("骨科植入物", "orthopedic implant"),
    ("螺钉", "bone screw"),
    ("牙科种植", "dental implant"),
    ("种植体", "implant"),
    ("血糖监测", "glucose monitoring"),
    ("胰岛素泵", "insulin pump"),
    ("输液泵", "infusion pump"),
    ("呼吸机", "ventilator"),
    ("麻醉机", "anesthesia machine"),
    ("透析", "dialysis"),
    ("内窥镜", "endoscope"),
    ("腹腔镜", "laparoscope"),
    ("手术机器人", "surgical robot"),
    ("缝合线", "suture"),
    ("助听器", "hearing aid"),
    ("隐形眼镜", "contact lens"),
    ("血压计", "blood pressure monitor"),
    # 第 327 轮（创始人反馈「中文搜不到产品类目」）。实测：品类别名表覆盖起搏器/支架/导管，
    # 但整个外科能量与吻合领域 **一条都没有**——所以「超声刀」「吻合器」不是被理解错了，
    # 而是压根没进索引。下面这些词都必须能落到 FDA 产品码上（见 CATEGORY_PRODUCT_CODES）。
    ("超声刀", "ultrasonic surgical device"),
    ("超声外科器械", "ultrasonic surgical device"),
    ("超声切割", "ultrasonic surgical device"),
    ("超声凝闭", "ultrasonic surgical device"),
    ("吻合器", "surgical stapler"),
    ("外科吻合器", "surgical stapler"),
    ("切割吻合器", "linear cutter stapler"),
    ("管型吻合器", "circular stapler"),
    ("圆形吻合器", "circular stapler"),
    ("血管闭合器", "vessel sealing device"),
    # 「切割闭合器」「闭合切割器」是同一种器械的两种中文写法（LigaSure 这一类），
    # 前者在实测里仍然是「没有找到」。最长匹配会保证它不被「闭合器」截短。
    ("切割闭合器", "vessel sealing device"),
    ("闭合切割器", "vessel sealing device"),
    ("直线切割吻合器", "linear cutter stapler"),
    ("血管闭合", "vessel sealing device"),
    ("电外科", "electrosurgical device"),
    ("双极电凝", "bipolar electrosurgical device"),
    ("钉仓", "stapler reload"),
    ("钉匣", "stapler reload"),
    ("吻合钉", "surgical staple"),
)


def lookup_category(text: str) -> list[dict[str, str]]:
    """Category words whose Chinese form appears in the query, longest first.

    Same rule as `lookup`: a longer match wins, so 「心脏支架」 is not answered as 「支架」. Returns at most three.
    """
    from . import quiet

    try:
        wanted = " ".join(str(text or "").split())
    except Exception as error:  # noqa: BLE001 - an unreadable query is no match
        quiet.note("lookup_category@aliases", error)
        return []
    if not wanted:
        return []
    hits: list[dict[str, str]] = []
    seen: set[str] = set()
    for chinese, english in sorted(CATEGORY_ALIASES, key=lambda pair: -len(pair[0])):
        if chinese in wanted and english not in seen:
            # 「心脏支架」 contains 「支架」, so both rows match one query - measured, the first version returned `['stent', 'stent']`.
            seen.add(english)
            hits.append({"chinese": chinese, "english": english})
            if len(hits) >= 3:
                break
    return hits


def lookup_specialty(text: str) -> list[dict[str, str]]:
    """Specialties whose Chinese name appears in the query, longest match first."""
    query = str(text or "")
    hits = [{"chinese": chinese, "specialty": specialty}
            for chinese, specialty in SPECIALTY_ALIASES
            if chinese and chinese in query]
    return sorted(hits, key=lambda item: -len(item["chinese"]))



#: 品类 → FDA 产品码。**这是「搜品类」缺失的那一级**：品类词必须落到一个可查询的键上，
#: 而 MedRadar 的器械就是按产品码组织的（LFL 超声外科器械、GEI 电外科、GDW 可植入钉、GAG 外科吻合器）。
#: 多个码按「用户最可能想看的那一个」排在前面：吻合器先给器械（GAG），钉仓/吻合钉才给可植入钉（GDW）。
#: 每个码都用 FDA 列名页核过（见 E01/E05/E06/E07）。
CATEGORY_PRODUCT_CODES: tuple[tuple[str, str, tuple[str, ...], tuple[str, ...]], ...] = (
    # (canonical, 中文标签, 产品码, 英文关键词)
    ("ultrasonic surgical device", "超声外科器械", ("LFL",), ("ultrasonic", "harmonic", "sonicision")),
    ("surgical stapler", "吻合器", ("GAG", "GDW"), ("stapler", "stapling", "echelon", "endo gia", "tri-staple")),
    ("linear cutter stapler", "切割吻合器", ("GAG", "GDW"), ("linear cutter", "linear stapler")),
    ("circular stapler", "管型/圆形吻合器", ("GAG", "GDW"),
     ("circular stapler", "circular", "signia", "echelon circular")),
    ("vessel sealing device", "血管闭合", ("GEI",), ("vessel sealing", "ligasure", "sealer", "divider")),
    ("electrosurgical device", "电外科", ("GEI",), ("electrosurgical", "electrosurgery", "force triad")),
    ("bipolar electrosurgical device", "双极电凝", ("GEI",), ("bipolar", "advanced bipolar")),
    ("stapler reload", "钉仓/钉匣", ("GDW",), ("reload", "reloads", "cartridge")),
    ("surgical staple", "吻合钉", ("GDW",), ("staple", "staples")),
    # 第 346 轮（创始人指令 CONVERGENCE-001 §五.B）：品类查询要回答「这一类」，不是碰巧命中一台器械。
    # 实测 2026-12-14：/search?q=起搏器 → /answer?q=pacemaker（当成术语），
    # /device?q=起搏器 → 「External Pacemaker Analyzer」（一台**分析仪**，不是起搏器），
    # /device?q=呼吸机 → 「Ventilator Tubing」（**管路配件**，不是呼吸机）。
    # 产品码来自 product_code_class（reference_slim.db）：起搏器 DXY 植入式脉冲发生器、
    # DTE/JOQ 体外脉冲发生器、DRO 经皮起搏、DTB 电极；呼吸机 CBK/MNS/MNT/BZD/BTL/BTM/LSZ；
    # 血糖监测 NBW（OTC 血糖检测系统）、MDS（植入式葡萄糖传感器）。
    # 顺序即主码在前（读者最可能想看的那一个）。
    ("ventilator", "呼吸机", ("CBK", "MNS", "MNT", "BZD", "BTL", "BTM", "LSZ"),
     ("ventilator", "ventilators", "respirator")),
    ("pacemaker", "起搏器", ("DXY", "DTE", "JOQ", "DRO", "DTB"),
     ("pacemaker", "pulse generator")),
    ("glucose meter", "血糖仪", ("NBW", "MDS"),
     ("glucose meter", "glucometer", "blood glucose")),
)


#: 工程术语：中 → 英。**这不是品类表**——品类落到产品码（MISONIX 的 SonaStar 属于 LFL），
#: 术语落到 `/answer` 的四条线（器械名/试验标题/论文标题/专利申请人）。混用会把「钉高」当成产品类目。
#: 每条都对应真实存在的检索列，不做「看起来像术语」的扩充。
TECHNICAL_TERMS: tuple[tuple[str, str], ...] = (
    ("爆破压", "burst pressure"),
    ("热扩散", "thermal spread"),
    ("侧向热扩散", "lateral thermal spread"),
    ("钉高", "staple height"),
    ("组织厚度", "tissue thickness"),
    ("换能器", "transducer"),
    ("波导", "waveguide"),
    ("空化", "cavitation"),
    ("吻合口漏", "anastomotic leak"),
    ("自适应击发", "adaptive firing"),
    ("疲劳寿命", "fatigue life"),
    ("频率跟踪", "frequency tracking"),
    ("阻抗匹配", "impedance matching"),
)


def lookup_technical(text: str) -> list[dict[str, str]]:
    """Chinese engineering terms in `text` → the English phrase the four-lane search can look for.

    最长优先，最多两条：一个查询里出现两个术语时，别把整句话都翻译掉。
    """
    from . import quiet

    try:
        wanted = " ".join(str(text or "").split())
    except Exception as error:  # noqa: BLE001 - an unreadable query is no match
        quiet.note("lookup_technical@aliases", error)
        return []
    if not wanted:
        return []
    hits = [{"chinese": chinese, "english": english}
            for chinese, english in sorted(TECHNICAL_TERMS, key=lambda pair: -len(pair[0]))
            if chinese in wanted]
    if hits:
        return hits[:2]
    # 英文侧也要认：读者可能直接敲 `staple height` / `burst pressure`。不认的话，
    # 「staple height」里的 `staple` 会被品类表吃掉，落到产品码页——一个术语被当成了类目。
    lowered = wanted.lower()
    for chinese, english in sorted(TECHNICAL_TERMS, key=lambda pair: -len(pair[1])):
        if re.search(rf"(?<![a-z]){re.escape(english)}(?![a-z])", lowered):
            hits.append({"chinese": chinese, "english": english})
            if len(hits) >= 2:
                break
    return hits


def lookup_product_codes(text: str) -> list[dict[str, object]]:
    """Category words in `text` → the FDA product codes that answer them.

    中文走 `CATEGORY_ALIASES` 的别名（最长优先，「切割吻合器」不会被当成「吻合器」）；
    英文走每个品类自带的关键词表（`ultrasonic`、`stapler`、`ligasure`…）——
    实测第一版只匹配整串 canonical，导致英文品类词仍然搜不到，等于没修。
    结果按产品码去重：一个品类下匹配到两条中文词时，读者只需要一个入口。
    """
    from . import quiet

    try:
        wanted = " ".join(str(text or "").split())
    except Exception as error:  # noqa: BLE001 - an unreadable query is no match
        quiet.note("lookup_product_codes@aliases", error)
        return []
    if not wanted:
        return []

    wanted_lower = wanted.lower()
    hits: list[dict[str, object]] = []
    seen_codes: set[tuple[str, ...]] = set()

    def _add(chinese: str, canonical: str, label: str, codes: tuple[str, ...]) -> None:
        key = tuple(codes)
        # 已经被更宽的品类覆盖的码不再单列：搜 stapler 时「吻合器 GAG+GDW」之后
        # 再来一条「吻合钉 GDW」是同一个入口，只会让结果看起来杂乱。
        if key in seen_codes or any(set(key) <= set(existing) for existing in seen_codes):
            return
        seen_codes.add(key)
        hits.append({"chinese": chinese, "english": canonical, "label": label, "codes": list(codes)})

    # 1) 中文别名（最长优先）
    for chinese, english in sorted(CATEGORY_ALIASES, key=lambda pair: -len(pair[0])):
        if not chinese or chinese not in wanted or len(hits) >= 3:
            continue
        for canonical, label, codes, _terms in CATEGORY_PRODUCT_CODES:
            if english == canonical:
                _add(chinese, canonical, label, codes)
                break

    # 2) 英文关键词（用户直接敲 ultrasonic / stapler / ligasure 也要能到同一处）
    for canonical, label, codes, terms in CATEGORY_PRODUCT_CODES:
        if len(hits) >= 3:
            break
        if any(re.search(rf"(?<![a-z]){re.escape(term)}(?![a-z])", wanted_lower) for term in terms):
            _add("", canonical, label, codes)

    return hits


__all__ = ["ALIASES", "CATEGORY_ALIASES", "CATEGORY_PRODUCT_CODES", "SPECIALTY_ALIASES",
           "TECHNICAL_TERMS", "has_cjk", "lookup", "lookup_category", "lookup_product_codes",
           "lookup_specialty", "lookup_technical"]
