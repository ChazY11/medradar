"""Answer page cache key keeps query text and alias distinct."""
from medradar.radar.answer import cache_key


def test_answer_cache_key():
    assert cache_key("stent", "") == "answer:stent:"
    assert cache_key("  stent   thrombosis ", "") == "answer:stent thrombosis:"
    assert cache_key("stent", "cardio") != cache_key("stent", "")
    assert cache_key("Stent", "") != cache_key("stent", "")
