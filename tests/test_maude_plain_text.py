from medradar.radar.adapters.maude import MaudeAdapter

def test_maude_record_cleans_brand_generic_manufacturer():
    adapter = MaudeAdapter(None, product_codes=['ABC'])
    raw = {
        'mdr_report_key': 'K1',
        'report_number': 'R1',
        'event_type': 'Injury &amp; Malfunction',
        'date_of_event': '2026-12-17',
        'date_added': '2026-12-17',
        'device': [{'brand_name': 'Brand &amp; <i>Model</i> <=0.5 - >=32', 'generic_name': 'Generic &amp; X', 'manufacturer_d_name': 'Acme &amp; Co'}],
        'product_problems': ['Problem &amp; A'],
    }
    record = adapter._record(raw)
    assert record is not None
    assert record.title.startswith('Injury & Malfunction: Brand & Model <=0.5 - >=32')
    assert record.payload['brand_name'] == 'Brand & Model <=0.5 - >=32'
    assert record.payload['generic_name'] == 'Generic & X'
    assert record.payload['manufacturer'] == 'Acme & Co'
    assert record.payload['event_type'] == 'Injury & Malfunction'
