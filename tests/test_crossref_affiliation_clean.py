from medradar.radar.adapters.crossref import _record_from_item

def test_crossref_affiliation_name_is_markup_cleaned():
    item = {
        'DOI': '10.1000/test-affil',
        'title': ['A test title'],
        'author': [{'given': 'A', 'family': 'B', 'affiliation': [{'name': 'Philips Innovation &amp; Strategy <i>Lab</i>'}]}],
    }
    record = _record_from_item(item)
    assert record is not None
    assert record.extra['affiliations'] == ['Philips Innovation & Strategy Lab']
