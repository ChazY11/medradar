"""Model-level attribution for device safety records.

This module only classifies evidence already collected by the recall/MAUDE adapters. It does
not create a second event store or infer clinical causality. A company, brand or FDA product
code is never sufficient evidence that a particular model is directly recalled.
"""
from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any

DIRECT_MODEL = "direct_model"
PLATFORM_OTHER_MODEL = "platform_other_model"
ACCESSORY_OR_CONSUMABLE = "accessory_or_consumable"
CATEGORY_BACKGROUND = "category_background"
FIRM_OTHER_PRODUCT = "firm_other_product"
UNCONFIRMED = "unconfirmed"

RELATION_LABELS = {
    DIRECT_MODEL: "已确认直接影响当前型号",
    PLATFORM_OTHER_MODEL: "同平台其他型号",
    ACCESSORY_OR_CONSUMABLE: "相关配件或耗材",
    CATEGORY_BACKGROUND: "同产品类别背景",
    FIRM_OTHER_PRODUCT: "同厂商其他产品",
    UNCONFIRMED: "无法确认的关联",
}

_ACCESSORY = re.compile(
    r"\b(?:administration set|system controllers?|batter(?:y|ies)(?:\s+packs?)?|charger|charging cable|"
    r"power cable|adapter|tubing set|accessory|accessories|consumable|replacement part)\b",
    re.IGNORECASE,
)


def _values(value: Any) -> tuple[str, ...]:
    if value is None:
        return ()
    if isinstance(value, str):
        return (value.strip(),) if value.strip() else ()
    if isinstance(value, Sequence):
        return tuple(str(item).strip() for item in value if str(item).strip())
    return (str(value).strip(),) if str(value).strip() else ()


def _upper(values: Any) -> set[str]:
    return {value.upper() for value in _values(values)}


def _contains(text: str, value: str) -> bool:
    """An alphanumeric identifier match with boundaries, not a substring match."""
    value = " ".join(str(value or "").split())
    if not value:
        return False
    return bool(re.search(
        rf"(?<![A-Z0-9]){re.escape(value)}(?![A-Z0-9])",
        " ".join(str(text or "").split()), re.IGNORECASE,
    ))


def _di_hit(code_info: Any, di: str) -> bool:
    wanted = re.sub(r"\D", "", str(di or ""))
    return bool(wanted and re.search(rf"(?<!\d){re.escape(wanted)}(?!\d)", str(code_info or "")))


def _brand_variants(name: str) -> set[str]:
    text = " ".join(str(name or "").split()).lower()
    if not text:
        return set()
    pieces = [piece.strip("¿?.,;:()[]") for piece in text.replace("(", " ").replace(")", " ").split()]
    pieces = [piece for piece in pieces if piece]
    variants = {text, " ".join(pieces)}
    if len(pieces) >= 2:
        variants.add(" ".join(pieces[:2]))
    if pieces and len(pieces[0]) >= 5:
        variants.add(pieces[0])
    return {value for value in variants if len(value) >= 5}


def _brand_hit(brand: str, text: str) -> bool:
    lowered = " ".join(str(text or "").split()).lower()
    return any(variant in lowered for variant in _brand_variants(brand))


def _company_hit(company: str, *texts: str) -> bool:
    raw = " ".join(str(company or "").split())
    candidates = [raw, raw.split(",")[0].strip()]
    words = raw.split()
    if words and len(words[0]) >= 6:
        candidates.append(words[0])
    haystack = " ".join(str(text or "").lower() for text in texts)
    return any(len(candidate) >= 6 and candidate.lower() in haystack for candidate in candidates)


def _submissions(payload: Mapping[str, Any]) -> set[str]:
    """Only the recall row's top-level submission arrays are record-level evidence.

    Nested openfda.pma_number is product-code enrichment and can name several unrelated PMAs;
    it is deliberately not read here.
    """
    return _upper(payload.get("k_numbers")) | _upper(payload.get("pma_numbers"))


def _other_model_variant(text: str, models: Sequence[str]) -> str:
    """Find an explicit sibling such as EC3DT45L when the subject is EC3DT45C.

    The rule is intentionally narrow: a long alphanumeric stem ending in a digit and one
    variant letter. It does not strip arbitrary digits or words from product names.
    """
    for model in models:
        match = re.fullmatch(r"\s*([A-Z0-9-]*[A-Z]\w*\d)([A-Z])\s*", model.upper())
        if not match or len(match.group(1)) < 6:
            continue
        stem, current_suffix = match.groups()
        for found in re.finditer(rf"(?<![A-Z0-9]){re.escape(stem)}([A-Z])(?![A-Z0-9])", text.upper()):
            if found.group(1) != current_suffix:
                return stem + found.group(1)
    return ""


