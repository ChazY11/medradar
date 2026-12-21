"""Navigation current page exposes aria-current=page."""
from medradar.radar.showcase_pages import nav_html


def test_nav_aria_current():
    html = nav_html("flagship")
    assert 'href="/flagship" class="on" aria-current="page"' in html
    assert nav_html("daily").count('aria-current="page"') == 1
