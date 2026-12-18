from medradar.intelligence.events.news_rss import _plain

def test_rss_plain_decodes_entities_and_preserves_comparisons():
    assert _plain("A &amp; B<i>C</i>") == "A & B C"
    assert _plain("A <=0.5 - >=32 µg/mL") == "A <=0.5 - >=32 µg/mL"
    assert "\u200b" not in _plain("A\u200bB")
