"""Explicit bounded windows let an approved backfill target Oct 1–20 without widening."""
from __future__ import annotations

from datetime import date

import pytest

from medradar.intelligence.events import regulatory
from medradar.intelligence.events.regulatory import WindowResult
from tools.ops import scan_regulatory as sr


def test_explicit_window_pages_within_bounds_and_does_not_widen(monkeypatch):
    calls = []
    pages = {
        0: [{"k_number": "K1", "decision_date": "2026-10-05"}],
        1: [{"k_number": "K2", "decision_date": "2026-10-20"}],
    }

    def fake(endpoint, date_field, start, end, *, limit=50, skip=0, timeout=45.0):
        calls.append((endpoint, date_field, start, end, limit, skip))
        return pages.get(skip, [])

    monkeypatch.setattr(regulatory, "_query", fake)
    result = regulatory.collect_endpoint(
        "510k", "decision_date", days=7, limit=1, today=date(2026, 12, 30),
        since=date(2026, 10, 1), until=date(2026, 10, 20),
    )
    assert [row["k_number"] for row in result.rows] == ["K1", "K2"]
    assert result.window_days == 20
    assert result.frontier == "2026-10-20"
    assert calls == [
        ("510k", "decision_date", date(2026, 10, 1), date(2026, 10, 20), 1, 0),
        ("510k", "decision_date", date(2026, 10, 1), date(2026, 10, 20), 1, 1),
        ("510k", "decision_date", date(2026, 10, 1), date(2026, 10, 20), 1, 2),
    ]


def test_explicit_empty_window_is_not_replaced_by_a_larger_one(monkeypatch):
    calls = []

    def fake(endpoint, date_field, start, end, *, limit=50, skip=0, timeout=45.0):
        calls.append((start, end, skip))
        return []

    monkeypatch.setattr(regulatory, "_query", fake)
    result = regulatory.collect_endpoint(
        "pma", "decision_date", days=7, limit=999,
        since=date(2026, 10, 1), until=date(2026, 10, 20),
    )
    assert result.rows == [] and result.frontier is None and result.window_days == 20
    assert calls == [(date(2026, 10, 1), date(2026, 10, 20), 0)]


def test_explicit_window_validates_bounds_before_fetching(monkeypatch):
    def fail(*args, **kwargs):
        raise AssertionError("must validate before querying")

    monkeypatch.setattr(regulatory, "_query", fail)
    with pytest.raises(ValueError, match="is after until"):
        regulatory.collect_endpoint("recall", "event_date_posted", since=date(2026, 10, 20),
                                    until=date(2026, 10, 1))
    with pytest.raises(ValueError, match="until requires"):
        regulatory.collect_endpoint("recall", "event_date_posted", until=date(2026, 10, 1))


def test_collect_forwards_explicit_bounds_to_every_endpoint(monkeypatch):
    calls = []

    def fake_collect(endpoint, date_field, *, days=7, limit=50, today=None, since=None, until=None):
        calls.append((endpoint, date_field, since, until))
        return WindowResult(endpoint=endpoint, rows=[], window_days=20, frontier=None)

    monkeypatch.setattr(regulatory, "collect_endpoint", fake_collect)
    events, windows = regulatory.collect(since=date(2026, 10, 1), until=date(2026, 10, 20))
    assert events == [] and len(windows) == 4
    assert calls == [(endpoint, field, date(2026, 10, 1), date(2026, 10, 20))
                     for endpoint, field, *_ in regulatory.SOURCES]


def test_cli_forwards_dates_in_dry_run_and_rejects_partial_range(monkeypatch):
    captured = {}

    def fake_collect(**kwargs):
        captured.update(kwargs)
        return [], []

    monkeypatch.setattr(sr.regulatory, "collect", fake_collect)
    assert sr.main(["--dry", "--since", "2026-10-01", "--until", "2026-10-20"]) == 0
    assert captured["since"] == date(2026, 10, 1)
    assert captured["until"] == date(2026, 10, 20)
    assert captured["days"] == 7 and captured["limit"] == 999
    with pytest.raises(SystemExit) as err:
        sr.main(["--dry", "--until", "2026-10-20"])
    assert err.value.code == 2
    with pytest.raises(SystemExit) as err:
        sr.main(["--dry", "--since", "2026-10-20", "--until", "2026-10-01"])
    assert err.value.code == 2
