"""R94: two scans that disagree by design - one is too loose to be a verdict, one is narrow enough to act on.

Measured on production 2026-12-12, 20 dossiers labelled `NO_VALUES`:

```
宽松判据的盲区候选：15/20    (含 "79 hours per response"、合金牌号、乱码字节)
表格形状的盲区候选： 2/20    ("0.1 mm to 2.0 mm" 这类区间写法)
```

The loose criterion is **broad on purpose** - it exists to find notations the extractor might miss (`6F`, `0.035"`,
`9 Gauge`), and its 15/20 is therefore not evidence of a gap. The table criterion requires one full line with a label,
a number and a unit, which is why boilerplate prose cannot satisfy it.
"""
from __future__ import annotations

from tools.ops.spec_rule_blindspot import LOOSE, TABLE, inspect_one


def test_the_loose_criterion_sees_the_notations_the_rule_might_miss():
    text = 'catheter 6F over a 0.035" wire, 9 Gauge needle, 145 cm working length'
    hits = LOOSE.findall(text)
    assert any('6F' in hit for hit in hits), hits
    assert any('0.035"' in hit for hit in hits), hits
    assert any('Gauge' in hit for hit in hits), hits


def test_the_table_criterion_requires_a_whole_line():
    in_table = "Same Minimum Bend Radius 8 mm"
    in_prose = "of information is estimated to average 79 hours per response, including"
    assert TABLE.search(in_table) is not None
    assert TABLE.search(in_prose) is None, "boilerplate prose must not qualify as a table row"


def test_a_range_row_counts_as_a_table_row():
    """`0.1 mm to 2.0 mm` is the measured real gap: the rule reads it as a comparison, not two values."""
    assert TABLE.search("sizes 0.1 mm to 0.6 mm") is not None


def test_a_document_with_no_numbers_is_neither_blind_spot_nor_table_gap():
    result = inspect_one({"subject": "K0", "sections": {"indications": "for the treatment of lesions"}})
    assert result["strict"] == 0
    assert result["loose"] == 0
    assert result["table_gap"] is False
