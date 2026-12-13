"""R125: the 314 unbacked clearances are available upstream - the gap is ours, and it is 13 records a day.

R124 left 314 unbacked 510(k) events and named the source (`openfda_510k` holds zero observations). The question that
decides who owns the gap is 「上游有没有」, and the answer is measured live:

```
510(k) 采集缺口 · 事件引用但库里没有的记录 314 条 · 抽样核对 12 条
  上游可得 12 · 上游也没有 0 · 核对失败 0

openfda_device: watermark 2026-11-30 · 日跑 records_seen=13 · records_new=0 · 2026 年观测 43 条
```

**So it is a collection gap, not a publication gap**: every sampled number answers `total=1` upstream, while our ingest lane
walks **13 records a day** and adds none.

**The sample is capped at 12 on purpose, and the tool says so in its own output.** 12/12 tells us the direction; it is not
314/314, and the difference between those two claims is exactly the kind of inflation this series keeps having to correct.
A failed check returns `None` and is counted in neither column, so a network problem can never be read as 「上游也没有」.
"""
from __future__ import annotations

from tools.ops.clearance_backlog import K_NUMBER


def test_a_k_number_is_read_from_the_title_or_evidence():
    assert K_NUMBER.search("Siemens 获 510(k) 清关 K261696：ACUSON").group(1) == "K261696"
    assert K_NUMBER.search('{"url": ".../510k.json?search=k_number:K260712"}').group(1) == "K260712"


def test_a_pma_number_is_not_mistaken_for_a_clearance():
    assert K_NUMBER.search("P970004/S458") is None


def test_an_unreadable_event_yields_no_number_rather_than_a_guess():
    assert K_NUMBER.search("some clearance with no number") is None


def test_the_regex_requires_six_digits_so_a_truncated_number_does_not_match():
    assert K_NUMBER.search("K26071") is None
