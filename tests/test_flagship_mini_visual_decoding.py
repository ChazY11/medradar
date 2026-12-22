"""Flagship small visual images decode asynchronously."""
from medradar.radar.flagship_pages import _mini_visual


def test_mini_visual_decoding():
    html = _mini_visual()
    assert 'loading="lazy"' in html
    assert 'decoding="async"' in html
