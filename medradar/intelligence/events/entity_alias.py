"""中英文实体归一：同一家公司必须是一个身份，否则跨源去重永远是假的。

为什么必须做（创始人验收案例）
------------------------------
波士顿科学收购 **Scivita Medical**（英文申报）与 **新光维医疗**（中文报道/披露）是同一家标的。如果系统把它们当成两个实体，
就会出现两条事件、两套状态、两次"发现"——去重失效，报表虚高，用户看到的是同一件事被报了两遍。

规则：
* **归一只做名字层面的等价**，不做猜测。表里没有的中文名不会被"音译"成任何英文名——那会造假。
* 表是可维护的：一条 = 一个 canonical key + 若干等值写法（中/英/曾用名/缩写）。
* 归一后仍用于 `event_id`、`dedupe()`、`link_deal_states()`，所以一旦命中，跨语言就是同一条事件。

本表只收录**已核对**的对应关系，每条都要能说清来源。没有来源的名字，宁可留两个实体，也不要合并。
"""
from __future__ import annotations

import re

#: canonical → 等值写法。canonical 用英文名（申报里的写法），中文写法列在同一行。
#: 每条后面注释来源，便于复核；未核对的不要往这里加。
ALIASES: dict[str, tuple[str, ...]] = {
    # FOUNDER DIRECTIVE 001 的验收案例：SEC 10-Q 与中文报道指向同一标的
    "scivita medical": ("scivita", "scivita medical technology", "新光维", "新光维医疗", "新光维医疗科技"),
    "jiangsu tingsn technology": ("tingsn", "tingsn technology", "霆升", "霆升科技", "江苏霆升", "江苏霆升科技"),
    # 港股械企（披露易名单里的中文名 ↔ 英文名）
    "microport scientific": ("微创医疗", "微創醫療", "microport"),
    "microport cardioflow": ("微创心通", "心通医疗", "心通醫療"),
    "microport neurotech": ("微创脑科学", "微創腦科學"),
    "shandong weigao": ("威高股份", "山东威高", "山東威高", "weigao"),
    "venus medtech": ("启明医疗", "啟明醫療", "venus medtech hangzhou"),
    "peijia medical": ("沛嘉医疗", "沛嘉醫療"),
    "zylox tonyou": ("归创通桥", "歸創通橋", "zylox-tonyou"),
    "kangji medical": ("康基医疗", "康基醫療"),
    "ak medical": ("爱康医疗", "愛康醫療"),
    "chunli medical": ("春立医疗", "春立醫療"),
    "angelalign": ("时代天使", "時代天使"),
    # 全球大厂中英文写法
    "boston scientific": ("波科", "波士顿科学", "波士頓科學"),
    "medtronic": ("美敦力",),
    "johnson & johnson": ("强生", "強生", "jnj"),
    "abbott": ("雅培",),
    "stryker": ("史赛克", "史賽克"),
    "becton dickinson": ("bd", "碧迪"),
    "philips": ("飞利浦", "飛利浦", "koninklijke philips"),
    "siemens healthineers": ("西门子医疗", "西門子醫療"),
    "ge healthcare": ("通用电气医疗", "ge医疗"),
    "mindray": ("迈瑞", "邁瑞", "迈瑞医疗", "深圳迈瑞"),
    "united imaging": ("联影", "聯影", "联影医疗", "上海联影"),
    "lepu medical": ("乐普", "樂普", "乐普医疗"),
    "edwards lifesciences": ("爱德华生命科学", "愛德華"),
    "zimmer biomet": ("捷迈邦美", "邦美"),
    "drager": ("德尔格", "德爾格", "dräger"),
}

