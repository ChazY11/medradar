from medradar.intelligence.events import edgar

def test_document_text_decodes_all_entities(monkeypatch):
    html_bytes = b'<html><body><p>Revenue &amp; growth &#8211; Q3 &#8217;26&nbsp;end</p></body></html>'
    monkeypatch.setattr(edgar, "_get", lambda url: html_bytes)
    text = edgar.document_text('https://example.test/primary.htm')
    assert 'Revenue & growth – Q3 ’26 end' in text
    assert '&#8211;' not in text and '&amp;' not in text and '\xa0' not in text
