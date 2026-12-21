"""Daily cards get content-visibility + calibrated intrinsic heights."""
from medradar.radar.my_radar_assets import STYLE


def test_daily_card_perf_css():
    assert ".daily-item{content-visibility:auto;contain-intrinsic-size:auto 246px}" in STYLE
    assert "@media (max-width:640px){.daily-item{contain-intrinsic-size:auto 337px}}" in STYLE


def test_my_radar_summary_touch_height():
    assert ".mr-root summary{min-height:36px;padding-top:2px;padding-bottom:2px;box-sizing:border-box}" in STYLE
