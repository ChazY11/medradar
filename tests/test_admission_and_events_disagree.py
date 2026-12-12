"""R116: the 36 recalls reach the event stream - and the admission layer has already called them irrelevant.

Two measurements on the same 36 records R115 fetched:

```
观测 → 事件：36 / 36 都生成了 safety_event
            例 Z-0573-2027 → 2026-12-08 · Focus Medical 召回 NaturaLase CO2
准入 → 决策：36 / 36 都是 EXCLUDED / LOW_RELEVANCE
```

So the pipeline is not broken: **the fetch was the only missing step.** But the two subsystems disagree about the same
records, and measured across the whole ledger the disagreement is not a corner case:

```
准入与事件的分歧 · 扫描事件 2,000 条 · 已知记录 84,231 个
  一致（非 EXCLUDED 且有事件）19 · 冲突（EXCLUDED 却有事件）470 · 事件引用了库里没有的记录 855
```

470 events are published for records the admission layer excluded. Either admission is over-refusing (we are publishing
noise) or the event builder ignores admission (we are dropping safety signals from the assessment path). This tool does
not adjudicate - it counts, and it names samples so the next round can look at both sides.
"""
from __future__ import annotations

from tools.ops.admission_disagreement import normalise, records_in


def test_a_record_number_is_normalised_the_same_way_on_both_sides():
    assert normalise("recall:Z-0573-2027") == "Z-0573-2027"
    assert normalise("z-0573-2027") == "Z-0573-2027"


def test_records_are_read_out_of_evidence_json():
    text = ('[{"url": "https://api.fda.gov/device/recall.json?search=product_res_number:Z-0637-2027",'
            ' "source_type": "openfda_recall"}]')
    assert records_in(text) == {"Z-0637-2027"}


def test_a_510k_number_and_a_recall_number_are_both_recognised():
    assert records_in("K253508 and P970004/S458") == {"K253508", "P970004"}


def test_empty_evidence_yields_no_records_rather_than_raising():
    assert records_in("") == set()
    assert records_in(None) == set()
