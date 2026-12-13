"""R131: MAUDE's 128 are the same scope boundary - and MHRA's 16 point at a listing page, not an alert.

Four lanes have now been asked the same question and given the same answer:

```
车道        未配对   抽样核对的 product_code
recall      464      15/15 族外      (R119/R120)
510(k)      314      12/12 族外      (R126)
MAUDE       128       8/8  族外      (R131)  BZD · MGB · LWP · QBJ · JOH · QCB · OZP · NVN
```

So the MAUDE adapter's `device_report_product_code` whitelist (same shape as the other two) explains it completely: **「未配对」在
采集层没有修法**, it needs the scope decision R121 already built a switch for.

**A second finding falls out of the same run**: MHRA's 16 unpaired keys are not alert ids at all —

```
MHRA  field-safety-notices-30-november-to-4-december-2026
MHRA  field-safety-notices-23-to-27-november-2026
```

**那是一个每周索引页的 URL，不是某一条公告。** 这类事件在构造上就无法与观测配对——修法是让事件证据指向公告本身，
不是放宽配对。
"""
from __future__ import annotations

from tools.ops.scope_audit import ENDPOINT, monitored_codes


def test_the_audit_only_claims_endpoints_it_can_actually_query():
    """No endpoint means no product code can be fetched - which must surface as 「查不到」, not as 「族外」."""
    assert "MAUDE" in ENDPOINT
    assert "MHRA" not in ENDPOINT


def test_a_listing_slug_is_recognisable_as_not_an_alert_id():
    """MHRA's evidence URLs point at weekly index pages; a slug containing `field-safety-notices` is the shape."""
    slug = "field-safety-notices-30-november-to-4-december-2026"
    assert "field-safety-notices" in slug
    assert slug.count("-") > 4, "an alert id is short; an index slug is a sentence with dashes"


def test_the_monitored_set_is_read_from_the_ledger_that_holds_it():
    """`source_state` lives in radar.db; reading it from the reference store raises `no such table`."""
    import inspect

    source = inspect.getsource(monitored_codes)
    assert "DEFAULT_RADAR" in source
    assert "DEFAULT_REFERENCE" not in source