def classify_recall(
    payload: Mapping[str, Any], subject: Mapping[str, Any], *, event_title: str = "",
) -> tuple[str | None, str]:
    """Return (relation, human-readable match basis) for one FDA recall product record."""
    description = str(payload.get("product_description") or "")
    code_info = str(payload.get("code_info") or "")
    official_text = "\n".join((description, code_info))
    models = _values(subject.get("models") or subject.get("model_numbers"))
    di = str(subject.get("di") or "").strip()
    subject_submissions = _upper(subject.get("submissions"))
    matched_submissions = sorted(subject_submissions & _submissions(payload))
    subject_codes = _upper(subject.get("product_codes"))
    recall_code = str(payload.get("product_code") or "").strip().upper()
    code_hit = bool(recall_code and recall_code in subject_codes)
    brand = str(subject.get("brand") or "")
    company = str(subject.get("company") or "")
    brand_hit = _brand_hit(brand, official_text)
    company_hit = _company_hit(company, str(payload.get("recalling_firm") or ""), event_title)

    matched_model = next((model for model in models if _contains(official_text, model)), "")
    if di and _di_hit(code_info, di):
        if matched_model:
            return DIRECT_MODEL, f"当前型号 {matched_model} 与 DI {di} 均与 FDA 记录精确一致"
        return DIRECT_MODEL, f"当前 DI {di} 与 FDA 受影响信息精确一致"
    if matched_model:
        return DIRECT_MODEL, f"当前型号 {matched_model} 在 FDA 产品记录中精确出现"

    other_model = _other_model_variant(official_text, models)
    if other_model and (code_hit or matched_submissions or brand_hit):
        return PLATFORM_OTHER_MODEL, (
            f"FDA 记录点名 {other_model}，不是当前型号；仅保留同平台背景"
        )

    accessory = _ACCESSORY.search(description)
    if accessory and (matched_submissions or brand_hit):
        evidence = "、".join(matched_submissions) if matched_submissions else brand
        return ACCESSORY_OR_CONSUMABLE, (
            f"{evidence} 与记录相符，但受影响对象是{accessory.group(0)}，不是全部主机"
        )

    if matched_submissions and (not models or brand_hit):
        if models:
            return DIRECT_MODEL, "、".join(matched_submissions) + " 与当前提交号精确一致"
        return DIRECT_MODEL, "、".join(matched_submissions) + " 精确关联当前批文；未进一步限定型号"
    if brand_hit:
        return UNCONFIRMED, "召回产品文本与品牌相符，但缺少当前型号或 DI 的精确证据"
    if code_hit:
        return CATEGORY_BACKGROUND, f"仅 FDA 产品码 {recall_code} 相同，不能据此认定当前型号受影响"
    if company_hit:
        return FIRM_OTHER_PRODUCT, "仅厂商名称相符，没有当前型号、DI、提交号或产品码证据"
    return None, ""


def classify_maude(
    payload: Mapping[str, Any], subject: Mapping[str, Any], *, event_title: str = "",
) -> tuple[str | None, str]:
    """Classify one MAUDE report without turning a report into causation or a failure rate."""
    brand_in = str(payload.get("brand_name") or "")
    official_text = "\n".join(filter(None, (
        brand_in,
        str(payload.get("model_number") or ""),
        str(payload.get("catalog_number") or ""),
    )))
    models = _values(subject.get("models") or subject.get("model_numbers"))
    for model in models:
        if _contains(official_text, model):
            return DIRECT_MODEL, f"MAUDE 报送器械字段精确点名当前型号 {model}；仍只是个案报告"
    other_model = _other_model_variant(official_text, models)
    if other_model:
        return PLATFORM_OTHER_MODEL, f"MAUDE 报送字段点名 {other_model}，不是当前型号"
    brand = str(subject.get("brand") or "")
    source_variants = _brand_variants(brand_in)
    subject_variants = _brand_variants(brand)
    if (brand_in and source_variants & subject_variants) or _brand_hit(brand, event_title):
        return UNCONFIRMED, "MAUDE 品牌写法相符，但缺少型号级确认；个案不证明因果或故障率"
    subject_codes = _upper(subject.get("product_codes"))
    code = str(payload.get("product_code") or "").strip().upper()
    if code and code in subject_codes:
        return CATEGORY_BACKGROUND, f"MAUDE 仅产品码 {code} 相同，未确认到当前型号"
    if _company_hit(str(subject.get("company") or ""), str(payload.get("manufacturer_d_name") or ""), event_title):
        return FIRM_OTHER_PRODUCT, "MAUDE 仅厂商名称相符，未确认到当前型号"
    return None, ""
