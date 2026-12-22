from medradar.radar.adapters.preprints import _plain, _record

# bioRxiv/medRxiv answer in JSON, but a JSON string is not a promise of plain text: titles,
# abstracts, author names and the corresponding institution carry HTML entities (&amp;),
# inline markup (<i>, <sup>) and stray zero-width characters.

PREPRINT_ROW = {
    "doi": "10.1101/2026.12.17.26301234",
    "title": "Signal <i>quality</i> &amp; costs of a 2<sup>nd</sup>-line monitor\u200b",
    "authors": "Doe, Jane; Smith, John",
    "author_corresponding_institution": "Acme &amp; <i>Lab</i>",
    "date": "2026-12-17",
    "version": "1",
    "category": "cardiovascular medicine",
    "abstract": "Mortality (P&lt;0.05) and ratio &lt;=0.5 - &gt;=32&#160;fell <b>sharply</b>.",
    "published": "NA",
    "license": "cc_by",
}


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


def test_inline_markup_inside_a_word_does_not_split_it():
    record = _record(PREPRINT_ROW, "medrxiv")
    assert record is not None
    assert record.title == "Signal quality & costs of a 2nd-line monitor"
    assert "\u200b" not in record.title
    assert record.payload["category"] == "cardiovascular medicine"


def test_comparison_operators_and_entities_survive_the_tag_strip():
    record = _record(PREPRINT_ROW, "medrxiv")
    assert record is not None
    # Only tags that start with a letter are stripped.
    assert "P<0.05" in record.text
    assert "<=0.5" in record.text
    assert ">=32" in record.text
    assert "fell sharply" in record.text
    assert "&lt;" not in record.text
    assert "&#160;" not in record.text


def test_plain_only_decodes_one_layer_of_escaping():
    # A double-escaped tag is left as text rather than silently re-interpreted as markup.
    assert _plain("&amp;lt;i&amp;gt;x") == "&lt;i&gt;x"
    assert _plain("a\u200bb\ufeffc") == "abc"
