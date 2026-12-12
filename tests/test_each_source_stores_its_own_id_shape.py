"""R124: the PMA ids carry the supplement after a colon - matching them cuts the unbacked count by 144.

R123's exact canonical match was right for 510(k) (that source holds **zero** observations) and too strict for PMA, whose
observations store the supplement inside the id:

```
pma:P940015:S052      ← what `openfda_pma` actually stores
pma:P970004           ← what an event's number looked like after R123's normalisation
```

So `pma:P970004` could never match `pma:P970004:S458`. Adding the colon form as a **prefix** (not a fuzzy match) gives:

```
R123 有底层观测  11 · 没有 531
R124 有底层观测 155 · 没有 387 · 没有的事件按来源：openfda_510k 314 · openfda_pma 73
```

**144 PMA events were never missing** — the identifier's shape was. That is the same lesson as R123 in the other direction:
**exact matching is only correct when you know the stored form**, and each source stores its own.

The 314 510(k) events stay unbacked, and that is now a **measured absence rather than a format question**: `openfda_510k`
holds no observations at all.
"""
from __future__ import annotations

from tools.ops.event_backing import canonical_ids, supplement_prefixes


def test_a_pma_number_gets_a_colon_prefix_for_its_supplements():
    assert supplement_prefixes("P970004") == ["pma:P970004:"]


def test_only_pma_numbers_get_that_prefix():
    """A 510(k) id has no supplement form; inventing one would match unrelated rows."""
    assert supplement_prefixes("K260712") == []


def test_a_too_short_record_yields_no_prefix():
    assert supplement_prefixes("P97") == []
    assert supplement_prefixes("") == []


def test_the_exact_form_is_still_tried_first():
    """A row stored without a supplement must still be found before the prefix search runs."""
    assert canonical_ids("P970004")[0] == "pma:P970004"
