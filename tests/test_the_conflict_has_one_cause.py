"""R118: the disagreement is not admission over-refusing - it is the event builder not consulting admission.

R116 left an open question: are the 470 conflicts admission being too strict, or the event path ignoring it? Classifying
the admission reasons answers it in one table:

```
事件类型 × 准入判定（扫描 2,000 条事件）
    regulatory_approval  unknown 820 · in-scope 10 · other 6
    safety_event         out-of-scope product code 464 · in-scope 9
    procurement_award    unknown 17 · patent unknown 12 · investment unknown 5 · acquisition unknown 1
```

**464 of 473 safety events (98%) are recalls whose product code is outside the monitored families** — admission said
`OUT_OF_SCOPE` with the code named in the reason (`recall_screen.basis = OUT_OF_SCOPE`, `code: KLE`), and the event was
published anyway. So the answer is the second one: **admission is applying scope discipline; the event path does not read
it.**

A second fact falls out of the same table: `regulatory_approval unknown 820` — those events' records never entered
`admission_current` at all, so for approvals there is no admission verdict to disagree with.

**Whether out-of-scope recalls should be published is a product decision, not a measurement** — what this round fixes is
that the question can now be asked with numbers: 9 in-scope against 464 out-of-scope.
"""
from __future__ import annotations

from tools.ops.admission_disagreement import _reason_kind, records_in


def test_an_out_of_scope_product_code_is_named_as_such():
    reason = ('["not a monitoring device: the product code is not a monitored family and the official'
              ' text names no monitoring device or measurement"]')
    assert _reason_kind(reason) == "out-of-scope product code"


def test_a_clinical_prediction_study_is_named_separately():
    assert _reason_kind('["clinical prediction/risk study, not a monitoring technology"]') == \
        "clinical prediction study"


def test_a_duplicate_and_an_insufficient_evidence_verdict_are_distinguishable():
    assert _reason_kind('["duplicate of an existing observation"]') == "duplicate"
    assert _reason_kind('["insufficient evidence for a material change"]') == "insufficient evidence"


def test_an_unrecognised_reason_is_other_rather_than_guessed():
    assert _reason_kind("") == "other"
    assert _reason_kind('["something we have never seen"]') == "other"


def test_the_record_number_still_joins_the_two_layers():
    assert records_in('{"source_record_id": "recall:Z-0573-2027"}') == {"Z-0573-2027"}
