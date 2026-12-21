"""SHOWCASE-002: homepage real flagship entries and /demo real scenarios."""
from __future__ import annotations

try:
    from medradar.radar import front, flagship_pages
except Exception:  # fastapi is optional in offline suites
    front = None
    flagship_pages = None


def _skip_if_unavailable():
    if front is None:
        import pytest
        pytest.skip("web dependencies missing; showcase HTML tests skipped")


def test_homepage_shows_real_flagships_tasks_and_real_counters():
    _skip_if_unavailable()
    page = front.first_screen(counters=[("设备注册", 5258159), ("事件", 3), ("研究记录", 1)])
    assert page.count('class="home-product-card"') == 3
    for slug, image in (
        ("intellivue-mx850", "/flagship/assets/intellivue-mx850-official.jpg"),
        ("farawave-31mm", "/flagship/assets/farawave-31mm-flower.jpg"),
        ("evita-v800", "/flagship/assets/evita-v800-official.jpg"),
    ):
        assert f'/flagship/{slug}' in page and image in page
        assert f'/flagship/{slug}/report.pdf' in page
    assert page.count('class="home-task"') == 6
    for href in ("/discover?q=", "/scholar?q=", "/search?q=FARAWAVE", "/compare?q=Mindray,Philips", "/device?q=MX850", "/daily"):
        assert href in page
    assert '<b>5,258,159</b>' in page and '<b>3</b>' in page and '<b>1</b>' in page


def test_demo_lists_five_real_scenarios_with_evidence_and_reports():
    _skip_if_unavailable()
    page = front.demo_screen()
    assert page.count('class="demo-card"') == 5
    for sid in ("scene-mx850", "scene-farawave", "scene-evita", "scene-pfa", "scene-myradar"):
        assert f'id="{sid}"' in page
    assert "https://acc.philips.no/healthcare/product/HC866470" in page
    assert "https://www.accessdata.fda.gov/cdrh_docs/pdf23/P230030C.pdf#page=1" in page
    assert "https://www.accessdata.fda.gov/cdrh_docs/pdf25/K253647.pdf#page=4" in page
    assert "https://pmc.ncbi.nlm.nih.gov/articles/PMC13741229/" in page
    for report in (
        "/flagship/intellivue-mx850/report.pdf",
        "/flagship/farawave-31mm/report.pdf",
        "/flagship/evita-v800/report.pdf",
    ):
        assert report in page
    assert 'href="#demo-scenarios"' in page and 'href="/"' in page
    assert 'target="_blank" rel="noopener noreferrer"' in page


def test_public_condition_text_hides_collector_logs_and_localises_labels():
    _skip_if_unavailable()
    raw = "UDI description + official product page. Official product page (acc.philips.no) Specifications section; fetched 2026-12-20 HTTP 200"
    cleaned = flagship_pages._public_condition_text(raw)
    assert "fetched" not in cleaned and "HTTP 200" not in cleaned
    assert "UDI 登记描述" in cleaned and "官方产品页" in cleaned and "规格区" in cleaned


def test_public_telemetry_html_removes_collector_http_logs():
    _skip_if_unavailable()
    raw = '已改用官方页（HTTP 200）。Fetched 2026-12-20 HTTP 200; 2026-12-20 link probe: HTTP 200. 2026-12-20 official page fetch HTTP 200;'
    cleaned = flagship_pages._public_telemetry_html(raw)
    assert 'HTTP 200' not in cleaned and 'Fetched' not in cleaned
    assert '可正常访问' in cleaned and '核实于 2026-12-20' in cleaned
    cleaned2 = flagship_pages._public_telemetry_html('Multiple official locale pages fetched 2026-12-20: articulation 360.')
    assert 'fetched 2026-12-20' not in cleaned2 and '核实于 2026-12-20' in cleaned2
