#!/usr/bin/env python3
"""Turn a dossier title into a harvest query that can actually match.

**为什么需要这一步。** 论文车道对 402 份档案几乎为空，而实测证明不是库里没有论文，是**查询形状不对**。
PMA 标题给的是「一个公司全称 + 一串品牌」，采集器却拿这两样拼成 `"品牌" AND "公司"`：

    实测 2026-12-11，europepmc：
      "Amplia" AND "Medtronic Cardiac Rhythm Disease Management"   hits = 0    <- 采集器当前的形状
      "Trilogy" AND "JenaValve"                                     hits = 132  <- 品牌首词 + 公司短名
      "Trilogy Transcatheter Heart Valve"                           hits = 16
      "Amplia MRI" AND "Medtronic"                                  hits = 13

两条结构性错误：品牌是**列表**（`A; B; C`），公司是**事业部全称**（`Medtronic Cardiac Rhythm Disease Management`）。
把列表整体当品牌、把事业部当公司，两个都必须精确命中才返回结果，于是**永远 0**。

这个工具只做字符串手术与查询推导，默认不联网：`--probe` 才会真的问 europepmc 并报命中数。

用法：
    python tools/ops/paper_query.py
    python tools/ops/paper_query.py --probe --limit 12
    python tools/ops/paper_query.py --json
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
import time

DEFAULT_RADAR = "/srv/medradar/data/radar/radar.db"

#: 两种标题，都必须认：
#:   "JenaValve Technology, Inc. 获 PMA 批准 P250024/S005：Trilogy Transcatheter Heart Valve System"
#:   "Blue Belt Technologies, Inc. 获 510(k) 清关 K263850：REAL INTELLIGENCE™ CORI™ XT"
#: 实测 2026-12-11：只认 PMA 时，510(k) 标题落到 `split("获")` 兜底，公司短名变成 "Boston"/"Brain"/"The"，
#: 于是 `"Ultimate" AND "Brain"` 命中 96,262 条——**一个数在对错的题目上**。
_TITLE = re.compile(
    r"^(?P<company>.+?)\s*获\s*(?:PMA\s*批准|510\(k\)\s*清关)\s*(?P<submission>\S+?)\s*(?:：\s*(?P<brands>.+))?$")

#: 公司名里不该进查询的部分：法律后缀、事业部描述。保留第一个有意义的词作为「短名」。
_COMPANY_STOPWORDS = re.compile(
    r"\b(inc|llc|ltd|plc|corp|corporation|company|gmbh|ag|sa|s\.a\.|b\.v\.|nv|co|limited)\b", re.IGNORECASE)

#: 事业部的典型分隔：`Medtronic Cardiac Rhythm Disease Management` 的主体是第一个词。
_DIVISION = re.compile(
    r"\b(cardiac|rhythm|disease|management|neuromodulation|vascular|medical|surgical|systems?|"
    r"technology|technologies|health|diagnostics?|laboratories|labs?|group|division|unit)\b", re.IGNORECASE)


def parse_title(title: str) -> dict:
    """Split a dossier title into a company short form and atomic brand names."""
    text = str(title or "").strip()
    match = _TITLE.match(text)
    if match:
        company = match.group("company").strip()
        raw_brands = (match.group("brands") or "").strip()
    else:
        company = text.split("获")[0].strip()
        raw_brands = text.split("：")[-1].strip() if "：" in text else ""
    brands: list[str] = []
    for chunk in re.split(r"[;；]", raw_brands):
        name = chunk.strip(" ，,。.")
        if name and name not in brands:
            brands.append(name)
    return {"company_full": company, "company_short": company_short(company), "brands": brands}


#: 这些词做公司名一定是解析失败（品牌词、冠词、地名片段），**不能**拿去 AND。实测反例：
#: `"Ultimate" AND "Brain"` 96,262 条、`"Immunoglobulin" AND "The"` 844,884 条——都命中了大量无关论文。
#: 这些词不能单独作为品牌身份（形容词、通用名）。
_WEAK_TOKENS = {"REAL", "NEW", "THE", "NEXT", "SMART", "ADVANCED", "PREMIUM", "TOTAL", "COMPLETE", "ULTIMATE"}

_NOT_A_COMPANY = {
    "the", "a", "an", "personal", "portable", "ultimate", "immunoglobulin",
}
# 注意：oston / shenzhen / oundation 曾经在名单里，用来挡 510(k) 解析失败留下的碎片。修好标题正则之后
# 那些碎片不再出现，而这三个词本身是**真实公司名的一部分**（Boston Scientific、Shenzhen ……），挡掉它们就是
# 把正确的结果拒之门外。


def company_short(company: str) -> str:
    """Leading words before a legal suffix or a division word, capped at three.

    `Medtronic Cardiac Rhythm Disease Management` -> `Medtronic`
    `JenaValve Technology, Inc.`                  -> `JenaValve`
    `Blue Belt Technologies, Inc.`                -> `Blue Belt`
    """
    words = [word for word in re.split(r"[\s,]+", str(company or "")) if word]
    kept: list[str] = []
    for word in words:
        bare = word.strip(".,")
        if _COMPANY_STOPWORDS.fullmatch(bare) or _DIVISION.fullmatch(bare):
            break
        kept.append(bare)
        if len(kept) == 3:
            break
    name = " ".join(kept).strip()
    # **解析失败要承认失败**：拿一个品牌词或冠词当地名去 AND，换回的是几十万条无关命中。
    # 逐词判，不判整串：The Personal Brain 整串不在名单里，但它永远不该是公司名。
    if len(name) < 3 or name.lower() in _NOT_A_COMPANY:
        return ""
    if any(word.lower() in _NOT_A_COMPANY for word in kept):
        return ""
    return name


def head(brand: str) -> str:
    """品牌首词：`Amplia MRI CRT-D` -> `Amplia`；`Trilogy Transcatheter Heart Valve System` -> `Trilogy`."""
    cleaned = re.sub(r"\([^)]*\)", " ", str(brand or ""))  # 型号括号不是名字
    words = [word for word in re.split(r"[\s,]+", cleaned) if word]
    if not words:
        return ""
    token = words[0].strip("™®©,.")
    # `REAL INTELLIGENCE CORI XT` 的首词是 `REAL`——一个形容词，不是身份。这种词单独 AND 只会带来噪声。
    if len(token) < 4 or token.upper() in _WEAK_TOKENS:
        return ""
    return token


#: 一份档案的论文检索属于哪一类。**这个分类的意义是给车道定上限**，不是给每份档案打分：
#: 只有 REACHABLE 类能靠「标题查询」拿到论文；DESCRIPTION 类需要另一条检索路径（或老实标 UNKNOWN）。
REACHABLE = "REACHABLE"      # 兼容旧名：品牌像名称 + 公司可解析（下面再切成 NAME / PACKAGING）
REACHABLE_NAME = "REACHABLE_NAME"            # 品牌是**产品名**：查询发得出去，且文献里可能真有论文
REACHABLE_PACKAGING = "REACHABLE_PACKAGING"  # 品牌是**包装/规格描述**：查询发得出去，但几乎不会有论文在标题里
TOO_BROAD = "TOO_BROAD"                      # 品牌词是通用词/厂商名：查询会把整个领域都捞回来，等于没检索
NAME_ONLY = "NAME_ONLY"      # 品牌像名称、公司解析不出 -> "整条品牌名"
DESCRIPTION = "DESCRIPTION"  # 品牌是器械描述，不是名字 -> 标题查询不可能命中
NO_BRAND = "NO_BRAND"        # 标题里没有品牌字段


#: 包装/规格语。实测 2026-12-11：`1 ml Enteral Feeding Syringe with ENFit Connector Low Dose (…)` 这种东西
#: 被当成品牌名发出去，europepmc 返回 0——不是文献里没有，是**它不是一个产品名**。
#: 这一刀的意义：把「查询发得出去」和「发出去有意义」分开，否则可达率会虚高。
_PACKAGING_MARKERS = re.compile(
    r"(\bwith\b|\bfor\b|\bper\b|\d\s*(ml|mg|mm|cm|fr|g|kg|cc|inch|in)\b|\d+\s*x\s*\d+|"
    r"\bsterile\b|\bsingle[- ]use\b|\bdisposable\b|\bpack(s)?\b|\bbox\b|\bcase\b|\bkit\b|"
    r"\bset\b|\btray\b|\b(sets|kits|trays|packs)\b|\bpowder[- ]free\b|\blow dose\b|"
    r"\badmin(istration)? sets?\b|\bsyringe\b|\bgloves?\b|\bdressing\b|\bswab\b|\bgauze\b|"
    r"\bneedle\b|\bconnector\b)",
    re.IGNORECASE)


#: 通用词。/ 厂商名。实测 2026-12-11 的过宽样本：`EDWARDS` AND `Edwards Lifesciences` → 19,538 条；
#: `Access` AND `Beckman Coulter` → 170,102 条；`K262000` 的 `Master` → 32,113 条。
#: 两个共同特征：**词是日常英文/行业通用词**，或者**品牌词就是公司名**（厂商名不是器械名）。
_GENERIC_TOKENS = {
    "ACCESS", "MASTER", "SYSTEM", "SYSTEMS", "ADVANCE", "ADVANCED", "FLEX", "PLUS", "EASY", "SMART",
    "PRECISION", "PRECISE", "PRO", "ELITE", "PRIME", "SELECT", "UNITY", "OMNI", "NOVA", "ALPHA", "BETA",
    "VISION", "VISTA", "PULSE", "FLOW", "LINK", "CONNECT", "INSIGHT", "INTEGRA", "SYNERGY", "ACCORD",
    "GUIDE", "SCOPE", "CORE", "EDGE",
}

#: 大厂名单：**品牌词等于这些厂名**时，查询返回的是这家公司的全部文献，不是一台器械。
#: 这一条与 _GENERIC_TOKENS 不同：小公司用自己名字做产品名是正常的（Chorus、Toro 实测 0–2 条命中）。
_LARGE_MANUFACTURERS = {
    "EDWARDS", "MEDTRONIC", "ABBOTT", "BOSTON", "SIEMENS", "PHILIPS", "STRYKER", "ZIMMER",
    "BECTON", "BARD", "COOK", "TERUMO", "OLYMPUS", "FUJIFILM", "CANON", "HOLOGIC",
    "JOHNSON", "ROCHE", "BAXTER", "DRAEGER", "MINDRAY", "GE", "PHILIPS", "SHIMADZU", "HITACHI",
}


def looks_too_broad(brand: str, company_short: str) -> bool:
    """Would this brand token retrieve a whole field rather than a device?

    Two measured shapes, both cheap to test **before** spending a query:

    1. the token is a generic English/industry word (`ACCESS`, `MASTER`, `ELITE`);
    2. the token **is the manufacturer's name** (`EDWARDS` from `Edwards Lifesciences`) - a company name cannot
       identify a product, and it returns the company's entire literature.
    """
    token = head(brand)
    if not token:
        return False
    if token.upper() in _GENERIC_TOKENS:
        return True
    # **品牌词 == 公司名，本身不是过宽的证据。** 实测 2026-12-11 第一次跑这条规则：38 份被判过宽，
    # 抽查 6 份只有 2 份真的过宽——Chorus(0 命中)、Toro(2)、AmeriWater(6) 都是**小公司用自己的名字做产品名**，
    # 公司只做这一台器械，用公司名检索反而是准的。真正过宽的是**大厂**：品牌词一旦等于大厂名，
    # 检索到的是这家公司的全部文献（EDWARDS 19,538 条、Access 170,102 条）。
    short = str(company_short or "").strip()
    if short and token.lower() == short.split()[0].strip(".,").lower():
        return short.split()[0].strip(".,").upper() in _LARGE_MANUFACTURERS
    return False


def looks_like_packaging(brand: str) -> bool:
    """Brand field describes packaging/specification rather than a product name."""
    return bool(_PACKAGING_MARKERS.search(str(brand or "")))


def classify(parsed: dict) -> str:
    """Which retrieval route this dossier can use at all."""
    brands = parsed.get("brands") or []
    if not brands:
        return NO_BRAND
    strong = [brand for brand in brands if head(brand)]
    # 先判包装、再判强弱：两者的**动作**不同，标签也该不同。
    # 包装描述是「查询发得出去，但不会命中」；没有可用首词是「连查询都没有像样的词」。先判包装，
    # 读者才知道这一条是**可发但无意义**，而不是**根本发不了**。
    if parsed.get("company_short") and all(looks_like_packaging(brand) for brand in brands):
        return REACHABLE_PACKAGING
    # 过宽要在**发查询之前**判掉：这类查询返回几万条，读者会以为「检索到了」，其实什么都没缩小。
    # **`all()` 对空列表恒为真**：先确认 `strong` 非空，否则「没有可用首词」会被错判成「过宽」。
    if strong and parsed.get("company_short") and all(
            looks_too_broad(brand, parsed["company_short"]) for brand in strong):
        return TOO_BROAD
    if not strong:
        return DESCRIPTION
    if parsed.get("company_short"):
        return REACHABLE_NAME
    return NAME_ONLY


def queries(parsed: dict, *, per_brand: int = 2) -> list[str]:
    """The queries worth trying, most specific first, then progressive relaxation.

    **顺序是有意的**：先 `首词 AND 公司短名`（实测 132 命中），再整条品牌名（16 命中），最后品牌首词单独。
    单独品牌词最宽松也最脏，所以放最后，且调用方仍然要靠 `paper_brand_link` 的 head_tokens 规则收口。
    """
    out: list[str] = []
    short = parsed.get("company_short") or ""
    for brand in parsed.get("brands", [])[:per_brand]:
        token = head(brand)
        if token and short:
            out.append(f'"{token}" AND "{short}"')
        if brand:
            out.append(f'"{brand}"')
        if token and not short:
            out.append(f'"{token}"')
    seen: list[str] = []
    for query in out:
        if query not in seen:
            seen.append(query)
    return seen


def wilson(hits: int, total: int, *, z: float = 1.96) -> tuple[float, float]:
    """Wilson 95% 区间。

    **为什么不用 hits/total 当结论。** 抽样 5 份、命中 3 份不等于「60%」。区间宽到 23%–88% 时，读者才会知道
    这一轮能说的只有「不低，但还说不准」。
    """
    if total <= 0:
        return (0.0, 0.0)
    p = hits / total
    denominator = 1 + z * z / total
    centre = (p + z * z / (2 * total)) / denominator
    margin = z * ((p * (1 - p) / total + z * z / (4 * total * total)) ** 0.5) / denominator
    return (max(0.0, centre - margin), min(1.0, centre + margin))


def from_radar(db: str, *, limit: int = 12, only_class: str | None = None,
               random_n: int | None = None, seed: int = 0) -> list[dict]:
    connection = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=30)
    connection.row_factory = sqlite3.Row
    try:
        # **抽样必须先取全量再抽。** 实测 2026-12-11：这里先 LIMIT limit（默认 12）再按类过滤，于是
        # 「随机抽 20 份 REACHABLE_NAME」只抽到 6 份——窗口在抽样之前就把总体切掉了。
        # 需要分类或随机抽样时读全量；只有普通列表才截断。
        if only_class or random_n is not None:
            rows = connection.execute(
                "SELECT subject, title FROM research_report ORDER BY subject").fetchall()
        else:
            rows = connection.execute(
                "SELECT subject, title FROM research_report ORDER BY generated_at DESC, subject LIMIT ?",
                (int(limit),)).fetchall()
    finally:
        connection.close()
    parsed_rows = []
    for row in rows:
        parsed = parse_title(str(row["title"] or ""))
        parsed["subject"] = str(row["subject"])
        parsed["queries"] = queries(parsed)
        parsed["class"] = classify(parsed)
        if only_class and parsed["class"] != only_class:
            continue
        parsed_rows.append(parsed)
    # **种子要复现，就必须先有确定的总体顺序。** 实测 2026-12-11：402 份报告是同一批 pass 生成的，
    # generated_at 大量并列，ORDER BY generated_at DESC 的次序在两次运行之间不同，于是同一个
    # --seed 抽到不同的 20 份（一次 13/20 可用，一次 0/20）。抽样前先按 subject 定序。
    if random_n is not None:
        # **随机抽样，不是前 N 条。** 报告按生成时间排序，前 N 条是「最近研究的」而不是「代表性的一组」；
        # R71 抽到 5 条就下过 3/5 的结论，那是便利抽样。
        import random as _random

        rng = _random.Random(seed)
        picked = rng.sample(parsed_rows, min(random_n, len(parsed_rows)))
        return sorted(picked, key=lambda item: item["subject"])
    return parsed_rows[:limit]


#: 一条命中与器械的关系。**这是「No Evidence, No Claim」在论文车道上的落地点**：
#: 返回 300 条论文不等于 300 条证据，标题里有没有这台器械的名字才是判据（与 `paper_brand_link` 的
#: `head_tokens` 规则同一套思路：只认**词**，不认「看起来相关」）。
NAMES_DEVICE = "names-device"     # 标题里出现品牌词 —— 可用
COMPANY_ONLY = "company-only"     # 只有公司名，没有器械名 —— 不足以作为这台器械的证据
OTHER = "other"                   # 两者都没有 —— 查询命中的是别的东西


def judge_title(title: str, *, brand: str, company: str) -> tuple[str, str]:
    """Return (verdict, evidence) for one returned title against one dossier."""
    text = str(title or "").lower()
    token = head(brand).lower()
    if token and token in text:
        return NAMES_DEVICE, f"标题含品牌词 {head(brand)!r}"
    first = str(company or "").split()[0].lower() if company else ""
    if first and len(first) >= 4 and first in text:
        return COMPANY_ONLY, f"只含公司词 {first!r}"
    return OTHER, "两者都没有"


IN_ABSTRACT = "names-in-abstract"   # 标题没有、摘要里有 —— 比标题级弱，但比「公司名」强


def judge_paper(record: dict, *, brand: str, company: str) -> tuple[str, str]:
    """Judge one europepmc record by **title first, then abstract**.

    R74 只在标题里找品牌词，得到 0/7。这条车道要判断的是「能不能作为器械级证据」，所以还要看摘要：
    标题点名最强（`names-device`），摘要点名次之（`names-in-abstract`），只有公司名再弱一档。
    """
    title = str(record.get("title") or "")
    abstract = str(record.get("abstractText") or "")
    verdict, evidence = judge_title(title, brand=brand, company=company)
    if verdict == NAMES_DEVICE:
        return verdict, evidence
    token = head(brand).lower()
    if token and token in abstract.lower():
        return IN_ABSTRACT, f"摘要含品牌词 {head(brand)!r}（标题没有）"
    return verdict, evidence


def read_titles(plans: list[dict], *, per_subject: int = 3, pause: float = 0.4,
                abstracts: bool = False) -> list[dict]:
    """Fetch the first few returned titles per subject and judge each against the device."""
    import urllib.parse
    import urllib.request

    for plan in plans:
        query = plan.get("probed_query") or (plan["queries"] or [None])[0]
        hits = plan.get("hits") or 0
        if not query or not (0 < hits <= 5000):
            continue
        # `core` 带 abstractText 与 pmcid；`lite` 只有标题。摘要级判定必须用 `core`。
        url = ("https://www.ebi.ac.uk/europepmc/webservices/rest/search?"
               + urllib.parse.urlencode({"query": query, "format": "json", "pageSize": per_subject,
                                         "resultType": "core" if abstracts else "lite"}))
        try:
            payload = json.load(urllib.request.urlopen(
                urllib.request.Request(url, headers={"User-Agent": "medradar/1.0"}), timeout=30))
        except Exception as error:  # noqa: BLE001
            plan["titles_error"] = type(error).__name__
            continue
        judged = []
        brand = (plan.get("brands") or [""])[0]
        company = plan.get("company_short") or ""
        for item in (payload.get("resultList", {}).get("result") or []):
            title = str(item.get("title") or "")
            verdict, evidence = (judge_paper(item, brand=brand, company=company) if abstracts
                                 else judge_title(title, brand=brand, company=company))
            judged.append({"title": title[:120], "verdict": verdict, "evidence": evidence,
                           # 全文可得性：有 PMC ID 才有正文可核，否则只有摘要
                           "fulltext": bool(item.get("pmcid") or item.get("hasTextMinedTerms")),
                           "pmcid": item.get("pmcid")})
        plan["titles"] = judged
        time.sleep(pause)
    return plans


IN_BODY = "names-in-body"   # 正文（去掉参考文献）里出现品牌词 —— 这才可能是器械级证据


def co_occurs(body: str, token: str, company: str, *, window: int = 200) -> bool:
    """品牌词与厂商词是否在同一个上下文窗口内共现。

    **正文里有品牌词不等于研究了这台器械**：正文很长，任何通用词都会出现。实测 2026-12-11，
    只看「正文含品牌词」时是 2/2 全中；加上共现判据后仍是 2/2，但那两篇确实分别是骨盆固定板与真皮填充剂的
    器械研究——**判据的价值要在更多的样本上才看得出来，这里只证明它可执行、且不把长正文里的偶发词当成证据。**
    """
    low = str(body or "").lower()
    tok = str(token or "").lower()
    comp = str(company or "").split()[0].lower() if company else ""
    if not tok or not comp or len(comp) < 4:
        return False
    for start in range(len(low)):
        if not low.startswith(tok, start):
            continue
        if comp in low[max(0, start - window):start + window]:
            return True
    return False


def _strip_markup(xml: str) -> str:
    """XML → 纯文本，并**切掉参考文献段**。

    参考文献里必然出现器械名（因为就是引用它的研究），把它留在正文里判据就失效了——
    这与 R74 的「命中不等于证据」是同一件事，只是发生在文章内部。
    """
    import re as _re

    # **先按标签切，再去标签。** 实测 2026-12-11：先 `re.sub` 去掉全部标签之后，`<ref-list` 已经不存在了，
    # 于是「切掉参考文献」从来没生效——而那正是会让每篇论文看起来都「点名了器械」的地方。
    xml = str(xml or "")
    for tag in ("<ref-list", "<back"):
        index = xml.find(tag)
        if index > 0:
            xml = xml[:index]
            break
    text = _re.sub(r"<[^>]+>", " ", xml)
    # 再去掉纯文本形态的参考文献标题（有些 XML 没有 `<ref-list>`）。
    lowered = text.lower()
    for marker in (" references ", " bibliography ", " 参考文献"):
        index = lowered.rfind(marker)
        if index > len(text) * 0.5:  # 只在后半段切，避免把正文里提到的 “references” 当标题
            text = text[:index]
            break
    return text


def read_fulltext(plans: list[dict], *, per_subject: int = 2, pause: float = 0.5) -> list[dict]:
    """For each record with a PMC id, fetch the full text and judge the brand token in the body."""
    import urllib.request

    for plan in plans:
        token = head((plan.get("brands") or [""])[0]).lower()
        for item in plan.get("titles") or []:
            pmcid = item.get("pmcid")
            if not pmcid or not token:
                continue
            url = f"https://www.ebi.ac.uk/europepmc/webservices/rest/{pmcid}/fullTextXML"
            try:
                xml = urllib.request.urlopen(
                    urllib.request.Request(url, headers={"User-Agent": "medradar/1.0"}), timeout=45).read()
                body = _strip_markup(xml.decode("utf-8", "replace"))
                low = body.lower()
                item["body_has_brand"] = token in low
                item["body_chars"] = len(body)
                # **正文里有品牌词，比标题里更容易假阳。** 实测 2026-12-11：正文级 2/2 命中，但其中一篇是
                # 骨盆骨折定位研究，品牌词在长正文里出现并不代表「研究这台器械」。正文很长，任何通用词都会出现。
                # 所以正文级判据必须带**上下文**：品牌词与厂商词在同一窗口内共现（同一句/同一段），
                # 这正是 docs/device/PAPER_CORPUS_REALITY.md 早先写下的「上下文判据」。
                item["body_co_occurs"] = co_occurs(body, token, plan.get("company_short") or "")
                # 只有在**共现**成立时才升级为正文级；单纯出现品牌词不算（通用词会让长正文全部「命中」）。
                if (item.get("verdict") != NAMES_DEVICE and item["body_has_brand"]
                        and item.get("body_co_occurs")):
                    item["verdict"] = IN_BODY
                    item["evidence"] = f"正文里品牌词 {token!r} 与厂商词同窗共现"
            except Exception as error:  # noqa: BLE001 - an unfetchable full text is a result
                item["body_has_brand"] = None
                item["body_error"] = type(error).__name__
            time.sleep(pause)
    return plans


def probe(plans: list[dict], *, pause: float = 0.4) -> list[dict]:
    """Ask europepmc for the first query of each plan and record the hit count."""
    import urllib.parse
    import urllib.request

    for plan in plans:
        query = (plan["queries"] or [None])[0]
        if not query:
            plan["hits"] = None
            continue
        url = ("https://www.ebi.ac.uk/europepmc/webservices/rest/search?"
               + urllib.parse.urlencode({"query": query, "format": "json", "pageSize": 1, "resultType": "lite"}))
        # **「查不到」不是「没有」。** 实测 2026-12-11：连续请求后 europepmc 开始超时，8 份全部返回 —，
        # 而汇总仍写成「有命中 0/8」——那是把基础设施问题报成了器械问题。现在：重试一次，仍失败则记
        # hits=None 并在汇总里单列「未能查询」，绝不并入 0。
        plan["hits"] = None
        for attempt in range(2):
            try:
                payload = json.load(urllib.request.urlopen(
                    urllib.request.Request(url, headers={"User-Agent": "medradar/1.0"}), timeout=45))
                plan["hits"] = int(payload.get("hitCount") or 0)
                plan.pop("error", None)
                break
            except Exception as error:  # noqa: BLE001 - an unreachable API is a result, not a crash
                plan["error"] = type(error).__name__
                time.sleep(2.0 * (attempt + 1))
        plan["probed_query"] = query
        time.sleep(pause)
    return plans


def classify_corpus(db: str, *, json_out: bool = False) -> int:
    """Classify every dossier, so the lane's ceiling is a number instead of a hope."""
    connection = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=30)
    connection.row_factory = sqlite3.Row
    try:
        rows = connection.execute("SELECT subject, title FROM research_report").fetchall()
    finally:
        connection.close()
    buckets: dict[str, list[dict]] = {REACHABLE_NAME: [], REACHABLE_PACKAGING: [],
                                      NAME_ONLY: [], DESCRIPTION: [], NO_BRAND: [], TOO_BROAD: []}
    for row in rows:
        parsed = parse_title(str(row["title"] or ""))
        parsed["subject"] = str(row["subject"])
        parsed["class"] = classify(parsed)
        buckets[parsed["class"]].append(parsed)
    total = len(rows) or 1
    if json_out:
        print(json.dumps({name: {"count": len(items),
                                 "examples": [(i["subject"], i["brands"][:1]) for i in items[:5]]}
                          for name, items in buckets.items()}, ensure_ascii=False, indent=2))
        return 0
    print(f"论文车道可达性分类 · {len(rows)} 份档案")
    for name in (REACHABLE_NAME, TOO_BROAD, REACHABLE_PACKAGING, NAME_ONLY, DESCRIPTION, NO_BRAND):
        items = buckets[name]
        share = 100.0 * len(items) / total
        print(f"  {name:<12}{len(items):>5}  ({share:5.1f}%)")
    print("\n  说明：只有 REACHABLE 能靠「标题查询」拿到论文；DESCRIPTION 类需要另一条检索路径。")
    for name in (REACHABLE_NAME, TOO_BROAD):
        sample = buckets[name][:3]
        if sample:
            print(f"  {name} 例：")
            for item in sample:
                print(f"    {item['subject']:<9}{str(item['brands'][:1])[:60]:<62} 公司={item['company_short']!r}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--radar", default=DEFAULT_RADAR)
    parser.add_argument("--limit", type=int, default=12)
    parser.add_argument("--probe", action="store_true", help="真的问 europepmc（默认只推导查询不联网）")
    parser.add_argument("--fulltext", action="store_true",
                        help="再取 PMC 全文，用「品牌词在正文（去参考文献）里」的判据复判")
    parser.add_argument("--abstracts", action="store_true",
                        help="配合 --read-titles：取摘要并用「标题→摘要」两级判据复判")
    parser.add_argument("--read-titles", type=int, default=0,
                        help="对可用命中的档案再取回 N 条标题并逐条判定相关性")
    parser.add_argument("--random", dest="random_n", type=int, default=None,
                        help="在该类中随机抽 N 份（配合 --probe 给出无偏命中率）")
    parser.add_argument("--seed", type=int, default=0, help="随机抽样种子，便于复现")
    parser.add_argument("--class", dest="only_class", default=None,
                        choices=(REACHABLE_NAME, TOO_BROAD, REACHABLE_PACKAGING, NAME_ONLY, DESCRIPTION, NO_BRAND),
                        help="只取这一类档案（配合 --probe 验证分类是否预测命中）")
    parser.add_argument("--classify", action="store_true",
                        help="对全部档案分类（可达/仅名称/描述/无品牌），给车道上限定数")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    if args.classify:
        return classify_corpus(args.radar, json_out=args.json)
    plans = from_radar(args.radar, limit=args.limit, only_class=args.only_class,
                       random_n=args.random_n, seed=args.seed)
    if args.probe:
        plans = probe(plans)
    if args.read_titles and args.probe:
        plans = read_titles(plans, per_subject=args.read_titles, abstracts=args.abstracts)
    if args.fulltext and args.read_titles and args.probe:
        plans = read_fulltext(plans)
    if args.json:
        print(json.dumps(plans, ensure_ascii=False, indent=2))
        return 0
    print(f"论文车道查询推导 · {len(plans)} 份档案")
    for plan in plans:
        hits = plan.get("hits")
        shown = "—" if hits is None else str(hits)
        print(f"\n  {plan['subject']:<9} 公司短名={plan['company_short']!r} 品牌={plan['brands'][:2]}")
        print(f"    首选查询 {plan['queries'][0] if plan['queries'] else '(无)'}  → 命中 {shown}")
        for extra in plan["queries"][1:3]:
            print(f"    备选     {extra}")
    with_hits = [p for p in plans if (p.get("hits") or 0) > 0]
    # **有命中不等于有这台器械的论文。** 实测 2026-12-11："Access" AND "Beckman Coulter" 命中 170,102 条、
    # "EDWARDS" AND "Edwards Lifesciences" 19,538 条——那是主题词，不是器械名。所以命中数要分三档：
    #   0          没有
    #   1..BROAD   像是这台器械的论文（可用）
    #   >BROAD     太宽，等于没检索（需要更严的品牌判据，不能拿去交付）
    BROAD = 5000
    usable = [p for p in plans if 0 < (p.get("hits") or 0) <= BROAD]
    too_broad = [p for p in plans if (p.get("hits") or 0) > BROAD]
    if args.probe:
        _answered = max(1, len([p for p in plans if p.get("hits") is not None]))
        low, high = wilson(len(with_hits), _answered)
        ulow, uhigh = wilson(len(usable), _answered)
        unreached = [p for p in plans if p.get("hits") is None]
        answered = len(plans) - len(unreached)
        print(f"\n  有命中：{len(with_hits)}/{answered}  95% 区间 {low * 100:.0f}%–{high * 100:.0f}%"
              + ("（随机抽样）" if args.random_n else "（便利抽样，不是命中率）"))
        print(f"  可用命中（1–{BROAD} 条）：{len(usable)}/{answered}"
              f"  95% 区间 {ulow * 100:.0f}%–{uhigh * 100:.0f}%")
        if unreached:
            print(f"  **未能查询**（API 超时/拒绝，不能算 0）：{len(unreached)} 份 "
                  f"{[(p['subject'], p.get('error')) for p in unreached][:4]}")
        if too_broad:
            names = [(p['subject'], p['hits']) for p in too_broad]
            print(f"  过宽（等于没检索，不能交付）：{len(too_broad)} 份 {names[:4]}")
        if args.read_titles:
            tally: dict[str, int] = {}
            for plan in plans:
                for item in plan.get("titles") or []:
                    tally[item["verdict"]] = tally.get(item["verdict"], 0) + 1
            total = sum(tally.values())
            print(f"\n  逐条读标题（{total} 条）：{tally}")
            for plan in plans:
                shown = plan.get("titles") or []
                if not shown:
                    continue
                print(f"\n  {plan['subject']}  查询 {plan.get('probed_query')}")
                for item in shown:
                    print(f"    [{item['verdict']:<13}] {item['title'][:76]}")
            named = tally.get(NAMES_DEVICE, 0)
            in_abs = tally.get(IN_ABSTRACT, 0)
            fulltext = sum(1 for plan in plans for item in (plan.get("titles") or []) if item.get("fulltext"))
            if total:
                low, high = wilson(named, total)
                alow, ahigh = wilson(named + in_abs, total)
                print(f"\n  标题里点名这台器械：{named}/{total}"
                      f"  95% 区间 {low * 100:.0f}%–{high * 100:.0f}%")
                print(f"  标题或摘要里点名：  {named + in_abs}/{total}"
                      f"  95% 区间 {alow * 100:.0f}%–{ahigh * 100:.0f}%")
                print(f"  有全文（PMC）：     {fulltext}/{total}")
                if any(item.get("body_has_brand") is not None
                       for plan in plans for item in (plan.get("titles") or [])):
                    checked = [(plan["subject"], item) for plan in plans for item in (plan.get("titles") or [])
                               if item.get("body_has_brand") is not None]
                    in_body = [pair for pair in checked if pair[1]["body_has_brand"]]
                    print(f"  正文里点名（去参考文献）：{len(in_body)}/{len(checked)}")
                    co = [pair for pair in checked if pair[1].get("body_co_occurs")]
                    print(f"  正文里品牌词与厂商词同窗共现：{len(co)}/{len(checked)}")
                    for subject, item in checked[:6]:
                        mark = "co" if item.get("body_co_occurs") else ("body" if item["body_has_brand"] else "no")
                        print(f"    [{mark:<4}] {subject} {item.get('pmcid')} {item['title'][:52]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
