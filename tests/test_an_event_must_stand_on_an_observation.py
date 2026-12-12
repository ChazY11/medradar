"""R122: 387 approval events stand on nothing we can audit - the event outlives its evidence.

R118 found 820 approval events with no admission verdict and left the reason open. This asks one level lower: is there an
observation underneath the event at all?

Measured 2026-12-12:

```
regulatory_approval 事件 606 条 · 有底层观测 155 · 没有 387 · 编号都读不出 64
  没有的事件按来源：openfda_510k 314 · openfda_pma 73
  样本：K260652 Covalon 获 510(k) 清关 · K261696 Siemens 获 510(k) 清关 · K261305 MICSI-PET

safety_event 277 条 · 有底层观测 133 · 没有 0 · 编号读不出 144
```

**So the answer to R118 is not 「准入漏跑」: for 387 approvals there is no observation, therefore no admission verdict and no
reviewable evidence row.** The event lanes and the observation lane have separate sources and never cross-check each other.

`safety_event` shows the healthy shape by contrast — **0 events without an observation** — which is what makes the 387 a
specific fault rather than a general one: the recall lane is backed, the clearance lane is not.
"""
from __future__ import annotations

from tools.ops.event_backing import first_record


def test_a_record_number_is_read_from_the_evidence_first():
    assert first_record('{"url": "...product_res_number:Z-0637-2027"}', "") == "Z-0637-2027"


def test_a_record_number_is_read_from_the_title_when_the_evidence_has_none():
    assert first_record("", "Siemens 获 510(k) 清关 K261696：ACUSON") == "K261696"


def test_an_event_with_no_number_is_counted_separately_not_as_unbacked():
    """64 approvals carry no readable number at all; folding them into 「没有底层观测」 would overstate the fault."""
    assert first_record("no number here", "") is None


def test_a_pma_supplement_number_is_recognised():
    assert first_record("Medtronic 获 PMA 批准 P970004/S458：InterStim") == "P970004"
