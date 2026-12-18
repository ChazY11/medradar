from medradar.radar.adapters.openfda import OpenFDAAdapter

def test_openfda_510k_and_pma_clean_text_fields():
    adapter = OpenFDAAdapter(None, product_codes=['ABC'])
    r510 = adapter._record_510k({'k_number':'K1','device_name':'A &amp; B <i>C</i> <=0.5 - >=32','decision_date':'2026-12-17','applicant':'Philips &amp; Lab','statement_or_summary':'S &amp; T'})
    assert r510.title == 'A & B C <=0.5 - >=32'
    assert r510.extra['organization_hint'] == 'Philips & Lab'
    assert r510.payload['device_name'] == 'A & B C <=0.5 - >=32'
    assert r510.payload['applicant'] == 'Philips & Lab'
    rpma = adapter._record_pma({'pma_number':'P1','supplement_number':'0','trade_name':'Trade &amp; <i>Name</i>','decision_date':'2026-12-17','applicant':'Acme &amp; Co','ao_statement':'Note &amp; more'})
    assert rpma.title == 'Trade & Name'
    assert rpma.extra['organization_hint'] == 'Acme & Co'
    assert rpma.payload['trade_name'] == 'Trade & Name'
    assert 'Note & more' in rpma.text
