from medradar.radar.adapters.openalex import _record

def test_openalex_record_cleans_text_fields():
    row = {
        'id': 'https://openalex.org/W1',
        'title': 'A &amp; B <i>C</i> <=0.5 - >=32',
        'publication_date': '2026-12-17',
        'authorships': [{'author': {'display_name': 'X &amp; Y'}, 'institutions': [{'display_name': 'Philips &amp; <i>Lab</i>'}]}],
        'topics': [{'display_name': 'Topic &amp; A'}],
        'primary_location': {'source': {'display_name': 'J &amp; K'}},
        'grants': [{'funder_display_name': 'NIH &amp; Co', 'award_id': '1'}],
    }
    record = _record(row)
    assert record is not None
    assert record.title == 'A & B C <=0.5 - >=32'
    assert record.extra['authors'] == ['X & Y']
    assert record.extra['affiliations'] == ['Philips & Lab']
    assert record.payload['topics'] == ['Topic & A']
    assert record.payload['source'] == 'J & K'
    assert record.payload['grants'][0]['funder'] == 'NIH & Co'
