"""The only table that answers the objective: latency per network, split by phase.

Measured 2026-12-11 (round 303): the per-source table said `openfda_510k` 831 h median and
`uspto_patents` 28,746 h. Read alone, that looks like "our radar is 831 hours slow". It is
not: those are `backfill` events, where the *source itself* publishes late (openFDA updates
weekly, patent grants arrive years after filing). The radar's own speed only exists in `live`.

So the cross table exists to keep two different questions apart:

    live      we saw it happen, and we measured how long after it was said
    backfill  we went and collected history; the gap is the source's cadence, not ours
"""

from __future__ import annotations

from tools.ops.discovery_latency import by_network


def test_phase_is_never_mixed_across_networks():
    samples = [
        {"source": "openfda_510k", "hours": 800.0, "phase": "backfill"},
        {"source": "openfda_510k", "hours": 2.0, "phase": "live"},
    ]
    rows = {(r["network"], r["phase"]): r for r in by_network(samples)}
    assert rows[("C 监管", "backfill")]["median_hours"] == 800.0
    assert rows[("C 监管", "live")]["median_hours"] == 2.0
    assert rows[("C 监管", "live")]["events"] == 1


def test_a_source_maps_to_the_network_the_registry_declares():
    """实测（第 304 轮）：`uspto_patents` 只属 E 知识产权，`openfda_510k` 只属 C 监管，
    `news_prnews_health` 只属 B 媒体。代码支持一个源属多条网络（返回元组），
    但目前注册表里没有这样的源——**断言现实，不假设将来**。
    """
    samples = [{"source": "uspto_patents", "hours": 10.0, "phase": "live"}]
    assert {r["network"] for r in by_network(samples)} == {"E 知识产权"}


def test_an_unknown_source_is_labelled_not_guessed():
    rows = by_network([{"source": "no_such_source", "hours": 1.0, "phase": "live"}])
    assert rows and rows[0]["network"] == "未标注"