#: Already-established event canonical keys for registry companies whose display name
#: changed during curation. The remaining registry companies keep their normalized
#: ``name_en`` as a new group canonical key. The hand-curated
#: ``config/companies_device.json`` roster explicitly documents parent -> subsidiary
#: aliases (openFDA stores many legal entities for one group). This is exact registry
#: data, not prefix/fuzzy matching; duplicate spellings are ignored case-insensitively.
_DEVICE_REGISTRY_CANONICAL: dict[str, str] = {
    "medtronic": "medtronic",
    "johnson_johnson_medtech": "johnson & johnson",
    "abbott": "abbott",
    "boston_scientific": "boston scientific",
    "stryker": "stryker",
    "zimmer_biomet": "zimmer biomet",
    "edwards_lifesciences": "edwards lifesciences",
    "siemens_healthineers": "siemens healthineers",
    "philips": "philips",
    "ge_healthcare": "ge healthcare",
    "bd": "becton dickinson",
}


def _registry_name_key(value: str) -> str:
    text = re.sub(r"[^0-9a-z\u4e00-\u9fff ]+", " ", str(value or "").strip().lower())
    return " ".join(text.split())


def _augment_aliases_from_device_registry() -> None:
    from ...config import load_companies

    companies = load_companies("device").all()
    by_key = {str(company.get("key") or ""): company for company in companies}
    for registry_key in _DEVICE_REGISTRY_CANONICAL:
        if registry_key not in by_key:
            raise ValueError(f"curated device registry is missing company key {registry_key!r}")
    for company in companies:
        registry_key = str(company.get("key") or "")
        canonical_key = _DEVICE_REGISTRY_CANONICAL.get(registry_key)
        if canonical_key is None:
            canonical_key = _registry_name_key(str(company.get("name_en") or ""))
        if not canonical_key:
            raise ValueError(f"curated device registry company {registry_key!r} has no usable name")
        if canonical_key not in ALIASES:
            ALIASES[canonical_key] = ()
        existing = {canonical_key.lower(), *(str(value).strip().lower() for value in ALIASES[canonical_key])}
        extras: list[str] = []
        raw_values = [company.get("name_en") or "", *(company.get("aliases") or [])]
        if registry_key not in _DEVICE_REGISTRY_CANONICAL:
            raw_values.append(registry_key.replace("_", " "))
        for value in raw_values:
            normalized = str(value).strip().lower()
            if normalized and normalized not in existing:
                extras.append(normalized)
                existing.add(normalized)
        if extras:
            ALIASES[canonical_key] = (*ALIASES[canonical_key], *extras)


_augment_aliases_from_device_registry()

#: 名称里可以安全去掉的公司后缀（中英文）。只去掉形态，不改名。
_SUFFIX = re.compile(
    r"(\b(co|corp|corporation|company|inc|incorporated|ltd|limited|llc|plc|ag|sa|nv|bv|gmbh|holdings?|group|technolog(y|ies)|"
    r"medical|medtech|scientific|healthcare|devices?)\b)|(股份有限公司|有限责任公司|有限公司|集团|控股|科技|医疗|股份)",
    re.IGNORECASE,
)


def _base(value: str) -> str:
    text = re.sub(r"[^0-9a-z\u4e00-\u9fff ]+", " ", str(value or "").lower())
    text = re.sub(r"\s+", " ", text).strip()
    stripped = _SUFFIX.sub(" ", text)
    stripped = re.sub(r"\s+", " ", stripped).strip()
    return stripped or text


def canonical(value: str) -> str:
    """把一个名字映射到 canonical key。找不到就返回自身的基础形态（不猜）。"""
    raw = str(value or "").strip().lower()
    if not raw:
        return ""
    base = _base(raw)
    for key, variants in ALIASES.items():
        if raw == key or base == _base(key):
            return key
        for variant in variants:
            if raw == variant.strip().lower() or base == _base(variant):
                return key
    return base


def variants(value: str) -> tuple[str, ...]:
    """某个名字的全部已知等值写法（用于检索与证据关联）。"""
    key = canonical(value)
    return (key, *ALIASES.get(key, ()))


def is_known(value: str) -> bool:
    return canonical(value) in ALIASES
