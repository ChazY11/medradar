from medradar.radar.paper_abstract import _strip_jats

def test_strip_jats_decodes_entities_first_and_strips_real_tags_only():
    assert _strip_jats('A &lt;i&gt;B&lt;/i&gt; &amp; C') == 'A B & C'
    assert _strip_jats('A <=0.5 - >=32 µg/mL') == 'A <=0.5 - >=32 µg/mL'
    assert _strip_jats('A\u200bB <jats:p>C</jats:p>') == 'AB C'
