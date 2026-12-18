from medradar.radar.adapters.nih_reporter import _record

def test_nih_record_cleans_text_fields():
    raw = {
        'project_num': '1R01TEST',
        'project_title': 'A &amp; B <i>C</i> <=0.5 - >=32',
        'award_notice_date': '2026-12-17',
        'abstract_text': 'Study &amp; <b>design</b>',
        'organization': {'org_name': 'Philips &amp; <i>Lab</i>'},
        'principal_investigators': [{'full_name': 'X &amp; Y'}],
        'agency_ic_admin': {'name': 'NIH &amp; Co'},
    }
    record = _record(raw)
    assert record is not None
    assert record.title == 'A & B C <=0.5 - >=32'
    assert record.payload['organization'] == 'Philips & Lab'
    assert record.payload['agency'] == 'NIH & Co'
    assert record.payload['principal_investigators'] == ['X & Y']
    assert 'Study & design' in record.text
