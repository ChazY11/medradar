# -*- coding: utf-8 -*-
from medradar.radar import flagship_pages as F

def test_all_remaining_flagship_products_render_and_stay_gated():
    assert len(F._SLUGS) == 9
    for slug, name in F._SLUGS.items():
        data = F._load(name)
        assert isinstance(data, dict), name
        html = F.product_html(data)
        assert len(html) > 500
        assert "官方产品图片待补充" in html
        ok, missing = F._quality_gate(data)
        assert not ok, (slug, missing)
        assert missing, slug
