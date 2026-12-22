"""Default meta description is injected once by layout()."""
from medradar.radar.pages import layout


def test_default_description():
    html = layout(title="测试页", body="<p>x</p>")
    assert html.count('name="description"') == 1
    assert "MedRadar 医疗器械技术情报" in html
    assert "测试页" in html


def test_custom_description_not_duplicated():
    meta = '<meta name="description" content="custom">'
    html = layout(title="t", body="<p>x</p>", meta=meta)
    assert html.count('name="description"') == 1
    assert "custom" in html
