"""Tests for tools/showcase_acceptance.py (SHOWCASE-001 public probe)."""

from tools.showcase_acceptance import ROUTES, QUERIES, page_ok, title_of

def test_showcase_probe_covers_founder_routes_and_queries():
    for p in ['/','/daily','/intel','/library','/research','/device','/compare','/map','/areas','/paper','/lineage','/trials','/sources']:
        assert p in ROUTES
    for new_route in ['/directory','/discover?q=%E7%BE%8E%E6%95%A6%E5%8A%9B%20%E5%90%BB%E5%90%88%E5%99%A8','/code?code=GAG','/radar']:
        assert new_route in ROUTES
    for q in ['美敦力','美敦力 吻合器','强生 超声刀','Medtronic','GE HealthCare','Philips','Mindray','Voluson','K213799','P200029']:
        assert q in QUERIES

def test_page_ok_rejects_error_markers_and_missing_title():
    ok, problems = page_ok({'status': 200, 'bytes': 1000, 'body': '<title>X</title><h1>ok</h1>'})
    assert ok is True
    ok, problems = page_ok({'status': 200, 'bytes': 1000, 'body': '<title>X</title>502 Bad Gateway'})
    assert ok is False and any('marker' in p for p in problems)
    ok, problems = page_ok({'status': 502, 'bytes': 0, 'body': ''})
    assert ok is False
    assert title_of('<title>A &amp; B</title>') == 'A &amp; B'
