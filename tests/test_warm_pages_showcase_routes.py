from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def test_showcase_core_routes_are_in_warm_list():
    source = (ROOT / 'tools/warm_pages.py').read_text(encoding='utf-8')
    assert '("research", "/research")' in source
    assert '("device-medtronic", "/device?" + urllib.parse.urlencode({"query": "Medtronic"}))' in source
    assert '("home", "/")' not in source
