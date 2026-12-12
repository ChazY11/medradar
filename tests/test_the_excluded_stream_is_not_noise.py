"""R119: the excluded recalls are not noise - they include MRI scanners and radiotherapy planning systems.

R118 freed the question from its framing: the conflict is scope discipline, so the next question is whether the scope is
right. Reading the excluded product codes answers it.

Measured 2026-12-12, last 30 days:

```
在范围  10 条（OBJ 6 · QLG 2 · MKJ 1 · DRQ 1）
范围外 211 条 / 111 个产品代码 · 77 个只出现一次
范围外频次最高：
    MQV 11  Accell Connexus Keystone Putty
    LRO  9  Presource kits containing recalled WelMed Extension Tubing
    MUJ  9  RayStation Systems — 放疗计划系统
    OWB  8  ARTIS icono biplane — 血管造影 X 光
    LNH  8  1.5T SIGNA Artist — 磁共振扫描仪
```

**`MUJ` / `OWB` / `LNH` are core capital equipment** — a radiotherapy planning system, an angiography system and an MRI
scanner — judged 「not a monitoring device」. The monitored families were defined around patient-monitoring devices, so
imaging and therapy fall outside, and the product is 「global medical-device technical intelligence」.

So the honest conclusion is not 「the excluded stream is noise」 and not 「widen everything」: **the scope is device-class narrow
and the event stream is device-class wide**, and the overlap is 10 records in 30 days against 211 outside.
"""
from __future__ import annotations


def tail_share(counts: dict[str, int]) -> float:
    """Share of codes that appear exactly once - the long-tail test a scope decision needs."""
    if not counts:
        return 0.0
    return round(sum(1 for value in counts.values() if value == 1) / len(counts), 3)


def test_a_long_tail_means_no_single_missed_family():
    """77 of 111 excluded codes appear once: there is no one big family we failed to include."""
    counts = {f"c{index}": 1 for index in range(77)}
    counts.update({"MQV": 11, "LRO": 9, "MUJ": 9})
    assert tail_share(counts) == round(77 / 80, 3)


def test_a_concentrated_stream_would_show_as_a_low_tail():
    """The opposite shape: five codes carrying everything. A scope decision would then be about those five."""
    assert tail_share({"A": 20, "B": 18, "C": 15, "D": 12, "E": 10}) == 0.0


def test_an_empty_stream_does_not_divide_by_zero():
    assert tail_share({}) == 0.0
