# -*- coding: utf-8 -*-
from medradar.radar import flagship_pages as F

def test_farawave_first_screen_chinese_specs_and_anchor_unhide():
    data = F._load('FARAWAVE-01')
    html = F.product_html(data)
    for needle in ('最值得先看的五个发现', 'fp-hero-grid', '31 mm', '12F（约 4.0 mm）', '20 个电极（每瓣 4 个，共 5 瓣）', '兼容导丝直径 0.035 英寸；最小长度 180 厘米', '原始文件直达', 'farawave-31mm-flower.jpg', 'A · 产品概览', 'B · 技术与结构', 'D · 临床与上市后风险', 'F · 原始证据库', '电极系统', 'A · 产品概览', 'B · 技术与结构', 'D · 临床与上市后风险', 'F · 原始证据库', '电极系统'):
        assert needle in html, needle
    assert "if(sec && sec.hidden){ setDepth('all'); }" in html
    assert 'data.get("title_zh")' not in html
