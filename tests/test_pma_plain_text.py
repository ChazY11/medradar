from medradar.radar.adapters.pma import PmaAdapter

def test_pma_record_cleans_html_text_fields():
    adapter = PmaAdapter(None)
    raw = {
        'pma_number': 'P1',
        'supplement_number': 'S001',
        'trade_name': 'Device &amp; <i>Model</i> <=0.5 - >=32',
        'decision_date': '2026-12-17',
        'generic_name': 'Generic &amp; Name',
        'applicant': 'Acme &amp; Co',
        'advisory_committee_description': 'GI &amp; Surgery',
        'product_code': 'ABC',
    }
    record = adapter._record(raw)
    assert record is not None
    assert record.title == 'Device & Model <=0.5 - >=32'
    assert record.extra['organization_hint'] == 'Acme & Co'
    assert record.extra['fda']['advisory_committee'] == 'GI & Surgery'
    assert record.payload['trade_name'] == raw['trade_name']
    assert 'Generic & Name' in record.text
