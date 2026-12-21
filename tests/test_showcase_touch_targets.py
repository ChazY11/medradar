"""Showcase chips and card CTAs have 36px touch targets."""
from medaradar.radar.showcase_theme import CSS


def test_showcase_touch_targets():
    assert ".fp-chip{min-height:36px;display:inline-flex;align-items:center}" in CSS
    assert ".fp-card-link{min-height:36px;display:inline-flex;align-items:center}" in CSS
