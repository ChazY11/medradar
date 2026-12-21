"""Sitemap XML lists reader pages and published flagship dossiers."""
from medradar.radar.alpha_gate import build_sitemap_xml


def test_sitemap_xml():
    xml = build_sitemap_xml("https://medradar.icu").decode("utf-8")
    assert xml.startswith("<?xml")
    assert "<loc>https://medradar.icu/</loc>" in xml
    assert "/flagship/farawave-31mm</loc>" in xml
    assert "/flagship/access-nt-probnp-k262109</loc>" in xml
    assert "/flagship/septalign-spln001-k260620</loc>" in xml


def test_robots_declares_sitemap():
    from medradar.radar.alpha_gate import ROBOTS_TXT
    assert "Sitemap: https://medradar.icu/sitemap.xml" in ROBOTS_TXT.decode("utf-8")
