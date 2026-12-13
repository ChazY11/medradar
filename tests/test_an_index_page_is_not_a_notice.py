"""R132: 38 of 42 MHRA events shared one key - because they cite a weekly index page.

Measured on production 2026-12-13:

```
MHRA 事件 42 条 · 指向索引页 38 · 指向单条公告 4
  field-safety-notices-30-november-to-4-december-2026#arrow-inte…
  field-safety-notices-30-november-to-4-december-2026#bs-medical…
  field-safety-notices-23-to-27-november-2026#icu-medica…
```

The notice is distinguished only by the **URL fragment**. Taking the last path segment made 38 different notices look like one
record - they would all collapse onto `field-safety-notices-30-november-to-4-december-2026`.

The key now prefers the fragment and falls back to the slug, so each notice is distinguishable. **It still will not pair with
the observation lane**, whose MHRA ids are numeric (`41397028`) - that gap needs the alert's own reference number in the
evidence, and the tool reports it as unpaired rather than inventing a mapping.
"""
from __future__ import annotations

from tools.ops.event_keys import record_key

INDEX = ('[{"url": "https://www.gov.uk/drug-device-alerts/'
         'field-safety-notices-30-november-to-4-december-2026#arrow-intellispace"}]\n')


def test_two_notices_on_the_same_index_page_get_different_keys():
    first = record_key(INDEX, "", "mhra_fsn")
    second = record_key(INDEX.replace("arrow-intellispace", "bs-medical"), "", "mhra_fsn")
    assert first != second, "同一索引页上的两条公告必须可区分"
    assert first == ("MHRA", "arrow-intellispace")
    assert second == ("MHRA", "bs-medical")


def test_a_standalone_alert_without_a_fragment_still_uses_its_slug():
    evidence = '[{"url": "https://www.gov.uk/drug-device-alerts/steriflush-prefilled-syringes"}]\n'
    assert record_key(evidence, "", "mhra_alerts") == ("MHRA", "steriflush-prefilled-syringes")


def test_the_index_page_url_alone_still_yields_the_index_slug():
    """No fragment means the evidence really is only the listing - that is a source-quality defect, not a key bug."""
    evidence = '[{"url": "https://www.gov.uk/drug-device-alerts/field-safety-notices-30-november-2026"}]\n'
    assert record_key(evidence, "", "mhra_fsn") == ("MHRA", "field-safety-notices-30-november-2026")
