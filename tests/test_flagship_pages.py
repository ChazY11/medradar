# -*- coding: utf-8 -*-
from medradar.radar import flagship_pages as F

def test_flagship_index_and_farawave_page_render():
    idx = F.index_html()
    assert '旗舰技术档案' in idx and 'FARAWAVE 1.0' in idx
    data = F._load('FARAWAVE-01')
    assert data and data.get('identity', {}).get('ref') == 'M004PF41M401'
    html = F.product_html(data)
    for needle in ('M004PF41M401', '00191506043148', 'P230030', 'Z-2278-2025', 'NCT04612244', '20 个电极', '证据中心', 'farawave-31mm-flower.jpg', '原始文件直达', '打开原文', '原始文件直达', '打开原文'):
        assert needle in html, needle
    assert '0 条规格' not in html and '原创技术示意' not in html
    assert '产品概览' in html and '本页目录' in html and '波士顿科学' in html
    assert '产品概览' in html and '本页目录' in html and '波士顿科学' in html

def test_flagship_exact_identity_redirects():
    assert F.redirect_for_device_query('00191506043148') == '/flagship/farawave-31mm'
    assert F.redirect_for_device_query('M004PF41M401') == '/flagship/farawave-31mm'
    assert F.redirect_for_device_query('FARAWAVE') == '/flagship?q=farawave-31mm'
    assert F.redirect_for_device_query('M004PF41M432') is None


def test_generic_product_renderer_works_for_micra_without_farawave_images():
    data = F._load("02-MICRA-AV2")
    assert data and data.get("identity", {}).get("specific_model") == "MC2AVR1"
    html = F.product_html(data)
    assert "Micra" in html and "00763000078645" in html
    assert "farawave-31mm-flower.jpg" not in html
    assert "官方产品图片待补充" in html
