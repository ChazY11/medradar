"""R129: pairing on the per-source keys - and one key shape fixed on the spot (BfArM 0 -> 24).

R128 gave 331 of 342 safety events a record key. Using those keys to pair events with observations splits the remainders
into two kinds, which is the point:

```
配对前  已配对 159 · 未配对 183
       已配对：FDA 132 · MHRA 26 · MAUDE 1
       未配对：MAUDE 129 · BfArM 24 · MHRA 16 · (no key) 11 · HealthCanada 3

配对后  已配对 183 · 未配对 159      ← BfArM 24 条由 0 变 24
```

**BfArM was a key shape, not a coverage gap.** The observation lane stores the bare Kundeninfo number (`33149-26`), and
`record_key()` was returning `54286-26/09/2026` — the number plus month and year, which could never match. That is the
third time in four rounds that the same class appeared: **a comparison that fails for a reason unrelated to the question.**

**MAUDE's 129 are a different kind**: `openfda_maude` holds 34,722 observations whose `official_identifier` values are 3–8
digits (131 · 4359620 · 51422329), while the events carry 8-digit 2026 report keys (50086458 …) — **intersection 1**. Same
source, same field, different era: the observations were laid down from the oldest records.

**MHRA 16 and Health Canada 3 are a third kind** — the observation lane keys them by internal ids (`41397028`, `NID:82214`)
that the event's URL slug cannot produce. Pairing those requires the alert's own reference number, which the evidence does
not currently carry; the tool reports them as unpaired rather than guessing a mapping.
"""
from __future__ import annotations

from tools.ops.event_keys import record_key


def test_the_bfarm_key_is_the_bare_number_the_observation_lane_stores():
    """`bfarm_fsn.source_record_id` looks like `33149-26`; adding month and year made 24 events unmatchable."""
    scheme, key = record_key(
        '[{"url": "https://www.bfarm.de/SharedDocs/Kundeninfos/DE/09/2026/54286-26_kundeninfo_de.html"}]',
        "", "bfarm_fsn")
    assert (scheme, key) == ("BfArM", "54286-26")


def test_the_key_contains_no_month_or_year_segment():
    _, key = record_key('[{"url": "https://www.bfarm.de/x/DE/17/2026/46696-26_kundeninfo_de.html"}]',
                        "", "bfarm_fsn")
    assert "/" not in key
    assert key == "46696-26"
