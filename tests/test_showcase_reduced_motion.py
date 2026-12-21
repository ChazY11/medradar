"""Showcase theme honors reduced-motion preferences."""
from medradar.radar.showcase_theme import CSS


def test_showcase_reduced_motion():
    assert "@media (prefers-reduced-motion: reduce)" in CSS
    assert "html{scroll-behavior:auto}" in CSS
    assert "animation-duration:.01ms!important" in CSS
