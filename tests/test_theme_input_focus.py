"""Theme keeps a visible keyboard focus ring on search/text inputs."""
from medradar.radar.theme import CSS as CSS


def test_theme_input_focus_visible():
    assert "input[type=search]:focus-visible,input[type=text]:focus-visible{outline:2px solid var(--accent);outline-offset:2px}" in CSS
