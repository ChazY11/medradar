"""Category-balanced candidate selection for the home event feed.

The events table receives bulk safety/MAUDE rows whose first_detected_at all fall in the same
24-hour window as slower product/company news. A global arrival-order LIMIT therefore returns
200 safety rows and hides every product launch / acquisition / patent. Selection happens here
after the full window has been queried, de-duplicated and off-topic filtered:
each event_type maps to one reader-facing bucket; candidates are ranked inside each bucket by
importance, confidence, then recency; every non-empty bucket receives a quota of top candidates
before remaining slots are filled by global importance. Empty buckets stay empty.
"""
from __future__ import annotations

from typing import Any, Iterable, Mapping, Sequence

GROUP_ORDER = ("product", "regulatory", "corporate", "clinical", "safety", "patent", "other")

_TYPE_GROUP = {
    "product_launch": "product", "product_clearance": "product",
    "new_product": "product", "new_model": "product", "product_upgrade": "product",
    "regulatory_approval": "regulatory", "regulatory_clearance": "regulatory",
    "fda_510k_clearance": "regulatory", "fda_pma_approval": "regulatory",
    "fda_de_novo": "regulatory", "510k": "regulatory", "pma": "regulatory",
    "corporate_change": "corporate", "acquisition": "corporate", "investment": "corporate",
    "licensing": "corporate", "financing": "corporate", "partnership": "corporate",
    "procurement_award": "corporate",
    "clinical_result": "clinical", "clinical_trial_started": "clinical",
    "clinical_trial_results": "clinical", "clinical_trial_status_change": "clinical",
    "clinical_trial": "clinical",
    "safety_event": "safety", "product_recall": "safety", "safety_alert": "safety",
    "adverse_event_signal": "safety", "recall": "safety",
    "patent": "patent", "patent_grant": "patent", "patent_publication": "patent",
}


def group_of(event_type: Any) -> str:
    return _TYPE_GROUP.get(str(event_type or ""), "other")


def _importance(item: Mapping[str, Any]) -> float:
    try:
        return float(item.get("importance") or 0)
    except (TypeError, ValueError):
        return 0.0


def _confidence(item: Mapping[str, Any]) -> float:
    try:
        return float(item.get("confidence") or 0)
    except (TypeError, ValueError):
        return 0.0


def rank_key(item: Mapping[str, Any]) -> tuple[Any, ...]:
    """Higher is better: importance, confidence, detection time, event date."""
    return (_importance(item), _confidence(item), str(item.get("detected_at") or ""),
            str(item.get("date") or ""), str(item.get("event_id") or ""))


def _ordered_bucket(bucket: Sequence[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    return sorted(bucket, key=rank_key, reverse=True)


def select_balanced(items: Iterable[Mapping[str, Any]], limit: int) -> list[Mapping[str, Any]]:
    """Pick at most limit candidates across buckets without letting one type monopolise."""
    limit = max(0, int(limit or 0))
    if limit == 0:
        return []
    buckets: dict[str, list[Mapping[str, Any]]] = {g: [] for g in GROUP_ORDER}
    for item in items:
        buckets[group_of(item.get("event_type"))].append(item)
    for g in buckets:
        buckets[g] = _ordered_bucket(buckets[g])
    nonempty = [g for g in GROUP_ORDER if buckets[g]]
    if not nonempty:
        return []
    quota = max(8, limit // len(nonempty))
    picked: list[Mapping[str, Any]] = []
    consumed: dict[str, int] = {}
    for g in nonempty:
        take = min(quota, len(buckets[g]), limit - len(picked))
        picked.extend(buckets[g][:take])
        consumed[g] = take
    leftovers: list[Mapping[str, Any]] = []
    for g in GROUP_ORDER:
        leftovers.extend(buckets[g][consumed.get(g, 0):])
    if len(picked) < limit:
        picked.extend(sorted(leftovers, key=rank_key, reverse=True)[: limit - len(picked)])
    order = {g: i for i, g in enumerate(GROUP_ORDER)}
    picked.sort(key=lambda it: (order.get(group_of(it.get("event_type")), 99),
                                -_importance(it), -_confidence(it),
                                str(it.get("detected_at") or ""), str(it.get("event_id") or "")))
    return picked[:limit]
