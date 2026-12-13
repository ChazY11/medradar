"""R128: 「编号读不出」 was one regex applied to six sources, not an absence of identifiers.

R122 counted 144 safety events with no readable record number and treated it as a defect in the events. Reading what the
evidence actually carries shows the defect was in the reader:

```
source_id             what the evidence carries
openfda_maude         mdr_report_key:50086458                ← 8 位数字，无字母
bfarm_fsn             .../2026/54286-26_kundeninfo_de.html   ← BfArM 编号
mhra_fsn / alerts     gov.uk 路径末段
health_canada         recalls-rappels 路径末段
```

A `[PKZ]-?\\d{4,7}` pattern matches none of them. Deriving a key **per source family** gives, measured on production:

```
safety_event        342 条 · 有键 331 · 无键 11  · 分布 FDA 132 · MAUDE 130 · MHRA 42 · BfArM 24 · HealthCanada 3
regulatory_approval 606 条 · 有键 542 · 无键 64  · 分布 FDA 542
```

**209 unreadable safety events → 11.** The remaining 11 are the honest remainder: sources whose alert carries no identifier
in the evidence at all, and the extractor returns `(None, None)` rather than inventing one.
"""
from __future__ import annotations

from tools.ops.event_keys import record_key


def test_a_maude_mdr_key_is_not_a_fda_device_number():
    """The MDR key is eight digits with no letter; the old K/P/Z regex could never have matched it."""
    scheme, key = record_key(
        '[{"url": "https://api.fda.gov/device/event.json?search=mdr_report_key:50086458"}]',
        "Medtronic Puerto Rico Operations Co. MDR 50086458（Malfunction）", "openfda_maude")
    assert (scheme, key) == ("MAUDE", "50086458")


def test_a_bfarm_kundeninfo_number_comes_out_of_the_url():
    scheme, key = record_key(
        '[{"url": "https://www.bfarm.de/SharedDocs/Kundeninfos/DE/09/2026/54286-26_kundeninfo_de.html"}]',
        "德国 BfArM · 现场安全通告", "bfarm_fsn")
    assert scheme == "BfArM"
    assert key.startswith("54286-26")


def test_a_gov_uk_alert_uses_its_slug():
    scheme, key = record_key(
        '[{"url": "https://www.gov.uk/drug-device-alerts/nova-biomedical-statstrip"}]',
        "MHRA · 现场安全通告", "mhra_alerts")
    assert (scheme, key) == ("MHRA", "nova-biomedical-statstrip")


def test_a_health_canada_alert_uses_its_slug():
    scheme, key = record_key(
        '[{"url": "https://recalls-rappels.canada.ca/en/alert-recall/counterfeit-laser-hair"}]',
        "Health Canada", "health_canada")
    assert (scheme, key) == ("HealthCanada", "counterfeit-laser-hair")


def test_an_fda_number_still_wins_where_it_exists():
    assert record_key('[{"url": "...product_res_number:Z-0637-2027"}]', "", "openfda_recall") == \
        ("FDA", "Z-0637-2027")


def test_an_unrecognised_shape_returns_nothing_rather_than_a_guess():
    """11 events on production land here; inventing a key would make them look matchable."""
    assert record_key("[]", "no identifier anywhere", "some_source") == (None, None)
    assert record_key("", "", "") == (None, None)
