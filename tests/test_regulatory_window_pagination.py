"""Regression: regulatory.collect_endpoint must page through the whole window."""
from datetime import date

from medradar.intelligence.events import regulatory

def test_collect_endpoint_pages_until_exhausted(monkeypatch):
    calls = []
    pages = {0: [{"k_number": "K1", "decision_date": "2026-12-05"}], 1: [{"k_number": "K2", "decision_date": "2026-12-04"}]}
    def fake(endpoint, date_field, start, end, *, limit=50, skip=0, timeout=45.0):
        calls.append(skip)
        return pages.get(skip, [])
    monkeypatch.setattr(regulatory, "_query", fake)
    result = regulatory.collect_endpoint("510k", "decision_date", days=60, limit=1, today=date(2026, 12, 20))
    assert [r["k_number"] for r in result.rows] == ["K1", "K2"]
    assert result.frontier == "2026-12-05"
    assert calls == [0, 1, 2]
