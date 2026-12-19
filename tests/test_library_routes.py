"""HERMES Research Center routes: `/library`, report detail, assets, nav and alpha gate."""
from __future__ import annotations
import json
from pathlib import Path
import pytest
try:
    from fastapi.testclient import TestClient
except ModuleNotFoundError:  # pragma: no cover
    TestClient = None

from medradar.radar import library_pages, alpha_gate

def _client(tmp_path: Path):
    if TestClient is None:
        pytest.skip('fastapi is not installed (optional product extra)')
    from medradar.radar.api import RadarService
    from medradar.radar.pages import pages_router
    service = RadarService(str(tmp_path))
    return TestClient(pages_router(service))

def test_package_data_has_released_d_library():
    manifest = library_pages.load_manifest()
    assert not manifest.get('missing') and not manifest.get('error')
    ids = {r['id'] for r in manifest['reports']}
    assert {'D01', 'D10'} <= ids
    assert (library_pages.DEFAULT_ROOT / 'reports/D01.html').is_file()
    assert (library_pages.DEFAULT_ROOT / 'assets/D01-architecture.svg').is_file()

def test_library_index_route_renders_reports_and_nav(tmp_path):
    client = _client(tmp_path)
    res = client.get('/library')
    assert res.status_code == 200
    html = res.text
    assert 'MedRadar Research 研究中心' in html
    assert 'href="/library/D01"' in html and 'Voluson' in html
    assert 'href="/library" class="on">研究中心</a>' in html
    assert res.headers.get('content-type', '').startswith('text/html')

def test_library_index_filters_by_query_and_track(tmp_path):
    client = _client(tmp_path)
    res = client.get('/library', params={'q': 'K262393'})
    assert res.status_code == 200
    assert 'D01' in res.text and 'D02' not in res.text
    res2 = client.get('/library', params={'track': 'D', 'q': 'K262393'})
    assert res2.status_code == 200 and 'Voluson' in res2.text
    res3 = client.get('/library', params={'track': 'C'})
    assert res3.status_code == 200 and '没有匹配的已发布报告' in res3.text
    res4 = client.get('/library', params={'track': 'B'})
    assert res4.status_code == 200 and 'B01' in res4.text and 'FARAPULSE' in res4.text

def test_library_report_detail_and_unknown_id(tmp_path):
    client = _client(tmp_path)
    res = client.get('/library/D01')
    assert res.status_code == 200
    html = res.text
    for needle in ['Voluson 技术演进', 'id="evidence"', 'id="limitations"', 'href="/library"', '/library/assets/assets/D01-architecture.svg', '/library/assets/pdf/D01.pdf']:
        assert needle in html, needle
    miss = client.get('/library/DOES-NOT-EXIST')
    assert miss.status_code == 414 and '返回研究中心' in miss.text

def test_library_asset_route_serves_svg_and_rejects_bad_paths(tmp_path):
    client = _client(tmp_path)
    ok = client.get('/library/assets/assets/D01-architecture.svg')
    assert ok.status_code == 200
    assert ok.headers.get('content-type', '').startswith('image/svg+xml')
    assert '<svg' in ok.text
    for bad in ['/library/assets/manifest.json', '/library/assets/reports/D01.html', '/library/assets/assets/nope.svg', '/library/assets/..%2fmanifest.json']:
        res = client.get(bad)
        assert res.status_code in (404, 400, 307), (bad, res.status_code)

def test_library_pdf_asset_route(tmp_path):
    client = _client(tmp_path)
    res = client.get('/library/assets/pdf/D01.pdf')
    assert res.status_code == 200
    assert res.headers.get('content-type', '').startswith('application/pdf')
    assert res.content.startswith(b'%PDF')


def test_library_has_all_published_reports_and_assets(tmp_path):
    client = _client(tmp_path)
    idx = client.get('/library')
    assert idx.status_code == 200 and idx.text.count('class="report-item"') >= 41
    assert idx.text.count('class="report-item"') == len(library_pages.load_manifest()['reports'])
    assert 'A01' in idx.text and 'B01' in idx.text and 'E01' in idx.text
    a = client.get('/library/A01')
    assert a.status_code == 200 and '/library/assets/assets/A01_system.svg' in a.text
    apdf = client.get('/library/assets/pdf/A01.pdf')
    assert apdf.status_code == 200 and apdf.content.startswith(b'%PDF')
    a4 = client.get('/library/A04')
    assert a4.status_code == 200 and '/library/assets/assets/A04_ecosystem.svg' in a4.text
    assert client.get('/library/assets/pdf/A04.pdf').status_code == 200
    b = client.get('/library/B01')
    assert b.status_code == 200 and '/library/assets/assets/B01_' in b.text
    e = client.get('/library/E01')
    assert e.status_code == 200 and '/library/assets/assets/E01_r01_capital_map.png' in e.text
    png = client.get('/library/assets/assets/E01_r01_capital_map.png')
    assert png.status_code == 200 and png.headers.get('content-type', '').startswith('image/png')
    pdf = client.get('/library/assets/pdf/B01.pdf')
    assert pdf.status_code == 200 and pdf.content.startswith(b'%PDF')


def test_alpha_gate_and_theme_include_library():
    assert '/library' in alpha_gate.PUBLIC_PAGES and '/library/' in alpha_gate.PUBLIC_PAGES
    assert '/library/' in alpha_gate.PUBLIC_PREFIXES
    from medradar.radar.theme import CSS
    assert '.library-layout' in CSS and '.library-toc' in CSS

