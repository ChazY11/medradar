"""R123: exact canonical matching cuts R122's 「155 backed」 to 11 - the rest was substring luck.

R122 counted an event as backed when its number appeared **anywhere inside** `source_record_id` (`LIKE %K260652%`). R123
matches the canonical forms exactly (`510k:K260652`, `pma:P970004`, `recall:Z-0637-2027`) and the number collapses:

```
LIKE 包含匹配（R122）  有底层观测 155 · 没有 387
规范精确匹配（R123）   有底层观测  11 · 没有 531 · 编号读不出 64
```

So the fault is **worse than R122 reported, not better**: 531 of 606 approval events have no backing observation under any
canonical id. The 144-record difference was substring coincidence — `%K260712%` matching a longer identifier that merely
contains those digits.

**And the 314 510(k) ones are genuinely missing, not a format problem**: `openfda_510k` holds **zero** observations (R122's
source distribution has `openfda_device` 6,945 covering 1976–2026 and no `openfda_510k` at all), so the canonical id
`510k:K260712` simply does not exist to be matched.
"""
from __future__ import annotations

from tools.ops.event_backing import canonical_ids


def test_a_510k_number_gets_its_canonical_identifier():
    assert canonical_ids("K260712") == ["510k:K260712", "K260712"]


def test_a_pma_number_gets_the_pma_prefix():
    assert canonical_ids("P970004") == ["pma:P970004", "P970004"]


def test_a_recall_number_gets_the_recall_prefix():
    assert canonical_ids("z-0637-2027") == ["recall:Z-0637-2027", "Z-0637-2027"]


def test_an_empty_record_yields_no_candidates_rather_than_matching_everything():
    assert canonical_ids("") == []
    assert canonical_ids("   ") == []


def test_the_bare_form_is_kept_so_a_row_stored_without_a_prefix_still_matches():
    """Some sources store the number without a prefix; dropping the bare form would report a false absence."""
    assert "K260712" in canonical_ids("K260712")
