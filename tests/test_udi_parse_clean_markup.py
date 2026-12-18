from medradar.radar.reference import _parse_udi

def test_parse_udi_decodes_markup_in_company_brand_description():
    raw = {
        'identifiers': [{'id': 'DI1', 'type': 'primary', 'issuing_agency': 'GS1'}],
        'company_name': 'ACME &amp; Co <i>Ltd</i>',
        'brand_name': 'Device &amp; <b>X</b>',
        'device_description': 'Use &lt; 5 mm &amp; seal',
        'labeler_duns_number': '123',
    }
    res = _parse_udi(raw)
    assert res['row'][3] == 'Device & X'
    assert res['row'][4] == 'Use < 5 mm & seal'
    assert res['row'][5] == 'ACME & Co Ltd'
