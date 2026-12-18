from medradar.radar.adapters.europepmc import _record

def test_europepmc_title_strips_xhtml_and_entities():
    raw = {
        "id": "10.1099/acmi.0.001309.v2",
        "source": "PPR",
        "title": '<xhtml:span xmlns:xhtml="http://www.w3.org/1999/xhtml" xml:lang="en">Enterococcus faecalis Infective Endocarditis of a TAVR Valve&#160;\u200b </xhtml:span>',
        "firstPublicationDate": "2026-12-09",
        "abstractText": "<h4>Background</h4> TAVR &amp; valve&#160;study",
        "keywordList": {"keyword": ["TAVR", "<i>Endocarditis</i>"]},
        "authorList": {"author": [{"fullName": "A &amp; B", "authorAffiliationDetailsList": {"authorAffiliation": [{"affiliation": "Philips Innovation &amp; <i>Lab</i> &lt; 37"}]}}]},
    }
    record = _record(raw)
    assert record is not None
    assert record.title == "Enterococcus faecalis Infective Endocarditis of a TAVR Valve"
    assert "<xhtml" not in record.title and "&#" not in record.title

    assert "<h4" not in record.text and "&amp;" not in record.text
    assert "Background TAVR & valve study" in record.text

    assert record.extra["authors"] == ["A & B"]
    assert record.extra["affiliations"] == ["Philips Innovation & Lab < 37"]
