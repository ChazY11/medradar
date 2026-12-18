from medradar.radar.specs import _clause

def test_clause_strips_c0_c1_controls_and_collapses_whitespace():
    text = 'A\x00B value 7 mm\x7f C\x9dD'
    out = _clause(text, 8, 12)
    assert '\x00' not in out and '\x7f' not in out and '\x9d' not in out
    assert 'value 7 mm' in out and 'C' in out and 'D' in out

def test_clause_preserves_comparison_text():
    assert _clause('range <=0.5 - >=32 mm', 6, 10) == 'range <=0.5 - >=32 mm'
