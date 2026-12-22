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


def test_verified_official_image():
    from medradar.radar import flagship_pages as fp
    slug = "cochlear-osia-3-i-sound-k260902"
    assert slug in fp._VERIFIED_OFFICIAL_IMAGES
    card = fp._verified_visual(slug, "Cochlear Osia 3")
    assert "/flagship/assets/cochlear-osia-3-sound-processor-official.png" in card
    assert "fp-official-card" in card
    detail = fp._verified_visual(slug, "Cochlear Osia 3", detail=True)
    assert "fv-official" in detail and "官方产品图" in detail and "官方产品页" in detail


def test_more_verified_official_images():
    from medradar.radar import flagship_pages as fp
    for slug, img in [("uangio-aviva-cx-k253726", "uangio-aviva-cx-official.png"), ("symbia-pro-specta-q3-11364751-k261315", "symbia-pro-specta-official.jpg")]:
        assert slug in fp._VERIFIED_OFFICIAL_IMAGES
        html = fp._verified_visual(slug, slug, detail=True)
        assert img in html and "官方产品图" in html


def test_more_verified_official_images_round3():
    from medradar.radar import flagship_pages as fp
    for slug, img in [("septalign-spln001-k260620", "septalign-product-thumbnail-official.png"), ("northstar-mapping-map01-or-map01-k261119", "northstar-official.jpg")]:
        assert slug in fp._VERIFIED_OFFICIAL_IMAGES
        html = fp._verified_visual(slug, slug, detail=True)
        assert img in html and "官方产品图" in html


def test_more_verified_official_images_round4():
    from medradar.radar import flagship_pages as fp
    for slug, img in [("access-nt-probnp-k262109", "access-bnp-nt-probnp-official.jpg"), ("dynamis-robotic-surgical-k260369", "dynamis-official.png")]:
        assert slug in fp._VERIFIED_OFFICIAL_IMAGES
        html = fp._verified_visual(slug, slug, detail=True)
        assert img in html and "官方产品图" in html


def test_acist_pro_official_image():
    from medradar.radar import flagship_pages as fp
    slug = "acist-pro-diagnostic-019304-processing-k252653"
    assert slug in fp._VERIFIED_OFFICIAL_IMAGES
    html = fp._verified_visual(slug, slug, detail=True)
    assert "acist-pro-official.png" in html and "官方产品图" in html


def test_more_verified_official_images_round6():
    from medradar.radar import flagship_pages as fp
    for slug, img in [("memo-4d-curve-semirigid-mitral-k261707", "memo4d-official.png"), ("medical-monitor-40ht513d-k261213", "lg-40ht513d-official.jpg")]:
        assert slug in fp._VERIFIED_OFFICIAL_IMAGES
        html = fp._verified_visual(slug, slug, detail=True)
        assert img in html and "官方产品图" in html


def test_mobilelink_official_image():
    from medradar.radar import flagship_pages as fp
    slug = "mobilelink-acetabular-cup-40mm-id-k261009"
    assert slug in fp._VERIFIED_OFFICIAL_IMAGES
    html = fp._verified_visual(slug, slug, detail=True)
    assert "mobilelink-official.png" in html and "官方产品图" in html


def test_jada_official_ifu_diagram():
    from medradar.radar import flagship_pages as fp
    slug = "jada-jada-2002-k253642"
    assert slug in fp._VERIFIED_OFFICIAL_IMAGES
    html = fp._verified_visual(slug, slug, detail=True)
    assert "jada-system-official-ifu-diagram.jpg" in html and "产品结构示意图" in html


def test_millipede_official_ifu_schematic():
    from medradar.radar import flagship_pages as fp
    slug = "millipede88-access-catheter-k253901"
    assert slug in fp._VERIFIED_OFFICIAL_IMAGES
    html = fp._verified_visual(slug, slug, detail=True)
    assert "millipede-088-official-ifu-schematic.png" in html and "产品结构示意图" in html
