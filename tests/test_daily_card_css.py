"""Daily cards get content-visibility + calibrated intrinsic heights."""
from medradar.radar.my_radar_assets import STYLE


def test_daily_card_perf_css():
    assert ".daily-item{content-visibility:auto;contain-intrinsic-size:auto 360px}" in STYLE
    assert "@media (max-width:640px){.daily-item{contain-intrinsic-size:auto 465px}}" in STYLE
