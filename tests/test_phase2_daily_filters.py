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
         "importance": 3, "product_code": "MHX", "company": "Acme"},
        {"kind": "adverse_event", "source": "FDA MAUDE 不良事件", "title": "MAUDE 不良事件：Acme",
         "summary": "报告 3 例", "url": "https://example.org/b", "published_raw": "2026-11-30",
         "importance": 4, "product_code": "", "company": "Acme"},
    ], "counts": {"items": 2}, "sources": [], "date_aware_sources": [], "snapshot_only_sources": []}
    html = daily.page("2026-12-23", payload, dates=["2026-12-23", "2026-12-22", "2026-12-21"], today="2026-12-23")
    assert 'data-kind="clearance"' in html and 'data-kind="adverse_event"' in html
    assert 'data-line="patient_monitoring"' in html
    assert 'id="daily-kind"' in html and 'id="daily-line"' in html
    assert 'id="daily-company"' in html and 'data-company="Acme"' in html
    assert 'value="adverse_event"' in html and 'value="patient_monitoring"' in html
    assert "近 7 天" in html and "近 30 天" in html
    assert "/daily/2026-12-21" in html


def test_window_page_merges_days_and_links_back(tmp_path):
    import json
    from medradar.radar import daily as _daily
    def brief(day, title, imp, kind="clearance"):
        return {"date": day, "run_date": day, "items": [{"kind": kind, "source": "openFDA 510(k)", "title": title,
                "summary": "摘要", "url": "https://example.org/x", "published_raw": day, "importance": imp}],
                "counts": {"items": 1}, "sources": []}
    for day, title, imp in [("2026-12-23", "Day23 item", 4), ("2026-12-22", "Day22 item", 3), ("2026-12-21", "Day21 item", 5)]:
        (tmp_path / f"{day}.json").write_text(json.dumps(brief(day, title, imp), ensure_ascii=False), encoding="utf-8")
    html = _daily.window_page(7, root=tmp_path)
    assert "每日情报 · 近 7 天" in html
    assert html.index("Day23 item") < html.index("Day22 item") < html.index("Day21 item")
    assert "/daily/2026-12-23" in html and "/daily/window?days=30" in html
    assert "共 3 条" in html
    html30 = _daily.window_page(30, root=tmp_path)
    assert "近 30 天" in html30
