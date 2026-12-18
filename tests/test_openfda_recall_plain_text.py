from medradar.radar.adapters.openfda_recall import OpenFDARecallAdapter

def test_openfda_recall_record_cleans_text_fields():
    adapter = OpenFDARecallAdapter(None, product_codes=['ABC'], inventory=False)
    raw = {
        'product_res_number': 'Z-1-2026',
        'product_description': 'Device &amp; <i>Model</i> <=0.5 - >=32',
        'recalling_firm': 'Acme &amp; Co',
        'reason_for_recall': 'Risk &amp; issue',
        'action': 'Recall &amp; notify',
        'product_code': 'ABC',
        'event_date_initiated': '2026-12-17',
        'openfda': {'device_name': 'Device &amp; X', 'medical_specialty_description': 'GI &amp; surgery'},
    }
    record = adapter._record(raw)
    assert record is not None
    assert record.title == 'Device & Model <=0.5 - >=32'
    assert record.extra['organization_hint'] == 'Acme & Co'
    assert record.payload['product_description'] == 'Device & Model <=0.5 - >=32'
    assert record.payload['openfda_device']['device_name'] == 'Device & X'
    assert 'Risk & issue' in record.text and 'Recall & notify' in record.text
