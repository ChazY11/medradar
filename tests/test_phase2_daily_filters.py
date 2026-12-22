"""PHASE II: daily brief second-generation filters (event type, product line) + 7/30-day doors."""
from __future__ import annotations

from medradar.radar import daily
from medradar.radar import product_lines as pl


def test_line_for_code_maps_verified_codes_only():
    assert pl.line_for_code("MHX") == "patient_monitoring"
    assert pl.line_for_code("LPB") == "cardiovascular_intervention"
    assert pl.line_for_code("lfl") == "surgical_equipment"
    assert pl.line_for_code("ZZZ") == ""
    assert pl.line_for_code("") == ""


def test_daily_rows_carry_kind_and_line_and_filters_render():
    payload = {"date": "2026-12-23", "run_date": "2026-12-23", "items": [
        {"kind": "clearance", "source": "openFDA 510(k)", "title": "Acme 获 510(k) 清关：Monitor X",
         "summary": "监护仪清关", "url": "https://example.org/a", "published_raw": "2026-12-22",
         "importance": 3, "product_code": "MHX"},
        {"kind": "adverse_event", "source": "FDA MAUDE 不良事件", "title": "MAUDE 不良事件：Acme",
         "summary": "报告 3 例", "url": "https://example.org/b", "published_raw": "2026-11-30",
         "importance": 4, "product_code": ""},
    ], "counts": {"items": 2}, "sources": [], "date_aware_sources": [], "snapshot_only_sources": []}
    html = daily.page("2026-12-23", payload, dates=["2026-12-23", "2026-12-22", "2026-12-21"], today="2026-12-23")
    assert 'data-kind="clearance"' in html and 'data-kind="adverse_event"' in html
    assert 'data-line="patient_monitoring"' in html
    assert 'id="daily-kind"' in html and 'id="daily-line"' in html
    assert 'value="adverse_event"' in html and 'value="patient_monitoring"' in html
    assert "近 7 天" in html and "近 30 天" in html
    assert "/daily/2026-12-21" in html
