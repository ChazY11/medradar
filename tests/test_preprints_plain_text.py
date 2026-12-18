from medradar.radar.adapters.preprints import _record


def test_preprint_record_cleans_html_text_fields():
    raw = {
        "doi": "10.1101/2026.12.17.000001",
        "title": "A &amp; B <i>C</i> <=0.5 - >=32\u200b",
        "date": "2026-12-17",
        "authors": "Doe, J &amp; <b>Co</b>; Roe, R",
        "author_corresponding_institution": "Acme &amp; <i>Lab</i>",
        "abstract": "Study &amp; <b>design</b>",
        "category": "cardiovascular medicine",
        "published": "NA",
    }
    record = _record(raw, "medrxiv")
    assert record is not None
    assert record.title == "A & B C <=0.5 - >=32"
    assert record.extra["organization_hint"] == "Acme & Lab"
    assert record.extra["affiliations"] == ["Acme & Lab"]
    assert record.payload["authors"] == ["Doe, J & Co", "Roe, R"]
    assert record.payload["corresponding_institution"] == "Acme & Lab"
    assert "Study & design" in record.text
    assert "<b>" not in record.text
    assert "&amp;" not in record.text


def test_preprint_record_with_only_markup_title_and_no_doi_is_dropped():
    assert _record({"title": "<i></i>", "date": "2026-12-17"}, "biorxiv") is None
