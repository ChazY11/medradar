"""Constraint-preserving product search over the existing FDA 510(k) name index.

This is deliberately not another fuzzy device resolver. Exact regulatory identifiers and exact registered
names keep their existing routes. This module answers the remaining shape: company/brand + category/platform
+ model/generation/specification. Every candidate links back to the FDA record that supplied the match.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import html
import re
import unicodedata
import urllib.parse
from typing import Any


_SPEC = re.compile(r"(?<![A-Za-z0-9.])(\d+(?:\.\d+)?)\s*(mm|cm|m|in|inch|inches)\b", re.I)
_MODEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9+._-]*")
_ACCESSORIES = (
    "reload", "reloads", "cartridge", "loading unit", "charger", "charging", "battery",
    "battery pack", "sterilization tray", "adapter", "adaptor", "power cord", "cable",
)
_MODIFIERS = (
    ("无线", ("cordless", "wireless")),
    ("电动", ("powered", "power", "motorized", "motorised", "electric")),
    (" cordless ", ("cordless",)),
    (" wireless ", ("wireless",)),
)
_GENERIC_PLATFORM_WORDS = {
    "a", "an", "and", "the", "device", "devices", "system", "platform", "surgical", "stapler",
    "staplers", "stapling", "ultrasonic", "dissection", "dissector", "vessel", "vessels", "sealing",
    "sealer", "divider", "patient", "patients", "monitor", "monitors", "monitoring", "anesthesia",
    "machine", "ventilator", "ventilators", "powered", "cordless", "wireless", "electric", "new",
}


def _normal(value: Any) -> str:
    text = unicodedata.normalize("NFKD", str(value or "")).encode("ascii", "ignore").decode()
    return " ".join(re.sub(r"[^a-z0-9]+", " ", text.lower()).split())


def _contains(text: str, term: str) -> bool:
    wanted = _normal(term)
    return bool(wanted) and f" {wanted} " in f" {_normal(text)} "


def _pretty_number(value: str) -> str:
    return str(int(float(value))) if float(value).is_integer() else str(float(value))


def _pretty_spec(value: str, unit: str) -> str:
    unit = unit.lower()
    return f"{_pretty_number(value)} {'in' if unit.startswith('in') else unit}"


def _length_mm(value: str, unit: str) -> float:
    factor = {"mm": 1.0, "cm": 10.0, "m": 1000.0, "in": 25.4, "inch": 25.4, "inches": 25.4}
    return float(value) * factor[unit.lower()]


def _specs(text: str) -> list[tuple[float, str]]:
    return [(_length_mm(value, unit), _pretty_spec(value, unit))
            for value, unit in _SPEC.findall(str(text or ""))]


@dataclass
class QueryIntent:
    original: str
    manufacturer: str = ""
    manufacturer_terms: tuple[str, ...] = ()
    category: str = ""
    category_canonical: str = ""
    category_codes: tuple[str, ...] = ()
    category_terms: tuple[str, ...] = ()
    category_hard: bool = False
    platform_terms: tuple[str, ...] = ()
    model_terms: tuple[str, ...] = ()
    specs: tuple[tuple[float, str], ...] = ()
    modifiers: tuple[tuple[str, tuple[str, ...]], ...] = ()

    @property
    def actionable(self) -> bool:
        count = sum(bool(value) for value in (
            self.manufacturer_terms, self.category, self.platform_terms, self.model_terms, self.specs))
        if count < 2:
            return False
        has_cjk = any("\u3400" <= char <= "\u9fff" for char in self.original)
        if has_cjk:
            return bool(self.manufacturer_terms or self.category)
        return bool(self.model_terms or self.specs) and bool(
            self.manufacturer_terms or self.category or self.platform_terms)

    def conditions(self) -> list[tuple[str, str]]:
        rows = []
        if self.manufacturer:
            rows.append(("企业 / 品牌", self.manufacturer))
        if self.category:
            rows.append(("产品类别", self.category))
        if self.platform_terms:
            rows.append(("产品平台", " ".join(self.platform_terms)))
        if self.model_terms:
            rows.append(("型号 / 代际", "、".join(self.model_terms)))
        if self.specs:
            rows.append(("技术规格", "、".join(label for _value, label in self.specs)))
        for label, _terms in self.modifiers:
            rows.append(("形态 / 特性", label.strip()))
        return rows


@dataclass
class Candidate:
    number: str
    name: str
    applicant: str
    product_code: str
    decision_date: str
    variants: list[str]
    reasons: list[str] = field(default_factory=list)
    unverified: list[str] = field(default_factory=list)
    spec_exact: bool = False
    modifier_matches: int = 0


def _group_for_surface(surface: str):
    from .groups import GROUPS, by_key

    direct = by_key(surface)
    if direct is not None:
        return direct
    wanted = _normal(surface)
    for group in GROUPS:
        names = (group.key, group.label, group.english, *group.aliases)
        if any(_normal(name) == wanted for name in names):
            return group
    return None


def parse(query: str) -> QueryIntent:
    from .aliases import CATEGORY_ALIASES, CATEGORY_PRODUCT_CODES, lookup, lookup_category, lookup_product_codes

    original = " ".join(str(query or "").split())
    intent = QueryIntent(original=original)
    working = original
    manufacturer_surface = ""

    chinese_companies = lookup(original)
    if chinese_companies:
        hit = chinese_companies[0]
        manufacturer_surface = str(hit["chinese"])
        intent.manufacturer = manufacturer_surface
        group = _group_for_surface(str(hit["search_as"])) or _group_for_surface(str(hit["english"]))
        if group is not None:
            intent.manufacturer_terms = tuple(pattern.strip("%") for pattern in group.entity_patterns)
        else:
            intent.manufacturer_terms = (str(hit["search_as"]),)
    else:
        from .groups import GROUPS

        surfaces = []
        for group in GROUPS:
            for surface in (group.english, *group.aliases):
                if len(_normal(surface)) >= 2 and _contains(original, surface):
                    surfaces.append((len(_normal(surface)), surface, group))
        if surfaces:
            _length, manufacturer_surface, group = max(surfaces, key=lambda item: item[0])
            intent.manufacturer = manufacturer_surface
            intent.manufacturer_terms = tuple(pattern.strip("%") for pattern in group.entity_patterns)
    if manufacturer_surface:
        working = re.sub(re.escape(manufacturer_surface), " ", working, flags=re.I)

    category_hits = lookup_product_codes(original)
    if category_hits:
        hit = category_hits[0]
        intent.category = str(hit.get("label") or hit.get("chinese") or hit.get("english") or "")
        intent.category_canonical = str(hit.get("english") or "")
        intent.category_codes = tuple(str(code) for code in (hit.get("codes") or []))
        intent.category_hard = True
    else:
        translated = lookup_category(original)
        if translated:
            intent.category = str(translated[0].get("chinese") or "")
            intent.category_canonical = str(translated[0].get("english") or "")

    if intent.category_canonical:
        terms = [intent.category_canonical]
        for canonical, _label, _codes, keywords in CATEGORY_PRODUCT_CODES:
            if canonical == intent.category_canonical:
                terms.extend(keywords)
        intent.category_terms = tuple(dict.fromkeys(term for term in terms if term))
        for chinese, english in CATEGORY_ALIASES:
            if english == intent.category_canonical:
                working = working.replace(chinese, " ")

    modifier_rows = []
    padded = f" {_normal(original)} "
    for label, terms in _MODIFIERS:
        if (label.strip() and any(char >= "\u4e00" for char in label) and label in original) or _contains(padded, label):
            if label not in [row[0] for row in modifier_rows]:
                modifier_rows.append((label, terms))
                working = working.replace(label, " ")
    intent.modifiers = tuple(modifier_rows)

    intent.specs = tuple(dict.fromkeys(_specs(working)))
    working = _SPEC.sub(" ", working)
    model_terms = []

    def _take_model(match: re.Match) -> str:
        token = match.group(0)
        if any(char.isdigit() for char in token):
            model_terms.append(token)
            return " "
        return token

    working = _MODEL.sub(_take_model, working)
    intent.model_terms = tuple(dict.fromkeys(model_terms))

    platform_terms = []
    for token in re.findall(r"[A-Za-z]+(?:[-_][A-Za-z]+)*", working):
        normalized = _normal(token)
        if len(normalized) >= 2 and normalized not in _GENERIC_PLATFORM_WORDS:
            platform_terms.append(token)
    intent.platform_terms = tuple(dict.fromkeys(platform_terms))
    return intent


def _is_accessory(variant: str, intent: QueryIntent) -> bool:
    if intent.category_canonical == "stapler reload":
        return False
    normalized = _normal(variant)
    return any(_contains(normalized, word) for word in _ACCESSORIES)


def _identity_variants(number: str, entry: dict[str, Any], intent: QueryIntent) -> tuple[list[str], list[str]]:
    name = str(entry.get("device_name") or "").strip()
    applicant = str(entry.get("applicant") or "").strip()
    code = str(entry.get("product_code") or "").strip().upper()
    combined = f"{name} {applicant}"
    reasons = []
    if intent.manufacturer_terms:
        if not any(_contains(combined, term) for term in intent.manufacturer_terms):
            return [], []
        reasons.append(f"申请方 / 品牌匹配：{applicant or name}")
    if intent.category_hard:
        code_match = bool(intent.category_codes) and code in intent.category_codes
        text_match = any(_contains(name, term) for term in intent.category_terms)
        if not code_match and not text_match:
            return [], []
        reasons.append(f"FDA 产品码 {code} / 名称符合「{intent.category}」")

    raw_variants = [part.strip() for part in name.split(";") if part.strip()] or [name]
    variants = []
    for variant in raw_variants:
        if _is_accessory(variant, intent):
            continue
        # The product code classifies the whole FDA record. Do not require every semicolon-separated
        # variant to repeat the generic category word: Evita (V800) / Evita (V600) is one CBK record.
        # Accessories are excluded above, and platform/model/spec filters still apply per variant.
        if intent.platform_terms and not all(_contains(variant, term) for term in intent.platform_terms):
            continue
        if intent.model_terms and not all(_contains(variant, term) for term in intent.model_terms):
            continue
        variants.append(variant)
    if not variants:
        return [], []
    if intent.platform_terms:
        reasons.append("FDA 名称含平台：" + " ".join(intent.platform_terms))
    if intent.model_terms:
        reasons.append("FDA 名称含型号 / 代际：" + "、".join(intent.model_terms))
    return variants, reasons


def search(records: dict[str, Any], intent: QueryIntent, *, limit: int = 8) -> list[Candidate]:
    candidates = []
    for number, raw in records.items():
        if not re.fullmatch(r"K\d{6}", str(number).upper()) or not isinstance(raw, dict):
            continue
        variants, reasons = _identity_variants(str(number).upper(), raw, intent)
        if not variants:
            continue
        candidate = Candidate(
            number=str(number).upper(), name=str(raw.get("device_name") or ""),
            applicant=str(raw.get("applicant") or ""), product_code=str(raw.get("product_code") or ""),
            decision_date=str(raw.get("decision_date") or ""), variants=variants, reasons=reasons,
        )
        if intent.specs:
            exact_variants = []
            unknown_variants = []
            for variant in variants:
                observed = _specs(variant)
                wanted_values = [value for value, _label in intent.specs]
                if all(any(abs(value - actual) < 0.001 for actual, _label in observed)
                       for value in wanted_values):
                    exact_variants.append(variant)
                elif not observed:
                    unknown_variants.append(variant)
                # A different observed length is a contradiction, not an uncertain match.
            if exact_variants:
                candidate.variants = exact_variants
                candidate.spec_exact = True
                candidate.reasons.append("规格与 FDA 名称一致：" + "、".join(label for _v, label in intent.specs))
            else:
                candidate.variants = unknown_variants
                if not candidate.variants:
                    continue
                candidate.unverified.append("规格 " + "、".join(label for _v, label in intent.specs)
                                            + " 未在这份 FDA 名称中证实")
        else:
            observed_labels = list(dict.fromkeys(label for variant in candidate.variants
                                                 for _value, label in _specs(variant)))
            if observed_labels:
                candidate.reasons.append("FDA 名称写明规格：" + "、".join(observed_labels))
        for label, terms in intent.modifiers:
            if any(any(_contains(variant, term) for term in terms) for variant in candidate.variants):
                candidate.modifier_matches += 1
                candidate.reasons.append(f"名称证实特性：{label.strip()}")
            else:
                candidate.unverified.append(f"特性「{label.strip()}」未在这份 FDA 名称中证实")
        candidates.append(candidate)

    if intent.specs and any(candidate.spec_exact for candidate in candidates):
        candidates = [candidate for candidate in candidates if candidate.spec_exact]
    candidates.sort(key=lambda item: item.decision_date, reverse=True)
    candidates.sort(key=lambda item: (not item.spec_exact, -item.modifier_matches))
    return candidates[:limit]


def _intent_html(intent: QueryIntent) -> str:
    rows = "".join(f'<tr><th scope="row">{html.escape(label)}</th><td>{html.escape(value)}</td></tr>'
                   for label, value in intent.conditions())
    return ('<section class="card" aria-labelledby="query-understanding">'
            '<h2 id="query-understanding">查询理解</h2>'
            '<p class="small muted">以下条件会一起参与匹配；不会因为识别到企业或品类就丢掉其余条件。</p>'
            f'<table><tbody>{rows}</tbody></table></section>')


def _model_link(variant: str) -> str:
    match = re.search(r"\(([A-Za-z0-9][A-Za-z0-9._/-]{2,39})\)\s*$", variant)
    if not match or not any(char.isdigit() for char in match.group(1)):
        return html.escape(variant)
    model = match.group(1)
    href = "/device?" + urllib.parse.urlencode({"query": model})
    return (html.escape(variant[:match.start()]) + "("
            f'<a href="{html.escape(href, quote=True)}"><code>{html.escape(model)}</code></a>)')


def _candidate_html(candidate: Candidate) -> str:
    params = urllib.parse.urlencode({"query": candidate.number})
    fda = ("https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfPMN/pmn.cfm?ID="
           + urllib.parse.quote(candidate.number))
    variants = "".join(f"<li>{_model_link(variant)}</li>" for variant in candidate.variants[:6])
    if len(candidate.variants) > 6:
        variants += f'<li class="muted">另有 {len(candidate.variants) - 6} 个名称未展开</li>'
    reasons = "".join(f"<li>{html.escape(reason)}</li>" for reason in candidate.reasons)
    unknown = "".join(f"<li>{html.escape(reason)}；请进入批文正文继续核对。</li>"
                      for reason in candidate.unverified)
    unknown_block = ('<div class="gap"><b>尚未证实</b><ul>' + unknown + "</ul></div>") if unknown else ""
    facts = " · ".join(value for value in (candidate.applicant, candidate.product_code,
                                          candidate.decision_date) if value)
    return (f'<article class="card"><h3><a href="/device?{html.escape(params, quote=True)}">'
            f'{html.escape(candidate.number)}</a> · {html.escape(candidate.variants[0])}</h3>'
            f'<p class="small muted">{html.escape(facts)}</p>'
            f'<h4>匹配到的产品 / 型号</h4><ul>{variants}</ul>'
            f'<h4>为什么匹配</h4><ul class="small">{reasons}</ul>{unknown_block}'
            f'<p><a href="/device?{html.escape(params, quote=True)}">查看批文与登记型号 →</a> · '
            f'<a href="{html.escape(fda, quote=True)}" rel="noopener noreferrer" target="_blank">'
            f'FDA {html.escape(candidate.number)} 原始记录</a></p></article>')


def render(service, query: str):
    """Return a real candidate page for a composite query, or None for the legacy resolver."""
    intent = parse(query)
    if not intent.actionable:
        return None
    from fastapi.responses import HTMLResponse
    from .device_view import _load_index
    from .pages import layout

    corpus = service.paths.corpus
    records = _load_index(corpus if corpus.is_dir() else None)
    if not records:
        body = (f'<h1>暂时无法核对「{html.escape(query)}」</h1>' + _intent_html(intent)
                + '<div class="gap"><b>FDA 510(k) 名称索引不可用。</b>'
                  '这次没有用企业页或相似型号替代产品候选。请改用精确 K 号，或等索引恢复后重试。</div>')
        return HTMLResponse(layout(title="暂时无法核对 · MedRadar", body=body, active="device"))

    candidates = search(records, intent)
    title = f"{len(candidates)} 份候选批文" if candidates else "没有完全匹配"
    body = f'<h1>{html.escape(query)}</h1>'
    body += (f'<p class="lede">在现有 FDA 510(k) 名称索引中找到 {len(candidates)} 份候选批文。'
             '候选择优保留所有已识别条件；不默认替你选定一个型号。</p>' if candidates else
             '<p class="lede">没有一份已收录批文同时满足这些条件；没有用相似型号或企业主页代替答案。</p>')
    body += _intent_html(intent)
    if candidates:
        body += '<h2>匹配产品与原始证据</h2>' + "".join(_candidate_html(c) for c in candidates)
        body += ('<details class="card"><summary>继续筛选</summary>'
                 '<form class="search" method="get" action="/device">'
                 f'<input type="search" name="query" value="{html.escape(query, quote=True)}" '
                 'aria-label="继续缩小产品范围"><button type="submit">按新条件查询</button></form>'
                 '<p class="small muted">可以增加规格、平台、代际或完整型号；点候选里的型号可直接精确查询。</p>'
                 '</details>')
    else:
        body += ('<div class="gap"><b>没有完全匹配，不代表器械不存在。</b>'
                 '这次只查了本地 FDA 510(k) 名称索引。可以减少一个条件，或输入 FDA 编号继续核对。</div>')
    return HTMLResponse(layout(title=title + " · MedRadar", body=body, active="device"))


__all__ = ["Candidate", "QueryIntent", "parse", "render", "search"]
