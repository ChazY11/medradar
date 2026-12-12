"""R120: the scope question in one table - 41 recalls a month if imaging and radiotherapy were in scope.

R119 showed the excluded stream is not noise. 「211 excluded in 30 days」 is still not a decidable number, so this groups them
by device class using only the manufacturer's own wording in the title.

Measured 2026-12-12, last 30 days:

```
在范围  10 条（耗材 6 · 监护 2 · 未归类 2）
范围外 211 条：
    耗材      96  45.5%
    unclassified  70  33.2%
    影像      32  15.2%   e.g. Horizon QDR X-Ray Bone Densitometer
    放疗       9   4.3%   e.g. RayStation 6.1.1
    监护       4   1.9%
若纳入影像+放疗：每月多 41 条召回（当前在范围 10 条）
```

**So the decision is not 「widen or not」 in the abstract**: adding imaging and radiotherapy multiplies the recall lane by
**5×** (10 → 51 per 30 days), while 45.5% of what is excluded is consumables — kits, tubing, sutures — which is a different
argument entirely.

**`unclassified` is 33.2% and stays visible rather than being folded into a neighbouring class.** A classifier that guesses
would make the whole table worthless, so `classify()` returns `unclassified` when no keyword matches, and the report prints
it as a row instead of hiding it in a remainder footnote.
"""
from __future__ import annotations

from tools.ops.excluded_by_class import classify


def test_imaging_equipment_is_recognised_from_the_title():
    assert classify("1.5T SIGNA Artist, whole body magnetic resonance scanner") == "影像"
    assert classify("ARTIS icono biplane. Model Number: 11327600") == "影像"
    assert classify("Horizon QDR X-Ray Bone Densitometer") == "影像"


def test_radiotherapy_is_checked_before_imaging():
    """`RayStation` is a treatment planning system, not an imager, and the order of the patterns decides that."""
    assert classify("RayStation Systems: RayStation 6.1.1, radiation therapy treatment planning") == "放疗"


def test_a_monitor_is_not_filed_as_a_consumable():
    assert classify("Brand Name: Patient Monitor Model PM-9000") == "监护"


def test_consumables_are_named_as_such():
    assert classify('Kits containing recalled WelMed Extension Tubing Sets') == "耗材"
    assert classify('18" SZ 5-0 CHRMIC GUT ABS suture') == "耗材"


def test_nothing_matching_is_unclassified_rather_than_guessed():
    """33.2% of the excluded stream lands here on production; a guess would make the table worthless."""
    assert classify("Product Series: CMH Series") == "unclassified"
    assert classify("") == "unclassified"
