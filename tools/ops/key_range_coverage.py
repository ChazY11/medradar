"""R130: the MAUDE lanes cover the same key range - and still miss 128 of 129 records.

R129 said the observation lane was 「laid down from the oldest records」. That was wrong, and the correction is measurable:

```
openfda_maude 观测按 event_at 年份的 mdr 键范围
    2023: 2,006 条 · 50,650,185 – 51,467,339
    2025: 1,352 条 · 50,657,358 – 51,461,803
    2026: 3,011 条 · 50,644,957 – 51,511,674
事件 mdr_report_key: 129 个 · 50,086,458 – 51,500,776
交集 1
```

**时段相同、键区间重叠，但 129 个具体键只对上 1 个。** So this is neither a key-space mismatch nor an era mismatch — it
is a **coverage gap inside a covered range**: the lane holds 34,722 reports spread across the years, and these particular
129 are not among them.

That distinction is what decides the fix: a range problem is a window/ordering change, a gap inside a covered range is a
backfill or a query-filter question. A tool that only reports 「未配对 129」 cannot tell them apart.
"""
from __future__ import annotations

import re

MDR = re.compile(r"^mdr:(\d+)$")


def key_digits(record_id: str) -> int | None:
    match = MDR.match(str(record_id or ""))
    return int(match.group(1)) if match else None


def classify(*, event_keys: list[int], lane_keys: list[int]) -> dict:
    """`(covered_missing, outside_range, in_lane)` for one scheme.

    * `in_lane` - the key is present;
    * `covered_missing` - the lane spans this value but does not hold it (**coverage gap**);
    * `outside_range` - the lane never reaches this value (**window/ordering**).
    """
    present = set(lane_keys)
    low = min(lane_keys) if lane_keys else None
    high = max(lane_keys) if lane_keys else None
    in_lane = covered_missing = outside_range = 0
    for key in event_keys:
        if key in present:
            in_lane += 1
        elif low is not None and high is not None and low <= key <= high:
            covered_missing += 1
        else:
            outside_range += 1
    return {"events": len(event_keys), "in_lane": in_lane,
            "covered_missing": covered_missing, "outside_range": outside_range,
            "lane_low": low, "lane_high": high}
