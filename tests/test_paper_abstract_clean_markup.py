from medradar.radar.paper_abstract import _clean

def test_clean_removes_all_markup_and_decodes_entities():
    assert _clean('<h4>Background</h4> A &ge; B &amp; C <i>D</i>') == 'Background A ≥ B & C D'
    assert _clean('value <=0.5 - >=32') == 'value <=0.5 - >=32'
    assert _clean('A\u200bB') == 'AB'
