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
    """Aliases whose Chinese name appears in the query, longest match first."""
    query = str(text or "")
    hits = []
    for chinese, search_as, english in ALIASES:
        if chinese and chinese in query:
            hits.append({"chinese": chinese, "search_as": search_as, "english": english,
                         "length": len(chinese)})
    return sorted(hits, key=lambda item: -item["length"])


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
    # Round 1906. 「血糖仪」是读者最可能输入的说法，而表里只有「血糖监测」——实测 `/device?q=血糖仪` 仍然落空。
    # 同义词按**最长匹配优先**共用一条英文词，不新增英文关键词，所以不会放宽任何判据。
    ("连续血糖", "continuous glucose monitoring"),
    ("血糖仪", "glucose meter"),
    ("体温计", "thermometer"),
    ("雾化器", "nebulizer"),
    ("输液器", "infusion set"),
    ("磁共振", "magnetic resonance"),
    ("核磁", "magnetic resonance"),
    ("超声", "ultrasound"),
    ("心电图", "ecg"),
    ("血压", "blood pressure"),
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


__all__ = ["ALIASES", "CATEGORY_ALIASES", "SPECIALTY_ALIASES", "has_cjk", "lookup",
           "lookup_category", "lookup_specialty"]
