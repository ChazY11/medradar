from medradar.radar.research import _display_quote

def test_display_quote_strips_control_characters_and_collapses_space():
    assert _display_quote('foo\x00\x7fbar\t baz\x9d') == 'foo bar baz'
    assert _display_quote('  <=0.5 - >=32  ') == '<=0.5 - >=32'
    assert _display_quote('normal sentence.') == 'normal sentence.'
