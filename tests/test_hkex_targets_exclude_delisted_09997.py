"""Phase III source audit: HKEX target 09997 (康基醫療) was privatised/delisted in 2025-12.

HKEX prefix.do returns stockInfo: [] for 09997 / 9997 / 康基醫療, so resolve_stock_id -> None.
Keeping it in TARGETS made every collect() report a 1/10 failure; scan_hkex then never called
note_source_success and source_state accumulated 118 consecutive failures.
"""
from medradar.intelligence.events import hkex


def test_delisted_09997_is_not_a_target():
    assert "09997" not in hkex.TARGETS
    assert len(hkex.TARGETS) == 9


def test_collect_has_no_failures_when_every_target_resolves(monkeypatch):
    monkeypatch.setattr(hkex, "resolve_stock_id", lambda code: 1)
    monkeypatch.setattr(hkex, "announcements", lambda stock_id, **kw: [])
    events, failures = hkex.collect(start="20261201", end="20261229")
    assert failures == {}
    assert events == []
