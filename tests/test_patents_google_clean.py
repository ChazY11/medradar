from medradar.radar import patents_google

def test_patents_google_clean_strips_real_tags_and_preserves_comparisons():
    assert patents_google._clean('<b>Medtronic</b> CV &amp; Co') == 'Medtronic CV & Co'
    assert patents_google._clean('A <=0.5 - >=32') == 'A <=0.5 - >=32'
    assert patents_google._clean('A\u200bB') == 'AB'
