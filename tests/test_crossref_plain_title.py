from medradar.radar.adapters.crossref import _record_from_item, _strip_markup

def test_crossref_titles_strip_jats_tags_and_newlines():
    record = _record_from_item({
        "DOI": "10.1000/test",
        "title": ["The Effects of <i>Chironex</i>\n            <scp>QT</scp> interval&#160;"],
        "container-title": ["<i>Journal</i> of Tests"],
        "published": {"date-parts": [[2026, 12, 1]]},
    })
    assert record is not None
    assert record.title == "The Effects of Chironex QT interval"
    assert record.payload["container_title"] == "Journal of Tests"
    assert _strip_markup("A <sub>2</sub> &amp; B") == "A 2 & B"
