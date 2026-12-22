# Unified technical archive covers for flagship cards and dossiers.
from medradar.radar.flagship_pages import _cover_svg, _cover_img


def test_cover_svg():
    info = {"key": "access-nt-probnp-k262109", "title": "Access NT-proBNP 医疗器械技术档案", "company": "Beckman Coulter, Inc.", "meta": "K 262109 · UDI 15099590760823", "badge": "批次核验档案"}
    svg = _cover_svg(info)
    assert svg.startswith("<svg")
    assert "Access NT-proBNP" in svg
    assert "技术档案封面" in svg and "非官方产品照片" in svg
    assert "K 262109" in svg


def test_cover_img():
    html = _cover_img("access-nt-probnp-k262109", "Access NT-ProBNP 医疗器械批次核验档案")
    assert "/flagship/assets/cover/access-nt-probnp-k262109.svg" in html
    assert "非官方产品照片" in html
    assert "loading=\"lazy\"" in html


def test_cover_css_contains_artwork():
    from medradar.radar import flagship_pages as fp
    assert "object-fit:contain;background:#071a32" in fp.PAGE_CSS


def test_card_cover_not_cropped_by_override():
    from medradar.radar import flagship_pages as fp
    assert ".fp-card-visual .fp-cover-img{object-fit:contain}" in fp.PAGE_CSS
