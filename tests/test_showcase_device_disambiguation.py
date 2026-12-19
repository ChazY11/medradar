"""SHOWCASE-001 #1343: ambiguous device model names and multi-word token retention."""
from types import SimpleNamespace

from medradar.radar.device_view import _filter_query_tokens
from medradar.radar.pages import _device_needs_disambiguation


def _ref(brand, company, model='Infinity', matched='version_or_model'):
    return SimpleNamespace(brand_name=brand, company_name=company, version_or_model=model,
                           catalog_number=None, gmdn_name='device', matched_by=matched)


def test_infinity_requires_disambiguation_when_brands_and_companies_differ():
    refs = [_ref("Silk'n", "HOME SKINOVATIONS LTD"), _ref('E-Fit', 'Fit-Pro Kft')]
    assert _device_needs_disambiguation(refs, 'Infinity') is True


def test_single_company_model_and_identifier_do_not_trigger_choice():
    same_company = [_ref('A', 'One Co'), _ref('B', 'One Co')]
    assert _device_needs_disambiguation(same_company, 'Infinity') is False
    different = [_ref('A', 'One Co', model='K123456'), _ref('B', 'Two Co', model='K123456')]
    assert _device_needs_disambiguation(different, 'K123456') is False
    assert _device_needs_disambiguation(different[:1], 'Infinity') is False


def test_multiword_query_must_keep_every_token():
    drager_only = _ref('Drager Jaundice Meter', 'DRAEGER MEDICAL SYSTEMS, INC.', model='MU20105', matched='brand_name:Drager')
    cable = _ref('Cable DATALOGGER Siemens/Dräger Infinity', 'RAUMEDIC AG', model='094878-002', matched='brand_name')
    kept = _filter_query_tokens([drager_only, cable], 'Dräger Infinity')
    assert [r.brand_name for r in kept] == ['Cable DATALOGGER Siemens/Dräger Infinity']
    assert _filter_query_tokens([drager_only, cable], 'Drager Infinity') == []
    assert _filter_query_tokens([drager_only], 'Dräger Infinity') == []
    assert _filter_query_tokens([drager_only], 'Infinity') == [drager_only]


def test_silk_brand_does_not_emit_generic_silk_term():
    from types import SimpleNamespace
    from medradar.radar.device_view import _paper_term_lists
    ref = SimpleNamespace(brand_name="Silk'n", version_or_model='Infinity', company_name='HOME SKINOVATIONS LTD')
    device_terms, company_terms = _paper_term_lists(ref)
    assert 'silkn' in device_terms
    assert 'silk' not in device_terms
    assert 'silk' not in company_terms


def test_infinity_is_not_a_discriminating_paper_term():
    from medradar.radar.papers_index import STRUCTURAL_WORDS
    assert 'infinity' in STRUCTURAL_WORDS
