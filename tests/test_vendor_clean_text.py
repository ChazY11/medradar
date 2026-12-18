from medradar.radar.adapters.philips import _clean as clean_philips
from medradar.radar.adapters.draeger import _clean as clean_draeger

def test_vendor_clean_strips_real_tags_and_preserves_comparisons():
    for clean in (clean_philips, clean_draeger):
        assert clean('Device &amp; <i>Model</i> <=0.5 - >=32') == 'Device & Model <=0.5 - >=32'
        assert clean('A\u200bB') == 'AB'
