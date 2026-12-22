"""Open Graph and Twitter card metadata are present once."""
from medradar.radar.pages import layout


def test_open_graph_meta():
    html = layout(title="测试页", body="<p>x</p>")
    assert html.count('property="og:title"') == 1
    assert html.count('property="og:description"') == 1
    assert html.count('name="twitter:card"') == 1
    assert "测试页" in html
