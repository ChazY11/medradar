from medradar.radar.assessment import _clean

def test_assessment_clean_unescapes_and_strips_real_tags_only():
    assert _clean('A &lt;i&gt;B&lt;/i&gt; &amp; C <=0.5 - >=32') == 'A B & C <=0.5 - >=32'
    assert _clean('A\u200bB') == 'AB'
    assert _clean('A\u00a0B') == 'A B'
