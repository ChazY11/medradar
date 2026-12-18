from medradar.intelligence.events.rss_media import _text

def test_rss_media_text_decodes_entities_before_stripping_real_tags():
    item = '<item><title>A &amp; B<i>C</i></title><description>A &lt;i&gt;B&lt;/i&gt; &amp; C</description></item>'
    assert _text(item, 'title') == 'A & B C'
    assert _text(item, 'description') == 'A B & C'
    item2 = '<item><title>A <=0.5 - >=32 µg/mL</title></item>'
    assert _text(item2, 'title') == 'A <=0.5 - >=32 µg/mL'
